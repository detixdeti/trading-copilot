"""Time and session helpers using zoneinfo (no manual offsets)."""
from __future__ import annotations

import datetime
from zoneinfo import ZoneInfo

TZ_BERLIN = ZoneInfo("Europe/Berlin")
TZ_NY = ZoneInfo("America/New_York")
TZ_UTC = datetime.timezone.utc


def handelstag(ts_utc: int, boerse: str) -> str:
    """Return the trading day string "YYYY-MM-DD" for a UTC timestamp at the given exchange."""
    tz = TZ_BERLIN if boerse == "xetra" else TZ_NY
    dt = datetime.datetime.fromtimestamp(ts_utc, tz=TZ_UTC).astimezone(tz)
    return dt.date().isoformat()


def sitzung_xetra() -> tuple[datetime.time, datetime.time]:
    return datetime.time(9, 0), datetime.time(17, 30)


def sitzung_us() -> tuple[datetime.time, datetime.time]:
    return datetime.time(9, 30), datetime.time(16, 0)


def ls_handelszeit(jetzt: datetime.datetime | None = None) -> bool:
    """Is L&S currently open? Mo–Fr 07:30–23:00 Europe/Berlin."""
    if jetzt is None:
        jetzt = datetime.datetime.now(tz=TZ_UTC)
    berlin = jetzt.astimezone(TZ_BERLIN)
    if berlin.weekday() >= 5:   # Saturday = 5, Sunday = 6
        return False
    offen = datetime.time(7, 30)
    schluss = datetime.time(23, 0)
    return offen <= berlin.time() < schluss


def jetzt_utc() -> datetime.datetime:
    return datetime.datetime.now(tz=TZ_UTC)


def ts_jetzt() -> int:
    return int(datetime.datetime.now(tz=TZ_UTC).timestamp())
