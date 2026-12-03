---
name: trader-briefing
description: 'What is going on today: the morning briefing (DAX, MDAX, US futures, Asia, EUR/USD, oil, gold, yields, VIX; economic calendar; dpa-AFX news; setups; news for ideas and open positions), the chart scanner (US, or DAX/MDAX/SDAX/TecDAX with --market xetra: 20-day breakouts, flags, oversold bounces, opening-range breakouts), news per stock, the hourly risk watch for open trades (stop and knock-out distance, sharp moves, war or tariff headlines from Financial Juice and dpa-AFX, r/wallstreetbetsGER), and trade ideas with reasons (Long-Idee or Short-Idee, weil ..., checked on 2 years of the stock). Use when the user says "Risiko", "is my trade in danger", "Morgen-Briefing", "what''s happening", "Wirtschaftstermine", "which stocks are interesting", "ist X interessant", "Idee", "lohnt sich X", "scan the market", "find setups", "what is breaking out", "any news on", "why is it moving".'
argument-hint: "[briefing|scan|news]"
---

# trader-briefing

One skill for the question "what is going on today?". Three tools in this folder:

| tool | what | details |
| --- | --- | --- |
| `morning.py` | the whole morning briefing in one page | below |
| `scan.py` | charts that match a setup | `reference/scanner.md` |
| `news.py` | headlines, filings and the move per stock | `reference/news.md` |
| `watch.py` | risk watch for open trades: OK, ACHTUNG or ALARM with the reasons | below |
| `ideas.py` | trade ideas: "LONG-IDEE: Kauf interessant, weil ..." with entry, stop, target | below |

`` is this skill's folder. Run the tools from the user's project folder:
they read and write `trader/` there.

```bash
python3 "${CLAUDE_SKILL_DIR}/morning.py"                       # the briefing, Frankfurt time
python3 "${CLAUDE_SKILL_DIR}/morning.py" --no-scan             # markets, calendar, news, positions only
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe --market xetra --indices dax,mdax   # once: the German universe
python3 "${CLAUDE_SKILL_DIR}/scan.py" daily --market xetra     # before 9:00: daily setups
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb --market xetra       # after 9:20: opening-range breakouts
python3 "${CLAUDE_SKILL_DIR}/news.py" --market xetra --tickers ENR.DE SAP.DE
```

US stocks: the same commands without `--market xetra` (or set `"market"` in `trader/config.json`).

## The morning briefing

`morning.py` prints markdown, ready to pass on:

1. **Markets**: last price and change against the previous close (Yahoo, about 15 minutes late).
2. **Calendar**: today's economic data with 2 or 3 stars (Germany, euro area, USA, China, UK,
   Japan; any country with 3), Frankfurt time, with forecast, previous and actual (finanzen.net).
3. **News**: the latest dpa-AFX market headlines (Boerse Frankfurt).
4. **Ideas**: the daily scan of DAX and MDAX; after 9:20 also the opening-range breakouts.
5. **News for the ideas and positions**, with a "moving" flag at 3 % or more.
6. **Positions**: open trades from `trader/journal.json` (see `/trader-journal`): a turbo's
   value, profit, the knock-out distance and the stop, via `../trader-turbo/turbo.py`.

A source that fails is named at the end and the rest still runs.

## The risk watch

```bash
python3 "${CLAUDE_SKILL_DIR}/watch.py"                                   # positions from trader/journal.json
python3 "${CLAUDE_SKILL_DIR}/watch.py" --turbo DE000FD4P6W7:7751:1.31:2.00 --quiet
```

ALARM: stop reached or within 0.5 %, knock-out within 5 %, DAX or US futures down 3 %, a war,
attack, emergency or crash headline in the last hour. ACHTUNG: within 1.5 % of the stop, a 1.5 %
fall in 30 minutes, DAX or futures down 1.5 %, VIX up 15 %, a sanctions, tariff, profit-warning
headline or one naming a held stock. Headlines come from Financial Juice's public feed and
dpa-AFX (each shown once), the crowd from r/wallstreetbetsGER's public RSS (noise, never a reason
on its own). Never ask for or use the user's logins to these sites. When the level is ACHTUNG or
ALARM, pass the reasons on and name what to look at (the stop, a trailing stop with `/trader-turbo
trail`, a partial sale); never say "sell", the decision stays with the user.

