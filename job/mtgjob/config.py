"""Configuración del job. Todo lo ajustable sin tocar código vive aquí o en la tabla settings."""
from __future__ import annotations

import os

# Funciones que mide la web -> etiquetas de Scryfall Tagger (búsqueda `otag:`).
# Si una etiqueta deja de existir, el job lo registra (0 cartas) y se cambia aquí.
ROLE_TAGS: dict[str, list[str]] = {
    "ramp": ["ramp"],
    "robo": ["draw"],
    "removal": ["removal"],
    "wipes": ["sweeper"],
    "proteccion": ["protects-permanent", "gives-hexproof", "gives-indestructible"],
    "tutores": ["tutor"],
    "counters": ["counterspell"],
}

# Etiquetas para criterios de bracket (no son "funciones" del mazo).
BRACKET_TAGS: dict[str, list[str]] = {
    "turnos_extra": ["extra-turn"],
    "destruccion_tierras": ["mass-land-denial"],
}

ROLE_LABELS = {
    "ramp": "Ramp", "robo": "Robo", "removal": "Removal", "wipes": "Wipes",
    "proteccion": "Protección", "tutores": "Tutores", "counters": "Counters",
}

DEFAULT_SETTINGS = {
    "weight_inclusion": 0.25,   # EDHREC es solo apoyo: popular no es lo mismo que buena en tu mazo
    "weight_synergy": 0.5,
    "weight_deficit": 20.0,
    "tier_weight_principal": 3.0,
    "tier_weight_secundario": 1.0,
    "min_gain": 5.0,
    "weight_strategy": 0.6,     # uso en tus estrategias (0–100) o 50 si el texto sirve a la estrategia
    "weight_commander": 10.0,   # si la carta activa o aprovecha al comandante
    "weight_balance": 10.0,     # por cada carta que una función queda fuera de rango (+0,25 por alejarse de lo típico)
    "neutral_inclusion": 10.0,  # piso de inclusión: una carta poco jugada (o sin dato) no vale menos que esto
    "weight_role": 8.0,         # la carta cumple alguna función (ramp, robo, removal…)
}

# Una muestra de EDHREC menor a esto se marca como poco confiable en la web.
SMALL_SAMPLE = 50

# Estrategias de EDHREC: cuántas bajar por comandante para comparar (más las que elija la usuaria).
THEMES_PER_COMMANDER = 6
MIN_THEME_DECKS = 10
MIN_THEME_INCLUSION = 10  # % mínimo para traer la carta de una estrategia a la base


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise SystemExit(f"Falta la variable de entorno {name}")
    return value
