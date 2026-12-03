"""Fake data source for tests and offline development (APP_FAKE=1)."""
from __future__ import annotations

import time
from app.backend.datasource.basis import DataSource, Instrument, Kerze, KerzenSatz, LiveKurs

# Fixed test instruments
SAP = Instrument(isin="DE0007164600", yahoo="SAP.DE", name="SAP SE", boerse="xetra", waehrung="EUR")
NVDA = Instrument(isin="US67066G1040", yahoo="NVDA", name="NVIDIA Corp.", boerse="us", waehrung="USD")

FAKE_FX = 1.0842   # EUR/USD

# SAP daily bars (EUR)
_SAP_BARS: list[dict] = [
    {"d": "2026-11-03", "o": 219.0, "h": 222.5, "l": 218.0, "c": 221.5, "v": 1_500_000},
    {"d": "2026-11-04", "o": 221.5, "h": 225.0, "l": 220.0, "c": 224.0, "v": 1_600_000},
    {"d": "2026-11-05", "o": 224.0, "h": 226.5, "l": 222.5, "c": 225.5, "v": 1_400_000},
    {"d": "2026-11-06", "o": 225.5, "h": 228.0, "l": 224.0, "c": 227.5, "v": 1_700_000},
    {"d": "2026-11-09", "o": 227.5, "h": 230.0, "l": 226.0, "c": 229.0, "v": 1_550_000},
    {"d": "2026-11-10", "o": 229.0, "h": 231.5, "l": 227.5, "c": 230.5, "v": 1_450_000},
    {"d": "2026-11-11", "o": 230.5, "h": 233.0, "l": 229.0, "c": 232.0, "v": 1_620_000},
    {"d": "2026-11-12", "o": 232.0, "h": 234.5, "l": 230.5, "c": 233.5, "v": 1_580_000},
    {"d": "2026-11-13", "o": 233.5, "h": 236.0, "l": 232.0, "c": 235.0, "v": 1_690_000},
    {"d": "2026-11-14", "o": 235.0, "h": 237.5, "l": 233.5, "c": 236.5, "v": 1_510_000},
    {"d": "2026-11-17", "o": 236.5, "h": 239.0, "l": 235.0, "c": 238.0, "v": 1_530_000},
    {"d": "2026-11-18", "o": 238.0, "h": 240.5, "l": 236.5, "c": 239.5, "v": 1_600_000},
    {"d": "2026-11-19", "o": 239.5, "h": 242.0, "l": 238.0, "c": 241.0, "v": 1_720_000},
    {"d": "2026-11-20", "o": 241.0, "h": 243.5, "l": 239.5, "c": 242.5, "v": 1_480_000},
    {"d": "2026-11-21", "o": 242.5, "h": 245.0, "l": 241.0, "c": 244.0, "v": 1_610_000},
    {"d": "2026-11-24", "o": 244.0, "h": 246.5, "l": 242.5, "c": 245.5, "v": 1_540_000},
    {"d": "2026-11-25", "o": 245.5, "h": 248.0, "l": 244.0, "c": 247.0, "v": 1_660_000},
    {"d": "2026-11-26", "o": 247.0, "h": 249.5, "l": 245.5, "c": 248.5, "v": 1_590_000},
    {"d": "2026-11-27", "o": 248.5, "h": 251.0, "l": 247.0, "c": 250.0, "v": 1_710_000},
    {"d": "2026-11-28", "o": 250.0, "h": 252.5, "l": 248.5, "c": 251.5, "v": 1_520_000},
    {"d": "2026-12-01", "o": 251.5, "h": 254.0, "l": 250.0, "c": 253.0, "v": 1_640_000},
    {"d": "2026-12-02", "o": 253.0, "h": 255.5, "l": 251.5, "c": 254.5, "v": 1_570_000},
    {"d": "2026-12-03", "o": 254.5, "h": 257.0, "l": 253.0, "c": 256.0, "v": 1_680_000},
]

