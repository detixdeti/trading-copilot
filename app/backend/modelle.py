"""Pydantic response models for all API endpoints."""
from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel


class InstrumentAntwort(BaseModel):
    isin: str
    yahoo: str
    name: str
    boerse: str
    waehrung: str


class InstrumentMitZeitzone(BaseModel):
    isin: str
    yahoo: str
    name: str
    boerse: str
    zeitzone: str


class KerzeAntwort(BaseModel):
    t: int
    tag: str
    o: float
    h: float
    l: float
    c: float
    v: int


class QuelleStatus(BaseModel):
    gesperrt_bis: Optional[float] = None


class StatusAntwort(BaseModel):
    version: str
    zeit: int
    ls_handelszeit: bool
    quellen: dict[str, QuelleStatus]
    journal_gefunden: bool


class SucheAntwort(BaseModel):
    treffer: list[InstrumentAntwort]


class WatchlistAntwort(BaseModel):
    eintraege: list[InstrumentAntwort]


class WatchlistEingabe(BaseModel):
    isins: list[str]


class ChartAntwort(BaseModel):
    instrument: InstrumentMitZeitzone
    zeitraum: str
    waehrung: str
    fx: Optional[float] = None
    fx_anzeige: Optional[str] = None
    stand: int
    veraltet: bool
    kerzen: list[KerzeAntwort]
    ebenen: Optional[Any] = None
    fusszeile: str = "Regel-Auswertung, keine Prognose und keine Anlageberatung"
