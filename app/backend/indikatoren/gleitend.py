from __future__ import annotations
from app.backend.datasource.basis import Kerze


def sma(kerzen: list[Kerze], n: int) -> list[float | None]:
    """SMA_n[i] = mean(c[i-n+1..i]). None for i < n-1."""
    result: list[float | None] = []
    for i, k in enumerate(kerzen):
        if i < n - 1:
            result.append(None)
        else:
            result.append(sum(k2.c for k2 in kerzen[i - n + 1:i + 1]) / n)
    return result


def kreuzungen(
    sma_kurz: list[float | None],
    sma_lang: list[float | None],
    kerzen: list[Kerze],
) -> list[dict]:
    """Golden/Death Cross markers. No marker on the first computable bar."""
    result = []
    # Find first index where both are not None
    erste_beide = next(
        (i for i in range(len(kerzen)) if sma_kurz[i] is not None and sma_lang[i] is not None),
        None,
    )
    if erste_beide is None:
        return result

    for i in range(erste_beide + 1, len(kerzen)):
        a_kurz, a_lang = sma_kurz[i - 1], sma_lang[i - 1]
        b_kurz, b_lang = sma_kurz[i], sma_lang[i]
        if any(v is None for v in (a_kurz, a_lang, b_kurz, b_lang)):
            continue
        # Golden cross: kurz crosses above lang
        if a_kurz <= a_lang and b_kurz > b_lang:
            result.append({
                "t": kerzen[i].t,
                "art": "golden",
                "text": f"Golden Cross: Schnitt über Linie",
            })
        # Death cross: kurz crosses below lang
        elif a_kurz >= a_lang and b_kurz < b_lang:
            result.append({
                "t": kerzen[i].t,
                "art": "death",
                "text": f"Death Cross: Schnitt unter Linie",
            })
    return result
