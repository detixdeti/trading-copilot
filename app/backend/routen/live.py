"""GET /api/live – Server-Sent Events for live prices."""
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from app.backend.deps import get_quelle, get_cache
from app.backend.live import live_stream

router = APIRouter()


@router.get("/live")
async def get_live(
    isins: str = Query(..., description="Comma-separated ISINs"),
    quelle=Depends(get_quelle),
    cache=Depends(get_cache),
):
    isin_liste = [i.strip() for i in isins.split(",") if i.strip()]

    async def generator():
        async for chunk in live_stream(isin_liste, quelle, cache):
            yield chunk

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
