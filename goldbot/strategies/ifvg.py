"""«Два FVG пересекаются» на H1 (стратегия из видео, reports/ifvg_research.md).

BUY (SELL — зеркально):
1. Цена сняла последний свинг-лой H1 (пивот 3/3) — обновила минимум.
2. В этом падении (свечи от 3 до снятия и 2 после) остался медвежий FVG: high 3-й свечи < low 1-й, ≥ 0.1 ATR14.
3. В течение 24 часов свеча H1 закрылась выше FVG (FVG пробит — стал IFVG).
4. В рывке вверх остался бычий FVG (low 3-й свечи > high 1-й), и он пересекается с медвежьим.
5. Цена в течение 24 часов вернулась к верхней границе пересечения (не задев минимум снятия) — сигнал
   на свече M15, которая до неё дошла. Стоп и тейк — как у остальных стратегий бота.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..indicators import atr

P, W, K, MIN_FVG, BUF = 3, 3, 24, 0.1, 0.1


def _buy_setups(nat: pd.DataFrame) -> list[tuple[int, float, float]]:
    """(бар H1, после которого ждём вход; цена входа; уровень отмены) для покупок."""
    h, l, c = (nat[k].to_numpy() for k in ("high", "low", "close"))
    a = atr(nat, 14).to_numpy()
    n = len(nat); out = []
    SH, SL = [], []
    used_l = -1
    pend: list[int] = []
    for i in range(n):
        k = i - P
        if k >= P:
            if h[k] == h[k - P:k + P + 1].max():
                SH.append(k)
            if l[k] == l[k - P:k + P + 1].min():
                SL.append((l[k], k))
        if np.isnan(a[i]) or not SH or not SL:
            continue
        lv, li = SL[-1]
        if li != used_l and l[i] < lv:
            used_l = li
            pend.append(i)
        keep = []
        for s in pend:
            if i - s > K:
                continue
            fv = None
            for j in range(max(2, s - W), min(i + 1, s + 3)):
                if h[j] < l[j - 2] and l[j - 2] - h[j] >= MIN_FVG * a[s]:
                    fv = (j, l[j - 2], h[j])
            if fv is None:
                if i < s + 3:
                    keep.append(s)
                continue
            j, top, bot = fv
            if i <= j:
                keep.append(s); continue
            if c[i] > top:
                for m in range(j + 1, min(n, i + 3)):
                    if m >= 2 and l[m] > h[m - 2] and l[m] - h[m - 2] >= MIN_FVG * a[i]:
                        ot, ob = min(top, l[m]), max(bot, h[m - 2])
                        if ot > ob:
                            stop = l[min(s, m):max(i, m) + 1].min() - BUF * a[i]
                            if 0.3 * a[i] <= ot - stop <= 8.0 * a[i]:
                                out.append((max(i, m), ot, stop))
                            break
                continue
            keep.append(s)
        pend = keep
    return out


def double_fvg_h1(df: pd.DataFrame) -> np.ndarray:
    """Сигналы на M15 (+1 / −1 / 0). Сетапы — только по закрытым свечам H1, вход — по свечам M15."""
    nat = df.resample("1h", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    # незакрытый последний час в поиск сетапов не идёт
    full = nat.index + pd.Timedelta(minutes=45) <= df.index[-1] if len(df) else np.zeros(0, bool)
    closed = nat[full]
    flip = closed.assign(open=-closed.open, high=-closed.low, low=-closed.high, close=-closed.close)
    S = [(s, 1, px, st) for s, px, st in _buy_setups(closed)]
    S += [(s, -1, -px, -st) for s, px, st in _buy_setups(flip)]
    h15, l15 = df.high.to_numpy(), df.low.to_numpy()
    spr = df.spread.to_numpy() if "spread" in df else np.zeros(len(df))
    pos = df.index.get_indexer
    h, l = nat.high.to_numpy(), nat.low.to_numpy(); n = len(nat)
    sig = np.zeros(len(df), dtype=np.int8)
    for s, d, px, stop in S:
        for j in range(s + 1, min(s + K, n - 1) + 1):
            if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):
                break
            if (d == 1 and l[j] <= px) or (d == -1 and h[j] >= px):
                a0 = pos([nat.index[j]])[0]
                if a0 >= 0:
                    for q in range(a0, min(len(df), a0 + 4)):
                        if (d == 1 and l15[q] + spr[q] <= px) or (d == -1 and h15[q] >= px):
                            sig[q] = d; break
                break
    return sig
