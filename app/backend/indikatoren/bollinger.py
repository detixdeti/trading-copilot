from __future__ import annotations
import math
from app.backend.datasource.basis import Kerze


def bollinger(
    kerzen: list[Kerze], n: int = 20, k: float = 2.0
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    """Returns (mitte, oben, unten). σ = population std dev (like TradingView)."""
    mitte: list[float | None] = []
    oben: list[float | None] = []
    unten: list[float | None] = []
    for i, _ in enumerate(kerzen):
        if i < n - 1:
            mitte.append(None)
            oben.append(None)
            unten.append(None)
        else:
            fenster = [k2.c for k2 in kerzen[i - n + 1:i + 1]]
            mean = sum(fenster) / n
            variance = sum((x - mean) ** 2 for x in fenster) / n
            sigma = math.sqrt(variance)
            mitte.append(round(mean, 4))
            oben.append(round(mean + k * sigma, 4))
            unten.append(round(mean - k * sigma, 4))
    return mitte, oben, unten
