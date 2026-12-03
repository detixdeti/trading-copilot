"""Tests for ideen.py – neutral language, caching."""
import json
from unittest.mock import MagicMock, patch

import pytest

from app.backend.ideen import hole_ideen, _urteil_neutral, _sicher

_FAKE_ANALYSE = {
    "symbol": "SAP.DE", "name": "SAP SE", "ccy": "EUR",
    "date": "2026-12-03", "close": 254.5, "live": False,
    "score": 5, "chart_score": 4, "news_points": 1,
    "event_risks": [],
    "news_count": 2,
    "reasons": [
        {"points": 2, "why": "Aufwärtstrend"},
        {"points": -1, "why": "RSI überkauft"},
    ],
    "verdict": "LONG-IDEE: Kauf interessant",
    "side": "long",
    "backtest": {"signals": 18, "win_pct": 55.6, "avg_pct": 0.009, "min_pct": -0.047, "hold": 5},
    "rsi": 61.3, "atr_pct": 1.8,
    "plan": {"entry": 254.5, "stop": 227.5, "target": 281.0, "risk_pct": 2.1},
    "news": [{"title": "SAP wächst", "source": "google", "time": "03.12. 09:14", "tags": []}],
}


@pytest.fixture
def fake_quelle_mit_sap():
    from app.backend.datasource.basis import Instrument
    q = MagicMock()
    q.suche.return_value = [
        Instrument(isin="DE0007164600", yahoo="SAP.DE", name="SAP SE", boerse="xetra", waehrung="EUR")
    ]
    return q


def test_urteil_neutral_long():
    u = _urteil_neutral("LONG-IDEE: Kauf interessant", 5, "long")
    assert "Kauf" not in u
    assert "Long-Regel erfüllt" in u


def test_urteil_neutral_short():
    u = _urteil_neutral("SHORT-IDEE: Put/Short interessant", -4, "short")
    assert "Short-Regel erfüllt" in u


def test_urteil_neutral_kein_signal():
    u = _urteil_neutral("keine Idee", 0, None)
    assert "Kein Signal" in u


def test_sicher_ersetzt_verbotene_woerter():
    assert "Kauf" not in _sicher("LONG-IDEE: Kauf interessant")
    assert "kaufen" not in _sicher("Sie sollten kaufen")


def test_hole_ideen_keine_verbotenen_woerter(cache, fake_quelle_mit_sap):
    with patch("app.backend.ideen._br") as mock_br:
        mock_br.ideas.Source.return_value = MagicMock()
        mock_br.ideas.analyse.return_value = _FAKE_ANALYSE
        result = hole_ideen("DE0007164600", fake_quelle_mit_sap, cache)

    text_gesamt = json.dumps(result, ensure_ascii=False)
    assert "Kauf interessant" not in text_gesamt
    assert "kaufen" not in text_gesamt
    assert "Verkauf empfohlen" not in text_gesamt


def test_hole_ideen_fusszeile_vorhanden(cache, fake_quelle_mit_sap):
    with patch("app.backend.ideen._br") as mock_br:
        mock_br.ideas.Source.return_value = MagicMock()
        mock_br.ideas.analyse.return_value = _FAKE_ANALYSE
        result = hole_ideen("DE0007164600", fake_quelle_mit_sap, cache)

    assert result.get("fusszeile") == "Regel-Auswertung, keine Prognose und keine Anlageberatung"


def test_hole_ideen_gecacht(cache, fake_quelle_mit_sap):
    with patch("app.backend.ideen._br") as mock_br:
        mock_br.ideas.Source.return_value = MagicMock()
        mock_br.ideas.analyse.return_value = _FAKE_ANALYSE
        hole_ideen("DE0007164600", fake_quelle_mit_sap, cache)
        hole_ideen("DE0007164600", fake_quelle_mit_sap, cache)
        # analyse should only be called once due to caching
        assert mock_br.ideas.analyse.call_count == 1


def test_hole_ideen_urteil_vorhanden(cache, fake_quelle_mit_sap):
    with patch("app.backend.ideen._br") as mock_br:
        mock_br.ideas.Source.return_value = MagicMock()
        mock_br.ideas.analyse.return_value = _FAKE_ANALYSE
        result = hole_ideen("DE0007164600", fake_quelle_mit_sap, cache)

    assert "urteil" in result
    assert len(result["urteil"]) > 0
