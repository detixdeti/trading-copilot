"""GET /api/ideen"""
from fastapi import APIRouter, Depends, HTTPException, Query
from app.backend.deps import get_quelle, get_cache
from app.backend.ideen import hole_ideen

router = APIRouter()


@router.get("/ideen")
def get_ideen(
    isin: str = Query(...),
    quelle=Depends(get_quelle),
    cache=Depends(get_cache),
):
    ergebnis = hole_ideen(isin, quelle, cache)
    if "fehler" in ergebnis:
        raise HTTPException(status_code=503, detail=ergebnis)
    return ergebnis
