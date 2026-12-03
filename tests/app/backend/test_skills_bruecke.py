"""Verify that skills_bruecke loads correctly without touching the network."""
import sys
import datetime


def test_entry_us_oeffnungszeit():
    from app.backend import skills_bruecke
    # US: open at 09:30 New York
    assert skills_bruecke.entry_us.OPEN == datetime.time(9, 30)


def test_entry_xetra_oeffnungszeit():
    from app.backend import skills_bruecke
    # Xetra: open at 09:00
    assert skills_bruecke.entry_xetra.OPEN == datetime.time(9, 0)


def test_entry_us_und_xetra_sind_verschiedene_module():
    from app.backend import skills_bruecke
    assert skills_bruecke.entry_us is not skills_bruecke.entry_xetra


def test_stdout_unverändert_nach_bruecke():
    """sys.stdout must not be a _Relabel wrapper after loading the bridge."""
    from app.backend import skills_bruecke
    # The _Relabel class is defined inside entry.py
    relabel_cls = getattr(skills_bruecke.entry_xetra, "_Relabel", None)
    if relabel_cls:
        assert not isinstance(sys.stdout, relabel_cls)
        assert not isinstance(sys.stderr, relabel_cls)


def test_turbo_geladen():
    from app.backend import skills_bruecke
    assert hasattr(skills_bruecke.turbo, "Source")


def test_ideas_geladen():
    from app.backend import skills_bruecke
    assert hasattr(skills_bruecke.ideas, "parse_daily")
    assert hasattr(skills_bruecke.ideas, "rsi")


def test_journal_geladen():
    from app.backend import skills_bruecke
    assert hasattr(skills_bruecke.journal, "load")
