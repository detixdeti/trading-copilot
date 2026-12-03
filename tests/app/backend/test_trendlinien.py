from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.trendlinien import trendlinien_berechnen


def _aufwaerts_kerzen() -> list[Kerze]:
    """Candles with 3 rising swing lows at indices 5, 15, 25."""
    kerzen = []
    # Rising pattern with clear troughs
    for i in range(35):
        if i == 5:
            l, h, c = 95.0, 97.0, 96.0
        elif i == 15:
            l, h, c = 100.0, 102.0, 101.0
        elif i == 25:
            l, h, c = 105.0, 107.0, 106.0
        else:
            l = 98.0 + i * 0.3
            h = l + 3
            c = l + 1.5
        kerzen.append(Kerze(t=i * 86400, tag=f"2026-{i:02d}",
                            o=c - 0.5, h=h, l=l, c=c, v=1000))
    return kerzen


def test_aufwaerts_trendlinie():
    kerzen = _aufwaerts_kerzen()
    aufwaerts, abwaerts = trendlinien_berechnen(kerzen)
    # Should find an upward trendline with at least 2 touches
    assert aufwaerts is not None
    assert aufwaerts["art"] == "aufwaerts"
    assert aufwaerts["beruehrungen"] >= 2
    assert not aufwaerts["gebrochen"]


def test_trendlinie_has_required_keys():
    kerzen = _aufwaerts_kerzen()
    auf, ab = trendlinien_berechnen(kerzen)
    if auf:
        assert "von" in auf and "bis" in auf
        assert "t" in auf["von"] and "preis" in auf["von"]
        assert "t" in auf["bis"] and "preis" in auf["bis"]


def test_zu_wenige_pivots_gibt_none():
    # Only 10 flat candles → no swing pivots
    kerzen = [Kerze(t=i, tag=str(i), o=100, h=100.5, l=99.5, c=100, v=1000) for i in range(10)]
    auf, ab = trendlinien_berechnen(kerzen)
    assert auf is None
    assert ab is None
