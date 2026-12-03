#!/usr/bin/env python3
"""trader-journal: a trading diary that keeps score, after tax, and holds you to your own rules.

Commands
  open   --name TEXT --qty N --price P [--isin X] [--kind stock|turbo] [--side long|short]
         [--stop S] [--fees F] [--at "2026-11-11 01:39"] [--note TEXT]
                         log a buy. --stop is the stop on the SAME price you paid (the turbo's
                         price for a turbo). With no stop a turbo risks its whole cost.
  close  ID --price P [--qty N] [--fees F] [--at ...] [--note TEXT]
                         log a sale, all or part of a position
  stop   ID --stop S     move the stop of an open trade (the journal flags a stop moved away)
  list   [--open]        every trade, or only what is still open
  stats  [--year 2026]   win rate, average win and loss, profit factor, best and worst, fees,
                         profit before and after German tax (estimate), and every broken rule
  rules                  the limits it checks, from trader/config.json

Files: trader/journal.json (the diary), trader/config.json (your limits, shared with trader-risk).

Tax estimate (Germany, private investor, simplified):
  Abgeltungsteuer 25 % + Solidaritaetszuschlag 5.5 % of it = 26.375 %; with church tax 8 % or 9 %
  (--church 8|9) 27.82 % or 27.99 %. Gains and losses of the year are netted, the Sparer-
  Pauschbetrag (1,000 EUR single, 2,000 EUR joint: --allowance) comes off first. Losses from
  turbos are netted like other losses (the 20,000 EUR cap on Termingeschaeft losses was
  abolished in December 2024). Losses from selling SHARES offset only gains from shares.
  Your broker withholds the real tax; this is an estimate, not tax advice.

It never places an order. Education and tooling, not financial or tax advice.
"""
import argparse
import datetime
import json
import os
import sys

JOURNAL = "trader/journal.json"
CONFIG = "trader/config.json"
SOLI = 0.055
BASE = 0.25


class JournalError(Exception):
    pass


def eur(x):
    if x is None:
        return "-"
    s = "{:,.2f}".format(abs(x)).replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if x < 0 else "") + s + " EUR"


def signed(x):
    return ("+" if x >= 0 else "") + eur(x)


def num(x, nd=2):
    return ("{:,.%df}" % nd).format(x).replace(",", "X").replace(".", ",").replace("X", ".")


def now_local():
    return datetime.datetime.now().replace(microsecond=0)


def parse_at(text):
    if not text:
        return now_local().strftime("%Y-%m-%d %H:%M")
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(text.strip(), f).strftime("%Y-%m-%d %H:%M")
        except ValueError:
            pass
    raise JournalError('--at wants "YYYY-MM-DD HH:MM", got %r' % text)


