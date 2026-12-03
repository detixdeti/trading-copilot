from __future__ import annotations
from app.backend.datasource.basis import Kerze


def swing_hochs(kerzen: list[Kerze], k: int = 5) -> list[int]:
    """Indices of swing highs.
    h[i] > h[j] for k candles to the left.
    h[i] >= h[j] for k candles to the right.
    At plateaus the first candle counts.
    Last k candles never confirmed (future missing).
    """
    result = []
    n = len(kerzen)
    for i in range(k, n - k):
        h = kerzen[i].h
        # strictly greater than left side
        if any(kerzen[j].h >= h for j in range(i - k, i)):
            continue
        # >= right side
        if any(kerzen[j].h > h for j in range(i + 1, i + k + 1)):
            continue
        result.append(i)
    return result


def swing_tiefs(kerzen: list[Kerze], k: int = 5) -> list[int]:
    """Indices of swing lows.
    l[i] < l[j] for k candles to the left.
    l[i] <= l[j] for k candles to the right.
    """
    result = []
    n = len(kerzen)
    for i in range(k, n - k):
        l = kerzen[i].l
        if any(kerzen[j].l <= l for j in range(i - k, i)):
            continue
        if any(kerzen[j].l < l for j in range(i + 1, i + k + 1)):
            continue
        result.append(i)
    return result
