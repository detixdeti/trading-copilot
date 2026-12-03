from fastapi import APIRouter, Depends, HTTPException, Query
from app.backend.deps import get_quelle, get_cache
from app.backend.modelle import ChartAntwort, KerzeAntwort, InstrumentMitZeitzone
from app.backend.datasource.basis import QuelleFehler, Instrument
from app.backend import waehrung as _waehrung
from app.backend.indikatoren import berechne_ebenen
from app.backend.indikatoren.eroeffnung import eroeffnung_berechnen

router = APIRouter()

_ZEITZONEN = {"xetra": "Europe/Berlin", "us": "America/New_York"}

ZEITRAUM_INTERVALL = {
    "5m":  ("5m",  "5d"),
    "15m": ("5m",  "5d"),   # 15m: fetch 5m, aggregate in StandardQuelle
    "1d":  ("1d",  "2y"),
    "1w":  ("1d",  "2y"),   # 1w: fetch 1d, aggregate
}


@router.get("/chart", response_model=ChartAntwort)
def get_chart(
    isin: str = Query(...),
    zeitraum: str = Query("1d"),
    atr_aus_zeitraum: bool = Query(False),
    quelle=Depends(get_quelle),
    cache=Depends(get_cache),
):
    if zeitraum not in ZEITRAUM_INTERVALL:
        raise HTTPException(status_code=400, detail={"fehler": "zeitraum muss 5m, 15m, 1d oder 1w sein"})

    intervall, spanne = ZEITRAUM_INTERVALL[zeitraum]

    # Resolve instrument
    row = cache.instrument_lese(isin)
    if row:
        inst = Instrument(isin=row["isin"], yahoo=row["yahoo"], name=row["name"],
                          boerse=row["boerse"], waehrung=row["waehrung"])
    else:
        try:
            instrumente = quelle.suche(isin)
        except QuelleFehler as e:
            raise HTTPException(status_code=503, detail={"fehler": str(e)})
        if not instrumente:
            raise HTTPException(status_code=404, detail={"fehler": f"Instrument nicht gefunden: {isin}"})
        inst = instrumente[0]

    try:
        satz = quelle.kerzen(inst, intervall, spanne)
    except QuelleFehler as e:
        raise HTTPException(status_code=503, detail={"fehler": str(e)})

    if not satz.kerzen and satz.veraltet:
        raise HTTPException(status_code=503, detail={"fehler": "Datenquelle nicht erreichbar und kein Cache vorhanden."})

    # For 15m/1w: aggregate
    kerzen = satz.kerzen
    if zeitraum == "15m":
        from app.backend.aggregation import fuenf_zu_fuenfzehn
        kerzen = fuenf_zu_fuenfzehn(kerzen, inst.boerse)
    elif zeitraum == "1w":
        from app.backend.aggregation import tag_zu_woche
        kerzen = tag_zu_woche(kerzen)

    kerzen_antwort = [
        KerzeAntwort(t=k.t, tag=k.tag, o=round(k.o, 4), h=round(k.h, 4),
                     l=round(k.l, 4), c=round(k.c, 4), v=k.v)
        for k in kerzen
    ]

    fx_anzeige = _waehrung.anzeige(inst.waehrung, satz.fx) if satz.fx else None

    # --- Tageskerzen für ATR-Stop (immer holen) ---
    tageskerzen = []
    try:
        tages_satz = quelle.kerzen(inst, "1d", "2y")
        tageskerzen = tages_satz.kerzen
    except Exception:
        pass

    # --- Ebenen ---
    ebenen = berechne_ebenen(kerzen, zeitraum, tageskerzen, atr_aus_zeitraum=atr_aus_zeitraum)

    # --- ORB (nur bei 5m/15m) ---
    if zeitraum in ("5m", "15m") and satz.kerzen:
        kerzen_5m = satz.kerzen  # already fetched as 5m
        try:
            orb = eroeffnung_berechnen(kerzen_5m, inst.boerse)
            ebenen["eroeffnung"] = orb if orb else None
        except Exception:
            ebenen["eroeffnung"] = None

    return ChartAntwort(
        instrument=InstrumentMitZeitzone(
            isin=inst.isin, yahoo=inst.yahoo, name=inst.name,
            boerse=inst.boerse,
            zeitzone=_ZEITZONEN.get(inst.boerse, "Europe/Berlin"),
        ),
        zeitraum=zeitraum,
        waehrung="EUR",
        fx=satz.fx,
        fx_anzeige=fx_anzeige,
        stand=satz.stand,
        veraltet=satz.veraltet,
        kerzen=kerzen_antwort,
        ebenen=ebenen,
    )
