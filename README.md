# Trading Copilot

Lokaler TradingView-ähnlicher Chart-Assistent für deutsche und US-Aktien.  
Alle Kurse in EUR. Live-Preise via Lang & Schwarz (SSE). Keine Broker-Anbindung, kein Login.

---

## Features

- Candlestick-Charts (5m · 15m · Täglich · Wöchentlich)
- Indikatoren: MA 20/50/200, Bollinger-Bänder, RSI, ATR-Stop, Donchian, Eröffnungsrange
- Journal-Linien (Stop, Ziel, Kaufkurs) aus `trader/journal.json`
- Live-PnL für offene Positionen
- Strategie-Backtest: 20-Tage-Ausbruch · MA-Kreuzung · ORB (kein Dauerfeuer, kein Stop davor)
- Alarme: Browser-Banner + Ton + Tab-Titel-Blinken (Web-Push vorbereitet)
- Ideen-Auswertung (Regeln, keine Preis- oder Kaufempfehlungen)

---

## Voraussetzungen

| Tool | Version |
|------|---------|
| Python | ≥ 3.12 |
| uv | aktuell (`brew install uv`) |
| Node.js | ≥ 20 |
| Podman **oder** Docker | für Container-Betrieb |

---

## Lokale Entwicklung

```bash
# Abhängigkeiten installieren
make setup

# Backend (Port 8000) + Frontend (Port 5173) starten
make dev
```

Browser: <http://localhost:5173>

---

## Tests

```bash
make test
```

---

## Privater Trader-Ordner

```
trader/
  journal.json   # offene Positionen, Linien
  config.json    # persönliche Regeln für Skill-Auswertung
```

Der Ordner steht in `.gitignore` und wird **nie** eingecheckt.  
Lege ihn manuell an oder kopiere die Beispieldateien:

```bash
mkdir -p trader
cp skills/trader-trade/config.example.json trader/config.json
echo '{"trades":[]}' > trader/journal.json
```

---

## Container-Betrieb (Podman)

### Image bauen

```bash
make container
# oder direkt:
podman build -t trading-copilot:latest .
```

### Starten

```bash
make container-run
# oder direkt:
podman run --rm -it \
  -p 8000:8000 \
  -v ./trader:/app/trader:ro,Z \
  -v ./app/data:/app/app/data:Z \
  trading-copilot:latest
```

Browser: <http://localhost:8000>  
(Das Frontend wird im Container direkt von FastAPI ausgeliefert.)

### Mit Compose

```bash
podman compose up          # Podman ≥ 4.4 mit podman-compose plugin
# oder
docker compose up
```

---

## Web-Push / iPhone-Alarme (optional)

Vorbereitet, aber noch nicht aktiv. Benötigt HTTPS (z. B. via Tailscale) und VAPID-Keys.  
Dann `public/sw.js` aktivieren und `/api/push` im Backend verdrahten.

---

## Lizenz

Privat – kein Reselling, keine Anlageberatung.
