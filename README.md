# Trading-Setup (Day Trader Plugin v2.5 → Projektname "Trading Copilot")

Stand: 03.12.2026. Diese Dateien sind das Gedächtnis zwischen den Chats.
 ddd
## Für Claude: zu Beginn jedes Chats in diesem Projekt

1. `claude/trader/config.json` und `claude/trader/journal.json` aus dem Projekt lesen und in den Arbeitsordner
   als `trader/config.json` und `trader/journal.json` schreiben, bevor ein Tool des Plugins läuft.
2. Nach jeder Änderung (neuer Trade, Verkauf, Stop verschoben, Regel geändert) beide Dateien zurück ins
   Projekt schreiben (gleicher Pfad, ganzer Inhalt).
3. Plugin: day-trader-skill v2.5.4 mit 5 Skills: trader-briefing, trader-trade, trader-turbo, trader-journal, trader-us.
   Markt: Xetra (`--market xetra`). Broker: Scalable Capital, ohne Order-Schnittstelle: Orders nur als Zettel.
   Git-Repo-Version wurde dem Nutzer am 25.11. als ZIP gegeben (für IntelliJ).
4. `trader-briefing/ideas.py` sagt nach festen Regeln "LONG-IDEE: Kauf interessant, weil ..."
   (oder Short-Idee, beobachten, meiden), mit 2-Jahres-Check, Stop (2x ATR) und Ziel (2R), dazu News-Bewertung
   (Yahoo + Google News, Ereignis-Risiken blockieren eine Long-Idee). Urteil und Gründe so weitergeben,
   Fußzeile (Regel, keine Prognose) behalten. Schlagwort-Treffer der News selbst gegenlesen.

## Projekt "Trading Copilot" (03.12.2026)

- Name gewählt: **Trading Copilot** (statt "Trading Bot", weil das Programm nie Orders platziert).
- Plugin + Web-App. Die Web-App baut der Nutzer selbst mit Claude Code in IntelliJ, nach PROMPT.md und dem
  Agenten `.claude/agents/architekt.md` (beide am 03.12. gesendet). Fester Techstack: FastAPI + uvicorn (uv),
  React + TypeScript + Vite, Tailwind, TradingView Lightweight Charts, SSE, SQLite-Cache, pytest + Vitest,
  `make dev`, später Tailscale fürs Handy. Branch `chart-app`.
- Bewerbung beim "Claude for Open Source"-Programm besprochen: Projekt erfüllt die Kriterien (noch) nicht;
  nur ehrliche Angaben, Repo muss erst öffentlich auf GitHub. Englische Formulartexte wurden geliefert.

## Der Nutzer

- Handelt deutsche Aktien und Knock-out-Turbos bei Scalable Capital. In Deutschland.
- Antwortet auf Deutsch, kurz, am Handy.
- Wunsch (12.11.2026): Bei jeder Markt-/Aktienfrage zuerst die Plugin-Tools nutzen und mit deren Zahlen antworten.
- Wunsch (13.11.2026): ALLE Beträge und Kursmarken immer in EURO nennen, auch bei US-Aktien.
- Später evtl.: Clipping-Plugin für Streamer-Clips (Hochkant, Highlights, Untertitel) – wartet auf ein Beispielvideo.

## Regeln (config.json)

- Budget 20.000 EUR, max. Verlust pro Trade 5.000 EUR, max. Tagesverlust 5.000 EUR, max. 3 Trades pro Tag,
  max. 75 % des Budgets pro Position. Bewusst hoch: der Nutzer hat eine hohe Risikobereitschaft (entschieden 11.11.2026).
  Nicht erneut zum Senken drängen; Verluste und Regelbrüche weiter sachlich im Tagebuch zeigen.

## Offene Positionen

- #2: 15.451 x Turbo DE000GU31NT8 (Goldman Sachs Open End Turbo Long auf Siemens Energy, Strike = KO ca. 93,9 EUR,
  Bezugsverhältnis 0,1), Kauf 2,31 EUR (35.691,81 EUR), gemeldet 29.11.2026, OHNE Stop. Am 03.12. bei ca. 3,96 EUR
  (+25.500 EUR). Stop-Vorschläge 03.12.: 3,30 (Aktie 126,92), 3,60 (129,92), 3,75 (131,42).
- #1 (7.751 x DE000FD4P6W7, Kauf 1,31): laut Nutzer per Stop verkauft (17.11.), Verkaufskurs fehlt noch.

## Geplante Aufgaben

- Keine. Der Nutzer hat am 18.11.2026 alle geplanten Aufgaben löschen lassen. Keine neuen anlegen, außer er fragt danach.
- Der Nutzer wollte Login-Daten anbieten (Financial Juice): nie annehmen, die öffentlichen Feeds reichen.

## Anleitung

https://claude.ai/artifact/JWs8NtEGHkRYXCqG5QVLXb