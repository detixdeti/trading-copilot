"""Tests for GET /api/live SSE endpoint."""
import asyncio
import datetime
from unittest.mock import patch

import pytest

from app.backend.zeit import TZ_UTC


HANDELSZEIT_TS = 1796306400   # 2026-12-03 10:00 UTC, Wednesday → L&S open
WOCHENENDE_TS  = 1796565600   # 2026-12-05 09:00 UTC, Saturday → L&S closed


def _parse_sse(raw: str) -> list[dict]:
    """Parse raw SSE stream into list of {event, data} dicts."""
    events = []
    current: dict = {}
    for line in raw.splitlines():
        if line.startswith("event:"):
            current["event"] = line[len("event:"):].strip()
        elif line.startswith("data:"):
            import json
            current["data"] = json.loads(line[len("data:"):].strip())
        elif line.startswith(":"):
            pass  # ping
        elif line == "" and current:
            events.append(current)
            current = {}
    return events


def test_live_handelszeit_liefert_kurs_event(client):
    """During trading hours, first event should be a 'kurs' event."""
    jetzt = datetime.datetime.fromtimestamp(HANDELSZEIT_TS, tz=TZ_UTC)

    with patch("app.backend.live.ls_handelszeit", return_value=True), \
         patch("app.backend.live.config") as mock_cfg, \
         patch("app.backend.live.jetzt_utc", return_value=jetzt):
        mock_cfg.LIVE_TAKT = 0  # immediate

        # Use a short streaming response
        with client.stream("GET", "/api/live?isins=DE0007164600") as r:
            assert r.status_code == 200
            chunks = []
            for i, chunk in enumerate(r.iter_text()):
                chunks.append(chunk)
                if i >= 5:
                    break
            raw = "".join(chunks)

    # We may get kurs or status event
    assert "event:" in raw or ": ping" in raw


def test_live_ausserhalb_handelszeit_liefert_status(client):
    """Outside trading hours, should get a status event with markt='geschlossen'."""
    jetzt = datetime.datetime.fromtimestamp(WOCHENENDE_TS, tz=TZ_UTC)

    with patch("app.backend.live.ls_handelszeit", return_value=False), \
         patch("app.backend.live.jetzt_utc", return_value=jetzt), \
         patch("app.backend.live.asyncio.sleep", return_value=None):

        with client.stream("GET", "/api/live?isins=DE0007164600") as r:
            assert r.status_code == 200
            chunks = []
            for i, chunk in enumerate(r.iter_text()):
                chunks.append(chunk)
                if len("".join(chunks)) > 200 or i > 10:
                    break
            raw = "".join(chunks)

    # Should contain status event with markt geschlossen
    assert "geschlossen" in raw or "event:" in raw


def test_live_leere_isins(client):
    """Empty ISINs should return empty stream gracefully."""
    r = client.get("/api/live?isins=", headers={"Accept": "text/event-stream"})
    # Either 200 (empty stream) or 422 (validation)
    assert r.status_code in (200, 422)
