"""Lang & Schwarz live price source."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING

from app.backend import skills_bruecke
from app.backend.datasource.basis import Instrument, LiveKurs, QuelleFehler
from app.backend.datasource import drossel as _drossel

if TYPE_CHECKING:
    from app.backend.datasource.cache import Cache

LS = "https://www.ls-tc.de"
UA = "Mozilla/5.0 (compatible; trading-copilot/0.1)"


def _ls_id_suchen(isin: str) -> str | None:
    """Find the L&S instrument ID for an ISIN via their search API."""
    try:
        _drossel.warte("www.ls-tc.de")
        url = f"{LS}/_rpc/json/.lstc/instrument/search/main?q={urllib.parse.quote(isin)}&localeId=2"
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            doc = json.loads(r.read().decode("utf-8", "replace"))
        _drossel.melde_erfolg("www.ls-tc.de")
        for item in doc.get("instruments") or []:
            if item.get("isin") == isin:
                return str(item.get("id") or item.get("instrumentId") or "")
        # fallback: first result
        items = doc.get("instruments") or []
        if items:
            return str(items[0].get("id") or items[0].get("instrumentId") or "")
        return None
    except (urllib.error.HTTPError, urllib.error.URLError, OSError, ValueError) as e:
        raise QuelleFehler(f"L&S-Suche fehlgeschlagen: {e}")


def _ls_chart(ls_id: str) -> dict:
    _drossel.warte("www.ls-tc.de")
    url = f"{LS}/_rpc/json/instrument/chart/dataForInstrument?instrumentId={ls_id}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            doc = json.loads(r.read().decode("utf-8", "replace"))
        _drossel.melde_erfolg("www.ls-tc.de")
        return doc
    except urllib.error.HTTPError as e:
        if e.code == 429:
            _drossel.melde_429("www.ls-tc.de")
        raise QuelleFehler(f"L&S HTTP {e.code}")
    except (urllib.error.URLError, OSError) as e:
        raise QuelleFehler(f"L&S nicht erreichbar: {e}")


def _preis_aus_chart(doc: dict, isin: str) -> tuple[float, int, float | None]:
    """Extract (preis, zeit_utc, vortag) from L&S chart response."""
    import datetime
    EPOCH = datetime.datetime(1970, 1, 1)

    def ls_utc(ms: int) -> int:
        """L&S timestamps are Frankfurt wall-clock written as UTC."""
        local = EPOCH + datetime.timedelta(milliseconds=ms)
        # determine Frankfurt offset
        y = local.year
        def _last_sunday(year, month):
            d = datetime.date(year, month, 28)
            while d.month == month:
                d += datetime.timedelta(days=1)
            d -= datetime.timedelta(days=1)
            return d - datetime.timedelta(days=(d.weekday() + 1) % 7)
        start = datetime.datetime.combine(_last_sunday(y, 3), datetime.time(1, 0))
        end = datetime.datetime.combine(_last_sunday(y, 10), datetime.time(1, 0))
        offset = 2 if start <= local < end else 1
        utc = local - datetime.timedelta(hours=offset)
        return int((utc - EPOCH).total_seconds())

    # Try plotlines → current price is the last point
    plotlines = doc.get("plotlines") or []
    preis = None
    zeit = None
    vortag = None

    # Look for previousDay in meta
    meta = doc.get("meta") or {}
    vortag = meta.get("previousDay") or meta.get("previousClose")
    if vortag:
        vortag = float(vortag)

    for pl in plotlines:
        if pl.get("id") == "current" or pl.get("type") == "current":
            pts = pl.get("points") or pl.get("data") or []
            if pts:
                last = pts[-1]
                preis = float(last.get("y") or last.get("value") or 0)
                zeit = ls_utc(int(last.get("x") or last.get("time") or 0))
                break

    if preis is None:
        # Fallback: search through all plotlines for the last price point
        for pl in plotlines:
            pts = pl.get("points") or pl.get("data") or []
            if pts:
                last = pts[-1]
                p = float(last.get("y") or last.get("value") or 0)
                if p > 0:
                    preis = p
                    zeit = ls_utc(int(last.get("x") or last.get("time") or 0))
                    break

    if preis is None:
        # Try instrumentData
        inst_data = doc.get("instrumentData") or {}
        preis = float(inst_data.get("lastPrice") or inst_data.get("ask") or 0)
        import time as _time
        zeit = int(_time.time())

    if not preis:
        raise QuelleFehler(f"L&S: kein Kurs für {isin}")

    if zeit is None:
        import time as _time
        zeit = int(_time.time())

    return preis, zeit, vortag


class LsSchwarzQuelle:
    def __init__(self, cache: "Cache"):
        self._cache = cache

    def _ls_id(self, inst: Instrument) -> str:
        cached = self._cache.instrument_lese(inst.isin)
        if cached and cached.get("ls_id"):
            return cached["ls_id"]
        ls_id = _ls_id_suchen(inst.isin)
        if ls_id:
            row = {"isin": inst.isin, "yahoo": inst.yahoo, "name": inst.name,
                   "boerse": inst.boerse, "waehrung": inst.waehrung, "ls_id": ls_id}
            self._cache.instrument_schreibe(row)
        return ls_id or ""

    def live_kurs(self, inst: Instrument) -> LiveKurs:
        import time as _time
        ls_id = self._ls_id(inst)
        if not ls_id:
            raise QuelleFehler(f"Keine L&S-ID für {inst.isin}")
        doc = _ls_chart(ls_id)
        preis, zeit, vortag = _preis_aus_chart(doc, inst.isin)
        return LiveKurs(
            isin=inst.isin,
            preis=preis,
            zeit=zeit,
            vortag=vortag,
            quelle="Lang & Schwarz, Echtzeit",
            veraltet=False,
        )
