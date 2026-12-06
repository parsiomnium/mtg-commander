"""Precios: Card Kingdom (impresión más barata, no foil) y dólar observado (mindicador.cl)."""
from __future__ import annotations

from ..http import request_json

CK_PRICELIST = "https://api.cardkingdom.com/api/v2/pricelist"
FX_URL = "https://mindicador.cl/api/dolar"


def parse_ck(data: dict) -> dict[str, float]:
    """Nombre -> precio mínimo de venta en USD (no foil). Prefiere impresiones con stock."""
    best: dict[str, tuple[int, float]] = {}
    for item in data.get("data", []) or []:
        if str(item.get("is_foil", "false")).lower() == "true":
            continue
        name = item.get("name")
        try:
            price = float(item.get("price_retail") or 0)
        except (TypeError, ValueError):
            continue
        if not name or price <= 0:
            continue
        rank = 0 if int(item.get("qty_retail") or 0) > 0 else 1
        cur = best.get(name)
        if cur is None or (rank, price) < cur:
            best[name] = (rank, price)
    return {n: p for n, (_, p) in best.items()}


def card_kingdom() -> dict[str, float]:
    data = request_json(CK_PRICELIST, timeout=180)
    return parse_ck(data or {})


def parse_fx(data: dict) -> tuple[str, float] | None:
    serie = (data or {}).get("serie") or []
    if not serie:
        return None
    last = serie[0]
    return last["fecha"][:10], float(last["valor"])


def dolar_observado() -> tuple[str, float] | None:
    return parse_fx(request_json(FX_URL))
