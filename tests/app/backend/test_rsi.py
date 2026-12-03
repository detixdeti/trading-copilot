import pytest
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.rsi import rsi


def _kerzen(closes: list[float]) -> list[Kerze]:
    return [Kerze(t=i * 86400, tag=f"2026-01-{i+1:02d}", o=c, h=c + 1, l=c - 1, c=c, v=1000)
            for i, c in enumerate(closes)]


def test_rsi_all_none_too_few():
    kerzen = _kerzen([100.0] * 10)
    result = rsi(kerzen)
    assert all(v is None for v in result)


def test_rsi_flat_g_v_zero_returns_50():
    # Constant prices → G=V=0 → 50 (differs from ideas.rsi which returns 100)
    kerzen = _kerzen([100.0] * 20)
    result = rsi(kerzen)
    for v in result[14:]:
        assert v == pytest.approx(50.0)


def test_rsi_all_up_v_zero_returns_100():
    closes = [100.0 + i for i in range(20)]
    kerzen = _kerzen(closes)
    result = rsi(kerzen)
    assert result[14] == pytest.approx(100.0)


def test_rsi_none_for_i_lt_14():
    kerzen = _kerzen(list(range(1, 21)))
    result = rsi(kerzen)
    assert all(v is None for v in result[:14])
    assert result[14] is not None


def test_rsi_length():
    kerzen = _kerzen(list(range(1, 31)))
    assert len(rsi(kerzen)) == 30


def test_rsi_last_value_matches_ideas(kein_netz):
    """Last RSI value should match ideas.rsi(closes) on the same data."""
    from app.backend import skills_bruecke
    closes = [float(100 + i * 0.5 + (i % 3) * 0.3) for i in range(30)]
    kerzen = _kerzen(closes)
    our_last = next(v for v in reversed(rsi(kerzen)) if v is not None)
    ideas_val = skills_bruecke.ideas.rsi(closes)
    # ideas.rsi uses same Wilder formula — allow small rounding difference
    assert abs(our_last - ideas_val) <= 1.0, (
        f"RSI mismatch: ours={our_last:.4f}, ideas={ideas_val:.4f}. "
        "If this is the documented G=V=0 divergence, check the data."
    )
