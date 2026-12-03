from __future__ import annotations
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.pivots import swing_hochs, swing_tiefs
from app.backend.indikatoren.atr import atr as berechne_atr


def _linie_bei_index(idx_a: int, preis_a: float, idx_b: int, preis_b: float, idx: int) -> float:
    """Linear interpolation/extrapolation in index space."""
    if idx_b == idx_a:
        return preis_a
    slope = (preis_b - preis_a) / (idx_b - idx_a)
    return preis_a + slope * (idx - idx_a)


def _kandidaten(
    kerzen: list[Kerze],
    pivot_idxs: list[int],
    atr_wert: float,
    aufwaerts: bool,
) -> dict | None:
    """Find the best trendline candidate from the last 5 swing pivots."""
    pivots = pivot_idxs[-5:]
    if len(pivots) < 2:
        return None

    bestes: dict | None = None
    beste_beruehrungen = 0

    for ai in range(len(pivots)):
        for bi in range(ai + 1, len(pivots)):
            a, b = pivots[ai], pivots[bi]
            preis_a = kerzen[a].l if aufwaerts else kerzen[a].h
            preis_b = kerzen[b].l if aufwaerts else kerzen[b].h

            if aufwaerts and preis_b <= preis_a:
                continue
            if not aufwaerts and preis_b >= preis_a:
                continue

            gebrochen = False
            for j in range(b + 1, len(kerzen)):
                linie_j = _linie_bei_index(a, preis_a, b, preis_b, j)
                if aufwaerts and kerzen[j].c < linie_j - 0.5 * atr_wert:
                    gebrochen = True
                    break
                if not aufwaerts and kerzen[j].c > linie_j + 0.5 * atr_wert:
                    gebrochen = True
                    break

            if gebrochen:
                continue

            # Count touches between a and last candle
            beruehrungen = 2
            for j in range(a + 1, len(kerzen)):
                if j == b:
                    continue
                linie_j = _linie_bei_index(a, preis_a, b, preis_b, j)
                if aufwaerts and abs(kerzen[j].l - linie_j) <= 0.25 * atr_wert:
                    beruehrungen += 1
                elif not aufwaerts and abs(kerzen[j].h - linie_j) <= 0.25 * atr_wert:
                    beruehrungen += 1

            if beruehrungen > beste_beruehrungen or (
                beruehrungen == beste_beruehrungen and bestes is not None and b > bestes["_b"]
            ):
                beste_beruehrungen = beruehrungen
                last_idx = len(kerzen) - 1
                end_preis = _linie_bei_index(a, preis_a, b, preis_b, last_idx)
                bestes = {
                    "art": "aufwaerts" if aufwaerts else "abwaerts",
                    "von": {"t": kerzen[a].t, "preis": round(preis_a, 4)},
                    "bis": {"t": kerzen[last_idx].t, "preis": round(end_preis, 4)},
                    "beruehrungen": beruehrungen,
                    "gebrochen": False,
                    "_b": b,
                }

    return bestes


def trendlinien_berechnen(
    kerzen: list[Kerze],
) -> tuple[dict | None, dict | None]:
    """Returns (aufwaerts, abwaerts), each None if not enough pivots."""
    if len(kerzen) < 15:
        return None, None

    atr_serie = berechne_atr(kerzen)
    atr_wert = next((v for v in reversed(atr_serie) if v is not None), None)
    if not atr_wert:
        return None, None

    k = 3 if len(kerzen) < 50 else 5
    tief_idxs = swing_tiefs(kerzen, k)
    hoch_idxs = swing_hochs(kerzen, k)

    aufwaerts = _kandidaten(kerzen, tief_idxs, atr_wert, aufwaerts=True)
    abwaerts = _kandidaten(kerzen, hoch_idxs, atr_wert, aufwaerts=False)

    # Strip internal key
    if aufwaerts:
        aufwaerts = {k2: v for k2, v in aufwaerts.items() if not k2.startswith("_")}
    if abwaerts:
        abwaerts = {k2: v for k2, v in abwaerts.items() if not k2.startswith("_")}

    return aufwaerts, abwaerts
