---
name: trader-journal
description: 'Trading journal that keeps score and holds the user to their own rules. Logs every buy and sale (stocks and knock-out turbos, long or short, partial sales, fees), every stop move, and reports win rate, average win and loss, profit factor, best and worst trade, fees, the result before and after German capital gains tax (Abgeltungsteuer, Soli, church tax, Sparer- Pauschbetrag, share losses only against share gains), and every broken rule: a trade that risked more than the max loss per trade, a turbo with no stop, a day over the daily loss limit or the trades-per-day limit, a position over the cap, a stop moved away. Use when the user says "log this trade", "I bought", "I sold", "Tagebuch", "journal", "how am I doing", "win rate", "what did I make after tax", "Steuern", or after any fill.'
argument-hint: "[open|close|stop|list|stats]"
---

# trader-journal

Most traders cannot say what their win rate is, and almost none can say how
often they broke their own rules. This skill writes both down. It does not
judge a single trade by its result: a trade that broke the rules and won is
still a broken rule, and that is the trade that teaches the habit that later
costs the account.

`` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/journal.py" open --name "Turbo Siemens Energy" --isin DE000FD4P6W7 \
    --kind turbo --qty 7751 --price 1.31 --at "2026-11-11 01:39"
python3 "${CLAUDE_SKILL_DIR}/journal.py" stop 1 --stop 2.00               # a stop set or moved
python3 "${CLAUDE_SKILL_DIR}/journal.py" close 1 --price 2.41 --qty 3875  # part of it sold
python3 "${CLAUDE_SKILL_DIR}/journal.py" close 1 --price 2.10             # the rest
python3 "${CLAUDE_SKILL_DIR}/journal.py" list --open
python3 "${CLAUDE_SKILL_DIR}/journal.py" stats --year 2026                # add --church 9, --allowance 2000
python3 "${CLAUDE_SKILL_DIR}/journal.py" rules                            # the limits it checks
```

Every command takes `--json`. The diary is `trader/journal.json`; the limits come from
`trader/config.json`, the same file `/trader-trade` and `/trader-trade` use
(`max_loss_per_trade_usd`, `max_daily_loss_usd`, `max_trades_per_day`, `budget`,
`max_position_pct`, `require_stop`; amounts are in the account's currency even if the key says usd).

## Steps

1. When the user reports a fill (often a screenshot of the broker app), log it with `open` or
   `close`: name, ISIN, number, price, time, fees if shown. For a turbo use `--kind turbo` and
   the turbo's own price, and the stop on the turbo's price if one was set with the buy.
2. When a stop is set or moved, log it with `stop`. A stop moved away from the price is recorded
   as a broken rule.
3. Read the `RULE:` lines out plainly when a new trade breaks a limit, without drama and
   without changing the limit.
4. On "how am I doing": run `stats`, give the win rate, the average win against the average loss,
   the profit factor, the result after tax, and the broken rules. Say which rule breaks
   repeat. If the user is ahead because of one rule-breaking trade, say that too.
5. Reply in the user's language.

## The numbers

- Profit per sale = (sale price - buy price) x number - sale fees - the buy fee's share.
- Profit factor = sum of wins / sum of losses. Above 1 makes money, before tax.
- Risk at entry = number x (buy price - stop logged with the buy) + fees. A turbo with no stop
  logged with the buy risks its whole cost: the knock-out or a gap can take all of it.
- Tax (estimate): 25 % Abgeltungsteuer + 5.5 % Soli on it = 26.375 %; with church tax 8 % or 9 %:
  27.82 % or 27.99 %. The year's gains and losses are netted, the Sparer-Pauschbetrag (1,000 EUR,
  2,000 EUR joint) comes off first. Losses from selling shares only offset gains from shares.
  Turbo losses offset other capital gains (the 20,000 EUR cap on Termingeschaeft losses was
  abolished in December 2024). The broker withholds the real tax.

## Rules

- Log what happened, at the price that filled, not the price that was hoped for.
- Never delete or edit a past trade to make the score look better. A wrong entry is fixed by
  closing it at the right price and saying so in `--note`.
- The tax line is an estimate for a private investor in Germany, not tax advice.

## What it never does

It never places an order, never changes a limit, and never calls a trade good because it won.

## Safety

- Education and tooling, not financial advice, and not tax advice.
- Nothing in this pack places an order except trader-broker, and only after the user's explicit yes
  for that one order.
