#!/usr/bin/env python3
"""morning.py: the morning briefing, one page for the trading day (German market first).

    python3 morning.py                  # everything, Frankfurt time
    python3 morning.py --no-scan        # markets, calendar, news and positions only
    python3 morning.py --json

Sections
  1 Markets     DAX, MDAX, Euro Stoxx 50, S&P 500 and Nasdaq futures, Nikkei, Hang Seng,
                EUR/USD, Brent, gold, US 10-year yield, VIX, Bitcoin: last price and change
                against the previous close (Yahoo, free, can lag about 15 minutes)
  2 Calendar    today's economic data and central-bank speakers with 2 or 3 stars of
                relevance, Germany, euro area, USA, China, UK and Japan first (finanzen.net)
  3 News        the latest market headlines (dpa-AFX via Boerse Frankfurt)
  4 Ideas       charts that match a setup: the daily scan of the DAX and MDAX before the open,
                plus opening-range breakouts once the range is set (scan.py --market xetra)
  5 Watch news  headlines and the move for the ideas and the stocks you hold (news.py)
  6 Positions   open trades from trader/journal.json: a turbo's value, profit, knock-out
                distance (../trader-turbo/turbo.py), a stock's price and profit

A scan hit is a chart that matches a rule, not a stock to buy. Nothing is ever ordered.
Every source is free and unofficial; a failed source is named and the rest still runs.
"""
import argparse
import datetime
import html
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TURBO = os.path.join(os.path.dirname(HERE), "trader-turbo", "turbo.py")
UA = "Mozilla/5.0 (compatible; day-trader-skill/2.3; trader-briefing)"
SPARK = "https://query2.finance.yahoo.com/v7/finance/spark?symbols=%s&range=5d&interval=1d"
CALENDAR = "https://www.finanzen.net/termine/wirtschaftsdaten/"
NEWS = "https://api.boerse-frankfurt.de/v1/data/category_news?newsType=ALL&lang=de&offset=0&limit=%d"
MARKETS = [
    ("DAX", "^GDAXI"), ("MDAX", "^MDAXI"), ("Euro Stoxx 50", "^STOXX50E"),
    ("S&P 500 Future", "ES=F"), ("Nasdaq 100 Future", "NQ=F"), ("S&P 500 (gestern)", "^GSPC"),
    ("Nikkei 225", "^N225"), ("Hang Seng", "^HSI"),
    ("EUR/USD", "EURUSD=X"), ("Brent (USD)", "BZ=F"), ("Gold (USD)", "GC=F"),
    ("US 10J Rendite %", "^TNX"), ("VIX", "^VIX"), ("Bitcoin (EUR)", "BTC-EUR"),
]
SETUP_DE = {"breakout_20d": "20-Tage-Hoch", "bull_flag": "Bull-Flag", "reclaim_ma20": "zurück über 20-Tage-Schnitt",
            "oversold": "überverkauft (RSI < 30)", "oversold_bounce": "Erholung aus überverkauft"}
FIRST = ("Deutschland", "EuroZone", "USA", "China", "Großbritannien", "Japan")


class BriefError(Exception):
    pass


def frankfurt_now():
    utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    y = utc.year

    def last_sun(m):
        d = datetime.date(y, m, 31)
        return d - datetime.timedelta(days=(d.weekday() + 1) % 7)
    s = datetime.datetime.combine(last_sun(3), datetime.time(1))
    e = datetime.datetime.combine(last_sun(10), datetime.time(1))
    return utc + datetime.timedelta(hours=2 if s <= utc < e else 1)


def to_frankfurt(ts):
    utc = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=int(ts))
    y = utc.year

    def last_sun(m):
        d = datetime.date(y, m, 31)
        return d - datetime.timedelta(days=(d.weekday() + 1) % 7)
    s = datetime.datetime.combine(last_sun(3), datetime.time(1))
    e = datetime.datetime.combine(last_sun(10), datetime.time(1))
    return utc + datetime.timedelta(hours=2 if s <= utc < e else 1)


def iso_frankfurt(text):
    """'2026-11-11T10:10:25+00:00' -> '11:10' (Frankfurt)."""
    try:
        d = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return ""
    if d.tzinfo is not None:
        d = d.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return to_frankfurt((d - datetime.datetime(1970, 1, 1)).total_seconds()).strftime("%H:%M")


def num(x, nd=2):
    return ("{:,.%df}" % nd).format(x).replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x):
    return ("+" if x >= 0 else "") + num(x, 2) + " %"


class Source:
    def __init__(self, offline=None):
        self.offline = offline

    def text(self, url, name):
        if self.offline:
            p = os.path.join(self.offline, name)
            if not os.path.exists(p):
                raise BriefError("offline: %s missing" % name)
            with open(p, encoding="utf-8", errors="replace") as fh:
                return fh.read()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 - every source may fail on its own
            raise BriefError("%s: %s" % (urllib.parse.urlsplit(url).netloc, e))