# NVDA daily bars (USD – will be converted to EUR by StandardQuelle)
_NVDA_BARS_USD: list[dict] = [
    {"d": "2026-11-03", "o": 138.0, "h": 141.0, "l": 137.0, "c": 140.0, "v": 42_000_000},
    {"d": "2026-11-04", "o": 140.0, "h": 143.0, "l": 139.0, "c": 142.0, "v": 44_000_000},
    {"d": "2026-11-05", "o": 142.0, "h": 145.0, "l": 141.0, "c": 144.0, "v": 41_000_000},
    {"d": "2026-11-06", "o": 144.0, "h": 147.0, "l": 143.0, "c": 146.0, "v": 43_000_000},
    {"d": "2026-11-09", "o": 146.0, "h": 149.0, "l": 145.0, "c": 148.0, "v": 45_000_000},
    {"d": "2026-11-10", "o": 148.0, "h": 151.0, "l": 147.0, "c": 150.0, "v": 42_000_000},
    {"d": "2026-11-11", "o": 150.0, "h": 153.0, "l": 149.0, "c": 152.0, "v": 44_000_000},
    {"d": "2026-11-12", "o": 152.0, "h": 155.0, "l": 151.0, "c": 154.0, "v": 46_000_000},
    {"d": "2026-11-13", "o": 154.0, "h": 157.0, "l": 153.0, "c": 156.0, "v": 43_000_000},
    {"d": "2026-11-14", "o": 156.0, "h": 159.0, "l": 155.0, "c": 158.0, "v": 41_000_000},
    {"d": "2026-11-17", "o": 158.0, "h": 161.0, "l": 157.0, "c": 160.0, "v": 42_000_000},
    {"d": "2026-11-18", "o": 160.0, "h": 163.0, "l": 159.0, "c": 162.0, "v": 45_000_000},
    {"d": "2026-11-19", "o": 162.0, "h": 165.0, "l": 161.0, "c": 164.0, "v": 43_000_000},
    {"d": "2026-11-20", "o": 164.0, "h": 167.0, "l": 163.0, "c": 166.0, "v": 44_000_000},
    {"d": "2026-11-21", "o": 166.0, "h": 169.0, "l": 165.0, "c": 168.0, "v": 42_000_000},
    {"d": "2026-11-24", "o": 168.0, "h": 171.0, "l": 167.0, "c": 170.0, "v": 43_000_000},
    {"d": "2026-11-25", "o": 170.0, "h": 173.0, "l": 169.0, "c": 172.0, "v": 44_000_000},
    {"d": "2026-11-26", "o": 172.0, "h": 175.0, "l": 171.0, "c": 174.0, "v": 41_000_000},
    {"d": "2026-11-27", "o": 174.0, "h": 177.0, "l": 173.0, "c": 176.0, "v": 42_000_000},
    {"d": "2026-11-28", "o": 176.0, "h": 179.0, "l": 175.0, "c": 178.0, "v": 43_000_000},
    {"d": "2026-12-01", "o": 178.0, "h": 181.0, "l": 177.0, "c": 180.0, "v": 45_000_000},
    {"d": "2026-12-02", "o": 180.0, "h": 183.0, "l": 179.0, "c": 182.0, "v": 44_000_000},
    {"d": "2026-12-03", "o": 182.0, "h": 185.0, "l": 181.0, "c": 184.0, "v": 42_000_000},
]

# Simple 5m bars for SAP (a few bars for today's session)
_SAP_5M: list[dict] = [
    {"t": 1796284800, "o": 254.0, "h": 254.8, "l": 253.5, "c": 254.5, "v": 50_000},
    {"t": 1796285100, "o": 254.5, "h": 255.2, "l": 254.0, "c": 254.9, "v": 48_000},
    {"t": 1796285400, "o": 254.9, "h": 255.8, "l": 254.5, "c": 255.5, "v": 52_000},
    {"t": 1796285700, "o": 255.5, "h": 256.3, "l": 255.0, "c": 255.9, "v": 47_000},
    {"t": 1796286000, "o": 255.9, "h": 256.5, "l": 255.4, "c": 256.0, "v": 51_000},
]


def _datum_zu_ts(datum: str) -> int:
    import datetime
    d = datetime.date.fromisoformat(datum)
    return int((datetime.datetime(d.year, d.month, d.day) -
                datetime.datetime(1970, 1, 1)).total_seconds())


class FakeQuelle:
    """Fixed in-memory data, no network. Used in tests and APP_FAKE=1."""

    def kerzen(self, inst: Instrument, intervall: str, spanne: str) -> KerzenSatz:
        from app.backend import waehrung as _waehrung
        if inst.isin == SAP.isin:
            bars = _SAP_BARS
            ccy = "EUR"
        else:
            bars = _NVDA_BARS_USD
            ccy = "USD"

        # Fake FX series (all same value per day)
        fx_serie = {b["d"]: FAKE_FX for b in bars}

        if intervall == "5m":
            kerzen_raw = _SAP_5M if inst.isin == SAP.isin else []
            kerzen = [Kerze(t=k["t"], tag=k["t"].__str__(), o=k["o"], h=k["h"], l=k["l"], c=k["c"], v=k["v"])
                      for k in kerzen_raw]
            # Tag zuordnen (vereinfacht)
            for k in kerzen:
                k.tag = "2026-12-03"
            return KerzenSatz(kerzen=kerzen, waehrung="EUR", fx=FAKE_FX if ccy != "EUR" else None,
                              stand=int(time.time()), veraltet=False)

        kerzen = [
            Kerze(t=_datum_zu_ts(b["d"]), tag=b["d"],
                  o=float(b["o"]), h=float(b["h"]), l=float(b["l"]), c=float(b["c"]), v=int(b["v"]))
            for b in bars
        ]

        fx_val = None
        if ccy != "EUR":
            kerzen = _waehrung.in_eur(kerzen, fx_serie)
            fx_val = FAKE_FX

        return KerzenSatz(kerzen=kerzen, waehrung="EUR", fx=fx_val, stand=int(time.time()), veraltet=False)

    def live_kurs(self, inst: Instrument) -> LiveKurs:
        preis = 256.0 if inst.isin == SAP.isin else round(184.0 / FAKE_FX, 2)
        return LiveKurs(
            isin=inst.isin, preis=preis, zeit=int(time.time()),
            vortag=preis - 1.5, quelle="Fake-Quelle", veraltet=False
        )

    def fx(self, waehrung: str) -> float:
        return FAKE_FX

    def suche(self, text: str) -> list[Instrument]:
        t = text.lower()
        result = []
        if "sap" in t or "de0007164600" in t:
            result.append(SAP)
        if "nvda" in t or "nvidia" in t or "us67066g1040" in t:
            result.append(NVDA)
        return result

    def turbo_daten(self, isin: str) -> dict:
        return {}
