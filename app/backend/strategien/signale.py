from __future__ import annotations

from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.eroeffnung import eroeffnung_berechnen
from app.backend.indikatoren.gleitend import sma


def orb_signale(kerzen_5m: list[Kerze], boerse: str) -> list[dict]:
    """ORB signals per trading day from 5m candles."""
    tage = eroeffnung_berechnen(kerzen_5m, boerse)
    result = []
    for tag in tage:
        sig = tag.get("signal")
        if sig:
            result.append({
                "t": sig["t"],
                "richtung": sig["richtung"],
                "text": "Regel erfüllt: ORB",
            })
    return result


def ausbruch20_signale(tageskerzen: list[Kerze], seite: str = "long") -> list[dict]:
    """Donchian-20 breakout signals. No repeat-fire: only the first close outside."""
    if len(tageskerzen) < 21:
        return []

    result = []
    # Track whether we're currently "in a signal" (avoid dauerfeuer)
    in_position = False

    for i in range(20, len(tageskerzen)):
        fenster = tageskerzen[i - 20:i]
        c = tageskerzen[i].c

        if seite == "long":
            kanal_hoch = max(k.h for k in fenster)
            if not in_position and c > kanal_hoch:
                result.append({
                    "t": tageskerzen[i].t,
                    "richtung": "hoch",
                    "text": "Regel erfüllt: Schluss über 20-Tage-Hoch",
                })
                in_position = True
            elif c <= kanal_hoch:
                in_position = False
        else:
            kanal_tief = min(k.l for k in fenster)
            if not in_position and c < kanal_tief:
                result.append({
                    "t": tageskerzen[i].t,
                    "richtung": "tief",
                    "text": "Regel erfüllt: Schluss unter 20-Tage-Tief",
                })
                in_position = True
            elif c >= kanal_tief:
                in_position = False

    return result


def ma_kreuz_signale(tageskerzen: list[Kerze], seite: str = "long") -> list[dict]:
    """SMA20 crosses SMA50 signals."""
    if len(tageskerzen) < 51:
        return []

    sma20 = sma(tageskerzen, 20)
    sma50 = sma(tageskerzen, 50)
    result = []

    for i in range(1, len(tageskerzen)):
        a20, a50 = sma20[i - 1], sma50[i - 1]
        b20, b50 = sma20[i], sma50[i]
        if any(v is None for v in (a20, a50, b20, b50)):
            continue

        if seite == "long" and a20 <= a50 and b20 > b50:
            result.append({
                "t": tageskerzen[i].t,
                "richtung": "hoch",
                "text": "Regel erfüllt: SMA20 kreuzt SMA50 nach oben",
            })
        elif seite == "short" and a20 >= a50 and b20 < b50:
            result.append({
                "t": tageskerzen[i].t,
                "richtung": "tief",
                "text": "Regel erfüllt: SMA20 kreuzt SMA50 nach unten",
            })

    return result
