"""Стратегии, которые бот использует в реальном времени, и описание ожидаемого сетапа."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from .i18n import t
from .strategies.fvg_bos import fvg_bos_signals
from .strategies.flat import KC_ADX, ST_ADX, keltner_h1, stoch_h1
from .strategies.ifvg import double_fvg_h1
from .strategies.popular import days_breakout, donchian_breakout, donchian_h1, kama_h4, klinger_h4, prev_day_rebound
from .strategies.research import squeeze_breakout, swing_sweep
from .strategies.sessions import asian_breakout_day, asian_range_breakout, bank_manipulation, silver_bullet


@dataclass(frozen=True)
class LiveStrategy:
    key: str
    title: str
    timeframe: str
    signals: Callable[[pd.DataFrame], np.ndarray]
    backtest_note: str
    daily_trend: bool = False   # сигналы только по дневному тренду (close последнего закрытого дня vs EMA50)
    # несколько стратегий сразу: фильтр тренда к каждой, берётся первая сработавшая по тренду
    parts: tuple = ()
    # стратегия для флэта: сигнал только когда ADX(14) последней закрытой H4 ниже flat_adx (движок проверяет
    # по свечам H4, goldbot/strategies/flat.py). 0 — без проверки
    flat_adx: float = 0.0


def _combo(df: pd.DataFrame) -> np.ndarray:
    a, b = asian_range_breakout(df), silver_bullet(df)
    return np.where(a != 0, a, b)


def _fvg_raw(df: pd.DataFrame) -> np.ndarray:
    return fvg_bos_signals(df)



# Ключи стратегий с общим описанием «что ждёт бот» (тренд + текст exp_<key>)
GENERIC = {"squeeze", "donchian", "fvg_m15", "liq_m15", "amd", "asia", "donchian_h1", "days5", "kama_h4", "klinger_h4", "pdl", "fvg2_h1",
           "kc_flat", "st_flat"}

STRATEGIES = {
    "combo": LiveStrategy(
        "combo", "ICT Silver Bullet + пробой азиатского диапазона", "15min", _combo,
        "Бэктест XAUUSD 2023–2026, SL 100 / TP 200 пипсов: 632 сделки, винрейт 36.6%, +6100 пипсов"),
    "fvg": LiveStrategy(
        "fvg", "OB + FVG + BOS по тренду EMA200", "1h",
        lambda df: fvg_bos_signals(df, trend_filter=True),
        "Бэктест XAUUSD 2023–2026, SL 100 / TP 200 пипсов: 283 сделки, винрейт 37.8%, +3800 пипсов"),
    # ── самые прибыльные на M15 (без привязки к сессиям). Сигналов на M5 нет: на M5 слишком много шума ──
    "squeeze": LiveStrategy(
        "squeeze", "Squeeze (Боллинджер в Кельтнере) по дневному тренду", "15min", squeeze_breakout,
        "Бэктест XAUUSD 2023–2026, SL 100 / TP 200 пипсов: 441 сделка, винрейт 40.8%, +9900 пипсов",
        daily_trend=True),
    "donchian": LiveStrategy(
        "donchian", "Пробой канала Дончиана 20 по тренду EMA200", "15min", donchian_breakout,
        "Бэктест XAUUSD 2023–2026, SL 100 / TP 200 пипсов: 1635 сделок, винрейт 34.7%, +6900 пипсов"),
    "fvg_m15": LiveStrategy(
        "fvg_m15", "OB + FVG + BOS по дневному тренду", "15min", _fvg_raw,
        "Бэктест XAUUSD 2023–2026, SL 100 / TP 200 пипсов: 647 сделок, винрейт 38.5%, +10000 пипсов",
        daily_trend=True),
    "liq_m15": LiveStrategy(
        "liq_m15", "Снятие ликвидности за свингом по дневному тренду", "15min", swing_sweep,
        "Бэктест XAUUSD 2023–2026, SL 100 / TP 200 пипсов: 967 сделок, винрейт 36.4%, +8900 пипсов",
        daily_trend=True),
    "amd": LiveStrategy(
        "amd", "Манипуляция банка: Азия — диапазон, Лондон — вынос ликвидности, Нью-Йорк — вход", "15min",
        bank_manipulation,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR / тейк 3 ATR: 386 сделок, тейков 46%, +54R"),
    # reports/indicator_research.md: добавляют прибыль портфелю в обеих половинах истории и на зеркальном графике
    "asia": LiveStrategy(
        "asia", "Пробой азиатского диапазона (00–07 Лондона) до 16:00 Лондона", "15min", asian_breakout_day,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 613 сделок, в плюсе 51%, +22R"),
    "donchian_h1": LiveStrategy(
        "donchian_h1", "Пробой канала Дончиана 100 H1 по дневному тренду", "15min", donchian_h1,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 282 сделки, в плюсе 56%, +61R",
        daily_trend=True),
    # reports/profit2_research.md
    "days5": LiveStrategy(
        "days5", "Пробой максимума / минимума 5 дней по дневному тренду", "15min", days_breakout,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 235 сделок, в плюсе 56%, +43R",
        daily_trend=True),
    # reports/profit3_research.md, вторая волна
    "kama_h4": LiveStrategy(
        "kama_h4", "Пересечение KAMA H4 по дневному тренду", "15min", kama_h4,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 196 сделок, в плюсе 57%, +30R",
        daily_trend=True),
    # reports/profit3_research.md, третья волна. Нужен тиковый объём в свечах; без объёма сигналов нет
    "klinger_h4": LiveStrategy(
        "klinger_h4", "Klinger Volume Oscillator H4 по дневному тренду", "15min", klinger_h4,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 289 сделок, в плюсе 55%, +33R",
        daily_trend=True),
    # reports/pdlevels_research.md: бот +863 % вместо +823 %, просадка 25 % вместо 29 %. На проп-счета не идёт
    "pdl": LiveStrategy(
        "pdl", "Отбой от максимума / минимума прошлого дня", "15min", prev_day_rebound,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 175 сделок, +0.23R в среднем"),
    # reports/ifvg_research.md (стратегия из видео): бот +883 % вместо +863 %, просадка 23.5 % вместо 25.2 %.
    # На проп-счета не идёт
    "fvg2_h1": LiveStrategy(
        "fvg2_h1", "Два FVG пересекаются (H1)", "15min", double_fvg_h1,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 78 сделок, +0.14R в среднем"),
    # reports/range_regime_research.md: стратегии только для флэта (ADX H4 низкий) — бот +1252 % вместо +1180 %,
    # просадка 21.9 % вместо 25.6 %, лучше на обеих половинах истории, со стрессом и на зеркале. На проп-счета не идут
    "kc_flat": LiveStrategy(
        "kc_flat", "Флэт: отбой от канала Кельтнера H1", "15min", keltner_h1,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 50 сделок, в плюсе 62%, +16R",
        flat_adx=KC_ADX),
    "st_flat": LiveStrategy(
        "st_flat", "Флэт: стохастик H1 выходит из зоны 20 / 80", "15min", stoch_h1,
        "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, безубыток, тейк 3R: 53 сделки, в плюсе 64%, +16R",
        flat_adx=ST_ADX),
    # повторный вход после выноса стопа даёт движок (SignalEngine.reentry_direction), reports/reentry_research.md
    "re": LiveStrategy(
        "re", "Повторный вход после выноса стопа", "15min", lambda df: np.zeros(len(df), dtype=np.int8),
        "Бэктест XAUUSD 12.2023–08.2026: 576 повторных входов, в плюсе 53 %, +0.12R в среднем; бот +780 % вместо +675 %"),
    # сигнал по срочной новости даёт движок (SignalEngine._breaking_tick), не свечи; в портфель стратегий не входит
    "news": LiveStrategy(
        "news", "Срочная новость", "15min", lambda df: np.zeros(len(df), dtype=np.int8),
        "Сигнал по резкой новости (оценка Claude), на истории не проверяется"),
}


# STRATEGY=all — самые прибыльные стратегии на M15 (по одной на сетап, чтобы один и тот же сигнал не приходил
# дважды). У каждой не больше одной открытой сделки, а встречный сигнал (против открытой сделки) не даётся.
PORTFOLIO = ("squeeze", "donchian", "fvg_m15", "liq_m15", "amd", "asia", "donchian_h1", "days5", "kama_h4", "klinger_h4",
             "pdl", "fvg2_h1", "kc_flat", "st_flat")


def resolve_keys(spec: str) -> list[str]:
    """«all» → PORTFOLIO, «a,b» → [a, b], иначе одна стратегия."""
    keys = list(PORTFOLIO) if spec.strip() == "all" else [k.strip() for k in spec.split(",") if k.strip()]
    unknown = [k for k in keys if k not in STRATEGIES]
    if unknown or not keys:
        raise ValueError(f"неизвестные стратегии: {unknown or spec}")
    return keys


DAILY_EMA = 50


def daily_trend_side(daily: pd.DataFrame, now: pd.Timestamp) -> int:
    """+1 / -1 / 0: close последней ЗАКРЫТОЙ дневной свечи (UTC) выше / ниже EMA50 дневных close."""
    today = _utc(now).tz_convert(None).normalize()
    idx = daily.index.tz_convert(None) if daily.index.tz is not None else daily.index
    closed = daily.close[idx < today]
    if len(closed) < 2:
        return 0
    e = closed.ewm(span=DAILY_EMA, adjust=False).mean().iloc[-1]
    return int(np.sign(closed.iloc[-1] - e))


def _utc(ts: pd.Timestamp) -> pd.Timestamp:
    return ts.tz_localize("UTC") if ts.tzinfo is None else ts


def expected_setup(df: pd.DataFrame, strategy_key: str, now: pd.Timestamp, tz: str, lang: str = "ru",
                   trend: int = 0) -> str:
    """Текст «что бот ждёт» по закрытым свечам df (UTC); trend — дневной тренд для стратегий с daily_trend."""
    now = _utc(now)
    fmt = lambda x: x.tz_convert(tz).strftime("%H:%M")  # noqa: E731
    if strategy_key == "fvg":
        last = df.iloc[-1]
        up = last.close > df.close.ewm(span=200, adjust=False).mean().iloc[-1]
        return t(lang, "exp_fvg", trend=t(lang, "exp_trend_up" if up else "exp_trend_down"))

    if strategy_key in GENERIC:
        lines = [t(lang, f"exp_{strategy_key}"), t(lang, "exp_confirm")]
        if STRATEGIES[strategy_key].daily_trend:
            lines.insert(0, t(lang, "exp_daily_trend",
                              trend=t(lang, "exp_trend_up" if trend >= 0 else "exp_trend_down")))
        return "\n".join(lines)
    parts = []
    idx = df.index.tz_localize("UTC") if df.index.tz is None else df.index
    # пробой азиатского диапазона
    ldn = now.tz_convert("Europe/London")
    day = ldn.normalize()
    lmask = (idx.tz_convert("Europe/London") >= day) & (idx.tz_convert("Europe/London") < day + pd.Timedelta(hours=7))
    win_start = day + pd.Timedelta(hours=7)
    win_end = day + pd.Timedelta(hours=11)
    if lmask.any():
        hi, lo = df.high[lmask].max(), df.low[lmask].min()
        if ldn < win_start:
            parts.append(t(lang, "exp_asia_forming", lo=f"{lo:.2f}", hi=f"{hi:.2f}",
                           start=fmt(win_start), end=fmt(win_end)))
        elif ldn < win_end:
            after = df[(idx.tz_convert("Europe/London") >= win_start)]
            broke = ((after.close > hi) | (after.close < lo)).any()
            if broke:
                parts.append(t(lang, "exp_asia_broken"))
            else:
                parts.append(t(lang, "exp_asia_setup", hi=f"{hi:.2f}", lo=f"{lo:.2f}", end=fmt(win_end)))
    if not parts or ldn >= win_end:
        nxt = win_start if ldn < win_start else win_start + pd.Timedelta(days=1)
        parts.append(t(lang, "exp_asia_next", when=f"{nxt.tz_convert(tz):%d.%m %H:%M}"))

    # Silver Bullet
    ny = now.tz_convert("America/New_York")
    nday = ny.normalize()
    s, e = nday + pd.Timedelta(hours=10), nday + pd.Timedelta(hours=11)
    nymask = idx.tz_convert("America/New_York") >= nday
    day_open = df.open[nymask].iloc[0] if nymask.any() else None
    if ny < e and day_open is not None:
        side = "BUY" if df.close.iloc[-1] > day_open else "SELL"
        parts.append(t(lang, "exp_sb_window", start=fmt(s), end=fmt(e), open=f"{day_open:.2f}",
                       pos=t(lang, "exp_above" if side == "BUY" else "exp_below"), side=side))
    else:
        nxt = s if ny < s else s + pd.Timedelta(days=1)
        parts.append(t(lang, "exp_sb_next", when=f"{nxt.tz_convert(tz):%d.%m %H:%M}"))
    parts.append(t(lang, "exp_confirm"))
    return "\n".join(parts)
