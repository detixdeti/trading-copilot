from __future__ import annotations
from app.backend.datasource.basis import Kerze


def rsi(kerzen: list[Kerze], n: int = 14) -> list[float | None]:
    """Wilder RSI.
    First n gains/losses: simple average.
    Then: avg = (avg*(n-1) + new) / n.
    G=V=0 → 50. V=0 & G>0 → 100. None for i < n.
    NOTE: G=V=0 returns 50, not 100 (differs from ideas.rsi; documented in tests).
    """
    result: list[float | None] = [None] * len(kerzen)
    if len(kerzen) < n + 1:
        return result

    gains = []
    losses = []
    for i in range(1, n + 1):
        diff = kerzen[i].c - kerzen[i - 1].c
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))

    avg_gain = sum(gains) / n
    avg_loss = sum(losses) / n

    def _rsi_val(g: float, v: float) -> float:
        if g == 0.0 and v == 0.0:
            return 50.0
        if v == 0.0:
            return 100.0
        return 100.0 - 100.0 / (1.0 + g / v)

    result[n] = round(_rsi_val(avg_gain, avg_loss), 2)

    for i in range(n + 1, len(kerzen)):
        diff = kerzen[i].c - kerzen[i - 1].c
        g = max(diff, 0.0)
        v = max(-diff, 0.0)
        avg_gain = (avg_gain * (n - 1) + g) / n
        avg_loss = (avg_loss * (n - 1) + v) / n
        result[i] = round(_rsi_val(avg_gain, avg_loss), 2)

    return result
