"""Ideen-Auswertung: wraps ideas.analyse, translates verdicts to neutral language."""
from __future__ import annotations

import json
from typing import Optional

from app.backend import config, skills_bruecke as _br

_VERBOTENE_WOERTER = ["Kauf", "kaufen", "Verkauf empfohlen"]


def _urteil_neutral(verdict: str, punkte: int, side: Optional[str]) -> str:
    v = verdict or ""
    if "LONG-IDEE" in v or ("long" == side and "interessant" in v.lower()):
        return f"Long-Regel erfüllt ({punkte} Punkte)"
    if "SHORT-IDEE" in v or ("short" == side and "interessant" in v.lower()):
        return f"Short-Regel erfüllt ({punkte} Punkte)"
    if side == "long" and punkte >= 2:
        return f"Long-Kandidat ({punkte} Punkte, Rückblick schwach)"
    if side == "short" and punkte <= -2:
        return f"Short-Kandidat ({punkte} Punkte, Rückblick schwach)"
    if punkte >= 2:
        return f"Beobachten ({punkte} Punkte)"
    if punkte <= -2:
        return f"Eher meiden ({punkte} Punkte)"
    return f"Kein Signal ({punkte} Punkte)"


def _sicher(text: str) -> str:
    for w in _VERBOTENE_WOERTER:
        text = text.replace(w, "Regel erfüllt")
    return text


def hole_ideen(isin: str, quelle, cache, offline: Optional[str] = None) -> dict:
    """Fetch ideas analysis, cached 15 min."""
    # Resolve yahoo symbol
    inst_row = cache.instrument_lese(isin)
    if inst_row:
        yahoo = inst_row["yahoo"]
    else:
        treffer = quelle.suche(isin)
        if not treffer:
            return {"fehler": f"Instrument nicht gefunden: {isin}"}
        yahoo = treffer[0].yahoo

    schluessel = f"ideen:{yahoo}"
    inhalt, _veraltet = cache.lese(schluessel, config.TTL_IDEEN)
    if inhalt:
        return json.loads(inhalt)

    src = _br.ideas.Source(offline=offline)
    try:
        roh = _br.ideas.analyse(src, yahoo)
    except Exception as exc:
        return {"fehler": str(exc)}

    bt = roh.get("backtest") or {}
    plan = roh.get("plan") or {}
    punkte = roh.get("score", 0)
    side = roh.get("side")
    verdict_roh = roh.get("verdict", "")

    urteil = _urteil_neutral(verdict_roh, punkte, side)

    gruende = [
        {"punkte": r["points"], "text": _sicher(r["why"])}
        for r in (roh.get("reasons") or [])
    ]

    rueckblick = {
        "signale": bt.get("signals", 0),
        "treffer_prozent": round(bt.get("win_pct", 0), 1),
        "schnitt_prozent": round(bt.get("avg_pct", 0) * 100, 2) if bt.get("avg_pct") is not None else 0,
        "schlechtester_prozent": round(bt.get("min_pct", 0) * 100, 2) if bt.get("min_pct") is not None else 0,
        "haltedauer_tage": bt.get("hold", 5),
    }

    schlagzeilen = [
        {"titel": n.get("title", ""), "quelle": n.get("source", ""),
         "zeit": n.get("time", ""), "tags": n.get("tags", [])}
        for n in (roh.get("news") or [])[:5]
    ]

    ergebnis = {
        "symbol": yahoo,
        "stand": roh.get("date", ""),
        "punkte": punkte,
        "punkte_chart": roh.get("chart_score", punkte),
        "punkte_news": roh.get("news_points"),
        "urteil": urteil,
        "gruende": gruende,
        "rueckblick": rueckblick,
        "regel_stop": plan.get("stop"),
        "regel_ziel": plan.get("target"),
        "ereignis_risiken": roh.get("event_risks", []),
        "schlagzeilen": schlagzeilen,
        "fusszeile": "Regel-Auswertung, keine Prognose und keine Anlageberatung",
    }

    # Safety check: no forbidden words
    text_check = json.dumps(ergebnis, ensure_ascii=False)
    for w in _VERBOTENE_WOERTER:
        if w in text_check:
            ergebnis["urteil"] = _sicher(ergebnis["urteil"])
            ergebnis["gruende"] = [
                {**g, "text": _sicher(g["text"])} for g in ergebnis["gruende"]
            ]

    cache.schreibe(schluessel, json.dumps(ergebnis))
    return ergebnis
