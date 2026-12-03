#!/usr/bin/env python3
"""trader-turbo: knock-out turbos (Turbo-Optionsscheine) on German and US stocks.

Commands
  info ISIN                      the turbo's terms: call/put, strike, knock-out, ratio, bid/ask, underlying
  quote ISIN_OR_TICKER           real-time price of the underlying (Boerse Frankfurt Xetra quote, else L&S)
  position ISIN --qty N --buy P  what the position is worth now, the leverage, the distance to the
                                 knock-out and a table of what it is worth at other underlying prices
  stop ISIN --qty N --buy P (--underlying X | --turbo T | --keep EUR)
                                 a stop in both currencies (underlying and turbo) and what it locks in,
                                 plus the order ticket to type into the broker app
  size ISIN --max-loss EUR --stop-underlying X [--budget EUR]
                                 how many turbos fit a max loss at a stop on the underlying
  odds ISIN_OR_TICKER --level X [--days 1,5,20]
                                 how often the underlying fell to that level within N trading days,
                                 over the last 2 years of daily bars (Yahoo): the knock-out or stop risk
  live ISIN_OR_TICKER            today's real-time track (L&S, from about 7:30 to 23:00), the Xetra
                                 opening range (9:00-9:15) and whether a 5-minute close broke out of it
                                 (up for longs, down for shorts / put turbos)
  trail ISIN --qty N --buy P --stop T
                                 where a stop could move up to now: below today's swing lows, the
                                 opening range, break-even; only ever higher than the stop you have
  replay ISIN --qty N --buy P [--stop T] [--days 3]
                                 the turbo time machine: 10,000 replays of the stock over the next days
                                 from its own 5-minute bars and overnight gaps, with the knock-out, your
                                 stop and the daily financing, in euros of the position
  find ISIN [--side long|short] [--ko 10:20] [--leverage :10] [--broker scalable] [--sort spread]
                                 turbos on a stock from all issuers (onvista finder), real-time bid/ask

Data (free, unofficial, no key):
  Boerse Frankfurt  api.boerse-frankfurt.de  turbo terms + issuer bid/ask, real-time Xetra quote
  Lang & Schwarz    www.ls-tc.de             real-time 1-minute prices, 7:30-23:00, weekdays
  Yahoo Finance     query2.finance.yahoo.com daily history for odds, ISIN -> ticker, 5-min bars
  onvista           api.onvista.de           turbo finder, the issuer's real-time bid/ask for a turbo
Every command takes --offline DIR with saved responses (see tests) and --json.

Turbo value (what the issuer pays, before spread):
  call: (underlying - strike) x ratio      put: (strike - underlying) x ratio
A knock-out ends the turbo at (about) zero the moment the underlying touches the barrier,
intraday, also on a gap. Open-end turbos move strike and barrier up every day to pay the
issuer's financing, so the turbo slowly loses value if the stock stands still.

It never places an order. Education and tooling, not financial advice.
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

UA = "Mozilla/5.0 (compatible; day-trader-skill/2.1; trader-turbo)"
FFM = "https://api.boerse-frankfurt.de/v1/data"
LS = "https://www.ls-tc.de/_rpc/json"
YH = "https://query2.finance.yahoo.com"
OV = "https://api.onvista.de/api/v1"
BROKERS = {"scalable": 8458, "traderepublic": 8260, "trade republic": 8260, "comdirect": 8, "consorsbank": 2,
           "ing": 4, "flatex": 3, "degiro": 243, "smartbroker": 8460, "dkb": 8261, "justtrade": 8689,
           "finanzen": 8459, "1822direkt": 8461, "maxblue": 5, "targobank": 7, "s broker": 6}
EPOCH = datetime.datetime(1970, 1, 1)


class TurboError(Exception):
    pass


# ---------------------------------------------------------------- time (Frankfurt)

def _last_sunday(year, month):
    d = datetime.date(year, month, 28)
    while d.month == month:
        d += datetime.timedelta(days=1)
    d -= datetime.timedelta(days=1)
    return d - datetime.timedelta(days=(d.weekday() + 1) % 7)


def frankfurt_offset(utc):
    y = utc.year
    start = datetime.datetime.combine(_last_sunday(y, 3), datetime.time(1, 0))
    end = datetime.datetime.combine(_last_sunday(y, 10), datetime.time(1, 0))
    return 2 if start <= utc.replace(tzinfo=None) < end else 1


def ny_offset(utc):
    """New York: UTC-4 from the 2nd Sunday of March 2:00 to the 1st Sunday of November 2:00, else UTC-5."""
    y = utc.year
    m = datetime.date(y, 3, 1)
    start = m + datetime.timedelta(days=(6 - m.weekday()) % 7 + 7)
    n = datetime.date(y, 11, 1)
    end = n + datetime.timedelta(days=(6 - n.weekday()) % 7)
    u = utc.replace(tzinfo=None)
    return -4 if datetime.datetime.combine(start, datetime.time(7)) <= u < datetime.datetime.combine(end, datetime.time(6)) else -5


def to_newyork(utc):
    return utc.replace(tzinfo=None) + datetime.timedelta(hours=ny_offset(utc))


def to_frankfurt(utc):
    return utc.replace(tzinfo=None) + datetime.timedelta(hours=frankfurt_offset(utc))


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)


def utc_of_ms(ms):
    return EPOCH + datetime.timedelta(milliseconds=int(ms))


def ls_local(ms):
    """L&S chart stamps are Frankfurt wall-clock time written as if it were UTC."""
    return EPOCH + datetime.timedelta(milliseconds=int(ms))


def ls_utc(ms):
    local = ls_local(ms)
    return local - datetime.timedelta(hours=frankfurt_offset(local))


# ---------------------------------------------------------------- money and numbers

def eur(x, nd=2):
    """1234.5 -> '1.234,50 EUR' (German style)."""
    if x is None:
        return "-"
    s = ("{:,.%df}" % nd).format(abs(x)).replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if x < 0 else "") + s + " EUR"


def money(x, ccy="EUR", nd=2):
    """Like eur() in any currency: '247,10 USD'."""
    return eur(x, nd)[:-3] + ccy if x is not None else "-"


def ul(t, x, nd=2):
    """An underlying level in the turbo's strike currency."""
    return money(x, (t or {}).get("ccy", "EUR"), nd)


def signed(x):
    return ("+" if x >= 0 else "") + eur(x)


def num(x, nd=2):
    return ("{:,.%df}" % nd).format(x).replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x, nd=1):
    return ("+" if x >= 0 else "") + num(x * 100, nd) + " %"


# ---------------------------------------------------------------- fetching

