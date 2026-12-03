"""Tests for candle aggregation."""
import pytest
from app.backend.datasource.basis import Kerze
from app.backend.aggregation import fuenf_zu_fuenfzehn, tag_zu_woche, tageskerze_aus_fuenf


def _k(t, tag, o, h, l, c, v=1000):
    return Kerze(t=t, tag=tag, o=o, h=h, l=l, c=c, v=v)


# --- 5m → 15m ---------------------------------------------------------------

def test_fuenf_zu_fuenfzehn_xetra():
    # Xetra session starts 09:00 Berlin.
    # 09:00, 09:05, 09:10 → one 15m candle
    # Using 2026-12-03 (UTC+1 = Berlin) → 09:00 Berlin = 08:00 UTC
    t0 = 1796295600  # 2026-12-03 08:00:00 UTC (09:00 Berlin)
    kerzen = [
        _k(t0 + 0*300, "2026-12-03", 230.0, 232.0, 229.5, 231.0),
        _k(t0 + 1*300, "2026-12-03", 231.0, 233.0, 230.5, 232.0),
        _k(t0 + 2*300, "2026-12-03", 232.0, 234.0, 231.5, 233.0),
        _k(t0 + 3*300, "2026-12-03", 233.0, 235.0, 232.5, 234.0),
    ]
    result = fuenf_zu_fuenfzehn(kerzen, "xetra")
    assert len(result) >= 1
    # First 15m bar: o=230.0, h=max, l=min, c=233.0, v=3000
    first = result[0]
    assert first.o == pytest.approx(230.0)
    assert first.h == pytest.approx(234.0)
    assert first.l == pytest.approx(229.5)
    assert first.c == pytest.approx(233.0)


def test_fuenf_zu_fuenfzehn_leer():
    assert fuenf_zu_fuenfzehn([], "xetra") == []


# --- 1d → 1w ----------------------------------------------------------------

def test_tag_zu_woche_gleiche_woche():
    kerzen = [
        _k(1795900800, "2026-11-30", 230.0, 232.0, 229.5, 231.0),  # Monday
        _k(1795987200, "2026-12-01", 231.0, 233.0, 230.0, 232.0),  # Tuesday
        _k(1796073600, "2026-12-02", 232.0, 234.0, 231.0, 233.0),  # Wednesday
        _k(1796160000, "2026-12-03", 233.0, 235.0, 232.0, 234.0),  # Thursday
        _k(1796246400, "2026-12-04", 234.0, 236.0, 233.0, 235.0),  # Friday
    ]
    result = tag_zu_woche(kerzen)
    assert len(result) == 1
    w = result[0]
    assert w.o == pytest.approx(230.0)       # open of first day
    assert w.h == pytest.approx(236.0)       # max high
    assert w.l == pytest.approx(229.5)       # min low
    assert w.c == pytest.approx(235.0)       # close of last day
    assert w.v == 5000
    assert w.tag == "2026-11-30"             # Monday of that week


def test_tag_zu_woche_zwei_wochen():
    kerzen = [
        _k(1796160000, "2026-12-03", 230.0, 232.0, 229.5, 231.0),  # Thursday W1
        _k(1796246400, "2026-12-04", 231.0, 233.0, 230.0, 232.0),  # Friday W1
        _k(1796505600, "2026-12-07", 233.0, 235.0, 232.0, 234.0),  # Monday W2
        _k(1796592000, "2026-12-08", 234.0, 236.0, 233.0, 235.0),  # Tuesday W2
    ]
    result = tag_zu_woche(kerzen)
    assert len(result) == 2


# --- tageskerze aus 5m ------------------------------------------------------

def test_tageskerze_aus_fuenf():
    kerzen = [
        _k(1796284800, "2026-12-03", 254.0, 255.0, 253.5, 254.5),
        _k(1796285100, "2026-12-03", 254.5, 255.5, 254.0, 255.0),
        _k(1796285400, "2026-12-03", 255.0, 256.0, 254.5, 255.5),
    ]
    result = tageskerze_aus_fuenf(kerzen, "2026-12-03")
    assert result is not None
    assert result.o == pytest.approx(254.0)
    assert result.h == pytest.approx(256.0)
    assert result.l == pytest.approx(253.5)
    assert result.c == pytest.approx(255.5)
    assert result.v == 3000


def test_tageskerze_kein_datum():
    kerzen = [_k(1796284800, "2026-12-02", 254.0, 255.0, 253.5, 254.5)]
    assert tageskerze_aus_fuenf(kerzen, "2026-12-03") is None
