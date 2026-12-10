"""Профиль объёма по тиковому объёму свечей (замена стакана Bookmap: у спотового золота общего стакана нет).

POC — цена, где за период прошло больше всего объёма; VAH / VAL — границы зоны, где прошло 70 % объёма.
«Стена» — POC последних нескольких дней: сделка, у которой такая стена стоит прямо впереди, чаще упирается в неё
(reports/volprofile_research.md).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def profile_levels(df: pd.DataFrame, period: str = "1D", lookback: int = 1, step: float = 0.5):
    """POC / VAH / VAL за lookback прошлых периодов (без текущего) — массивы длины df.
    Объём свечи делится поровну между ценовыми ячейками от low до high (шаг step $)."""
    h, l = df.high.to_numpy(float), df.low.to_numpy(float)
    v = np.nan_to_num(df.volume.to_numpy(float))
    key = df.index.to_period("W").start_time if period == "1W" else df.index.floor(period)
    key = np.asarray(key)
    uniq, first = np.unique(key, return_index=True)
    bounds = list(first) + [len(df)]
    per = []
    for i in range(len(uniq)):
        a, b = bounds[i], bounds[i + 1]
        lo0, hi0 = l[a:b].min(), h[a:b].max()
        hist = np.zeros(int((hi0 - lo0) / step) + 2)
        for j in range(a, b):
            i0, i1 = int((l[j] - lo0) / step), int((h[j] - lo0) / step)
            hist[i0:i1 + 1] += v[j] / (i1 - i0 + 1)
        per.append((lo0, hist))
    out = np.full((len(uniq), 3), np.nan)
    for i in range(lookback, len(uniq)):
        lo0 = min(per[k][0] for k in range(i - lookback, i))
        top = max(per[k][0] + len(per[k][1]) * step for k in range(i - lookback, i))
        hist = np.zeros(int((top - lo0) / step) + 2)
        for k in range(i - lookback, i):
            s = int(round((per[k][0] - lo0) / step))
            hist[s:s + len(per[k][1])] += per[k][1]
        tot = hist.sum()
        if not tot > 0:
            continue                                   # нет объёма в свечах
        p = int(hist.argmax()); lo_i = hi_i = p; acc = hist[p]
        while acc < 0.7 * tot:
            up = hist[hi_i + 1] if hi_i + 1 < len(hist) else -1
            dn = hist[lo_i - 1] if lo_i > 0 else -1
            if up >= dn:
                hi_i += 1; acc += up
            else:
                lo_i -= 1; acc += dn
        out[i] = (lo0 + (p + 0.5) * step, lo0 + (hi_i + 1) * step, lo0 + lo_i * step)
    pos = np.searchsorted(uniq, key)
    return out[pos, 0], out[pos, 1], out[pos, 2]


def range_atr(df: pd.DataFrame, n: int = 14) -> np.ndarray:
    return (df.high - df.low).rolling(n).mean().to_numpy()


def wall_ahead(df: pd.DataFrame, levels, dist: float = 1.0):
    """Маски (для покупки, для продажи): уровень стоит выше / ниже close ближе dist ATR."""
    c = df.close.to_numpy(float); a = range_atr(df)
    up = np.zeros(len(df), bool); dn = np.zeros(len(df), bool)
    for lv in levels:
        up |= (lv > c) & (lv - c < dist * a)
        dn |= (lv < c) & (c - lv < dist * a)
    return up, dn


def wall_blocks(df15: pd.DataFrame, d: int, days: int = 5, dist: float = 1.0) -> float | None:
    """Для живого бота: POC последних days дней стоит по ходу сделки d ближе dist ATR (M15) — вернуть этот уровень,
    иначе None. Нет объёма или мало свечей — None (фильтр не мешает)."""
    if days <= 0 or dist <= 0 or "volume" not in df15 or len(df15) < 30 or not (df15.volume.fillna(0) > 0).any():
        return None
    poc, _, _ = profile_levels(df15, "1D", days)
    up, dn = wall_ahead(df15, [poc], dist)
    if (d == 1 and up[-1]) or (d == -1 and dn[-1]):
        return float(poc[-1])
    return None
