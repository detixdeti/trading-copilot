from __future__ import annotations
import datetime
from app.backend.datasource.basis import Kerze
from app.backend.zeit import TZ_BERLIN, TZ_NY, TZ_UTC


def eroeffnung_berechnen(
    kerzen_5m: list[Kerze],
    boerse: str,
) -> list[dict]:
    """Calculate opening range per trading day in the given 5m candles.
    Uses entry_xetra.evaluate / entry_us.evaluate from skills_bruecke.
    Returns list of dicts, one per trading day.
    """
    if not kerzen_5m:
        return []

    from app.backend import skills_bruecke
    entry = skills_bruecke.entry_xetra if boerse == "xetra" else skills_bruecke.entry_us

    # Group 5m candles by trading day
    tage: dict[str, list[Kerze]] = {}
    for k in kerzen_5m:
        tage.setdefault(k.tag, []).append(k)

    result = []
    for tag, kerzen_tag in sorted(tage.items()):
        chart_dict = {
            "symbol": "app",
            "bars": [
                {"t": k.t, "o": k.o, "h": k.h, "l": k.l, "c": k.c, "v": k.v}
                for k in kerzen_tag
            ],
            "prev_close": None,
            "data_time": None,
        }

        # Use end-of-session as now_utc so evaluate sees the full day
        try:
            d = datetime.date.fromisoformat(tag)
            tz = TZ_BERLIN if boerse == "xetra" else TZ_NY
            session_end_local = datetime.datetime(d.year, d.month, d.day, 17, 30 if boerse == "xetra" else 0, 0,
                                                   tzinfo=tz)
            if boerse == "us":
                session_end_local = datetime.datetime(d.year, d.month, d.day, 16, 0, 0, tzinfo=tz)
            now_utc_dt = session_end_local.astimezone(datetime.timezone.utc).replace(tzinfo=None)
            res = entry.evaluate(chart_dict, now_utc_dt)
        except Exception:
            continue

        orb = res.get("opening_range")
        if not orb or not orb.get("complete"):
            continue

        entry_dict: dict = {
            "tag": tag,
            "hoch": orb["high"],
            "tief": orb["low"],
            "mitte": round((orb["high"] + orb["low"]) / 2, 4),
            "status": res.get("status", "waiting"),
            "signal": None,
            "quelle": "Yahoo 5 Min" + (", Xetra ca. 15 Min verzögert" if boerse == "xetra" else ""),
        }

        trig = res.get("trigger")
        if trig and res.get("status") == "triggered":
            preis = trig.get("price") or trig.get("close")
            # Find the UTC timestamp of the trigger bar
            t_val = None
            if "bar_start" in trig:
                for k in kerzen_tag:
                    dt_local = datetime.datetime.fromtimestamp(k.t, tz=TZ_UTC)
                    tz_local = TZ_BERLIN if boerse == "xetra" else TZ_NY
                    dt_lokal = dt_local.astimezone(tz_local)
                    hm = dt_lokal.strftime("%H:%M")
                    if hm == trig["bar_start"]:
                        t_val = k.t
                        break
            if t_val is None and kerzen_tag:
                t_val = kerzen_tag[-1].t
            if preis:
                richtung = "hoch" if trig.get("side", "buy") != "sell" else "tief"
                hoch_tief = "Hoch" if richtung == "hoch" else "Tief"
                entry_dict["signal"] = {
                    "t": t_val,
                    "preis": preis,
                    "richtung": richtung,
                    "text": f"Regel erfüllt: 5-Min-Schluss über dem {hoch_tief} der Eröffnungsspanne",
                }

        result.append(entry_dict)

    return result
