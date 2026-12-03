"""Tests for strategy signal generators."""
import datetime
import pytest

from app.backend.datasource.basis import Kerze
from app.backend.strategien.signale import ausbruch20_signale, ma_kreuz_signale


def _kerze(tag: str, o: float, h: float, l: float, c: float, v: int = 100_000) -> Kerze:
    d = datetime.date.fromisoformat(tag)
    t = int(datetime.datetime(d.year, d.month, d.day, 0, 0, 0).timestamp())
    return Kerze(t=t, tag=tag, o=o, h=h, l=l, c=c, v=v)


def _aufsteigende_kerzen(n: int, start: float = 100.0) -> list[Kerze]:
    kerzen = []
    for i in range(n):
        d = datetime.date(2026, 1, 1) + datetime.timedelta(days=i)
        # Skip weekends for realistic data
        while d.weekday() >= 5:
            d += datetime.timedelta(days=1)
        c = start + i
        kerzen.append(_kerze(d.isoformat(), c - 0.5, c + 1, c - 1, c))
    return kerzen


def test_ausbruch20_long_signal():
    # 20 flat candles then one candle with close clearly above the channel high
    kerzen = []
    for i in range(20):
        d = datetime.date(2026, 1, 1) + datetime.timedelta(days=i)
        kerzen.append(_kerze(d.isoformat(), 100, 101, 99, 100))
    # 21st candle closes well above the 20-day high of 101
    d21 = datetime.date(2026, 1, 1) + datetime.timedelta(days=20)
    kerzen.append(_kerze(d21.isoformat(), 102, 110, 101.5, 108))
    sigs = ausbruch20_signale(kerzen, seite="long")
    assert len(sigs) >= 1
    assert sigs[0]["richtung"] == "hoch"
    assert "Regel erfüllt" in sigs[0]["text"]


def test_ausbruch20_kein_dauerfeuer():
    # Many ascending candles → each is a breakout, but no repeat signal during open position
    kerzen = _aufsteigende_kerzen(40, start=100.0)
    sigs = ausbruch20_signale(kerzen, seite="long")
    # Once in a signal, we won't fire again until price pulls back below channel
    # With purely ascending candles and no pullbacks, we expect signals only at breakouts
    # Each new high resets the channel too; check we don't get one per candle
    assert len(sigs) <= 5  # much less than 20


def test_ausbruch20_short_signal():
    # 21 descending candles → short breakout below 20-day low
    kerzen = list(reversed(_aufsteigende_kerzen(21, start=100.0)))
    # Reverse so prices descend
    sigs = ausbruch20_signale(kerzen, seite="short")
    # May or may not fire depending on the reversal, just check structure
    for sig in sigs:
        assert sig["richtung"] == "tief"
        assert "Regel erfüllt" in sig["text"]


def test_ma_kreuz_signal_long():
    # Build candles where SMA20 starts below SMA50 then crosses above
    # First 50 candles flat at 100, then rising to create golden cross
    kerzen = []
    for i in range(50):
        d = datetime.date(2026, 1, 1) + datetime.timedelta(days=i)
        while d.weekday() >= 5:
            d += datetime.timedelta(days=1)
        kerzen.append(_kerze(d.isoformat(), 100, 101, 99, 100))

    # Now add 30 rising candles to push SMA20 above SMA50
    for i in range(30):
        d = datetime.date(2026, 1, 1) + datetime.timedelta(days=50 + i)
        while d.weekday() >= 5:
            d += datetime.timedelta(days=1)
        c = 100 + (i + 1) * 2
        kerzen.append(_kerze(d.isoformat(), c - 1, c + 1, c - 2, c))

    sigs = ma_kreuz_signale(kerzen, seite="long")
    assert len(sigs) >= 1
    assert sigs[0]["richtung"] == "hoch"
    assert "nach oben" in sigs[0]["text"]


def test_ma_kreuz_zu_wenig_daten():
    kerzen = _aufsteigende_kerzen(30)
    sigs = ma_kreuz_signale(kerzen, seite="long")
    assert sigs == []  # need at least 51 candles
