from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.backend.deps import get_quelle, get_cache
from app.backend.datasource.basis import QuelleFehler, Instrument
from app.backend.strategien import STRATEGIEN
from app.backend.strategien.signale import orb_signale, ausbruch20_signale, ma_kreuz_signale
from app.backend.strategien.backtest import backtest

router = APIRouter()

_REGELN = {
    "orb": (
        "Einstieg: Erste 5-Min-Kerze, die über dem Hoch (long) oder unter dem Tief (short) "
        "der Eröffnungsspanne schließt. Ausstieg: Stop an der Spannenmitte oder zum Sitzungsende."
    ),
    "ausbruch20": (
        "Einstieg: Tagesschluss über dem Hoch der 20 Vortage (long) bzw. "
        "unter dem Tief der 20 Vortage (short). Ausstieg: Stop 2×ATR(14) oder nach 5 Handelstagen."
    ),
    "ma_kreuz": (
        "Einstieg: SMA20 kreuzt SMA50 nach oben (long) bzw. nach unten (short). "
        "Ausstieg: Stop 2×ATR(14) oder nach 5 Handelstagen zum Schluss."
    ),
}


@router.get("/strategie")
def get_strategie(
    isin: str = Query(...),
    name: str = Query("ausbruch20"),
    seite: str = Query("long"),
    quelle=Depends(get_quelle),
    cache=Depends(get_cache),
):
    if name not in STRATEGIEN:
        raise HTTPException(status_code=400, detail={"fehler": f"Unbekannte Strategie: {name}. Erlaubt: {list(STRATEGIEN)}"})
    if seite not in ("long", "short"):
        raise HTTPException(status_code=400, detail={"fehler": "seite muss 'long' oder 'short' sein"})

    strategie_info = STRATEGIEN[name]

    # Resolve instrument
    row = cache.instrument_lese(isin)
    if row:
        inst = Instrument(isin=row["isin"], yahoo=row["yahoo"], name=row["name"],
                          boerse=row["boerse"], waehrung=row["waehrung"])
    else:
        try:
            gefunden = quelle.suche(isin)
        except QuelleFehler as e:
            raise HTTPException(status_code=503, detail={"fehler": str(e)})
        if not gefunden:
            raise HTTPException(status_code=404, detail={"fehler": f"Instrument nicht gefunden: {isin}"})
        inst = gefunden[0]

    try:
        if name == "orb":
            satz = quelle.kerzen(inst, "5m", "5d")
            kerzen = satz.kerzen
            sigs = orb_signale(kerzen, inst.boerse)
            kennzahlen = backtest(kerzen, sigs, seite=seite)
        else:
            satz = quelle.kerzen(inst, "1d", "2y")
            kerzen = satz.kerzen
            if name == "ausbruch20":
                sigs = ausbruch20_signale(kerzen, seite=seite)
            else:
                sigs = ma_kreuz_signale(kerzen, seite=seite)
            kennzahlen = backtest(kerzen, sigs, seite=seite)
    except QuelleFehler as e:
        raise HTTPException(status_code=503, detail={"fehler": str(e)})

    von = kerzen[0].tag if kerzen else ""
    bis = kerzen[-1].tag if kerzen else ""

    return {
        "strategie": name,
        "titel": strategie_info["titel"],
        "zeitraum": strategie_info["zeitraum"],
        "von": von,
        "bis": bis,
        "regel": _REGELN[name],
        "signale": sigs,
        "kennzahlen": kennzahlen,
        "fusszeile": "Regel-Auswertung, keine Prognose und keine Anlageberatung",
    }
