"""Yahoo Finance data source.

Uses skills/trader-trade/entry.py (yahoo_get, parse_chart) and
skills/trader-briefing/ideas.py (parse_daily) via skills_bruecke.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING

from app.backend import skills_bruecke
from app.backend.datasource.basis import Instrument, Kerze, KerzenSatz, QuelleFehler
from app.backend.datasource import drossel as _drossel

if TYPE_CHECKING:
    from app.backend.datasource.cache import Cache

YH2 = "https://query2.finance.yahoo.com"
YH1 = "https://query1.finance.yahoo.com"
UA = "Mozilla/5.0 (compatible; trading-copilot/0.1)"


def _yahoo_get(pfad: str) -> dict:
    """Fetches Yahoo Finance JSON, falls back to query1 on 429/5xx."""
    for host in (YH2, YH1):
        netloc = urllib.parse.urlsplit(host).netloc
        _drossel.warte(netloc)
        url = host + pfad
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            _drossel.melde_erfolg(netloc)
            return data
        except urllib.error.HTTPError as e:
            if e.code == 429:
                _drossel.melde_429(netloc)
                if host == YH1:
                    raise QuelleFehler(f"Yahoo HTTP 429 (beide Hosts gesperrt)")
                time.sleep(5)
                continue
            raise QuelleFehler(f"Yahoo HTTP {e.code}: {pfad}")
        except (urllib.error.URLError, OSError) as e:
            raise QuelleFehler(f"Yahoo nicht erreichbar: {e}")
    raise QuelleFehler("Yahoo: kein Host verfügbar")


def _parse_chart_5m(doc: dict) -> list[dict]:
    """Parse Yahoo 5m chart JSON → list of {t, o, h, l, c, v}."""
    r = ((doc.get("chart") or {}).get("result") or [None])[0]
    if not r or not r.get("timestamp"):
        return []
    q = r["indicators"]["quote"][0]
    out = []
    for i, ts in enumerate(r["timestamp"]):
        o = q["open"][i]
        h = q["high"][i]
        l = q["low"][i]
        c = q["close"][i]
        v = q["volume"][i]
        if None in (h, l, c) or h == 0:
            continue
        out.append({"t": int(ts), "o": float(o or c), "h": float(h), "l": float(l), "c": float(c), "v": int(v or 0)})
    return out


def _parse_daily(doc: dict) -> tuple[list[dict], str, str]:
    """Parse Yahoo daily JSON → (bars, ccy, name). bars: {d, o, h, l, c, v}."""
    ideas = skills_bruecke.ideas
    parsed = ideas.parse_daily(doc)
    return parsed["bars"], parsed.get("ccy", ""), parsed.get("name", "")


class YahooQuelle:
    def __init__(self, cache: "Cache"):
        self._cache = cache

    # ---- kerzen -------------------------------------------------------------

    def kerzen_1d(self, yahoo: str) -> tuple[list[dict], str, str]:
        schluessel = f"yahoo:1d:2y:{yahoo}"
        inhalt, _ = self._cache.lese(schluessel, 86400)
        if inhalt:
            d = json.loads(inhalt)
            return d["bars"], d["ccy"], d["name"]
        doc = _yahoo_get(f"/v8/finance/chart/{urllib.parse.quote(yahoo)}?range=2y&interval=1d")
        bars, ccy, name = _parse_daily(doc)
        self._cache.schreibe(schluessel, json.dumps({"bars": bars, "ccy": ccy, "name": name}))
        return bars, ccy, name

    def kerzen_5m(self, yahoo: str, spanne: str = "5d") -> list[dict]:
        """spanne: '5d' or '60d'"""
        schluessel = f"yahoo:5m:{spanne}:{yahoo}"
        inhalt, _ = self._cache.lese(schluessel, 60)
        if inhalt:
            kerzen = json.loads(inhalt)
        else:
            doc = _yahoo_get(f"/v8/finance/chart/{urllib.parse.quote(yahoo)}?range={spanne}&interval=5m")
            kerzen = _parse_chart_5m(doc)
            self._cache.schreibe(schluessel, json.dumps(kerzen))
            if kerzen:
                # determine currency from daily cache or fallback USD
                ccy = "USD" if not yahoo.endswith(".DE") else "EUR"
                self._cache.kerzen_5m_schreibe(yahoo, kerzen, ccy)
        return kerzen

    # ---- FX -----------------------------------------------------------------

    def fx_jetzt(self, ccy: str) -> float:
        """Current EUR/ccy rate (how many ccy one euro buys)."""
        schluessel = f"yahoo:fx:{ccy}"
        inhalt, _ = self._cache.lese(schluessel, 600)
        if inhalt:
            return float(inhalt)
        netloc = urllib.parse.urlsplit(YH2).netloc
        _drossel.warte(netloc)
        doc = _yahoo_get(f"/v8/finance/chart/EUR{ccy}=X?range=1d&interval=5m")
        r = ((doc.get("chart") or {}).get("result") or [None])[0] or {}
        v = (r.get("meta") or {}).get("regularMarketPrice")
        if not v:
            raise QuelleFehler(f"Kein EUR/{ccy}-Kurs von Yahoo")
        rate = float(v)
        self._cache.schreibe(schluessel, str(rate))
        return rate

    def fx_historie_laden(self, ccy: str) -> None:
        """Load 2y of daily EUR/ccy rates into fx_tage if not yet present."""
        if self._cache.fx_tage_vorhanden(ccy) > 100:
            return
        try:
            doc = _yahoo_get(f"/v8/finance/chart/EUR{ccy}=X?range=2y&interval=1d")
        except QuelleFehler:
            return
        r = ((doc.get("chart") or {}).get("result") or [None])[0]
        if not r or not r.get("timestamp"):
            return
        import datetime
        EPOCH = datetime.datetime(1970, 1, 1)
        gmt = int((r.get("meta") or {}).get("gmtoffset") or 0)
        q = r["indicators"]["quote"][0]
        eintraege = []
        for i, ts in enumerate(r["timestamp"]):
            c = q["close"][i]
            if c:
                datum = (EPOCH + datetime.timedelta(seconds=int(ts) + gmt)).date().isoformat()
                eintraege.append((datum, ccy, float(c)))
        if eintraege:
            self._cache.fx_tage_schreibe(eintraege)

    # ---- Suche --------------------------------------------------------------

    def suche(self, text: str) -> list[dict]:
        schluessel = f"suche:{text.lower()}"
        inhalt, _ = self._cache.lese(schluessel, 7 * 86400)
        if inhalt:
            return json.loads(inhalt)
        try:
            turbo = skills_bruecke.turbo
            src = turbo.Source()
            _drossel.warte("query2.finance.yahoo.com")
            doc = src.yahoo_search(text)
            treffer = []
            for q in (doc.get("quotes") or []):
                sym = q.get("symbol", "")
                name = q.get("longname") or q.get("shortname") or sym
                if not sym:
                    continue
                boerse = "xetra" if sym.endswith(".DE") else "us"
                ccy = "EUR" if boerse == "xetra" else (q.get("currency") or "USD")
                # Build a fake ISIN from symbol when real ISIN not available
                isin = q.get("isin") or ""
                treffer.append({
                    "isin": isin, "yahoo": sym, "name": name,
                    "boerse": boerse, "waehrung": ccy
                })
            self._cache.schreibe(schluessel, json.dumps(treffer))
            return treffer
        except Exception as e:
            raise QuelleFehler(f"Suche fehlgeschlagen: {e}")
