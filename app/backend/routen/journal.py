"""GET /api/journal"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.backend import config
from app.backend.deps import get_quelle, get_cache
from app.backend.journal_linien import lade_journal_trades, berechne_linien, berechne_live_pnl

router = APIRouter()


@router.get("/journal")
def get_journal(
    isin: Optional[str] = Query(None),
    quelle=Depends(get_quelle),
    cache=Depends(get_cache),
):
    trades_roh = lade_journal_trades(config.TRADER_DIR)

    if not trades_roh:
        return {"gefunden": False, "trades": []}

    # Get current FX rate
    fx: Optional[float] = None
    try:
        fx = quelle.fx("USD")
    except Exception:
        pass

    ergebnis = []
    for trade in trades_roh:
        trade_isin = trade.get("isin", "")
        basiswert_isin = trade.get("underlying_isin", trade.get("basiswert_isin", trade_isin))

        # Filter by isin (match on trade isin or underlying)
        if isin and isin not in (trade_isin, basiswert_isin):
            continue

        # Get turbo data if needed
        art = trade.get("art", "aktie").lower()
        is_turbo = art in ("turbo", "turbo_long", "turbo_short", "cfd")
        turbo_daten: dict = {}
        if is_turbo and trade_isin:
            try:
                turbo_daten = quelle.turbo_daten(trade_isin) or {}
            except Exception:
                turbo_daten = {}

        linien, hinweis = berechne_linien(trade, turbo_daten, fx)

        # Live P&L: use live price of underlying
        live_pnl: Optional[dict] = None
        try:
            live_isin = basiswert_isin or trade_isin
            inst_treffer = quelle.suche(live_isin)
            if inst_treffer:
                lk = quelle.live_kurs(inst_treffer[0])
                live_pnl = berechne_live_pnl(trade, turbo_daten, lk.preis, fx)
        except Exception:
            pass

        trade_out = {
            "id": trade.get("id", 0),
            "name": trade.get("name", trade.get("symbol", "")),
            "art": art,
            "seite": trade.get("side", trade.get("seite", "long")).lower(),
            "isin": trade_isin,
            "basiswert_isin": basiswert_isin if basiswert_isin != trade_isin else None,
            "stueck_offen": int(trade.get("quantity", trade.get("stueck_offen", 1))),
            "kaufkurs": float(trade.get("buy_price", trade.get("kaufkurs", 0))),
            "linien": linien,
            "hinweis": hinweis,
            "live": live_pnl,
        }
        ergebnis.append(trade_out)

    return {"gefunden": True, "trades": ergebnis}
