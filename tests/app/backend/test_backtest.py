"""Tests for the backtest engine."""
import datetime
import pytest

from app.backend.datasource.basis import Kerze
from app.backend.strategien.backtest import backtest


def _kerze(tag: str, o: float, h: float, l: float, c: float) -> Kerze:
    d = datetime.date.fromisoformat(tag)
    t = int(datetime.datetime(d.year, d.month, d.day).timestamp())
    return Kerze(t=t, tag=tag, o=o, h=h, l=l, c=c, v=100_000)


def _sig(tag: str, richtung: str = "hoch") -> dict:
    d = datetime.date.fromisoformat(tag)
    t = int(datetime.datetime(d.year, d.month, d.day).timestamp())
    return {"t": t, "richtung": richtung, "text": "Regel erfüllt"}


# 30 simple daily candles all flat at 100
_FLAT = [
    _kerze(
        (datetime.date(2026, 11, 1) + datetime.timedelta(days=i)).isoformat(),
        100, 102, 98, 100,
    )
    for i in range(30)
]

# Offset dates by 2 so signal is at index 2 (needs ATR from 14 prior bars: index 0..13)
_SIGNAL_TAG = (datetime.date(2026, 11, 1) + datetime.timedelta(days=15)).isoformat()
_SIGNAL_LONG = _sig(_SIGNAL_TAG, "hoch")


def test_keine_signale():
    result = backtest(_FLAT, [])
    assert result["anzahl"] == 0
    assert result["hinweis"] == "Keine Signale im Rückblick"


def test_keine_kerzen():
    result = backtest([], [_sig("2026-11-16")])
    assert result["anzahl"] == 0


def test_long_target_hit():
    # Build candles: entry at close 100, then candle with high far above target
    kerzen = list(_FLAT)
    # Signal at index 15; entry = 100; ATR ~2*4=8 risk; target = 100 + 2*8 = 116
    # Replace index 16 with a big up candle
    d16 = (datetime.date(2026, 11, 1) + datetime.timedelta(days=16)).isoformat()
    kerzen[16] = _kerze(d16, 100, 130, 99, 125)  # high > target, low < stop (stop wins if same candle)
    # Actually let stop win; use a candle that only hits target
    kerzen[16] = _kerze(d16, 101, 130, 100.5, 125)  # low stays well above stop
    result = backtest(kerzen, [_SIGNAL_LONG], seite="long")
    assert result["anzahl"] == 1
    # Target was hit → positive return
    assert result["schnitt_prozent"] > 0


def test_long_stop_wins_when_both_hit():
    # If both stop and target touched in same candle, stop wins (loss)
    kerzen = list(_FLAT)
    d16 = (datetime.date(2026, 11, 1) + datetime.timedelta(days=16)).isoformat()
    # large range candle hits both stop (below) and target (above)
    kerzen[16] = _kerze(d16, 100, 200, 50, 100)
    result = backtest(kerzen, [_SIGNAL_LONG], seite="long")
    assert result["anzahl"] == 1
    assert result["schnitt_prozent"] < 0  # stop hit → loss


def test_gap_down_exit():
    # If next candle opens below stop, exit at open
    kerzen = list(_FLAT)
    d16 = (datetime.date(2026, 11, 1) + datetime.timedelta(days=16)).isoformat()
    # Open well below stop (stop ≈ 100 - 2*ATR; ATR for flat 4-wide candles ≈ 4)
    kerzen[16] = _kerze(d16, 60, 61, 59, 60)  # gap below stop
    result = backtest(kerzen, [_SIGNAL_LONG], seite="long")
    assert result["anzahl"] == 1
    assert result["schnitt_prozent"] < 0


def test_time_exit_after_max_haltedauer():
    # 30 flat candles, signal at index 2, max 5 candles — exit at index 7 close (100)
    # Entry also 100 → ~0% return
    kerzen = [
        _kerze(
            (datetime.date(2026, 11, 1) + datetime.timedelta(days=i)).isoformat(),
            100, 101, 99, 100,
        )
        for i in range(30)
    ]
    sig_tag = (datetime.date(2026, 11, 1) + datetime.timedelta(days=15)).isoformat()
    result = backtest(kerzen, [_sig(sig_tag)], seite="long", max_haltedauer=5)
    assert result["anzahl"] == 1
    # entry=100, exit=100 → ~0
    assert abs(result["schnitt_prozent"]) < 1.0


def test_no_overlap():
    # Two signals on adjacent candles → second should be skipped (overlap prevention)
    sig1_tag = (datetime.date(2026, 11, 1) + datetime.timedelta(days=15)).isoformat()
    sig2_tag = (datetime.date(2026, 11, 1) + datetime.timedelta(days=16)).isoformat()
    result = backtest(_FLAT, [_sig(sig1_tag), _sig(sig2_tag)], seite="long", max_haltedauer=5)
    assert result["anzahl"] == 1  # only one trade taken


def test_hinweis_zu_wenige_signale():
    sig_tag = (datetime.date(2026, 11, 1) + datetime.timedelta(days=15)).isoformat()
    result = backtest(_FLAT, [_sig(sig_tag)], seite="long")
    assert result["hinweis"] == "Zu wenige Signale für eine Aussage"


def test_abgedeckte_tage():
    result = backtest(_FLAT, [])
    assert result["abgedeckte_tage"] == 30
