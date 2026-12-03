"""FastAPI dependency functions – importable by routes without circular imports."""
from __future__ import annotations

from app.backend.datasource.cache import Cache
from app.backend import config

_cache: Cache | None = None
_quelle = None


def get_cache() -> Cache:
    global _cache
    if _cache is None:
        _cache = Cache(config.CACHE_DB)
    return _cache


def get_quelle():
    global _quelle
    if _quelle is None:
        if config.APP_FAKE:
            from app.backend.datasource.fake import FakeQuelle
            _quelle = FakeQuelle()
        else:
            from app.backend.datasource.standard import StandardQuelle
            _quelle = StandardQuelle(get_cache())
    return _quelle