## Trade ideas

```bash
python3 "${CLAUDE_SKILL_DIR}/ideas.py" NVDA,SIE.DE,ENR.DE            # a few stocks, with news
python3 "${CLAUDE_SKILL_DIR}/ideas.py" --universe trader/universe-xetra.txt --top 5   # best of a list
python3 "${CLAUDE_SKILL_DIR}/ideas.py" --watchlist trader/watchlist.json --short     # also short ideas
```

Points per stock from fixed rules on daily bars: trend (50/200-day lines, +-2), 20-day high or
low (+-2), bull flag, back over or under the 20-day line, volume 1.5x on an up or down day,
RSI (turning up from oversold +1, overbought over 75 -1), strength against the DAX or S&P 500
over a month (+-1). Today's bar comes from the live quote when Yahoo's daily series lags.
News (last 3 days, Yahoo and Google News; German Google News too for .DE): headlines that name
the company are matched against keyword groups. Negative: CEO ousted or resigning, scandal or
affair, probe or authorities, fraud or accounting, profit warning or guidance cut (these five are
EVENT RISKS), downgrade, lawsuit, share offering, plunge. Positive: upgrade, beat or record or
guidance raised, buyback or dividend, big order, rally. News adds -3 to +2 points. An event
risk blocks a long idea whatever the chart says ("Nachrichtenlage riskant") and prints a RISIKO
line. Keyword matching is coarse: name the headlines it shows, and read them, before passing on
the verdict. Then the check (chart points only; old headlines are not in the data): every day in the last two years this stock had the same score, how often it was
higher 5 days later and by how much on average. Verdicts: 4 points or more and at least 8 past
signals that won 55 % of the time with a positive average = **LONG-IDEE: Kauf interessant**
(with `--short`, -4 or less the same way = **SHORT-IDEE**); 4 points with a weak history =
"Long-Kandidat, aber die Regel war bei dieser Aktie bisher schwach"; 2-3 points = beobachten;
-2 or less = eher meiden. Each idea gets a plan: entry at the last price, stop at 2x ATR, target
at 2R, and the two newest headlines.

Pass the verdict and the reasons on as the tool says them ("NVDA: Long-Idee, interessant weil
..."), including the "aber" reasons and the past record. Then go on with `/trader-turbo find`
and `/trader-trade` for the stop and the size. The user asked for the tool to say this plainly:
do not water it down, but keep the one-line footer (rules, not a forecast) and never place an order.

## Steps

1. Run `morning.py`. Pass the result on as it is, in the user's language, then add at most
   three short lines: what stands out (a big move, a 3-star event coming, a position near its
   stop or with no stop).
2. A scan hit is a chart that matches a rule, NOT a recommendation. Say so once. For a hit the
   user likes, go on with `/trader-trade` (entry, stop, time machine, size, risk check).
3. The user can have the briefing every weekday as a scheduled task (8:15 before the open,
   9:35 after the opening range). Each run starts fresh: it needs the plugin and network access
   to the data hosts (Yahoo, finanzen.net, api.boerse-frankfurt.de, onvista, ls-tc.de).

## Rules

- Every number comes from a tool. Say where it came from and that it may lag.
- Only `ideas.py` names a stock as interesting to buy or short, and only by its rules; say it
  with its reasons and its past record. Never call a stock a buy on your own. Never place an order.
- Calendar times are Frankfurt time; tell a user abroad their local time when it matters.

## Safety

- Education and tooling, not financial advice.
- Nothing in this pack places an order except the US order executor in `/trader-us`, and only after
  the user's explicit yes for that one order. Day trading loses most people money.
