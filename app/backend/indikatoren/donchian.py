from __future__ import annotations
from app.backend.datasource.basis import Kerze


def donchian(
    kerzen: list[Kerze],
    zeitraum: str,
    tageskerzen: list[Kerze],
    n: int = 20,
) -> dict:
    """Donchian channel.
    1d/1w: channel from kerzen, breakout arrows.
    5m/15m: oben/unten = 20-day high/low from tageskerzen (horizontal lines).
    """
    intraday = zeitraum in ("5m", "15m")

    if intraday:
        if len(tageskerzen) >= n:
            basis = tageskerzen[-n:]
            oben_val = max(k.h for k in basis)
            unten_val = min(k.l for k in basis)
        elif tageskerzen:
            oben_val = max(k.h for k in tageskerzen)
            unten_val = min(k.l for k in tageskerzen)
        else:
            oben_val = None
            unten_val = None
        return {
            "oben": [oben_val] * len(kerzen),
            "unten": [unten_val] * len(kerzen),
            "laenge": n,
            "einheit": "20-Tage-Hoch/-Tief",
            "ausbrueche": [],
        }

    oben_serie: list[float | None] = []
    unten_serie: list[float | None] = []
    ausbrueche = []

    for i in range(len(kerzen)):
        if i < n:
            oben_serie.append(None)
            unten_serie.append(None)
        else:
            fenster = kerzen[i - n:i]
            ob = max(k.h for k in fenster)
            un = min(k.l for k in fenster)
            oben_serie.append(ob)
            unten_serie.append(un)

            # Breakout: close crosses the previous channel
            if i >= n + 1:
                prev_ob = oben_serie[i - 1]
                prev_un = unten_serie[i - 1]
                c = kerzen[i].c
                prev_c = kerzen[i - 1].c
                if prev_ob is not None and c > prev_ob and prev_c <= prev_ob:
                    ausbrueche.append({
                        "t": kerzen[i].t,
                        "richtung": "hoch",
                        "text": f"Regel erfüllt: Schluss über {n}-Tage-Hoch",
                    })
                elif prev_un is not None and c < prev_un and prev_c >= prev_un:
                    ausbrueche.append({
                        "t": kerzen[i].t,
                        "richtung": "tief",
                        "text": f"Regel erfüllt: Schluss unter {n}-Tage-Tief",
                    })

    einheit = "Wochen" if zeitraum == "1w" else "Tage"
    return {
        "oben": oben_serie,
        "unten": unten_serie,
        "laenge": n,
        "einheit": einheit,
        "ausbrueche": ausbrueche,
    }
