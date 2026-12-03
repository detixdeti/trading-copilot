"""Test that /api/chart returns ebenen with correct structure."""
import pytest


def test_chart_ebenen_nicht_none(client):
    resp = client.get("/api/chart?isin=DE0007164600&zeitraum=1d")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ebenen"] is not None


def test_chart_ebenen_enthaelt_ma_rsi_stop(client):
    resp = client.get("/api/chart?isin=DE0007164600&zeitraum=1d")
    data = resp.json()
    ebenen = data["ebenen"]
    assert "ma" in ebenen
    assert "rsi" in ebenen
    assert "bollinger" in ebenen
    assert "donchian" in ebenen
    assert "zonen" in ebenen
    assert "trendlinien" in ebenen


def test_chart_ma_reihen_gleich_lang_wie_kerzen(client):
    resp = client.get("/api/chart?isin=DE0007164600&zeitraum=1d")
    data = resp.json()
    n = len(data["kerzen"])
    ebenen = data["ebenen"]
    assert len(ebenen["ma"]["20"]) == n
    assert len(ebenen["ma"]["50"]) == n
    assert len(ebenen["ma"]["200"]) == n
    assert len(ebenen["rsi"]["werte"]) == n
    assert len(ebenen["bollinger"]["mitte"]) == n
    assert len(ebenen["donchian"]["oben"]) == n


def test_chart_fusszeile_vorhanden(client):
    resp = client.get("/api/chart?isin=DE0007164600&zeitraum=1d")
    data = resp.json()
    assert "fusszeile" in data
    assert "Regel-Auswertung" in data["fusszeile"]


def test_chart_waehrung_eur(client):
    resp = client.get("/api/chart?isin=DE0007164600&zeitraum=1d")
    data = resp.json()
    assert data["waehrung"] == "EUR"


def test_chart_atr_aus_zeitraum_parameter(client):
    resp = client.get("/api/chart?isin=DE0007164600&zeitraum=1d&atr_aus_zeitraum=true")
    assert resp.status_code == 200
    data = resp.json()
    stop = data["ebenen"].get("stop")
    if stop:
        assert "gewähltem Zeitraum" in stop["basis"]
