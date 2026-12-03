# Architektur: Trading Copilot

Stand: 03.12.2026 · Autor: Architekt · Status: **Freigegeben** (Antworten 03.12.2026)

---

## 1. Ziel

Eine lokale Web-App im Stil von TradingView zeigt Kerzen-Charts deutscher und US-Aktien, alle Kurse in Euro.
Das Backend berechnet Linien, Zonen und Signale (Durchschnitte, Bollinger, RSI, Unterstützung/Widerstand,
Trendlinien, Ausbruchskanal, Eröffnungsspanne, ATR-Stop, eigene Trades aus dem Journal); das Frontend zeichnet sie nur und jede Ebene lässt sich per Schalter ein- und ausblenden.
Live-Kurse von Lang & Schwarz kommen per SSE, Alarme erscheinen im Browser, und ein Strategie-Panel zeigt einen einfachen Rückblick ohne jede Order.

**Ausdrücklich NICHT gebaut:**

- Keine Orders, kein Broker-Anschluss, kein Import von `trader-us/ticket.py` oder `trader-trade/check.py`.
- Keine Logins, keine Benutzerkonten, keine Passwörter, keine API-Schlüssel im Code oder in Konfigurationsdateien.
- Keine Kauf- oder Verkaufsempfehlungen. Signale heißen „Regel erfüllt“. Jede Ansicht hat die Fußzeile
  „Regel-Auswertung, keine Prognose und keine Anlageberatung“.
- Kein Schreiben in `trader/journal.json` oder `trader/config.json` (nur lesen).
- Der Ordner `trader/` steht in `.gitignore` und bleibt privat (Journal, Config).
- Kein öffentlicher Zugang aus dem Internet (später nur über Tailscale).
- Keine bezahlten Datenquellen (die Schnittstelle erlaubt sie später).

---

## 2. Was aus `skills/` wiederverwendet wird

Die Module sind reine Standardbibliothek und haben einen `if __name__ == "__main__"`-Schutz. Sie werden
**importiert, nicht kopiert**. Die Ordnernamen haben Bindestriche (`trader-turbo`), deshalb lädt
`app/backend/skills_bruecke.py` sie per `importlib.util.spec_from_file_location`.

| Modul | Was die App nutzt | Anpassung / Vorsicht |
|---|---|---|
| `trader-turbo/turbo.py` | `Source` (HTTP mit 1× Wiederholung bei 429), `Source.ls_search`, `Source.ls_chart`, `Source.yahoo_search`, `Source.fx`, `ls_id_for`, `ls_utc`, `get_turbo`, `turbo_value`, `underlying_at`, `und_price`, `ko_distance`, `five_minute_closes` | `live_price()` macht **3 Anfragen** pro Aufruf (Xetra-Quote, L&S-Suche, L&S-Chart). Für den 10-s-Takt zu viel: die App merkt sich die L&S-ID in SQLite und ruft nur `Source.ls_chart` auf. `Source.get` wird in einer Unterklasse über die Drossel (Abschnitt 5.4) geleitet. |
| `trader-trade/entry.py` | `yahoo_get` (query2→query1, 429-Pause), `parse_chart`, `evaluate` (Eröffnungsspanne + Ausbruch) | **Globaler Zustand:** `set_market("xetra")` ändert Modul-Konstanten und ersetzt `sys.stdout`/`sys.stderr` durch einen Umschreiber (`$` → `EUR`). Lösung: die Brücke lädt `entry.py` **zweimal** unter den Namen `entry_us` und `entry_xetra`, ruft `set_market("xetra")` nur auf der zweiten Kopie auf und stellt danach `sys.stdout`/`sys.stderr` sofort wieder her. Nie `set_market` pro Anfrage aufrufen. `chart_path`/`yahoo_symbol` nicht nutzen (hängen am globalen Markt), Pfad selbst bauen. |
| `trader-trade/exit.py` | nur zum Abgleich in Tests (`atr_of`) | Gleiches Globalzustands-Problem, deshalb in der App nicht importiert. |
| `trader-trade/check.py` | nichts | Order-Prüfung, nicht Teil der App. |
| `trader-briefing/ideas.py` | `analyse`, `Source` (mit `offline=` für Tests), `parse_daily`, `rsi`, `atr` (zum Abgleich) | **Urteils-Texte** wie „LONG-IDEE: Kauf interessant“ verstoßen gegen die Regel „keine Empfehlung“. `app/backend/ideen.py` übersetzt `verdict`/`side` in neutrale Texte (Abschnitt 6.6). Das Feld `plan` heißt in der App „Regel-Stop / Regel-Ziel“. |
| `trader-journal/journal.py` | `load`, `held`, `realized`, `risk_at_entry` | Nur lesen. Pfad aus `TRADER_DIR` (Standard `<repo>/trader`). Datei fehlt heute noch: dann leere Liste, kein Fehler. |

Die Indikator-**Reihen** (eine Zahl pro Kerze) gibt es in den Skills nicht (`ideas.sma/rsi/atr` liefern nur
den letzten Wert, `turbo.swing_points` arbeitet auf Tupeln). Sie werden neu in `app/backend/indikatoren/`
geschrieben. Ein Test prüft, dass der letzte Wert gleich `ideas.rsi` bzw. `ideas.atr` ist. So gibt es keine zwei abweichenden Formeln.

---

## 3. Ordnerstruktur

