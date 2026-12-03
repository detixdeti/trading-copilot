---
name: trader-turbo
description: Knock-out turbos (Turbo-Optionsscheine, Knock-outs, Open-End Turbos) on German and US stocks. Looks up a turbo by ISIN on Boerse Frankfurt (call/put, strike, knock-out, ratio, issuer quote), takes the stock's real-time price from Lang & Schwarz (7:30 to 23:00), and shows the position's value, leverage and distance to the knock-out, a stop in both currencies with an order ticket for the broker app, how many turbos fit a max loss, and how often the stock fell to a level within 1, 5 or 20 days. Also the Xetra opening range and a live breakout check. Use when the user mentions a turbo, Knock-out, Optionsschein, Hebel, KO-Schwelle, Basispreis, a WKN or ISIN of a leverage product, "where do I put my stop", "what is my turbo worth", or a real-time price.
argument-hint: "[ISIN] [--qty N --buy P]"
---

# trader-turbo

A turbo is a stock bought on credit with a trapdoor. It moves several times as
fast as the stock, and if the stock touches the knock-out barrier even once,
intraday or on an opening gap, the turbo ends at (about) zero. This skill makes
those numbers visible before and during a trade. Most people who trade
leverage products lose money. A turbo does not change the odds of the stock;
it multiplies the result, both ways.

`` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/turbo.py" info DE000FD4P6W7                       # terms, issuer quote, leverage
python3 "${CLAUDE_SKILL_DIR}/turbo.py" position DE000FD4P6W7 --qty 7751 --buy 1.31
python3 "${CLAUDE_SKILL_DIR}/turbo.py" stop DE000FD4P6W7 --qty 7751 --buy 1.31 --underlying 127
python3 "${CLAUDE_SKILL_DIR}/turbo.py" stop DE000FD4P6W7 --qty 7751 --buy 1.31 --keep 6000
python3 "${CLAUDE_SKILL_DIR}/turbo.py" size DE000FD4P6W7 --max-loss 300 --stop-underlying 129.30 --budget 20000
python3 "${CLAUDE_SKILL_DIR}/turbo.py" odds DE000FD4P6W7                       # knock-out odds, 1/5/20 days
python3 "${CLAUDE_SKILL_DIR}/turbo.py" odds DE000ENER6Y0 --level 127 --days 1,2,5
python3 "${CLAUDE_SKILL_DIR}/turbo.py" live DE000ENER6Y0                       # real time, opening range, breakout
```

Every command takes `--json` and `--offline DIR` (saved responses, as in the tests).
Give ISINs, not tickers: the real-time sources look up by ISIN. A turbo's ISIN
also works for `odds` and `live`; the tool finds the stock underneath.

## Data

| source | what | delay |
| --- | --- | --- |
| Boerse Frankfurt `api.boerse-frankfurt.de` | the turbo's terms, the issuer's bid/ask, the Xetra quote | Xetra quote about 15 minutes late |
| Lang & Schwarz `ls-tc.de` | 1-minute prices of the stock, about 7:30 to 23:00 on weekdays | real time |
| Yahoo Finance | ISIN to ticker, Xetra 5-minute bars for the opening range, 2 years of daily bars for `odds` | about 15 minutes late |

All three are free and unofficial and can change without notice. The broker's
own quote is the one that fills. L&S stamps its chart in Frankfurt wall-clock
time; the tool converts it. The opening range comes from Xetra's own 9:00 to
9:15 bars (exact, and long settled by 9:30), the breakout check from L&S real-time
closes. Before 9:00 the L&S price is the only live price: thin, with wider spreads.

## The numbers

- **Value** of a call: (stock minus strike) x ratio. A put: (strike minus stock) x ratio.
  Strike 108.2242, ratio 0.1, stock 132.22: (132.22 - 108.22) x 0.1 = 2.40.
- **Leverage**: stock x ratio / turbo price. 5.6 means 1 % on the stock is about 5.6 % on the turbo.
  `position` also says it in euros: 1 EUR on the stock moves the position by qty x ratio.
- **Knock-out**: at or past the barrier the turbo is gone. "Best" turbos have the
  barrier at the strike; others sit a little above it (a call) and may pay a small rest value.
- **Open end**: strike and barrier rise a little every day (the issuer's financing),
  so a flat stock slowly costs money. `info` says so.

## Steps

1. Ask for the ISIN (or WKN), the number held and the buy price if the user has a position,
   or read them from a screenshot of the broker app. Run `info` and check that the terms
   match what the app shows (the turbo price there is the bid).
2. For a position: run `position`. Tell the user the value, the profit or loss, the leverage
   in euros per 1 EUR on the stock, and the distance to the knock-out with what is lost there.
3. For a stop: offer levels below a price the stock has turned at today (the opening-range
   low or high, the last swing low), not a round number. Run `odds --level X --days 1,2,5`
   for each so the user sees how often the stock fell that far before, and `stop` for the
   turbo price and the ticket. Stops are typed on the TURBO's price in the app, and must be
   valid overnight if the user will not be watching. Never move a stop further away.
4. Before a new turbo trade: `/trader-trade` (with `--market xetra` for German stocks) gives the
   stop on the stock, then `size` gives the number of turbos for the user's max loss. Say the
   loss at the stop AND the loss at the knock-out (the whole amount), every time.
5. `/trader-trade` checks a stock order, not a turbo. Check the turbo trade yourself against the
   user's own `max_loss_per_trade_usd` and `max_daily_loss_usd` in `trader/config.json`, and say
   plainly when it breaks them.
6. Reply in the user's language. German users write numbers as 1.234,56 EUR; the tool already does.

## Rules

- Every number comes from the tool. Say where the price came from and how late it may be.
- Odds from `odds` are the past two years, not a forecast. A results day, news or a crash can
  do what those days never did. Say it once.
- A stop is an order, not a promise: on a gap the turbo can open far below it, and at the
  knock-out it pays (about) nothing.
- Never call a turbo trade safe, and never suggest a bigger position because the last one won.

## What it never does

It never places, changes or cancels an order. It prints a ticket the user types in.
It never asks for broker logins, and never says when to sell: it shows the numbers
for the levels the user is weighing, and the choice stays with the user.

## Safety

- Education and tooling, not financial advice.
- Nothing in this pack places an order except trader-broker, and only after the user's explicit yes
  for that one order. This skill only prepares a ticket.
- Leverage multiplies losses. A knock-out can take the whole stake in one move, overnight included.
