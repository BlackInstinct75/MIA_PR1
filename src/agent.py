"""Agente de triaje jurídico e informes preliminares de PORTAM & Asociados.

Flujo:
1. Un modelo de decisión (`DecisionTriaje`) clasifica ámbito y urgencia.
2. Si la consulta está fuera de cobertura, se devuelve una derivación sin informe.
3. Si está dentro, un DeepAgent (RAG + calculadoras + escritura de fichero) genera el
   borrador y lo guarda en `informes_preliminares/`.
4. Todo el flujo se traza en Langfuse (si hay credenciales) con metadatos de sesión.

Punto de entrada: `ejecutar_triaje()`, consumido por `app.py`.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

# Permite ejecutar el módulo directamente (`python src/agent.py`) además de como paquete.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from src.rag import buscar_en_base_documental, estado_indice

load_dotenv()

# Langfuse avisa por stderr de metadatos internos de LangGraph que no aportan nada
# ("Propagated attribute 'metadata.lc_agent_name' is None"). Se silencia ese ruido.
logging.getLogger("langfuse").setLevel(logging.ERROR)

BASE_DIR = Path(__file__).resolve().parent.parent
INFORMES_DIR = BASE_DIR / "informes_preliminares"
INFORMES_DIR.mkdir(parents=True, exist_ok=True)
SKILLS_DIR = BASE_DIR / "skills"
FESTIVOS_PATH = BASE_DIR / "data" / "festivos" / "festivos_nacionales.json"

FECHA_REFORMA_2012 = date(2012, 2, 12)


# ---------------------------------------------------------------------------
# Modelo de decisión
# ---------------------------------------------------------------------------
class DecisionTriaje(BaseModel):
    """Salida estructurada del clasificador previo (modelo de decisión)."""

    en_ambito: bool = Field(
        description=(
            "True si la consulta encaja en el ámbito cubierto por el corpus "
            "(principalmente Derecho Laboral: despido, extinción, jornada, salario, IT)."
        )
    )
    urgencia: Literal["alta", "media", "baja"] = Field(
        description=(
            "Alta si hay un plazo de caducidad en curso (despido, extinción) o indicios de "
            "discriminación; media si hay conflicto sin plazo inminente; baja si es informativa."
        )
    )
    motivo: str = Field(
        description="Justificación breve de la clasificación y de si exige revisión humana urgente."
    )


# ---------------------------------------------------------------------------
# Utilidades de entorno
# ---------------------------------------------------------------------------
def _get_llm(temperature: float = 0.1) -> ChatOpenAI:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("Falta OPENROUTER_API_KEY en el entorno o en el archivo .env.")

    return ChatOpenAI(
        model=os.getenv("OPENROUTER_MODEL", "anthropic/claude-haiku-5.5"),
        api_key=api_key,
        base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        temperature=temperature,
        timeout=120,
        max_retries=2,
    )


def _get_langfuse_handler():
    """Devuelve el CallbackHandler de Langfuse si hay credenciales configuradas."""
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return None

    handler = None
    try:
        from langfuse.langchain import CallbackHandler  # SDK v3+

        handler = CallbackHandler()
    except Exception:  # noqa: BLE001 - sin trazas la app debe seguir funcionando
        try:
            from langfuse.callback import CallbackHandler  # SDK v2 (compatibilidad)

            handler = CallbackHandler()
        except Exception:  # noqa: BLE001
            return None

    # El cliente de Langfuse reinicia el nivel del logger al inicializarse.
    logging.getLogger("langfuse").setLevel(logging.ERROR)
    return handler


def _url_traza(trace_id: str) -> str:
    host = (
        os.getenv("LANGFUSE_HOST")
        or os.getenv("LANGFUSE_BASE_URL")
        or "https://cloud.langfuse.com"
    ).rstrip("/")
    proyecto = os.getenv("LANGFUSE_PROJECT_ID", "")
    if not trace_id:
        return ""
    if proyecto:
        return f"{host}/project/{proyecto}/traces/{trace_id}"
    return f"{host}/trace/{trace_id}"


def _trace_id_actual(handler) -> str:
    """Devuelve el id de la traza raíz de la última ejecución.

    Se usa `last_trace_id`, que el CallbackHandler establece al cerrar el run raíz. No se
    llama a `get_current_trace_id()` porque fuera de un span activo genera un aviso inútil.
    """
    if handler is None:
        return ""
    return str(getattr(handler, "last_trace_id", "") or "")


def _flush_langfuse() -> None:
    try:
        from langfuse import get_client

        get_client().flush()
    except Exception:  # noqa: BLE001
        pass


def _cargar_skills_texto() -> str:
    """Inyecta en el system prompt las skills del despacho (skills/*.md)."""
    if not SKILLS_DIR.exists():
        return ""
    partes = [
        f"### Skill: {ruta.stem}\n{ruta.read_text(encoding='utf-8').strip()}"
        for ruta in sorted(SKILLS_DIR.glob("*.md"))
    ]
    return "\n\n".join(partes)


def _slugify(texto: str) -> str:
    limpio = re.sub(r"[^a-zA-Z0-9_-]+", "_", texto.strip().lower()).strip("_")
    return limpio[:40] or "consulta_laboral"


# ---------------------------------------------------------------------------
# Festivos
# ---------------------------------------------------------------------------
def _cargar_festivos(anio: int) -> dict[str, str]:
    """Devuelve {YYYY-MM-DD: nombre} de los festivos nacionales del año solicitado."""
    if not FESTIVOS_PATH.exists():
        return {}
    try:
        data = json.loads(FESTIVOS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return {
        item["fecha"]: item.get("nombre", "festivo")
        for item in data.get(str(anio), [])
        if "fecha" in item
    }


# ---------------------------------------------------------------------------
# Herramientas del agente
# ---------------------------------------------------------------------------
@tool
def buscar_normativa_y_criterios(consulta: str) -> str:
    """Busca en el corpus del despacho (normativa laboral y protocolos internos).

    Úsala SIEMPRE antes de citar artículos, plazos o criterios internos.
    Devuelve fragmentos con su fuente (`data/...`) y la sección de la que proceden.
    """
    return buscar_en_base_documental(consulta, k=5)


@tool
def calcular_plazo_dias_habiles(
    fecha_inicio_iso: str,
    dias_habiles: int = 20,
    computar_agosto: bool = True,
) -> str:
    """Calcula la fecha límite sumando días hábiles procesales desde `fecha_inicio_iso`.

    Úsala SOLO para el plazo de caducidad de 20 días hábiles de la acción de despido o
    extinción del contrato (art. 59.3 ET / art. 103.1 LRJS). No la uses para reclamaciones
    de cantidad (esas prescriben al año, art. 59.1 ET) ni para otras materias.

    Pasa la fecha del hecho TAL CUAL (p. ej. la fecha de efectos del despido). NO sumes un
    día: la herramienta ya empieza a contar al día siguiente (art. 130.2 LRJS).

    Excluye sábados, domingos y festivos nacionales del año de inicio.

    Args:
        fecha_inicio_iso: fecha del hecho (YYYY-MM-DD), sin desplazarla.
        dias_habiles: días hábiles a sumar (20 para el plazo de caducidad del despido).
        computar_agosto: True en despido/extinción (agosto hábil, art. 43.4 LRJS);
            False para el resto de modalidades, donde agosto es inhábil.
    """
    try:
        inicio = date.fromisoformat(fecha_inicio_iso.strip())
    except ValueError:
        return f"Fecha no válida ('{fecha_inicio_iso}'). Usa formato YYYY-MM-DD."

    restantes = max(1, int(dias_habiles))
    cursor = inicio
    festivos_totales: dict[str, str] = {}
    for anio in {inicio.year, inicio.year + 1}:
        festivos_totales.update(_cargar_festivos(anio))

    excluidos: list[str] = []
    while restantes > 0:
        cursor += timedelta(days=1)
        if cursor.weekday() >= 5:  # sábado o domingo
            continue
        if not computar_agosto and cursor.month == 8:
            excluidos.append(f"{cursor.isoformat()} (agosto inhábil)")
            continue
        if cursor.isoformat() in festivos_totales:
            excluidos.append(f"{cursor.isoformat()} ({festivos_totales[cursor.isoformat()]})")
            continue
        restantes -= 1

    detalle = ""
    if excluidos:
        detalle = "\nDías descartados: " + ", ".join(excluidos[:8])
        if len(excluidos) > 8:
            detalle += f" (+{len(excluidos) - 8} más)"

    return (
        f"Fecha de inicio: {inicio.isoformat()} (no computa) | Días hábiles: {dias_habiles} | "
        f"Agosto: {'hábil' if computar_agosto else 'inhábil'} | "
        f"Fecha límite estimada: {cursor.isoformat()}.{detalle}\n"
        "Aviso: no incluye festivos autonómicos ni locales ni suspensiones por conciliación; "
        "verificar antes de presentar escrito (protocolo PT-03)."
    )


@tool
def calcular_indemnizacion_despido(
    fecha_alta_iso: str,
    fecha_baja_iso: str,
    salario_bruto_anual: float,
    dias_por_anio: int = 33,
    limite_mensualidades: int = 24,
) -> str:
    """Calcula la indemnización por extinción (orientativa) con el tramo pre/post 2012.

    Aplica la DT 11.ª ET: 45 días/año hasta el 11/02/2012 y `dias_por_anio` desde el
    12/02/2012, con tope de 720 días salvo que el tramo anterior sea superior.

    Args:
        fecha_alta_iso: antigüedad (YYYY-MM-DD).
        fecha_baja_iso: fecha de efectos del despido (YYYY-MM-DD).
        salario_bruto_anual: salario anual bruto con prorrata de pagas extra.
        dias_por_anio: 33 para improcedente, 20 para objetivo o colectivo.
        limite_mensualidades: 24 para improcedente, 12 para objetivo o colectivo.
    """
    try:
        alta = date.fromisoformat(fecha_alta_iso.strip())
        baja = date.fromisoformat(fecha_baja_iso.strip())
    except ValueError:
        return "Alguna fecha no es válida. Usa formato YYYY-MM-DD."

    if baja <= alta:
        return "La fecha de baja debe ser posterior a la de alta."
    if salario_bruto_anual <= 0:
        return "El salario bruto anual debe ser mayor que cero."

    salario_dia = salario_bruto_anual / 365.0

    # Tramo anterior a la reforma (hasta 11/02/2012 inclusive).
    dias_tramo_ant = 0
    if alta < FECHA_REFORMA_2012:
        fin_ant = min(baja, FECHA_REFORMA_2012 - timedelta(days=1))
        dias_tramo_ant = (fin_ant - alta).days + 1

    # Tramo posterior (desde 12/02/2012).
    dias_tramo_post = 0
    if baja >= FECHA_REFORMA_2012:
        inicio_post = max(alta, FECHA_REFORMA_2012)
        dias_tramo_post = (baja - inicio_post).days + 1

    dias_ant = (dias_tramo_ant / 365.0) * 45.0 if dias_tramo_ant else 0.0
    dias_post = (dias_tramo_post / 365.0) * float(dias_por_anio) if dias_tramo_post else 0.0
    dias_brutos = dias_ant + dias_post

    tope_720 = 720.0
    tope_antiguo = 42 * 30.0  # 42 mensualidades expresadas en días
    if dias_ant > tope_720:
        tope = min(dias_ant, tope_antiguo)
    else:
        tope = tope_720
    tope_actual = float(limite_mensualidades) * 30.0
    tope_final = tope if dias_ant > tope_720 else min(tope_720, tope_actual)

    dias_finales = min(dias_brutos, tope_final)
    importe = dias_finales * salario_dia

    lineas = [
        f"Antigüedad: {alta.isoformat()} → {baja.isoformat()}",
        f"Salario diario (anual/365): {salario_dia:,.2f} €",
        f"Tramo anterior a 12/02/2012: {dias_tramo_ant} días naturales a 45 días/año "
        f"→ {dias_ant:.1f} días de salario",
        f"Tramo desde 12/02/2012: {dias_tramo_post} días naturales a {dias_por_anio} días/año "
        f"→ {dias_post:.1f} días de salario",
        f"Días de salario brutos: {dias_brutos:.1f} (tope aplicado: {tope_final:.1f})",
        f"Días reconocidos: {dias_finales:.1f}",
        f"Indemnización estimada: {importe:,.2f} €",
        "",
        "Cálculo orientativo (arts. 51, 53.1.b y 56 ET, DT 11.ª). No incluye salarios de "
        "tramitación ni mejoras de convenio. Revisar antes de ofrecer una cifra.",
    ]
    return "\n".join(lineas)


@tool
def calcular_reclamacion_horas_extra(
    horas: float,
    valor_hora_ordinaria_eur: float,
    recargo_pct: float = 50.0,
    dias_de_retraso: int = 0,
) -> str:
    """Cuantifica una reclamación de horas extraordinarias y el interés por mora.

    Args:
        horas: número de horas extraordinarias reclamadas.
        valor_hora_ordinaria_eur: valor de la hora ordinaria (salario anual / horas anuales).
        recargo_pct: recargo del convenio (50 % habitual en laborables, 75 % en festivos).
        dias_de_retraso: días transcurridos desde que la cantidad fue exigible (art. 29.3 ET).
    """
    if horas <= 0 or valor_hora_ordinaria_eur <= 0:
        return "Las horas y el valor de la hora deben ser mayores que cero."

    base = horas * valor_hora_ordinaria_eur
    importe_horas = base * (1 + recargo_pct / 100.0)
    interes = importe_horas * 0.10 * (max(0, dias_de_retraso) / 365.0)
    total = importe_horas + interes

    return (
        f"Horas: {horas:g} | Valor hora ordinaria: {valor_hora_ordinaria_eur:,.2f} € | "
        f"Recargo: {recargo_pct:g} %\n"
        f"Importe de las horas extra: {importe_horas:,.2f} €\n"
        f"Interés por mora (10 % anual, {dias_de_retraso} días): {interes:,.2f} €\n"
        f"Total reclamable estimado: {total:,.2f} €\n\n"
        "Base: arts. 29.3 y 35 ET. El recargo debe confirmarse con el convenio aplicable; "
        "la prescripción de la acción es de 1 año (art. 59.1 ET)."
    )


def _guardar_informe(titulo_corto: str, contenido_markdown: str) -> Path:
    """Escribe el borrador en disco y devuelve la ruta creada."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta = INFORMES_DIR / f"EXP_{timestamp}_{_slugify(titulo_corto)}.md"
    ruta.write_text(contenido_markdown.strip() + "\n", encoding="utf-8")
    return ruta


@tool
def guardar_informe_preliminar(titulo_corto: str, contenido_markdown: str) -> str:
    """Guarda el borrador del informe en informes_preliminares/ y devuelve la ruta exacta.

    Es la acción autónoma del agente: crea un fichero real en disco. Úsala SIEMPRE como
    último paso, con el informe completo en Markdown.
    """
    return f"Informe guardado en: {_guardar_informe(titulo_corto, contenido_markdown)}"


HERRAMIENTAS = [
    buscar_normativa_y_criterios,
    calcular_plazo_dias_habiles,
    calcular_indemnizacion_despido,
    calcular_reclamacion_horas_extra,
    guardar_informe_preliminar,
]


# ---------------------------------------------------------------------------
# Clasificación previa
# ---------------------------------------------------------------------------
def _clasificar_consulta(
    hechos: str, rama: str, fecha_hecho: str, callbacks: list
) -> DecisionTriaje:
    """Modelo de decisión previo: ámbito y urgencia. Degrada con elegancia si falla."""
    prompt = (
        "Clasifica la siguiente consulta jurídica para el bufete PORTAM & Asociados.\n"
        "El corpus documental cubre Derecho Laboral (Estatuto de los Trabajadores, LRJS, "
        "Ley 15/2022 y LGSS) y los protocolos internos del despacho.\n"
        "Si la consulta trata claramente de otra rama (arrendamientos, herencias, penal, "
        "mercantil) sin base laboral, marca en_ambito=False.\n"
        "Marca urgencia='alta' si hay despido, extinción, sanción grave o plazo de caducidad "
        "en curso, o indicios de discriminación (baja médica, embarazo, represalia).\n"
        f"Hoy es {date.today().isoformat()}.\n\n"
        f"Rama seleccionada en la interfaz: {rama}\n"
        f"Fecha del hecho: {fecha_hecho or 'No indicada'}\n"
        f"Hechos: {hechos}"
    )
    config = {"callbacks": callbacks} if callbacks else {}
    try:
        clasificador = _get_llm(temperature=0.0).with_structured_output(DecisionTriaje)
        return clasificador.invoke([HumanMessage(content=prompt)], config=config)
    except Exception as exc:  # noqa: BLE001 - no bloquear la consulta por el clasificador
        return DecisionTriaje(
            en_ambito=True,
            urgencia="media",
            motivo=f"Clasificador no disponible ({exc}). Se aplica revisión humana por defecto.",
        )


# ---------------------------------------------------------------------------
# Agente
# ---------------------------------------------------------------------------
def _construir_agente():
    skills_txt = _cargar_skills_texto()
    system_prompt = f"""
Eres el asistente de triaje jurídico e informes preliminares de PORTAM & Asociados Abogados.
Trabajas para letrados, no para clientes. Hoy es {date.today().isoformat()}.

Tu misión: preparar un informe preliminar estructurado que ahorre al abogado el trabajo de
localizar normativa, comprobar plazos y ordenar los hechos.

Reglas obligatorias:
1. Llama SIEMPRE a `buscar_normativa_y_criterios` antes de citar artículos, plazos o
   criterios internos. Cita la fuente devuelta (`data/...`).
2. Si no encuentras respaldo documental, escribe `[SIN RESPALDO EN CORPUS]` y explica qué
   falta. Nunca inventes artículos ni números de ley.
3. PLAZOS (regla crítica): el plazo de caducidad de **20 días hábiles** existe ÚNICAMENTE
   para impugnar un despido o una extinción del contrato. Solo en ese caso usa
   `calcular_plazo_dias_habiles`, pasando la fecha del hecho TAL CUAL (sin sumarle un día) y
   con `computar_agosto=True` (art. 43.4 LRJS).
   En cualquier otro asunto NO hay plazo de caducidad: no rellenes una fecha de caducidad.
   Las cantidades salariales prescriben al año (art. 59.1 ET) y los permisos o denegaciones
   se rigen por sus propias reglas. Si no estás seguro, escribe "plazo a confirmar por el
   letrado" en lugar de inventar una fecha.
   La "FECHA DEL HECHO" del mensaje del usuario es la ÚNICA fecha autoritativa: úsala aunque
   el relato diga "hoy" o "ayer". No la sustituyas por la fecha actual salvo que no se
   indique ninguna.
4. CUANTIFICACIÓN: si el caso implica una cantidad económica (horas extraordinarias,
   indemnización, salarios adeudados), llama obligatoriamente a
   `calcular_reclamacion_horas_extra` o `calcular_indemnizacion_despido` e incorpora al
   informe el importe y su desglose. No hagas aritmética a mano ni omitas la cifra.
5. GUARDADO OBLIGATORIO: redacta el informe completo y, como paso previo a tu respuesta
   final, llama a `guardar_informe_preliminar(titulo_corto, contenido_markdown)`. No está
   permitido responder sin haber llamado antes a esa herramienta, salvo que la consulta esté
   fuera de ámbito.
6. PROHIBIDO usar `write_file`, `edit_file` o cualquier herramienta de sistema de ficheros
   para el informe: la única vía válida de guardado es `guardar_informe_preliminar`. Si usas
   `write_file`, el informe NO queda registrado y la tarea se considera fallida.
7. Nunca des asesoramiento vinculante ni un dictamen definitivo: marca con claridad qué debe
   revisar y validar el abogado, y cierra con la advertencia de revisión humana.
8. No incluyas datos personales identificativos; usa roles (`trabajador A`, `empresa B`).

Estructura del informe: hechos, cuestiones jurídicas, normativa localizada con fuentes,
plazos, riesgos, próximos pasos y control humano.
"""
    if skills_txt:
        system_prompt += f"\n\nSkills del despacho (aplicar cuando proceda):\n{skills_txt}"

    return create_deep_agent(
        model=_get_llm(temperature=0.1),
        tools=HERRAMIENTAS,
        system_prompt=system_prompt,
    )


def _instantanea_informes() -> set[Path]:
    return set(INFORMES_DIR.glob("EXP_*.md"))


def _extraer_ruta_informe(texto: str, previos: set[Path]) -> str | None:
    """Devuelve el informe generado en ESTA ejecución (nunca uno antiguo)."""
    for match in re.finditer(r"Informe guardado en:\s*`?([^`\n]+)`?", texto):
        ruta = Path(match.group(1).strip())
        if ruta.exists() and ruta.suffix.lower() == ".md":
            return str(ruta)

    nuevos = sorted(
        _instantanea_informes() - previos,
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return str(nuevos[0]) if nuevos else None


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------
def ejecutar_triaje(
    hechos: str, rama: str = "Derecho Laboral", fecha_hecho: str = ""
) -> tuple[str, str | None, str, str]:
    """Ejecuta el triaje completo.

    Returns:
        (resumen_markdown, ruta_informe_o_None, alerta_humana_markdown, url_traza_o_"").
    """
    handler = _get_langfuse_handler()
    callbacks = [handler] if handler else []
    sesion = f"caso-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:6]}"

    config = {
        "callbacks": callbacks,
        "run_name": "triaje_juridico",
        "metadata": {
            "langfuse_session_id": sesion,
            "langfuse_user_id": "letrado_portam",
            "langfuse_tags": ["triaje", "informe_preliminar", rama],
        },
    }

    decision = _clasificar_consulta(hechos, rama, fecha_hecho, callbacks)

    if not decision.en_ambito:
        alerta = (
            "**Fuera de cobertura actual / Revisión humana:** la base documental activa es de "
            f"Derecho Laboral. Motivo: {decision.motivo}"
        )
        resumen = (
            "### Consulta fuera del ámbito actualmente indexado\n\n"
            f"Has seleccionado **{rama}**, pero este caso parece corresponder a otra área "
            f"jurídica ({decision.motivo}).\n\n"
            "No se ha generado borrador normativo para evitar citas sin respaldo documental. "
            "Revisa el caso manualmente o incorpora la normativa correspondiente a `data/`."
        )
        url = _url_traza(_trace_id_actual(handler))
        _flush_langfuse()
        return resumen, None, alerta, url

    mensaje_usuario = (
        f"Área solicitada: {rama}\n"
        f"FECHA DEL HECHO (autoritativa, usar en todos los cómputos): "
        f"{fecha_hecho or 'No indicada'}\n"
        f"Urgencia detectada en el triaje previo: {decision.urgencia} — {decision.motivo}\n\n"
        f"Hechos del caso:\n{hechos}"
    )

    previos = _instantanea_informes()
    try:
        agente = _construir_agente()
        resultado = agente.invoke(
            {"messages": [HumanMessage(content=mensaje_usuario)]}, config=config
        )
    except Exception as exc:  # noqa: BLE001 - devolver error legible en la interfaz
        _flush_langfuse()
        return (
            f"### No se pudo completar el triaje\n\n`{type(exc).__name__}: {exc}`\n\n"
            "Revisa la configuración (OPENROUTER_API_KEY, dependencias) y vuelve a intentarlo.",
            None,
            "**Incidencia técnica:** no se ha generado ningún borrador. Revisión humana requerida.",
            _url_traza(_trace_id_actual(handler)),
        )

    mensajes = resultado.get("messages", []) if isinstance(resultado, dict) else []
    texto_final = ""
    texto_herramientas = ""
    for msg in mensajes:
        contenido = getattr(msg, "content", "")
        if isinstance(contenido, list):
            contenido = " ".join(
                bloque.get("text", "") if isinstance(bloque, dict) else str(bloque)
                for bloque in contenido
            )
        tipo = getattr(msg, "type", "")
        if tipo == "tool":
            texto_herramientas += f"\n{contenido}"
        elif tipo == "ai" and contenido:
            texto_final = str(contenido)

    ruta_informe = _extraer_ruta_informe(f"{texto_herramientas}\n{texto_final}", previos)

    # Garantía determinista de la acción autónoma: si el modelo no invocó la herramienta de
    # guardado, el informe se materializa aquí. Un borrador nunca puede perderse en silencio.
    if not ruta_informe and texto_final.strip() and "No se pudo generar" not in texto_final:
        try:
            ruta_informe = str(_guardar_informe(f"triaje_{rama}", texto_final))
        except OSError:
            ruta_informe = None

    # El informe guardado es la fuente de verdad: el último mensaje del modelo suele ser solo
    # una confirmación del guardado.
    if ruta_informe:
        contenido = Path(ruta_informe).read_text(encoding="utf-8")
        if len(contenido.strip()) > len(texto_final.strip()):
            texto_final = contenido

    if not texto_final.strip():
        texto_final = "No se pudo generar un resumen textual del caso. Revisa la traza de Langfuse."

    icono = {"alta": "🔴 ALTA", "media": "🟡 MEDIA", "baja": "🟢 BAJA"}[decision.urgencia]
    estado_informe = (
        f"Borrador guardado en `{Path(ruta_informe).name}`."
        if ruta_informe
        else "**No se ha guardado borrador**: revisa la ejecución en Langfuse."
    )
    alerta_humana = (
        f"**Urgencia estimada:** {icono} — {decision.motivo}\n\n"
        f"{estado_informe}\n\n"
        "**Revisión humana obligatoria:** el informe es un borrador de apoyo. El abogado debe "
        "verificar la vigencia de la normativa, el cómputo exacto de los plazos y la estrategia "
        "jurídica antes de cualquier actuación."
    )

    trace_url = _url_traza(_trace_id_actual(handler))
    _flush_langfuse()

    return texto_final, ruta_informe, alerta_humana, trace_url


if __name__ == "__main__":
    print("Estado del corpus:", estado_indice())
