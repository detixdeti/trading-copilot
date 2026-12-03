from __future__ import annotations
from app.backend.datasource.basis import Kerze


def true_range(kerzen: list[Kerze]) -> list[float]:
    """TR[0] = h-l. TR[i] = max(h-l, |h-prev_c|, |l-prev_c|)."""
    result = []
    for i, k in enumerate(kerzen):
        if i == 0:
            result.append(k.h - k.l)
        else:
            prev_c = kerzen[i - 1].c
            result.append(max(k.h - k.l, abs(k.h - prev_c), abs(k.l - prev_c)))
    return result


def atr(kerzen: list[Kerze], n: int = 14) -> list[float | None]:
    """Simple average of last n TRs (like ideas.atr).
    If fewer than n candles: average over all available."""
    trs = true_range(kerzen)
    result: list[float | None] = []
    for i in range(len(kerzen)):
        start = max(0, i - n + 1)
        window = trs[start:i + 1]
        result.append(round(sum(window) / len(window), 4))
    return result


def stop_vorschlag(
    kerzen: list[Kerze],
    tageskerzen: list[Kerze],
    atr_aus_zeitraum: bool = False,
    faktor: float = 2.0,
) -> dict | None:
    """Stop = last close - faktor * ATR(14).
    atr_aus_zeitraum=False → ATR from tageskerzen (default).
    atr_aus_zeitraum=True → ATR from kerzen.
    Returns None if stop <= 0 or not enough data."""
    basis_kerzen = kerzen if atr_aus_zeitraum else tageskerzen
    if not basis_kerzen or not kerzen:
        return None

    atr_serie = atr(basis_kerzen)
    atr_wert = next((v for v in reversed(atr_serie) if v is not None), None)
    if atr_wert is None:
        return None

    letzter_schluss = kerzen[-1].c
    stop_preis = letzter_schluss - faktor * atr_wert

    if stop_preis <= 0:
        return None

    basis_text = "ATR(14) aus gewähltem Zeitraum" if atr_aus_zeitraum else "ATR(14) Tageskerzen"
    return {
        "preis": round(stop_preis, 4),
        "atr": round(atr_wert, 4),
        "faktor": faktor,
        "basis": basis_text,
        "text": f"Stop-Vorschlag {faktor:.0f} × ATR unter dem Kurs",
    }
