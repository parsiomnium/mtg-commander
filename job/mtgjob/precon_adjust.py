"""Corrige los promedios de EDHREC cuando el comandante viene de un precon (igual que web/server/utils/preconAdjust.ts).

Muchos mazos subidos son el precon casi sin cambios: el promedio general (y el de las estrategias) se parece al precon
y el análisis creería «normal» un mazo que está igual que el precon. Se estima qué parte de los mazos es el precon
(`share` = cuartil bajo de la inclusión de las cartas del precon que no son tierra: las de relleno solo las juega
quien tiene el precon) y se saca: promedio sin precon = (promedio − share × precon) / (1 − share).
"""
from __future__ import annotations

ROLE_KEYS = ["ramp", "robo", "removal", "wipes", "proteccion", "tutores", "counters"]


def share(precon_nonland: list[str], inclusion: dict[str, float]) -> float:
    vals = sorted(float(inclusion.get(n) or 0) for n in precon_nonland)
    if len(vals) < 20:
        return 0.0
    q = vals[len(vals) // 4] / 100
    return 0.0 if q < 0.1 else min(q, 0.85)


def adjust(avgs: dict, s: float, precon_counts: dict[str, int]) -> dict:
    if s <= 0 or not avgs:
        return avgs
    out = dict(avgs)
    for k in ROLE_KEYS:
        if isinstance(avgs.get(k), (int, float)):
            out[k] = max(0, round((avgs[k] - s * precon_counts.get(k, 0)) / (1 - s)))
    return out
