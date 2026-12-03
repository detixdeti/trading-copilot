# Auftrag: Trading Copilot – Web-App (lokal, mit Live-Kursen)

Das Projekt heißt **Trading Copilot**: Claude-Plugin (`skills/`) + Web-App (`app/`). Es analysiert, zeichnet und warnt,
platziert aber nie Orders. Benenne in README, `pyproject.toml`, `package.json` und Seitentitel alles auf
"Trading Copilot" um (der Plugin-Name in `.claude-plugin/plugin.json` darf `trading-copilot` werden; Hinweis auf das
Original Jakeschincariol/day-trader-skill und die MIT-Lizenz bleiben).

Baue im Repo eine lokale Web-App im Stil von TradingView, die Linien und Signale
selbst berechnet und einzeichnet. Jede Ebene lässt sich per Schalter (Toggle) ein- und ausblenden.
Sprache der Oberfläche: Deutsch. Alle Beträge und Kurse in EURO, auch bei US-Aktien.

## Vorgehen (wichtig)

1. **Zuerst den Agenten `architekt` aufrufen** (`.claude/agents/architekt.md`). Er liest das Repo und
   schreibt `docs/ARCHITEKTUR.md`: Ordnerstruktur, Datenfluss, API-Endpunkte, Datenquellen,
   Caching, Indikator-Logik, Teststrategie, Phasenplan. Noch keinen Code schreiben.
2. Mir den Plan kurz zusammenfassen und auf mein OK warten.
3. Dann Phase für Phase bauen. Nach jeder Phase: Tests laufen lassen, App starten, kurz zeigen, was geht.
   Nach jeder Phase den `architekt` prüfen lassen, ob der Code noch zum Plan passt.
4. Kleine Commits mit klaren Nachrichten auf einem eigenen Branch `chart-app`.

## Was es schon gibt (wiederverwenden, nicht neu schreiben)

- `skills/trader-turbo/turbo.py`: Echtzeitkurse von Lang & Schwarz (`live_price`), Turbo-Daten von
  Börse Frankfurt und onvista (`get_turbo`), EUR/USD-Kurs (`Source().fx("USD")`), Knock-out-Rechnung.
- `skills/trader-trade/`: Eröffnungsspanne (9:00–9:15 Xetra, 9:30–9:45 New York), Ausbruchsregel.
- `skills/trader-briefing/ideas.py`: Ideen-Urteil mit Punkten, Gründen, 2-Jahres-Rückblick, News.
- `skills/trader-journal/journal.py` und `trader/journal.json`: meine offenen Trades.
- Alles ist Python-Standardbibliothek. Diese Module importieren, nicht kopieren.

## Techstack (fest, nicht neu diskutieren)

| Teil | Wahl |
|---|---|
| Backend | Python 3.12+, **FastAPI** + **uvicorn**, Ordner `app/backend/` |
| Python-Pakete | **uv** (`pyproject.toml`, `uv sync`, `uv run`) |
| Frontend | **TypeScript + React + Vite**, Ordner `app/frontend/` |
| Charts | **TradingView Lightweight Charts** (Apache 2.0), aktuelle stabile Version fest pinnen, TradingView-Hinweis im Chart lassen |
| Design | **Tailwind CSS**, dunkles Design, mobil zuerst (iPhone-Breite 390 px muss gut aussehen) |
| Live-Kurse | **Server-Sent Events (SSE)**, alle 5–10 s, nur in den Handelszeiten (L&S 7:30–23:00) |
| Cache/Speicher | **SQLite** (eine Datei `app/data/cache.db`): Tageskerzen 1x am Tag, 5-Min-Kerzen 1x pro Minute |
| Tests | **pytest** (Backend), **Vitest** (Frontend), keine Netzwerkaufrufe in Tests |
| Start | `make dev` startet Backend und Frontend zusammen; App unter `http://localhost:5173` |
| Später | Zugriff vom Handy unterwegs über **Tailscale** (nicht öffentlich ins Internet stellen) |

