"""Candle aggregation: 5m→15m, 1d→1w, 5m→today's daily."""
from __future__ import annotations

import datetime
from dataclasses import replace
from app.backend.datasource.basis import Kerze
from app.backend.zeit import TZ_BERLIN, TZ_NY, TZ_UTC


def _sitzung_beginn(boerse: str) -> datetime.time:
    return datetime.time(9, 0) if boerse == "xetra" else datetime.time(9, 30)


def fuenf_zu_fuenfzehn(kerzen: list[Kerze], boerse: str) -> list[Kerze]:
    """Aggregate 5m candles to 15m, grouping by floor((local_time - session_open) / 15min)."""
    if not kerzen:
        return []
    tz = TZ_BERLIN if boerse == "xetra" else TZ_NY
    sitzung_open = _sitzung_beginn(boerse)
    gruppen: dict[tuple[str, int], list[Kerze]] = {}

    for k in kerzen:
        dt = datetime.datetime.fromtimestamp(k.t, tz=TZ_UTC).astimezone(tz)
        local_min = dt.hour * 60 + dt.minute
        open_min = sitzung_open.hour * 60 + sitzung_open.minute
        slot = (local_min - open_min) // 15
        key = (k.tag, slot)
        gruppen.setdefault(key, []).append(k)

    result = []
    for (tag, _slot), gruppe in sorted(gruppen.items()):
        erste = gruppe[0]
        result.append(Kerze(
            t=erste.t,
            tag=tag,
            o=erste.o,
            h=max(k.h for k in gruppe),
            l=min(k.l for k in gruppe),
            c=gruppe[-1].c,
            v=sum(k.v for k in gruppe),
        ))
    return result


def tag_zu_woche(kerzen: list[Kerze]) -> list[Kerze]:
    """Aggregate daily candles to weekly (Mon–Fri by trading-day string)."""
    if not kerzen:
        return []

    def woche_schluessel(tag: str) -> str:
        d = datetime.date.fromisoformat(tag)
        # ISO week: Monday is weekday 0
        montag = d - datetime.timedelta(days=d.weekday())
        return montag.isoformat()

    gruppen: dict[str, list[Kerze]] = {}
    for k in kerzen:
        key = woche_schluessel(k.tag)
        gruppen.setdefault(key, []).append(k)

    result = []
    for montag_str, gruppe in sorted(gruppen.items()):
        erste = gruppe[0]
        result.append(Kerze(
            t=erste.t,
            tag=montag_str,
            o=erste.o,
            h=max(k.h for k in gruppe),
            l=min(k.l for k in gruppe),
            c=gruppe[-1].c,
            v=sum(k.v for k in gruppe),
        ))
    return result


def tageskerze_aus_fuenf(kerzen_5m: list[Kerze], datum: str) -> Kerze | None:
    """Build today's daily candle from 5m candles of a given trading day."""
    tageskerzen = [k for k in kerzen_5m if k.tag == datum]
    if not tageskerzen:
        return None
    erste = tageskerzen[0]
    return Kerze(
        t=erste.t,
        tag=datum,
        o=erste.o,
        h=max(k.h for k in tageskerzen),
        l=min(k.l for k in tageskerzen),
        c=tageskerzen[-1].c,
        v=sum(k.v for k in tageskerzen),
    )
