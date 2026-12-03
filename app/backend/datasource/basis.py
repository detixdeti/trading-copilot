from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol, runtime_checkable


@dataclass
class Kerze:
    t: int        # UTC Unix-Sekunden (Kerzen-Beginn)
    tag: str      # Handelstag "YYYY-MM-DD"
    o: float
    h: float
    l: float
    c: float
    v: int


@dataclass
class KerzenSatz:
    kerzen: list[Kerze]
    waehrung: str    # nach StandardQuelle immer "EUR"
    fx: float | None
    stand: int
    veraltet: bool


@dataclass
class LiveKurs:
    isin: str
    preis: float
    zeit: int
    vortag: float | None
    quelle: str
    veraltet: bool


@dataclass
class Instrument:
    isin: str
    yahoo: str
    name: str
    boerse: str      # "xetra" | "us"
    waehrung: str    # Währung der Yahoo-Kerzen: "EUR" | "USD" | ...


class QuelleFehler(Exception):
    """Netzwerk-/Parse-Fehler, kein Netz, etc."""


class Gedrosselt(Exception):
    """Host gerade gesperrt (429-Backoff)."""


@runtime_checkable
class DataSource(Protocol):
    def kerzen(
        self,
        inst: Instrument,
        intervall: Literal["5m", "1d"],
        spanne: Literal["5d", "60d", "2y"],
    ) -> KerzenSatz: ...

    def live_kurs(self, inst: Instrument) -> LiveKurs: ...

    def fx(self, waehrung: str) -> float: ...

    def suche(self, text: str) -> list[Instrument]: ...

    def turbo_daten(self, isin: str) -> dict: ...