```
trading-bot/
├── Makefile                      make setup | make dev | make test | make fixtures
├── pyproject.toml                uv-Projekt: fastapi, uvicorn, tzdata; dev: pytest, httpx
├── uv.lock                       von uv erzeugt, eingecheckt
├── .gitignore                    app/data/, node_modules/, .venv/
├── docs/ARCHITEKTUR.md           dieses Dokument
├── skills/                       unverändert (Quelle für Imports)
├── trader/                       Nutzerdaten, in .gitignore (journal.json, config.json), nur gelesen
│
├── app/
│   ├── __init__.py
│   ├── data/                     cache.db (SQLite, nicht eingecheckt)
│   │
│   ├── backend/
│   │   ├── __init__.py
│   │   ├── main.py               FastAPI-App: Router einhängen, CORS für localhost:5173, Abhängigkeiten (DataSource, Uhr)
│   │   ├── config.py             Pfade (REPO, TRADER_DIR, CACHE_DB), Takt Live (10 s), TTLs, Drossel-Werte; alles per Umgebungsvariable überschreibbar
│   │   ├── skills_bruecke.py     lädt turbo, ideas, journal, entry_us, entry_xetra per importlib; stellt sys.stdout wieder her
│   │   ├── modelle.py            Pydantic-Modelle für alle Antworten (Kerze, Linie, Zone, Marker, LiveKurs, ...)
│   │   ├── zeit.py               zoneinfo-Helfer: Börse → Zeitzone, Sitzungszeiten, L&S-Handelszeit 7:30–23:00, Uhr-Abhängigkeit (für Tests ersetzbar)
│   │   ├── instrumente.py        Instrument (isin, yahoo, name, boerse, waehrung); Zuordnung ISIN ↔ Yahoo-Kürzel ↔ L&S-ID, in SQLite gemerkt
│   │   ├── aggregation.py        5 Min → 15 Min, Tag → Woche, heutige Tageskerze aus 5-Min-Kerzen
│   │   ├── waehrung.py           in_eur(kerzen, fx), GBp/GBX-Sonderfall (÷100)
│   │   │
│   │   ├── datasource/
│   │   │   ├── __init__.py
│   │   │   ├── basis.py          Protokoll DataSource, Datentypen, Fehler (QuelleFehlt, Gedrosselt)
│   │   │   ├── drossel.py        Mindestabstand je Host + Sperre nach HTTP 429 (Backoff)
│   │   │   ├── cache.py          SQLite: Tabellen, lesen/schreiben mit TTL, „veraltet“-Rückfall
│   │   │   ├── yahoo.py          YahooQuelle: Kerzen 1d/2y, 5m/5d, 5m/60d, FX, Suche (über entry.yahoo_get + turbo.Source)
│   │   │   ├── langschwarz.py    LsQuelle: Live-Kurs per ISIN (turbo.Source.ls_chart), L&S-ID-Suche
│   │   │   ├── boerse_ffm.py     TurboQuelle: Turbo-Stammdaten über turbo.get_turbo (Börse Frankfurt, sonst onvista)
│   │   │   ├── standard.py       StandardQuelle: setzt Yahoo + L&S + Turbo zusammen, Cache davor, rechnet in EUR um
│   │   │   └── fake.py           FakeQuelle: feste Kerzen und Kurse im Speicher (Tests, APP_FAKE=1 für Offline-Entwicklung)
│   │   │
│   │   ├── indikatoren/
│   │   │   ├── __init__.py       berechne_ebenen(kerzen, zeitraum, tageskerzen) → alle Ebenen auf einmal
│   │   │   ├── gleitend.py       SMA-Reihe, Kreuzungen (Golden/Death Cross)
│   │   │   ├── bollinger.py      Bollinger-Bänder
│   │   │   ├── rsi.py            RSI nach Wilder
│   │   │   ├── atr.py            True Range, ATR-Reihe, Stop-Vorschlag 2×ATR
│   │   │   ├── pivots.py         Swing-Hochs/-Tiefs (gemeinsam für Zonen und Trendlinien)
│   │   │   ├── zonen.py          Unterstützung/Widerstand: Pivots bündeln, stärkste 3–5
│   │   │   ├── trendlinien.py    Trendlinien über Swing-Tiefs/-Hochs, Berührungen zählen
│   │   │   ├── donchian.py       20er-Ausbruchskanal, Pfeile bei Ausbruch
│   │   │   └── eroeffnung.py     Eröffnungsspanne + Ausbruchssignal (ruft entry_us/entry_xetra.evaluate)
│   │   │
│   │   ├── strategien/
│   │   │   ├── __init__.py       Liste der Strategien mit Namen und Parametern
│   │   │   ├── signale.py        Signale je Strategie (orb, ausbruch20, ma_kreuz)
│   │   │   └── backtest.py       Rückblick: Einstieg, Ausstieg, Kennzahlen
│   │   │
│   │   ├── journal_linien.py     liest trader/journal.json, rechnet Turbo-Preise auf den Aktienkurs um, Gewinn/Verlust live
│   │   ├── ideen.py              ruft ideas.analyse mit gedrosselter, gecachter Quelle; übersetzt Urteil in neutrale Texte
│   │   ├── alarme.py             reine Funktion: prüft Kurs gegen Stop, KO-Abstand, Ausbruch; merkt bereits gemeldete
│   │   ├── live.py               ein Abfrage-Task je ISIN, verteilt Kurse an alle SSE-Abonnenten
│   │   │
│   │   └── routen/
│   │       ├── __init__.py
│   │       ├── status.py         GET /api/status
│   │       ├── suche.py          GET /api/suche
│   │       ├── watchlist.py      GET/PUT /api/watchlist
│   │       ├── chart.py          GET /api/chart (Kerzen + alle Ebenen)
│   │       ├── journal.py        GET /api/journal
│   │       ├── ideen.py          GET /api/ideen
│   │       ├── strategie.py      GET /api/strategie
│   │       └── live.py           GET /api/live (SSE)
│   │
│   └── frontend/
│       ├── package.json          Versionen exakt gepinnt (ohne ^ und ~)
│       ├── package-lock.json
│       ├── index.html            lang="de", viewport für Handy
│       ├── vite.config.ts        Proxy /api → http://127.0.0.1:8000; Vitest-Einstellungen (Tests unter tests/app/frontend)
│       ├── tailwind.config.ts    dunkles Farbschema
│       ├── postcss.config.js
│       ├── tsconfig.json
│       └── src/
│           ├── main.tsx          Einstieg
│           ├── App.tsx           Layout (Desktop: Seitenleiste; Handy: Tabs unten)
│           ├── index.css         Tailwind-Basis
│           ├── api/
│           │   ├── typen.ts      TypeScript-Typen passend zu modelle.py
│           │   ├── client.ts     fetch-Wrapper je Endpunkt, deutsche Fehlermeldungen
│           │   └── live.ts       EventSource-Hook useLiveKurs(isins), Neuverbindung
│           ├── zustand/
│           │   ├── schalter.ts   Ebenen-Toggles + Zeitraum + letzte Aktie in localStorage (versionierter Schlüssel)
│           │   └── alarmGedaechtnis.ts  welche Alarme heute schon gezeigt wurden
│           ├── chart/
│           │   ├── ChartBereich.tsx   erzeugt den Chart, Bereiche (Hauptchart, Volumen, RSI), Größenanpassung
│           │   ├── zeitformat.ts      Achsen- und Tooltip-Zeit in Europe/Berlin bzw. America/New_York
│           │   └── ebenen/            je Ebene eine Datei: zeichne(chart, daten) → aufraeumen()
│           │       ├── kerzen.ts      Kerzen + Volumen
│           │       ├── gleitend.ts    MA 20/50/200 + Kreuzungs-Marker
│           │       ├── bollinger.ts
│           │       ├── rsi.ts         eigener Bereich (Pane) mit 30/70-Linien
│           │       ├── zonen.ts       je Zone zwei Preislinien
│           │       ├── trendlinien.ts
│           │       ├── donchian.ts
│           │       ├── eroeffnung.ts
│           │       ├── stop.ts
│           │       ├── journal.ts
│           │       └── strategie.ts   Signal-Marker
│           ├── komponenten/
│           │   ├── Suche.tsx          Name, Kürzel oder ISIN
│           │   ├── Watchlist.tsx      Liste mit Live-Kurs
│           │   ├── ZeitraumWahl.tsx   5 Min / 15 Min / 1 Tag / 1 Woche
│           │   ├── EbenenSchalter.tsx Toggles mit Hinweis „zu wenig Daten“
│           │   ├── KursKopf.tsx       Name, Live-Kurs EUR, Änderung, Quelle, „veraltet“-Hinweis
│           │   ├── JournalBox.tsx     offene Trades, Gewinn/Verlust live
│           │   ├── IdeenBox.tsx       Regel-Auswertung, Gründe, Rückblick, Schlagzeilen
│           │   ├── StrategiePanel.tsx Strategie wählen, Kennzahlen
│           │   ├── AlarmBanner.tsx    Hinweis im Seitenkopf + Browser-Benachrichtigung
│           │   └── Fusszeile.tsx      „Regel-Auswertung, keine Prognose und keine Anlageberatung“
│           └── alarme/
│               └── benachrichtigung.ts  Notification-API, Erlaubnis einholen, Ton
│
└── tests/
    └── app/
        ├── conftest.py               sperrt jeden Netzwerkzugriff (socket), stellt FakeQuelle + feste Uhr bereit
        ├── fixtures/                 gespeicherte Antworten (Yahoo, L&S, Börse Frankfurt, News-RSS), journal-Beispiel
        │   └── aufnehmen.py          einmaliges Skript (von Hand, nicht in Tests) zum Aufnehmen der Fixtures
        ├── backend/
        │   ├── test_gleitend.py
        │   ├── test_bollinger.py
        │   ├── test_rsi.py
        │   ├── test_atr.py
        │   ├── test_pivots.py
        │   ├── test_zonen.py
        │   ├── test_trendlinien.py
        │   ├── test_donchian.py
        │   ├── test_eroeffnung.py
        │   ├── test_aggregation.py
        │   ├── test_zeit.py           Sommerzeit-Wechsel EU/US
        │   ├── test_waehrung.py
        │   ├── test_cache.py          TTL, „veraltet“-Rückfall
        │   ├── test_drossel.py        429-Sperre, Backoff
        │   ├── test_skills_bruecke.py zwei entry-Kopien, sys.stdout unverändert
        │   ├── test_journal_linien.py
        │   ├── test_ideen.py          neutrale Texte, kein „Kauf“ im Ergebnis
        │   ├── test_alarme.py
        │   ├── test_backtest.py
        │   └── test_api_*.py          je Endpunkt eine Datei (status, suche, watchlist, chart, journal, ideen, strategie, live)
        └── frontend/
            ├── schalter.test.ts
            ├── zeitformat.test.ts
            ├── ebenen.test.ts         API-Daten → Serien-Daten (reine Funktionen)
            ├── alarmGedaechtnis.test.ts
            └── client.test.ts         Fehlerfälle mit gemocktem fetch
```

---

## 4. Datenfluss

