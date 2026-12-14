"""Comprobación del entorno y del estado del proyecto.

Uso:
    python -m scripts.verificar_sistema
    python -m scripts.verificar_sistema --con-agente   # además ejecuta un caso real

No consume tokens salvo que se pase --con-agente.
"""

from __future__ import annotations

import importlib
import os
import sys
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

OK = "\033[92m[OK]\033[0m"
WARN = "\033[93m[AVISO]\033[0m"
FAIL = "\033[91m[FALLO]\033[0m"

fallos = 0


def _check(condicion: bool, mensaje: str, detalle: str = "", critico: bool = True) -> None:
    global fallos
    if condicion:
        print(f"{OK} {mensaje}" + (f" — {detalle}" if detalle else ""))
    else:
        print(f"{FAIL if critico else WARN} {mensaje}" + (f" — {detalle}" if detalle else ""))
        if critico:
            fallos += 1


print("=" * 70)
print("VERIFICACIÓN DEL ASISTENTE JURÍDICO — PORTAM & ASOCIADOS")
print("=" * 70)

# 1. Dependencias
print("\n[1] Dependencias")
for modulo in (
    "gradio",
    "deepagents",
    "langchain_core",
    "langchain_openai",
    "langchain_chroma",
    "langchain_text_splitters",
    "chromadb",
    "langfuse",
    "dotenv",
):
    try:
        importlib.import_module(modulo)
        print(f"{OK} {modulo}")
    except Exception as exc:  # noqa: BLE001
        _check(False, modulo, f"no importable ({exc}). Ejecuta: pip install -r requirements.txt")

# 2. Variables de entorno
print("\n[2] Configuración")
_check(bool(os.getenv("OPENROUTER_API_KEY")), "OPENROUTER_API_KEY definida")
_check(
    bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")),
    "Credenciales de Langfuse definidas",
    "sin ellas el agente funciona pero no se trazan ejecuciones",
    critico=False,
)
print(f"      Modelo: {os.getenv('OPENROUTER_MODEL', 'openai/gpt-4o-mini')}")
print(f"      Embeddings: {os.getenv('OPENROUTER_EMBEDDING_MODEL', 'openai/text-embedding-3-small')}")

# 3. Corpus
print("\n[3] Corpus documental")
try:
    from src.rag import estado_indice

    estado = estado_indice()
    _check(estado["documentos"] >= 5, "Documentos en data/", f"{estado['documentos']} ficheros")
    _check(estado["fragmentos"] > 0, "Fragmentos generados", f"{estado['fragmentos']} fragmentos")
    print(f"      Índice vectorial creado: {'sí' if estado['indexado'] else 'no (se creará en la primera consulta)'}")
except Exception as exc:  # noqa: BLE001
    _check(False, "Carga del módulo RAG", str(exc))

# 4. Skills
print("\n[4] Skills")
skills = sorted((BASE_DIR / "skills").glob("*.md"))
_check(len(skills) >= 2, "Skills cargadas", ", ".join(s.name for s in skills) or "ninguna")

# 4b. Human-in-the-loop
print("\n[4b] Aprobación humana")
try:
    from src.agent import INTERRUPT_ON_GUARDADO, decidir_triaje, iniciar_triaje

    _check(
        "guardar_informe_preliminar" in INTERRUPT_ON_GUARDADO,
        "Guardado del informe protegido por HITL",
    )
    _check(
        callable(iniciar_triaje) and callable(decidir_triaje),
        "API en dos fases disponible (iniciar_triaje / decidir_triaje)",
    )
except Exception as exc:  # noqa: BLE001
    _check(False, "Configuración HITL", str(exc))

# 5. Festivos
print("\n[5] Calendario de festivos")
try:
    from src.agent import _cargar_festivos

    for anio in (2026, 2027):
        f = _cargar_festivos(anio)
        _check(len(f) >= 8, f"Festivos {anio}", f"{len(f)} festivos", critico=False)
except Exception as exc:  # noqa: BLE001
    _check(False, "Carga de festivos", str(exc))

# 6. Prueba funcional del agente
if "--con-agente" in sys.argv:
    print("\n[6] Prueba funcional del agente")
    try:
        from src.agent import ejecutar_triaje

        resumen, ruta, alerta, traza = ejecutar_triaje(
            hechos=(
                "Un trabajador con 4 años de antigüedad recibe hoy un despido disciplinario "
                "por bajo rendimiento sin expediente previo."
            ),
            rama="Derecho Laboral",
            fecha_hecho="2026-11-23",
        )
        _check("despido" in resumen.lower(), "El agente devuelve un resumen")
        _check(ruta is not None and Path(ruta).exists(), "Se ha guardado el informe", str(ruta))
        _check(bool(traza), "Traza de Langfuse generada", traza, critico=False)
    except Exception as exc:  # noqa: BLE001
        _check(False, "Ejecución completa", str(exc))

print("\n" + "=" * 70)
if fallos:
    print(f"{FAIL} {fallos} comprobación(es) crítica(s) han fallado.")
    sys.exit(1)
print(f"{OK} Entorno verificado correctamente.")
