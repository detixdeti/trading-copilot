#!/usr/bin/env python3
"""Trade ideas with reasons: "NVDA: Long-Idee, interessant weil ...".

Scores each stock on fixed chart rules (trend, 20-day breakout, flag, volume, strength
against its index, RSI), checks how the same score did on this stock over the last
two years (5 days later: how often higher, by how much on average), and prints a verdict
with the reasons, an entry, a stop (2 x ATR) and a target (2R).

  ideas.py NVDA,SIE.DE,ENR.DE            a few stocks
  ideas.py --watchlist trader/watchlist.json   the scanner's hits
  ideas.py --universe trader/universe-xetra.txt --top 5   rank a whole list
  ideas.py NVDA --short                  also look for short ideas
  ideas.py NVDA --json | --offline DIR

Rules, not a forecast: a rule that worked on the last two years can stop working.
"""

import argparse
import datetime
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

YH = "https://query1.finance.yahoo.com"
UA = "Mozilla/5.0 (compatible; day-trader-skill/2.5; trader-ideas)"
HOLD = 5            # days the backtest holds an idea
EPOCH = datetime.datetime(1970, 1, 1)
LONG_MIN = 4        # score for a long idea
SHORT_MAX = -4      # score for a short idea


class IdeaError(Exception):
    pass


# ---------------------------------------------------------------- fetching

class Source:
    def __init__(self, offline=None, pause=0.2):
        self.offline, self.pause = offline, pause

    def _get(self, url, name, raw=False):
        if self.offline:
            p = os.path.join(self.offline, name)
            if not os.path.exists(p):
                raise IdeaError("offline: %s is missing" % p)
            with open(p, encoding="utf-8") as fh:
                return fh.read() if raw else json.load(fh)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        for attempt in (1, 2):
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    text = r.read().decode("utf-8", "replace")
                time.sleep(self.pause)
                return text if raw else json.loads(text)
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt == 1:
                    time.sleep(5)
                    continue
                raise IdeaError("%s answered HTTP %s" % (urllib.parse.urlsplit(url).netloc, e.code))
            except (urllib.error.URLError, OSError, ValueError) as e:
                raise IdeaError("could not reach %s: %s" % (urllib.parse.urlsplit(url).netloc, e))

    def daily(self, sym):
        return self._get("%s/v8/finance/chart/%s?range=2y&interval=1d" % (YH, urllib.parse.quote(sym)),
                         "yh-daily-%s.json" % sym)

    def news(self, sym):
        return self._get("https://feeds.finance.yahoo.com/rss/2.0/headline?s=%s&region=US&lang=en-US"
                         % urllib.parse.quote(sym), "yh-rss-%s.xml" % sym, raw=True)

    def gnews(self, query, lang="en"):
        q = urllib.parse.quote(query + " when:3d")
        loc = "hl=de&gl=DE&ceid=DE:de" if lang == "de" else "hl=en-US&gl=US&ceid=US:en"
        return self._get("https://news.google.com/rss/search?q=%s&%s" % (q, loc),
                         "gn-%s-%s.xml" % (lang, re.sub(r"\W+", "_", query)), raw=True)


def parse_daily(doc):
    r = ((doc.get("chart") or {}).get("result") or [None])[0]
    if not r or not r.get("timestamp"):
        raise IdeaError("Yahoo returned no daily bars")
    q = r["indicators"]["quote"][0]
    m = r.get("meta") or {}
    gmt = int(m.get("gmtoffset") or 0)

    def day(ts):
        return (EPOCH + datetime.timedelta(seconds=int(ts) + gmt)).date().isoformat()
    rows = []
    for i, ts in enumerate(r["timestamp"]):
        o, h, l, c, v = q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i]
        if None in (h, l, c):
            continue
        rows.append({"d": day(ts), "o": o or c, "h": h, "l": l, "c": c, "v": v or 0})
    # today's bar is often still empty in the daily series: take it from the live quote
    px, pt = m.get("regularMarketPrice"), m.get("regularMarketTime")
    if px and pt and (not rows or day(pt) > rows[-1]["d"]):
        rows.append({"d": day(pt), "o": px, "h": m.get("regularMarketDayHigh") or px,
                     "l": m.get("regularMarketDayLow") or px, "c": px, "v": m.get("regularMarketVolume") or 0,
                     "live": True})
    elif px and rows and pt and day(pt) == rows[-1]["d"]:
        rows[-1]["c"] = px
    name = " ".join(str(m.get("shortName") or m.get("longName") or "").split())
    name = re.sub(r" (N|I|A|O|NA|ST|VZ|O\.N\.)$", "", name)
    return {"symbol": m.get("symbol"), "ccy": m.get("currency") or "", "name": name, "bars": rows}


