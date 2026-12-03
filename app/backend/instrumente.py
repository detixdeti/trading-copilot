"""Instrument lookup: ISIN ↔ Yahoo ticker ↔ name, persisted in SQLite."""
from __future__ import annotations

from typing import TYPE_CHECKING
from app.backend.datasource.basis import Instrument, QuelleFehler

if TYPE_CHECKING:
    from app.backend.datasource.cache import Cache
    from app.backend.datasource.yahoo import YahooQuelle


def suche(text: str, yahoo_quelle: "YahooQuelle", cache: "Cache") -> list[Instrument]:
    """Search by name, ticker, or ISIN. Returns Instrument objects."""
    # Try cache (from instrumente table first)
    if len(text) == 12 and text[:2].isalpha():
        row = cache.instrument_lese(text.upper())
        if row:
            return [Instrument(**{k: row[k] for k in ("isin", "yahoo", "name", "boerse", "waehrung")})]

    treffer_dicts = yahoo_quelle.suche(text)
    result = []
    for d in treffer_dicts:
        if not d.get("yahoo"):
            continue
        inst = Instrument(
            isin=d.get("isin") or d["yahoo"],   # fallback: use yahoo as ID if no ISIN
            yahoo=d["yahoo"],
            name=d.get("name") or d["yahoo"],
            boerse=d.get("boerse") or ("xetra" if d["yahoo"].endswith(".DE") else "us"),
            waehrung=d.get("waehrung") or "EUR",
        )
        result.append(inst)
        # Persist if we have a real ISIN
        if len(inst.isin) == 12 and inst.isin[:2].isalpha():
            cache.instrument_schreibe({
                "isin": inst.isin, "yahoo": inst.yahoo, "name": inst.name,
                "boerse": inst.boerse, "waehrung": inst.waehrung, "ls_id": None,
            })
    return result


def lade_oder_erstelle(isin: str, yahoo_quelle: "YahooQuelle", cache: "Cache") -> Instrument:
    """Get instrument by ISIN, loading from cache or searching if needed."""
    row = cache.instrument_lese(isin)
    if row:
        return Instrument(isin=row["isin"], yahoo=row["yahoo"], name=row["name"],
                          boerse=row["boerse"], waehrung=row["waehrung"])
    # Try searching by ISIN
    treffer = suche(isin, yahoo_quelle, cache)
    if treffer:
        return treffer[0]
    raise QuelleFehler(f"Instrument nicht gefunden: {isin}")
