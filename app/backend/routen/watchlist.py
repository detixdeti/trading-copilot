from fastapi import APIRouter, Depends, HTTPException
from app.backend.deps import get_quelle, get_cache
from app.backend.modelle import WatchlistAntwort, WatchlistEingabe, InstrumentAntwort
from app.backend.datasource.basis import QuelleFehler

router = APIRouter()


@router.get("/watchlist", response_model=WatchlistAntwort)
def get_watchlist(quelle=Depends(get_quelle), cache=Depends(get_cache)):
    isins = cache.watchlist_lese()
    eintraege = []
    for isin in isins:
        row = cache.instrument_lese(isin)
        if row:
            eintraege.append(InstrumentAntwort(
                isin=row["isin"], yahoo=row["yahoo"], name=row["name"],
                boerse=row["boerse"], waehrung=row["waehrung"],
            ))
    return WatchlistAntwort(eintraege=eintraege)


@router.put("/watchlist", response_model=WatchlistAntwort)
def put_watchlist(body: WatchlistEingabe, quelle=Depends(get_quelle), cache=Depends(get_cache)):
    for isin in body.isins:
        if not cache.instrument_lese(isin):
            try:
                instrumente = quelle.suche(isin)
                if not instrumente:
                    raise HTTPException(status_code=404, detail={"fehler": f"Instrument nicht gefunden: {isin}"})
            except QuelleFehler as e:
                raise HTTPException(status_code=503, detail={"fehler": str(e)})
    cache.watchlist_schreibe(body.isins)
    return get_watchlist(quelle=quelle, cache=cache)
