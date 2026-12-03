---
name: trader-trade
description: 'Plan and check one day trade, step by step: the entry signal (opening-range breakout or a level, bar by bar; breakdowns for shorts with --allow-short), the exit plan (stop and target before the entry), the Time Machine (10,000 replays of the rest of the day from the stock''s own 5-minute bars, plus every past day the setup fired), the position size from the user''s budget and max loss, and the risk check against their limits (PASS or BLOCK). US stocks, or Xetra with --market xetra. Use when the user says "plan a trade", "tell me when to get in", "has it broken out", "where''s my stop", "set stop and target", "run the time machine", "what are the odds", "how many shares", "size this", "check my order", "is this safe", "risk check", or names a stock to trade.'
argument-hint: "[entry|exit|timemachine|size|check] [TICKER]"
---

# trader-trade

One trade, five steps, five tools in this folder. Each writes a file in `trader/` that the next
one reads, so the user can stop after any step:

| step | tool | writes | details |
| --- | --- | --- | --- |
| 1 Entry signal | `entry.py` | `trader/entry.json` | `reference/entry.md` |
| 2 Stop and target | `exit.py` | `trader/plan.json` | `reference/exit.md` |
| 3 Time Machine | `timemachine.py` | `trader/timemachine.json` | `reference/timemachine.md` |
| 4 Size | `size.py` | `trader/orders.json` | `reference/budget.md` |
| 5 Risk check | `check.py` | `trader/state/risk.json` | `reference/risk.md` |

`` is this skill's folder. Read the step's reference file before its first run
in a conversation: it has every flag, the rules and a worked example.

```bash
python3 "${CLAUDE_SKILL_DIR}/entry.py" check ENR.DE --market xetra --write
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --market xetra --write
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run --market xetra --write
python3 "${CLAUDE_SKILL_DIR}/size.py" --market xetra --write
python3 "${CLAUDE_SKILL_DIR}/check.py" --market xetra
```

## German stocks and shorts

- `--market xetra` (or `"market": "xetra"` in `trader/config.json`): Yahoo's `.DE` tickers,
  Frankfurt time, 9:00 to 17:30, Xetra holidays, EUR, no entries before 09:15 or after 17:00,
  flat by 17:25. Yahoo's Xetra bars run about 15 minutes late; for real time use
  `/trader-turbo live ISIN`.
- Shorts: `entry.py ... --side short --allow-short` (first close below the range low) and
  `exit.py plan --allow-short` (stop above, target below). The Time Machine reads the plan's
  side. This pack never shorts a stock: a short is traded with a put turbo, sized with
  `/trader-turbo size`.

## Rules (all steps)

- First run in a project: copy `config.example.json` to `trader/config.json` and ask the user
  for budget, max loss per trade, daily loss limit (see `reference/budget.md`). Never guess them.
- Every number comes from a tool. Repeat verdicts as printed. Say the Time Machine's seed.
- A trigger, a PASS or good odds are not a recommendation, and a stop is not a guarantee.
- Results days, news and gaps can do what the last 60 days never did. Say it once.

## Safety

- Education and tooling, not financial advice. A PASS is a rules check, not a yes.
- Paper trading by default. Only the US order executor in `/trader-us` can lead to an order, and only
  after this risk check passed that exact order and the user typed an explicit yes for it.
- Day trading loses most people money.
