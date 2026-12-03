from __future__ import annotations
from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.gleitend import sma, kreuzungen
from app.backend.indikatoren.bollinger import bollinger
from app.backend.indikatoren.rsi import rsi
from app.backend.indikatoren.atr import atr as berechne_atr, stop_vorschlag
from app.backend.indikatoren.zonen import zonen_berechnen
from app.backend.indikatoren.trendlinien import trendlinien_berechnen
from app.backend.indikatoren.donchian import donchian
from app.backend.indikatoren.eroeffnung import eroeffnung_berechnen


def _hinweis_ma(n: int, verfuegbar: int) -> str | None:
    if verfuegbar < n:
        return f"Zu wenig Daten: {verfuegbar} von {n} Kerzen für MA{n}"
    return None


def berechne_ebenen(
    kerzen: list[Kerze],
    zeitraum: str,
    tageskerzen: list[Kerze],
    atr_aus_zeitraum: bool = False,
) -> dict:
    """Compute all indicator overlays. All series have exactly len(kerzen) entries."""
    n = len(kerzen)
    if n == 0:
        return {}

    # --- Gleitende Durchschnitte ---
    ma20 = sma(kerzen, 20)
    ma50 = sma(kerzen, 50)
    ma200 = sma(kerzen, 200)
    kreuz_50_200 = kreuzungen(ma50, ma200, kerzen)
    kreuz_20_50 = kreuzungen(ma20, ma50, kerzen)
    alle_kreuzungen = sorted(kreuz_50_200 + kreuz_20_50, key=lambda x: x["t"])

    ma_hinweis = None
    if all(v is None for v in ma20):
        ma_hinweis = _hinweis_ma(20, n)
    elif all(v is None for v in ma200):
        ma_hinweis = f"Zu wenig Daten: {n} von 200 Kerzen für MA200"

    # --- Bollinger ---
    boll_mitte, boll_oben, boll_unten = bollinger(kerzen)
    boll_hinweis = None
    if all(v is None for v in boll_mitte):
        boll_hinweis = f"Zu wenig Daten: {n} von 20 Kerzen für Bollinger"

    # --- RSI ---
    rsi_werte = rsi(kerzen)
    rsi_hinweis = None
    if all(v is None for v in rsi_werte):
        rsi_hinweis = f"Zu wenig Daten: {n} Kerzen, mindestens 15 für RSI"

    # --- Zonen ---
    zonen, zonen_hinweis = zonen_berechnen(kerzen)

    # --- Trendlinien ---
    tl_aufwaerts, tl_abwaerts = trendlinien_berechnen(kerzen)
    trendlinien = []
    if tl_aufwaerts:
        trendlinien.append(tl_aufwaerts)
    if tl_abwaerts:
        trendlinien.append(tl_abwaerts)

    # --- Donchian ---
    don = donchian(kerzen, zeitraum, tageskerzen)

    # --- Eröffnungsspanne ---
    eroeffnung = None
    if zeitraum in ("5m", "15m") and kerzen:
        # Determine boerse from the kerzen context — passed through zeitraum param
        # We need to infer from outside; caller sets boerse
        pass  # filled by chart route with boerse info

    # --- ATR Stop ---
    stop = stop_vorschlag(kerzen, tageskerzen, atr_aus_zeitraum=atr_aus_zeitraum)

    return {
        "ma": {
            "20": ma20,
            "50": ma50,
            "200": ma200,
            "kreuzungen": alle_kreuzungen,
            "hinweis": ma_hinweis,
        },
        "bollinger": {
            "mitte": boll_mitte,
            "oben": boll_oben,
            "unten": boll_unten,
            "hinweis": boll_hinweis,
        },
        "rsi": {
            "werte": rsi_werte,
            "hinweis": rsi_hinweis,
        },
        "zonen": zonen,
        "zonen_hinweis": zonen_hinweis,
        "trendlinien": trendlinien,
        "donchian": don,
        "eroeffnung": eroeffnung,
        "stop": stop,
    }
