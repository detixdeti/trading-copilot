from fastapi import APIRouter, Depends, HTTPException, Query
from app.backend.deps import get_quelle
from app.backend.modelle import SucheAntwort, InstrumentAntwort
from app.backend.datasource.basis import QuelleFehler

router = APIRouter()


@router.get("/suche", response_model=SucheAntwort)
def suche(q: str = Query(..., min_length=1), quelle=Depends(get_quelle)):
    try:
        instrumente = quelle.suche(q)
    except QuelleFehler as e:
        raise HTTPException(status_code=503, detail={"fehler": str(e)})
    treffer = [
        InstrumentAntwort(isin=inst.isin, yahoo=inst.yahoo, name=inst.name,
                          boerse=inst.boerse, waehrung=inst.waehrung)
        for inst in instrumente
    ]
    return SucheAntwort(treffer=treffer)
