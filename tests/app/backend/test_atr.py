import pytest
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.atr import true_range, atr, stop_vorschlag


def _kerze(t, o, h, l, c):
    return Kerze(t=t, tag=f"2026-{t}", o=o, h=h, l=l, c=c, v=1000)


def test_true_range_first_bar():
    kerzen = [_kerze(1, 100, 110, 90, 105)]
    assert true_range(kerzen)[0] == pytest.approx(20.0)


def test_true_range_subsequent():
    kerzen = [
        _kerze(1, 100, 110, 90, 105),
        _kerze(2, 105, 115, 95, 100),  # h-l=20, |h-prev_c|=10, |l-prev_c|=10 → max=20
        _kerze(3, 100, 106, 98, 104),  # h-l=8, |h-prev_c|=6, |l-prev_c|=2 → max=8
    ]
    tr = true_range(kerzen)
    assert tr[0] == pytest.approx(20.0)
    assert tr[1] == pytest.approx(20.0)
    assert tr[2] == pytest.approx(8.0)


def test_true_range_prev_close_outside():
    # Previous close far above current bar → |h - prev_c| is large
    kerzen = [
        _kerze(1, 100, 110, 90, 150),  # prev close = 150
        _kerze(2, 100, 110, 90, 100),  # h-l=20, |h-prev_c|=40, |l-prev_c|=60 → 60
    ]
    assert true_range(kerzen)[1] == pytest.approx(60.0)


def test_atr_14_bars():
    closes = [100.0 + i for i in range(15)]
    kerzen = [Kerze(t=i, tag=str(i), o=c, h=c + 1, l=c - 1, c=c, v=1000) for i, c in enumerate(closes)]
    result = atr(kerzen)
    assert len(result) == 15
    assert all(v is not None for v in result)


def test_atr_last_matches_ideas(kein_netz):
    from app.backend import skills_bruecke
    closes = [float(100 + i + (i % 3)) for i in range(30)]
    highs = [c + 2 for c in closes]
    lows = [c - 2 for c in closes]
    kerzen = [Kerze(t=i, tag=str(i), o=c, h=h, l=l, c=c, v=1000)
              for i, (c, h, l) in enumerate(zip(closes, highs, lows))]
    our_last = next(v for v in reversed(atr(kerzen)) if v is not None)
    bars = [{"h": h, "l": l, "c": c} for h, l, c in zip(highs, lows, closes)]
    ideas_val = skills_bruecke.ideas.atr(bars)
    assert abs(our_last - ideas_val) <= 0.01, f"ATR mismatch: ours={our_last:.4f}, ideas={ideas_val:.4f}"


def test_stop_vorschlag_basic():
    closes = [100.0 + i for i in range(20)]
    kerzen = [Kerze(t=i, tag=str(i), o=c, h=c + 1, l=c - 1, c=c, v=1000) for i, c in enumerate(closes)]
    result = stop_vorschlag(kerzen, kerzen)
    assert result is not None
    assert result["preis"] < kerzen[-1].c
    assert result["faktor"] == 2.0


def test_stop_vorschlag_none_when_negative():
    kerzen = [Kerze(t=0, tag="x", o=1.0, h=1.5, l=0.5, c=1.0, v=100)]
    # ATR = 1.0, stop = 1.0 - 2*1.0 = -1.0 → None
    result = stop_vorschlag(kerzen, kerzen)
    assert result is None