```mermaid
flowchart LR
    subgraph Quellen
        Y[Yahoo<br/>Tag 2 J., 5 Min 5 T., EUR/USD]
        L[Lang & Schwarz<br/>Echtzeit EUR 7:30–23:00]
        F[Börse Frankfurt / onvista<br/>Turbo-Stammdaten]
        N[Yahoo-RSS / Google News]
    end
    D[Drossel<br/>Abstand + 429-Sperre]
    C[(SQLite-Cache<br/>app/data/cache.db)]
    S[StandardQuelle<br/>Umrechnung in EUR]
    I[Indikatoren<br/>+ Strategien + Journal-Linien]
    A[FastAPI<br/>/api/...]
    P[Live-Task je ISIN<br/>alle 10 s] 
    UI[React + Lightweight Charts]

    Y & L & F & N --> D --> C --> S --> I --> A -->|JSON| UI
    L --> D --> P -->|SSE /api/live| UI
    J[trader/journal.json] --> I
```

Regel: **Netzwerk nur in `app/backend/datasource/` und in `ideen.py` (über die gedrosselte `ideas.Source`).**
Indikatoren, Strategien, Alarme und Routen sind reine Rechenlogik ohne Netzwerk.

---

## 5. Datenschicht

### 5.1 Instrument

Primärschlüssel ist die **ISIN**, weil L&S und das Journal mit ISINs arbeiten.

```python
@dataclass(frozen=True)
class Instrument:
    isin: str            # "DE0007164600"
    yahoo: str           # "SAP.DE" oder "NVDA"
    name: str            # "SAP SE"
    boerse: str          # "xetra" | "us"   (bestimmt Sitzungszeiten, Zeitzone, Eröffnungsspanne)
    waehrung: str        # Währung der Yahoo-Kerzen: "EUR" | "USD" | ...
```

Zuordnung (in `instrumente.py`, Ergebnis dauerhaft in SQLite-Tabelle `instrumente`):
ISIN → Yahoo-Kürzel über `turbo.Source.yahoo_search(isin)`; deutsche ISIN (`DE…`) → Kürzel mit `.DE`, sonst
Heimatbörse (wie `turbo.yahoo_symbol_for(home=True)`). `boerse = "xetra"` wenn das Kürzel auf `.DE` endet, sonst `"us"`.
Andere Börsen (London, Paris) sind in Version 1 nicht vorgesehen: die Suche zeigt sie, der Chart sagt „Börse nicht unterstützt“.

### 5.2 Schnittstelle `DataSource`

```python
class DataSource(Protocol):
    def kerzen(self, inst: Instrument, intervall: Literal["5m", "1d"],
               spanne: Literal["5d", "60d", "2y"]) -> KerzenSatz: ...
    def live_kurs(self, inst: Instrument) -> LiveKurs: ...
    def fx(self, waehrung: str) -> FxKurs: ...           # wie viele Einheiten 1 EUR kauft (EUR/USD ≈ 1,08)
    # zwei Hilfen, damit Suche und Journal ebenfalls über die Schnittstelle laufen (und im Test gefälscht werden):
    def suche(self, text: str) -> list[Instrument]: ...
    def turbo_daten(self, isin: str) -> dict: ...       # Ergebnis von turbo.get_turbo

@dataclass
class Kerze:
    t: int          # Beginn der Kerze, UTC, Unix-Sekunden
    tag: str        # Handelstag an der Börse, "2026-12-03" (für Tageskerzen maßgeblich)
    o: float; h: float; l: float; c: float; v: int

@dataclass
class KerzenSatz:
    kerzen: list[Kerze]     # älteste zuerst, ohne Lücken-Auffüllung
    waehrung: str           # nach StandardQuelle immer "EUR"
    fx: float | None        # benutzter Kurs (None bei EUR-Werten)
    stand: int              # Abrufzeit UTC
    veraltet: bool          # True = aus dem Cache nach Fehler/429

@dataclass
class LiveKurs:
    isin: str; preis: float; zeit: int; vortag: float | None
    quelle: str             # "Lang & Schwarz, Echtzeit"
    veraltet: bool
```

**Vertrag:** Alles, was `StandardQuelle` nach außen gibt, ist **in EUR**. Die Einzelquellen (`YahooQuelle`) dürfen
intern USD liefern und kennzeichnen das mit `waehrung`. Umgerechnet wird nur an einer Stelle: `waehrung.in_eur()`,
aufgerufen in `StandardQuelle`.

### 5.3 Umsetzungen

| Klasse | Methode | Quelle und Weg |
|---|---|---|
| `YahooQuelle` | `kerzen(…, "1d", "2y")` | `entry.yahoo_get("/v8/finance/chart/{sym}?range=2y&interval=1d")` → `ideas.parse_daily(json)` (setzt Handelstag mit `gmtoffset`, übernimmt den Live-Wert für heute) |
| | `kerzen(…, "5m", "5d"/"60d")` | `entry.yahoo_get(...)` → `entry.parse_chart(text)` (verwirft leere Kerzen) |
| | `fx(ccy)` | `turbo.Source.fx(ccy)` (Yahoo `EURUSD=X`) |
| | `suche(text)` | `turbo.Source.yahoo_search` + `turbo.Source.ls_search` (liefert ISIN und Namen) |
| `LsQuelle` | `live_kurs(inst)` | L&S-ID aus Tabelle `instrumente`, sonst einmal `turbo.ls_id_for`. Dann **nur** `turbo.Source.ls_chart(id)`; letzter Punkt = Preis, Zeit über `turbo.ls_utc`, Vortag aus `plotlines.previousDay`. L&S liefert auch US-Aktien in EUR, also keine Umrechnung. |
| `TurboQuelle` | `turbo_daten(isin)` | `turbo.get_turbo(src, isin)` (Börse Frankfurt, sonst onvista; enthält `fx` bei USD-Turbos) |
| `StandardQuelle` | alle | Cache-Lesen → bei Bedarf Einzelquelle → Cache-Schreiben → `in_eur`. 15-Min-/Wochen-Kerzen baut `aggregation.py` aus 5-Min-/Tageskerzen. |
| `FakeQuelle` | alle | Kerzen, Kurse, FX aus Python-Listen oder `tests/app/fixtures`; kein Netzwerk |

**Heutige Tageskerze:** Tageskerzen werden nur 1× am Tag geholt. Damit die letzte Tageskerze trotzdem aktuell ist, wird
die heutige Kerze aus den heutigen 5-Min-Kerzen gebildet (Cache 1 Minute) und angehängt bzw. ersetzt.

**EUR-Umrechnung bei US-Aktien (entschieden 03.12.2026):**

- **Historische Tageskerzen:** Der EUR/USD-Kurs des jeweiligen Handelstages (Yahoo `EURUSD=X`, Tageskerzen).
  Fehlt ein Tageskurs, wird der zuletzt bekannte Kurs verwendet. Gespeichert in Originaldaten (USD), umgerechnet beim Lesen.
- **5-Min-Kerzen:** Tageskurs des jeweiligen Handelstages (eine Zahl pro Tag, nicht pro 5-Min-Kerze).
- **Live-Kurs:** Aktueller EUR/USD-Kurs (L&S liefert US-Aktien bereits in EUR, kein Umrechnungsbedarf;
  für Echtzeitkurs-Berechnungen im Journal und Ideen gilt trotzdem der aktuelle FX-Kurs).