class Source:
    """Live HTTP or a folder of saved responses (file names below)."""

    def __init__(self, offline=None):
        self.offline = offline

    def _file(self, name):
        p = os.path.join(self.offline, name)
        if not os.path.exists(p):
            raise TurboError("offline: %s is missing" % p)
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)

    def get(self, url, name):
        if self.offline:
            return self._file(name)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        for attempt in (1, 2):
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    text = r.read().decode("utf-8", "replace")
                return json.loads(text) if text.strip() else {}
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt == 1:
                    time.sleep(5)
                    continue
                raise TurboError("%s answered HTTP %s" % (urllib.parse.urlsplit(url).netloc, e.code))
            except (urllib.error.URLError, OSError, ValueError) as e:
                raise TurboError("could not reach %s: %s" % (urllib.parse.urlsplit(url).netloc, e))

    # Boerse Frankfurt
    def turbo_master(self, isin):
        return self.get("%s/derivatives_master_data?isin=%s" % (FFM, isin), "ffm-master-%s.json" % isin)

    def xetra_quote(self, isin):
        return self.get("%s/quote_box/single?isin=%s&mic=XETR" % (FFM, isin), "ffm-quote-%s.json" % isin)

    # Lang & Schwarz
    def ls_search(self, q):
        return self.get("%s/.lstc/instrument/search/main?q=%s&localeId=2" % (LS, urllib.parse.quote(q)),
                        "ls-search-%s.json" % q)

    def ls_chart(self, ls_id):
        return self.get("%s/instrument/chart/dataForInstrument?instrumentId=%s" % (LS, ls_id),
                        "ls-chart-%s.json" % ls_id)

    # Yahoo
    def yahoo_search(self, q):
        return self.get("%s/v1/finance/search?q=%s&quotesCount=6&newsCount=0" % (YH, urllib.parse.quote(q)),
                        "yh-search-%s.json" % q)

    def yahoo_intraday(self, sym):
        return self.get("%s/v8/finance/chart/%s?range=1d&interval=5m" % (YH, urllib.parse.quote(sym)),
                        "yh-5m-%s.json" % sym)

    def yahoo_60d(self, sym):
        return self.get("%s/v8/finance/chart/%s?range=60d&interval=5m" % (YH, urllib.parse.quote(sym)),
                        "yh-60d-%s.json" % sym)

    # onvista
    def ov_query(self, isin):
        return self.get("%s/instruments/query?searchValue=%s" % (OV, isin), "ov-query-%s.json" % isin)

    def ov_details(self, isin):
        return self.get("%s/derivatives/ISIN:%s/snapshot" % (OV, isin), "ov-details-%s.json" % isin)

    def ov_derivative(self, isin):
        return self.get("%s/instruments/DERIVATIVE/ISIN:%s/snapshot" % (OV, isin), "ov-deriv-%s.json" % isin)

    def ov_finder(self, entity, query, page_size, tag):
        q = urllib.parse.quote(query)
        return self.get("%s/derivatives/finder/configuration_query?application=WEBSITE&device=DESKTOP"
                        "&entityTypeUnderlying=STOCK&entityValueUnderlying=%s&page=0&perPage=%d&queryParameters=%s"
                        % (OV, entity, page_size, q), "ov-finder-%s.json" % tag)

    def fx(self, ccy):
        """EUR/ccy now (how many ccy one euro buys), Yahoo."""
        d = self.get("%s/v8/finance/chart/EUR%s=X?range=1d&interval=5m" % (YH, ccy), "yh-fx-%s.json" % ccy)
        r = ((d.get("chart") or {}).get("result") or [None])[0] or {}
        v = (r.get("meta") or {}).get("regularMarketPrice")
        if not v:
            raise TurboError("no EUR/%s rate from Yahoo" % ccy)
        return float(v)

    def yahoo_daily(self, sym):
        return self.get("%s/v8/finance/chart/%s?range=2y&interval=1d" % (YH, urllib.parse.quote(sym)),
                        "yh-daily-%s.json" % sym)


def is_isin(s):
    return len(s) == 12 and s[:2].isalpha() and s[2:].isalnum()


# ---------------------------------------------------------------- the turbo

def _v(x):
    if isinstance(x, dict):
        return x.get("value", x.get("originalValue"))
    return x


def parse_turbo(m, isin):
    if not m or not m.get("isin"):
        raise TurboError("Boerse Frankfurt has no derivative with ISIN %s" % isin)
    u = (m.get("underlyings") or [{}])[0] or {}
    kind = str(m.get("participationTypeName") or "").lower()
    side = "put" if "put" in kind else "call"
    name = _v(m.get("name")) or ""
    t = {
        "isin": m["isin"], "wkn": m.get("wkn"), "name": name if isinstance(name, str) else str(name),
        "issuer": (m.get("issuer") or {}).get("originalValue") if isinstance(m.get("issuer"), dict) else m.get("issuer"),
        "type": (m.get("productType") or ""), "side": side,
        "ratio": float(m.get("ratio") or 0),
        "strike": _v(u.get("strikeValue")), "barrier": _v(u.get("knockOutBarrierValue")),
        "bid": _v(m.get("figureQuoteBid")), "ask": _v(m.get("figureQuoteAsk")),
        "quote_time": m.get("figureQuoteTime"),
        "underlying_isin": u.get("underlyingIsin"), "underlying_name": u.get("underlyingName"),
        "underlying_price": float(u["underlyingPrice"]) if u.get("underlyingPrice") else None,
        "underlying_time": u.get("underlyingPriceTime"),
        "open_end": "open" in str(m.get("productType") or "").lower() or "unlimited" in str(name).lower(),
        "trading": "%s-%s" % (str(m.get("tradingStartTime") or "")[:5], str(m.get("tradingEndTime") or "")[:5]),
    }
    if not t["ratio"] or t["strike"] is None or t["barrier"] is None:
        raise TurboError("%s is not a knock-out turbo with a strike, a barrier and a ratio" % isin)
    t["strike"], t["barrier"] = float(t["strike"]), float(t["barrier"])
    sv = u.get("strikeValue")
    t["ccy"] = (sv.get("unitCode") if isinstance(sv, dict) else None) or "EUR"
    t["quanto"] = bool(m.get("quanto"))
    if t["ccy"] != "EUR":
        t["underlying_price"] = None      # Boerse Frankfurt gives it in EUR; the strike is not
    return t


def parse_turbo_onvista(d, isin):
    """Terms from onvista when Boerse Frankfurt does not list the product."""
    det, fig = d.get("derivativesDetails") or {}, d.get("derivativesFigure") or {}
    und = ((d.get("derivativesUnderlyingList") or {}).get("list") or [{}])[0] or {}
    s = fig.get("priceUnderlying")
    if not det or s is None or fig.get("differenceStrike") is None or fig.get("differenceKnockout") is None:
        raise TurboError("neither Boerse Frankfurt nor onvista has the terms of %s" % isin)
    put = det.get("codeExerciseRight") == "P"
    sign = 1 if put else -1
    sub_name = str(det.get("nameSubcategory") or "")
    return {
        "isin": isin, "wkn": (d.get("keywords") or {}).get("wkn"), "name": det.get("shortName") or "",
        "issuer": (d.get("derivativesIssuer") or {}).get("name"), "type": sub_name or "Knock-Out",
        "side": "put" if put else "call", "ratio": float(und.get("coverRatio") or 0),
        "strike": round(s + sign * fig["differenceStrike"], 4), "barrier": round(s + sign * fig["differenceKnockout"], 4),
        "bid": (d.get("bid") or {}).get("last"), "ask": (d.get("ask") or {}).get("last"),
        "quote_time": (d.get("bid") or {}).get("datetimeLast"),
        "underlying_isin": (und.get("instrument") or {}).get("isin") or (d.get("finderUnderlying") or {}).get("isin"),
        "underlying_name": und.get("shortName") or (d.get("finderUnderlying") or {}).get("name"),
        "underlying_price": s, "underlying_time": fig.get("datetimePriceUnderlying"),
        "open_end": bool(det.get("openEnded")), "trading": "issuer hours",
        "stop_loss_type": "Stop Loss" in sub_name and "ohne" not in sub_name.lower(),
        "source": "onvista", "ccy": fig.get("isoCurrencyUnderlying") or "EUR", "quanto": False,
    }


def get_turbo(src, isin):
    """Terms from Boerse Frankfurt, else from onvista."""
    try:
        t = parse_turbo(src.turbo_master(isin), isin)
        t["source"] = "Boerse Frankfurt"
    except TurboError:
        t = parse_turbo_onvista(src.ov_details(isin), isin)
    t.setdefault("ccy", "EUR")
    t["fx"] = 1.0
    if t["ccy"] != "EUR":
        t["fx"] = src.fx(t["ccy"])        # also a quanto turbo's EUR price of the stock needs it
    return t


