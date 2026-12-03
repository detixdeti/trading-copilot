from __future__ import annotations

from app.backend.datasource.basis import Kerze
from app.backend.indikatoren.atr import atr as berechne_atr


def backtest(
    kerzen: list[Kerze],
    signale: list[dict],
    seite: str = "long",
    stop_faktor: float = 2.0,
    max_haltedauer: int = 5,
) -> dict:
    """Simple backtest without orders.

    Entry: close of signal candle.
    Stop: entry - stop_faktor * ATR(14) for long; entry + stop_faktor * ATR for short.
    Target: entry + 2 * risk (2R).
    Exit: stop or target (stop wins if both hit in same candle), or after max_haltedauer candles.
    Gap: if next candle opens past stop → open price as exit.
    No overlapping positions.
    """
    if not kerzen or not signale:
        return _leer(len({k.tag for k in kerzen}))

    # Build timestamp index for fast lookup
    ts_zu_idx: dict[int, int] = {k.t: i for i, k in enumerate(kerzen)}
    atr_serie = berechne_atr(kerzen, 14)

    # Sort signals by time
    sig_sortiert = sorted(signale, key=lambda s: s["t"])

    ergebnisse: list[float] = []
    offene_bis_idx: int | None = None  # index up to which a position is open

    for sig in sig_sortiert:
        einstieg_idx = ts_zu_idx.get(sig["t"])
        if einstieg_idx is None:
            continue
        # Skip if we're in an open position
        if offene_bis_idx is not None and einstieg_idx <= offene_bis_idx:
            continue

        einstieg = kerzen[einstieg_idx].c
        atr_val = atr_serie[einstieg_idx]
        if atr_val is None or atr_val == 0:
            continue

        risiko = stop_faktor * atr_val
        if seite == "long":
            stop = einstieg - risiko
            ziel = einstieg + 2 * risiko
        else:
            stop = einstieg + risiko
            ziel = einstieg - 2 * risiko

        # Look forward for exit
        ausstieg_preis: float | None = None
        ausstieg_idx = einstieg_idx

        for j in range(einstieg_idx + 1, min(einstieg_idx + max_haltedauer + 1, len(kerzen))):
            k = kerzen[j]

            # Gap check: opened past stop before we even look at h/l
            if seite == "long" and k.o < stop:
                ausstieg_preis = k.o
                ausstieg_idx = j
                break
            if seite == "short" and k.o > stop:
                ausstieg_preis = k.o
                ausstieg_idx = j
                break

            # Same-candle stop + target: stop wins
            if seite == "long":
                hit_stop = k.l <= stop
                hit_ziel = k.h >= ziel
                if hit_stop and hit_ziel:
                    ausstieg_preis = stop
                    ausstieg_idx = j
                    break
                elif hit_stop:
                    ausstieg_preis = stop
                    ausstieg_idx = j
                    break
                elif hit_ziel:
                    ausstieg_preis = ziel
                    ausstieg_idx = j
                    break
            else:
                hit_stop = k.h >= stop
                hit_ziel = k.l <= ziel
                if hit_stop and hit_ziel:
                    ausstieg_preis = stop
                    ausstieg_idx = j
                    break
                elif hit_stop:
                    ausstieg_preis = stop
                    ausstieg_idx = j
                    break
                elif hit_ziel:
                    ausstieg_preis = ziel
                    ausstieg_idx = j
                    break
        else:
            # Time exit at close of last candle
            last_j = min(einstieg_idx + max_haltedauer, len(kerzen) - 1)
            ausstieg_preis = kerzen[last_j].c
            ausstieg_idx = last_j

        if ausstieg_preis is None:
            ausstieg_preis = kerzen[min(einstieg_idx + max_haltedauer, len(kerzen) - 1)].c
            ausstieg_idx = min(einstieg_idx + max_haltedauer, len(kerzen) - 1)

        offene_bis_idx = ausstieg_idx
        if einstieg > 0:
            if seite == "long":
                ergebnis_pct = (ausstieg_preis - einstieg) / einstieg * 100
            else:
                ergebnis_pct = (einstieg - ausstieg_preis) / einstieg * 100
            ergebnisse.append(round(ergebnis_pct, 2))

    anzahl = len(ergebnisse)
    abgedeckte_tage = len({k.tag for k in kerzen})

    if anzahl == 0:
        return {
            "anzahl": 0,
            "treffer_prozent": 0.0,
            "schnitt_prozent": 0.0,
            "bester_prozent": 0.0,
            "schlechtester_prozent": 0.0,
            "hinweis": "Keine Signale im Rückblick",
            "abgedeckte_tage": abgedeckte_tage,
        }

    treffer = sum(1 for e in ergebnisse if e > 0)
    hinweis = "Zu wenige Signale für eine Aussage" if anzahl < 5 else None

    return {
        "anzahl": anzahl,
        "treffer_prozent": round(treffer / anzahl * 100, 1),
        "schnitt_prozent": round(sum(ergebnisse) / anzahl, 2),
        "bester_prozent": round(max(ergebnisse), 2),
        "schlechtester_prozent": round(min(ergebnisse), 2),
        "hinweis": hinweis,
        "abgedeckte_tage": abgedeckte_tage,
    }


def _leer(abgedeckte_tage: int) -> dict:
    return {
        "anzahl": 0,
        "treffer_prozent": 0.0,
        "schnitt_prozent": 0.0,
        "bester_prozent": 0.0,
        "schlechtester_prozent": 0.0,
        "hinweis": "Keine Signale im Rückblick",
        "abgedeckte_tage": abgedeckte_tage,
    }
