#!/usr/bin/env python3
"""watch.py: the risk watch for open trades. Run it every hour; it speaks up only when something moves.

    python3 watch.py                                  # positions from trader/journal.json
    python3 watch.py --turbo DE000FD4P6W7:7751:1.31:2.00   # or name a turbo: ISIN:qty:buy:stop
    python3 watch.py --quiet                          # one line "OK ..." when nothing is up
    python3 watch.py --json

Level: OK, ACHTUNG (look at it), ALARM (look now). Checks, each with its reason:

  positions   a turbo's stock within 1.5 % of the stop (ALARM within 0.5 %), the stop already
              hit, no stop at all, the knock-out within 5 %; a fall of 1.5 % in 30 minutes
              (real-time L&S prices via ../trader-turbo/turbo.py)
  market      DAX or US futures down 1.5 % (ALARM 3 %), VIX up 15 % on the day (Yahoo)
  headlines   breaking news of the last --minutes (default 60) from Financial Juice's public
              feed and dpa-AFX: war, attack, sanctions, tariffs, emergency rate moves, crashes,
              profit warnings, insolvencies (English and German words) or the name of a stock
              you hold; each headline is shown once (trader/state/watch.json)
  crowd       r/wallstreetbetsGER (public RSS, new and hot): posts naming what you hold, and the
              names the crowd talks about most; noise, never a reason on its own

It suggests what to look at (the stop, a partial sale, the turbo's knock-out), never what to do,
and never orders. Free, unofficial sources, no logins: a source that fails is named, the rest runs.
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
UA = "Mozilla/5.0 (compatible; day-trader-skill/2.4; trader-briefing watch)"
FJ = "https://www.financialjuice.com/feed.ashx?xy=rss"
DPA = "https://api.boerse-frankfurt.de/v1/data/category_news?newsType=ALL&lang=de&offset=0&limit=40"
REDDIT = ("https://www.reddit.com/r/wallstreetbetsGER/new/.rss", "https://www.reddit.com/r/wallstreetbetsGER/.rss")
SPARK = "https://query2.finance.yahoo.com/v7/finance/spark?symbols=%s&range=5d&interval=1d"
MARKETS = [("DAX", "^GDAXI"), ("S&P 500 Future", "ES=F"), ("Nasdaq 100 Future", "NQ=F"), ("VIX", "^VIX")]

# (weight, pattern): 3 = can move the whole market at once, 2 = sector or rates, 1 = worth a look
RISK = [
    (3, r"\b(war|invasion|invade[sd]?|missile|airstrike|air strike|attack(?:s|ed)?|nuclear|martial law|coup|terror\w*)\b"),
    (3, r"\b(Krieg\w*|Invasion|Rakete\w*|Luftangriff\w*|Angriff\w*|Atom\w*|Terror\w*|Putsch\w*|Kriegsrecht)\b"),
    (3, r"\b(emergency (?:rate|meeting|cut|hike)|circuit breaker|trading halt\w*|flash crash|market crash|bank run)\b"),
    (3, r"\b(Notfall\w*|Handelsstopp|Börsencrash|Crash|Bank-?Run)\b"),
    (2, r"\b(sanction\w*|tariff\w*|embargo|export (?:ban|control\w*)|default\w*|downgrade[sd]?|bankrupt\w*|insolven\w*)\b"),
    (2, r"\b(Sanktion\w*|Zölle?n?|Strafzöll\w*|Embargo|Exportverbot\w*|Herabstufung|Pleite|Insolvenz\w*|Zahlungsausfall)\b"),
    (2, r"\b(profit warning|guidance cut|cuts? (?:its )?(?:guidance|outlook|forecast)|recall\w*|probe|raid(?:ed)?)\b"),
    (2, r"\b(Gewinnwarnung|Prognosesenkung|senkt (?:die )?(?:Prognose|Jahresziele|Ausblick)|Razzia|Rückruf\w*)\b"),
    (1, r"\b(Fed|FOMC|ECB|EZB|Powell|Lagarde|rate (?:hike|cut)|Zinserhöhung|Zinssenkung|CPI|Inflation|NFP|payrolls)\b"),
]


class WatchError(Exception):
    pass


# ---------------------------------------------------------------- helpers

def frankfurt(utc):
    y = utc.year

    def last_sun(m):
        d = datetime.date(y, m, 31)
        return d - datetime.timedelta(days=(d.weekday() + 1) % 7)
    s = datetime.datetime.combine(last_sun(3), datetime.time(1))
    e = datetime.datetime.combine(last_sun(10), datetime.time(1))
    return utc + datetime.timedelta(hours=2 if s <= utc < e else 1)


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)


def num(x, nd=2):
    return ("{:,.%df}" % nd).format(x).replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x):
    return ("+" if x >= 0 else "") + num(x, 1) + " %"


class Source:
    def __init__(self, offline=None):
        self.offline = offline

    def text(self, url, name):
        if self.offline:
            p = os.path.join(self.offline, name)
            if not os.path.exists(p):
                raise WatchError("offline: %s missing" % name)
            with open(p, encoding="utf-8", errors="replace") as fh:
                return fh.read()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 - each source fails on its own
            raise WatchError("%s: %s" % (urllib.parse.urlsplit(url).netloc, e))


def run_json(argv, offline_file=None):
    if offline_file:
        if not os.path.exists(offline_file):
            raise WatchError("offline: %s missing" % os.path.basename(offline_file))
        with open(offline_file, encoding="utf-8") as fh:
            return json.load(fh)
    p = subprocess.run([sys.executable] + argv + ["--json"], capture_output=True, text=True, timeout=120)
    try:
        return json.loads(p.stdout)
    except ValueError:
        raise WatchError((p.stderr or "no output").strip().splitlines()[-1][:200])


# ---------------------------------------------------------------- feeds

def parse_rss_dates(text):
    """RSS <item> or Atom <entry> -> [{title, time (naive UTC), id, link}]."""
    out = []
    for block in re.findall(r"<item>(.*?)</item>", text, re.S) or re.findall(r"<entry>(.*?)</entry>", text, re.S):
        t = re.search(r"<title[^>]*>(.*?)</title>", block, re.S)
        if not t:
            continue
        title = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", t.group(1))).strip()
        when = None
        d = re.search(r"<pubDate>(.*?)</pubDate>", block)
        if d:
            try:
                when = datetime.datetime.strptime(d.group(1).strip()[:25], "%a, %d %b %Y %H:%M:%S")
            except ValueError:
                when = None
        u = re.search(r"<(?:updated|published)>(.*?)</(?:updated|published)>", block)
        if when is None and u:
            try:
                dt = datetime.datetime.fromisoformat(u.group(1).strip().replace("Z", "+00:00"))
                when = dt.astimezone(datetime.timezone.utc).replace(tzinfo=None)
            except ValueError:
                when = None
        g = re.search(r"<(?:guid|id)[^>]*>(.*?)</(?:guid|id)>", block, re.S)
        link = re.search(r"<link[^>]*?(?:href=\"([^\"]+)\"[^>]*/?>|>(.*?)</link>)", block, re.S)
        out.append({"title": title, "time": when, "id": (g.group(1).strip() if g else title),
                    "link": (link.group(1) or link.group(2)).strip() if link else ""})
    return out


def financial_juice(src):
    items = parse_rss_dates(src.text(FJ, "financialjuice.xml"))
    for it in items:
        it["title"] = re.sub(r"^FinancialJuice:\s*", "", it["title"])
        it["source"] = "Financial Juice"
    return items


def dpa(src):
    doc = json.loads(src.text(DPA, "dpa.json"))
    out = []
    for x in doc.get("data") or []:
        try:
            dt = datetime.datetime.fromisoformat(str(x.get("time"))).astimezone(datetime.timezone.utc).replace(tzinfo=None)
        except ValueError:
            dt = None
        out.append({"title": x.get("headline") or "", "time": dt, "id": x.get("id") or x.get("headline"),
                    "source": "dpa-AFX", "link": ""})
    return out


def score(title, names):
    """(weight, matched words): risk words, plus 2 for a held name."""
    w, hits = 0, []
    for weight, pat in RISK:
        m = re.search(pat, title, re.I)
        if m:
            w = max(w, weight)
            hits.append(m.group(0))
    for n in names:
        if n and re.search(r"\b%s\b" % re.escape(n), title, re.I):
            w = max(w, 2)
            hits.append(n)
    return w, hits


# ---------------------------------------------------------------- checks

def market_check(src):
    syms = ",".join(urllib.parse.quote(s) for _, s in MARKETS)
    doc = json.loads(src.text(SPARK % syms, "spark-watch.json"))
    got = {}
    for it in (doc.get("spark") or {}).get("result") or []:
        resp = (it.get("response") or [{}])[0] or {}
        m = resp.get("meta") or {}
        closes = [c for c in (((resp.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []) if c]
        price, prev = m.get("regularMarketPrice"), m.get("previousClose") or (closes[-2] if len(closes) >= 2 else None)
        if price and prev:
            got[it.get("symbol")] = 100.0 * (price / prev - 1)
    flags, rows = [], []
    for name, sym in MARKETS:
        if sym not in got:
            continue
        c = got[sym]
        rows.append({"name": name, "chg": c})
        if sym == "^VIX":
            if c >= 15:
                flags.append((2, "VIX (Angstbarometer) %s heute" % pct(c)))
        elif c <= -3:
            flags.append((3, "%s %s heute" % (name, pct(c))))
        elif c <= -1.5:
            flags.append((2, "%s %s heute" % (name, pct(c))))
    return rows, flags


def parse_turbo_arg(text):
    parts = text.split(":")
    if len(parts) < 3:
        raise WatchError("--turbo wants ISIN:QTY:BUY[:STOP], e.g. DE000FD4P6W7:7751:1.31:2.00")
    return {"id": "-", "name": parts[0], "isin": parts[0], "kind": "turbo", "held": int(parts[1]),
            "price": float(parts[2]), "stop": float(parts[3]) if len(parts) > 3 and parts[3] else None}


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


def position_check(p, a):
    """A turbo position -> (row, flags). Stocks get their name into the headline check only."""
    flags = []
    row = {"name": p["name"], "isin": p.get("isin"), "held": p["held"], "buy": p["price"], "stop": p.get("stop")}
    if p.get("kind") != "turbo" or not p.get("isin") or not os.path.exists(TURBO):
        if p.get("stop") is None:
            flags.append((1, "%s: kein Stop eingetragen" % p["name"]))
        return row, flags
    off = (lambda n: os.path.join(a.offline, n)) if a.offline else (lambda n: None)
    d = run_json([TURBO, "position", p["isin"], "--qty", str(p["held"]), "--buy", str(p["price"])],
                 off("turbo-position-%s.json" % p["isin"]))
    t = d.get("turbo") or {}
    s = d.get("underlying")
    if row["name"] == p.get("isin") and t.get("underlying_name"):
        row["name"] = p["name"] = "Turbo %s" % t["underlying_name"]
    row.update(underlying=s, value=d.get("value"), pnl=d.get("pnl"), name_stock=t.get("underlying_name"),
               knock_out=t.get("barrier"), ko_distance=d.get("ko_distance"))
    call = t.get("side", "call") == "call"
    if p.get("stop") is not None and t.get("ratio"):
        su = t["strike"] + p["stop"] / t["ratio"] if call else t["strike"] - p["stop"] / t["ratio"]
        gap = (s / su - 1) if call else (su / s - 1)
        row.update(stop_underlying=round(su, 2), stop_distance=gap)
        if gap <= 0:
            flags.append((3, "%s: Stop-Marke %s erreicht oder unterschritten (Aktie %s): prüf, ob verkauft wurde"
                          % (p["name"], num(su), num(s))))
        elif gap <= 0.005:
            flags.append((3, "%s: Aktie %s nur noch %s über der Stop-Marke %s" % (p["name"], num(s), pct(100 * gap), num(su))))
        elif gap <= 0.015:
            flags.append((2, "%s: Aktie %s nur %s über der Stop-Marke %s" % (p["name"], num(s), pct(100 * gap), num(su))))
    else:
        flags.append((2, "%s: kein Stop eingetragen, Knock-out bei %s (%s entfernt)" % (
            p["name"], num(t.get("barrier") or 0), pct(100 * abs(d.get("ko_distance") or 0)))))
    if d.get("ko_distance") is not None and abs(d["ko_distance"]) <= 0.05:
        flags.append((3, "%s: Knock-out %s nur %s entfernt" % (p["name"], num(t["barrier"]), pct(100 * abs(d["ko_distance"])))))
    # the last 30 minutes, real time (L&S); offline tests read move-<ISIN>.json
    move = None
    if a.offline:
        mf = off("move-%s.json" % p["isin"])
        if os.path.exists(mf):
            with open(mf) as fh:
                move = json.load(fh).get("move_30m")
    else:
        move = ls_move(t.get("underlying_isin"))
    if move is not None:
        row["move_30m"] = move
        if (move <= -1.5 and call) or (move >= 1.5 and not call):
            flags.append((2, "%s: Aktie in 30 Minuten %s" % (t.get("underlying_name") or p["name"], pct(move))))
    return row, flags


def ls_move(isin):
    """Change of the stock over the last 30 minutes from L&S 1-minute prices (real time), or None."""
    try:
        q = json.loads(urllib.request.urlopen(urllib.request.Request(
            "https://www.ls-tc.de/_rpc/json/.lstc/instrument/search/main?q=%s&localeId=2" % isin,
            headers={"User-Agent": UA}), timeout=20).read().decode())
        lsid = next((x.get("instrumentId") for x in q if x.get("isin") == isin), None)
        if not lsid:
            return None
        ch = json.loads(urllib.request.urlopen(urllib.request.Request(
            "https://www.ls-tc.de/_rpc/json/instrument/chart/dataForInstrument?instrumentId=%s" % lsid,
            headers={"User-Agent": UA}), timeout=20).read().decode())
        pts = ((ch.get("series") or {}).get("intraday") or {}).get("data") or []
        if len(pts) < 5:
            return None
        last_t, last_p = pts[-1]
        past = [p for t, p in pts if t <= last_t - 30 * 60 * 1000]
        return 100.0 * (last_p / past[-1] - 1) if past else None
    except Exception:  # noqa: BLE001
        return None


def crowd(src, names):
    posts, seen = [], set()
    for i, url in enumerate(REDDIT):
        try:
            for it in parse_rss_dates(src.text(url, "reddit-%d.xml" % i)):
                if it["id"] not in seen:
                    seen.add(it["id"])
                    posts.append(it)
        except WatchError:
            continue
    if not posts:
        raise WatchError("reddit: no posts (rate limit?)")
    mine = [p for p in posts if any(n and re.search(r"\b%s\b" % re.escape(n), p["title"], re.I) for n in names)]
    words = {}
    for p in posts:
        for w in re.findall(r"\$?[A-Z][A-Za-z]{2,}(?:\s[A-Z][a-z]+)?", p["title"]):
            if w.lower() in STOP:
                continue
            words[w] = words.get(w, 0) + 1
    top = sorted(words.items(), key=lambda kv: -kv[1])[:6]
    return {"posts": len(posts), "mine": mine[:5], "top": [{"word": w, "count": c} for w, c in top if c >= 2]}


STOP = set("""was wie wer wann warum wo die der das den dem ein eine einer und oder aber nicht noch auch nur mal schon
jetzt heute morgen gestern hier mit von für auf aus bei nach über unter ich du er sie es wir ihr mein dein euer
the and for you are this that with what when why how who just long short call put rein raus alles nichts ganz
gibt habt hab hat haben sind ist war wird werden kann kaufen verkaufen aktie aktien depot dax gewinn verlust geld
lustig willkommen nur angenommen euer eure""".split())


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Risk watch for open trades: positions, market, headlines, crowd.")
    ap.add_argument("--turbo", action="append", help="ISIN:QTY:BUY[:STOP], instead of the journal; repeatable")
    ap.add_argument("--journal", default="trader/journal.json")
    ap.add_argument("--names", help="extra names to watch in the news, comma separated (e.g. 'GE Vernova,Siemens')")
    ap.add_argument("--minutes", type=int, default=60, help="headlines of the last N minutes")
    ap.add_argument("--state", default="trader/state/watch.json", help="headlines already shown")
    ap.add_argument("--no-crowd", action="store_true", help="skip r/wallstreetbetsGER")
    ap.add_argument("--quiet", action="store_true", help="one line when the level is OK")
    ap.add_argument("--offline", metavar="DIR")
    ap.add_argument("--now", help="UTC time, e.g. 2026-11-11T13:00 (tests)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    src = Source(a.offline)
    now = datetime.datetime.fromisoformat(a.now) if a.now else utc_now()
    errors, flags = [], []
    positions = [parse_turbo_arg(x) for x in (a.turbo or [])] or open_positions(a.journal)
    rows = []
    names = [x.strip() for x in (a.names or "").split(",") if x.strip()]
    for p in positions:
        try:
            r, f = position_check(p, a)
            rows.append(r)
            flags += f
            for n in (r.get("name_stock"), p.get("name") if p.get("kind") == "stock" else None):
                if n and n not in names:
                    names.append(n)
        except WatchError as e:
            errors.append("%s (%s)" % (p.get("name"), e))
    try:
        mkt, f = market_check(src)
        flags += f
    except (WatchError, ValueError) as e:
        mkt = []
        errors.append("Märkte (%s)" % e)
    state = {}
    try:
        with open(a.state, encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        state = {}
    seen = set(state.get("seen") or [])
    news = []
    for fn in (financial_juice, dpa):
        try:
            for it in fn(src):
                if it["time"] is None or (now - it["time"]).total_seconds() > a.minutes * 60:
                    continue
                w, hits = score(it["title"], names)
                if w and it["id"] not in seen:
                    news.append(dict(it, weight=w, hits=hits))
        except (WatchError, ValueError) as e:
            errors.append("%s (%s)" % (fn.__name__.replace("_", " "), e))
    news.sort(key=lambda x: (-x["weight"], -(x["time"] or now).timestamp()))
    for n in news:
        if n["weight"] >= 3:
            flags.append((3, "Eilmeldung (%s): %s" % (n["source"], n["title"])))
        elif n["weight"] == 2:
            flags.append((2, "Meldung (%s): %s" % (n["source"], n["title"])))
    cr = None
    if not a.no_crowd:
        try:
            cr = crowd(src, names)
        except WatchError as e:
            errors.append(str(e))
    level = max([f[0] for f in flags] or [0])
    word = {0: "OK", 1: "OK", 2: "ACHTUNG", 3: "ALARM"}[level]
    if not a.offline:
        state["seen"] = sorted(seen | set(n["id"] for n in news))[-500:]
        d = os.path.dirname(a.state)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(a.state, "w", encoding="utf-8") as fh:
            json.dump(state, fh)
    fr = frankfurt(now)
    doc = {"level": word, "time_frankfurt": fr.strftime("%Y-%m-%d %H:%M"), "flags": [{"weight": w, "text": t} for w, t in flags],
           "positions": rows, "markets": mkt, "headlines": [dict(n, time=n["time"].isoformat() if n["time"] else None) for n in news],
           "crowd": cr, "errors": errors}
    if a.json:
        print(json.dumps(doc, indent=2, ensure_ascii=False, default=str))
        return 0
    if a.quiet and word == "OK":
        bits = ["; ".join("%s %s" % (r.get("name_stock") or r["name"], num(r["underlying"])) for r in rows if r.get("underlying"))]
        print("OK %s Uhr Frankfurt. %s" % (fr.strftime("%H:%M"), " ".join(b for b in bits if b)))
        return 0
    L = ["Risiko-Wächter %s Uhr Frankfurt: **%s**" % (fr.strftime("%d.%m. %H:%M"), word)]
    for w, t in sorted(flags, key=lambda x: -x[0]):
        L.append("- %s %s" % ({3: "ALARM", 2: "ACHTUNG", 1: "Hinweis"}[w], t))
    for r in rows:
        if r.get("underlying"):
            L.append("Position %s: Wert %s EUR (%s EUR), Aktie %s%s%s" % (
                r["name"], num(r["value"]), ("+" if r["pnl"] >= 0 else "") + num(r["pnl"]), num(r["underlying"]),
                (", Stop-Marke %s (%s entfernt)" % (num(r["stop_underlying"]), pct(100 * r["stop_distance"]))) if r.get("stop_underlying") else "",
                (", 30 Min. %s" % pct(r["move_30m"])) if r.get("move_30m") is not None else ""))
    if mkt:
        L.append("Märkte: " + ", ".join("%s %s" % (m["name"], pct(m["chg"])) for m in mkt))
    if cr:
        if cr["mine"]:
            L.append("r/wallstreetbetsGER zu deinen Werten: " + " | ".join(p["title"][:80] for p in cr["mine"]))
        if cr["top"]:
            L.append("r/wallstreetbetsGER, oft genannt: " + ", ".join("%s (%d)" % (t["word"], t["count"]) for t in cr["top"]))
    if level >= 2:
        L.append("Anschauen, nicht automatisch handeln: Stop prüfen oder nachziehen (trader-turbo trail), ein Teilverkauf, "
                 "der Abstand zum Knock-out. Eine Meldung allein ist kein Verkaufssignal.")
    if errors:
        L.append("Nicht erreichbar: " + "; ".join(errors))
    L.append("Freie, inoffizielle Quellen. Keine Anlageberatung; nichts wurde geordert.")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
