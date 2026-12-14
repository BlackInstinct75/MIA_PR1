"""Ejecuta los casos de demostración y deja las trazas en Langfuse.

Se usa para generar las evidencias del proyecto (una traza pública por caso).

Uso:
    python -m scripts.generar_trazas_demo
    python -m scripts.generar_trazas_demo --solo 1

Requiere OPENROUTER_API_KEY. Si además hay credenciales de Langfuse, imprime la URL de
cada traza para copiarla en el README.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BASE_DIR / ".env")

from src.agent import ejecutar_triaje  # noqa: E402

HACE = lambda d: (date.today() - timedelta(days=d)).isoformat()  # noqa: E731

CASOS = [
    (
        "1. Despido disciplinario sin expediente",
        "A un trabajador con contrato indefinido y 4 años de antigüedad le han comunicado un "
        "despido disciplinario por escrito alegando bajo rendimiento, sin carta previa ni "
        "expediente previo. Quiere saber si puede impugnarlo y qué plazo tiene.",
        "Derecho Laboral",
        HACE(2),
    ),
    (
        "2. Baja médica y descuento en el finiquito",
        "Un empleado lleva dos semanas de baja médica por incapacidad temporal y la empresa le "
        "exige acudir a una reunión presencial o le descuenta horas del finiquito por no haber "
        "preavisado la ausencia médica.",
        "Derecho Laboral",
        HACE(5),
    ),
    (
        "3. Despido objetivo sin preaviso ni indemnización",
        "Una trabajadora con contrato indefinido y 12 años de antigüedad, con salario bruto anual "
        "de 34.000 euros, ha recibido una carta de despido objetivo por causas organizativas con "
        "efectos inmediatos, sin preaviso y sin indemnización. Quiere saber qué puede reclamar.",
        "Derecho Laboral",
        HACE(2),
    ),
    (
        "4. Horas extraordinarias impagadas",
        "Un trabajador reclama 46 horas extraordinarias impagadas de los últimos ocho meses, "
        "valoradas a 18 euros la hora ordinaria, con un recargo del 50 % fijado en convenio. "
        "¿Cuánto puede reclamar y hasta cuándo puede hacerlo?",
        "Derecho Laboral",
        HACE(9),
    ),
    (
        "5. Consulta fuera de ámbito (arrendamientos)",
        "Un inquilino consulta porque el casero quiere subirle la renta un 12 % este mes en un "
        "contrato de vivienda habitual firmado hace dos años.",
        "Civil / Arrendamientos (fuera de ámbito)",
        HACE(2),
    ),
]


def _ejecutar_caso(
    titulo: str, hechos: str, rama: str, fecha: str, publicar: bool
) -> tuple[str, str | None, str]:
    """Ejecuta un caso y, si Langfuse está configurado, envuelve la traza completa.

    El span exterior agrupa clasificación, agente, interrupt HITL y aprobación. Al hacerlo
    público, el enlace funciona sin iniciar sesión.
    """
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        resumen, ruta, _alerta, traza = ejecutar_triaje(hechos, rama, fecha)
        return resumen, ruta, traza

    from langfuse import get_client

    cliente = get_client()
    with cliente.start_as_current_observation(
        as_type="span", name=f"demo · {titulo}"
    ) as span:
        resumen, ruta, _alerta, traza = ejecutar_triaje(hechos, rama, fecha)
        trace_id = cliente.get_current_trace_id()
        if trace_id:
            if publicar:
                try:
                    span.set_trace_as_public()
                except Exception as exc:  # noqa: BLE001
                    print(f"  [AVISO] No se pudo hacer pública la traza: {exc}")
            traza = cliente.get_trace_url(trace_id=trace_id)
    cliente.flush()
    return resumen, ruta, traza


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera las trazas de demostración.")
    parser.add_argument("--solo", type=int, default=0, help="Ejecutar solo el caso N (1-5).")
    parser.add_argument(
        "--privado",
        action="store_true",
        help="No publicar las trazas (por defecto se comparten públicamente).",
    )
    args = parser.parse_args()

    seleccion = [c for i, c in enumerate(CASOS, start=1) if not args.solo or i == args.solo]
    print(f"Ejecutando {len(seleccion)} caso(s)…\n")

    evidencias: list[tuple[str, str | None, str]] = []
    inicio = time.time()
    for titulo, hechos, rama, fecha in seleccion:
        print("=" * 78)
        print(titulo)
        print("=" * 78)
        try:
            resumen, ruta, traza = _ejecutar_caso(
                titulo, hechos, rama, fecha, publicar=not args.privado
            )
        except Exception as exc:  # noqa: BLE001
            print(f"  [ERROR] {type(exc).__name__}: {exc}\n")
            evidencias.append((titulo, None, ""))
            continue

        print(resumen[:600].strip())
        print(f"\n  Informe: {ruta or 'no generado'}")
        print(f"  Traza:   {traza or 'no configurada'}\n")
        evidencias.append((titulo, ruta, traza))

    print("=" * 78)
    print(f"Tiempo total: {time.time() - inicio:.1f} s")
    print("\nRESUMEN PARA EL README")
    print("| Caso | Informe | Traza pública |")
    print("|---|---|---|")
    for titulo, ruta, traza in evidencias:
        nombre = Path(ruta).name if ruta else "—"
        enlace = f"[ver traza]({traza})" if traza else "*(configura Langfuse)*"
        print(f"| {titulo} | `{nombre}` | {enlace} |")


if __name__ == "__main__":
    main()
