"""Currency conversion: everything that leaves the backend is in EUR."""
from __future__ import annotations

from dataclasses import replace
from app.backend.datasource.basis import Kerze


def in_eur(kerzen: list[Kerze], fx_serie: dict[str, float]) -> list[Kerze]:
    """Multiply o/h/l/c by (1/fx) using the day's EUR/ccy rate.

    fx_serie maps trading day "YYYY-MM-DD" → EUR/ccy rate (how many ccy one EUR buys).
    E.g. fx_serie["2026-12-03"] = 1.0842 means 1 EUR = 1.0842 USD.
    So USD price × (1/1.0842) = EUR price.
    """
    out = []
    last_fx: float | None = None
    for k in kerzen:
        fx = fx_serie.get(k.tag)
        if fx is None or fx == 0:
            fx = last_fx
        if fx is None or fx == 0:
            out.append(k)
            continue
        last_fx = fx
        factor = 1.0 / fx
        out.append(replace(k, o=round(k.o * factor, 4), h=round(k.h * factor, 4),
                           l=round(k.l * factor, 4), c=round(k.c * factor, 4)))
    return out


def in_eur_gbp(kerzen: list[Kerze], fx_serie: dict[str, float]) -> list[Kerze]:
    """GBp/GBX → EUR: divide by 100 first, then apply GBP/EUR."""
    pence_to_pound = [replace(k, o=k.o/100, h=k.h/100, l=k.l/100, c=k.c/100) for k in kerzen]
    return in_eur(pence_to_pound, fx_serie)


def fx_fuer_tag(datum: str, ccy: str, cache) -> float | None:
    """Get the EUR/ccy rate for a specific date, falling back to the last known."""
    kurs = cache.fx_tag_lese(datum, ccy)
    if kurs:
        return kurs
    return cache.fx_letzter_bekannter(datum, ccy)


def anzeige(ccy: str, rate: float) -> str:
    """E.g. "EUR/USD 1,0842" """
    return f"EUR/{ccy} {rate:.4f}".replace(".", ",")
