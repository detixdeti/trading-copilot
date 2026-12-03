from __future__ import annotations
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.pivots import swing_hochs, swing_tiefs
from app.backend.indikatoren.atr import atr as berechne_atr


def zonen_berechnen(
    kerzen: list[Kerze], top_n: int = 4
) -> tuple[list[dict], str | None]:
    """Bundle pivot prices into support/resistance zones.
    Requires >= 2 touches. Stärke = beruehrungen + 0.5*(pivots in last 60 bars).
    Returns (zones, hint_or_None).
    """
    if len(kerzen) < 15:
        return [], "Zu wenig Daten für Zonen"

    atr_serie = berechne_atr(kerzen)
    atr_wert = next((v for v in reversed(atr_serie) if v is not None), None)
    if not atr_wert:
        return [], "ATR nicht berechenbar"

    k = 3 if len(kerzen) < 50 else 5
    hoch_idxs = swing_hochs(kerzen, k)
    tief_idxs = swing_tiefs(kerzen, k)

    all_pivot_preise: list[tuple[float, int]] = []  # (preis, idx)
    for i in hoch_idxs:
        all_pivot_preise.append((kerzen[i].h, i))
    for i in tief_idxs:
        all_pivot_preise.append((kerzen[i].l, i))

    if len(all_pivot_preise) < 2:
        return [], "Zu wenige Swing-Punkte für Zonen"

    threshold = 0.5 * atr_wert
    recent_cutoff = max(0, len(kerzen) - 60)

    # Cluster pivots into zones
    all_pivot_preise.sort(key=lambda x: x[0])
    clusters: list[list[tuple[float, int]]] = []
    for preis, idx in all_pivot_preise:
        placed = False
        for cluster in clusters:
            mean = sum(p for p, _ in cluster) / len(cluster)
            if abs(preis - mean) <= threshold:
                cluster.append((preis, idx))
                placed = True
                break
        if not placed:
            clusters.append([(preis, idx)])

    letzter_schluss = kerzen[-1].c
    zonen = []
    for cluster in clusters:
        if len(cluster) < 2:
            continue
        preise = [p for p, _ in cluster]
        idxs = [i for _, i in cluster]
        von = min(preise)
        bis = max(preise)
        if bis - von < 0.1 * atr_wert:
            bis = von + 0.1 * atr_wert
        beruehrungen = len(cluster)
        recent = sum(1 for i in idxs if i >= recent_cutoff)
        staerke = round(beruehrungen + 0.5 * recent, 1)
        mitte = (von + bis) / 2
        if letzter_schluss > bis:
            art = "unterstuetzung"
        elif letzter_schluss < von:
            art = "widerstand"
        else:
            art = "im_kurs"
        zonen.append({
            "von": round(von, 4),
            "bis": round(bis, 4),
            "art": art,
            "beruehrungen": beruehrungen,
            "staerke": staerke,
        })

    zonen.sort(key=lambda z: z["staerke"], reverse=True)
    zonen = zonen[:top_n]
    if not zonen:
        return [], "Keine Zonen mit mindestens 2 Berührungen"
    return zonen, None