def fx_turbo(t):
    """ccy per EUR used to turn a turbo's value into EUR: 1 for EUR and quanto turbos."""
    return 1.0 if t.get("quanto") or t.get("ccy", "EUR") == "EUR" else t.get("fx", 1.0)


def und_price(t, lp):
    """The live underlying (EUR, L&S/Xetra) in the turbo's strike currency."""
    return lp["price"] * t.get("fx", 1.0) if t.get("ccy", "EUR") != "EUR" else lp["price"]


def turbo_value(t, s):
    """The turbo's value at underlying price s (zero at or past the barrier)."""
    if t["side"] == "call":
        if s <= t["barrier"]:
            return 0.0
        return max(0.0, (s - t["strike"]) * t["ratio"] / fx_turbo(t))
    if s >= t["barrier"]:
        return 0.0
    return max(0.0, (t["strike"] - s) * t["ratio"] / fx_turbo(t))


def underlying_at(t, v):
    """The underlying price at which the turbo is worth v."""
    v = v * fx_turbo(t)
    return t["strike"] + v / t["ratio"] if t["side"] == "call" else t["strike"] - v / t["ratio"]


def leverage(t, s):
    v = turbo_value(t, s)
    return s * t["ratio"] / fx_turbo(t) / v if v > 0 else float("inf")


def ko_distance(t, s):
    return (t["barrier"] / s - 1) if t["side"] == "call" else (t["barrier"] / s - 1)


# ---------------------------------------------------------------- real-time underlying

def turbo_quote(src, isin):
    """The issuer's real-time bid/ask for a turbo (onvista, quality RLT), freshest venue first."""
    try:
        d = src.ov_derivative(isin) or {}
    except TurboError:
        return None
    best = None
    for q in ((d.get("quoteList") or {}).get("list") or []):
        if q.get("bid") is None or q.get("codeQualityPriceBidAsk") != "RLT":
            continue
        t = q.get("datetimeBid") or ""
        if best is None or t > best["time"]:
            best = {"bid": q["bid"], "ask": q.get("ask"), "time": t, "venue": (q.get("market") or {}).get("name")}
    return best


def ls_id_for(src, isin):
    res = src.ls_search(isin) or []
    for r in res:
        if r.get("isin") == isin:
            return r.get("instrumentId") or r.get("id")
    return None


