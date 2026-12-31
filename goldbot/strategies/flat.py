"""Стратегии для флэта (reports/range_regime_research.md, 31.12.2026).

Бот сам понимает, что рынок в боковике: ADX(14) последней закрытой свечи H4 ниже порога. Только тогда
торгуется отбой от края диапазона на H1. В тренде (ADX выше порога) сигналов нет.

* kc_flat — отбой от канала Кельтнера H1 (EMA 20 ± 2 ATR 20), когда ADX H4 < 20
* st_flat — стохастик H1 (14, сглаживание 3) выходит из зоны < 20 / > 80, когда ADX H4 < 18

Сигнал — на свече M15, которой закрывается час (свечи H1 и H4 с 00:00 UTC). Флэт — по последней H4, закрытой
к началу этой свечи M15 (H4, которая закрывается вместе с часом, ещё не учитывается, как в бэктесте).

В боте keltner_h1 / stoch_h1 дают вход, а флэт движок проверяет по свечам H4 (h4_is_flat): 1000 свечей M15 мало,
чтобы ADX H4 сошёлся (совпадение с полной историей 74 %; по 1000 свечей H4 — 100 %).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..indicators import adx, atr


def _bars(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    return df.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def flat_h4(df: pd.DataFrame, adx_max: float) -> np.ndarray:
    """True на свечах M15, где ADX(14) последней закрытой H4 ниже adx_max (рынок во флэте)."""
    h4 = _bars(df, "4h")
    flat = pd.Series((adx(h4, 14) < adx_max).astype(float), index=h4.index + pd.Timedelta(hours=4))
    return np.nan_to_num(flat.reindex(df.index, method="ffill").to_numpy()) > 0


def _on_h1_close(x: np.ndarray, h1: pd.DataFrame, df: pd.DataFrame) -> np.ndarray:
    s = pd.Series(x, index=h1.index + pd.Timedelta(minutes=45))
    return s.reindex(df.index).fillna(0).to_numpy().astype(np.int8)


def h4_is_flat(h4: pd.DataFrame, bar: pd.Timestamp, adx_max: float) -> bool:
    """Флэт для сигнала на свече M15 bar: ADX(14) последней H4, закрытой не позже начала bar, ниже adx_max."""
    done = h4[h4.index + pd.Timedelta(hours=4) <= bar]
    if len(done) < 30:
        return False
    return bool(adx(done, 14)[-1] < adx_max)


def keltner_h1(df: pd.DataFrame, n: int = 20, k: float = 2.0) -> np.ndarray:
    """Свеча H1 дошла до нижней границы канала Кельтнера и закрылась выше неё бычьей — BUY;
    до верхней и закрылась ниже медвежьей — SELL (без проверки флэта)."""
    h1 = _bars(df, "1h")
    mid = h1.close.ewm(span=n, adjust=False).mean()
    a = atr(h1, n)
    up, lo = mid + k * a, mid - k * a
    buy = (h1.low <= lo) & (h1.close > lo) & (h1.close > h1.open)
    sell = (h1.high >= up) & (h1.close < up) & (h1.close < h1.open)
    return _on_h1_close(np.where(buy, 1, np.where(sell, -1, 0)), h1, df)


def stoch_h1(df: pd.DataFrame, n: int = 14, smooth: int = 3) -> np.ndarray:
    """Стохастик H1 (%K n, сглаженный smooth) поднялся выше 20 — BUY, опустился ниже 80 — SELL
    (без проверки флэта)."""
    h1 = _bars(df, "1h")
    lo, hi = h1.low.rolling(n).min(), h1.high.rolling(n).max()
    kk = (100 * (h1.close - lo) / (hi - lo)).rolling(smooth).mean()
    x = np.where((kk.shift() < 20) & (kk >= 20), 1, np.where((kk.shift() > 80) & (kk <= 80), -1, 0))
    return _on_h1_close(x, h1, df)


KC_ADX, ST_ADX = 20.0, 18.0   # порог ADX H4 «флэта» у kc_flat и st_flat


def keltner_flat(df: pd.DataFrame, adx_max: float = KC_ADX) -> np.ndarray:
    """kc_flat по одной истории M15 (бэктест): вход keltner_h1 только во флэте."""
    return np.where(flat_h4(df, adx_max), keltner_h1(df), 0).astype(np.int8)


def stoch_flat(df: pd.DataFrame, adx_max: float = ST_ADX) -> np.ndarray:
    """st_flat по одной истории M15 (бэктест): вход stoch_h1 только во флэте."""
    return np.where(flat_h4(df, adx_max), stoch_h1(df), 0).astype(np.int8)
