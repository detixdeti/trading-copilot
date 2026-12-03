"""Journal lines: read trades, compute chart lines and live P&L."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from app.backend import skills_bruecke as _br


def lade_journal_trades(trader_dir: Path) -> list[dict]:
    journal_path = trader_dir / "journal.json"
    data = _br.journal.load(str(journal_path))
    trades = data.get("trades", [])
    return [t for t in trades if not t.get("closed")]


def berechne_linien(trade: dict, turbo_daten: dict, fx: Optional[float]) -> tuple[list[dict], Optional[str]]:
    """Return (linien, hinweis). Hinweis is set when turbo_daten is incomplete."""
    linien: list[dict] = []
    hinweis: Optional[str] = None

    art = trade.get("art", "aktie").lower()
    is_turbo = art in ("turbo", "turbo_long", "turbo_short", "cfd")
    kaufkurs = float(trade.get("buy_price", trade.get("kaufkurs", 0)))
    stop_turbo = trade.get("stop")
    einstand = trade.get("cost", trade.get("einstand"))

    if is_turbo and turbo_daten:
        t = turbo_daten
        try:
            einstieg_aktie = _br.turbo.underlying_at(t, kaufkurs)
            linien.append({"art": "einstieg", "preis": round(einstieg_aktie, 4),
                           "text": f"Einstieg (Turbo {kaufkurs:.2f} €)"})
        except Exception:
            hinweis = "Einstiegslinie konnte nicht berechnet werden"

        if stop_turbo is not None:
            try:
                stop_aktie = _br.turbo.underlying_at(t, float(stop_turbo))
                linien.append({"art": "stop", "preis": round(stop_aktie, 4),
                               "text": f"Stop (Turbo {stop_turbo:.2f} €)"})
            except Exception:
                pass

        if einstand is not None:
            try:
                einstand_aktie = _br.turbo.underlying_at(t, float(einstand))
                linien.append({"art": "einstand", "preis": round(einstand_aktie, 4),
                               "text": "Einstand inkl. Gebühren"})
            except Exception:
                pass

        barrier = t.get("barrier")
        if barrier is not None:
            try:
                barrier_eur = float(barrier)
                if t.get("ccy", "EUR") != "EUR" and fx:
                    barrier_eur = barrier_eur / fx
                linien.append({"art": "knockout", "preis": round(barrier_eur, 4),
                               "text": "Knock-out"})
            except Exception:
                pass
    elif is_turbo and not turbo_daten:
        hinweis = "Turbo-Daten nicht verfügbar – Linien werden nicht angezeigt"
    else:
        # Plain stock trade
        linien.append({"art": "einstieg", "preis": round(kaufkurs, 4),
                       "text": f"Einstieg {kaufkurs:.2f} €"})
        if stop_turbo is not None:
            linien.append({"art": "stop", "preis": round(float(stop_turbo), 4),
                           "text": f"Stop {stop_turbo:.2f} €"})
        if einstand is not None:
            linien.append({"art": "einstand", "preis": round(float(einstand), 4),
                           "text": "Einstand inkl. Gebühren"})

    return linien, hinweis


def berechne_live_pnl(trade: dict, turbo_daten: dict, live_preis: float, fx: Optional[float]) -> dict:
    art = trade.get("art", "aktie").lower()
    is_turbo = art in ("turbo", "turbo_long", "turbo_short", "cfd")
    kaufkurs = float(trade.get("buy_price", trade.get("kaufkurs", 0)))
    stueck = int(trade.get("quantity", trade.get("stueck_offen", 1)))

    ko_abstand: Optional[float] = None
    wert_stueck = 0.0
    gewinn_eur = 0.0
    gewinn_prozent = 0.0

    if is_turbo and turbo_daten:
        try:
            t = turbo_daten
            lp = {"price": live_preis}
            und = _br.turbo.und_price(t, lp)
            wert_stueck = _br.turbo.turbo_value(t, und)
            gewinn_eur = round((wert_stueck - kaufkurs) * stueck, 2)
            gewinn_prozent = round((wert_stueck / kaufkurs - 1) * 100, 2) if kaufkurs else 0.0

            barrier = t.get("barrier")
            if barrier is not None:
                barrier_eur = float(barrier)
                if t.get("ccy", "EUR") != "EUR" and fx:
                    barrier_eur = barrier_eur / fx
                ko_abstand = round(abs(live_preis - barrier_eur) / live_preis * 100, 2)
        except Exception:
            pass
        hinweis = "Geschätzte P&L aus Basiswert, ohne Spread des Emittenten"
    else:
        wert_stueck = live_preis
        gewinn_eur = round((live_preis - kaufkurs) * stueck, 2)
        gewinn_prozent = round((live_preis / kaufkurs - 1) * 100, 2) if kaufkurs else 0.0
        hinweis = "Geschätzte P&L, ohne Handelskosten"

    return {
        "wert_stueck": round(wert_stueck, 4),
        "gewinn_eur": gewinn_eur,
        "gewinn_prozent": gewinn_prozent,
        "ko_abstand_prozent": ko_abstand,
        "geschaetzt": True,
        "hinweis": hinweis,
    }