def headlines(xml_text, n=2):
    out = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return out
    for it in root.iter("item"):
        t = (it.findtext("title") or "").strip()
        if t:
            out.append({"title": t, "date": (it.findtext("pubDate") or "")[:16]})
        if len(out) >= n:
            break
    return out


def rss_items(xml_text, source):
    """All items of an RSS feed: [{title, source, time (UTC naive or None)}]."""
    out = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return out
    for it in root.iter("item"):
        t = " ".join((it.findtext("title") or "").split())
        if not t:
            continue
        when = None
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate") or "")
            when = dt.astimezone(datetime.timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
        except (TypeError, ValueError):
            pass
        out.append({"title": t, "source": source, "time": when})
    return out


# (key, label, points, major, pattern). Major negatives are event risks: they block a long idea.
NEWS_RULES = [
    ("ceo", "Chef-Wechsel / CEO unter Druck", -2, True,
     r"\b(oust|ousted|ousting|resign|resigns|resignation|steps? down|stepping down|(?<!-)fired (as|from|after)|fires (its )?(ceo|chief)|departure|succession|"
     r"rücktritt|tritt zurück|abgesetzt|abberufen|nachfolge)"),
    ("scandal", "Skandal / Affäre", -2, True,
     r"\b(affair|scandal|misconduct|relationship with|harass|affäre|skandal|fehlverhalten)"),
    ("probe", "Ermittlungen / Behörden", -2, True,
     r"\b(probe|investigation|investigat|subpoena|raid|doj|ftc|antitrust|sanction|ermittl|razzia|bafin|kartellamt|staatsanwalt)"),
    ("fraud", "Bilanz- oder Betrugsvorwurf", -3, True,
     r"\b(fraud|accounting irregular|restatement|short seller|short report|hindenburg|betrug|bilanzskandal|manipulation)"),
    ("warning", "Gewinnwarnung / Prognose gesenkt / verfehlt", -2, True,
     r"\b(profit warning|cuts? (its )?(guidance|forecast|outlook)|lowers? (guidance|forecast|outlook)|misses|missed estimates|"
     r"gewinnwarnung|senkt (die )?prognose|prognose gesenkt|verfehlt)"),
    ("downgrade", "Abstufung / Kursziel gesenkt", -1, False,
     r"\b(downgrade|downgraded|cut to (sell|underperform|neutral)|abgestuft|abstufung|kursziel gesenkt|senkt kursziel|verkaufsempfehlung)"),
    ("lawsuit", "Klage", -1, False, r"\b(lawsuit|sued|sues|class action|klage|verklagt)"),
    ("dilution", "Kapitalerhöhung / neue Aktien", -1, False,
     r"\b((stock|share|public|secondary|equity) offering|dilution|share sale|kapitalerhöhung|aktienplatzierung)"),
    ("drop", "Kurssturz in den Schlagzeilen", -1, False,
     r"\b(plunge|plunges|tank|tanks|sinks|sink|tumble|tumbles|crash|slump|sell-off|selloff|bricht ein|kurssturz|absturz|stürzt)"),
    ("upgrade", "Hochstufung / Kursziel angehoben", 1, False,
     r"\b(upgrade|upgraded|raised to (buy|outperform|overweight)|hochgestuft|kursziel (angehoben|erhöht)|hebt kursziel|kaufempfehlung)"),
    ("beat", "Zahlen besser als erwartet / Rekord / Prognose erhöht", 1, False,
     r"\b(beats?|tops estimates|record (quarter|year|revenue|profit)|raises? (its )?(guidance|forecast|outlook)|"
     r"rekord|übertrifft|hebt (die )?prognose|prognose (angehoben|erhöht)|gewinn explodiert|top-zahlen)"),
    ("payout", "Aktienrückkauf / höhere Dividende", 1, False,
     r"\b(buyback|repurchase|raises dividend|dividend (hike|increase)|aktienrückkauf|rückkauf|dividende (erhöht|verdreifacht|verdoppelt)|verdreifacht dividende)"),
    ("deal", "großer Auftrag / Deal", 1, False,
     r"\b(wins? (a )?contract|awarded|major order|partnership|großauftrag|auftrag|milliardenauftrag)"),
    ("rally", "Kurssprung in den Schlagzeilen", 1, False,
     r"\b(soar|soars|surge|surges|jumps?|rall(y|ies)|skyrocket|springt|kurssprung|kursrallye|haussiert)"),
]


# a short company name also appears inside its siblings' names: "Siemens" in "Siemens Energy"
SIBLINGS = {"siemens": ["energy", "healthineers", "gamesa"],
            "continental": ["gt", "gtc", "airlines", "resources", "digital", "free", "breakfast", "divide", "cup", "drift", "tire the"], "deutsche": ["bank", "telekom", "post", "börse", "boerse"],
            "porsche": ["se", "automobil holding"], "mercedes": [], "bayer": [], "allianz": [],
            "alphabet": [], "meta": ["materials"]}


# "fight fraud" is not a fraud charge
NOT_THE_EVENT = r"(fight|fighting|combat|against|prevent|prevention|anti|tackle|bekämpf|gegen)[- ]?\w*[- ]?(fraud|betrug|money laundering)"


def about_others(low, query):
    """'Deutsche Bank upgrades Unilever': the company is the analyst, the news is about someone else."""
    q = re.escape(query.lower())
    return bool(re.search(r"\b%s('s|s)?( \w+)? (analysts?|upgrades?|downgrades?|says|raises|cuts|initiates|sees|"
                          r"stuft|hebt|senkt|rät|empfiehlt|custody)" % q, low)) and \
        not re.search(r"\b%s('s)? (stock|shares|aktie)" % q, low)


def other_company(low, query):
    q = query.lower()
    nxt = SIBLINGS.get(q.split()[0]) if q and len(q.split()) == 1 else None
    if not nxt:
        return False
    return any(re.search(r"\b%s[ -]%s\b" % (re.escape(q), re.escape(w)), low) for w in nxt)


def company_query(name, sym):
    """'NVIDIA Corporation' -> 'NVIDIA'; 'Siemens Energy AG' -> 'Siemens Energy'."""
    n = re.sub(r"[,.]", " ", name or "")
    n = re.sub(r"\b(inc|corp|corporation|co|company|ag|se|nv|n\.v|plc|ltd|holdings?|group|kgaa|& co|sa)\b", " ", n, flags=re.I)
    n = " ".join(n.split())
    return n or sym.split(".")[0]


def news_check(items, query, now=None, days=3):
    """Headlines of the last `days` days that name the company -> points, event risks, labelled headlines."""
    now = now or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    words = [w.lower() for w in query.split() if len(w) > 2][:2]
    seen, hits = set(), []
    for it in items:
        if it["time"] and (now - it["time"]).total_seconds() > days * 86400:
            continue
        low = it["title"].lower()
        key = re.sub(r"\W+", "", low)[:60]
        if key in seen:
            continue
        seen.add(key)
        if words and not all(w in low for w in words) and it["source"] == "google":
            continue
        if other_company(low, query) or about_others(low, query):
            continue
        tags = [r for r in NEWS_RULES if re.search(r[4], low)]
        if re.search(NOT_THE_EVENT, low):
            tags = [r for r in tags if r[0] != "fraud"]
        hits.append(dict(it, tags=[r[0] for r in tags]))
    found = {}
    for h in hits:
        for k in h["tags"]:
            found.setdefault(k, []).append(h)
    pos = sum(r[2] for r in NEWS_RULES if r[0] in found and r[2] > 0)
    neg = sum(r[2] for r in NEWS_RULES if r[0] in found and r[2] < 0)
    points = max(-3, neg) + min(2, pos)
    risks = [r[1] for r in NEWS_RULES if r[0] in found and r[3]]
    reasons = []
    for r in NEWS_RULES:
        if r[0] in found:
            reasons.append((r[2], "News: %s (%d Schlagzeile%s)" % (r[1], len(found[r[0]]), "" if len(found[r[0]]) == 1 else "n")))
    pts = {r[0]: r[2] for r in NEWS_RULES}
    tagged = [h for h in hits if h["tags"]]
    tagged.sort(key=lambda h: h["time"] or datetime.datetime.min, reverse=True)       # newest first ...
    tagged.sort(key=lambda h: min(pts[k] for k in h["tags"]) if (neg or 0) < 0 and any(pts[k] < 0 for k in h["tags"])
                else -max(pts[k] for k in h["tags"]))                                 # ... the heaviest news first
    top = tagged[:4] or hits[:2]
    return {"points": points, "risks": risks, "reasons": reasons, "count": len(hits),
            "headlines": [{"title": h["title"], "source": h["source"],
                           "time": h["time"].strftime("%d.%m. %H:%M UTC") if h["time"] else "",
                           "tags": [next(r[1] for r in NEWS_RULES if r[0] == k) for k in h["tags"]]} for h in top]}


def gather_news(src, sym, name):
    q = company_query(name, sym)
    items, errs = [], []
    feeds = [("yahoo", lambda: src.news(sym)), ("google", lambda: src.gnews(q, "en"))]
    if sym.upper().endswith(".DE"):
        feeds.append(("google", lambda: src.gnews(q + " Aktie", "de")))
    for name_, f in feeds:
        try:
            items += rss_items(f(), name_)
        except IdeaError as e:
            errs.append(str(e))
    return q, items, errs


# ---------------------------------------------------------------- the rules

def sma(xs, n):
    return sum(xs[-n:]) / n if len(xs) >= n else None


def rsi(closes, n=14):
    if len(closes) < n + 1:
        return None
    g = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, len(closes))]
    lo = [max(0.0, closes[i - 1] - closes[i]) for i in range(1, len(closes))]
    ag, al = sum(g[:n]) / n, sum(lo[:n]) / n
    for i in range(n, len(g)):
        ag = (ag * (n - 1) + g[i]) / n
        al = (al * (n - 1) + lo[i]) / n
    return 100 - 100 / (1 + ag / al) if al else 100.0


