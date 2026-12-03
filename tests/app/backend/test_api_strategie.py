"""Integration tests for GET /api/strategie."""
import pytest


def test_strategie_ausbruch20_sap(client):
    r = client.get("/api/strategie?isin=DE0007164600&name=ausbruch20&seite=long")
    assert r.status_code == 200
    body = r.json()
    assert body["strategie"] == "ausbruch20"
    assert body["titel"] == "20-Tage-Ausbruch"
    assert "kennzahlen" in body
    assert "signale" in body
    assert "von" in body
    assert "bis" in body
    assert "fusszeile" in body
    # Rule text must not contain buy/sell recommendations
    assert "Kauf" not in body["regel"]
    assert "Verkauf" not in body["regel"]


def test_strategie_ma_kreuz_sap(client):
    r = client.get("/api/strategie?isin=DE0007164600&name=ma_kreuz&seite=long")
    assert r.status_code == 200
    body = r.json()
    assert body["strategie"] == "ma_kreuz"
    # Only 23 candles → fewer than 51 → no signals
    assert body["kennzahlen"]["anzahl"] == 0


def test_strategie_unbekannt(client):
    r = client.get("/api/strategie?isin=DE0007164600&name=unbekannt&seite=long")
    assert r.status_code == 400
    assert "fehler" in r.json()["detail"]


def test_strategie_falsche_seite(client):
    r = client.get("/api/strategie?isin=DE0007164600&name=ausbruch20&seite=mitte")
    assert r.status_code == 400


def test_strategie_unbekannte_isin(client):
    r = client.get("/api/strategie?isin=DE9999999999&name=ausbruch20&seite=long")
    assert r.status_code == 404


def test_strategie_kennzahlen_felder(client):
    r = client.get("/api/strategie?isin=DE0007164600&name=ausbruch20&seite=long")
    kz = r.json()["kennzahlen"]
    for feld in ("anzahl", "treffer_prozent", "schnitt_prozent",
                 "bester_prozent", "schlechtester_prozent", "abgedeckte_tage"):
        assert feld in kz, f"Fehlendes Feld: {feld}"


def test_strategie_keine_empfehlung_in_signalen(client):
    r = client.get("/api/strategie?isin=DE0007164600&name=ausbruch20&seite=long")
    for sig in r.json()["signale"]:
        text = sig.get("text", "")
        assert "Kauf" not in text
        assert "Verkauf" not in text
        assert "Regel erfüllt" in text


def test_strategie_orb_sap(client):
    r = client.get("/api/strategie?isin=DE0007164600&name=orb&seite=long")
    assert r.status_code == 200
    body = r.json()
    assert body["zeitraum"] == "5m"
