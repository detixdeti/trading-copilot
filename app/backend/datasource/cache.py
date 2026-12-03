"""SQLite cache for all external data.

One connection per thread (check_same_thread=False + WAL mode).
lese(key, ttl) -> (inhalt: str | None, veraltet: bool)
  - fresh hit  → (inhalt, False)
  - stale hit  → (inhalt, True)   (ttl exceeded but data exists)
  - miss       → (None,   False)
schreibe(key, inhalt: str)
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Optional


_DDL = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS antworten (
    schluessel TEXT PRIMARY KEY,
    abgerufen  INTEGER NOT NULL,
    inhalt     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kerzen_5m (
    yahoo    TEXT NOT NULL,
    t        INTEGER NOT NULL,
    o        REAL NOT NULL,
    h        REAL NOT NULL,
    l        REAL NOT NULL,
    c        REAL NOT NULL,
    v        INTEGER NOT NULL,
    waehrung TEXT NOT NULL,
    PRIMARY KEY (yahoo, t)
);
CREATE TABLE IF NOT EXISTS instrumente (
    isin     TEXT PRIMARY KEY,
    yahoo    TEXT NOT NULL,
    name     TEXT NOT NULL,
    boerse   TEXT NOT NULL,
    waehrung TEXT NOT NULL,
    ls_id    TEXT
);
CREATE TABLE IF NOT EXISTS watchlist (
    pos  INTEGER PRIMARY KEY AUTOINCREMENT,
    isin TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS fx_tage (
    datum TEXT NOT NULL,
    ccy   TEXT NOT NULL,
    kurs  REAL NOT NULL,
    PRIMARY KEY (datum, ccy)
);
"""


class Cache:
    def __init__(self, pfad: Path):
        pfad.parent.mkdir(parents=True, exist_ok=True)
        self._pfad = pfad
        self._local = threading.local()
        # Ensure schema exists
        con = self._con()
        con.executescript(_DDL)
        con.commit()
        # Use a lambda so monkeypatching time.time works in tests
        self._now = lambda: time.time()

    def _con(self) -> sqlite3.Connection:
        if not getattr(self._local, "con", None):
            self._local.con = sqlite3.connect(str(self._pfad), check_same_thread=False)
            self._local.con.row_factory = sqlite3.Row
        return self._local.con

    # --- antworten -----------------------------------------------------------

    def lese(self, schluessel: str, ttl_sek: int) -> tuple[Optional[str], bool]:
        row = self._con().execute(
            "SELECT abgerufen, inhalt FROM antworten WHERE schluessel = ?", (schluessel,)
        ).fetchone()
        if row is None:
            return None, False
        alter = self._now() - row["abgerufen"]
        return row["inhalt"], alter > ttl_sek

    def schreibe(self, schluessel: str, inhalt: str) -> None:
        self._con().execute(
            "INSERT OR REPLACE INTO antworten (schluessel, abgerufen, inhalt) VALUES (?,?,?)",
            (schluessel, int(self._now()), inhalt),
        )
        self._con().commit()

    # --- kerzen_5m -----------------------------------------------------------

    def kerzen_5m_lese(self, yahoo: str, von: int, bis: int) -> list[dict]:
        rows = self._con().execute(
            "SELECT t,o,h,l,c,v,waehrung FROM kerzen_5m WHERE yahoo=? AND t>=? AND t<=? ORDER BY t",
            (yahoo, von, bis),
        ).fetchall()
        return [dict(r) for r in rows]

    def kerzen_5m_schreibe(self, yahoo: str, kerzen: list[dict], waehrung: str) -> None:
        con = self._con()
        con.executemany(
            "INSERT OR IGNORE INTO kerzen_5m (yahoo,t,o,h,l,c,v,waehrung) VALUES (?,?,?,?,?,?,?,?)",
            [(yahoo, k["t"], k["o"], k["h"], k["l"], k["c"], k["v"], waehrung) for k in kerzen],
        )
        con.commit()

    # --- instrumente ---------------------------------------------------------

    def instrument_lese(self, isin: str) -> Optional[dict]:
        row = self._con().execute(
            "SELECT isin,yahoo,name,boerse,waehrung,ls_id FROM instrumente WHERE isin=?", (isin,)
        ).fetchone()
        return dict(row) if row else None

    def instrument_schreibe(self, inst: dict) -> None:
        self._con().execute(
            "INSERT OR REPLACE INTO instrumente (isin,yahoo,name,boerse,waehrung,ls_id) VALUES (?,?,?,?,?,?)",
            (inst["isin"], inst["yahoo"], inst["name"], inst["boerse"], inst["waehrung"], inst.get("ls_id")),
        )
        self._con().commit()

    # --- watchlist -----------------------------------------------------------

    def watchlist_lese(self) -> list[str]:
        rows = self._con().execute("SELECT isin FROM watchlist ORDER BY pos").fetchall()
        return [r["isin"] for r in rows]

    def watchlist_schreibe(self, isins: list[str]) -> None:
        con = self._con()
        con.execute("DELETE FROM watchlist")
        con.executemany("INSERT INTO watchlist (isin) VALUES (?)", [(i,) for i in isins])
        con.commit()

    # --- fx_tage -------------------------------------------------------------

    def fx_tag_lese(self, datum: str, ccy: str) -> Optional[float]:
        row = self._con().execute(
            "SELECT kurs FROM fx_tage WHERE datum=? AND ccy=?", (datum, ccy)
        ).fetchone()
        return float(row["kurs"]) if row else None

    def fx_letzter_bekannter(self, bis_datum: str, ccy: str) -> Optional[float]:
        row = self._con().execute(
            "SELECT kurs FROM fx_tage WHERE ccy=? AND datum<=? ORDER BY datum DESC LIMIT 1",
            (ccy, bis_datum),
        ).fetchone()
        return float(row["kurs"]) if row else None

    def fx_tage_schreibe(self, eintraege: list[tuple[str, str, float]]) -> None:
        con = self._con()
        con.executemany(
            "INSERT OR REPLACE INTO fx_tage (datum,ccy,kurs) VALUES (?,?,?)", eintraege
        )
        con.commit()

    def fx_tage_vorhanden(self, ccy: str) -> int:
        row = self._con().execute(
            "SELECT COUNT(*) AS n FROM fx_tage WHERE ccy=?", (ccy,)
        ).fetchone()
        return int(row["n"]) if row else 0
