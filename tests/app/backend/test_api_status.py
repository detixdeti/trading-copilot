"""API test for GET /api/status."""


def test_status_200(client):
    r = client.get("/api/status")
    assert r.status_code == 200


def test_status_version(client):
    r = client.get("/api/status")
    data = r.json()
    assert "version" in data
    assert data["version"] == "0.1.0"


def test_status_ls_handelszeit_bool(client):
    r = client.get("/api/status")
    data = r.json()
    assert isinstance(data["ls_handelszeit"], bool)


def test_status_quellen(client):
    r = client.get("/api/status")
    data = r.json()
    assert "quellen" in data
    assert isinstance(data["quellen"], dict)


def test_status_journal_gefunden_bool(client):
    r = client.get("/api/status")
    data = r.json()
    assert isinstance(data["journal_gefunden"], bool)


def test_suche_ergibt_sap(client):
    r = client.get("/api/suche?q=sap")
    assert r.status_code == 200
    data = r.json()
    assert len(data["treffer"]) > 0
    names = [t["name"] for t in data["treffer"]]
    assert any("SAP" in n for n in names)


def test_chart_sap_tageskerzen(client):
    r = client.get("/api/chart?isin=DE0007164600&zeitraum=1d")
    assert r.status_code == 200
    data = r.json()
    assert data["waehrung"] == "EUR"
    assert len(data["kerzen"]) > 0
    assert "fusszeile" in data
    assert "Anlageberatung" in data["fusszeile"]
    assert data["fx"] is None  # SAP is EUR, no conversion


def test_chart_nvda_in_eur(client):
    r = client.get("/api/chart?isin=US67066G1040&zeitraum=1d")
    assert r.status_code == 200
    data = r.json()
    assert data["waehrung"] == "EUR"
    assert data["fx"] is not None
    assert "EUR/USD" in (data["fx_anzeige"] or "")
    # NVDA bars should be in EUR (lower than raw USD values)
    kerzen = data["kerzen"]
    assert len(kerzen) > 0
    assert kerzen[-1]["c"] < 200  # 184 USD / 1.0842 ≈ 169 EUR, well under 200


def test_chart_unbekannte_zeitraum(client):
    r = client.get("/api/chart?isin=DE0007164600&zeitraum=xyz")
    assert r.status_code == 400


def test_watchlist_leer(client):
    r = client.get("/api/watchlist")
    assert r.status_code == 200
    assert r.json()["eintraege"] == []
