"""Test ORB calculation with fixed 5m candles (no network)."""
import datetime
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.eroeffnung import eroeffnung_berechnen
from app.backend.zeit import TZ_BERLIN


def _xetra_kerzen() -> list[Kerze]:
    """Simulate a Xetra session on 2026-12-02 (Wednesday).
    Opening range: 09:00-09:15 (bars at 09:00, 09:05, 09:10).
    Then a bar at 09:20 that closes above the opening range high.
    """
    base = datetime.datetime(2026, 12, 2, 9, 0, 0, tzinfo=TZ_BERLIN)
    kerzen = []
    # Opening range bars: 09:00, 09:05, 09:10
    prices = [
        (254.0, 255.0, 253.5, 254.5),  # 09:00
        (254.5, 256.0, 254.0, 255.5),  # 09:05  <- range high = 256.0
        (255.5, 255.8, 254.8, 255.0),  # 09:10
        (255.0, 257.5, 254.9, 257.0),  # 09:20  <- breaks above 256.0 → signal
        (257.0, 258.0, 256.5, 257.5),  # 09:25
    ]
    offsets_min = [0, 5, 10, 20, 25]
    for (o, h, l, c), offset in zip(prices, offsets_min):
        t = int((base + datetime.timedelta(minutes=offset)).timestamp())
        kerzen.append(Kerze(t=t, tag="2026-12-02", o=o, h=h, l=l, c=c, v=10000))
    return kerzen


def test_xetra_orb_hoch_tief():
    kerzen = _xetra_kerzen()
    result = eroeffnung_berechnen(kerzen, "xetra")
    assert len(result) >= 1
    tag = result[0]
    # Range: max(255.0, 256.0, 255.8) = 256.0, min(253.5, 254.0, 254.8) = 253.5
    assert tag["hoch"] == 256.0
    assert tag["tief"] == 253.5
    assert abs(tag["mitte"] - (256.0 + 253.5) / 2) < 0.01


def test_xetra_orb_signal():
    kerzen = _xetra_kerzen()
    result = eroeffnung_berechnen(kerzen, "xetra")
    assert len(result) >= 1
    tag = result[0]
    # Bar at 09:20 closes at 257.0 > 256.0 → triggered
    assert tag["status"] == "triggered"
    assert tag["signal"] is not None
    assert tag["signal"]["richtung"] == "hoch"
    assert "Regel erfüllt" in tag["signal"]["text"]


def test_orb_leer_ohne_kerzen():
    result = eroeffnung_berechnen([], "xetra")
    assert result == []