def load(path):
    if not os.path.exists(path):
        return {"trades": [], "next_id": 1}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(path, doc):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def load_config(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def find(doc, tid):
    for t in doc["trades"]:
        if t["id"] == int(tid):
            return t
    raise JournalError("no trade #%s in the journal" % tid)


def held(t):
    return t["qty"] - sum(c["qty"] for c in t["closes"])


def risk_at_entry(t):
    """What the trade could lose at its stop; a turbo with no stop risks its whole cost."""
    long = t["side"] == "long"
    stop = t.get("entry_stop", t.get("stop"))      # the stop logged with the buy, not a later one
    if stop is not None:
        per = (t["price"] - stop) if long else (stop - t["price"])
        return max(0.0, per) * t["qty"] + t.get("fees", 0.0)
    if t["kind"] == "turbo":
        return t["price"] * t["qty"] + t.get("fees", 0.0)
    return None


def realized(t):
    """Profit or loss of the parts already sold, fees included (buy fee shared pro rata)."""
    long = t["side"] == "long"
    pnl = 0.0
    for c in t["closes"]:
        per = (c["price"] - t["price"]) if long else (t["price"] - c["price"])
        pnl += per * c["qty"] - c.get("fees", 0.0) - t.get("fees", 0.0) * c["qty"] / t["qty"]
    return pnl


# ---------------------------------------------------------------- rules

def check_rules(doc, cfg):
    """Broken rules, oldest first: per trade, per day, stops moved away."""
    out = []
    mlt = cfg.get("max_loss_per_trade_usd")
    mdl = cfg.get("max_daily_loss_usd")
    mtd = cfg.get("max_trades_per_day")
    budget = cfg.get("budget")
    by_day = {}
    for t in doc["trades"]:
        r = risk_at_entry(t)
        day = t["opened"][:10]
        by_day.setdefault(day, []).append(t)
        if mlt is not None and r is not None and r > float(mlt) + 0.005:
            out.append((t["opened"], "#%d %s: risks %s at entry, over your %s max loss per trade%s" % (
                t["id"], t["name"], eur(r), eur(float(mlt)),
                " (a turbo with no stop risks all of it)" if t.get("entry_stop", t.get("stop")) is None and t["kind"] == "turbo" else "")))
        if r is None and cfg.get("require_stop", True):
            out.append((t["opened"], "#%d %s: no stop logged" % (t["id"], t["name"])))
        if budget and t["price"] * t["qty"] > float(budget) * float(cfg.get("max_position_pct", 100)) / 100.0 + 0.005:
            out.append((t["opened"], "#%d %s: %s is over your position cap (%s %% of %s)" % (
                t["id"], t["name"], eur(t["price"] * t["qty"]), cfg.get("max_position_pct", 100), eur(float(budget)))))
        for m in t.get("stop_moves", []):
            if m.get("from") is None:
                continue
            away = (m["to"] < m["from"]) if t["side"] == "long" else (m["to"] > m["from"])
            if away:
                out.append((m["at"], "#%d %s: stop moved AWAY from %s to %s" % (t["id"], t["name"], num(m["from"]), num(m["to"]))))
    for day, ts in sorted(by_day.items()):
        if mtd is not None and len(ts) > int(mtd):
            out.append((day, "%s: %d trades opened, over your %d a day" % (day, len(ts), int(mtd))))
        if mdl is not None:
            risk = sum(risk_at_entry(t) or 0 for t in ts)
            if risk > float(mdl) + 0.005:
                out.append((day, "%s: %s at risk across the day's entries, over your %s daily loss limit" % (
                    day, eur(risk), eur(float(mdl)))))
        lost = sum(min(0.0, realized(t)) for t in doc["trades"] if any(c["at"][:10] == day for c in t["closes"]))
        if mdl is not None and -lost > float(mdl) + 0.005:
            out.append((day, "%s: %s realized loss, over your %s daily limit" % (day, eur(-lost), eur(float(mdl)))))
    return sorted(out)


# ---------------------------------------------------------------- tax

def tax_estimate(gains_other, gains_shares, allowance, church):
    """German capital gains tax on the year's net result (simplified, see the docstring)."""
    shares = max(0.0, gains_shares)          # share losses only offset share gains
    base = gains_other + shares
    taxable = max(0.0, base - allowance)
    if church:
        k = church / 100.0
        rate_base = BASE / (1 + BASE * k)    # church tax is deductible: 25 / (1 + 0.25 k)
    else:
        k, rate_base = 0.0, BASE
    tax = taxable * rate_base * (1 + SOLI + k)
    return {"net": base, "taxable": taxable, "tax": tax, "rate": rate_base * (1 + SOLI + k),
            "share_loss_carried": min(0.0, gains_shares)}


# ---------------------------------------------------------------- commands

def cmd_open(doc, cfg, a):
    if a.qty <= 0 or a.price <= 0:
        raise JournalError("--qty and --price must be above zero")
    if a.stop is not None:
        if (a.side == "long" and a.stop >= a.price) or (a.side == "short" and a.stop <= a.price):
            raise JournalError("the stop %s is on the wrong side of the price %s" % (num(a.stop), num(a.price)))
    t = {"id": doc["next_id"], "name": a.name, "isin": a.isin, "kind": a.kind, "side": a.side,
         "qty": int(a.qty), "price": float(a.price), "fees": float(a.fees or 0), "stop": a.stop, "entry_stop": a.stop,
         "opened": parse_at(a.at), "note": a.note or "", "closes": [], "stop_moves": []}
    doc["trades"].append(t)
    doc["next_id"] += 1
    r = risk_at_entry(t)
    lines = ["Logged #%d: %s %s x %s at %s = %s%s" % (
        t["id"], "Bought" if a.side == "long" else "Sold short", num(t["qty"], 0), t["name"], num(t["price"], 4).rstrip("0").rstrip(","),
        eur(t["qty"] * t["price"]), (" + %s fees" % eur(t["fees"])) if t["fees"] else "")]
    if r is not None:
        lines.append("  Risk at entry: %s%s" % (eur(r), " (turbo, no stop: the whole stake)" if t["entry_stop"] is None else
                                                  " (to the stop at %s)" % num(t["stop"])))
    broke = [m for when, m in check_rules({"trades": [t]}, cfg)]
    for m in broke:
        lines.append("  RULE: " + m)
    return t, lines


def cmd_close(doc, cfg, a):
    t = find(doc, a.id)
    left = held(t)
    q = int(a.qty) if a.qty else left
    if q <= 0 or q > left:
        raise JournalError("#%d holds %s; cannot close %s" % (t["id"], num(left, 0), num(q, 0)))
    c = {"qty": q, "price": float(a.price), "fees": float(a.fees or 0), "at": parse_at(a.at), "note": a.note or ""}
    t["closes"].append(c)
    long = t["side"] == "long"
    per = (c["price"] - t["price"]) if long else (t["price"] - c["price"])
    part = per * q - c["fees"] - t["fees"] * q / t["qty"]
    lines = ["Closed %s of #%d %s at %s: %s (%s %%)" % (
        num(q, 0), t["id"], t["name"], num(c["price"], 4).rstrip("0").rstrip(","), signed(part),
        num(100.0 * per / t["price"], 1))]
    lines.append("  Still held: %s" % num(held(t), 0) if held(t) else "  Trade done. Total: %s" % signed(realized(t)))
    return t, lines


def cmd_stop(doc, cfg, a):
    t = find(doc, a.id)
    old = t.get("stop")
    t.setdefault("stop_moves", []).append({"from": old, "to": float(a.stop), "at": parse_at(None)})
    t["stop"] = float(a.stop)
    away = old is not None and ((a.stop < old) if t["side"] == "long" else (a.stop > old))
    lines = ["#%d %s: stop %s -> %s%s" % (t["id"], t["name"], num(old) if old is not None else "none", num(a.stop),
                                        "  (moved AWAY from the price: logged as a broken rule)" if away else "")]
    return t, lines


def cmd_list(doc, cfg, a):
    lines = ["  %-4s %-16s %-26s %-8s %-10s %-10s %-9s %s" % ("#", "Opened", "Name", "Qty", "Buy", "Stop", "Held", "Realized")]
    for t in doc["trades"]:
        if a.open and not held(t):
            continue
        lines.append("  %-4s %-16s %-26s %-8s %-10s %-10s %-9s %s" % (
            t["id"], t["opened"], t["name"][:26], num(t["qty"], 0), num(t["price"], 3), num(t["stop"], 3) if t.get("stop") is not None else "-",
            num(held(t), 0), signed(realized(t)) if t["closes"] else "-"))
    if len(lines) == 1:
        lines.append("  (no trades yet: log one with journal.py open ...)")
    return {"trades": doc["trades"]}, lines


def cmd_stats(doc, cfg, a):
    year = str(a.year) if a.year else None
    done = []
    for t in doc["trades"]:
        for c in t["closes"]:
            if year and not c["at"].startswith(year):
                continue
            long = t["side"] == "long"
            per = (c["price"] - t["price"]) if long else (t["price"] - c["price"])
            pnl = per * c["qty"] - c.get("fees", 0.0) - t.get("fees", 0.0) * c["qty"] / t["qty"]
            done.append({"id": t["id"], "name": t["name"], "kind": t["kind"], "pnl": pnl,
                         "fees": c.get("fees", 0.0) + t.get("fees", 0.0) * c["qty"] / t["qty"]})
    by_trade = {}
    for d in done:
        x = by_trade.setdefault(d["id"], {"name": d["name"], "kind": d["kind"], "pnl": 0.0})
        x["pnl"] += d["pnl"]
    res = list(by_trade.values())
    wins = [r["pnl"] for r in res if r["pnl"] > 0]
    losses = [r["pnl"] for r in res if r["pnl"] <= 0]
    total = sum(r["pnl"] for r in res)
    fees = sum(d["fees"] for d in done)
    shares = sum(r["pnl"] for r in res if r["kind"] == "stock")
    other = total - shares
    allowance = float(a.allowance)
    tx = tax_estimate(other, shares, allowance, int(a.church) if a.church else 0)
    lines = ["Journal %s: %d closed trade%s, %d still open" % (
        year or "all years", len(res), "" if len(res) == 1 else "s", sum(1 for t in doc["trades"] if held(t)))]
    if res:
        pf = (sum(wins) / -sum(losses)) if losses and sum(losses) < 0 else None
        best = max(res, key=lambda r: r["pnl"])
        worst = min(res, key=lambda r: r["pnl"])
        lines += ["  Win rate          %s %% (%d won, %d lost)" % (num(100.0 * len(wins) / len(res), 0), len(wins), len(losses)),
                  "  Average win       %s" % (eur(sum(wins) / len(wins)) if wins else "-"),
                  "  Average loss      %s" % (eur(sum(losses) / len(losses)) if losses else "-"),
                  "  Profit factor     %s" % (num(pf) if pf else "-" if losses else "no losses yet"),
                  "  Best / worst      %s (%s) / %s (%s)" % (signed(best["pnl"]), best["name"], signed(worst["pnl"]), worst["name"]),
                  "  Fees paid         %s" % eur(fees),
                  "  Result            %s before tax" % signed(total),
                  "  Tax estimate      %s (%s %% on %s taxable after the %s allowance)" % (
                      eur(tx["tax"]), num(tx["rate"] * 100, 3), eur(tx["taxable"]), eur(allowance)),
                  "  After tax         %s" % signed(total - tx["tax"])]
        if tx["share_loss_carried"] < 0:
            lines.append("  Share losses of %s only offset share gains: carried forward, not used here." % eur(-tx["share_loss_carried"]))
    broke = check_rules(doc, cfg)
    lines.append("")
    lines.append("Broken rules: %d" % len(broke) if broke else "Broken rules: none")
    for when, m in broke:
        lines.append("  %s  %s" % (when, m))
    lines.append("Tax: an estimate for a private investor in Germany; your broker withholds the real amount. Not tax advice.")
    return {"closed": res, "total": round(total, 2), "fees": round(fees, 2), "tax": {k: round(v, 2) for k, v in tx.items()},
            "broken_rules": [{"at": w, "rule": m} for w, m in broke]}, lines


def cmd_rules(doc, cfg, a):
    keys = ["budget", "max_loss_per_trade_usd", "max_daily_loss_usd", "max_trades_per_day", "max_position_pct", "require_stop"]
    lines = ["Limits from %s (shared with trader-risk; amounts in your account currency):" % a.config]
    for k in keys:
        lines.append("  %-24s %s" % (k, cfg.get(k, "(not set)")))
    return {k: cfg.get(k) for k in keys}, lines


def main(argv=None):
    ap = argparse.ArgumentParser(description="Trading journal with scores, German tax estimate and rule checks.")
    ap.add_argument("--journal", default=JOURNAL)
    ap.add_argument("--config", default=CONFIG)
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    js = argparse.ArgumentParser(add_help=False)
    js.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    _add = sub.add_parser
    sub.add_parser = lambda *x, **k: _add(*x, parents=[js], **k)
    p = sub.add_parser("open")
    p.add_argument("--name", required=True); p.add_argument("--isin"); p.add_argument("--qty", required=True, type=int)
    p.add_argument("--price", required=True, type=float); p.add_argument("--kind", choices=["stock", "turbo"], default="stock")
    p.add_argument("--side", choices=["long", "short"], default="long"); p.add_argument("--stop", type=float)
    p.add_argument("--fees", type=float, default=0.0); p.add_argument("--at"); p.add_argument("--note")
    p = sub.add_parser("close"); p.add_argument("id", type=int); p.add_argument("--price", required=True, type=float)
    p.add_argument("--qty", type=int); p.add_argument("--fees", type=float, default=0.0); p.add_argument("--at"); p.add_argument("--note")
    p = sub.add_parser("stop"); p.add_argument("id", type=int); p.add_argument("--stop", required=True, type=float)
    p = sub.add_parser("list"); p.add_argument("--open", action="store_true")
    p = sub.add_parser("stats"); p.add_argument("--year", type=int)
    p.add_argument("--allowance", type=float, default=1000.0, help="Sparer-Pauschbetrag (1000 single, 2000 joint)")
    p.add_argument("--church", choices=["8", "9"], help="church tax rate in %%, if you pay it")
    sub.add_parser("rules")
    a = ap.parse_args(argv)
    try:
        doc = load(a.journal)
        cfg = load_config(a.config)
        fn = {"open": cmd_open, "close": cmd_close, "stop": cmd_stop, "list": cmd_list,
              "stats": cmd_stats, "rules": cmd_rules}[a.cmd]
        out, lines = fn(doc, cfg, a)
        if a.cmd in ("open", "close", "stop"):
            save(a.journal, doc)
    except JournalError as e:
        print("journal.py: %s" % e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(out, indent=2, ensure_ascii=False, default=str))
    else:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
