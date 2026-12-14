"""Interfaz Gradio del asistente jurídico de PORTAM & Asociados.

Ejecución local:
    python app.py
Despliegue:
    Hugging Face Spaces (SDK Gradio, app_file: app.py)
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

import gradio as gr
from dotenv import load_dotenv

load_dotenv()

# Importación directa: si falta una dependencia, la app debe fallar de forma visible,
# nunca simular un informe. Ver README §"Solución de problemas".
from src.agent import decidir_triaje, estado_indice, iniciar_triaje
from src.rag import indexar_base_documental

BASE_DIR = Path(__file__).resolve().parent
INFORMES_DIR = BASE_DIR / "informes_preliminares"
INFORMES_DIR.mkdir(parents=True, exist_ok=True)
VIDEO_DEMO = BASE_DIR / "assets" / "demo_portam.mp4"


def _estado_corpus_md() -> str:
    try:
        estado = estado_indice()
    except Exception as exc:  # noqa: BLE001
        return f"⚠️ No se pudo consultar el corpus: `{exc}`"
    icono = "✅" if estado["fragmentos"] else "⚠️"
    return (
        f"{icono} **Corpus:** {estado['documentos']} documentos · "
        f"{estado['fragmentos']} fragmentos · "
        f"índice vectorial {'creado' if estado['indexado'] else 'pendiente de crear'}"
    )


def _estado_servicios_md() -> str:
    llm = "✅ OpenRouter" if os.getenv("OPENROUTER_API_KEY") else "❌ sin OPENROUTER_API_KEY"
    if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
        trazas = "✅ Langfuse"
    else:
        trazas = "⚠️ Langfuse sin configurar (la app funciona, pero no se trazan ejecuciones)"
    return f"**Servicios:** {llm} · {trazas}"


hoy = date.today()
HACE_2_DIAS = (hoy - timedelta(days=2)).isoformat()
HACE_5_DIAS = (hoy - timedelta(days=5)).isoformat()
HACE_9_DIAS = (hoy - timedelta(days=9)).isoformat()

EJEMPLOS_CASOS = [
    [
        "A un trabajador con contrato indefinido y 4 años de antigüedad le han comunicado un "
        "despido disciplinario por escrito alegando bajo rendimiento, sin carta previa ni "
        "expediente previo. Quiere saber si puede impugnarlo y qué plazo tiene.",
        "Derecho Laboral",
        HACE_2_DIAS,
    ],
    [
        "Un empleado lleva dos semanas de baja médica por incapacidad temporal y la empresa le "
        "exige acudir a una reunión presencial o le descuenta horas del finiquito por no haber "
        "preavisado la ausencia médica.",
        "Derecho Laboral",
        HACE_5_DIAS,
    ],
    [
        "Una trabajadora con contrato indefinido y 12 años de antigüedad, con salario bruto anual "
        "de 34.000 euros, ha recibido una carta de despido objetivo por causas organizativas con "
        "efectos inmediatos, sin preaviso y sin indemnización. Quiere saber qué puede reclamar.",
        "Derecho Laboral",
        HACE_2_DIAS,
    ],
    [
        "Un trabajador reclama 46 horas extraordinarias impagadas de los últimos ocho meses, "
        "valoradas a 18 euros la hora ordinaria, con un recargo del 50 % fijado en convenio. "
        "¿Cuánto puede reclamar y hasta cuándo puede hacerlo?",
        "Derecho Laboral",
        HACE_9_DIAS,
    ],
    [
        "Un inquilino consulta porque el casero quiere subirle la renta un 12 % este mes en un "
        "contrato de vivienda habitual firmado hace dos años.",
        "Civil / Arrendamientos (fuera de ámbito)",
        HACE_2_DIAS,
    ],
]


def _resultado_ui(resultado: dict):
    """Traduce la respuesta del agente a los componentes de Gradio."""
    ruta = resultado.get("ruta_informe")
    archivo_descarga = None
    contenido = resultado.get("borrador") or ""

    if ruta:
        ruta_path = Path(ruta)
        if ruta_path.exists():
            archivo_descarga = str(ruta_path)
            if not contenido:
                contenido = ruta_path.read_text(encoding="utf-8")
    if not contenido:
        contenido = resultado.get("resumen", "")

    if resultado.get("trace_url"):
        traza_md = f"[Abrir traza en Langfuse]({resultado['trace_url']})"
    elif resultado.get("pendiente"):
        traza_md = "_La traza se publicará en Langfuse al resolver la aprobación._"
    else:
        traza_md = "_Trazas no configuradas (define LANGFUSE_PUBLIC_KEY y LANGFUSE_SECRET_KEY)._"

    return (
        resultado.get("sesion", ""),
        resultado.get("resumen", ""),
        resultado.get("alerta", ""),
        traza_md,
        contenido,
        archivo_descarga,
        gr.update(visible=bool(resultado.get("pendiente"))),
        _estado_corpus_md(),
    )


def generar_borrador(hechos: str, rama: str, fecha_hecho: str):
    if not hechos or not hechos.strip():
        raise gr.Error("Introduce los hechos o el resumen del caso antes de generar el borrador.")

    if len(hechos.strip()) < 25:
        raise gr.Error("Describe los hechos con algo más de detalle (mínimo ~25 caracteres).")

    try:
        resultado = iniciar_triaje(
            hechos=hechos.strip(),
            rama=rama,
            fecha_hecho=(fecha_hecho or "").strip(),
        )
    except Exception as exc:  # noqa: BLE001 - mostrar el fallo, no ocultarlo
        raise gr.Error(
            f"No se pudo ejecutar el agente ({type(exc).__name__}: {exc}). "
            "Revisa OPENROUTER_API_KEY y las dependencias instaladas."
        ) from exc

    return _resultado_ui(resultado)


def aprobar_borrador(sesion: str, _motivo: str = ""):
    if not sesion:
        raise gr.Error("No hay ningún borrador pendiente de aprobación.")
    try:
        resultado = decidir_triaje(sesion, aprobar=True)
    except Exception as exc:  # noqa: BLE001
        raise gr.Error(
            f"No se pudo aprobar el borrador ({type(exc).__name__}: {exc})."
        ) from exc
    return _resultado_ui(resultado)


def rechazar_borrador(sesion: str, motivo: str = ""):
    if not sesion:
        raise gr.Error("No hay ningún borrador pendiente que rechazar.")
    try:
        resultado = decidir_triaje(sesion, aprobar=False, motivo=motivo or "")
    except Exception as exc:  # noqa: BLE001
        raise gr.Error(
            f"No se pudo rechazar el borrador ({type(exc).__name__}: {exc})."
        ) from exc
    return _resultado_ui(resultado)


def indexar(progreso=gr.Progress()):
    progreso(0.1, desc="Leyendo corpus…")
    try:
        n = indexar_base_documental(forzar=True)
    except Exception as exc:  # noqa: BLE001
        raise gr.Error(f"No se pudo indexar: {exc}") from exc
    progreso(1.0, desc="Listo")
    if n == 0:
        raise gr.Error("No hay documentos en data/. Añade el corpus antes de indexar.")
    gr.Info(f"Corpus indexado: {n} fragmentos.")
    return _estado_corpus_md()


with gr.Blocks(title="PORTAM & Asociados — Asistente Jurídico", theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """
        # PORTAM & Asociados Abogados
        ### Asistente de triaje jurídico e informes preliminares
        **RAG + Agente DeepAgents + Skills + Langfuse + Human-in-the-Loop real**

        Introduce los hechos del caso para localizar normativa aplicable, detectar plazos
        críticos y generar un **borrador de informe preliminar**. El agente **se detiene antes
        de guardar**: el letrado revisa el borrador y lo aprueba o rechaza. Nunca sustituye el
        criterio profesional.
        """
    )
    sesion_state = gr.State("")
    estado_corpus = gr.Markdown(_estado_corpus_md())
    gr.Markdown(_estado_servicios_md())

    with gr.Row():
        with gr.Column(scale=1):
            rama_input = gr.Dropdown(
                choices=[
                    "Derecho Laboral",
                    "Civil / Arrendamientos (fuera de ámbito)",
                    "Consumo / Mercantil (fuera de ámbito)",
                ],
                value="Derecho Laboral",
                label="Área jurídica",
            )
            fecha_input = gr.Textbox(
                label="Fecha clave del hecho (YYYY-MM-DD)",
                placeholder="Ej. 2026-11-23",
            )
            hechos_input = gr.Textbox(
                label="Hechos del caso / consulta del letrado",
                lines=9,
                placeholder=(
                    "Describe los hechos relevantes, fechas, tipo de contrato, antigüedad, "
                    "salario… Sustituye nombres reales por roles (trabajador A, empresa B)."
                ),
            )

            with gr.Row():
                btn_limpiar = gr.ClearButton(
                    components=[hechos_input, fecha_input],
                    value="Limpiar",
                )
                btn_generar = gr.Button("1. Preparar borrador", variant="primary")

            gr.Examples(
                examples=EJEMPLOS_CASOS,
                inputs=[hechos_input, rama_input, fecha_input],
                label="Casos de prueba rápidos",
            )

            with gr.Accordion("Estado del sistema y mantenimiento", open=False):
                gr.Markdown(
                    "El índice vectorial se reconstruye automáticamente cuando cambia el "
                    "corpus. Usa el botón solo si actualizas `data/` y quieres forzar el "
                    "reindexado (consume tokens de embeddings)."
                )
                btn_indexar = gr.Button("Reindexar corpus")
                estado_indexado = gr.Markdown()

        with gr.Column(scale=1):
            alerta_output = gr.Markdown(
                value=(
                    "**HITL activo:** el agente prepara el borrador y se pausa antes de "
                    "guardarlo. La validación jurídica y el visto bueno final corresponden "
                    "siempre al letrado."
                ),
                label="Urgencia y revisión humana",
            )
            traza_output = gr.Markdown(
                value="_La traza de la ejecución aparecerá aquí._",
                label="Observabilidad",
            )
            resumen_output = gr.Markdown(
                value="*Aquí aparecerá el resumen del triaje y la normativa consultada.*",
                label="Resumen de triaje",
            )

            with gr.Group(visible=False) as aprobacion_group:
                gr.Markdown(
                    "### ⏸️ Aprobación humana requerida\n"
                    "El agente ha preparado el borrador pero **no lo ha guardado**. "
                    "Decide como letrado responsable:"
                )
                motivo_input = gr.Textbox(
                    label="Motivo del rechazo (opcional)",
                    placeholder="Ej. falta citar el convenio colectivo aplicable…",
                    lines=2,
                )
                with gr.Row():
                    btn_rechazar = gr.Button("🚫 Rechazar borrador", variant="stop")
                    btn_aprobar = gr.Button("✅ Aprobar y guardar", variant="primary")

    with gr.Accordion("Ver / descargar borrador del informe preliminar (.md)", open=True):
        informe_md_output = gr.Code(
            label="Contenido del informe generado",
            language="markdown",
            lines=18,
        )
        archivo_output = gr.File(label="Descargar informe (.md)")

    with gr.Accordion("Vídeo de demostración (≈29 s)", open=False):
        if VIDEO_DEMO.exists():
            gr.Video(
                value=str(VIDEO_DEMO),
                label="Flujo completo: preparar borrador → aprobar → guardar",
            )
        else:
            gr.Markdown(
                "_Vídeo no incluido en esta copia. Genera uno con "
                "`python -m scripts.grabar_demo`._"
            )

    salidas_flujo = [
        sesion_state,
        resumen_output,
        alerta_output,
        traza_output,
        informe_md_output,
        archivo_output,
        aprobacion_group,
        estado_corpus,
    ]

    btn_generar.click(
        fn=generar_borrador,
        inputs=[hechos_input, rama_input, fecha_input],
        outputs=salidas_flujo,
    )
    btn_aprobar.click(
        fn=aprobar_borrador,
        inputs=[sesion_state, motivo_input],
        outputs=salidas_flujo,
    )
    btn_rechazar.click(
        fn=rechazar_borrador,
        inputs=[sesion_state, motivo_input],
        outputs=salidas_flujo,
    )
    btn_indexar.click(fn=indexar, outputs=[estado_indexado])


if __name__ == "__main__":
    demo.queue(default_concurrency_limit=2).launch(
        server_name="0.0.0.0",
        server_port=int(os.getenv("PORT", os.getenv("GRADIO_SERVER_PORT", "7860"))),
    )
