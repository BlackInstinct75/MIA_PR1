from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from deepagents import create_deep_agent
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
INFORMES_DIR = BASE_DIR / "informes_preliminares"
INFORMES_DIR.mkdir(parents=True, exist_ok=True)
SKILLS_DIR = BASE_DIR / "skills"

# Importación opcional de tu RAG real si ya creaste src/rag.py
try:
    from src.rag import buscar_en_base_documental as _rag_search_fn
except ImportError:
    _rag_search_fn = None


class DecisionTriaje(BaseModel):
    en_ambito: bool = Field(
        description="True si la consulta encaja en el ámbito jurídico soportado actualmente (principalmente Derecho Laboral)."
    )
    urgencia: Literal["alta", "media", "baja"] = Field(
        description="Alta si hay plazos perentorios inminentes (p. ej. despido, caducidad de 20 días hábiles o situación crítica)."
    )
    motivo: str = Field(description="Breve justificación de la clasificación y de si requiere revisión humana urgente.")


def _get_llm(temperature: float = 0.1) -> ChatOpenAI:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("Falta OPENROUTER_API_KEY en el entorno o en el archivo .env.")

    model_name = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
    return ChatOpenAI(
        model=model_name,
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
        temperature=temperature,
    )


def _get_langfuse_handler():
    """Devuelve el CallbackHandler de Langfuse si las credenciales están configuradas."""
    if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
        try:
            from langfuse.langchain import CallbackHandler  # Langfuse v3+

            return CallbackHandler()
        except Exception:
            return None
    return None


def _cargar_skills_texto() -> str:
    """Lee archivos .md en skills/ para inyectar reglas de estilo y triaje si existen."""
    if not SKILLS_DIR.exists():
        return ""
    partes: list[str] = []
    for ruta in sorted(SKILLS_DIR.glob("*.md")):
        partes.append(f"### Skill: {ruta.stem}\n{ruta.read_text(encoding='utf-8').strip()}")
    return "\n\n".join(partes)


def _slugify(texto: str) -> str:
    limpio = re.sub(r"[^a-zA-Z0-9_-]+", "_", texto.strip().lower()).strip("_")
    return limpio[:40] or "consulta_laboral"


@tool
def buscar_normativa_y_criterios(consulta: str) -> str:
    """Busca normativa aplicable (p. ej. Estatuto de los Trabajadores) y criterios internos de PORTAM & Asociados."""
    if _rag_search_fn is not None:
        return str(_rag_search_fn(consulta))

    # Fallback local por si aún no has creado src/rag.py
    data_dir = BASE_DIR / "data"
    if data_dir.exists():
        hallazgos: list[str] = []
        palabras = [p.lower() for p in re.findall(r"\w{4,}", consulta)]
        for md_file in data_dir.rglob("*.md"):
            contenido = md_file.read_text(encoding="utf-8")
            score = sum(1 for p in palabras if p in contenido.lower())
            if score > 0:
                hallazgos.append(f"[{md_file.relative_to(BASE_DIR)}]\n{contenido[:1500]}")
        if hallazgos:
            return "\n\n---\n\n".join(hallazgos[:3])

    return (
        "No hay índice vectorial inicializado aún. Resume los hechos y señala expresamente "
        "que el abogado debe verificar el texto consolidado del Estatuto de los Trabajadores "
        "y los protocolos internos de PORTAM & Asociados."
    )


@tool
def calcular_plazo_dias_habiles(fecha_inicio_iso: str, dias_habiles: int = 20) -> str:
    """Calcula una fecha estimada sumando días hábiles (excluyendo sábados y domingos) desde YYYY-MM-DD."""
    try:
        actual = date.fromisoformat(fecha_inicio_iso.strip())
    except ValueError:
        return f"Fecha no válida ('{fecha_inicio_iso}'). Usa formato YYYY-MM-DD para el cálculo."

    restantes = max(1, dias_habiles)
    cursor = actual
    while restantes > 0:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:  # Lunes=0 .. Viernes=4
            restantes -= 1

    return (
        f"Fecha inicial: {actual.isoformat()} | Días hábiles computados: {dias_habiles} "
        f"(sin contar sábados ni domingos; festivos locales/nacionales y días inhábiles procesales "
        f"deben revisarse manualmente) -> Fecha estimada: {cursor.isoformat()}."
    )


