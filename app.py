from pathlib import Path
import gradio as gr
from dotenv import load_dotenv

load_dotenv()

# Importación flexible por si aún estás montando src/agent.py
try:
    from src.agent import ejecutar_triaje  # Esperado: devuelve (resumen_md, ruta_informe_o_None, alerta_humana_md)
except ImportError:
    ejecutar_triaje = None

BASE_DIR = Path(__file__).resolve().parent
INFORMES_DIR = BASE_DIR / "informes_preliminares"
INFORMES_DIR.mkdir(parents=True, exist_ok=True)


def _fallback_triaje(hechos: str, rama: str, fecha_hecho: str) -> tuple[str, str | None, str]:
    """Respuesta temporal mientras terminas de conectar src/agent.py."""
    resumen = (
        f"### Borrador de triaje preliminar ({rama})\n\n"
        f"**Fecha de referencia:** {fecha_hecho or 'No indicada'}\n\n"
        f"**Hechos resumidos:** {hechos.strip()}\n\n"
        "> *Nota:* `src/agent.py` aún no está conectado o no expone `ejecutar_triaje(hechos, rama, fecha_hecho)`."
    )
    ruta_demo = INFORMES_DIR / "BORRADOR_DEMO.md"
    ruta_demo.write_text(resumen, encoding="utf-8")
    alerta = (
        "**Revisión humana obligatoria:** Verifica vigencia normativa, "
        "cómputo exacto de plazos y estrategia procesal antes de actuar."
    )
    return resumen, str(ruta_demo), alerta


def analizar_caso(hechos: str, rama: str, fecha_hecho: str):
    if not hechos or not hechos.strip():
        raise gr.Error("Introduce los hechos o el resumen del caso antes de generar el informe preliminar.")

    if ejecutar_triaje is not None:
        resumen_md, ruta_informe, alerta_md = ejecutar_triaje(
            hechos=hechos.strip(),
            rama=rama,
            fecha_hecho=(fecha_hecho or "").strip(),
        )
    else:
        resumen_md, ruta_informe, alerta_md = _fallback_triaje(hechos, rama, fecha_hecho)

    contenido_informe = ""
    archivo_descarga = None

    if ruta_informe:
        ruta_path = Path(ruta_informe)
        if ruta_path.exists():
            contenido_informe = ruta_path.read_text(encoding="utf-8")
            archivo_descarga = str(ruta_path)

    if not contenido_informe:
        contenido_informe = resumen_md

    return resumen_md, alerta_md, contenido_informe, archivo_descarga


EJEMPLOS_CASOS = [
    [
        "A un trabajador con contrato indefinido y 4 años de antigüedad le han comunicado hoy por escrito un despido disciplinario alegando bajo rendimiento, sin carta previa ni expediente previo. Quiere saber si puede impugnarlo y qué plazo tiene.",
        "Derecho Laboral",
        "2026-11-23",
    ],
    [
        "Un empleado lleva dos semanas de baja médica por incapacidad temporal y la empresa le exige acudir a una reunión presencial o le descuenta horas del finiquito por no haber preavisado una ausencia médica.",
        "Derecho Laboral",
        "2026-11-20",
    ],
    [
        "Un inquilino nos consulta porque el casero quiere subirle la renta un 12% este mes en un contrato de vivienda habitual firmado hace dos años.",
        "Civil / Arrendamientos (próxima fase)",
        "2026-11-23",
    ],
]

with gr.Blocks(title="PORTAM & Asociados Abogados — Asistente Jurídico") as demo:
    gr.Markdown(
        """
        # PORTAM & Asociados Abogados
        ### Asistente de Triaje Jurídico e Informes Preliminares (RAG + Agente + Human-in-the-Loop)
        Introduce los hechos del caso para localizar normativa aplicable, detectar plazos críticos y generar un **informe preliminar** de trabajo antes del estudio jurídico detallado.
        """
    )

    with gr.Row():
        with gr.Column(scale=1):
            rama_input = gr.Dropdown(
                choices=[
                    "Derecho Laboral",
                    "Civil / Arrendamientos (próxima fase)",
                    "Consumo / Mercantil (próxima fase)",
                ],
                value="Derecho Laboral",
                label="Área jurídica",
            )
            fecha_input = gr.Textbox(
                label="Fecha clave del hecho (opcional, YYYY-MM-DD)",
                placeholder="Ej. 2026-11-23",
            )
            hechos_input = gr.Textbox(
                label="Hechos del caso / consulta del cliente",
                lines=8,
                placeholder="Describe aquí los hechos relevantes, fechas, tipo de contrato o situación...",
            )

            with gr.Row():
                btn_limpiar = gr.ClearButton(
                    components=[hechos_input, fecha_input],
                    value="Limpiar",
                )
                btn_analizar = gr.Button(
                    "Generar informe preliminar",
                    variant="primary",
                )

            gr.Examples(
                examples=EJEMPLOS_CASOS,
                inputs=[hechos_input, rama_input, fecha_input],
                label="Casos de prueba rápidos",
            )

        with gr.Column(scale=1):
            alerta_output = gr.Markdown(
                value="**Supervisión humana:** El agente prepara un borrador de triaje; la validación jurídica final corresponde siempre al abogado.",
                label="Control de urgencia y revisión humana",
            )
            resumen_output = gr.Markdown(
                value="*Aquí aparecerá el resumen del análisis y la normativa consultada.*",
                label="Resumen de triaje",
            )

    with gr.Accordion("Ver / descargar borrador del informe preliminar (.md)", open=True):
        informe_md_output = gr.Code(
            label="Contenido del informe generado",
            language="markdown",
            lines=16,
        )
        archivo_output = gr.File(label="Descargar informe (.md)")

    btn_analizar.click(
        fn=analizar_caso,
        inputs=[hechos_input, rama_input, fecha_input],
        outputs=[resumen_output, alerta_output, informe_md_output, archivo_output],
    )

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860)