def atr(bars, n=14):
    tr = [max(b["h"] - b["l"], abs(b["h"] - p["c"]), abs(b["l"] - p["c"])) for p, b in zip(bars[-n - 1:-1], bars[-n:])]
    return sum(tr) / len(tr) if tr else None


def score(bars, bench=None):
    """bars oldest first (>= 60) -> (score, [(points, reason)], numbers). bench: index closes by date."""
    c = [b["c"] for b in bars]
    last = c[-1]
    why = []
    ma20, ma50, ma200 = sma(c, 20), sma(c, 50), sma(c, 200)
    if ma50 and ma200:
        if last > ma50 > ma200:
            why.append((2, "Aufwärtstrend: Kurs über der 50- und 200-Tage-Linie"))
        elif last < ma50 < ma200:
            why.append((-2, "Abwärtstrend: Kurs unter der 50- und 200-Tage-Linie"))
        elif last < ma200:
            why.append((-1, "unter der 200-Tage-Linie"))
    elif ma50:
        why.append((1 if last > ma50 else -1, "%s der 50-Tage-Linie" % ("über" if last > ma50 else "unter")))
    hi20, lo20 = max(c[-21:-1]), min(c[-21:-1])
    if last > hi20:
        why.append((2, "neues 20-Tage-Hoch (über %s)" % fmt(hi20)))
    elif last < lo20:
        why.append((-2, "neues 20-Tage-Tief (unter %s)" % fmt(lo20)))
    run = c[-6] / c[-16] - 1
    rng5 = (max(c[-5:]) - min(c[-5:])) / last
    if run > 0.10 and rng5 < 0.05:
        why.append((1, "Bull-Flag: +%.0f %% gelaufen, dann 5 Tage enge Pause" % (run * 100)))
    if ma20 and c[-2] < sma(c[:-1], 20) and last > ma20:
        why.append((1, "zurück über der 20-Tage-Linie"))
    if ma20 and c[-2] > sma(c[:-1], 20) and last < ma20:
        why.append((-1, "unter die 20-Tage-Linie gefallen"))
    v = [b["v"] for b in bars]
    v20 = sma(v[:-1], 20)
    if v20 and v[-1] > 1.5 * v20:
        up = last >= c[-2]
        why.append((1 if up else -1, "Volumen %sx über dem Schnitt an einem %s" % (fmt(v[-1] / v20, 1), "Plus-Tag" if up else "Minus-Tag")))
    r, r_prev = rsi(c), rsi(c[:-1])
    if r is not None:
        if r > 75:
            why.append((-1, "überkauft (RSI %.0f): Rücksetzer wahrscheinlicher" % r))
        elif r_prev is not None and r_prev < 30 and last > c[-2]:
            why.append((1, "dreht aus überverkauft nach oben (RSI %.0f)" % r))
        elif r < 25:
            why.append((-1, "stark fallend, überverkauft (RSI %.0f)" % r))
    if bench and len(c) > 22:
        d0, d1 = bars[-22]["d"], bars[-1]["d"]
        b0, b1 = bench.get(d0), bench.get(d1)
        if b0 and b1:
            rel = (last / c[-22]) / (b1 / b0) - 1
            if rel > 0.03:
                why.append((1, "stärker als der Index: %+.0f %% besser im letzten Monat" % (rel * 100)))
            elif rel < -0.03:
                why.append((-1, "schwächer als der Index: %+.0f %% im letzten Monat" % (rel * 100)))
    a = atr(bars)
    return sum(p for p, _ in why), why, {"rsi": r, "atr": a, "atr_pct": a / last * 100 if a else None,
                                         "ma50": ma50, "ma200": ma200, "close": last}


