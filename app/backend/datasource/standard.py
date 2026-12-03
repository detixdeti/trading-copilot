"""StandardQuelle: cache + Yahoo + L&S + EUR conversion in one place."""
from __future__ import annotations

import time
from typing import TYPE_CHECKING, Literal

from app.backend import aggregation, waehrung
from app.backend.datasource.basis import Instrument, Kerze, KerzenSatz, LiveKurs, QuelleFehler
from app.backend.datasource.yahoo import YahooQuelle
from app.backend.datasource.langschwarz import LsSchwarzQuelle

if TYPE_CHECKING:
    from app.backend.datasource.cache import Cache


class StandardQuelle:
    def __init__(self, cache: "Cache"):
        self._cache = cache
        self._yahoo = YahooQuelle(cache)
        self._ls = LsSchwarzQuelle(cache)
        # Load EUR/USD history once at startup (non-blocking: skip on error)
        try:
            self._yahoo.fx_historie_laden("USD")
        except Exception:
            pass

    def kerzen(
        self,
        inst: Instrument,
        intervall: Literal["5m", "1d"],
        spanne: Literal["5d", "60d", "2y"],
    ) -> KerzenSatz:
        # Handle aggregated timeframes
        if intervall == "15m":
            satz_5m = self.kerzen(inst, "5m", "5d")
            kerzen_15m = aggregation.fuenf_zu_fuenfzehn(satz_5m.kerzen, inst.boerse)
            return KerzenSatz(kerzen=kerzen_15m, waehrung=satz_5m.waehrung,
                              fx=satz_5m.fx, stand=satz_5m.stand, veraltet=satz_5m.veraltet)
        if intervall == "1w":
            satz_1d = self.kerzen(inst, "1d", "2y")
            kerzen_1w = aggregation.tag_zu_woche(satz_1d.kerzen)
            return KerzenSatz(kerzen=kerzen_1w, waehrung=satz_1d.waehrung,
                              fx=satz_1d.fx, stand=satz_1d.stand, veraltet=satz_1d.veraltet)

        veraltet = False
        try:
            if intervall == "1d":
                bars, ccy, _name = self._yahoo.kerzen_1d(inst.yahoo)
                # Build fx_serie for historical conversion
                fx_serie: dict[str, float] = {}
                if ccy and ccy != "EUR":
                    for b in bars:
                        fx = waehrung.fx_fuer_tag(b["d"], ccy, self._cache)
                        if fx:
                            fx_serie[b["d"]] = fx
                        elif fx_serie:
                            # fill forward with last known
                            last = list(fx_serie.values())[-1]
                            fx_serie[b["d"]] = last
            else:
                # 5m
                raw = self._yahoo.kerzen_5m(inst.yahoo, spanne)
                ccy = inst.waehrung
                # For 5m: use daily FX (one rate per day)
                fx_serie = {}
                if ccy and ccy != "EUR":
                    tage = {_ts_to_datum_approx(k["t"]) for k in raw}
                    for d in tage:
                        fx = waehrung.fx_fuer_tag(d, ccy, self._cache)
                        if fx:
                            fx_serie[d] = fx
                bars = raw
        except QuelleFehler:
            veraltet = True
            bars = []
            ccy = inst.waehrung
            fx_serie = {}

        # Convert raw dicts to Kerze objects
        from app.backend.zeit import handelstag as _handelstag
        kerzen_obj = [
            Kerze(
                t=int(b["t"]),
                tag=b.get("d") or b.get("tag") or _handelstag(int(b["t"]), inst.boerse),
                o=float(b.get("o") or b.get("open") or 0),
                h=float(b.get("h") or b.get("high") or 0),
                l=float(b.get("l") or b.get("low") or 0),
                c=float(b.get("c") or b.get("close") or 0),
                v=int(b.get("v") or b.get("volume") or 0),
            )
            for b in bars
        ]

        # Merge today's 5m candle into daily
        if intervall == "1d" and not veraltet:
            from app.backend.zeit import ts_jetzt
            from app.backend import aggregation as _agg
            heute = _handelstag_heute(inst.boerse)
            try:
                raw_5m = self._yahoo.kerzen_5m(inst.yahoo, "5d")
                from app.backend.zeit import handelstag as _ht
                kerzen_5m_obj = [
                    Kerze(t=int(k["t"]), tag=_ht(int(k["t"]), inst.boerse),
                          o=float(k["o"]), h=float(k["h"]), l=float(k["l"]),
                          c=float(k["c"]), v=int(k["v"]))
                    for k in raw_5m
                ]
                heute_kerze = _agg.tageskerze_aus_fuenf(kerzen_5m_obj, heute)
                if heute_kerze:
                    if kerzen_obj and kerzen_obj[-1].tag == heute:
                        kerzen_obj[-1] = heute_kerze
                    else:
                        kerzen_obj.append(heute_kerze)
            except Exception:
                pass

        # EUR conversion
        fx_val: float | None = None
        if ccy and ccy.upper() == "GBP" or ccy.upper() in ("GBX", "GBP") if ccy else False:
            kerzen_obj = waehrung.in_eur_gbp(kerzen_obj, fx_serie)
            fx_val = list(fx_serie.values())[-1] if fx_serie else None
        elif ccy and ccy != "EUR":
            kerzen_obj = waehrung.in_eur(kerzen_obj, fx_serie)
            fx_val = list(fx_serie.values())[-1] if fx_serie else None

        return KerzenSatz(
            kerzen=kerzen_obj,
            waehrung="EUR",
            fx=fx_val,
            stand=int(time.time()),
            veraltet=veraltet,
        )

    def live_kurs(self, inst: Instrument) -> LiveKurs:
        return self._ls.live_kurs(inst)

    def fx(self, waehrung_ccy: str) -> float:
        return self._yahoo.fx_jetzt(waehrung_ccy)

    def suche(self, text: str) -> list[Instrument]:
        from app.backend import instrumente as _inst
        return _inst.suche(text, self._yahoo, self._cache)

    def turbo_daten(self, isin: str) -> dict:
        from app.backend import skills_bruecke
        turbo = skills_bruecke.turbo
        try:
            src = turbo.Source()
            return turbo.get_turbo(src, isin)
        except Exception:
            return {}


def _ts_to_datum_approx(ts: int) -> str:
    import datetime
    return datetime.datetime.utcfromtimestamp(ts).date().isoformat()


def _handelstag_heute(boerse: str) -> str:
    from app.backend.zeit import TZ_BERLIN, TZ_NY, TZ_UTC
    import datetime
    tz = TZ_BERLIN if boerse == "xetra" else TZ_NY
    return datetime.datetime.now(tz=TZ_UTC).astimezone(tz).date().isoformat()
