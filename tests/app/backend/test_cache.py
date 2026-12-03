import time
import pytest
from app.backend.datasource.cache import Cache


def test_cache_miss(cache):
    inhalt, veraltet = cache.lese("key:missing", 60)
    assert inhalt is None
    assert veraltet is False


def test_cache_frischer_treffer(cache, monkeypatch):
    monkeypatch.setattr(time, "time", lambda: 1000.0)
    cache.schreibe("key:a", "hallo")
    inhalt, veraltet = cache.lese("key:a", 60)
    assert inhalt == "hallo"
    assert veraltet is False


def test_cache_abgelaufen_aber_vorhanden(cache, monkeypatch):
    monkeypatch.setattr(time, "time", lambda: 1000.0)
    cache.schreibe("key:b", "alt")
    # Jump 2 hours into the future
    monkeypatch.setattr(time, "time", lambda: 1000.0 + 7200)
    inhalt, veraltet = cache.lese("key:b", 60)
    assert inhalt == "alt"
    assert veraltet is True  # stale but present


def test_cache_ueberschreiben(cache, monkeypatch):
    monkeypatch.setattr(time, "time", lambda: 1000.0)
    cache.schreibe("key:c", "v1")
    cache.schreibe("key:c", "v2")
    inhalt, _ = cache.lese("key:c", 3600)
    assert inhalt == "v2"


def test_watchlist(cache):
    cache.watchlist_schreibe(["ISIN1", "ISIN2"])
    assert cache.watchlist_lese() == ["ISIN1", "ISIN2"]
    cache.watchlist_schreibe(["ISIN3"])
    assert cache.watchlist_lese() == ["ISIN3"]


def test_instrumente(cache):
    row = {"isin": "DE0007164600", "yahoo": "SAP.DE", "name": "SAP SE",
           "boerse": "xetra", "waehrung": "EUR", "ls_id": "12345"}
    cache.instrument_schreibe(row)
    gelesen = cache.instrument_lese("DE0007164600")
    assert gelesen["yahoo"] == "SAP.DE"
    assert gelesen["ls_id"] == "12345"


def test_fx_tage(cache):
    cache.fx_tage_schreibe([("2026-12-01", "USD", 1.082), ("2026-12-02", "USD", 1.085)])
    assert cache.fx_tag_lese("2026-12-01", "USD") == pytest.approx(1.082)
    assert cache.fx_letzter_bekannter("2026-12-03", "USD") == pytest.approx(1.085)
    assert cache.fx_letzter_bekannter("2026-11-30", "USD") is None
