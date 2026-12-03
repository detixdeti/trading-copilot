"""Tests for zeit.py helpers."""
import datetime
import pytest
from app.backend.zeit import handelstag, ls_handelszeit, TZ_UTC


def _ts(year, month, day, hour, minute=0, tz=TZ_UTC):
    return int(datetime.datetime(year, month, day, hour, minute, tzinfo=tz).timestamp())


def test_handelstag_xetra():
    # 2026-12-03 09:30 UTC = 10:30 Europe/Berlin → trading day 2026-12-03
    ts = _ts(2026, 12, 3, 9, 30)
    assert handelstag(ts, "xetra") == "2026-12-03"


def test_handelstag_us():
    # 2026-12-03 15:00 UTC = 10:00 New York (EST) → trading day 2026-12-03
    ts = _ts(2026, 12, 3, 15, 0)
    assert handelstag(ts, "us") == "2026-12-03"


def test_handelstag_xetra_vor_mitternacht_utc():
    # 2026-12-03 23:30 UTC = 00:30 Berlin next day → 2026-12-04
    ts = _ts(2026, 12, 3, 23, 30)
    assert handelstag(ts, "xetra") == "2026-12-04"


def test_ls_handelszeit_offen(monkeypatch):
    # Wednesday 2026-12-03 10:00 UTC = 11:00 Berlin → open
    jetzt = datetime.datetime(2026, 12, 3, 10, 0, tzinfo=TZ_UTC)
    assert ls_handelszeit(jetzt) is True


def test_ls_handelszeit_wochenende(monkeypatch):
    # Saturday 2026-12-05 10:00 UTC
    jetzt = datetime.datetime(2026, 12, 5, 10, 0, tzinfo=TZ_UTC)
    assert ls_handelszeit(jetzt) is False


def test_ls_handelszeit_zu_frueh(monkeypatch):
    # Wednesday 2026-12-03 06:00 UTC = 07:00 Berlin → before 07:30
    jetzt = datetime.datetime(2026, 12, 3, 6, 0, tzinfo=TZ_UTC)
    assert ls_handelszeit(jetzt) is False


def test_ls_handelszeit_nach_schluss(monkeypatch):
    # Wednesday 2026-12-03 22:30 UTC = 23:30 Berlin → after 23:00
    jetzt = datetime.datetime(2026, 12, 3, 22, 30, tzinfo=TZ_UTC)
    assert ls_handelszeit(jetzt) is False


def test_ls_handelszeit_genau_schluss(monkeypatch):
    # Wednesday 2026-12-03 22:00 UTC = 23:00 Berlin → exactly at close (not open)
    jetzt = datetime.datetime(2026, 12, 3, 22, 0, tzinfo=TZ_UTC)
    assert ls_handelszeit(jetzt) is False


def test_sommerzeit_eu_wechsel():
    # 2026-03-29 03:00 Berlin = 2026-03-29 02:00 UTC (spring forward)
    # 09:30 Berlin → 07:30 UTC
    ts_sommer = _ts(2026, 3, 30, 7, 30)
    assert handelstag(ts_sommer, "xetra") == "2026-03-30"
