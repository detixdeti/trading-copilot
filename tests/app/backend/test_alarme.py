"""Tests for alarme.py."""
from app.backend.alarme import pruefe


def test_kein_alarm_kurs_ueber_stop():
    alarme = pruefe(vorher=240.0, jetzt=238.0, journal_stops=[230.0])
    stop_alarme = [a for a in alarme if a["art"] == "stop"]
    assert stop_alarme == []


def test_alarm_stop_gekreuzt_nach_unten():
    alarme = pruefe(vorher=232.0, jetzt=228.0, journal_stops=[230.0])
    stop_alarme = [a for a in alarme if a["art"] == "stop"]
    assert len(stop_alarme) == 1
    assert "230" in stop_alarme[0]["text"]


def test_alarm_stop_gekreuzt_nach_oben():
    alarme = pruefe(vorher=228.0, jetzt=232.0, journal_stops=[230.0])
    stop_alarme = [a for a in alarme if a["art"] == "stop"]
    assert len(stop_alarme) == 1


def test_kein_alarm_ohne_vorher():
    # vorher=None means no crossing can be detected
    alarme = pruefe(vorher=None, jetzt=228.0, journal_stops=[230.0])
    stop_alarme = [a for a in alarme if a["art"] == "stop"]
    assert stop_alarme == []


def test_ko_abstand_alarm():
    # jetzt=220, stop=215 → Abstand = 5/220 ≈ 2.3% < 10%
    alarme = pruefe(vorher=240.0, jetzt=220.0, journal_stops=[215.0], ko_abstands_schwelle=0.10)
    ko = [a for a in alarme if a["art"] == "ko_abstand"]
    assert len(ko) == 1


def test_kein_ko_alarm_wenn_weit_weg():
    # jetzt=240, stop=215 → Abstand = 25/240 ≈ 10.4% > 10%
    alarme = pruefe(vorher=240.0, jetzt=240.0, journal_stops=[215.0], ko_abstands_schwelle=0.10)
    ko = [a for a in alarme if a["art"] == "ko_abstand"]
    assert ko == []


def test_donchian_hoch_alarm():
    alarme = pruefe(vorher=234.0, jetzt=237.0, journal_stops=[], donchian_hoch=235.0)
    dh = [a for a in alarme if a["art"] == "donchian_hoch"]
    assert len(dh) == 1


def test_kein_donchian_hoch_alarm_wenn_vorher_schon_drueber():
    alarme = pruefe(vorher=236.0, jetzt=238.0, journal_stops=[], donchian_hoch=235.0)
    dh = [a for a in alarme if a["art"] == "donchian_hoch"]
    assert dh == []


def test_alarm_schluessel_eindeutig():
    alarme = pruefe(vorher=232.0, jetzt=228.0, journal_stops=[230.0])
    keys = [a["schluessel"] for a in alarme]
    assert len(keys) == len(set(keys))
