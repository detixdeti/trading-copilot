"""SSE live price streaming. One background task per ISIN, shared across all subscribers."""
from __future__ import annotations

import asyncio
import json
import time
from typing import AsyncGenerator

from app.backend import config
from app.backend.zeit import ls_handelszeit, jetzt_utc
from app.backend.datasource.basis import QuelleFehler, Instrument

# isin -> asyncio.Queue of SSE-formatted strings
_queues: dict[str, list[asyncio.Queue]] = {}
# isin -> running task
_tasks: dict[str, asyncio.Task] = {}
# isin -> last known price
_letzte_kurse: dict[str, float] = {}


async def _fetch_kurs(isin: str, quelle) -> dict | None:
    """Fetch live price for one ISIN. Returns SSE event data dict or None."""
    try:
        inst_row = None
        # Resolve instrument from quelle
        treffer = quelle.suche(isin)
        if not treffer:
            return None
        inst: Instrument = treffer[0]
        lk = quelle.live_kurs(inst)
        aenderung = None
        if lk.vortag and lk.vortag > 0:
            aenderung = round((lk.preis / lk.vortag - 1) * 100, 2)
        return {
            "isin": isin,
            "preis": lk.preis,
            "zeit": lk.zeit,
            "vortag": lk.vortag,
            "aenderung_prozent": aenderung,
            "quelle": lk.quelle,
            "veraltet": lk.veraltet,
        }
    except (QuelleFehler, Exception):
        return None


async def _polling_task(isin: str, quelle):
    """Background polling loop for one ISIN. Runs until no subscribers remain."""
    fehler_in_folge = 0
    while isin in _queues and _queues[isin]:
        jetzt = jetzt_utc()
        if not ls_handelszeit(jetzt):
            # Market closed: send status once, then wait
            naechster = "nächster Start: Montag 07:30 Uhr (Berlin)"
            msg = _sse("status", {"markt": "geschlossen", "naechster_start": naechster})
            _broadcast(isin, msg)
            # Sleep 60s, re-check market status
            await asyncio.sleep(60)
            continue

        daten = await asyncio.get_event_loop().run_in_executor(None, lambda: _fetch_kurs_sync(isin, quelle))
        if daten:
            fehler_in_folge = 0
            _letzte_kurse[isin] = daten["preis"]
            _broadcast(isin, _sse("kurs", daten))
        else:
            fehler_in_folge += 1

        takt = config.LIVE_TAKT * (2 ** min(fehler_in_folge, 2))  # max 4x base
        takt = min(takt, 60)
        await asyncio.sleep(takt)

    # Clean up
    _tasks.pop(isin, None)
    _queues.pop(isin, None)


def _fetch_kurs_sync(isin: str, quelle) -> dict | None:
    try:
        treffer = quelle.suche(isin)
        if not treffer:
            return None
        inst: Instrument = treffer[0]
        lk = quelle.live_kurs(inst)
        aenderung = None
        if lk.vortag and lk.vortag > 0:
            aenderung = round((lk.preis / lk.vortag - 1) * 100, 2)
        return {
            "isin": isin,
            "preis": lk.preis,
            "zeit": lk.zeit,
            "vortag": lk.vortag,
            "aenderung_prozent": aenderung,
            "quelle": lk.quelle,
            "veraltet": lk.veraltet,
        }
    except Exception:
        return None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _broadcast(isin: str, msg: str):
    for q in list(_queues.get(isin, [])):
        try:
            q.put_nowait(msg)
        except asyncio.QueueFull:
            pass


async def live_stream(isins: list[str], quelle, _cache=None) -> AsyncGenerator[str, None]:
    """Async SSE generator. One polling task per ISIN, shared across tabs."""
    if not isins:
        return

    my_queues: dict[str, asyncio.Queue] = {}

    for isin in isins:
        q: asyncio.Queue = asyncio.Queue(maxsize=50)
        my_queues[isin] = q
        if isin not in _queues:
            _queues[isin] = []
        _queues[isin].append(q)

        # Start task if not already running
        if isin not in _tasks or _tasks[isin].done():
            task = asyncio.create_task(_polling_task(isin, quelle))
            _tasks[isin] = task

    ping_intervall = 15
    letzter_ping = time.monotonic()

    try:
        while True:
            jetzt = time.monotonic()

            # Collect all pending messages
            nachrichten = []
            for isin, q in my_queues.items():
                while True:
                    try:
                        msg = q.get_nowait()
                        nachrichten.append(msg)
                    except asyncio.QueueEmpty:
                        break

            if nachrichten:
                for msg in nachrichten:
                    yield msg
            elif jetzt - letzter_ping >= ping_intervall:
                yield ": ping\n\n"
                letzter_ping = jetzt
            else:
                await asyncio.sleep(0.5)

    finally:
        # Remove this connection's queues
        for isin, q in my_queues.items():
            try:
                _queues.get(isin, []).remove(q)
            except ValueError:
                pass
