"""Autotest determinista de las herramientas (no consume API).

Uso:
    python -m scripts.autotest_herramientas
"""

from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Consola de Windows (cp1252) no soporta flechas ni algunos símbolos.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

from src.agent import (  # noqa: E402
    calcular_indemnizacion_despido,
    calcular_plazo_dias_habiles,
    calcular_reclamacion_horas_extra,
)

fallos = 0


def check(nombre: str, condicion: bool, detalle: str = "") -> None:
    global fallos
    if condicion:
        print(f"[OK]    {nombre}")
    else:
        fallos += 1
        print(f"[FALLO] {nombre} {detalle}")


# --- Plazo de caducidad ----------------------------------------------------
r = calcular_plazo_dias_habiles.invoke(
    {"fecha_inicio_iso": "2026-11-23", "dias_habiles": 20, "computar_agosto": True}
)
# 20 días hábiles desde el 24/11/2026, descontando el 8 de diciembre (festivo).
check("20 días hábiles desde 2026-11-23 → 2026-12-22", "2026-12-22" in r, r)
check("No computa el día de inicio", "2026-11-23 (no computa)" in r, r)
check("Informa del festivo descartado", "Inmaculada" in r, r)

r5 = calcular_plazo_dias_habiles.invoke(
    {"fecha_inicio_iso": "2026-11-23", "dias_habiles": 5, "computar_agosto": True}
)
check("5 días hábiles desde 2026-11-23 → 2026-11-30", "2026-11-30" in r5, r5)

r_agosto = calcular_plazo_dias_habiles.invoke(
    {"fecha_inicio_iso": "2026-07-30", "dias_habiles": 10, "computar_agosto": False}
)
check("Agosto inhábil cuando computar_agosto=False", "agosto inhábil" in r_agosto, r_agosto)

rval = calcular_plazo_dias_habiles.invoke(
    {"fecha_inicio_iso": "23/11/2026", "dias_habiles": 20, "computar_agosto": True}
)
check("Fecha inválida devuelve aviso", "Fecha no válida" in rval, rval)

# --- Indemnización --------------------------------------------------------
ind = calcular_indemnizacion_despido.invoke(
    {
        "fecha_alta_iso": "2012-06-01",
        "fecha_baja_iso": "2026-11-18",
        "salario_bruto_anual": 34000,
        "dias_por_anio": 33,
        "limite_mensualidades": 24,
    }
)
check("Indemnización devuelve importe", "Indemnización estimada" in ind, ind)
check("Indemnización cita tope 720", "720" in ind, ind)
check("Salario diario = anual/365", "93.15" in ind, ind)

ind_ant = calcular_indemnizacion_despido.invoke(
    {
        "fecha_alta_iso": "2005-01-10",
        "fecha_baja_iso": "2026-11-18",
        "salario_bruto_anual": 30000,
        "dias_por_anio": 33,
        "limite_mensualidades": 24,
    }
)
check("Contrato pre-2012 aplica tramo de 45 días", "45" in ind_ant, ind_ant)

# --- Horas extra ----------------------------------------------------------
hx = calcular_reclamacion_horas_extra.invoke(
    {
        "horas": 46,
        "valor_hora_ordinaria_eur": 18,
        "recargo_pct": 50,
        "dias_de_retraso": 0,
    }
)
check("46 h × 18 € × 150 % = 1.242,00 €", "1,242.00" in hx, hx)

print("-" * 60)
if fallos:
    print(f"{fallos} fallo(s).")
    sys.exit(1)
print("Todas las comprobaciones han pasado.")