- Indikatoren im Backend berechnen (testbar), das Frontend zeichnet nur.
- Der Architekt plant innerhalb dieses Stacks. Weicht er ab, nur mit klarem Grund und nach meinem OK.

## Datenquellen (alle kostenlos, inoffiziell)

- Lang & Schwarz: Echtzeit für deutsche und US-Aktien in EUR (7:30–23:00).
- Yahoo: Tageskerzen (2 Jahre) und 5-Min-Kerzen (5 Tage), Xetra etwa 15 Min verzögert.
- onvista / Börse Frankfurt: Turbos.
- Eine Schicht `datasource`, damit später ein bezahlter Anbieter (z. B. EODHD) eingesteckt werden kann.

## Funktionen (jede Ebene als Toggle, Zustand im Browser merken)

1. Suche nach Aktie (Name, Kürzel, ISIN), Watchlist, Zeitraum: 5 Min / 15 Min / 1 Tag / 1 Woche.
2. Kerzen + Volumen, Kurse in EUR (US-Aktien mit aktuellem EUR/USD umrechnen).
3. Gleitende Durchschnitte 20/50/200 mit Markern bei Kreuzungen (Golden/Death Cross).
4. Bollinger-Bänder, RSI-Fenster unter dem Chart.
5. Unterstützung/Widerstand automatisch (Pivot-Hochs/-Tiefs zu Zonen bündeln, stärkste 3–5 zeigen).
6. Trendlinien automatisch (über die letzten Swing-Tiefs/-Hochs, mit Anzahl Berührungen).
7. 20-Tage-Ausbruchskanal (Donchian) mit Pfeilen bei Ausbrüchen.
8. Eröffnungsspanne im 5-Min-Chart (Hoch/Tief/Mitte) und Ausbruchssignal wie im Plugin.
9. Stop-Vorschlag: 2 x ATR unter dem Kurs, als Linie.
10. Meine Trades aus `trader/journal.json`: Einstieg, Stop, Einstand und Knock-out als Linien
    (bei Turbos auf den Aktienkurs umgerechnet), dazu Gewinn/Verlust live in EUR.
11. Ideen-Box: Urteil von `ideas.py` mit Gründen, Rückblick und den neuesten Schlagzeilen.
12. Strategie-Panel: eine Strategie wählen (z. B. Eröffnungs-Ausbruch, 20-Tage-Ausbruch, MA-Kreuzung),
    Signale im Chart markieren und einen einfachen Backtest der letzten 2 Jahre zeigen
    (Trefferquote, Schnitt, schlechtester Fall), ohne Orders.
13. Alarm im Browser, wenn ein Stop, KO-Abstand < 10 % oder ein Ausbruch erreicht wird.

## Regeln

- Nie Orders platzieren, keine Broker-Logins, keine Passwörter oder Schlüssel im Code.
- Keine Kauf- oder Verkaufsempfehlungen formulieren. Signale heißen „Regel erfüllt“, mit Fußzeile:
  „Regel-Auswertung, keine Prognose und keine Anlageberatung“.
- Datenquellen nicht überlasten (Cache, Pausen, bei Fehler 429 zurückhalten).
- Tests mit `pytest` für jede Indikator-Funktion, mit festen Testdaten (keine Netzwerkaufrufe in Tests).
- Am Ende: `README` mit Start-Anleitung, Screenshot-Beschreibung und bekannten Grenzen.

## Phasen (der Architekt kann sie anpassen)

1. Backend-Gerüst, Datenschicht mit Cache, Endpunkt für Kerzen in EUR, einfacher Chart.
2. Indikatoren 3–9 mit Tests und Toggles.
3. Journal-Linien, Live-Kurs, Ideen-Box.
4. Strategie-Panel mit Backtest, Alarme, Feinschliff fürs Handy.