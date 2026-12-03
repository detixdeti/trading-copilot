"""Tests for GET /api/journal."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest


def test_journal_leer_wenn_keine_datei(client):
    with patch("app.backend.routen.journal.config") as mock_cfg:
        mock_cfg.TRADER_DIR = Path("/tmp/nichtvorhanden_xyz")
        r = client.get("/api/journal")
    assert r.status_code == 200
    body = r.json()
    assert body["gefunden"] is False
    assert body["trades"] == []


def test_journal_mit_aktien_trade(client, tmp_path):
    trade = {
        "id": 1, "name": "SAP", "art": "aktie", "side": "long",
        "isin": "DE0007164600", "buy_price": 230.0, "stop": 225.0,
        "quantity": 10,
    }
    (tmp_path / "journal.json").write_text(
        json.dumps({"trades": [trade], "next_id": 2}), encoding="utf-8"
    )
    with patch("app.backend.routen.journal.config") as mock_cfg:
        mock_cfg.TRADER_DIR = tmp_path
        r = client.get("/api/journal")
    assert r.status_code == 200
    body = r.json()
    assert body["gefunden"] is True
    assert len(body["trades"]) == 1
    t = body["trades"][0]
    assert t["art"] == "aktie"
    assert len(t["linien"]) >= 1


def test_journal_filter_nach_isin(client, tmp_path):
    trades = [
        {"id": 1, "name": "SAP", "art": "aktie", "side": "long",
         "isin": "DE0007164600", "buy_price": 230.0, "quantity": 1},
        {"id": 2, "name": "NVDA", "art": "aktie", "side": "long",
         "isin": "US67066G1040", "buy_price": 150.0, "quantity": 1},
    ]
    (tmp_path / "journal.json").write_text(
        json.dumps({"trades": trades, "next_id": 3}), encoding="utf-8"
    )
    with patch("app.backend.routen.journal.config") as mock_cfg:
        mock_cfg.TRADER_DIR = tmp_path
        r = client.get("/api/journal?isin=DE0007164600")
    assert r.status_code == 200
    body = r.json()
    assert len(body["trades"]) == 1
    assert body["trades"][0]["isin"] == "DE0007164600"