# ---------------------------------------------------------------- 1 markets

def markets(src):
    syms = ",".join(urllib.parse.quote(s) for _, s in MARKETS)
    doc = json.loads(src.text(SPARK % syms, "spark-markets.json"))
    got = {}
    for it in (doc.get("spark") or {}).get("result") or []:
        resp = (it.get("response") or [{}])[0] or {}
        m = resp.get("meta") or {}
        closes = [c for c in (((resp.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []) if c]
        price = m.get("regularMarketPrice")
        prev = m.get("previousClose") or (closes[-2] if len(closes) >= 2 else m.get("chartPreviousClose"))
        if price is None or not prev:
            continue
        t = m.get("regularMarketTime")
        got[it.get("symbol")] = {"price": price, "prev": prev, "chg": 100.0 * (price / prev - 1),
                                 "time": to_frankfurt(t).strftime("%d.%m. %H:%M") if t else ""}
    rows = []
    for name, sym in MARKETS:
        if sym in got:
            rows.append(dict(got[sym], name=name, symbol=sym))
    return rows


# ---------------------------------------------------------------- 2 calendar

def calendar(src, min_stars=2):
    h = src.text(CALENDAR, "calendar.html")
    tables = [m.group(0) for m in re.finditer(r"<table.*?</table>", h, re.S) if "Prognose" in m.group(0)]
    if not tables:
        raise BriefError("finanzen.net: no calendar table found (the page changed?)")
    out = []
    for r in re.findall(r"<tr.*?</tr>", tables[0], re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        if len(tds) < 8:
            continue
        clean = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in tds]
        stars = tds[3].count("font-color-content-emphasis")
        if not re.match(r"^\d\d:\d\d$", clean[0]):
            continue
        out.append({"time": clean[0], "country": clean[2], "stars": stars, "event": clean[4],
                    "previous": clean[5], "forecast": clean[6], "actual": clean[7]})
    keep = [e for e in out if e["stars"] >= 3 or (e["stars"] >= min_stars and e["country"] in FIRST)]
    return keep


# ---------------------------------------------------------------- 3 news

def headlines(src, n=10):
    doc = json.loads(src.text(NEWS % n, "news-dpa.json"))
    out = []
    for x in doc.get("data") or []:
        t = str(x.get("time") or "")
        out.append({"time": t[11:16], "date": t[:10], "headline": x.get("headline"), "source": x.get("source")})
    return out


# ---------------------------------------------------------------- 4/5/6 the other tools

def run_tool(argv, offline_json=None):
    """Run a sibling tool with --json; returns its JSON or raises BriefError."""
    if offline_json:
        if not os.path.exists(offline_json):
            raise BriefError("offline: %s missing" % offline_json)
        with open(offline_json, encoding="utf-8") as fh:
            return json.load(fh)
    p = subprocess.run([sys.executable] + argv + ["--json"], capture_output=True, text=True, timeout=300)
    try:
        return json.loads(p.stdout)
    except ValueError:
        raise BriefError((p.stderr or p.stdout or "no output").strip().splitlines()[-1][:200])


def ideas(fr, a):
    scan = os.path.join(HERE, "scan.py")
    uni = "trader/universe-xetra.txt"
    if not a.offline and not os.path.exists(uni):
        subprocess.run([sys.executable, scan, "universe", "--market", "xetra", "--indices", a.indices],
                       capture_output=True, text=True, timeout=120)
    out = {}
    off = (lambda n: os.path.join(a.offline, n)) if a.offline else (lambda n: None)
    try:
        out["daily"] = run_tool([scan, "daily", "--market", "xetra", "--quiet"], off("scan-daily.json"))
    except BriefError as e:
        out["daily_error"] = str(e)
    if fr.time() >= datetime.time(9, 20) and fr.weekday() < 5:
        try:
            out["orb"] = run_tool([scan, "orb", "--market", "xetra", "--quiet", "--no-write"], off("scan-orb.json"))
        except BriefError as e:
            out["orb_error"] = str(e)
    return out


def yahoo_symbol_for(src, pos):
    """The stock behind a position: a turbo's underlying (onvista / Boerse Frankfurt via turbo.py), or the
    stock's own ISIN, as its Yahoo ticker (.DE preferred). None when it cannot be found."""
    isin = pos.get("isin")
    if pos.get("kind") == "turbo" and isin and os.path.exists(TURBO):
        try:
            off = os.path.join(src.offline, "turbo-info-%s.json" % isin) if src.offline else None
            isin = (run_tool([TURBO, "info", isin], off) or {}).get("underlying_isin") or isin
        except BriefError:
            return None
    if not isin:
        return None
    try:
        doc = json.loads(src.text("https://query2.finance.yahoo.com/v1/finance/search?q=%s&quotesCount=6&newsCount=0" % isin,
                                  "yh-search-%s.json" % isin))
    except (BriefError, ValueError):
        return None
    q = doc.get("quotes") or []
    de = [x["symbol"] for x in q if str(x.get("symbol", "")).endswith(".DE")]
    return (de or [x.get("symbol") for x in q] or [None])[0]


def open_positions(path):
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return []
    out = []
    for t in doc.get("trades") or []:
        held = t["qty"] - sum(c["qty"] for c in t.get("closes") or [])
        if held > 0:
            out.append(dict(t, held=held))
    return out


def position_lines(positions, a):
    rows = []
    for t in positions:
        r = {"id": t["id"], "name": t["name"], "isin": t.get("isin"), "held": t["held"], "buy": t["price"],
             "stop": t.get("stop"), "kind": t.get("kind")}
        if t.get("kind") == "turbo" and t.get("isin") and os.path.exists(TURBO):
            try:
                off = os.path.join(a.offline, "turbo-%s.json" % t["isin"]) if a.offline else None
                d = run_tool([TURBO, "position", t["isin"], "--qty", str(t["held"]), "--buy", str(t["price"])], off)
                r.update(value=d.get("value"), pnl=d.get("pnl"), underlying=d.get("underlying"),
                         ko_distance=d.get("ko_distance"), knock_out=(d.get("turbo") or {}).get("barrier"))
            except BriefError as e:
                r["error"] = str(e)
        rows.append(r)
    return rows


# ---------------------------------------------------------------- render

def render(doc):
    L = ["# Morgen-Briefing %s, %s Uhr Frankfurt" % (doc["date"], doc["time"]), ""]
    if doc.get("markets"):
        L += ["## Märkte", "", "| Markt | Kurs | Veränderung | Stand |", "| --- | --- | --- | --- |"]
        for m in doc["markets"]:
            L.append("| %s | %s | %s | %s |" % (m["name"], num(m["price"], 4 if "/" in m["name"] else 2), pct(m["chg"]), m["time"]))
        L.append("")
    if doc.get("calendar") is not None:
        L += ["## Termine heute (Frankfurter Zeit, 2-3 Sterne)", ""]
        if not doc["calendar"]:
            L.append("Keine wichtigen Termine gefunden.")
        for e in doc["calendar"]:
            extra = ", ".join(x for x in (
                ("Prognose %s" % e["forecast"]) if e["forecast"] else "", ("vorher %s" % e["previous"]) if e["previous"] else "",
                ("**aktuell %s**" % e["actual"]) if e["actual"] else "") if x)
            L.append("- %s %s: %s %s%s" % (e["time"], e["country"], e["event"], "*" * e["stars"], (" (%s)" % extra) if extra else ""))
        L.append("")
    if doc.get("news"):
        L += ["## Börsen- und Wirtschaftsnews (dpa-AFX)", ""]
        for n in doc["news"]:
            L.append("- %s %s" % (n["time"], n["headline"]))
        L.append("")
    idea = doc.get("ideas") or {}
    if idea:
        L += ["## Interessante Charts (DAX/MDAX, keine Kaufempfehlung)", ""]
        d = idea.get("daily")
        if d:
            hits = d.get("hits") or []
            L.append("Tagesmuster (Schlusskurse %s): %d Treffer." % (str(d.get("as_of") or "gestern").replace(" close", ""), len(hits)))
            for h in hits[:8]:
                L.append("- %s %s EUR: %s" % (h.get("symbol"), num(h.get("price") or 0),
                                              ", ".join(SETUP_DE.get(x, x) for x in h.get("setups") or [])))
        if idea.get("daily_error"):
            L.append("Tagesscan fehlgeschlagen: %s" % idea["daily_error"])
        o = idea.get("orb")
        if o:
            hits = o.get("hits") or []
            L.append("Ausbrüche aus der Eröffnungsspanne bisher: %d." % len(hits))
            for h in hits[:8]:
                L.append("- %s %s bei %s EUR (Spanne %s bis %s)" % (
                    h.get("bar_start") and "%s Uhr" % (h["bar_start"]) or h.get("at", ""), h.get("symbol"),
                    num(h.get("price") or 0), num(h.get("or_low") or 0), num(h.get("or_high") or 0)))
        elif doc["time"] < "09:20":
            L.append("Ausbrüche aus der Eröffnungsspanne: ab 9:20 Uhr.")
        if idea.get("orb_error"):
            L.append("Ausbruchs-Scan fehlgeschlagen: %s" % idea["orb_error"])
        L.append("")
    wn = doc.get("watch_news") or {}
    if wn.get("items") or wn.get("moves"):
        L += ["## News zu Ideen und Positionen", ""]
        for m in wn.get("moves") or []:
            if m.get("moving"):
                L.append("- %s bewegt sich: %s zum Vortag" % (m["ticker"], pct(m["pct"])))
        for it in (wn.get("items") or [])[:10]:
            L.append("- %s %s: %s%s" % (iso_frankfurt(it.get("time")), it.get("ticker"), it.get("title"),
                                       (" [%s]" % ", ".join(it.get("tags"))) if it.get("tags") else ""))
        L.append("")
    if doc.get("positions") is not None:
        L += ["## Deine offenen Positionen", ""]
        if not doc["positions"]:
            L.append("Keine offenen Positionen im Tagebuch (trader/journal.json).")
        for p in doc["positions"]:
            if p.get("value") is not None:
                L.append("- #%s %s: %s Stück, Wert %s EUR (%s EUR), Aktie %s, Knock-out %s (%s entfernt)%s" % (
                    p["id"], p["name"], num(p["held"], 0), num(p["value"]), ("+" if p["pnl"] >= 0 else "") + num(p["pnl"]),
                    num(p["underlying"]), num(p["knock_out"]), pct(100 * p["ko_distance"]),
                    (", Stop %s" % num(p["stop"])) if p.get("stop") else ", KEIN STOP"))
            else:
                L.append("- #%s %s: %s Stück zu %s%s%s" % (p["id"], p["name"], num(p["held"], 0), num(p["buy"]),
                                                       (", Stop %s" % num(p["stop"])) if p.get("stop") else ", KEIN STOP",
                                                       (" (%s)" % p["error"]) if p.get("error") else ""))
        L.append("")
    if doc.get("errors"):
        L += ["Nicht erreichbar: " + "; ".join(doc["errors"]), ""]
    L.append("Kostenlose, inoffizielle Daten, teils etwa 15 Minuten verzögert. Keine Anlageberatung; nichts wurde geordert.")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Morning briefing: markets, calendar, news, ideas, positions.")
    ap.add_argument("--no-scan", action="store_true", help="skip the DAX/MDAX scans and their news")
    ap.add_argument("--no-calendar", action="store_true")
    ap.add_argument("--indices", default="dax,mdax", help="scan universe (dax, mdax, sdax, tecdax)")
    ap.add_argument("--news", type=int, default=10, help="market headlines to show")
    ap.add_argument("--journal", default="trader/journal.json")
    ap.add_argument("--offline", metavar="DIR", help="saved responses instead of the network (tests)")
    ap.add_argument("--now", help="Frankfurt time to report, e.g. 2026-11-11 08:15 (tests)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    src = Source(a.offline)
    fr = datetime.datetime.strptime(a.now, "%Y-%m-%d %H:%M") if a.now else frankfurt_now()
    doc = {"date": fr.strftime("%a %d.%m.%Y").replace("Mon", "Mo").replace("Tue", "Di").replace("Wed", "Mi")
           .replace("Thu", "Do").replace("Fri", "Fr").replace("Sat", "Sa").replace("Sun", "So"),
           "time": fr.strftime("%H:%M"), "errors": []}
    for key, fn in (("markets", lambda: markets(src)),
                    ("calendar", (lambda: calendar(src)) if not a.no_calendar else None),
                    ("news", lambda: headlines(src, a.news))):
        if fn is None:
            continue
        try:
            doc[key] = fn()
        except (BriefError, ValueError, KeyError) as e:
            doc["errors"].append("%s (%s)" % (key, e))
    positions = open_positions(a.journal)
    tickers = []
    for p in positions:
        sym = yahoo_symbol_for(src, p) if (p.get("isin") or p.get("kind") == "stock") else None
        if sym and sym not in tickers:
            tickers.append(sym)
    if not a.no_scan:
        doc["ideas"] = ideas(fr, a)
        for k in ("orb", "daily"):
            for h in ((doc["ideas"].get(k) or {}).get("hits") or [])[:5]:
                if h.get("symbol") and h["symbol"] not in tickers:
                    tickers.append(h["symbol"])
    if tickers:
        try:
            off = os.path.join(a.offline, "watch-news.json") if a.offline else None
            doc["watch_news"] = run_tool([os.path.join(HERE, "news.py"), "--market", "xetra", "--tickers"] + tickers[:10]
                                         + ["--hours", "24", "--dry-run"], off)
        except BriefError as e:
            doc["errors"].append("watch news (%s)" % e)
    doc["positions"] = position_lines(positions, a)
    if a.json:
        print(json.dumps(doc, indent=2, ensure_ascii=False, default=str))
    else:
        print(render(doc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