def backtest(bars, bench, side, threshold, hold=HOLD):
    """Every past day where the score reached the threshold: return `hold` days later."""
    rets = []
    for i in range(200, len(bars) - hold):
        s, _, _ = score(bars[:i + 1], bench)
        if (side == "long" and s >= threshold) or (side == "short" and s <= threshold):
            r = bars[i + hold]["c"] / bars[i]["c"] - 1
            rets.append(r if side == "long" else -r)
    if not rets:
        return None
    wins = sum(1 for r in rets if r > 0)
    return {"side": side, "signals": len(rets), "win_pct": 100.0 * wins / len(rets), "avg_pct": 100.0 * sum(rets) / len(rets),
            "worst_pct": 100.0 * min(rets), "hold": hold}


def plan(close, a, side):
    if not a:
        return None
    risk = 2 * a
    if side == "long":
        return {"entry": close, "stop": close - risk, "target": close + 2 * risk, "risk_pct": risk / close * 100}
    return {"entry": close, "stop": close + risk, "target": close - 2 * risk, "risk_pct": risk / close * 100}


def verdict(s, bt, side_ok_short, risks=()):
    """Score + backtest (+ event risks from the news) -> (label, side)."""
    if s >= LONG_MIN and risks:
        return "Long-Kandidat im Chart, aber Nachrichtenlage riskant (%s): keine Long-Idee" % ", ".join(risks), None
    if s >= LONG_MIN:
        if bt and bt["signals"] >= 8 and bt["win_pct"] >= 55 and bt["avg_pct"] > 0:
            return "LONG-IDEE: Kauf interessant", "long"
        return "Long-Kandidat, aber die Regel war bei dieser Aktie bisher schwach", "long"
    if side_ok_short and s <= SHORT_MAX:
        if bt and bt["signals"] >= 8 and bt["win_pct"] >= 55 and bt["avg_pct"] > 0:
            return "SHORT-IDEE: Put/Short interessant", "short"
        return "Short-Kandidat, aber die Regel war bei dieser Aktie bisher schwach", "short"
    if s >= 2:
        return "beobachten (noch keine klare Idee)", None
    if s <= -2:
        return "eher meiden (%s)" % ("Nachrichtenlage riskant" if risks else "Chart schwach"), None
    return "keine Idee", None