- **Anzeige:** Im Chart-Kopf wird klein angezeigt, mit welchem EUR/USD umgerechnet wurde (z. B. „EUR/USD 1,0842").
  Der Wert steht auch in jeder API-Antwort (`fx`).

Folge: historische EUR-Kurse spiegeln den damaligen Kurs wider; Indikatoren wie RSI auf EUR-Basis sind konsistent.

### 5.4 Drossel und Verhalten bei Fehlern / HTTP 429

`drossel.py` hält je Host (`finance.yahoo.com`, `ls-tc.de`, `boerse-frankfurt.de`, `onvista.de`, `news.google.com`) einen Zustand mit Sperre (Lock):

- **Mindestabstand** zwischen zwei Anfragen: Yahoo 0,5 s, L&S 1 s, Börse Frankfurt/onvista 1 s, News 1 s.
- **HTTP 429:** Die Skill-Funktionen warten schon einmal 5 s und wiederholen. Kommt danach wieder 429 (Fehlertext
  enthält „HTTP 429“), sperrt die Drossel den Host: 60 s, bei erneutem 429 doppelt so lang, höchstens 15 min.
  Nach einem Erfolg wird die Sperre zurückgesetzt. Während der Sperre geht **keine** Anfrage an diesen Host.
- **Fehler, Zeitüberschreitung oder Sperre:** `StandardQuelle` gibt den letzten Cache-Eintrag zurück, egal wie alt, mit
  `veraltet: true` und `stand`. Die Oberfläche zeigt „Daten von 14:02, Quelle gerade nicht erreichbar“.
- **Kein Cache-Eintrag vorhanden:** HTTP 503 mit deutscher Meldung, z. B.
  `{"fehler": "Yahoo antwortet gerade nicht (HTTP 429). Neuer Versuch ab 14:07."}`.
- Live-Kurs bei Fehler: letzter bekannter Kurs mit `veraltet: true`; nach 3 Fehlern in Folge verdoppelt der Live-Task seinen Takt (höchstens 60 s).
- FX nicht verfügbar und nie gecacht: US-Aktien liefern 503 (nie mit einem geratenen Kurs rechnen).

Umgesetzt durch Unterklassen, die nur den HTTP-Aufruf umhüllen: `GedrosselteTurboSource(turbo.Source)` überschreibt
`get`, `GedrosselteIdeenSource(ideas.Source)` überschreibt `_get`, Yahoo-Kerzen gehen über `drossel.rufe("yahoo", entry_us.yahoo_get, pfad)`.

### 5.5 Cache-Regeln (SQLite `app/data/cache.db`)

Tabellen:

```sql
CREATE TABLE antworten (schluessel TEXT PRIMARY KEY, abgerufen INTEGER, inhalt TEXT);   -- rohe JSON/RSS-Antworten
CREATE TABLE kerzen_5m (yahoo TEXT, t INTEGER, o REAL, h REAL, l REAL, c REAL, v INTEGER, waehrung TEXT,
                        PRIMARY KEY (yahoo, t));                                         -- wächst mit der Zeit
CREATE TABLE instrumente (isin TEXT PRIMARY KEY, yahoo TEXT, name TEXT, boerse TEXT, waehrung TEXT, ls_id TEXT);
CREATE TABLE watchlist (pos INTEGER PRIMARY KEY, isin TEXT UNIQUE);
```

| Daten | Gültig | Schlüssel / Tabelle |
|---|---|---|
| Tageskerzen 2 Jahre | bis Tageswechsel (Europe/Berlin) | `yahoo:1d:2y:{sym}` |
| 5-Min-Kerzen 5 Tage | 60 s; jede Antwort wird zusätzlich in `kerzen_5m` eingefügt | `yahoo:5m:5d:{sym}` |
| 5-Min-Kerzen 60 Tage (nur Strategie „orb”, erster Start) | bis Tageswechsel | `yahoo:5m:60d:{sym}` |
| EUR/USD aktuell | 10 min | `yahoo:fx:{ccy}` |
| EUR/USD Tageskurse (2 Jahre) | dauerhaft; täglich 1 neuer Eintrag | Tabelle `fx_tage (datum TEXT, ccy TEXT, kurs REAL, PRIMARY KEY (datum, ccy))` |
| Suche | 7 Tage | `suche:{text}` |
| ISIN → Yahoo / L&S-ID | dauerhaft | Tabelle `instrumente` |
| Turbo-Stammdaten | bis Tageswechsel (Open-End-Turbos verschieben Basis und KO täglich) | `turbo:{isin}` |
| Ideen (inkl. News) | 15 min | `ideen:{sym}` |
| Live-Kurs | nicht in SQLite, nur im Speicher des Live-Tasks | – |

Gespeichert wird immer in **Originalwährung**; die Umrechnung in EUR passiert beim Lesen (so wirken neue FX-Kurse sofort).
EUR/USD-Tageskurse werden beim ersten Start mit `EURUSD=X` für 2 Jahre geladen und danach täglich ergänzt.
Fehlt ein Tageskurs, wird der zuletzt bekannte Kurs eingesetzt (`waehrung.fx_fuer_tag(datum, ccy)`).
SQLite läuft im WAL-Modus, eine Verbindung pro Thread.

---

## 6. API

Basis `http://127.0.0.1:8000/api`, im Frontend über den Vite-Proxy als `/api`. Alle Beträge in EUR, Zeiten als
UTC-Unix-Sekunden (`t`) plus Handelstag (`tag`) bei Tageskerzen. Fehler immer als `{"fehler": "…"}` mit 4xx/5xx.
Synchrone Endpunkte (`def`), damit die blockierenden Skill-Aufrufe im Thread-Pool laufen.

### 6.1 `GET /api/status`

```json
{"version": "0.1.0", "zeit": 1796306400, "ls_handelszeit": true,
 "quellen": {"yahoo": {"gesperrt_bis": null}, "ls-tc.de": {"gesperrt_bis": 1796306760}},
 "journal_gefunden": false}
```

### 6.2 `GET /api/suche?q=sap`

```json
{"treffer": [
  {"isin": "DE0007164600", "yahoo": "SAP.DE", "name": "SAP SE", "boerse": "xetra", "waehrung": "EUR"},
  {"isin": "US8030542042", "yahoo": "SAP", "name": "SAP SE ADR", "boerse": "us", "waehrung": "USD"}
]}
```

### 6.3 `GET /api/watchlist` und `PUT /api/watchlist`

Die Watchlist liegt in SQLite, damit Rechner und Handy dieselbe Liste sehen (nur lokale Daten, keine Orders).

```json
{"eintraege": [{"isin": "DE0007164600", "yahoo": "SAP.DE", "name": "SAP SE", "boerse": "xetra"}]}
```
`PUT` erwartet `{"isins": ["DE0007164600", "US67066G1040"]}` und antwortet mit derselben Form wie `GET`.

### 6.4 `GET /api/chart?isin=DE0007164600&zeitraum=1d`

`zeitraum` ∈ `5m | 15m | 1d | 1w`. Liefert Kerzen und **alle** Ebenen auf einmal (Rechenaufwand gering);
die Schalter wirken nur im Frontend. Phase 1 liefert nur `kerzen`, `ebenen` kommt in Phase 2 dazu.

```json
{
  "instrument": {"isin": "DE0007164600", "yahoo": "SAP.DE", "name": "SAP SE", "boerse": "xetra",
                 "zeitzone": "Europe/Berlin"},
  "zeitraum": "1d", "waehrung": "EUR", "fx": null, "stand": 1796306400, "veraltet": false,
  "kerzen": [
    {"t": 1796169600, "tag": "2026-12-02", "o": 231.10, "h": 234.80, "l": 230.25, "c": 233.95, "v": 1834201},
    {"t": 1796256000, "tag": "2026-12-03", "o": 234.00, "h": 236.40, "l": 232.70, "c": 235.55, "v": 912344}
  ],
  "ebenen": {
    "ma": {"20": [null, 228.41], "50": [null, 224.90], "200": [null, 219.12],
           "kreuzungen": [{"t": 1790035200, "art": "golden", "text": "50 über 200"}],
           "hinweis": null},
    "bollinger": {"mitte": [null, 228.41], "oben": [null, 236.02], "unten": [null, 220.80], "hinweis": null},
    "rsi": {"werte": [null, 61.3], "hinweis": null},
    "zonen": [
      {"von": 238.10, "bis": 240.20, "art": "widerstand", "beruehrungen": 5, "staerke": 6.5},
      {"von": 221.40, "bis": 223.05, "art": "unterstuetzung", "beruehrungen": 4, "staerke": 5.0}
    ],
    "trendlinien": [
      {"art": "aufwaerts", "von": {"t": 1791244800, "preis": 212.30}, "bis": {"t": 1796256000, "preis": 229.85},
       "beruehrungen": 3, "gebrochen": false}
    ],
    "donchian": {"oben": [null, 236.40], "unten": [null, 219.70], "laenge": 20, "einheit": "Tage",
                 "ausbrueche": [{"t": 1796256000, "richtung": "hoch", "text": "Regel erfüllt: Schluss über 20-Tage-Hoch"}]},
    "eroeffnung": null,
    "stop": {"preis": 226.95, "atr": 4.30, "faktor": 2, "basis": "ATR(14) Tageskerzen",
             "text": "Stop-Vorschlag 2 × ATR unter dem Kurs"}
  },
  "fusszeile": "Regel-Auswertung, keine Prognose und keine Anlageberatung"
}
```

Reihen (`ma.20`, `rsi.werte`, …) sind genau so lang wie `kerzen`; `null` = noch nicht berechenbar.

Bei `zeitraum=5m`/`15m` ist `eroeffnung` gefüllt (ein Eintrag je Handelstag im Bild):

```json
"eroeffnung": [{"tag": "2026-12-03", "von": 1796284800, "bis": 1796315400, "spanne_ende": 1796285700,
                "hoch": 233.10, "tief": 231.45, "mitte": 232.28,
                "status": "triggered", "signal": {"t": 1796287200, "preis": 233.60, "richtung": "hoch",
                "text": "Regel erfüllt: 5-Min-Schluss über dem Hoch der Eröffnungsspanne"},
                "quelle": "Yahoo 5 Min, Xetra ca. 15 Min verzögert"}]
```

Bei US-Aktien zusätzlich `"waehrung": "EUR", "fx": 1.0842, "original_waehrung": "USD"`.

### 6.5 `GET /api/journal?isin=DE0007164600`

Ohne `isin`: alle offenen Trades. Mit `isin`: nur Trades, deren Aktie (bei Turbos der Basiswert) diese ISIN hat, mit Linien.

```json
{
  "gefunden": true,
  "trades": [
    {"id": 7, "name": "SAP Turbo Long", "art": "turbo", "seite": "long", "isin": "DE000FD4P6W7",
     "basiswert_isin": "DE0007164600", "stueck_offen": 500, "kaufkurs": 1.31,
     "linien": [
       {"art": "einstieg", "preis": 230.60, "text": "Einstieg (Turbo 1,31 €)"},
       {"art": "stop", "preis": 226.00, "text": "Stop (Turbo 0,85 €)"},
       {"art": "einstand", "preis": 230.62, "text": "Einstand inkl. Gebühren"},
       {"art": "knockout", "preis": 217.50, "text": "Knock-out"}
     ],
     "live": {"kurs_basiswert": 235.55, "wert_stueck": 1.80, "gewinn_eur": 245.00, "gewinn_prozent": 37.4,
              "ko_abstand_prozent": 7.7, "geschaetzt": true,
              "hinweis": "geschätzt aus Basiswert, ohne Spread des Emittenten"}}
  ]
}
```

Umrechnung Turbo → Aktienkurs: `turbo.underlying_at(t, turbo_preis)`; liegt der Basispreis in USD, danach `/ fx`.
Einstand: Kaufkurs + Kaufgebühren/Stück (bei Turbos danach umgerechnet). Knock-out: `t["barrier"]` (in EUR umgerechnet).
Live-Wert eines Turbos: `turbo.turbo_value(t, turbo.und_price(t, live))`. Trades ohne ISIN erscheinen in der Liste, aber ohne Linien („ISIN fehlt im Journal“).

### 6.6 `GET /api/ideen?isin=DE0007164600`

```json
{
  "symbol": "SAP.DE", "stand": "2026-12-03", "punkte": 5, "punkte_chart": 4, "punkte_news": 1,
  "urteil": "Long-Regel erfüllt (5 Punkte, Schwelle 4)",
  "gruende": [{"punkte": 2, "text": "Aufwärtstrend: Kurs über der 50- und 200-Tage-Linie"},
              {"punkte": -1, "text": "überkauft (RSI 76)"}],
  "rueckblick": {"signale": 23, "treffer_prozent": 60.9, "schnitt_prozent": 1.4, "schlechtester_prozent": -6.2,
                 "haltedauer_tage": 5},
  "regel_stop": 226.95, "regel_ziel": 252.75,
  "ereignis_risiken": [],
  "schlagzeilen": [{"titel": "SAP …", "quelle": "google", "zeit": "03.12. 09:14 UTC", "tags": []}],
  "fusszeile": "Regel-Auswertung, keine Prognose und keine Anlageberatung"
}
```

Bei US-Aktien rechnet `ideen.py` `regel_stop`/`regel_ziel` in EUR um.

### 6.7 `GET /api/strategie?isin=DE0007164600&name=ausbruch20&seite=long`

`name` ∈ `orb | ausbruch20 | ma_kreuz`, `seite` ∈ `long | short`.

```json
{
  "strategie": "ausbruch20", "titel": "20-Tage-Ausbruch", "zeitraum": "1d",
  "von": "2024-12-03", "bis": "2026-12-03",
  "regel": "Einstieg: Tagesschluss über dem Hoch der 20 Vortage. Ausstieg: Stop 2 × ATR(14) oder nach 5 Tagen zum Schluss.",
  "signale": [{"t": 1796256000, "richtung": "hoch", "text": "Regel erfüllt"}],
  "kennzahlen": {"anzahl": 18, "treffer_prozent": 55.6, "schnitt_prozent": 0.9, "bester_prozent": 8.1,
                 "schlechtester_prozent": -4.7},
  "hinweis": null,
  "fusszeile": "Regel-Auswertung, keine Prognose und keine Anlageberatung"
}
```

### 6.8 `GET /api/live?isins=DE0007164600,US67066G1040` (SSE)

`text/event-stream`. Ein Live-Task je ISIN fragt L&S alle **10 s** ab (einstellbar 5–10 s), nur Mo–Fr 7:30–23:00
Europe/Berlin und nur solange mindestens ein Browser zuhört. Mehrere Browser teilen sich einen Task.

```
event: kurs
data: {"isin":"DE0007164600","preis":235.55,"zeit":1796306410,"vortag":233.95,"aenderung_prozent":0.68,"quelle":"Lang & Schwarz, Echtzeit","veraltet":false}

event: alarm
data: {"isin":"DE0007164600","art":"ko_abstand","text":"KO-Abstand unter 10 % (7,7 %) bei Trade #7","preis":235.55,"schluessel":"ko:7:2026-12-03"}

event: status
data: {"markt":"geschlossen","naechster_start":"2026-12-04T07:30:00+01:00"}

: ping
```

- `: ping` alle 15 s, damit Proxys die Verbindung offen halten.
- Außerhalb der Handelszeit: einmal `status`, dann nur `ping`, **keine** Anfrage an L&S.
- Alarme (`alarme.py`, reine Funktion `pruefe(vorher, jetzt, ziele) → list[Alarm]`): Kurs kreuzt Journal-Stop;
  KO-Abstand < 10 %; Ausbruch aus der Eröffnungsspanne (aus 5-Min-Kerzen, die `turbo.five_minute_closes` aus den L&S-Punkten baut, nur abgeschlossene Kerzen);
  Kurs kreuzt Donchian-20-Hoch/-Tief. Jeder Alarm hat einen `schluessel` und kommt pro Tag nur einmal.
- Das Frontend nutzt `EventSource` mit automatischer Neuverbindung.

---

## 7. Indikatoren

Alle Funktionen sind rein: Eingabe Liste von `Kerze` (älteste zuerst, in EUR), Ausgabe Reihen gleicher Länge mit
`None`, wo nicht berechenbar. Gerechnet wird **über den Kerzen-Index, nicht über die Uhrzeit**: Nächte, Wochenenden,
Feiertage und fehlende Kerzen sind einfach „keine Kerze“, es wird nichts aufgefüllt.

| Ebene | Regel / Formel | Parameter | Randfälle |
|---|---|---|---|
| **MA 20/50/200** | `SMA_n[i] = Mittel(c[i-n+1..i])` | n = 20, 50, 200 | `None` für i < n−1. Hinweis „zu wenig Daten (x von n Kerzen)“, wenn keine einzige Zahl entsteht (z. B. MA200 im Wochenchart: 2 Jahre = ca. 104 Wochen). |
| **Golden/Death Cross** | `d = SMA50 − SMA200`; Golden bei Vorzeichenwechsel von ≤ 0 auf > 0, Death von ≥ 0 auf < 0. Bei d = 0 zählt das letzte Vorzeichen ≠ 0. | Paar 50/200 | Nur wo beide Werte da sind. Kein Marker auf der ersten berechenbaren Kerze. |
| **Bollinger** | Mitte = SMA20; Oben/Unten = Mitte ± 2 · σ (Standardabweichung der Grundgesamtheit, wie TradingView) | n = 20, k = 2 | `None` für i < 19; σ = 0 bei konstanten Kursen → Bänder = Mitte. |
| **RSI** | Wilder: erste Durchschnitte = einfaches Mittel der ersten 14 Gewinne/Verluste, danach `avg = (avg·13 + neu)/14`; `RSI = 100 − 100/(1 + G/V)` | n = 14; Linien 30/70 | `None` für i < 14. V = 0 und G > 0 → 100. **G = V = 0 → 50** (weicht bewusst von `ideas.rsi` ab, das dort 100 liefert; im Test dokumentiert). Letzter Wert = `ideas.rsi(closes)` (Abgleich-Test). |
| **ATR / Stop** | `TR = max(h−l, |h−c_vor|, |l−c_vor|)`; erste Kerze `h−l`; ATR = **einfaches** Mittel der letzten 14 TR (wie `ideas.atr` und `exit.atr_of`). Stop = Kurs − 2 · ATR (long). | n = 14, Faktor 2 | **Standard:** Tageskerzen (ATR(14) der letzten 14 Handelstage, wie `ideas.py`). **Toggle „ATR aus gewähltem Zeitraum"** (Standard: aus): wenn an, gilt der ATR des aktuell gewählten Zeitraums (nützlich für Intraday-Trades). Der ATR-Wert und die Basis („ATR(14) Tageskerzen" oder „ATR(14) 5-Min-Kerzen") stehen in der API-Antwort. Kurs = Live-Kurs, sonst letzter Schluss. Weniger als 14 Kerzen → Mittel über alle, Hinweis. Stop ≤ 0 → keine Linie. Abgleich-Test gegen `ideas.atr`. |
| **Pivots (Swing-Punkte)** | Hoch bei i, wenn `h[i] > h[j]` für die k Kerzen links und `h[i] ≥ h[j]` für die k Kerzen rechts (bei Plateaus zählt die erste Kerze); Tief spiegelbildlich | k = 5 (1d, 1w), k = 3 (5m, 15m) | Die letzten k Kerzen haben keinen bestätigten Pivot (fehlt die Zukunft). |
| **Unterstützung / Widerstand** | Alle Pivot-Preise (Hochs und Tiefs) sortieren; ein Preis kommt in eine Zone, wenn er ≤ 0,5 · ATR(14) vom Zonen-Mittel entfernt ist. Zone = [min, max] der Pivots, mindestens 0,1 · ATR breit. `staerke = beruehrungen + 0,5 · (Pivots in den letzten 60 Kerzen)`. Art: über letztem Schluss = Widerstand, darunter = Unterstützung, Kurs in der Zone = „im Kurs“. | Top 4 (3–5 einstellbar), mindestens 2 Berührungen | Weniger als 2 Pivots → leere Liste + Hinweis. |
| **Trendlinien** | Aufwärts: aus den letzten 5 Swing-Tiefs alle Paare (a, b) mit b später und höher; Gerade durch beide **im Index-Raum** (Steigung je Kerze, damit die Linie im Chart gerade ist), verlängert bis zur letzten Kerze. Berührung: Tief innerhalb 0,25 · ATR von der Linie (zwischen a und heute). Gebrochen: ein Schluss nach b mehr als 0,5 · ATR unter der Linie. Gewählt wird die nicht gebrochene Linie mit den meisten Berührungen (bei Gleichstand die jüngste). Abwärts spiegelbildlich über Swing-Hochs. | je eine auf- und abwärts | Kein gültiges Paar → keine Linie. Endpunkt-Preis wird am Index der letzten Kerze berechnet und mit deren Zeit gesendet. |
| **20er-Ausbruchskanal (Donchian)** | `oben[i] = max(h[i-20..i-1])`, `unten[i] = min(l[i-20..i-1])` (aktuelle Kerze nicht enthalten). Pfeil hoch, wenn `c[i] > oben[i]` und `c[i-1] ≤ oben[i-1]`; Pfeil runter spiegelbildlich (nur der erste Schluss außerhalb, kein Pfeil-Dauerfeuer). | 20 Kerzen | 1d: „20 Tage“, 1w: „20 Wochen“. **5m/15m:** statt Kanal zwei waagrechte Linien = 20-Tage-Hoch/-Tief aus den Tageskerzen (das ist für Daytrader die relevante Marke). `None` für i < 20. |
| **Eröffnungsspanne (ORB)** | Wie im Plugin: Spanne = Hoch/Tief der ersten 15 Minuten (Xetra 9:00–9:15 Europe/Berlin, US 9:30–9:45 America/New_York); Signal = erste **abgeschlossene** 5-Min-Kerze, die über dem Hoch (long) bzw. unter dem Tief (short) **schließt**, innerhalb von `no_entries_before/after` (Xetra 9:15–17:00, US 9:45–15:30). Mitte = (Hoch+Tief)/2. | 15 Min; Kerzen 5 Min | Berechnet durch `entry_xetra.evaluate` bzw. `entry_us.evaluate` (Spanne, Status, Signal), je Tag mit `now_utc` = Sitzungsende bzw. jetzt. Nur in 5m/15m (im 15-Min-Chart werden die Linien auf 5-Min-Basis berechnet und nur gezeichnet). Feiertage/früher Schluss kennt `entry.py` für 2026–2027; danach Hinweis „Kalender unbekannt“. Xetra-Kerzen von Yahoo ca. 15 Min verzögert, wird angezeigt. |

### 7.1 Zeitzonen und Sommerzeit

- Gespeichert und übertragen wird **immer UTC** (Unix-Sekunden). Umgerechnet wird mit `zoneinfo`
  (`Europe/Berlin`, `America/New_York`; Paket `tzdata` als Abhängigkeit), nicht mit eigenen Offsets.
- Sitzungen: Xetra 9:00–17:30 Europe/Berlin; NYSE/Nasdaq 9:30–16:00 America/New_York; L&S 7:30–23:00 Europe/Berlin (Mo–Fr).
- **Sommerzeit-Lücken:** Die USA stellen am 2. Sonntag im März um, die EU am letzten Sonntag im März; im Herbst
  die EU am letzten Sonntag im Oktober, die USA am 1. Sonntag im November. In diesen Wochen öffnet New York um
  **14:30 statt 15:30** Berliner Zeit. Weil alle Sitzungszeiten in der Börsen-Zeitzone definiert sind, stimmt das
  automatisch; `test_zeit.py` prüft u. a. 09.03.2026, 27.03.2026, 26.10.2026 und 30.10.2026.
- Tageskerzen gehören zum **Handelstag an der Börse** (`tag`), nicht zum UTC-Datum (wie `ideas.parse_daily` mit `gmtoffset`).
- Wochenkerzen: Montag bis Freitag nach `tag`, Zeitstempel = erster Handelstag der Woche.
- 15-Min-Kerzen: 5-Min-Kerzen gruppiert nach `floor((Ortszeit − Sitzungsbeginn) / 15 min)`; eine unvollständige letzte Gruppe bekommt `"unvollstaendig": true`.
- Im Chart zeigt die Zeitachse die Zeitzone der Börse (Xetra-Werte in Berliner Zeit, US-Werte in New Yorker Zeit, umschaltbar auf „immer Berlin“).

### 7.2 Strategien und Rückblick (`strategien/`)

| Name | Signal | Ausstieg | Daten |
|---|---|---|---|
| `orb` | ORB-Signal wie oben, je Handelstag höchstens eins | Stop = Mitte der Spanne (Standard von `exit.py`), Ziel = 2R, sonst zum Sitzungsende (Xetra 17:25, US 15:55) | 5-Min-Kerzen: beim ersten Start einmalig 60 Tage von Yahoo laden + in `kerzen_5m` speichern; danach laufend ergänzen. Backtest-Antwort enthält `"abgedeckte_tage": N`. Weniger als 10 Handelstage → Hinweis „zu wenig Daten". |
| `ausbruch20` | Tagesschluss über 20-Tage-Hoch (short: unter Tief) | Stop 2 · ATR(14) oder nach 5 Handelstagen zum Schluss | Tageskerzen 2 Jahre |
| `ma_kreuz` | SMA20 kreuzt SMA50 nach oben (short: nach unten) | wie `ausbruch20` | Tageskerzen 2 Jahre |

Regeln: Einstieg zum Schluss der Signalkerze. Während einer offenen Position kein neues Signal. Werden Stop und Ziel in
derselben Kerze berührt, zählt der Stop (vorsichtig). Öffnet eine Kerze schon jenseits des Stops (Kurslücke), gilt der
Eröffnungskurs. Kennzahlen in Prozent vom Einstieg: Anzahl, Trefferquote, Schnitt, bester und schlechtester Fall.
Weniger als 5 Signale → Hinweis „zu wenige Signale für eine Aussage“. Keine Gebühren, kein Spread (steht im Panel).

---

## 8. Frontend

**Versionen (exakt gepinnt in `package.json`, ohne `^`):** `lightweight-charts` **5.3.0** (aktuelle stabile Version,
erschienen 10.11.2026), dazu React, Vite, Tailwind, Vitest jeweils in der beim Aufsetzen aktuellen stabilen Version,
ebenfalls exakt eingetragen. Der TradingView-Hinweis bleibt sichtbar (`layout.attributionLogo: true`, Standard in v5).

**Lightweight-Charts-v5-Bausteine:** `createChart`, `chart.addSeries(CandlestickSeries | LineSeries | HistogramSeries, opts, paneIndex)`;
RSI in **Bereich 1** (`paneIndex = 1`), Volumen als Histogramm im Hauptbereich mit eigener Preisskala;
waagrechte Linien (Zonen, Journal, ORB, Stop, Donchian im Intraday) über `series.createPriceLine`;
Marker (Kreuzungen, Ausbrüche, Strategie-Signale) über `createSeriesMarkers`; Trendlinien als `LineSeries` mit zwei Punkten.
Zeit: Intraday als UTC-Sekunden, Anzeige über `localization.timeFormatter` und `timeScale.tickMarkFormatter` mit
`Intl.DateTimeFormat(…, {timeZone})`; Tageskerzen als `"YYYY-MM-DD"`.

**Komponenten:** siehe Ordnerstruktur. Datenfluss im Frontend: `App` hält Instrument + Zeitraum → `client.chart()`
lädt einmal → `ChartBereich` übergibt jeder Ebene ihre Daten → jede Ebene (`chart/ebenen/*.ts`) zeichnet sich und gibt
eine Aufräumfunktion zurück. Ein Toggle ruft nur zeichnen/aufräumen dieser einen Ebene auf, **kein neuer API-Aufruf**.
Neu geladen wird bei Instrument- oder Zeitraumwechsel und während der Handelszeit alle 60 s (passt zur Cache-Zeit).
Der Live-Kurs aktualisiert den `KursKopf`, eine Preislinie „Live“ und die Gewinn/Verlust-Anzeige; die Kerzen selbst
werden nicht aus Ticks gebaut.

**Toggle-Zustand** (`zustand/schalter.ts`): ein Objekt in `localStorage` unter `chartapp.schalter.v1`:

```ts
{ zeitraum: "1d", isin: "DE0007164600",
  ebenen: { volumen: true, ma: true, bollinger: false, rsi: true, zonen: true, trendlinien: false,
            donchian: false, eroeffnung: true, stop: true, journal: true, strategie: false },
  strategie: "ausbruch20", zeitzone: "boerse" }
```
Lesen/Schreiben in `try/catch`; bei Fehler oder unbekannter Version gelten Standardwerte. Watchlist liegt im Backend (SQLite),
damit Handy und Rechner gleich sind.

**Handy-Layout (390 px):** dunkles Design, mobil zuerst.

- Oben: Suche (Lupe) + `KursKopf` (Name, Kurs, Änderung), darunter `ZeitraumWahl` als 4 Knöpfe.
- Chart volle Breite, Höhe ca. 55 % des Bildschirms; RSI-Bereich ca. 20 % der Chart-Höhe.
- Darunter Tab-Leiste: „Ebenen“ · „Watchlist“ · „Trades“ · „Ideen“ · „Strategie“; der Inhalt erscheint unter dem Chart.
- Ebenen-Schalter als 2-spaltiges Raster großer Schalter (mind. 44 px Tippfläche).
- Ab 1024 px: Watchlist links, Chart Mitte, Ebenen/Trades/Ideen rechts.
- Fußzeile immer sichtbar (klein): „Regel-Auswertung, keine Prognose und keine Anlageberatung“.

**Alarme (entschieden 03.12.2026):**
- `AlarmBanner` zeigt jeden `alarm`-Event oben an (visueller Banner + Ton, abschaltbar).
- Tab-Titel blinkt: `document.title` wechselt zwischen „⚠ Alarm" und dem normalen Titel, bis der Nutzer klickt.
- Notification-API (Browser-Benachrichtigung), wenn Erlaubnis erteilt.
- **Vorbereitung für Web-Push (iPhone über Tailscale):** `alarme/benachrichtigung.ts` kapselt alle drei Wege
  (Banner, Notification, künftig Web-Push). Wenn HTTPS erkannt und `manifest.json` vorhanden, wird Service-Worker
  `/sw.js` registriert (leerer Platzhalter ab Phase 1). Backend-Platzhalter `/api/push` ebenfalls ab Phase 1.
  Die eigentliche Push-Einrichtung erfolgt später über `tailscale serve` (HTTPS im Tailnet).
  Hinweis in der Oberfläche: „Für Alarme auf dem iPhone: App zum Home-Bildschirm hinzufügen (HTTPS über Tailscale)."

---

## 9. Teststrategie

**Grundregel: kein Netzwerk in Tests.** `tests/app/conftest.py` ersetzt `socket.socket.connect` durch eine Funktion,
die sofort einen Fehler wirft (autouse). Ein Test, der doch ins Netz will, schlägt laut fehl.

**Backend (pytest, `uv run pytest tests/app`)**

- **Je Indikator eine Testdatei mit festen, von Hand nachrechenbaren Daten:** z. B. Schlusskurse 1…30 für SMA
  (SMA20 an Index 19 = 10,5), konstante Kurse für Bollinger (σ = 0), bekannte RSI-Reihe (Wilder-Beispiel mit
  14 Werten), eine Folge mit Lücke (Tage fehlen) und eine zu kurze Folge (alles `None` + Hinweis).
- **Abgleich mit den Skills:** RSI- und ATR-Endwert auf einer gespeicherten 2-Jahres-Reihe (`fixtures/yh-daily-SAP.DE.json`)
  gleich `ideas.rsi` / `ideas.atr`; ORB-Spanne gleich `entry_xetra.evaluate` auf einer gespeicherten Xetra-Sitzung.
- **Zeit:** Sitzungsgrenzen und ORB an den Sommerzeit-Lücken-Tagen (Abschnitt 7.1), Tageskerzen-Datum aus `gmtoffset`.
- **Brücke:** `entry_us` und `entry_xetra` haben unterschiedliche `OPEN`; `sys.stdout` ist nach dem Laden unverändert.
- **Datenschicht:** Cache-TTL (mit fester Uhr), „veraltet“-Rückfall, 503 ohne Cache, Drossel-Sperre nach 429 mit Backoff,
  EUR-Umrechnung (USD-Kerzen × 1/fx, GBp ÷ 100).
- **Je Endpunkt ein Test mit `FakeQuelle`** über `fastapi.testclient.TestClient` und `app.dependency_overrides`:
  Status 200 und Form der Antwort (Pflichtfelder, Reihenlängen = Kerzenanzahl, `waehrung == "EUR"`, `fusszeile` vorhanden).
  `ideen`: `ideas.Source(offline="tests/app/fixtures/ideen")` statt Fake (das Skill-Modul kann das schon).
  `live`: fester Takt 0 s und feste Uhr „Handelszeit“, ersten `kurs`-Event lesen; zweiter Test „geschlossen“ → `status`-Event, kein Abruf.
- **Regel-Test:** Keine Antwort von `/api/ideen` und `/api/strategie` enthält „Kauf“, „kaufen“, „Verkauf empfohlen“ oder „interessant“.

**Frontend (Vitest, `npm --prefix app/frontend test`)**

- `schalter.ts`: Standardwerte, Speichern/Laden, kaputtes JSON, alte Version.
- `zeitformat.ts`: gleiche UTC-Zeit → 15:30 Berlin / 09:30 New York; Lücken-Woche → 14:30 Berlin.
- `ebenen/*`: reine Umwandlung API-Daten → Serien-Daten (`null` wird zu Lücke, Marker-Form). Chart-Zeichnen selbst wird nicht getestet (Canvas).
- `alarmGedaechtnis.ts`: derselbe Alarm am selben Tag nur einmal.
- `client.ts`: 503 mit `fehler` → deutsche Meldung.

**Fixtures** nimmt `tests/app/fixtures/aufnehmen.py` einmal von Hand auf (das einzige Skript mit Netzwerk außerhalb der App, nie in Tests).

---

## 10. Phasenplan mit Abnahmekriterien

Jede Phase endet mit: `make test` grün, `make dev` startet, kurze Vorführung, Architekt-Prüfung, kleine Commits.

### Phase 1: Gerüst, Datenschicht, Kerzen in EUR, einfacher Chart

Inhalt: `pyproject.toml`, `Makefile`, `skills_bruecke.py`, `datasource/*` (Yahoo, L&S-ID-Suche, Cache, Drossel, Fake),
`zeit.py`, `aggregation.py`, `waehrung.py`, Endpunkte `status`, `suche`, `watchlist`, `chart` (nur Kerzen), Frontend mit
Suche, Watchlist, Zeitraumwahl, Kerzen + Volumen, Fußzeile.

Abnahme:
- `make setup && make dev` startet Backend (8000) und Frontend (5173) mit einem Befehl.
- SAP (Xetra) und NVIDIA (US) lassen sich per Name, Kürzel und ISIN finden und in allen 4 Zeiträumen anzeigen; NVIDIA in EUR, `fx` sichtbar.
- Zweiter Aufruf innerhalb von 60 s macht keine Yahoo-Anfrage (im Log sichtbar).
- Mit gesperrtem Netz (`APP_FAKE=0`, WLAN aus) zeigt die App die Cache-Daten mit „veraltet“-Hinweis statt eines Absturzes.
- Bei 390 px Breite kein waagrechtes Scrollen; TradingView-Hinweis sichtbar.
- Tests: Cache, Drossel, Brücke, Zeit, Aggregation, Währung, Endpunkte status/suche/watchlist/chart.

### Phase 2: Indikatoren 3–9 mit Tests und Toggles

Inhalt: `indikatoren/*`, `ebenen` in `/api/chart`, `chart/ebenen/*`, `EbenenSchalter`, `schalter.ts`.

Abnahme:
- Jede Ebene (MA + Kreuzungen, Bollinger, RSI-Bereich, Zonen, Trendlinien, Donchian, Eröffnungsspanne, Stop) einzeln ein- und ausschaltbar, ohne neuen API-Aufruf.
- Schalter-Zustand überlebt ein Neuladen der Seite.
- Zu wenig Daten (MA200 im Wochenchart) zeigt einen Hinweis statt einer falschen Linie.
- ORB-Linien und Signal stimmen für einen gespeicherten Tag mit `entry.py check … --offline` überein.
- MA/Bollinger/RSI weichen auf SAP-Tageskerzen höchstens 0,01 € bzw. 0,1 RSI-Punkte von TradingView ab (Sichtprüfung durch den Nutzer an 3 Tagen).
- Je Indikator eine Testdatei mit festen Daten, plus die Abgleich-Tests gegen `ideas.py`.

### Phase 3: Journal-Linien, Live-Kurs, Ideen-Box

Inhalt: `journal_linien.py`, `live.py`, `alarme.py` (Grundlage), `ideen.py`, Endpunkte `journal`, `live`, `ideen`; Frontend `KursKopf`, `JournalBox`, `IdeenBox`, `api/live.ts`.

Abnahme:
- Mit einem Beispiel-`trader/journal.json` (eine Aktie, ein Turbo) erscheinen Einstieg, Stop, Einstand und KO als Linien
  im Aktienchart; Turbo-Preise korrekt auf den Aktienkurs umgerechnet (Test mit festen Turbo-Daten).
- Gewinn/Verlust in EUR ändert sich mit dem Live-Kurs, als „geschätzt“ gekennzeichnet.
- Live-Kurs kommt während 7:30–23:00 alle 10 s; außerhalb keine Anfrage an L&S (Log). Zwei offene Browser-Tabs = ein Abruf.
- Fehlendes `journal.json` → Hinweis „kein Journal gefunden“, kein Fehler.
- Ideen-Box zeigt neutrale Texte („Long-Regel erfüllt“), Gründe, Rückblick, Schlagzeilen; Test bestätigt: kein „Kauf“.

### Phase 4: Strategie-Panel, Alarme, Feinschliff Handy

Inhalt: `strategien/*`, Endpunkt `strategie`, `StrategiePanel`, Alarme vollständig (Stop, KO < 10 %, ORB-Ausbruch,
Donchian), `AlarmBanner`, `benachrichtigung.ts`, Handy-Tabs, README mit Start-Anleitung, Screenshot-Beschreibung, Grenzen.

Abnahme:
- Drei Strategien wählbar, Signale als Marker im Chart, Kennzahlen (Anzahl, Trefferquote, Schnitt, bester/schlechtester Fall) für 2 Jahre (ORB: verfügbare 5-Min-Historie, Zeitraum angezeigt).
- Backtest-Tests mit festen Kerzen: Stop vor Ziel in derselben Kerze, Kurslücke, keine Überlappung.
- Ein künstlich gesetzter Stop (Fake-Quelle) löst genau einen Alarm aus, auch nach Neuladen kein zweites Mal am selben Tag.
- Auf 390 px sind alle Tabs bedienbar; Lighthouse-Mobil „Barrierefreiheit“ ≥ 90.
- README beschreibt `make dev`, Tailscale-Hinweis, Datenquellen und Grenzen (Verzögerung, inoffizielle Daten, FX).

### Später (nicht Teil dieses Plans)

Tailscale-Zugriff vom Handy: Backend liefert das gebaute Frontend selbst aus (`app/frontend/dist`), Freigabe nur
über `tailscale serve` (HTTPS im Tailnet), nie `0.0.0.0` ins Internet. Bezahlte Quelle (z. B. EODHD) als weitere `DataSource`-Umsetzung.

---

## 11. Risiken

| Risiko | Folge | Gegenmaßnahme |
|---|---|---|
| Inoffizielle Endpunkte (Yahoo, L&S, Börse Frankfurt, onvista) ändern Format oder sperren | Chart/Live fällt aus | Cache mit „veraltet“-Rückfall, Drossel, Fixtures zeigen Formatänderungen in Tests früh; eine Klasse je Quelle, austauschbar |
| Globaler Zustand in `entry.py` (`set_market`, `sys.stdout`) | falsche Sitzungszeiten oder verfälschte Server-Logs | zwei getrennte Modul-Kopien, stdout sofort zurücksetzen, eigener Test |
| Aktueller EUR/USD für ganze Historie | alte US-Kurse in EUR nicht historisch richtig | offen gelegt (`fx` in jeder Antwort), offene Frage 2 |
| Yahoo-Xetra-Kerzen ca. 15 Min verzögert | ORB-Signal im Chart kommt spät | Hinweis an der Ebene; Live-Alarm nutzt L&S-Echtzeit-Punkte |
| ORB-Rückblick nur ca. 60 Tage (Yahoo-Grenze) | wenig Signale | 5-Min-Kerzen dauerhaft in SQLite sammeln, Zeitraum anzeigen; offene Frage 4 |
| Börsenkalender in den Skills nur 2026–2027 | 2028 falsche Feiertage | Hinweis „Kalender unbekannt“ (gibt `entry.py` schon aus); Kalender rechtzeitig ergänzen |
| L&S-Punkte kommen als Ortszeit „als ob UTC“ | Zeitversatz um 1–2 h | nur über `turbo.ls_utc` umrechnen, Test an einem Umstellungstag |
| Wortwahl der Skills („LONG-IDEE: Kauf interessant“) | Verstoß gegen Regel „keine Empfehlung“ | Übersetzung in `ideen.py` + Regel-Test |
| Keine Git-Ablage, `uv` fehlt | Phasen-Commits/`make dev` nicht möglich | offene Frage 1 |

---

## 12. Entscheidungen (03.12.2026)

Alle offenen Fragen wurden am 03.12.2026 beantwortet. Die Entscheidungen sind in die jeweiligen Abschnitte eingearbeitet. Zusammenfassung:

1. **Einrichtung:** `git init` + Branch `chart-app` ✓ (erledigt). `uv` via `brew install uv` ✓ (erledigt, v0.13.12). Journal: `trader/journal.json`, Config: `trader/config.json`; `trader/` bleibt privat in `.gitignore`.
2. **EUR-Umrechnung:** Historische Kerzen mit dem EUR/USD-Tageskurs (Yahoo `EURUSD=X`); fehlender Tag → letzter bekannter Kurs. Live-Kurs → aktueller EUR/USD. Im Chart klein anzeigen, welcher Kurs genutzt wurde.
3. **ATR-Stop:** Standard aus Tageskerzen (2 × ATR 14). Zusätzlicher Toggle „ATR aus gewähltem Zeitraum" (Standard: aus) für Intraday.
4. **ORB-Rückblick:** Beim ersten Start ~60 Tage 5-Min-Kerzen laden, danach laufend ergänzen. Backtest zeigt die Anzahl abgedeckter Tage.
5. **Alarme:** Ton + visueller Banner + Tab-Titel-Blinken in der offenen Seite. Web-Push für iPhone (HTTPS + `tailscale serve`) vorbereitet (Service-Worker-Platzhalter, `/api/push`).
