"""Сигналы по уровням прошлого дня (05.12.2026): максимум (PDH) и минимум (PDL) вчерашнего дня UTC —
вход на пробое или на отбое от них. Проверка как 11-я стратегия на боте как сейчас (после PR 108:
10 стратегий + повторный вход, потолок риска 1.5 %, стоп дня после 4-го SL, защита перед NFP/CPI/ФРС,
лот ×1.5 при подтверждённом направлении). Стоп 2 ATR, 50 % на +1R, тейк 3R — как у остальных.

    python scripts/pdlevels_research.py      # таблица: reports/pdlevels_table.md
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import profit6_research as P6
import indicator_research as R
from goldbot.strategies.research import htf_trend
from goldbot.strategies.popular import prev_day_rebound

NC, W = P6.NC, P6.W
KEYS10 = list(NC.KEYS10)
PIP = 0.10


def levels(df):
    day = df.index.normalize()
    d = df.resample("1D").agg({"high": "max", "low": "min"}).dropna()
    return d.high.shift().reindex(day).to_numpy(), d.low.shift().reindex(day).to_numpy(), day


def first_n(sig, day, n=1):
    s = pd.Series(sig, index=pd.RangeIndex(len(sig)))
    cnt = s.ne(0).groupby(np.asarray(day)).cumsum().to_numpy()
    return np.where((sig != 0) & (cnt <= n), sig, 0).astype(np.int8)


def hours_ok(df, h0, h1):
    h = df.index.hour
    return np.asarray((h >= h0) & (h < h1)) if h0 is not None else np.ones(len(df), bool)


def breakout(df, D, n=1, trend=True, buf=0.0, hrs=(None, None)):
    """Закрытие M15 за PDH / PDL (+ buf ATR), первые n за день."""
    hi, lo, day = levels(df)
    c = df.close.to_numpy(); atr = D["sl"] * PIP / 2
    sig = np.where(c > hi + buf * atr, 1, np.where(c < lo - buf * atr, -1, 0))
    sig = np.where(hours_ok(df, *hrs), sig, 0)
    if trend:
        sig = np.where(sig == htf_trend(df, "1D", 50), sig, 0)
    return first_n(sig, day, n)


def rebound(df, D, n=1, trend=None, tol=0.0, hrs=(None, None)):
    """Отбой: свеча дошла до PDH (high ≥ PDH − tol·ATR) и закрылась ниже PDH → продажа; от PDL — покупка.
    trend: None — без фильтра, 'with' — только по дневному тренду, 'against' — только против."""
    hi, lo, day = levels(df)
    h, l, c, o = (df[k].to_numpy() for k in ("high", "low", "close", "open"))
    atr = D["sl"] * PIP / 2
    sell = (h >= hi - tol * atr) & (c < hi) & (c < o)
    buy = (l <= lo + tol * atr) & (c > lo) & (c > o)
    sig = np.where(sell, -1, np.where(buy, 1, 0))
    sig = np.where(hours_ok(df, *hrs), sig, 0)
    if trend:
        tr = htf_trend(df, "1D", 50)
        sig = np.where((sig == tr) if trend == "with" else (sig == -tr), sig, 0)
    return first_n(sig, day, n)


def retest(df, D, trend=True, tol=0.25, hrs=(None, None)):
    """Пробой и возврат: сегодня уже закрывались за PDH, цена вернулась к уровню (low ≤ PDH + tol·ATR)
    и закрылась над ним → покупка (для PDL зеркально). Первый ретест за день."""
    hi, lo, day = levels(df)
    h, l, c = (df[k].to_numpy() for k in ("high", "low", "close"))
    atr = D["sl"] * PIP / 2
    up = pd.Series(c > hi).groupby(np.asarray(day)).cummax().shift(fill_value=False).to_numpy()
    dn = pd.Series(c < lo).groupby(np.asarray(day)).cummax().shift(fill_value=False).to_numpy()
    newday = np.r_[True, np.asarray(day[1:] != day[:-1])]
    up = up & ~newday; dn = dn & ~newday
    buy = up & (l <= hi + tol * atr) & (c > hi)
    sell = dn & (h >= lo - tol * atr) & (c < lo)
    sig = np.where(buy, 1, np.where(sell, -1, 0))
    sig = np.where(hours_ok(df, *hrs), sig, 0)
    if trend:
        sig = np.where(sig == htf_trend(df, "1D", 50), sig, 0)
    return first_n(sig, day, 1)


def run(real, fn=None, slip=0.0, w=1.0):
    D, df, pin, Ex, F = real
    if fn is None:
        NC.KEYS10 = KEYS10
        rep = P6.run(real, slip=slip, mom=1.5, mom_r=1.0)
        rep["np"], rep["rp"] = 0, 0.0
        return rep
    sig = fn(df, D)
    keys = []
    if isinstance(sig, dict):
        extra = sig
    else:
        extra = {"pdl": sig}
    keys = list(extra)
    NC.KEYS10 = KEYS10 + keys
    W.W.update({k: w for k in keys})
    Ex2 = {**Ex, **extra}
    got = []
    orig = P6.G.report

    def rep_(t, idx):
        got.extend(t)
        return orig(t, idx)
    P6.G.report = rep_
    try:
        rep = P6.run((D, df, pin, Ex2, F), slip=slip, mom=1.5, mom_r=1.0)
    finally:
        P6.G.report = orig
        NC.KEYS10 = KEYS10
        for k in keys:
            W.W.pop(k, None)
    mine = [x for x in got if x["key"] in keys]
    rep["np"] = len(mine)
    rep["rp"] = float(np.mean([x["r"] for x in mine])) if mine else 0.0
    return rep


def variants():
    V = [("**как сейчас** (10 стратегий, +823 %)", None)]
    # пробой
    V += [("пробой PDH/PDL закрытием M15, первый за день, по дневному тренду", lambda df, D: breakout(df, D)),
          ("пробой, первый за день, без фильтра тренда", lambda df, D: breakout(df, D, trend=False)),
          ("пробой с запасом 0.25 ATR, по тренду", lambda df, D: breakout(df, D, buf=0.25)),
          ("пробой с запасом 0.5 ATR, по тренду", lambda df, D: breakout(df, D, buf=0.5)),
          ("пробой, до 2 за день, по тренду", lambda df, D: breakout(df, D, n=2)),
          ("пробой по тренду, только 07–20 UTC (Лондон + Нью-Йорк)", lambda df, D: breakout(df, D, hrs=(7, 20)))]
    # отбой
    V += [("отбой от PDH/PDL (дошла и закрылась обратно), без фильтра", lambda df, D: rebound(df, D)),
          ("отбой с допуском 0.25 ATR до уровня, без фильтра", lambda df, D: rebound(df, D, tol=0.25)),
          ("✅ **в боте** (`pdl`, prev_day_rebound): то же, ATR14 без нижней границы", lambda df, D: prev_day_rebound(df)),
          ("отбой с допуском 0.5 ATR, без фильтра", lambda df, D: rebound(df, D, tol=0.5)),
          ("отбой с допуском 0.25 ATR, без фильтра, до 2 за день", lambda df, D: rebound(df, D, tol=0.25, n=2)),
          ("отбой, по дневному тренду", lambda df, D: rebound(df, D, trend="with")),
          ("отбой, против дневного тренда", lambda df, D: rebound(df, D, trend="against")),
          ("отбой с допуском 0.25 ATR до уровня, по тренду", lambda df, D: rebound(df, D, trend="with", tol=0.25)),
          ("отбой с допуском 0.5 ATR, по тренду", lambda df, D: rebound(df, D, trend="with", tol=0.5)),
          ("отбой, по тренду, до 2 за день", lambda df, D: rebound(df, D, trend="with", n=2)),
          ("отбой, по тренду, 07–20 UTC", lambda df, D: rebound(df, D, trend="with", hrs=(7, 20)))]
    # пробой и возврат к уровню
    V += [("пробой и ретест уровня (возврат ≤ 0.25 ATR), по тренду", lambda df, D: retest(df, D)),
          ("пробой и ретест (≤ 0.5 ATR), по тренду", lambda df, D: retest(df, D, tol=0.5)),
          ("пробой и ретест (≤ 0.25 ATR), без фильтра", lambda df, D: retest(df, D, trend=False))]
    # обе версии вместе
    V += [("пробой по тренду + отбой по тренду (две стратегии)",
           lambda df, D: {"pdl_b": breakout(df, D), "pdl_r": rebound(df, D, trend="with")})]
    return V


HEAD = ("| Вариант | Сделок всего | Сделок по уровням | Их средний R | Итог | Просадка | Итог/просадка | до 07.2025 | после 07.2025 "
        "| Стресс +0.30 $ | Зеркало |\n|---|---|---|---|---|---|---|---|---|---|---|")


def main(only=None):
    real, mir = W.E.load_all()
    L = [HEAD]; print(HEAD, flush=True)
    for name, fn in variants():
        s, ss, sm = run(real, fn), run(real, fn, slip=R.SLIP), run(mir, fn)
        L.append(f"| {name} | {s['n']} | {s['np']} | {s['rp']:+.2f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['tot'] / s['dd']:.1f} "
                 f"| {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "pdlevels_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