def sg(x, nd=1):
    return ("+" if x >= 0 else "-") + fmt(abs(x), nd)


def fmt(x, nd=2):
    return ("{:,.%df}" % nd).format(x).replace(",", "X").replace(".", ",").replace("X", ".")


def bench_for(sym):
    return "^GDAXI" if sym.upper().endswith(".DE") else "^GSPC"


def analyse(src, sym, short=False, news=True, bench_cache=None):
    sym = sym.strip().upper()
    d = parse_daily(src.daily(sym))
    bars = d["bars"]
    if len(bars) < 60:
        raise IdeaError("%s: only %d daily bars" % (sym, len(bars)))
    bench_cache = bench_cache if bench_cache is not None else {}
    bsym = bench_for(sym)
    if bsym not in bench_cache:
        try:
            bench_cache[bsym] = {b["d"]: b["c"] for b in parse_daily(src.daily(bsym))["bars"]}
        except IdeaError:
            bench_cache[bsym] = None
    bench = bench_cache[bsym]
    cs, why, nums = score(bars, bench)
    nc = None
    if news:
        q, items, nerr = gather_news(src, sym, d["name"])
        nc = news_check(items, q)
        nc["errors"] = nerr
        why = why + nc["reasons"]
    s = cs + (nc["points"] if nc else 0)
    side = "long" if s >= 0 else "short"
    # the 2-year check is on the chart score only (old headlines are not in the data)
    thr = (min(cs, LONG_MIN) if s >= 0 else max(cs, SHORT_MAX))
    bt = backtest(bars, bench, side, thr) if abs(cs) >= 2 and (cs > 0) == (s >= 0) else None
    label, trade_side = verdict(s, bt, short, nc["risks"] if nc else ())
    out = {"symbol": sym, "name": d["name"], "ccy": d["ccy"], "date": bars[-1]["d"], "close": nums["close"],
           "live": bool(bars[-1].get("live")),
           "score": s, "chart_score": cs, "news_points": nc["points"] if nc else None,
           "event_risks": nc["risks"] if nc else [], "news_count": nc["count"] if nc else None, "reasons": [{"points": p, "why": w} for p, w in why], "verdict": label, "side": trade_side,
           "backtest": bt, "rsi": nums["rsi"], "atr_pct": nums["atr_pct"],
           "plan": plan(nums["close"], nums["atr"], trade_side) if trade_side else None, "news": []}
    if nc:
        out["news"] = nc["headlines"]
    return out


