"""Tests for waehrung.py."""
import pytest
from app.backend.datasource.basis import Kerze
from app.backend.waehrung import in_eur, anzeige, fx_fuer_tag


def _k(tag, c):
    return Kerze(t=0, tag=tag, o=c, h=c, l=c, c=c, v=100)


def test_usd_zu_eur():
    kerzen = [_k("2026-12-03", 180.0)]  # USD
    fx = {"2026-12-03": 1.0842}         # 1 EUR = 1.0842 USD
    result = in_eur(kerzen, fx)
    assert result[0].c == pytest.approx(180.0 / 1.0842, rel=1e-4)


def test_eur_bleibt_unveraendert():
    kerzen = [_k("2026-12-03", 230.0)]
    # EUR: fx_serie has no entry → kerze unchanged (falls through)
    result = in_eur(kerzen, {})
    assert result[0].c == pytest.approx(230.0)


def test_fehlender_fx_tag_nutzt_vorherigen():
    kerzen = [
        _k("2026-12-02", 180.0),
        _k("2026-12-03", 182.0),  # no FX entry for this day
    ]
    fx = {"2026-12-02": 1.08}
    result = in_eur(kerzen, fx)
    # 2026-12-02: 180 / 1.08
    assert result[0].c == pytest.approx(180.0 / 1.08, rel=1e-4)
    # 2026-12-03: falls back to 1.08 (last known)
    assert result[1].c == pytest.approx(182.0 / 1.08, rel=1e-4)


def test_fx_serie_leer_keine_konvertierung():
    kerzen = [_k("2026-12-03", 150.0)]
    result = in_eur(kerzen, {})
    # No FX → no conversion, original value kept
    assert result[0].c == pytest.approx(150.0)


def test_anzeige():
    assert anzeige("USD", 1.0842) == "EUR/USD 1,0842"


def test_fx_fuer_tag_fallback(cache):
    cache.fx_tage_schreibe([
        ("2026-12-01", "USD", 1.082),
        ("2026-12-02", "USD", 1.085),
    ])
    # Exact match
    assert fx_fuer_tag("2026-12-01", "USD", cache) == pytest.approx(1.082)
    # Fallback to last known
    assert fx_fuer_tag("2026-12-05", "USD", cache) == pytest.approx(1.085)
    # Before any entry
    assert fx_fuer_tag("2026-11-30", "USD", cache) is None
