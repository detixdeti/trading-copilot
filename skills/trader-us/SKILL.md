---
name: trader-us
description: 'US-only extras of the Day Trader pack: the order executor for Alpaca (paper by default, never without the user''s explicit yes; Interactive Brokers notes), price alerts with NYSE hours (stop, target, flat by the close, the opening bell), the earnings analyst reading a US company''s SEC EDGAR filings (revenue, margins, EPS, quarter by quarter), and the Pelosi tracker for the stock trades Congress discloses. Use when the user says "place the order", "connect Alpaca", "paper trading", "alert me when", "watch my stop", "is the market open", "analyze the earnings", "check the 10-Q", "what is Pelosi buying", "Congress trades".'
argument-hint: "[broker|alerts|analyst|pelosi]"
---

# trader-us

Four tools for US stocks. German stocks and turbos are not covered here: the user's broker app
places those orders, `/trader-turbo` prepares the ticket.

| tool | what | details |
| --- | --- | --- |
| `ticket.py` | order tickets for Alpaca, the user's yes, fills, flatten | `reference/broker.md` |
| `alerts.py` | price alerts and NYSE hours | `reference/alerts.md` |
| `facts.py` | a company's reported numbers from SEC EDGAR | `reference/analyst.md` |
| `ptr.py` | Congress's Periodic Transaction Reports | `reference/pelosi.md` |

`` is this skill's folder. Read the tool's reference file before its first run
in a conversation: it has every flag and rule. The SEC tools need `"sec_user_agent": "Name email"`
in `trader/config.json` or `SEC_USER_AGENT`.

```bash
python3 "${CLAUDE_SKILL_DIR}/ticket.py" show
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --from-plan
python3 "${CLAUDE_SKILL_DIR}/facts.py" TSLA
python3 "${CLAUDE_SKILL_DIR}/ptr.py" index --member pelosi
```

## Rules

- An order reaches the market only after three gates, every time: `/trader-trade` risk check
  passed that exact order today, the user typed an explicit yes for that one order in the chat,
  and the user clicked Allow once on Claude's own card (order tool set to "Needs approval").
- Broker keys live in environment variables or the Claude Desktop config, never in the chat.
- Congress's disclosures are public and late (up to 45 days): not inside information.

## Safety

- Education and tooling, not financial advice. Paper trading by default.
- Day trading loses most people money.
