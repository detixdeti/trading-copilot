"""Tests for GET /api/ideen."""
import json
from unittest.mock import patch, MagicMock

_FAKE_ANALYSE = {
    "symbol": "SAP.DE", "name": "SAP SE", "ccy": "EUR",
    "date": "2026-12-03", "close": 254.5, "live": False,
    "score": 5, "chart_score": 4, "news_points": 1,
    "event_risks": [], "news_count": 1,
    "reasons": [{"points": 2, "why": "Aufwärtstrend"}],
    "verdict": "Long-Kandidat, aber die Regel war bisher schwach",
    "side": "long",
    "backtest": {"signals": 3, "win_pct": 50.0, "avg_pct": 0.005, "min_pct": -0.03, "hold": 5},
    "rsi": 58.0, "atr_pct": 1.5,
    "plan": {"entry": 254.5, "stop": 227.5, "target": 281.0, "risk_pct": 2.1},
    "news": [{"title": "SAP wächst", "source": "google", "time": "03.12. 09:14", "tags": []}],
}


def test_ideen_status_200(client):
    with patch("app.backend.ideen._br") as mock_br:
        mock_br.ideas.Source.return_value = MagicMock()
        mock_br.ideas.analyse.return_value = _FAKE_ANALYSE
        r = client.get("/api/ideen?isin=DE0007164600")
    assert r.status_code == 200


def test_ideen_urteil_vorhanden(client):
    with patch("app.backend.ideen._br") as mock_br:
        mock_br.ideas.Source.return_value = MagicMock()
        mock_br.ideas.analyse.return_value = _FAKE_ANALYSE
        r = client.get("/api/ideen?isin=DE0007164600")
    body = r.json()
    assert "urteil" in body
    assert len(body["urteil"]) > 0


def test_ideen_fusszeile_vorhanden(client):
    with patch("app.backend.ideen._br") as mock_br:
        mock_br.ideas.Source.return_value = MagicMock()
        mock_br.ideas.analyse.return_value = _FAKE_ANALYSE
        r = client.get("/api/ideen?isin=DE0007164600")
    body = r.json()
    assert body.get("fusszeile") == "Regel-Auswertung, keine Prognose und keine Anlageberatung"


def test_ideen_kein_kauf_in_antwort(client):
    analyse_mit_kauf = dict(_FAKE_ANALYSE)
    analyse_mit_kauf["verdict"] = "LONG-IDEE: Kauf interessant"
    analyse_mit_kauf["side"] = "long"
    with patch("app.backend.ideen._br") as mock_br:
        mock_br.ideas.Source.return_value = MagicMock()
        mock_br.ideas.analyse.return_value = analyse_mit_kauf
        r = client.get("/api/ideen?isin=DE0007164600")
    text = r.text
    assert "Kauf interessant" not in text
    assert "kaufen" not in text.lower() or "Regel" in text