def live_price(src, isin, now_utc=None):
    """Best real-time price for an underlying ISIN: Xetra while it trades, else L&S."""
    now_utc = now_utc or utc_now()
    out = {"isin": isin}
    try:
        q = src.xetra_quote(isin) or {}
    except TurboError:
        q = {}
    if q.get("lastPrice"):
        out["xetra"] = {"last": q.get("lastPrice"), "bid": q.get("bidLimit"), "ask": q.get("askLimit"),
                        "time": q.get("timestampLastPrice"), "status": q.get("tradingStatus"),
                        "change_pct": q.get("changeToPrevDayInPercent")}
        try:
            ts = datetime.datetime.strptime(str(q.get("timestampLastPrice"))[:19], "%Y-%m-%dT%H:%M:%S")
            out["xetra"]["delay_min"] = max(0, int((now_utc - ts).total_seconds() // 60))
        except ValueError:
            pass
    lsid = None
    try:
        lsid = ls_id_for(src, isin)
    except TurboError:
        pass
    if lsid:
        try:
            ch = src.ls_chart(lsid)
            pts = ((ch.get("series") or {}).get("intraday") or {}).get("data") or []
            if pts:
                out["ls"] = {"id": lsid, "last": pts[-1][1], "time": ls_utc(pts[-1][0]).strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "points": pts}
                for pl in (ch.get("info") or {}).get("plotlines") or []:
                    if pl.get("id") == "previousDay":
                        out["ls"]["prev"] = pl.get("value")
        except TurboError:
            pass
    # L&S is real time; Boerse Frankfurt's public Xetra quote runs about 15 minutes late
    if "ls" in out:
        k = "ls"
    elif "xetra" in out:
        k = "xetra"
    else:
        raise TurboError("no price for %s (Boerse Frankfurt and L&S both failed)" % isin)
    out["price"], out["time"] = out[k]["last"], out[k]["time"]
    out["source"] = "Lang & Schwarz, real time" if k == "ls" else (
        "Xetra via Boerse Frankfurt, about %s min late" % out["xetra"].get("delay_min", "?"))
    return out


def resolve_underlying(src, arg):
    """ISIN of a turbo, ISIN of a stock, or a Yahoo ticker -> (stock ISIN, turbo or None)."""
    arg = arg.strip().upper()
    if is_isin(arg):
        try:
            t = get_turbo(src, arg)
            return t["underlying_isin"], t
        except TurboError:
            return arg, None
    res = (src.yahoo_search(arg) or {}).get("quotes") or []
    raise TurboError("give the ISIN (e.g. DE000ENER6Y0), not the ticker %s: the real-time sources look up by ISIN" % arg) if not res else TurboError("give the ISIN of %s, not its ticker" % arg)


def yahoo_symbol_for(src, isin, home=False):
    """Yahoo ticker for an ISIN: the Xetra one (.DE) by default, the home listing with home=True."""
    res = (src.yahoo_search(isin) or {}).get("quotes") or []
    pref = [q for q in res if ("." not in str(q.get("symbol", ""))) == home] if home else \
        [q for q in res if str(q.get("symbol", "")).endswith(".DE")]
    pick = (pref or res or [None])[0]
    if not pick:
        raise TurboError("Yahoo knows no ticker for %s" % isin)
    return pick["symbol"]


# ---------------------------------------------------------------- commands

def cmd_info(src, a):
    t = get_turbo(src, a.isin.upper())
    s = t["underlying_price"]
    if s is None and t["ccy"] != "EUR":
        try:
            s = und_price(t, live_price(src, t["underlying_isin"]))
            t["underlying_time"] = "now, real time x EUR/%s %s" % (t["ccy"], num(t["fx"], 4))
        except TurboError:
            s = None
    lines = ["%s  %s (%s)" % (t["isin"], t["name"], t["wkn"] or ""),
             "  %s %s, issuer %s" % (t["type"], t["side"].upper(), t["issuer"] or "?"),
             "  Strike %s, knock-out %s, ratio %s  ->  value = (%s - %s) x %s" % (
                 num(t["strike"], 4), num(t["barrier"], 4), num(t["ratio"], 4),
                 "underlying" if t["side"] == "call" else "strike", "strike" if t["side"] == "call" else "underlying",
                 num(t["ratio"], 4)),
             "  Underlying %s (%s)%s" % (t["underlying_name"], t["underlying_isin"],
                                        (", last %s at %s" % (ul(t, s), t["underlying_time"])) if s else ""),
             "  Issuer quote: bid %s / ask %s (%s)" % (eur(t["bid"], 3) if t["bid"] else "-", eur(t["ask"], 3) if t["ask"] else "-",
                                                     t["quote_time"] or "time unknown"),
             "  Trading hours %s" % t["trading"]]
    if s:
        lines.append("  At %s: worth %s, leverage %s, knock-out %s away" % (
            ul(t, s), eur(turbo_value(t, s), 3), num(leverage(t, s), 1), pct(ko_distance(t, s))))
    if t["open_end"]:
        lines.append("  Open end: strike and knock-out move a little every day (the issuer's financing).")
    if t.get("stop_loss_type"):
        lines.append("  Mini future / stop-loss turbo: at the barrier it is sold and pays a rest value (often near")
        lines.append("  (barrier - strike) x ratio, can be less, even zero on a gap); this tool counts it as zero.")
    if t["ccy"] != "EUR":
        lines.append("  Strike and knock-out are in %s: the turbo trades in EUR at %s, so the EUR/%s rate moves it too." % (
            t["ccy"], "a fixed rate (quanto)" if t.get("quanto") else "the day's rate", t["ccy"]))
    lines.append("  Terms from %s." % t.get("source", "Boerse Frankfurt"))
    return t, lines


def _position(src, a):
    t = get_turbo(src, a.isin.upper())
    lp = live_price(src, t["underlying_isin"])
    s = float(a.underlying) if getattr(a, "underlying_now", None) else und_price(t, lp)
    return t, lp, s


def table_levels(t, s, buy, qty, extra=()):
    lv = set([round(s, 2), round(t["barrier"], 2)])
    for p in (-0.10, -0.05, -0.03, -0.02, -0.01, 0.01, 0.02, 0.05):
        lv.add(round(s * (1 + p), 2))
    if buy:
        lv.add(round(underlying_at(t, buy), 2))
    for x in extra:
        lv.add(round(x, 2))
    rows = []
    for u in sorted(lv, reverse=(t["side"] == "call")):
        v = turbo_value(t, u)
        rows.append({"underlying": u, "turbo": round(v, 4), "value": round(v * qty, 2),
                     "pnl": round((v - buy) * qty, 2) if buy is not None else None,
                     "note": "knock-out" if abs(u - round(t["barrier"], 2)) < 0.005 else
                             ("now" if abs(u - round(s, 2)) < 0.005 else
                              ("break-even" if buy and abs(u - round(underlying_at(t, buy), 2)) < 0.005 else ""))})
    return rows


def cmd_position(src, a):
    t, lp, s = _position(src, a)
    qty, buy = int(a.qty), float(a.buy)
    v = turbo_value(t, s)
    lines = ["%s %s x %s, bought at %s (%s)" % (t["name"] or t["isin"], num(qty, 0), t["isin"], eur(buy, 3), eur(qty * buy)),
             "Underlying %s %s (%s, %s)" % (t["underlying_name"], ul(t, s), lp["source"], lp["time"]),
             "  Turbo now (model)   %s  ->  position %s, %s (%s)" % (
                 eur(v, 3), eur(v * qty), signed((v - buy) * qty), pct(v / buy - 1)),
             ]
    rq = turbo_quote(src, t["isin"])
    if rq:
        lines.append("  Real-time quote     bid %s / ask %s (%s, %s): a sale gets the bid, %s" % (
            eur(rq["bid"], 3), eur(rq["ask"], 3), rq["venue"], rq["time"][11:19] + " UTC",
            signed((rq["bid"] - buy) * qty)))
    elif t["bid"]:
        lines.append("  Issuer bid          %s (%s): what a sale would get, about" % (eur(t["bid"], 3), t["quote_time"]))
    lines += ["  Leverage            %s: 1 %s in %s moves the position by %s" % (
                  num(leverage(t, s), 1), t["ccy"], t["underlying_name"], eur(t["ratio"] * qty / fx_turbo(t))),
              "  Knock-out           %s, %s away: there the whole %s is gone" % (
                  ul(t, t["barrier"]), pct(ko_distance(t, s)), eur(v * qty)),
              "", "  %-12s %-10s %-14s %s" % ("Underlying", "Turbo", "Position", "Profit/loss")]
    rows = table_levels(t, s, buy, qty)
    for r in rows:
        lines.append("  %-12s %-10s %-14s %-14s %s" % (num(r["underlying"]), num(r["turbo"], 3), eur(r["value"]),
                                                       signed(r["pnl"]), r["note"]))
    return {"turbo": t, "underlying": s, "source": lp["source"], "time": lp["time"], "qty": qty, "buy": buy,
            "value": round(v * qty, 2), "pnl": round((v - buy) * qty, 2), "leverage": leverage(t, s),
            "ko_distance": ko_distance(t, s), "table": rows}, lines


def ticket(t, qty, stop_turbo):
    return ["Order ticket (type it into the app yourself; nothing is sent):",
            "  Wertpapier   %s (%s)" % (t["isin"], t["wkn"] or ""),
            "  Richtung     Verkauf",
            "  Ordertyp     Stop-Loss (Stop-Market)",
            "  Stueck       %s" % num(qty, 0),
            "  Stop-Kurs    %s  (on the TURBO's bid, not the stock)" % eur(stop_turbo, 2),
            "  Gueltig bis  a date, not 'today only', if it must hold overnight",
            "  A stop becomes a market sell when the bid touches it: in a fast market or on a gap it fills lower,",
            "  and at the knock-out it pays (about) nothing."]


def cmd_stop(src, a):
    t, lp, s = _position(src, a)
    qty, buy = int(a.qty), float(a.buy)
    if a.turbo is not None:
        st = float(a.turbo)
    elif a.underlying is not None:
        st = turbo_value(t, float(a.underlying))
    elif a.keep is not None:
        st = math.ceil((buy + float(a.keep) / qty) * 100 - 1e-9) / 100.0   # up: keep at least that much
    else:
        raise TurboError("give --underlying X, --turbo T or --keep EUR")
    if a.keep is None:
        st = math.floor(st * 100 + 1e-9) / 100.0      # whole cents, down: never above the level asked
    u = underlying_at(t, st)
    now_v = turbo_value(t, s)
    if (t["side"] == "call" and u >= s) or (t["side"] == "put" and u <= s):
        raise TurboError("that stop (%s on %s) is not below the current price %s: it would fire at once"
                         % (ul(t, u), t["underlying_name"], ul(t, s)))
    if (t["side"] == "call" and u <= t["barrier"]) or (t["side"] == "put" and u >= t["barrier"]):
        raise TurboError("that stop is at or past the knock-out %s: it protects nothing" % ul(t, t["barrier"]))
    lines = ["Stop for %s x %s (bought at %s), %s now %s (%s)" % (num(qty, 0), t["isin"], eur(buy, 3),
                                                                 t["underlying_name"], ul(t, s), lp["source"]),
             "  Stop on the turbo   %s  =  %s at about %s (%s from now)" % (eur(st), t["underlying_name"], ul(t, u), pct(u / s - 1)),
             "  Locks in            %s (now %s)" % (signed((st - buy) * qty), signed((now_v - buy) * qty)),
             "  Gives back at most  %s of today's paper profit, before slippage" % eur((now_v - st) * qty),
             ""] + ticket(t, qty, st)
    return {"turbo": t, "underlying": s, "stop_turbo": st, "stop_underlying": round(u, 2),
            "locked_pnl": round((st - buy) * qty, 2), "now_pnl": round((now_v - buy) * qty, 2)}, lines


def cmd_size(src, a):
    t, lp, s = _position(src, a)
    entry = float(a.entry) if a.entry else (t["ask"] or turbo_value(t, s))
    stop_u = float(a.stop_underlying)
    st = turbo_value(t, stop_u)
    risk = entry - st
    if risk <= 0:
        raise TurboError("the stop %s is not below the entry (turbo %s): no risk to size" % (ul(t, stop_u), eur(entry, 3)))
    by_loss = int(float(a.max_loss) // risk)
    lim = [("max loss", by_loss, "%s / %s risk a turbo" % (eur(float(a.max_loss)), eur(risk, 3)))]
    if a.budget:
        lim.append(("budget", int(float(a.budget) // entry), "%s / %s" % (eur(float(a.budget)), eur(entry, 3))))
    qty = min(x[1] for x in lim)
    lines = ["Sizing %s at %s (turbo), stop where %s is %s (turbo %s)" % (t["isin"], eur(entry, 3), t["underlying_name"], ul(t, stop_u), eur(st, 3))]
    for n, q, how in lim:
        lines.append("  %-9s %-46s %s turbos%s" % (n, how, num(q, 0), "  <- binds" if q == qty and len(lim) > 1 else ""))
    lines += ["  Size: %s turbos = %s. Loss at the stop: %s." % (num(qty, 0), eur(qty * entry), eur(qty * risk)),
              "  Loss at the knock-out (%s, %s away) or on a gap through it: the whole %s." % (
                  ul(t, t["barrier"]), pct(ko_distance(t, s)), eur(qty * entry)),
              "  Same stop on the stock itself would need %s shares for the same loss." % num(
                  int(float(a.max_loss) // max(abs(s - stop_u), 0.01)), 0)]
    return {"turbo": t, "qty": qty, "entry": entry, "stop_turbo": st, "loss_at_stop": round(qty * risk, 2),
            "cost": round(qty * entry, 2)}, lines


def touch_odds(daily, s0, level, days, side):
    """Share of past start days on which the low (call) / high (put) reached level/s0 within `days`."""
    rel = level / s0 - 1
    closes, lows, highs = daily["close"], daily["low"], daily["high"]
    out = {}
    for n in days:
        hits = tot = 0
        for i in range(len(closes) - n):
            c = closes[i]
            if not c:
                continue
            seg = [x for x in (lows if side == "call" else highs)[i + 1:i + 1 + n] if x]
            if len(seg) < n:
                continue
            tot += 1
            ext = min(seg) if side == "call" else max(seg)
            if (side == "call" and ext / c - 1 <= rel) or (side == "put" and ext / c - 1 >= rel):
                hits += 1
        out[n] = (hits, tot)
    return out


def parse_daily(ch):
    r = ((ch.get("chart") or {}).get("result") or [None])[0]
    if not r:
        raise TurboError("Yahoo returned no daily bars")
    q = r["indicators"]["quote"][0]
    return {"symbol": r["meta"].get("symbol"), "close": q["close"], "low": q["low"], "high": q["high"],
            "first": utc_of_ms(r["timestamp"][0] * 1000).date().isoformat(),
            "last": utc_of_ms(r["timestamp"][-1] * 1000).date().isoformat()}


def cmd_odds(src, a):
    isin, t = resolve_underlying(src, a.what)
    lp = live_price(src, isin)
    s0 = und_price(t, lp) if t else lp["price"]
    cur = t["ccy"] if t else "EUR"
    side = t["side"] if t else ("put" if float(a.level) > s0 else "call")
    level = float(a.level) if a.level else t["barrier"]
    sym = yahoo_symbol_for(src, isin, home=(cur != "EUR"))
    d = parse_daily(src.yahoo_daily(sym))
    days = [int(x) for x in str(a.days).split(",") if x.strip()]
    res = touch_odds(d, s0, level, days, side)
    lines = ["How often %s %s %s (%s from %s now) within N trading days, %s to %s (%s daily bars, Yahoo):" % (
        sym, "fell to" if side == "call" else "rose to", money(level, cur), pct(level / s0 - 1), money(s0, cur), d["first"], d["last"],
        len(d["close"]))]
    for n in days:
        h, tot = res[n]
        lines.append("  %3d day%s  %5.1f %%  (%d of %d start days)" % (n, " " if n == 1 else "s", 100.0 * h / tot if tot else 0, h, tot))
    lines += ["Counts every intraday low on %s, gaps included." % ("Xetra" if cur == "EUR" else "the home exchange") + " The past two years, not a forecast:",
              "earnings, news and market crashes can do what these days never did."]
    return {"symbol": sym, "level": level, "from": s0, "side": side,
            "odds": {n: {"hits": res[n][0], "days": res[n][1]} for n in days}}, lines


def five_minute_closes(points):
    """L&S 1-minute (ms, price) points -> {HH:MM of the 5-min bar start (Frankfurt): [open, high, low, close]}."""
    bars = {}
    for ms, p in points:
        f = ls_local(ms)
        k = f.replace(minute=f.minute - f.minute % 5, second=0)
        key = k.strftime("%H:%M")
        if key not in bars:
            bars[key] = [p, p, p, p]
        else:
            b = bars[key]
            b[1], b[2], b[3] = max(b[1], p), min(b[2], p), p
    return bars


def xetra_orb(src, isin):
    """(high, low) of the 9:00-9:15 Xetra bars today, from Yahoo; None if not there yet."""
    try:
        r = ((src.yahoo_intraday(yahoo_symbol_for(src, isin)).get("chart") or {}).get("result") or [None])[0]
    except TurboError:
        return None
    if not r or not r.get("timestamp"):
        return None
    q = r["indicators"]["quote"][0]
    today = to_frankfurt(utc_of_ms(r["timestamp"][-1] * 1000)).date()
    hs, ls_ = [], []
    for i, ts in enumerate(r["timestamp"]):
        f = to_frankfurt(utc_of_ms(ts * 1000))
        if f.date() == today and datetime.time(9, 0) <= f.time() < datetime.time(9, 15) and q["high"][i]:
            hs.append(q["high"][i]); ls_.append(q["low"][i])
    return (max(hs), min(ls_)) if len(hs) == 3 else None


def cmd_live(src, a):
    isin, t = resolve_underlying(src, a.what)
    lp = live_price(src, isin)
    pts = (lp.get("ls") or {}).get("points") or []
    lines = ["%s real-time: %s (%s, %s UTC)" % (isin, eur(lp["price"]), lp["source"], lp["time"])]
    x = lp.get("xetra")
    if x:
        lines.append("  Xetra (Boerse Frankfurt, about %s min late): last %s, bid %s / ask %s, %s vs yesterday" % (
            x.get("delay_min", "?"), eur(x["last"]), eur(x["bid"]), eur(x["ask"]), pct((x.get("change_pct") or 0) / 100.0, 2)))
    if pts:
        first = ls_local(pts[0][0]).strftime("%H:%M")
        hi, lo = max(p for _, p in pts), min(p for _, p in pts)
        prev = lp["ls"].get("prev")
        lines.append("  L&S today since %s: high %s, low %s%s" % (first, eur(hi), eur(lo),
                                                                 (", yesterday's close %s" % eur(prev)) if prev else ""))
        bars = five_minute_closes(pts)
        orb, how = xetra_orb(src, isin), "Xetra 5-minute bars (Yahoo)"
        if not orb:
            got = [bars[k] for k in ("09:00", "09:05", "09:10") if k in bars]
            if len(got) == 3:
                orb, how = (max(b[1] for b in got), min(b[2] for b in got)), "L&S 1-minute prices, Xetra may differ"
        if orb:
            oh, ol = orb
            lines.append("  Xetra opening range 9:00-9:15 (%s): high %s, low %s, mid %s" % (
                how, eur(oh), eur(ol), eur((oh + ol) / 2)))
            now_f = ls_local(pts[-1][0]).strftime("%H:%M")
            up = down = None
            for k in sorted(bars):
                if k < "09:15":
                    continue
                end = (datetime.datetime.strptime(k, "%H:%M") + datetime.timedelta(minutes=5)).strftime("%H:%M")
                if end > now_f:
                    break                       # this bar is not closed yet
                if up is None and bars[k][3] > oh:
                    up = (end, bars[k][3])
                if down is None and bars[k][3] < ol:
                    down = (end, bars[k][3])
            if up:
                lines.append("  BREAKOUT (long, call turbos): the 5-minute bar to %s closed at %s (L&S), above the range high." % (up[0], eur(up[1])))
            if down:
                lines.append("  BREAKDOWN (short, put turbos): the 5-minute bar to %s closed at %s (L&S), below the range low." % (down[0], eur(down[1])))
            if not up and not down:
                lines.append("  No 5-minute close outside the range yet (above %s or below %s)." % (eur(oh), eur(ol)))
        else:
            lines.append("  Xetra opening range: not complete yet (9:00-9:15).")
    lines.append("L&S and Boerse Frankfurt prices are free and unofficial: the broker's own quote is the one that fills.")
    return {"isin": isin, "price": lp["price"], "source": lp["source"], "time": lp["time"]}, lines


# ---------------------------------------------------------------- trail: where the stop could move up to

def swing_points(bars, k=2, low=True):
    """Indexes of swing lows (or highs): lower (higher) than the k bars on each side."""
    out = []
    for i in range(k, len(bars) - k):
        v = bars[i][3] if low else bars[i][2]
        side = [bars[j][3] if low else bars[j][2] for j in range(i - k, i + k + 1) if j != i]
        if (low and v < min(side)) or (not low and v > max(side)):
            out.append(i)
    return out


def today_bars(lp):
    """Closed 5-minute bars today from L&S real-time prices: [(HH:MM, o, h, l, c)], oldest first."""
    pts = (lp.get("ls") or {}).get("points") or []
    if not pts:
        return []
    bars = five_minute_closes(pts)
    last = ls_local(pts[-1][0])
    cut = (last - datetime.timedelta(minutes=last.minute % 5)).strftime("%H:%M")
    return [(k,) + tuple(bars[k]) for k in sorted(bars) if k < cut]


def cmd_trail(src, a):
    t = get_turbo(src, a.isin.upper())
    call = t["side"] == "call"
    lp = live_price(src, t["underlying_isin"])
    s = und_price(t, lp)
    qty, buy, cur = int(a.qty), float(a.buy), float(a.stop)
    u_cur = underlying_at(t, cur)
    k = s / lp["price"]
    bars = [(b[0],) + tuple(x * k for x in b[1:]) for b in today_bars(lp)]
    if len(bars) < 5:
        raise TurboError("not enough real-time bars today to find swing points yet")
    rng = sum(b[2] - b[3] for b in bars) / len(bars)
    buf = round(max(0.001 * s, 0.25 * rng), 2)
    cands = []
    for i in reversed(swing_points(bars, low=call)):
        lvl = (bars[i][3] - buf) if call else (bars[i][2] + buf)
        cands.append((lvl, "swing %s at %s, %s %s" % ("low" if call else "high", bars[i][0], "minus" if call else "plus", ul(t, buf))))
        if len([c for c in cands if c[1].startswith("swing")]) >= 3:
            break
    orb = xetra_orb(src, t["underlying_isin"]) if t["ccy"] == "EUR" else None
    if orb:
        oh, ol = orb
        for lvl, what in ((oh - buf, "opening-range high"), ((oh + ol) / 2, "opening-range middle"), (ol - buf, "opening-range low")) if call else \
                ((ol + buf, "opening-range low"), ((oh + ol) / 2, "opening-range middle"), (oh + buf, "opening-range high")):
            cands.append((lvl, what))
    cands.append((underlying_at(t, buy + 0.01), "break-even (+1 cent a turbo)"))
    rows, seen = [], set()
    try:
        daily = parse_daily(src.yahoo_daily(yahoo_symbol_for(src, t["underlying_isin"], home=t["ccy"] != "EUR")))
    except TurboError:
        daily = None
    for lvl, what in sorted(cands, key=lambda c: -c[0] if call else c[0]):
        if (call and not (u_cur < lvl < s)) or (not call and not (s < lvl < u_cur)):
            continue
        tv = math.floor(turbo_value(t, lvl) * 100 + 1e-9) / 100.0
        if tv in seen or tv <= cur:
            continue
        seen.add(tv)
        odds = None
        if daily:
            h, n = touch_odds(daily, s, lvl, [1], t["side"])[1]
            odds = 100.0 * h / n if n else None
        rows.append({"underlying": round(lvl, 2), "turbo": tv, "locked": round((tv - buy) * qty, 2),
                     "distance": lvl / s - 1, "touched_next_day_pct": odds, "why": what})
    lines = ["Trailing the stop on %s x %s: %s now %s (%s); your stop %s = %s at %s, locks %s" % (
        num(qty, 0), t["isin"], t["underlying_name"], ul(t, s), lp["source"], eur(cur), t["underlying_name"],
        ul(t, u_cur), signed((cur - buy) * qty))]
    if not rows:
        lines.append("  No level from today's chart sits between your stop and the price: leave the stop where it is.")
    else:
        lines.append("  %-10s %-8s %-15s %-9s %-10s %s" % ("Stock", "Turbo", "Locks in", "Away", "Next day*", "Why"))
        for r in rows:
            lines.append("  %-10s %-8s %-15s %-9s %-10s %s" % (
                num(r["underlying"]), num(r["turbo"]), signed(r["locked"]), pct(r["distance"]),
                ("%.0f %%" % r["touched_next_day_pct"]) if r["touched_next_day_pct"] is not None else "-", r["why"]))
        lines += ["  * how often the stock touched that level by the next close, last 2 years (higher = more likely hit).",
                  "  A stop only ever moves toward the price, never away. Pick a level, then:",
                  "  turbo.py stop %s --qty %d --buy %s --turbo <Turbo>   for the ticket." % (t["isin"], qty, buy)]
    return {"turbo": t, "underlying": s, "current_stop": cur, "candidates": rows}, lines


# ---------------------------------------------------------------- replay: the turbo time machine

SLOTS = 102          # Xetra 9:00-17:30 in 5-minute bars


NY_SLOTS = 78       # NYSE/Nasdaq 9:30-16:00 in 5-minute bars


def xetra_sessions(chart, us=False):
    """Yahoo 5-min chart -> {date: [(o,h,l,c) x 102]} for full Xetra sessions, Frankfurt time
    (us=True: x 78 for full New York sessions, 9:30-16:00 New York time)."""
    n_slots, local, first = (NY_SLOTS, to_newyork, 570) if us else (SLOTS, to_frankfurt, 540)
    r = ((chart.get("chart") or {}).get("result") or [None])[0]
    if not r:
        raise TurboError("Yahoo returned no 5-minute bars")
    q = r["indicators"]["quote"][0]
    days = {}
    for i, ts in enumerate(r.get("timestamp") or []):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c) or ts % 300:
            continue
        f = local(utc_of_ms(ts * 1000))
        slot = (f.hour * 60 + f.minute - first) // 5
        if 0 <= slot < n_slots:
            days.setdefault(f.date().isoformat(), {})[slot] = (o, h, l, c)
    return {d: [b[i] for i in range(n_slots)] for d, b in days.items() if len(b) == n_slots}


def build_pools(sessions, daily):
    """Per slot: bar ratios to the previous close (slot 0: to its own open). Plus overnight gaps."""
    pool = [[] for _ in range(len(next(iter(sessions.values()))) if sessions else SLOTS)]
    for d in sorted(sessions):
        bars = sessions[d]
        for i, (o, h, l, c) in enumerate(bars):
            ref = o if i == 0 else bars[i - 1][3]
            pool[i].append((o / ref, h / ref, l / ref, c / ref))
    gaps = []
    if daily:
        r = ((daily.get("chart") or {}).get("result") or [None])[0]
        if r:
            q = r["indicators"]["quote"][0]
            for i in range(1, len(q["open"])):
                if q["open"][i] and q["close"][i - 1]:
                    gaps.append(q["open"][i] / q["close"][i - 1])
    if not gaps:
        days = sorted(sessions)
        gaps = [sessions[days[i]][0][0] / sessions[days[i - 1]][-1][3] for i in range(1, len(days))]
    return pool, gaps


def cmd_replay(src, a):
    t = get_turbo(src, a.isin.upper())
    call = t["side"] == "call"
    lp = live_price(src, t["underlying_isin"])
    s0 = und_price(t, lp)
    us = t["ccy"] == "USD"
    sym = yahoo_symbol_for(src, t["underlying_isin"], home=us)
    sessions = xetra_sessions(src.yahoo_60d(sym), us=us)
    venue = "New York" if us else "Xetra"
    n_slots = NY_SLOTS if us else SLOTS
    if len(sessions) < 20:
        raise TurboError("only %d full %s sessions in the data: too few for a fair pool" % (len(sessions), venue))
    try:
        daily = src.yahoo_daily(sym)
    except TurboError:
        daily = None
    pool, gaps = build_pools(sessions, daily)
    qty, buy = int(a.qty), float(a.buy)
    stop = float(a.stop) if a.stop is not None else None
    ndays = int(a.days)
    fin = float(a.financing) / 252.0
    pts = (lp.get("ls") or {}).get("points") or []
    if us:
        now_local = to_newyork(utc_now())
        k0 = max(0, (now_local.hour * 60 + now_local.minute - 570) // 5 + 1)
    else:
        now_local = ls_local(pts[-1][0]) if pts else to_frankfurt(utc_now())
        k0 = max(0, (now_local.hour * 60 + now_local.minute - 540) // 5 + 1)   # next bar today
    rng = __import__("random").Random(int(a.seed))
    w = int(a.window)
    n = int(a.replays)
    out_ko = out_stop = 0
    exit_day = [0] * (ndays + 1)
    finals = []
    for _ in range(n):
        price = s0
        strike, barrier = t["strike"], t["barrier"]
        done = None
        val = None
        for day in range(ndays + 1):
            if day > 0:
                strike *= 1 + fin if call else 1 - fin
                barrier *= 1 + fin if call else 1 - fin
                price *= gaps[rng.randrange(len(gaps))]
            start = k0 if day == 0 else 0
            for slot in range(start, n_slots):
                lo_s, hi_s = max(0, slot - w), min(n_slots - 1, slot + w)
                cand = pool[rng.randint(lo_s, hi_s)]
                ro, rh, rl, rc = cand[rng.randrange(len(cand))]
                ref = price
                o, h, l, c = ref * ro, ref * rh, ref * rl, ref * rc
                if slot == 0 and day > 0:
                    o, h, l, c = price, price * rh, price * rl, price * rc
                worst = l if call else h
                tt = dict(t, strike=strike, barrier=barrier)
                u_stop = underlying_at(tt, stop) if stop is not None else None
                ko_hit = (worst <= barrier) if call else (worst >= barrier)
                stop_hit = u_stop is not None and ((worst <= u_stop) if call else (worst >= u_stop))
                if stop_hit or ko_hit:
                    opened_past_stop = u_stop is not None and ((o <= u_stop) if call else (o >= u_stop))
                    opened_past_ko = (o <= barrier) if call else (o >= barrier)
                    if opened_past_ko:
                        val, done = 0.0, "ko"
                    elif stop_hit:
                        val, done = (turbo_value(tt, o) if opened_past_stop else stop), "stop"
                    else:
                        val, done = 0.0, "ko"
                    break
                price = c
            if done:
                exit_day[day] += 1
                break
        if not done:
            tt = dict(t, strike=strike, barrier=barrier)
            val = turbo_value(tt, price)
        else:
            if done == "ko":
                out_ko += 1
            else:
                out_stop += 1
        finals.append(val * qty)
    finals.sort()
    cost = buy * qty
    now_v = turbo_value(t, s0) * qty

    def q(p):
        return finals[min(len(finals) - 1, int(p * len(finals)))]
    mean = sum(finals) / len(finals)
    open_n = n - out_ko - out_stop
    horizon = "the close today" if ndays == 0 else "the close %d trading day%s from today" % (ndays, "" if ndays == 1 else "s")
    lines = ["%s replays of %s x %s from %s %s (%s), to %s; seed %s." % (
                 num(n, 0), num(qty, 0), t["isin"], t["underlying_name"], ul(t, s0), lp["source"], horizon, a.seed),
             "Each 5-minute bar is drawn from %s's own %d full %s sessions (%s to %s, same time of day +-%d bars);"
             % (sym, len(sessions), venue, min(sessions), max(sessions), w),
             "each night a real overnight gap from %d past ones; strike and knock-out rise %s a day (%s %% a year)." % (
                 len(gaps), num(fin * 100, 4) + " %", num(float(a.financing) * 100, 1)),
             "",
             "  knock-out          %5.1f %%   the position is worth (about) 0" % (100.0 * out_ko / n)]
    if stop is not None:
        lines.append("  stop filled        %5.1f %%   at %s a turbo, lower on a gap (%s locked if filled at the stop)" % (
            100.0 * out_stop / n, eur(stop), signed((stop - buy) * qty)))
    lines += ["  still open         %5.1f %%   valued at %s" % (100.0 * open_n / n, horizon),
              "",
              "  Position at the end: median %s (%s), 90 %% between %s and %s." % (
                  eur(q(0.5)), signed(q(0.5) - cost), eur(q(0.05)), eur(q(0.95))),
              "  Average %s (%s). Now %s (%s)." % (eur(mean), signed(mean - cost), eur(now_v), signed(now_v - cost)),
              "  Above today's value at the end: %.1f %% of replays." % (100.0 * sum(1 for f in finals if f > now_v) / n)]
    if ndays > 0:
        cum, parts = 0, []
        for d in range(ndays + 1):
            cum += exit_day[d]
            parts.append("%s %.1f %%" % ("today" if d == 0 else "day %d" % d, 100.0 * cum / n))
        lines.append("  Out by stop or knock-out, cumulative: " + ", ".join(parts) + ".")
    lines += ["Built from the last 60 days of bars and 2 years of gaps; not a forecast. Results days, news and",
              "crashes can do what those days never did. A real stop fills on the turbo's bid, often a little worse."]
    return {"turbo": t, "underlying": s0, "replays": n, "seed": int(a.seed), "days": ndays,
            "knock_out_pct": 100.0 * out_ko / n, "stop_pct": 100.0 * out_stop / n,
            "open_pct": 100.0 * open_n / n, "median": round(q(0.5), 2), "p05": round(q(0.05), 2),
            "p95": round(q(0.95), 2), "mean": round(mean, 2), "now_value": round(now_v, 2)}, lines


# ---------------------------------------------------------------- find: turbos on a stock

def ov_entity(src, isin):
    for x in (src.ov_query(isin) or {}).get("list") or []:
        if x.get("entityType") == "STOCK" and (x.get("isin") == isin or isin in json.dumps(x)):
            return x.get("entityValue"), x.get("name")
    raise TurboError("onvista does not know the stock %s" % isin)


def _range(text):
    """'10:20' -> '10;20', ':10' -> ';10', '5:' -> '5;'."""
    if text is None:
        return None
    a, _, b = str(text).partition(":")
    return "%s;%s" % (a.strip(), b.strip())


def cmd_find(src, a):
    isin = a.isin.upper()
    try:
        t = get_turbo(src, isin)
        isin = t["underlying_isin"]
    except TurboError:
        pass
    entity, name = ov_entity(src, isin)
    params = ["entitySubType=KNOCKOUT_CERTIFICATE", "idExerciseRight=%d" % (1 if a.side == "short" else 2)]
    if a.ko:
        params.append("differenceKnockOutPctRange=" + _range(a.ko))
    if a.leverage:
        params.append("gearingAskRange=" + _range(a.leverage))
    if a.broker:
        b = BROKERS.get(a.broker.strip().lower())
        if not b:
            raise TurboError("unknown broker %r; known: %s" % (a.broker, ", ".join(sorted(BROKERS))))
        params.append("brokerId=%d" % b)
    if a.open_end:
        params.append("openEnded=1")
    sort_key = {"spread": "spread_pct", "leverage": "leverage", "ko": "ko_distance_pct"}[a.sort]
    d = src.ov_finder(entity, "&".join(params), 100, "%s-%s" % (isin, a.side))   # sorted here, not by onvista
    rows = []
    for x in d.get("list") or []:
        q = x.get("quote") or {}
        ins = x.get("instrument") or {}
        rows.append({"isin": ins.get("isin"), "wkn": ins.get("wkn"), "issuer": (x.get("issuer") or {}).get("name"),
                     "strike": x.get("strikeAbs"), "knock_out": x.get("knockOutAbs"),
                     "ko_distance_pct": x.get("differenceKnockOutPct"), "leverage": x.get("gearingAsk"),
                     "bid": q.get("bid"), "ask": q.get("ask"), "spread_pct": x.get("spreadAskPct"),
                     "ratio": x.get("coverRatio"), "open_end": x.get("openEnded"),
                     "realtime": q.get("codeQualityPriceBidAsk") == "RLT" or q.get("codeQualityPrice") == "RLT",
                     "stop_loss_type": "Stop Loss" in str((x.get("derivativesSubCategory") or {}).get("description", ""))
                     and "ohne" not in str((x.get("derivativesSubCategory") or {}).get("description", ""))})
    rows = [r for r in rows if r["bid"] and r["ask"]]
    for r in rows:   # some issuers leave these out: work them out from the quote and the knock-out distance
        if not r["spread_pct"]:
            r["spread_pct"] = 100.0 * (r["ask"] - r["bid"]) / r["ask"]
        if not r["leverage"] and r["knock_out"] and r["ko_distance_pct"] and r["ratio"]:
            dist = r["ko_distance_pct"] / 100.0
            und = r["knock_out"] / (1 - dist) if a.side == "long" else r["knock_out"] / (1 + dist)
            r["leverage"] = und * r["ratio"] / r["ask"]
    rows.sort(key=lambda r: ((r.get(sort_key) or 0) * (-1 if a.sort == "leverage" else 1)))
    rows = rows[:int(a.limit)]
    lines = ["%s turbos on %s (%s): best %s of %s matching, sorted by %s (onvista finder)" % (
        "Short (put)" if a.side == "short" else "Long (call)", name, isin, len(rows), d.get("total", "?"), a.sort)]
    lines.append("  %-13s %-17s %-9s %-7s %-6s %-13s %-7s %s" % ("ISIN", "Issuer", "KO", "Away", "Lev.", "Bid / Ask", "Spread", "Ratio"))
    for r in rows:
        lines.append("  %-13s %-17s %-9s %-7s %-6s %-13s %-7s %s%s" % (
            r["isin"], (r["issuer"] or "")[:17], num(r["knock_out"] or 0), num(r["ko_distance_pct"] or 0, 1) + "%",
            num(r["leverage"] or 0, 1), "%s / %s" % (num(r["bid"] or 0, 3), num(r["ask"] or 0, 3)),
            num(r["spread_pct"] or 0) + "%", num(r["ratio"] or 0, 3), "" if r["realtime"] else "  (delayed)"))
    lines += ["  Closer knock-out = more leverage = more often knocked out. Check one with: turbo.py info ISIN",
              "  and its knock-out odds with: turbo.py odds ISIN. Some products have a stop-loss barrier above the",
              "  knock-out that pays a rest value; 'info' and the issuer's terms say which."]
    return {"underlying": isin, "name": name, "total": d.get("total"), "turbos": rows}, lines


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Knock-out turbos: value, stop, size, knock-out odds, real-time price.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--offline", metavar="DIR", help="folder with saved responses instead of the network")
        p.add_argument("--json", action="store_true")

    p = sub.add_parser("info"); p.add_argument("isin"); common(p)
    p = sub.add_parser("quote"); p.add_argument("what"); common(p)
    for name in ("position", "stop"):
        p = sub.add_parser(name)
        p.add_argument("isin"); p.add_argument("--qty", required=True, type=int); p.add_argument("--buy", required=True, type=float)
        common(p)
        if name == "stop":
            g = p.add_mutually_exclusive_group()
            g.add_argument("--underlying", type=float, help="stop where the stock is at this price")
            g.add_argument("--turbo", type=float, help="stop at this turbo price")
            g.add_argument("--keep", type=float, help="keep at least this profit in EUR (negative: max loss)")
    p = sub.add_parser("size"); p.add_argument("isin"); p.add_argument("--max-loss", required=True, type=float)
    p.add_argument("--stop-underlying", required=True, type=float); p.add_argument("--budget", type=float)
    p.add_argument("--entry", type=float, help="turbo price you pay (default: the issuer's ask)"); common(p)
    p = sub.add_parser("odds"); p.add_argument("what"); p.add_argument("--level", type=float)
    p.add_argument("--days", default="1,5,20"); common(p)
    p = sub.add_parser("live"); p.add_argument("what"); common(p)
    p = sub.add_parser("trail"); p.add_argument("isin"); p.add_argument("--qty", required=True, type=int)
    p.add_argument("--buy", required=True, type=float); p.add_argument("--stop", required=True, type=float,
                                                                     help="the turbo stop you have now")
    common(p)
    p = sub.add_parser("replay"); p.add_argument("isin"); p.add_argument("--qty", required=True, type=int)
    p.add_argument("--buy", required=True, type=float); p.add_argument("--stop", type=float, help="turbo stop price")
    p.add_argument("--days", default=3, type=int, help="trading days after today (0 = only today)")
    p.add_argument("--financing", default=0.05, type=float, help="issuer financing a year, 0.05 = 5 %%")
    p.add_argument("--replays", default=10000, type=int); p.add_argument("--seed", default=19, type=int)
    p.add_argument("--window", default=2, type=int); common(p)
    p = sub.add_parser("find"); p.add_argument("isin", help="ISIN of the stock (or of any turbo on it)")
    p.add_argument("--side", choices=["long", "short"], default="long")
    p.add_argument("--ko", help="distance to the knock-out in %%, from:to, e.g. 10:20")
    p.add_argument("--leverage", help="leverage from:to, e.g. :10 or 5:15")
    p.add_argument("--broker", help="only products your broker trades, e.g. scalable")
    p.add_argument("--open-end", action="store_true", help="only open-end turbos")
    p.add_argument("--sort", choices=["spread", "leverage", "ko"], default="spread")
    p.add_argument("--limit", default=10, type=int); common(p)
    a = ap.parse_args(argv)
    src = Source(a.offline)
    try:
        if a.cmd == "info":
            doc, lines = cmd_info(src, a)
        elif a.cmd == "quote":
            isin, _ = resolve_underlying(src, a.what)
            doc = live_price(src, isin)
            doc.get("ls", {}).pop("points", None)
            lines = ["%s %s (%s, %s UTC)" % (isin, eur(doc["price"]), doc["source"], doc["time"])]
        elif a.cmd == "position":
            doc, lines = cmd_position(src, a)
        elif a.cmd == "stop":
            doc, lines = cmd_stop(src, a)
        elif a.cmd == "size":
            doc, lines = cmd_size(src, a)
        elif a.cmd == "odds":
            doc, lines = cmd_odds(src, a)
        elif a.cmd == "trail":
            doc, lines = cmd_trail(src, a)
        elif a.cmd == "replay":
            doc, lines = cmd_replay(src, a)
        elif a.cmd == "find":
            doc, lines = cmd_find(src, a)
        else:
            doc, lines = cmd_live(src, a)
    except TurboError as e:
        print("turbo.py: %s" % e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(doc, indent=2, default=str, ensure_ascii=False))
    else:
        print("\n".join(lines))
        print("Nothing was placed. Education and tooling, not financial advice.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
