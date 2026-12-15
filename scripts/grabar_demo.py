"""Graba una demostración real de la interfaz con Playwright.

Arranca la app aparte (o indica --url), abre el navegador, rellena un caso, espera la
aprobación humana, aprueba el guardado y graba el vídeo. Convierte el resultado a MP4 con
ffmpeg si está disponible.

Requisitos (solo para grabar, no para desplegar):
    pip install -r requirements-dev.txt
    playwright install chromium

Uso:
    python app.py                         # en otra terminal
    python -m scripts.grabar_demo
    python -m scripts.grabar_demo --url http://127.0.0.1:7860 --acelerar 2
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

CASO = (
    "Un trabajador con contrato indefinido y 4 años de antigüedad ha recibido un despido "
    "disciplinario por escrito alegando bajo rendimiento, sin carta previa ni expediente. "
    "Quiere saber si puede impugnarlo, qué plazo tiene y cuánto le correspondería."
)
FECHA = "2026-11-23"


def _a_mp4(webm: Path, destino: Path, acelerar: float) -> None:
    if not shutil.which("ffmpeg"):
        print(f"ffmpeg no está instalado; el vídeo queda en: {webm}")
        return

    filtros = ["scale=trunc(iw/2)*2:trunc(ih/2)*2"]
    if acelerar > 1:
        filtros.append(f"setpts=PTS/{acelerar}")
    comando = [
        "ffmpeg",
        "-y",
        "-i",
        str(webm),
        "-vf",
        ",".join(filtros),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(destino),
    ]
    subprocess.run(comando, check=True)
    print(f"Vídeo MP4: {destino}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Graba la demo de la interfaz Gradio.")
    parser.add_argument("--url", default="http://127.0.0.1:7860", help="URL de la app.")
    parser.add_argument(
        "--salida",
        default=str(BASE_DIR / "demo_portam.mp4"),
        help="Fichero MP4 de salida.",
    )
    parser.add_argument(
        "--acelerar",
        type=float,
        default=1.0,
        help="Factor de velocidad del vídeo final (2 = el doble de rápido).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Segundos máximos de espera a que el agente prepare el borrador.",
    )
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # noqa: BLE001
        raise SystemExit(
            "Falta Playwright. Ejecuta:\n"
            "  pip install -r requirements-dev.txt\n"
            "  playwright install chromium"
        ) from exc

    destino = Path(args.salida)
    with tempfile.TemporaryDirectory() as tmp:
        with sync_playwright() as p:
            navegador = p.chromium.launch(headless=True)
            contexto = navegador.new_context(
                viewport={"width": 1440, "height": 1000},
                record_video_dir=tmp,
                record_video_size={"width": 1440, "height": 1000},
                locale="es-ES",
            )
            página = contexto.new_page()
            print(f"Abriendo {args.url}…")
            página.goto(args.url, wait_until="domcontentloaded", timeout=120_000)
            hechos = página.get_by_label("Hechos del caso / consulta del letrado")
            hechos.wait_for(state="visible", timeout=60_000)
            página.wait_for_timeout(1_500)

            hechos.fill(CASO)
            página.wait_for_timeout(800)
            página.locator("input.time").fill(FECHA)
            página.wait_for_timeout(800)

            print("Generando borrador (puede tardar)…")
            página.get_by_role("button", name="Preparar borrador").click()

            aprobar = página.get_by_role("button", name="Aprobar y guardar")
            aprobar.wait_for(state="visible", timeout=args.timeout * 1000)
            print("Borrador listo y pendiente de aprobación. Grabando revisión…")
            página.wait_for_timeout(2_500)
            página.get_by_text("Borrador / informe — ver y descargar").scroll_into_view_if_needed()
            página.wait_for_timeout(4_000)
            página.get_by_text("Aprobación humana requerida").scroll_into_view_if_needed()
            página.wait_for_timeout(2_000)

            print("Aprobando el guardado…")
            aprobar.click()
            página.get_by_text("Informe aprobado y guardado").wait_for(
                state="visible", timeout=120_000
            )
            página.get_by_role("button", name="Descargar informe (.md)").scroll_into_view_if_needed()
            página.wait_for_timeout(6_000)

            vídeo = página.video
            contexto.close()
            navegador.close()
            if vídeo is None:
                raise SystemExit("Playwright no ha generado vídeo.")
            webm = Path(vídeo.path())
            print(f"Vídeo WEBM: {webm}")
            _a_mp4(webm, destino, args.acelerar)

    print("Demo grabada.")


if __name__ == "__main__":
    main()
