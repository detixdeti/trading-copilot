import pytest
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.donchian import donchian


def _kerzen(n: int, base: float = 100.0) -> list[Kerze]:
    return [Kerze(t=i * 86400, tag=f"2026-{i:02d}", o=base + i * 0.1,
                  h=base + i * 0.1 + 1, l=base + i * 0.1 - 1, c=base + i * 0.1, v=1000)
            for i in range(n)]


def test_donchian_oben_index_20():
    kerzen = _kerzen(25)
    result = donchian(kerzen, "1d", kerzen, n=20)
    # oben[20] = max(h[0..19])
    expected = max(kerzen[j].h for j in range(0, 20))
    assert result["oben"][20] == pytest.approx(expected)


def test_donchian_none_before_n():
    kerzen = _kerzen(25)
    result = donchian(kerzen, "1d", kerzen, n=20)
    assert all(v is None for v in result["oben"][:20])
    assert all(v is None for v in result["unten"][:20])


def test_donchian_ausbruch_hoch():
    # Create candles where last one breaks above the channel
    kerzen = _kerzen(25)
    # Last candle has very high close
    from dataclasses import replace
    kerzen[-1] = replace(kerzen[-1], c=999.0)
    result = donchian(kerzen, "1d", kerzen, n=20)
    ausbrueche = result["ausbrueche"]
    assert len(ausbrueche) >= 1
    assert ausbrueche[-1]["richtung"] == "hoch"
    assert "Regel erfüllt" in ausbrueche[-1]["text"]


def test_donchian_intraday_nutzt_tageskerzen():
    kerzen_5m = _kerzen(50)  # 5m candles
    tageskerzen = _kerzen(25, base=200.0)  # different values
    result = donchian(kerzen_5m, "5m", tageskerzen, n=20)
    # oben should come from tageskerzen, not kerzen_5m
    expected_oben = max(k.h for k in tageskerzen[-20:])
    assert result["oben"][0] == pytest.approx(expected_oben)
    assert result["einheit"] == "20-Tage-Hoch/-Tief"
    assert result["ausbrueche"] == []


def test_donchian_einheit_wochen():
    kerzen = _kerzen(25)
    result = donchian(kerzen, "1w", kerzen)
    assert result["einheit"] == "Wochen"
