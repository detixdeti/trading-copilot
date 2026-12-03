import time
import pytest
from app.backend.datasource.drossel import Drossel


def test_mindestabstand(monkeypatch):
    jetzt = [1000.0]
    monkeypatch.setattr(time, "sleep", lambda s: jetzt.__setitem__(0, jetzt[0] + s))
    d = Drossel({"example.com": 0.5})
    d._now = lambda: jetzt[0]

    d.warte("example.com")          # first call: no wait
    t0 = jetzt[0]
    d.warte("example.com")          # second call: should wait 0.5 s
    assert jetzt[0] - t0 >= 0.5


def test_429_sperre(monkeypatch):
    jetzt = [1000.0]
    monkeypatch.setattr(time, "sleep", lambda s: jetzt.__setitem__(0, jetzt[0] + s))
    d = Drossel({"h.com": 0.1})
    d._now = lambda: jetzt[0]

    d.warte("h.com")
    d.melde_429("h.com")
    assert d.ist_gesperrt("h.com")
    gb = d.gesperrt_bis("h.com")
    assert gb is not None
    assert gb >= jetzt[0] + 59  # ~60s lock


def test_429_backoff(monkeypatch):
    jetzt = [1000.0]
    monkeypatch.setattr(time, "sleep", lambda s: jetzt.__setitem__(0, jetzt[0] + s))
    d = Drossel({"h.com": 0.1})
    d._now = lambda: jetzt[0]

    d.warte("h.com")
    d.melde_429("h.com")
    lock1 = d.gesperrt_bis("h.com") - jetzt[0]  # ~60s

    # simulate time passing and another 429
    jetzt[0] += 70
    d.warte("h.com")       # lock expired, let it through
    d.melde_429("h.com")
    lock2 = d.gesperrt_bis("h.com") - jetzt[0]  # ~120s

    assert lock2 > lock1


def test_429_max_15_minuten(monkeypatch):
    jetzt = [1000.0]
    monkeypatch.setattr(time, "sleep", lambda s: jetzt.__setitem__(0, jetzt[0] + s))
    d = Drossel({"h.com": 0.1})
    d._now = lambda: jetzt[0]

    # Trigger many 429s
    for _ in range(20):
        jetzt[0] += 1000
        d.melde_429("h.com")

    lock = d.gesperrt_bis("h.com") - jetzt[0]
    assert lock <= 15 * 60 + 1   # never exceeds 15 min


def test_erfolg_setzt_backoff_zurueck(monkeypatch):
    jetzt = [1000.0]
    monkeypatch.setattr(time, "sleep", lambda s: jetzt.__setitem__(0, jetzt[0] + s))
    d = Drossel({"h.com": 0.1})
    d._now = lambda: jetzt[0]

    d.warte("h.com")
    d.melde_429("h.com")
    jetzt[0] += 70
    d.melde_429("h.com")       # would be 120s normally
    jetzt[0] += 150
    d.melde_erfolg("h.com")    # reset
    d.warte("h.com")
    d.melde_429("h.com")
    lock = d.gesperrt_bis("h.com") - jetzt[0]
    assert lock <= 65            # back to 60s
