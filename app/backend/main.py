"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.backend import config
from app.backend.deps import get_cache, get_quelle  # re-export for dependency_overrides
from app.backend.routen import status, suche, watchlist, chart, journal, ideen, live as live_route, strategie

app = FastAPI(title="Trading Copilot", version=config.VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "PUT", "POST"],
    allow_headers=["*"],
)

app.include_router(status.router, prefix="/api")
app.include_router(suche.router, prefix="/api")
app.include_router(watchlist.router, prefix="/api")
app.include_router(chart.router, prefix="/api")
app.include_router(journal.router, prefix="/api")
app.include_router(ideen.router, prefix="/api")
app.include_router(live_route.router, prefix="/api")
app.include_router(strategie.router, prefix="/api")

# Serve built frontend in container mode (dist/ exists after `npm run build`)
from pathlib import Path as _Path
_DIST = _Path(__file__).parent.parent / "frontend" / "dist"
if _DIST.exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="static")
