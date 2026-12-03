import pytest
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.bollinger import bollinger


def _kerzen(closes: list[float]) -> list[Kerze]:
    return [Kerze(t=i * 86400, tag=f"2026-01-{i+1:02d}", o=c, h=c + 0.5, l=c - 0.5, c=c, v=1000)
            for i, c in enumerate(closes)]


def test_bollinger_constant_sigma_zero():
    kerzen = _kerzen([100.0] * 25)
    mitte, oben, unten = bollinger(kerzen)
    for m, o, u in zip(mitte[19:], oben[19:], unten[19:]):
        assert m == pytest.approx(100.0)
        assert o == pytest.approx(100.0)
        assert u == pytest.approx(100.0)


def test_bollinger_mitte_equals_sma20():
    from app.backend.indikatoren.gleitend import sma
    closes = [float(i) for i in range(1, 31)]
    kerzen = _kerzen(closes)
    mitte, _, _ = bollinger(kerzen)
    sma20 = sma(kerzen, 20)
    for i in range(19, 30):
        assert mitte[i] == pytest.approx(sma20[i], abs=1e-6)


def test_bollinger_none_before_20():
    kerzen = _kerzen(list(range(1, 31)))
    mitte, oben, unten = bollinger(kerzen)
    assert all(v is None for v in mitte[:19])
    assert all(v is None for v in oben[:19])
    assert all(v is None for v in unten[:19])


def test_bollinger_length():
    kerzen = _kerzen(list(range(1, 31)))
    m, o, u = bollinger(kerzen)
    assert len(m) == len(kerzen)
    assert len(o) == len(kerzen)
    assert len(u) == len(kerzen)
