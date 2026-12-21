"""Precios: Card Kingdom (la impresión más barata, foil o no) y dólar observado (mindicador.cl)."""
from __future__ import annotations

from ..http import request_json

CK_PRICELIST = "https://api.cardkingdom.com/api/v2/pricelist"
FX_URL = "https://mindicador.cl/api/dolar"


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def parse_ck(data: dict) -> dict[str, float]:
    """Nombre -> precio de venta más barato en USD entre TODAS las impresiones (foil o no) con stock.

    Por impresión: NM si hay stock; si no, EX si hay (es lo que realmente se puede comprar). Sin stock en
    ninguna condición, cuenta el precio NM de lista pero solo si no hay otra impresión con stock.
    """
    best: dict[str, tuple[int, float]] = {}
    for item in data.get("data", []) or []:
        name = item.get("name")
        cv = item.get("condition_values") or {}
        if cv:
            if _num(cv.get("nm_qty")) > 0 and _num(cv.get("nm_price")) > 0:
                rank, price = 0, _num(cv.get("nm_price"))
            elif _num(cv.get("ex_qty")) > 0 and _num(cv.get("ex_price")) > 0:
                rank, price = 0, _num(cv.get("ex_price"))
            else:
                rank, price = 1, _num(item.get("price_retail"))
        else:
            price = _num(item.get("price_retail"))
            rank = 0 if int(item.get("qty_retail") or 0) > 0 else 1
        if not name or price <= 0:
            continue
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