def render(i):
    ccy = " " + i["ccy"] if i["ccy"] else ""
    pts = "Punkte %+d" % i["score"]
    if i.get("news_points") is not None:
        pts += " (Chart %+d, News %+d)" % (i["chart_score"], i["news_points"])
    lines = ["%s (%s)  %s%s  [%s%s]  %s" % (i["symbol"], i["name"] or "", fmt(i["close"]), ccy, i["date"],
                                           ", live" if i.get("live") else "", pts),
             "  => %s" % i["verdict"]]
    pos = [r["why"] for r in i["reasons"] if r["points"] > 0]
    neg = [r["why"] for r in i["reasons"] if r["points"] < 0]
    if pos:
        lines.append("  weil:   " + "; ".join(pos))
    if neg:
        lines.append("  aber:   " + "; ".join(neg))
    bt = i["backtest"]
    if bt:
        if bt.get("side") == "short":
            lines.append("  Bisher: %d Mal in 2 Jahren so schwach; %d Tage später stand die Aktie in %s %% der Fälle TIEFER "
                         "(Short im Plus), im Schnitt %s %% für einen Short, schlechtester Fall %s %%." % (
                             bt["signals"], bt["hold"], fmt(bt["win_pct"], 0), sg(bt["avg_pct"]), sg(bt["worst_pct"])))
        else:
            lines.append("  Bisher: %d Mal in 2 Jahren so ein Signal; %d Tage später in %s %% der Fälle im Plus, "
                         "im Schnitt %s %%, schlechtester Fall %s %%." % (
                             bt["signals"], bt["hold"], fmt(bt["win_pct"], 0), sg(bt["avg_pct"]), sg(bt["worst_pct"])))
    elif abs(i.get("chart_score", i["score"])) >= 2:
        lines.append("  Bisher: in 2 Jahren kein vergleichbares Signal bei dieser Aktie.")
    if i.get("event_risks"):
        lines.append("  RISIKO: %s in den letzten 3 Tagen. Solche Nachrichten können Kurslücken von 10 %% und mehr machen."
                     % ", ".join(i["event_risks"]))
    p = i["plan"]
    if p:
        lines.append("  Plan:   Einstieg ~%s, Stop %s (2x ATR, -%s %%), Ziel %s (2R)%s" % (
            fmt(p["entry"]), fmt(p["stop"]), fmt(p["risk_pct"], 1), fmt(p["target"]), ccy))
        lines.append("          Für den Turbo: turbo.py find <ISIN> --leverage 4:6 und Stop auf %s setzen." % fmt(p["stop"]))
    if i.get("news_count") is not None:
        lines.append("  News:   %d Schlagzeilen in 3 Tagen (Yahoo, Google News)%s" % (
            i["news_count"], "" if i["news"] else ", nichts Auffälliges"))
    for n in i["news"]:
        tag = (" [%s]" % ", ".join(n["tags"])) if n.get("tags") else ""
        lines.append("   - %s%s (%s)" % (n["title"][:110], tag, n.get("time") or n.get("date", "")))
    return lines


