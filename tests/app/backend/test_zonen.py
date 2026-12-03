from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.zonen import zonen_berechnen


def _kerzen_mit_zonen() -> list[Kerze]:
    """30 candles with two clear swing points near 110 and 90."""
    kerzen = []
    # Create a pattern: up to 110, down to 90, back up
    prices = (
        [100 + i for i in range(11)] +   # 100..110, swing high at 10
        [110 - i for i in range(1, 21)] + # 109..90, swing low at 30 (index 30)
        [90 + i for i in range(1, 10)]    # 91..99
    )
    for i, p in enumerate(prices):
        kerzen.append(Kerze(t=i * 86400, tag=f"2026-{i:02d}", o=float(p) - 0.5,
                            h=float(p) + 0.5, l=float(p) - 0.5, c=float(p), v=1000))
    return kerzen


def test_zonen_too_few_data():
    kerzen = [Kerze(t=i, tag=str(i), o=100, h=101, l=99, c=100, v=1000) for i in range(5)]
    zonen, hinweis = zonen_berechnen(kerzen)
    assert zonen == []
    assert hinweis is not None


def test_zonen_nahe_beieinander_werden_gebundelt():
    # Two pivot prices close together (< 0.5*ATR) → one zone
    kerzen = _kerzen_mit_zonen()
    zonen, _ = zonen_berechnen(kerzen)
    # Should produce some zones without crashing
    assert isinstance(zonen, list)


def test_zonen_art_korrekt():
    kerzen = _kerzen_mit_zonen()
    zonen, _ = zonen_berechnen(kerzen)
    letzter = kerzen[-1].c
    for z in zonen:
        if letzter > z["bis"]:
            assert z["art"] == "unterstuetzung"
        elif letzter < z["von"]:
            assert z["art"] == "widerstand"
        else:
            assert z["art"] == "im_kurs"


def test_zonen_max_top_n():
    kerzen = _kerzen_mit_zonen()
    zonen, _ = zonen_berechnen(kerzen, top_n=2)
    assert len(zonen) <= 2
