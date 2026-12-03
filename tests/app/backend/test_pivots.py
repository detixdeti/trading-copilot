from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.pivots import swing_hochs, swing_tiefs


def _kerzen_mit_muster() -> list[Kerze]:
    """
    Create candles with clear swing high at index 10 and swing low at index 20.
    Indices 0-9: rising, 10: peak, 11-19: falling, 20: trough, 21-29: rising
    """
    kerzen = []
    for i in range(30):
        if i <= 10:
            h = 100 + i
        elif i <= 20:
            h = 100 + (20 - i)
        else:
            h = 100 + (i - 20)
        l = h - 1
        kerzen.append(Kerze(t=i * 86400, tag=f"2026-{i:02d}", o=h - 0.5, h=h, l=l, c=h - 0.5, v=1000))
    return kerzen


def test_swing_hoch_erkannt():
    kerzen = _kerzen_mit_muster()
    hochs = swing_hochs(kerzen, k=5)
    assert 10 in hochs


def test_swing_tief_erkannt():
    kerzen = _kerzen_mit_muster()
    tiefs = swing_tiefs(kerzen, k=5)
    assert 20 in tiefs


def test_keine_pivots_in_letzten_k_kerzen():
    kerzen = _kerzen_mit_muster()
    k = 5
    hochs = swing_hochs(kerzen, k=k)
    tiefs = swing_tiefs(kerzen, k=k)
    n = len(kerzen)
    assert all(i < n - k for i in hochs)
    assert all(i < n - k for i in tiefs)


def test_plateau_erste_kerze_zaehlt():
    # Flat top at indices 5,6,7
    kerzen = []
    highs = [1, 2, 3, 4, 5, 6, 6, 6, 5, 4, 3, 2, 1, 2, 3, 4, 5]
    for i, h in enumerate(highs):
        kerzen.append(Kerze(t=i * 86400, tag=str(i), o=h - 0.5, h=float(h), l=float(h) - 1, c=float(h) - 0.5, v=1000))
    # With k=3: swing high should be at index 5 (first of the plateau 5,6,6,6)
    # Actually 5 has h=6 and needs h[5]>h[j] for j in [2,3,4] → yes (3,4,5<6)
    # and h[5]>=h[j] for j in [6,7,8] → 6>=6>=6>=5 yes
    hochs = swing_hochs(kerzen, k=3)
    assert 5 in hochs
    assert 6 not in hochs  # plateau: only first
