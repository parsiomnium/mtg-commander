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
    "destruccion_tierras": ["mass-land-destruction"],
}

ROLE_LABELS = {
    "ramp": "Ramp", "robo": "Robo", "removal": "Removal", "wipes": "Wipes",
    "proteccion": "Protección", "tutores": "Tutores", "counters": "Counters",
}

DEFAULT_SETTINGS = {
    "weight_inclusion": 0.5,
    "weight_synergy": 0.5,
    "weight_deficit": 20.0,
    "tier_weight_principal": 3.0,
    "tier_weight_secundario": 1.0,
    "min_gain": 5.0,
}

# Una muestra de EDHREC menor a esto se marca como poco confiable en la web.
SMALL_SAMPLE = 50


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise SystemExit(f"Falta la variable de entorno {name}")
    return value
