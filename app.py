"""Interfaz Gradio del asistente jurídico de PORTAM & Asociados.

Ejecución local:
    python app.py
Despliegue:
    Render (Docker, ver render.yaml)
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

BASE_DIR = Path(__file__).resolve().parent
INFORMES_DIR = BASE_DIR / "informes_preliminares"
INFORMES_DIR.mkdir(parents=True, exist_ok=True)

# Tema minimalista: paleta neutra, tipografía limpia, bordes finos y sin sombras.
TEMA = gr.themes.Base(
    primary_hue=gr.themes.colors.slate,
    secondary_hue=gr.themes.colors.slate,
    neutral_hue=gr.themes.colors.slate,
    font=["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
    radius_size=gr.themes.sizes.radius_sm,
)

CSS = """
footer { display: none !important; }
.gradio-container { width: 100% !important; max-width: 1060px !important; margin: 0 auto !important; }
.gradio-container main { max-width: none !important; }

/* Encabezado */
#portam-header { border: none !important; background: transparent !important; padding: 0 !important; }
#portam-header h1 {
    font-size: 1.45rem !important;
    font-weight: 600 !important;
    letter-spacing: -0.02em !important;
    margin: 0 0 0.35rem 0 !important;
}
#portam-header p { color: #64748b !important; font-size: 0.95rem !important; margin: 0 !important; }

/* Bloques planos: sin sombras ni tarjetas recargadas */
.block, .form { box-shadow: none !important; }
.gradio-container .block { border: none !important; background: transparent !important; }

/* Etiquetas discretas */
.gradio-container label > span {
    color: #64748b !important;
    font-size: 0.78rem !important;
    font-weight: 500 !important;
}

/* Campos de entrada */
.gradio-container input,
.gradio-container textarea,
.gradio-container select {
    border: 1px solid #e2e8f0 !important;
    border-radius: 8px !important;
    box-shadow: none !important;
}
.gradio-container input:focus,
.gradio-container textarea:focus {
    border-color: #94a3b8 !important;
    box-shadow: none !important;
    outline: none !important;
}