def symbols_from(a):
    if a.symbols:
        return [s for s in a.symbols.split(",") if s.strip()]
    if a.watchlist:
        with open(a.watchlist, encoding="utf-8") as fh:
            doc = json.load(fh)
        return [h["symbol"] for h in doc.get("hits", [])]
    if a.universe:
        out = []
        with open(a.universe, encoding="utf-8") as fh:
            for line in fh:
                s = line.split("|")[0].strip()
                if s and not s.startswith("#"):
                    out.append(s)
        return out
    raise IdeaError("give symbols (NVDA,SIE.DE), --watchlist FILE or --universe FILE")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Trade ideas with reasons, from fixed chart rules and a 2-year check.")
    ap.add_argument("symbols", nargs="?", help="comma-separated Yahoo tickers, e.g. NVDA,SIE.DE")
    ap.add_argument("--watchlist", help="a scanner watchlist.json")
    ap.add_argument("--universe", help="a symbol list, one SYMBOL|Name a line")
    ap.add_argument("--top", type=int, default=0, help="with a list: show only the N best ideas")
    ap.add_argument("--short", action="store_true", help="also give short ideas (put turbos)")
    ap.add_argument("--no-news", action="store_true")
    ap.add_argument("--offline", metavar="DIR")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        syms = symbols_from(a)
    except (IdeaError, OSError, ValueError) as e:
        print("ideas.py: %s" % e, file=sys.stderr)
        return 1
    src = Source(a.offline)
    many = len(syms) > 6
    res, errs, cache = [], [], {}
    for s in syms:
        try:
            res.append(analyse(src, s, a.short, news=not a.no_news and not many, bench_cache=cache))
        except IdeaError as e:
            errs.append("%s: %s" % (s, e))
    res.sort(key=lambda i: -abs(i["score"]) if a.short else -i["score"])
    if a.top:
        res = [i for i in res if i["side"]][:a.top] or res[:a.top]
        if many and not a.no_news:
            res = [analyse(src, i["symbol"], a.short, news=True, bench_cache=cache) for i in res]
    if a.json:
        print(json.dumps({"ideas": res, "errors": errs}, indent=2, ensure_ascii=False))
        return 0 if res else 1
    if not res:
        print("Keine Daten. " + " ".join(errs))
        return 1
    for i in res:
        print("\n".join(render(i)))
        print()
    if errs:
        print("Nicht geladen: " + "; ".join(errs))
    print("Regeln aus Chartdaten (Yahoo, Tagesschluss), geprüft an den letzten 2 Jahren derselben Aktie, "
          "plus Schlagwörter in den Schlagzeilen der letzten 3 Tage (grob: der Text wird nicht gelesen). "
          "Das ist eine Regel-Auswertung, keine Prognose und keine Anlageberatung. Zahlen, Nachrichten und "
          "Kurslücken können jede Regel brechen. Es wird nichts gekauft.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
