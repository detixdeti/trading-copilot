"""Alarm checks: pure functions, no network, no state."""
from __future__ import annotations

import datetime
from typing import Optional

from app.backend.zeit import TZ_BERLIN, TZ_UTC


def _heute() -> str:
    return datetime.datetime.now(tz=TZ_UTC).astimezone(TZ_BERLIN).date().isoformat()


def pruefe(
    vorher: Optional[float],
    jetzt: float,
    journal_stops: list[float],
    ko_abstands_schwelle: float = 0.10,
    donchian_hoch: Optional[float] = None,
    donchian_tief: Optional[float] = None,
) -> list[dict]:
    alarme: list[dict] = []
    heute = _heute()

    # Stop crossing
    for stop in journal_stops:
        if vorher is not None:
            gekreuzt = (vorher > stop >= jetzt) or (vorher < stop <= jetzt)
            if gekreuzt:
                alarme.append({
                    "art": "stop",
                    "text": f"Kurs hat Stop {stop:.2f} € erreicht",
                    "preis": jetzt,
                    "schluessel": f"stop:{stop:.4f}:{heute}",
                })

    # KO distance
    if ko_abstands_schwelle > 0:
        for stop in journal_stops:
            if stop > 0 and jetzt > 0:
                abstand = abs(jetzt - stop) / jetzt
                if abstand < ko_abstands_schwelle:
                    alarme.append({
                        "art": "ko_abstand",
                        "text": f"KO-Abstand unter {int(ko_abstands_schwelle * 100)} % ({abstand * 100:.1f} %)",
                        "preis": jetzt,
                        "schluessel": f"ko_abstand:{stop:.4f}:{heute}",
                    })

    # Donchian high
    if donchian_hoch is not None and vorher is not None:
        if vorher <= donchian_hoch < jetzt:
            alarme.append({
                "art": "donchian_hoch",
                "text": f"Regel erfüllt: Kurs über 20-Tage-Hoch {donchian_hoch:.2f} €",
                "preis": jetzt,
                "schluessel": f"donchian_hoch:{donchian_hoch:.4f}:{heute}",
            })

    # Donchian low
    if donchian_tief is not None and vorher is not None:
        if vorher >= donchian_tief > jetzt:
            alarme.append({
                "art": "donchian_tief",
                "text": f"Regel erfüllt: Kurs unter 20-Tage-Tief {donchian_tief:.2f} €",
                "preis": jetzt,
                "schluessel": f"donchian_tief:{donchian_tief:.4f}:{heute}",
            })

    return alarme
