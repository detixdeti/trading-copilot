"""Tests for journal_linien.py."""
import json
from pathlib import Path

import pytest

from app.backend.journal_linien import lade_journal_trades, berechne_linien, berechne_live_pnl

AKTIEN_TRADE = {
    "id": 1, "name": "SAP", "art": "aktie", "side": "long",
    "isin": "DE0007164600", "buy_price": 230.0, "stop": 225.0,
    "cost": 230.5, "quantity": 10,
}

TURBO_TRADE = {
    "id": 2, "name": "SAP Turbo Long", "art": "turbo", "side": "long",
    "isin": "DE000FD4P6W7", "underlying_isin": "DE0007164600",
    "buy_price": 1.31, "stop": 0.85, "quantity": 500,
}

FAKE_TURBO_DATEN = {
    "side": "call",
    "strike": 215.0,
    "barrier": 217.5,
    "ratio": 0.1,
    "ccy": "EUR",
    "fx": 1.0,
}


def _schreibe_journal(tmp_path: Path, trades: list) -> Path:
    pfad = tmp_path / "journal.json"
    pfad.write_text(json.dumps({"trades": trades, "next_id": 10}), encoding="utf-8")
    return tmp_path


def test_leeres_verzeichnis(tmp_path):
    result = lade_journal_trades(tmp_path)
    assert result == []


def test_fehlende_datei(tmp_path):
    result = lade_journal_trades(tmp_path / "nichtda")
    assert result == []


def test_aktien_trade_einstiegslinie(tmp_path):
    _schreibe_journal(tmp_path, [AKTIEN_TRADE])
    trades = lade_journal_trades(tmp_path)
    assert len(trades) == 1
    linien, hinweis = berechne_linien(trades[0], {}, None)
    einstieg = next((l for l in linien if l["art"] == "einstieg"), None)
    assert einstieg is not None
    assert abs(einstieg["preis"] - 230.0) < 0.01
    assert hinweis is None


def test_aktien_trade_stop_linie(tmp_path):
    _schreibe_journal(tmp_path, [AKTIEN_TRADE])
    trades = lade_journal_trades(tmp_path)
    linien, _ = berechne_linien(trades[0], {}, None)
    stop = next((l for l in linien if l["art"] == "stop"), None)
    assert stop is not None
    assert abs(stop["preis"] - 225.0) < 0.01


def test_turbo_ohne_daten_hinweis():
    linien, hinweis = berechne_linien(TURBO_TRADE, {}, None)
    assert linien == []
    assert hinweis is not None
    assert "Turbo-Daten" in hinweis


def test_turbo_mit_daten_ko_linie():
    linien, hinweis = berechne_linien(TURBO_TRADE, FAKE_TURBO_DATEN, None)
    ko = next((l for l in linien if l["art"] == "knockout"), None)
    assert ko is not None
    assert abs(ko["preis"] - 217.5) < 0.01


def test_live_pnl_aktie():
    pnl = berechne_live_pnl(AKTIEN_TRADE, {}, 240.0, None)
    assert pnl["geschaetzt"] is True
    assert abs(pnl["gewinn_eur"] - (240.0 - 230.0) * 10) < 0.01
    assert pnl["gewinn_prozent"] > 0


def test_live_pnl_negativ():
    pnl = berechne_live_pnl(AKTIEN_TRADE, {}, 220.0, None)
    assert pnl["gewinn_eur"] < 0


def test_geschlossene_trades_werden_ignoriert(tmp_path):
    geschlossen = dict(AKTIEN_TRADE)
    geschlossen["closed"] = True
    _schreibe_journal(tmp_path, [geschlossen, AKTIEN_TRADE])
    trades = lade_journal_trades(tmp_path)
    assert len(trades) == 1
