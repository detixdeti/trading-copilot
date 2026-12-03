import pytest
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.gleitend import sma, kreuzungen


def _kerzen(closes: list[float]) -> list[Kerze]:
    return [Kerze(t=i * 86400, tag=f"2026-01-{i+1:02d}", o=c, h=c, l=c, c=c, v=1000)
            for i, c in enumerate(closes)]


def test_sma20_correctness():
    kerzen = _kerzen(list(range(1, 31)))  # 1..30
    result = sma(kerzen, 20)
    assert result[18] is None
    assert result[19] == pytest.approx(10.5)
    assert result[20] == pytest.approx(11.5)


def test_sma_too_few_data():
    kerzen = _kerzen(list(range(1, 26)))  # 25 bars
    assert all(v is None for v in sma(kerzen, 50))
    assert all(v is None for v in sma(kerzen, 200))


def test_sma_length_matches_input():
    kerzen = _kerzen(list(range(1, 31)))
    assert len(sma(kerzen, 20)) == 30


def test_kreuzungen_golden_cross():
    # sma50 goes from below to above sma200
    sma50 = [None, None, 10.0, 11.0]
    sma200 = [None, None, 11.0, 10.5]
    kerzen = _kerzen([1, 2, 3, 4])
    result = kreuzungen(sma50, sma200, kerzen)
    assert len(result) == 1
    assert result[0]["art"] == "golden"
    assert result[0]["t"] == kerzen[3].t


def test_kreuzungen_death_cross():
    sma50 = [None, None, 11.0, 10.0]
    sma200 = [None, None, 10.0, 10.5]
    kerzen = _kerzen([1, 2, 3, 4])
    result = kreuzungen(sma50, sma200, kerzen)
    assert len(result) == 1
    assert result[0]["art"] == "death"


def test_kreuzungen_no_marker_on_first_bar():
    # Both computable from i=0, but should not mark first bar itself
    sma50 = [10.0, 11.0]
    sma200 = [11.0, 10.5]
    kerzen = _kerzen([1, 2])
    result = kreuzungen(sma50, sma200, kerzen)
    # First computable is i=0, cross at i=1 is fine
    assert all(r["t"] != kerzen[0].t for r in result)
