"""Load skills via importlib so hyphenated folder names work.

Modules loaded here:
  turbo       – skills/trader-turbo/turbo.py
  ideas       – skills/trader-briefing/ideas.py
  entry_us    – skills/trader-trade/entry.py  (US market, default)
  entry_xetra – skills/trader-trade/entry.py  (Xetra mode, set_market called once)
  journal     – skills/trader-journal/journal.py

The entry_xetra copy has set_market("xetra") called on it; sys.stdout/stderr are
restored immediately so the server's output is not relabelled.
"""
import importlib.util
import sys
from pathlib import Path

_SKILLS = Path(__file__).parent.parent.parent / "skills"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_entry(name: str, xetra: bool):
    path = _SKILLS / "trader-trade" / "entry.py"
    mod = _load(name, path)
    if xetra:
        saved_out, saved_err = sys.stdout, sys.stderr
        try:
            mod.set_market("xetra")
        finally:
            sys.stdout = saved_out
            sys.stderr = saved_err
    return mod


turbo = _load("_skill_turbo", _SKILLS / "trader-turbo" / "turbo.py")
ideas = _load("_skill_ideas", _SKILLS / "trader-briefing" / "ideas.py")
entry_us = _load_entry("_skill_entry_us", xetra=False)
entry_xetra = _load_entry("_skill_entry_xetra", xetra=True)
journal = _load("_skill_journal", _SKILLS / "trader-journal" / "journal.py")
