"""Tests for GET /api/live SSE endpoint."""
import json
from unittest.mock import patch, AsyncMock

import pytest


def _parse_sse(raw: str) -> list[dict]:
    events = []
    current: dict = {}
    for line in raw.splitlines():
        if line.startswith("event:"):
            current["event"] = line[len("event:"):].strip()
        elif line.startswith("data:"):
            current["data"] = json.loads(line[len("data:"):].strip())
        elif line.startswith(":"):
            pass
        elif line == "" and current:
            events.append(current)
            current = {}
    return events


def _fake_stream_kurs(isins, quelle, _cache=None):
    """Finite async generator yielding one kurs event then stopping."""
    async def _gen():
        yield (
            'event: kurs\ndata: {"isin":"DE0007164600","preis":123.45,'
            '"zeit":1796306400,"vortag":120.0,"aenderung_prozent":2.88,'
            '"quelle":"fake","veraltet":false}\n\n'
        )
    return _gen()


def _fake_stream_geschlossen(isins, quelle, _cache=None):
    """Finite async generator yielding one status event (markt closed) then stopping."""
    async def _gen():
        yield (
            'event: status\ndata: {"markt":"geschlossen",'
            '"naechster_start":"nächster Start: Montag 07:30 Uhr (Berlin)"}\n\n'
        )
    return _gen()


def test_live_handelszeit_liefert_kurs_event(client):
    """During trading hours the endpoint serves a 'kurs' SSE event."""
    with patch("app.backend.routen.live.live_stream", side_effect=_fake_stream_kurs):
        r = client.get("/api/live?isins=DE0007164600")

    assert r.status_code == 200
    assert "text/event-stream" in r.headers.get("content-type", "")
    events = _parse_sse(r.text)
    assert any(e.get("event") == "kurs" for e in events)
    kurs = next(e for e in events if e.get("event") == "kurs")
    assert kurs["data"]["isin"] == "DE0007164600"
    assert kurs["data"]["preis"] == pytest.approx(123.45)


def test_live_ausserhalb_handelszeit_liefert_status(client):
    """Outside trading hours the endpoint serves a 'status' event with markt='geschlossen'."""
    with patch("app.backend.routen.live.live_stream", side_effect=_fake_stream_geschlossen):
        r = client.get("/api/live?isins=DE0007164600")

    assert r.status_code == 200
    events = _parse_sse(r.text)
    assert any(e.get("event") == "status" for e in events)
    status = next(e for e in events if e.get("event") == "status")
    assert status["data"]["markt"] == "geschlossen"


def test_live_leere_isins(client):
    """Empty ISINs should return an empty stream gracefully."""
    r = client.get("/api/live?isins=", headers={"Accept": "text/event-stream"})
    assert r.status_code in (200, 422)