@tool
def guardar_informe_preliminar(titulo_corto: str, contenido_markdown: str) -> str:
    """Guarda el borrador de informe preliminar en informes_preliminares/ y devuelve la ruta exacta."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre = f"EXP_{timestamp}_{_slugify(titulo_corto)}.md"
    ruta = INFORMES_DIR / nombre
    ruta.write_text(contenido_markdown.strip() + "\n", encoding="utf-8")
    return f"Informe guardado en: {ruta}"


def _clasificar_consulta(hechos: str, rama: str, fecha_hecho: str, callbacks: list) -> DecisionTriaje:
    """Modelo de decisión previo para evaluar ámbito y urgencia."""
    llm = _get_llm(temperature=0.0).with_structured_output(DecisionTriaje)
    prompt = (
        "Clasifica la siguiente consulta jurídica para el bufete PORTAM & Asociados Abogados.\n"
        "Actualmente la base documental principal es Derecho Laboral (Estatuto de los Trabajadores).\n"
        "Si la consulta trata claramente de otra rama (p. ej., alquileres urbanos, herencias, penal) "
        "sin base laboral, marca en_ambito=False.\n"
        "Marca urgencia='alta' si hay despido, extinción, sanción grave o fecha reciente con plazo de caducidad.\n\n"
        f"Rama seleccionada en UI: {rama}\n"
        f"Fecha del hecho: {fecha_hecho or 'No indicada'}\n"
        f"Hechos: {hechos}"
    )
    config = {"callbacks": callbacks} if callbacks else {}
    return llm.invoke([HumanMessage(content=prompt)], config=config)


def _construir_agente():
    skills_txt = _cargar_skills_texto()
    system_prompt = (
        "Eres el asistente de triaje jurídico e informes preliminares de PORTAM & Asociados Abogados.\n"
        "Tu función es preparar un informe preliminar claro y estructurado para el abogado antes de su "
        "estudio profundo de la normativa.\n\n"
        "Reglas obligatorias:\n"
        "1. Llama siempre a `buscar_normativa_y_criterios` antes de citar artículos o criterios internos.\n"
        "2. Si hay una fecha de hecho y un posible plazo en días hábiles (como 20 días hábiles en despidos), "
        "usa `calcular_plazo_dias_habiles`.\n"
        "3. Llama siempre a `guardar_informe_preliminar` para dejar guardado el borrador `.md` del caso.\n"
        "4. Nunca des asesoramiento vinculante ni redactes dictámenes definitivos: marca con claridad qué "
        "debe revisar y validar el abogado.\n"
        "5. Si falta información en la base documental, dilo abiertamente sin inventar artículos."
    )
    if skills_txt:
        system_prompt += f"\n\nInstrucciones de skills cargadas:\n{skills_txt}"

    return create_deep_agent(
        model=_get_llm(temperature=0.1),
        tools=[
            buscar_normativa_y_criterios,
            calcular_plazo_dias_habiles,
            guardar_informe_preliminar,
        ],
        system_prompt=system_prompt,
    )


def _extraer_ruta_informe(texto: str) -> str | None:
    match = re.search(r"Informe guardado en:\s*(.+)", texto)
    if match:
        ruta_limpia = match.group(1).strip().strip("`")
        if Path(ruta_limpia).exists():
            return ruta_limpia

    # Fallback: último archivo creado en informes_preliminares/
    archivos = sorted(INFORMES_DIR.glob("EXP_*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    return str(archivos[0]) if archivos else None


def ejecutar_triaje(hechos: str, rama: str = "Derecho Laboral", fecha_hecho: str = "") -> tuple[str, str | None, str]:
    """Punto de entrada invocado por app.py. Devuelve (resumen_md, ruta_informe_o_None, alerta_humana_md)."""
    handler = _get_langfuse_handler()
    callbacks = [handler] if handler else []

    decision = _clasificar_consulta(hechos, rama, fecha_hecho, callbacks)

    if not decision.en_ambito:
        alerta = (
            "**Fuera de cobertura actual / Revisión humana:** La base documental activa corresponde a "
            f"Derecho Laboral. Motivo: {decision.motivo}"
        )
        resumen = (
            "### Consulta fuera del ámbito actualmente indexado\n\n"
            f"Has seleccionado **{rama}**, pero este caso parece corresponder a otra área jurídica "
            f"({decision.motivo}).\n\n"
            "No he generado borrador normativo para evitar citas sin respaldo documental. "
            "Revisa el caso manualmente o incorpora la normativa correspondiente a `data/`."
        )
        return resumen, None, alerta

    agente = _construir_agente()
    mensaje_usuario = (
        f"Área solicitada: {rama}\n"
        f"Fecha del hecho: {fecha_hecho or 'No indicada'}\n"
        f"Urgencia detectada en triaje previo: {decision.urgencia}\n\n"
        f"Hechos del caso:\n{hechos}"
    )

    config = {"callbacks": callbacks} if callbacks else {}
    resultado = agente.invoke({"messages": [HumanMessage(content=mensaje_usuario)]}, config=config)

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

    if not texto_final:
        texto_final = "No se pudo generar un resumen textual del caso."

    ruta_informe = _extraer_ruta_informe(f"{texto_herramientas}\n{texto_final}")

    icono_urgencia = "🔴 ALTA" if decision.urgencia == "alta" else ("🟡 MEDIA" if decision.urgencia == "media" else "🟢 BAJA")
    alerta_humana = (
        f"**Urgencia estimada:** {icono_urgencia} — {decision.motivo}\n\n"
        "**Revisión humana obligatoria:** El informe preliminar es un borrador de apoyo. "
        "El abogado debe verificar la vigencia de la normativa, los plazos exactos y la estrategia jurídica."
    )

    return texto_final, ruta_informe, alerta_humana