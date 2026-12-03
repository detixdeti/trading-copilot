"""Rate limiter + 429-Backoff per host.

drossel.warte(host) – call before every request; blocks until min gap respected and no active lock.
drossel.melde_429(host) – call after HTTP 429; doubles the lock duration (max 15 min).
drossel.gesperrt_bis(host) – returns UTC timestamp of active lock end, or None.
"""
from __future__ import annotations

import threading
import time
from typing import Optional

_LOCK_START = 60.0
_LOCK_MAX = 15 * 60.0

_DEFAULT_ABSTAND = {
    "query2.finance.yahoo.com": 0.5,
    "query1.finance.yahoo.com": 0.5,
    "feeds.finance.yahoo.com": 0.5,
    "www.ls-tc.de": 1.0,
    "api.boerse-frankfurt.de": 1.0,
    "api.onvista.de": 1.0,
    "news.google.com": 1.0,
}


class _HostZustand:
    def __init__(self, abstand: float):
        self.abstand = abstand
        self.letzter: float = 0.0
        self.gesperrt_bis: float = 0.0
        self.naechste_sperre: float = _LOCK_START


class Drossel:
    def __init__(self, abstand: dict[str, float] | None = None):
        cfg = abstand or _DEFAULT_ABSTAND
        self._hosts: dict[str, _HostZustand] = {h: _HostZustand(a) for h, a in cfg.items()}
        self._mu = threading.Lock()
        self._now = time.time   # replaceable in tests

    def _get(self, host: str) -> _HostZustand:
        with self._mu:
            if host not in self._hosts:
                self._hosts[host] = _HostZustand(0.5)
            return self._hosts[host]

    def warte(self, host: str) -> None:
        """Block until the host's min gap and lock have passed."""
        z = self._get(host)
        while True:
            now = self._now()
            with self._mu:
                if now < z.gesperrt_bis:
                    wait = z.gesperrt_bis - now
                elif now - z.letzter < z.abstand:
                    wait = z.abstand - (now - z.letzter)
                else:
                    z.letzter = now
                    return
            time.sleep(wait)

    def melde_429(self, host: str) -> None:
        """Extend or start a 429 lock for the host."""
        z = self._get(host)
        now = self._now()
        with self._mu:
            dauer = z.naechste_sperre
            z.gesperrt_bis = now + dauer
            z.naechste_sperre = min(dauer * 2, _LOCK_MAX)

    def melde_erfolg(self, host: str) -> None:
        """Reset the 429 backoff counter after a successful request."""
        z = self._get(host)
        with self._mu:
            z.naechste_sperre = _LOCK_START

    def gesperrt_bis(self, host: str) -> Optional[float]:
        z = self._get(host)
        now = self._now()
        with self._mu:
            if z.gesperrt_bis > now:
                return z.gesperrt_bis
        return None

    def ist_gesperrt(self, host: str) -> bool:
        return self.gesperrt_bis(host) is not None


# Singleton used by the whole app
_global = Drossel()

warte = _global.warte
melde_429 = _global.melde_429
melde_erfolg = _global.melde_erfolg
gesperrt_bis = _global.gesperrt_bis
ist_gesperrt = _global.ist_gesperrt
get_global = lambda: _global  # noqa: E731