/* Botones */
.gradio-container button {
    border-radius: 8px !important;
    box-shadow: none !important;
    font-weight: 500 !important;
}
.gradio-container button.primary { background: #0f172a !important; border-color: #0f172a !important; }
.gradio-container button.primary:hover { background: #1e293b !important; }

/* Área jurídica: control segmentado */
.portam-segmento { border: none !important; background: transparent !important; padding: 0 !important; }
.portam-segmento .wrap:not(.hide) {
    display: flex !important;
    gap: 4px;
    padding: 4px;
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}
.portam-segmento label {
    flex: 1 1 0;
    display: flex !important;
    align-items: center;
    justify-content: center;
    padding: 7px 6px;
    margin: 0 !important;
    border-radius: 7px;
    color: #475569;
    font-size: 0.8rem;
    font-weight: 500;
    cursor: pointer;
    position: relative;
    transition: background 0.15s ease, color 0.15s ease;
}
.portam-segmento label:hover { color: #0f172a; }
.portam-segmento label.selected {
    background: #0f172a;
    color: #ffffff;
    font-weight: 600;
    box-shadow: none;
}
.portam-segmento label.selected span { color: #ffffff !important; }
.portam-segmento label input {
    position: absolute;
    width: 1px;
    height: 1px;
    opacity: 0;
    pointer-events: none;
}
.portam-segmento .label-content,
.portam-fecha .label-content {
    display: flex !important;
    flex-direction: column !important;
    align-items: flex-start !important;
}
.portam-segmento .label-content > div,
.portam-fecha .label-content > div { margin-top: 2px; }

/* Selector de fecha */
.portam-fecha .timebox { border: none !important; background: transparent !important; }
.portam-fecha input.time {
    border: 1px solid #e2e8f0 !important;
    border-radius: 8px !important;
    padding: 0.55rem 0.75rem !important;
}

/* Panel de resultados */
#portam-panel .prose { font-size: 0.9rem; }

/* Texto secundario (estado del sistema) */
.portam-muted, .portam-muted * { color: #94a3b8 !important; font-size: 0.8rem !important; }
.portam-muted p { margin: 0 !important; }
"""


def _estado_corpus_md() -> str:
    try:
        estado = estado_indice()
    except Exception as exc:  # noqa: BLE001
        return f"Corpus no disponible: `{exc}`"
    indice = "creado" if estado["indexado"] else "pendiente de crear"
    return (
        f"Corpus: {estado['documentos']} documentos · {estado['fragmentos']} fragmentos · "
        f"índice vectorial {indice}"
    )


def _estado_servicios_md() -> str:
    llm = (
        "OpenRouter conectado"
        if os.getenv("OPENROUTER_API_KEY")
        else "OpenRouter sin configurar (falta OPENROUTER_API_KEY)"
    )
    if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
        trazas = "Langfuse activo"
    else:
        trazas = "Langfuse sin configurar (la app funciona, pero no se trazan ejecuciones)"
    return f"{llm} · {trazas}"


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
    """Traduce la respuesta del agente a los componentes de Gradio.

    Durante la revisión, el borrador se muestra en el panel principal (donde están los
    botones de aprobación) y la sección inferior permanece oculta. Tras aprobar, el panel
    principal solo confirma la acción y el informe completo aparece una única vez abajo.
    """
    estado = resultado.get("estado", "info")
    pendiente = estado == "pendiente"
    aprobado = estado == "aprobado"
    ruta = resultado.get("ruta_informe")
    archivo_descarga = None
    contenido = ""

    if aprobado:
        contenido = resultado.get("borrador") or ""
        if ruta:
            ruta_path = Path(ruta)
            if ruta_path.exists():
                archivo_descarga = str(ruta_path)
                if not contenido:
                    contenido = ruta_path.read_text(encoding="utf-8")
        principal = (
            "#### Informe aprobado y guardado\n\n"
            "El borrador completo está disponible en el panel inferior. "
            "También puedes descargarlo en Markdown."
        )
        if not ruta:
            principal = (
                "#### Informe aprobado\n\n"
                "No se pudo escribir el fichero. Revisa los permisos de "
                "`informes_preliminares/`."
            )
    else:
        principal = resultado.get("resumen", "")
        borrador = resultado.get("borrador") or ""
        if pendiente and borrador and borrador not in principal:
            # Errores al aprobar: se mantiene el aviso y debajo el borrador para reintentar.
            principal = f"{principal}\n\n---\n\n{borrador}"

    if resultado.get("trace_url"):
        traza_md = f"[Abrir traza en Langfuse]({resultado['trace_url']})"
    elif pendiente:
        traza_md = "_La traza se publicará en Langfuse al resolver la aprobación._"
    else:
        traza_md = "_Trazas no configuradas (define LANGFUSE_PUBLIC_KEY y LANGFUSE_SECRET_KEY)._"

    return (
        resultado.get("sesion", ""),
        principal,
        resultado.get("alerta", ""),
        traza_md,
        contenido,
        archivo_descarga,
        gr.update(visible=pendiente),
        gr.update(visible=aprobado),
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
            fecha_hecho=str(fecha_hecho or "").strip()[:10],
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


with gr.Blocks(title="PORTAM & Asociados — Asistente Jurídico", theme=TEMA, css=CSS) as demo:
    gr.Markdown(
        "# PORTAM & Asociados Abogados\n"
        "Triaje jurídico e informes preliminares. Describe los hechos y el agente localiza la "
        "normativa aplicable, calcula plazos e importes y **prepara un borrador que apruebas "
        "antes de que se guarde**. Nunca sustituye el criterio profesional.",
        elem_id="portam-header",
    )
    sesion_state = gr.State("")

    with gr.Row():
        with gr.Column(scale=1, min_width=360):
            rama_input = gr.Radio(
                choices=[
                    ("Laboral", "Derecho Laboral"),
                    ("Arrendamientos", "Civil / Arrendamientos (fuera de ámbito)"),
                    ("Mercantil", "Consumo / Mercantil (fuera de ámbito)"),
                ],
                value="Derecho Laboral",
                label="Área jurídica",
                info="Solo el Derecho Laboral está cubierto por el corpus actual.",
                elem_classes=["portam-segmento"],
            )
            fecha_input = gr.DateTime(
                label="Fecha clave del hecho",
                info="Fecha del despido, de la comunicación o del devengo.",
                include_time=False,
                type="string",
                elem_classes=["portam-fecha"],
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
                btn_generar = gr.Button("Preparar borrador", variant="primary")

        with gr.Column(scale=1, min_width=360, elem_id="portam-panel"):
            alerta_output = gr.Markdown(
                value=(
                    "*El aviso de urgencia y de revisión humana aparecerá aquí. El agente "
                    "prepara el borrador y se pausa antes de guardarlo; el visto bueno final "
                    "corresponde siempre al letrado.*"
                ),
                label="Urgencia y revisión humana",
            )
            resumen_output = gr.Markdown(
                value="*Aquí aparecerá el borrador para que lo revises antes de aprobarlo.*",
                label="Borrador y estado del triaje",
            )
            traza_output = gr.Markdown(
                value="_La traza de la ejecución aparecerá aquí._",
                label="Observabilidad",
            )

            with gr.Group(visible=False) as aprobacion_group:
                gr.Markdown(
                    "#### Aprobación humana requerida\n"
                    "El borrador está preparado pero **no se ha guardado**. Decide como "
                    "letrado responsable:"
                )
                motivo_input = gr.Textbox(
                    label="Motivo del rechazo (opcional)",
                    placeholder="Ej. falta citar el convenio colectivo aplicable…",
                    lines=2,
                )
                with gr.Row():
                    btn_rechazar = gr.Button("Rechazar borrador")
                    btn_aprobar = gr.Button("Aprobar y guardar", variant="primary")

    gr.Examples(
        examples=EJEMPLOS_CASOS,
        inputs=[hechos_input, rama_input, fecha_input],
        label="Casos de ejemplo",
    )

    with gr.Accordion(
        "Informe aprobado — ver / descargar (.md)",
        open=True,
        visible=False,
    ) as informe_group:
        informe_md_output = gr.Markdown(
            label="Contenido del informe aprobado",
            value="",
        )
        archivo_output = gr.DownloadButton(
            "Descargar informe (.md)",
            value=None,
            variant="secondary",
        )

    with gr.Accordion("Estado del sistema", open=False):
        estado_corpus = gr.Markdown(_estado_corpus_md(), elem_classes=["portam-muted"])
        gr.Markdown(_estado_servicios_md(), elem_classes=["portam-muted"])

    salidas_flujo = [
        sesion_state,
        resumen_output,
        alerta_output,
        traza_output,
        informe_md_output,
        archivo_output,
        aprobacion_group,
        informe_group,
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


if __name__ == "__main__":
    demo.queue(default_concurrency_limit=2).launch(
        server_name="0.0.0.0",
        server_port=int(os.getenv("PORT", os.getenv("GRADIO_SERVER_PORT", "7860"))),
    )
