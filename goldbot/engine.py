"""Движок сигналов: проверяет рынок каждые CHECK_INTERVAL секунд.

* каждую проверку — текущая цена: закрываем открытые сигналы по TP/SL;
* когда закрылась новая свеча таймфрейма стратегии — пересчитываем стратегию,
  и если на последней закрытой свече есть сигнал — создаём его и рассылаем.
"""
from __future__ import annotations

import asyncio
import html
import re
import logging
import time
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional

import pandas as pd

from .chart import render_signal
from .data import PIP
from .db import DB
from .i18n import DEFAULT, per_lang, t
from .indicators import adx, atr, pin_bar
from .live_strategy import STRATEGIES, LiveStrategy, daily_trend_side, expected_setup, resolve_keys
from .market import TF_MINUTES, Provider
from .strategies.flat import h4_is_flat
from .volume_profile import wall_blocks

log = logging.getLogger(__name__)

CANDLES = 1000  # свечей на запрос: хватает на EMA200 и на вчерашний день даже на M5
# стратегии, сигналы которых не идут на проп-счета и в проп-сигналы (повторный вход, отбой от уровней прошлого дня,
# два FVG на H1 — на проп-челлендже не проверены)
# стратегии для флэта kc_flat / st_flat — тоже не проверены на проп-челлендже
NO_PROP_KEYS = frozenset({"re", "pdl", "fvg2_h1", "kc_flat", "st_flat"})


@dataclass
class NewSignal:
    id: int
    direction: int
    entry: float
    sl: float
    tp: float
    image: bytes
    texts: dict[str, str]  # язык → текст сигнала
    render: Optional[Callable[..., bytes]] = None  # картинка с подписями для конкретного подписчика
    sl_pips: float = 0     # стоп и тейк этого сигнала в пипсах (по ATR у каждого свои)
    tp_pips: float = 0
    strong: bool = False   # сильный сигнал: сильный фон новостей в ту же сторону (на проп-счёте риск больше)
    tp1: Optional[float] = None  # фиксация части прибыли (None — без фиксации)
    tp1_pips: float = 0
    part: float = 0               # какая доля позиции закрывается на tp1
    prop_only: bool = False       # только для проп-счетов (пробой при сильном разгоне рынка, ADX)
    size: float = 1.0             # множитель лота на обычных счетах и в сигнале (согласие стратегий)
    prop_skip: bool = False       # скоро NFP / CPI / ФРС: на проп-счета и в проп-сигналы не идёт
    key: str = ""                 # стратегия (вес риска на проп-счетах, PROP_STRATEGY_RISK)

    @property
    def text(self) -> str:
        return self.texts[DEFAULT]


OnSignal = Callable[[NewSignal], Awaitable[None]]
OnClose = Callable[[dict, str, float], Awaitable[None]]
OnDayClosed = Callable[[int], Awaitable[None]]  # сколько стопов подряд
OnLate = Callable[[dict, float, float], Awaitable[None]]  # сигнал, цена, на сколько пипсов ушла
OnPartial = Callable[[dict, float], Awaitable[None]]       # сигнал, цена: часть прибыли зафиксирована


# праздники, когда золото у брокеров не торгуется (по Нью-Йорку): 24.12 закрытие в 13:45, 25.12 и 1.01 — весь день
# до 18:00, 31.12 — без вечерней сессии (её свечи — уже 1.01 по времени сервера). Источник: oanda.com — Gold 24.12
# до 19:44 CET, 25.12 и 1.01 торговли нет. В эти часы бот не опрашивает рынок,
# не шлёт админу «рынок не проверяется» и сообщает подписчикам, что рынок закрыт.
HOLIDAY_CLOSED = {(12, 24): (13 * 60 + 45, 24 * 60), (12, 25): (0, 18 * 60),
                  (12, 31): (17 * 60, 24 * 60), (1, 1): (0, 18 * 60)}


def holiday_closed(now: pd.Timestamp) -> bool:
    """Праздничное закрытие рынка золота (HOLIDAY_CLOSED)."""
    ny = (now if now.tzinfo else now.tz_localize("UTC")).tz_convert("America/New_York")
    win = HOLIDAY_CLOSED.get((ny.month, ny.day))
    return win is not None and win[0] <= ny.hour * 60 + ny.minute < win[1]


def market_open(now: pd.Timestamp) -> bool:
    """Рынок золота: с вс 18:00 до пт 17:00 по Нью-Йорку, ежедневный перерыв 17:00–18:00, праздники (HOLIDAY_CLOSED).

    Пока рынок закрыт (выходные, перерыв, праздник), котировки не запрашиваем — экономим лимит API.
    """
    ny = (now if now.tzinfo else now.tz_localize("UTC")).tz_convert("America/New_York")
    wd, h = ny.weekday(), ny.hour  # пн=0 … вс=6
    if wd == 5:                      # суббота
        return False
    if wd == 6:                      # воскресенье — открытие в 18:00
        return h >= 18 and not holiday_closed(now)
    if wd == 4 and h >= 17:          # пятница после 17:00
        return False
    return h != 17 and not holiday_closed(now)   # ежедневный перерыв 17:00–18:00


def next_open(now: pd.Timestamp) -> pd.Timestamp:
    """Когда рынок откроется снова (вызывать, когда он закрыт): ближайшие 18:00 по Нью-Йорку, когда рынок открыт
    (сегодня, в воскресенье или после праздника)."""
    ny = (now if now.tzinfo else now.tz_localize("UTC")).tz_convert("America/New_York")
    day = ny.normalize()
    for _ in range(8):
        at = day.replace(hour=18)
        if at > ny and market_open(at):
            return at.tz_convert("UTC")
        day = (day + pd.Timedelta(days=1)).normalize()
    return day.replace(hour=18).tz_convert("UTC")


def session_open(now: pd.Timestamp) -> pd.Timestamp:
    """Начало текущей торговой сессии золота: последние 18:00 по Нью-Йорку (в UTC)."""
    ny = (now if now.tzinfo else now.tz_localize("UTC")).tz_convert("America/New_York")
    start = ny.normalize() + pd.Timedelta(hours=18)
    if ny < start:
        start -= pd.Timedelta(days=1)
    return start.tz_convert("UTC")


def parse_hhmm(s: str) -> pd.Timedelta | None:
    """«08:00» → 8 часов от полуночи; пусто или ошибка — None."""
    try:
        h, m = (int(x) for x in s.strip().split(":"))
        return pd.Timedelta(hours=h, minutes=m)
    except (ValueError, AttributeError):
        return None


def closed_bars(df: pd.DataFrame, tf: str, now: pd.Timestamp) -> pd.DataFrame:
    """Отбрасывает незакрытую последнюю свечу."""
    step = pd.Timedelta(minutes=TF_MINUTES[tf])
    now = now.tz_convert(None) if now.tzinfo else now
    return df[df.index + step <= now]


def format_signal(strategy: LiveStrategy, d: int, entry: float, sl: float, tp: float,
                  sl_pips: float, tp_pips: float, when: str, lang: str = "ru") -> str:
    return t(lang, "signal", side="🟢 BUY" if d == 1 else "🔴 SELL", entry=f"{entry:.2f}",
             sl=f"{sl:.2f}", tp=f"{tp:.2f}", sl_pips=f"{sl_pips:.0f}", tp_pips=f"{tp_pips:.0f}",
             rr=f"{tp_pips / sl_pips:.1f}".rstrip("0").rstrip("."), strategy=t(lang, f"strat_{strategy.key}"), when=when,
             note=t(lang, f"note_{strategy.key}"))


def with_partial(text: str, tp1: float | None, tp1_pips: float, part: float, lang: str = "ru") -> str:
    """Строка «где зафиксировать часть прибыли» перед строкой риск/прибыль сигнала."""
    if not tp1 or not part:
        return text
    line = t(lang, "sig_partial", pct=f"{100 * part:.0f}", tp1=f"{tp1:.2f}", tp1_pips=f"{tp1_pips:.0f}")
    return text.replace("⚖️", line + "⚖️", 1) if "⚖️" in text else text + "\n" + line


def news_event_line(ev: dict, tz: str, lang: str = "ru") -> str:
    """Предупреждение в сигнале, данном рядом с важной новостью."""
    try:
        ts = pd.Timestamp(ev["ts"])
        when = (ts if ts.tzinfo else ts.tz_localize("UTC")).tz_convert(tz).strftime("%H:%M")
    except Exception:  # noqa: BLE001
        when = "—"
    return "\n\n" + t(lang, "news_event", title=html.escape(ev.get("title") or ""), time=when)


def breaking_line(info: dict, lang: str = "ru") -> str:
    """Строка в сигнале по срочной новости: какая новость и сам заголовок."""
    heads = info.get("headlines") or []
    return "\n\n" + t(lang, "news_breaking", reason=html.escape(info.get("reason") or ""),
                        title=html.escape(heads[0] if heads else ""))


def news_line(info: dict | None, d: int, lang: str = "ru") -> str:
    """Строка о фоне новостей в сигнале (если есть оценка Claude)."""
    if not info or info.get("bias") not in ("bullish", "bearish", "neutral"):
        return ""
    side = {"bullish": 1, "bearish": -1, "neutral": 0}[info["bias"]]
    arrow = {1: "⬆️", -1: "⬇️", 0: "➡️"}[side]
    rel = "news_neutral" if side == 0 else ("news_with" if side == d else "news_against")
    return "\n\n" + t(lang, "news_bg", arrow=arrow, strength=t(lang, f"news_{info.get('strength', 'weak')}"),
                       rel=t(lang, rel))


class SignalEngine:
    def __init__(self, db: DB, provider: Provider, strategy_key: str, sl_pips: float, tp_pips: float,
                 display_tz: str, on_signal: OnSignal, on_close: OnClose,
                 on_late: Optional[OnLate] = None, late_pips: float = 30,
                 on_day_closed: Optional[OnDayClosed] = None, max_sl_streak: int = 0):
        self.db, self.provider = db, provider
        # одна стратегия, список через запятую или «all» — тогда каждая работает независимо
        self.strategies = [STRATEGIES[k] for k in resolve_keys(strategy_key)]
        self.strategy = self.strategies[0]
        self.sl_pips, self.tp_pips = sl_pips, tp_pips
        self.tz = display_tz
        self.on_signal, self.on_close, self.on_late = on_signal, on_close, on_late
        self.late_pips = late_pips
        self.on_day_closed, self.max_sl_streak = on_day_closed, max_sl_streak
        self.last_bars: dict[str, pd.Timestamp | None] = {}   # стратегия → последняя обработанная свеча
        self.dfs: dict[str, pd.DataFrame] = {}                 # таймфрейм → последние закрытые свечи
        self.last_df: pd.DataFrame | None = None
        self.last_price: float | None = None
        self.last_price_at = 0.0   # time.monotonic() последнего обновления last_price
        self.retry_at: dict[str, pd.Timestamp] = {}  # когда снова запрашивать свечи, если новой ещё нет
        self._trend: tuple[pd.Timestamp, int] | None = None  # (день UTC, дневной тренд)
        self.news_pause_min = 0              # пауза новых сигналов вокруг новостей США (0 — выкл.)
        self.news_pause_impact: tuple[str, ...] = ("High",)
        # оценка фона новостей: (данные рынка) → {"bias", "strength", ...} или None; строка в сигнале
        self.on_price: Optional[Callable[..., Awaitable[None]]] = None  # каждая проверка цены (и свечи, если пришли)
        self.news_bias: Optional[Callable[[str], Awaitable[dict | None]]] = None
        self.ai_brain = None                 # ИИ-мозг (теневой режим): оценивает сигнал, торговлю не меняет
        self._bg_tasks: set = set()
        self.news_block = False  # True — не давать сигнал против сильного фона
        # за сколько минут до важной новости США закрывать открытые сделки (0 — не закрывать)
        self.news_close_min = 0
        self.on_news_close: Optional[Callable[[dict, float, dict, int], Awaitable[None]]] = None
        # торговля во время новостей: () → True — не ставить паузу и не закрывать сделки перед новостью,
        # а давать сигналы с отдельной свежей оценкой новости и геополитики (None — выключено)
        self.news_trade: Optional[Callable[[], Awaitable[bool]]] = None
        # оценка рынка перед конкретной новостью: (данные рынка, событие) → {"bias", "strength", ...}
        self.news_event_bias: Optional[Callable[[str, dict], Awaitable[dict | None]]] = None
        # даже в режиме торговли в новости не входим в самый момент выхода новости: за столько минут до
        # и после неё рынок дёргает в обе стороны и выбивает стопы (0 и 0 — входить и в момент выхода)
        self.news_hot_before = 10
        self.news_hot_after = 15
        # проп-счета: за prop_news_min минут до самых сильных новостей (NFP, CPI, ФРС) закрыть их сделки
        # и не открывать новые до конца паузы выхода новости (reports/news_research.md; 0 — выкл.)
        self.prop_news_min = 0
        self.prop_news_re: Optional[re.Pattern] = None
        self.on_prop_news_close: Optional[Callable[[dict, float, dict, int], Awaitable[None]]] = None
        self._prop_news_done: set[tuple[int, str]] = set()
        # все счета: за news_guard_min минут до NFP / CPI / ФРС (шаблон prop_news_re) сделкам в прибыли —
        # половину закрыть и стоп в безубыток, в прибыли ≥ news_guard_close_r стопов — закрыть целиком; новых входов
        # нет до конца паузы выхода новости. Убыточные ведёт их стоп (reports/nfp_close_research.md; 0 — выкл.)
        self.news_guard_min = 0
        self.news_guard_close_r = 2.0
        self.on_news_lock: Optional[Callable[[dict, float, dict, int], Awaitable[None]]] = None
        # стоп/тейк по волатильности: множители ATR(14) таймфрейма стратегии (0 — фиксированные пипсы)
        self.sl_atr = self.tp_atr = 0.0
        self.sl_min_pips = 50.0
        # фиксация части прибыли (reports/manage_research.md): цена прошла partial_r стопов — закрыть partial_pct
        # позиции и перенести стоп остатка в безубыток; тейк остатка — final_r стопов (0 — тейк из sl_tp_pips)
        self.partial_r = 0.0
        self.partial_pct = 0.5
        self.final_r = 0.0
        # свой тейк остатка для трендовых стратегий (reports/edge_research.md; 0 — как у всех)
        self.trend_r = 0.0
        self.trend_keys: tuple[str, ...] = ()
        self.on_partial: Optional[OnPartial] = None
        # закрывать сделку в прибыли, если стратегия бота дала сигнал в обратную сторону (разворот)
        self.reversal_close = False
        self.reversal_min_pips = 10.0
        # тренд или боковик: стратегии adx_keys при ADX(14) ≥ adx_max дают сигнал только для проп-счетов
        # (has_prop() — есть ли включённые проп-счета; нет — сигнал пропускается)
        self.adx_max = 0.0
        self.adx_keys: tuple[str, ...] = ()
        self.has_prop: Optional[Callable[[], Awaitable[bool]]] = None
        # свечной анализ (reports/candle_research.md): пин-бар H1 против сигнала на последних pin_hours
        # закрытых свечах H1 (молот — против продажи, падающая звезда — против покупки) — сигнал пропускается
        self.pin_hours = 0
        # согласие стратегий: другая стратегия дала сигнал в ту же сторону за confluence_min минут
        self.confluence_min = 0
        self.confluence_single = 1.0
        self.confluence_strong = 1.0
        # потолок множителя лота (согласие × объём × вес стратегии) — не больше size_cap % риска при базовом 1 %
        # (reports/trade_0112_research.md); 0 — без потолка
        self.size_cap = 0.0
        # рынок подтвердил направление (reports/profit6_research.md): в ту же сторону уже открыта сделка,
        # которая в прибыли ≥ confirm_r её стопа, — лот × confirm_size (не выше size_cap). 1 — выключено
        self.confirm_size = 1.0
        self.confirm_r = 1.0
        # срочные новости: news_breaking(market) → оценка свежих заголовков; раз в news_signal_every секунд.
        # Сильная новость — сигнал в её сторону (лот × news_signal_size) и breaking_block_min минут без сигналов против
        self.news_breaking: Optional[Callable[[str], Awaitable[dict | None]]] = None
        self.news_signal_every = 0
        self.news_signal_size = 0.5
        self.news_signals = True       # False — только блокировать сигналы против новости, свой сигнал не давать
        self.breaking_block_min = 60
        self._breaking_check = 0.0
        # повторный вход после выноса стопа (reports/reentry_research.md): сделку выбило стопом, а закрытие свечи M15
        # в течение reentry_bars свечей после стопа вернулось за уровень стопа — сигнал «re» в ту же сторону
        self.reentry_bars = 0
        self.reentry_pending: list[dict] = []   # {d, stop, bar} — сторона, уровень стопа, начало свечи стопа
        self.breaking: tuple[int, pd.Timestamp, dict] | None = None   # (сторона, до какого времени, оценка)
        self.recent: dict[str, tuple[pd.Timestamp, int]] = {}   # стратегия → (свеча, направление) последнего сигнала
        # тиковый объём сигнальной свечи против среднего за volume_bars прошлых: < volume_low — лот × volume_cut,
        # > volume_high — × volume_boost (reports/edge_research.md; 0 свечей — выключено)
        self.volume_bars = 0
        # «стена объёма» впереди по ходу сделки — сигнал только для проп-счетов (reports/volprofile_research.md; 0 — выключено)
        self.wall_days, self.wall_atr = 0, 1.0
        # вес риска стратегии: ключ → множитель лота (reports/edge2_research.md; нет в словаре — 1)
        self.strategy_risk: dict[str, float] = {}
        self.volume_low, self.volume_high = 1.0, 1.5
        self.volume_cut, self.volume_boost = 1.0, 1.0
        self.last_ok = time.monotonic()   # когда проверка рынка последний раз прошла без ошибки
        self.last_error = ""
        # что проверка рынка делает прямо сейчас (для админа, если проверка надолго не заканчивается)
        self.stage, self.stage_since = "", time.monotonic()

    def busy(self, stage: str) -> None:
        """Отметить шаг проверки: если она зависнет, админ увидит, на чём именно."""
        self.stage, self.stage_since = stage, time.monotonic()

    def sl_tp_pips(self, df: pd.DataFrame) -> tuple[float, float]:
        """Стоп и тейк в пипсах для нового сигнала: по ATR(14) последних закрытых свечей или фиксированные."""
        if self.sl_atr <= 0 or self.tp_atr <= 0 or len(df) < 15:
            return self.sl_pips, self.tp_pips
        a = float(atr(df, 14).iloc[-1]) / PIP
        sl = max(self.sl_min_pips, round(self.sl_atr * a / 10) * 10)
        return sl, round(sl * self.tp_atr / self.sl_atr / 10) * 10

    def targets(self, df: pd.DataFrame, key: str = "") -> tuple[float, float, float]:
        """Стоп, тейк и уровень фиксации части прибыли (0 — без фиксации) в пипсах."""
        sl, tp = self.sl_tp_pips(df)
        if self.partial_r <= 0 or self.partial_pct <= 0:
            return sl, tp, 0.0
        final_r = self.trend_r if self.trend_r > 0 and key in self.trend_keys else self.final_r
        if final_r > 0:
            tp = round(sl * final_r / 10) * 10
        tp1 = round(sl * self.partial_r / 10) * 10
        return sl, tp, (tp1 if 0 < tp1 < tp else 0.0)

    @property
    def multi(self) -> bool:
        return len(self.strategies) > 1

    def _kv_bar(self, key: str) -> str:
        return f"last_bar:{key}" if self.multi else "last_bar"

    async def _load_last_bar(self) -> None:
        for st in self.strategies:
            if st.key not in self.last_bars:
                v = await self.db.get_kv(self._kv_bar(st.key))
                self.last_bars[st.key] = pd.Timestamp(v) if v else None

    def df_for(self, strategy_key: str | None = None) -> pd.DataFrame | None:
        """Свечи таймфрейма стратегии (для картинки закрытия сделки)."""
        st = STRATEGIES.get(strategy_key or "")
        return self.dfs.get(st.timeframe) if st is not None and st.timeframe in self.dfs else self.last_df

    @staticmethod
    def _range_since(s: dict, bars: pd.DataFrame | None, since: str | None = None) -> tuple[float, float] | None:
        """Максимум и минимум свечей, начавшихся после открытия сигнала (минуту люфта даём на задержку
        сигнала после закрытия свечи). Нужен, чтобы не пропустить тейк или стоп, которые цена задела
        тенью между двумя опросами цены. since — с этого момента (после фиксации части) и без люфта."""
        start = since or s.get("created_at")
        if bars is None or bars.empty or not start:
            return None
        created = pd.Timestamp(start)
        created = created.tz_convert(None) if created.tzinfo else created
        part = bars[bars.index >= created - pd.Timedelta(minutes=0 if since else 1)]
        if part.empty:
            return None
        return float(part["high"].max()), float(part["low"].min())

    async def check_open(self, price: float, bars: pd.DataFrame | None = None) -> None:
        """Закрывает сделки по стопу и тейку: по текущей цене и, если даны свечи, по их high/low
        с момента открытия сигнала (как в бэктесте; если в одной свече задеты оба уровня — стоп)."""
        for s in await self.db.open_signals():
            d = s["direction"]
            hi = lo = price
            rng = self._range_since(s, bars)
            if rng is not None:
                hi, lo = max(hi, rng[0]), min(lo, rng[1])
            best, worst = (hi, lo) if d == 1 else (lo, hi)   # лучшая и худшая цена для сделки
            # максимальный ход цены в плюс (mfe) и в минус (mae) за время сделки, в пипсах
            moved = d * (price - s["entry"]) / PIP
            mfe = max(s.get("mfe") or 0, d * (best - s["entry"]) / PIP)
            mae = max(s.get("mae") or 0, -d * (worst - s["entry"]) / PIP)
            if (mfe, mae) != (s.get("mfe") or 0, s.get("mae") or 0):
                s["mfe"], s["mae"] = mfe, mae
                await self.db.set_excursion(s["id"], mfe, mae)
            status = None
            done = bool(s.get("part_at"))
            if done:   # часть зафиксирована: стоп остатка — цена входа, и смотрим только свечи после фиксации
                worst = price
                rng2 = self._range_since(s, bars, s["part_at"])
                if rng2 is not None:
                    worst = min(price, rng2[1]) if d == 1 else max(price, rng2[0])
            stop = s["entry"] if done else s["sl"]
            if d * (worst - stop) <= 0:
                status = "be" if done else "sl"
            elif d * (best - s["tp"]) >= 0:
                status = "tp"
                if s.get("tp1") and s.get("part") and not done:
                    s["part_at"] = await self.db.set_partial(s["id"])  # по пути к тейку прошли и фиксацию
            elif s.get("tp1") and s.get("part") and not done and d * (best - s["tp1"]) >= 0:
                s["part_at"] = await self.db.set_partial(s["id"])
                log.info("signal #%s: %.0f%% fixed at %.2f, stop to breakeven", s["id"], 100 * s["part"], s["tp1"])
                if self.on_partial:
                    self.busy(f"рассылка частичной фиксации #{s['id']}")
                    await self.on_partial(s, price)
                continue
            if status:
                await self.db.close_signal(s["id"], status)
                self.busy(f"рассылка закрытия сделки #{s['id']}")
                await self.on_close(s, status, price)
                if status == "sl":
                    self._note_reentry(s)
                    await self.check_day_stop()
                continue
            key = f"late_warned:{s['id']}"
            if self.on_late and self.late_pips > 0 and moved >= self.late_pips and not await self.db.get_kv(key):
                await self.db.set_kv(key, "1")
                self.busy(f"рассылка «вход упущен» #{s['id']}")
                await self.on_late(s, price, moved)

    def today(self, now: pd.Timestamp | None = None) -> str:
        now = now or pd.Timestamp.now(tz="UTC")
        return now.tz_convert(self.tz).strftime("%Y-%m-%d")

    async def day_closed(self, now: pd.Timestamp | None = None) -> bool:
        if self.max_sl_streak <= 0:
            return False  # ограничение выключено (в том числе если день был закрыт до выключения)
        return await self.db.get_kv("day_closed") == self.today(now)

    async def check_day_stop(self, now: pd.Timestamp | None = None) -> None:
        """N стопов подряд за сегодня — закрываем торговый день до завтра."""
        if self.max_sl_streak <= 0 or await self.day_closed(now):
            return
        now = now or pd.Timestamp.now(tz="UTC")
        start = now.tz_convert(self.tz).normalize().tz_convert("UTC").to_pydatetime()
        statuses = await self.db.closed_since(start)
        streak = 0
        for st in statuses:
            if st != "sl":
                break
            streak += 1
        if streak >= self.max_sl_streak:
            await self.db.set_kv("day_closed", self.today(now))
            if self.on_day_closed:
                await self.on_day_closed(streak)

    async def news_pause(self, now: pd.Timestamp) -> dict | None:
        """Важная новость США в пределах ±news_pause_min минут — новые сигналы не даём."""
        if self.news_pause_min <= 0:
            return None
        m = pd.Timedelta(minutes=self.news_pause_min)
        try:
            events = await self.db.events_between((now - m).to_pydatetime(), (now + m).to_pydatetime())
        except Exception:  # noqa: BLE001 — без календаря работаем как раньше
            log.exception("news pause check")
            return None
        return next((e for e in events if e.get("country") == "USD"
                     and e.get("impact") in self.news_pause_impact), None)

    async def trading_news(self) -> bool:
        """Включена ли торговля во время новостей (переключает админ)."""
        if self.news_trade is None:
            return False
        try:
            return bool(await self.news_trade())
        except Exception:  # noqa: BLE001 — при ошибке ведём себя как раньше (пауза)
            log.exception("news trade flag")
            return False

    async def news_hot(self, now: pd.Timestamp) -> dict | None:
        """Важная новость США выходит в ближайшие news_hot_before минут или вышла меньше news_hot_after минут назад."""
        if self.news_hot_before <= 0 and self.news_hot_after <= 0:
            return None
        try:
            events = await self.db.events_between(
                (now - pd.Timedelta(minutes=self.news_hot_after)).to_pydatetime(),
                (now + pd.Timedelta(minutes=self.news_hot_before)).to_pydatetime())
        except Exception:  # noqa: BLE001
            log.exception("news hot check")
            return None
        for e in events:
            if e.get("country") != "USD" or e.get("impact") not in self.news_pause_impact:
                continue
            ts = pd.Timestamp(e["ts"])
            ts = ts if ts.tzinfo else ts.tz_localize("UTC")
            # ровно через news_hot_after минут после выхода уже можно входить
            if now - pd.Timedelta(minutes=self.news_hot_after) < ts:
                return e
        return None

    async def prop_news(self, now: pd.Timestamp) -> dict | None:
        """Самая сильная новость США (NFP, CPI, ФРС) выйдет в ближайшие prop_news_min минут
        или вышла меньше news_hot_after минут назад — время, когда проп-счёт не держит сделок."""
        return await self.top_news(now, self.prop_news_min)

    async def top_news(self, now: pd.Timestamp, before: int) -> dict | None:
        """Самая сильная новость США (NFP, CPI, ФРС) выйдет в ближайшие before минут
        или вышла меньше news_hot_after минут назад."""
        if before <= 0 or self.prop_news_re is None:
            return None
        try:
            events = await self.db.events_between(
                (now - pd.Timedelta(minutes=self.news_hot_after)).to_pydatetime(),
                (now + pd.Timedelta(minutes=before)).to_pydatetime())
        except Exception:  # noqa: BLE001
            log.exception("prop news check")
            return None
        for e in events:
            if e.get("country") != "USD" or e.get("impact") not in self.news_pause_impact:
                continue
            if not self.prop_news_re.search(e.get("title") or ""):
                continue
            ts = pd.Timestamp(e["ts"])
            ts = ts if ts.tzinfo else ts.tz_localize("UTC")
            if now - pd.Timedelta(minutes=self.news_hot_after) < ts:
                return e
        return None

    async def prop_news_close_check(self, now: pd.Timestamp, price: float) -> int:
        """За prop_news_min минут до NFP / CPI / ФРС закрывает проп-часть открытых сделок (один раз на сделку).
        Обычные счета и сигнал подписчикам не трогаем: им закрытие перед новостью на истории не помогло."""
        if self.on_prop_news_close is None:
            return 0
        ev = await self.prop_news(now)
        if ev is None:
            return 0
        ts = pd.Timestamp(ev["ts"])
        ts = ts if ts.tzinfo else ts.tz_localize("UTC")
        if ts < now:
            return 0  # новость уже вышла — закрывать поздно
        mins = max(1, int((ts - now).total_seconds() // 60))
        n = 0
        for s in await self.db.open_signals():
            key = (s["id"], str(ev.get("key") or ev.get("ts")))
            if key in self._prop_news_done:
                continue
            self._prop_news_done.add(key)
            log.info("prop part of #%s closed before news %s at %.2f", s["id"], ev.get("title"), price)
            try:
                await self.on_prop_news_close(s, price, ev, mins)
            except Exception:  # noqa: BLE001
                log.exception("prop news close #%s", s["id"])
            n += 1
        return n

    async def news_guard_check(self, now: pd.Timestamp, price: float) -> int:
        """За news_guard_min минут до NFP / CPI / ФРС защищает прибыль открытых сделок (один раз на сделку):
        прибыль ≥ news_guard_close_r стопов — закрыть целиком (статус «news»); меньше и часть ещё не
        зафиксирована — зафиксировать часть по текущей цене и стоп остатка в безубыток. Сделки в минусе и уже
        в безубытке не трогаем. На истории: +781 % против +780 %, просадка 28.3 % против 29.7 %
        (reports/nfp_close_research.md)."""
        if self.news_guard_min <= 0:
            return 0
        ev = await self.top_news(now, self.news_guard_min)
        if ev is None:
            return 0
        ts = pd.Timestamp(ev["ts"])
        ts = ts if ts.tzinfo else ts.tz_localize("UTC")
        if ts < now:
            return 0  # новость уже вышла — поздно
        mins = max(1, int((ts - now).total_seconds() // 60))
        n = 0
        for s in await self.db.open_signals():
            if s.get("prop_only"):
                continue  # проп-сделки закрывает prop_news_close_check
            d, dist = s["direction"], abs(s["entry"] - s["sl"])
            gain = d * (price - s["entry"])
            if dist <= 0 or gain <= 0:
                continue  # в минусе — сделку ведёт её стоп (закрывать убыточные на истории хуже)
            if gain >= self.news_guard_close_r * dist:
                await self.db.close_signal(s["id"], "news", price)
                log.info("signal #%s closed before news %s at %.2f (%+.1fR)", s["id"], ev.get("title"), price,
                         gain / dist)
                self.busy(f"закрытие перед новостью #{s['id']}")
                if self.on_news_close is not None:
                    await self.on_news_close(s, price, ev, mins)
                n += 1
            elif s.get("part") and not s.get("part_at"):
                # фиксация части по текущей цене: tp1 = цена, чтобы итог в статистике был честным
                await self.db.set_tp1(s["id"], price)
                s["tp1"] = price
                s["part_at"] = await self.db.set_partial(s["id"])
                log.info("signal #%s: %.0f%% fixed at %.2f before news %s, stop to breakeven", s["id"],
                         100 * s["part"], price, ev.get("title"))
                self.busy(f"фиксация перед новостью #{s['id']}")
                if self.on_news_lock is not None:
                    await self.on_news_lock(s, price, ev, mins)
                elif self.on_partial is not None:
                    await self.on_partial(s, price)
                n += 1
        return n

    async def news_close_check(self, now: pd.Timestamp, price: float) -> int:
        """За news_close_min минут до важной новости США закрывает открытые сделки по рынку и сообщает всем."""
        if self.news_close_min <= 0 or self.on_news_close is None:
            return 0
        if await self.trading_news():
            return 0  # торгуем и в новости: сделки остаются открытыми со своими SL/TP
        opened = await self.db.open_signals()
        if not opened:
            return 0
        events = await self.db.events_between(now.to_pydatetime(),
                                              (now + pd.Timedelta(minutes=self.news_close_min)).to_pydatetime())
        ev = next((e for e in events if e.get("country") == "USD" and e.get("impact") in self.news_pause_impact), None)
        if ev is None:
            return 0
        mins = max(1, int((pd.Timestamp(ev["ts"]) - now).total_seconds() // 60))
        for s in opened:
            await self.db.close_signal(s["id"], "news", price)
            log.info("signal #%s closed before news %s at %.2f", s["id"], ev.get("title"), price)
            await self.on_news_close(s, price, ev, mins)
        return len(opened)

    async def morning_review(self, lang: str = "ru", now: pd.Timestamp | None = None,
                             news: dict | None = None) -> str:
        """Утренний разбор: что было с открытия сессии, хай/лой прошлого дня, тренд и основной сценарий."""
        now = now or pd.Timestamp.now(tz="UTC")
        df = closed_bars(await self.provider.candles("5min", 500), "5min", now)
        so = session_open(now).tz_convert(None)
        night, prev = df[df.index >= so], df[(df.index >= so - pd.Timedelta(days=1)) & (df.index < so)]
        if night.empty:
            return t(lang, "mr_nodata")
        if prev.empty and so.weekday() == 6:  # понедельник: прошлый день — пятница
            prev = df[df.index < so].tail(276)
        price = self.last_price or float(night.close.iloc[-1])
        o, hi, lo = float(night.open.iloc[0]), float(night.high.max()), float(night.low.min())
        ch = (price - o) / PIP
        trend = await self.daily_trend(now)
        score = (1 if trend > 0 else -1 if trend < 0 else 0) + (1 if ch > 30 else -1 if ch < -30 else 0)
        lines = [t(lang, "mr_head", date=now.tz_convert(self.tz).strftime("%d.%m.%Y")),
                 t(lang, "mr_price", price=f"{price:.2f}", ch=f"{ch:+.0f}", open=f"{o:.2f}"),
                 t(lang, "mr_night", hi=f"{hi:.2f}", lo=f"{lo:.2f}", rng=f"{(hi - lo) / PIP:.0f}")]
        if not prev.empty:
            pdh, pdl = float(prev.high.max()), float(prev.low.min())
            lines.append(t(lang, "mr_prev", hi=f"{pdh:.2f}", lo=f"{pdl:.2f}"))
            if hi > pdh:
                lines.append(t(lang, "mr_swept_hi"))
            if lo < pdl:
                lines.append(t(lang, "mr_swept_lo"))
        lines.append(t(lang, "exp_daily_trend", trend=t(lang, "exp_trend_up" if trend >= 0 else "exp_trend_down")))
        tfs = await self.tf_trends(df, now)
        if tfs:
            lines.append(t(lang, "mr_tfs", tfs="  ".join(f"{k} {'⬆️' if v > 0 else '⬇️'}" for k, v in tfs.items())))
        if news and news.get("bias") in ("bullish", "bearish", "neutral"):
            arrow = {"bullish": "⬆️", "bearish": "⬇️", "neutral": "➡️"}[news["bias"]]
            lines.append(t(lang, "mr_news", arrow=arrow, strength=t(lang, f"news_{news.get('strength', 'weak')}")))
        key = "mr_up" if score >= 2 else "mr_down" if score <= -2 else "mr_mixed"
        lines.append("\n" + t(lang, key, hi=f"{hi:.2f}", lo=f"{lo:.2f}"))
        return "\n".join(lines)

    async def tf_trends(self, m5: pd.DataFrame, now: pd.Timestamp) -> dict[str, int]:
        """Тренд по EMA50 на M15, M30, H1, H4 (close последней закрытой свечи выше/ниже EMA50)."""
        from .data import resample
        from .indicators import ema
        out: dict[str, int] = {}
        for label, rule in (("M15", "15min"), ("M30", "30min")):
            d = resample(m5, rule)
            if len(d) >= 60:
                out[label] = 1 if d.close.iloc[-1] > ema(d.close, 50).iloc[-1] else -1
        for label, tf in (("H1", "1h"), ("H4", "4h")):
            try:
                d = closed_bars(await self.provider.candles(tf, 200), tf, now)
            except Exception:  # noqa: BLE001 — нет данных по ТФ: просто не показываем
                continue
            if len(d) >= 60:
                out[label] = 1 if d.close.iloc[-1] > ema(d.close, 50).iloc[-1] else -1
        return out

    async def market_text(self, now: pd.Timestamp | None = None) -> str:
        """Цена и дневной тренд — контекст для разбора новостей."""
        now = now or pd.Timestamp.now(tz="UTC")
        parts = [f"XAUUSD {self.last_price:.2f}"] if self.last_price else []
        try:
            trend = await self.daily_trend(now)
            parts.append("дневной тренд (EMA50): " + ("вверх" if trend > 0 else "вниз" if trend < 0 else "нет"))
        except Exception:  # noqa: BLE001
            pass
        return ", ".join(parts)

    def _set_price(self, price: float) -> None:
        self.last_price, self.last_price_at = price, time.monotonic()

    async def fresh_price(self, max_age: float = 3, timeout: float = 20) -> float | None:
        """Текущая цена прямо сейчас, а не из прошлой проверки рынка: проверка идёт раз в CHECK_INTERVAL
        секунд и может надолго задержаться (свечи, оценка новостей, рассылка), и last_price устаревает
        на минуты. Если источник не ответил — последняя известная цена."""
        if self.last_price is not None and time.monotonic() - self.last_price_at < max_age:
            return self.last_price
        try:
            self._set_price(await asyncio.wait_for(self.provider.price(), timeout))
        except Exception as e:  # noqa: BLE001
            log.warning("fresh price failed (%s: %s), using the last one", type(e).__name__, e)
        return self.last_price

    async def tick(self, now: pd.Timestamp | None = None) -> NewSignal | None:
        now = now or pd.Timestamp.now(tz="UTC")
        if not market_open(now):
            return None
        self.busy("загрузка свечей из базы")
        await self._load_last_bar()
        self.busy("запрос цены")
        price = await self.provider.price()
        self._set_price(price)
        await self.check_open(price)
        if self.on_price is not None:   # проп-сигналы: свои стоп и тейк у каждой проп-сделки
            try:
                self.busy("проп-сделки (стопы и тейки)")
                await self.on_price(price)
            except Exception:  # noqa: BLE001
                log.exception("on_price")
        try:
            await self.news_guard_check(now, price)
        except Exception:  # noqa: BLE001 — без защиты перед новостью работаем как раньше
            log.exception("news guard")
        await self.news_close_check(now, price)
        await self.prop_news_close_check(now, price)

        opened = await self.db.open_signals()
        open_keys = {s["strategy"] for s in opened}
        open_dirs = {s["direction"] for s in opened}   # стороны открытых сделок (1 BUY, -1 SELL)
        cache: dict[str, pd.DataFrame] = {}
        result = None
        fresh_dirs: set[int] = set()   # стороны сигналов, уже данных на этой проверке
        try:
            result = await self._breaking_tick(now, cache, open_keys, open_dirs, fresh_dirs)
        except Exception:  # noqa: BLE001 — без срочных новостей работаем по графику
            log.exception("breaking news")
        for st in self.strategies:
            ns = await self._tick_strategy(st, now, price, cache, open_keys, open_dirs, fresh_dirs)
            result = ns or result
        if cache:
            # пришли свежие свечи: проверяем, не задела ли цена тейк или стоп тенью между опросами
            # (новые сигналы этой проверкой не затрагиваются — их свечи ещё не начались)
            bars = cache[min(cache, key=lambda tf: TF_MINUTES[tf])]
            await self.check_open(price, bars)
            if self.on_price is not None:   # и проп-сделки — по тени свечей, как обычные сигналы и бэктест
                try:
                    await self.on_price(price, bars)
                except Exception:  # noqa: BLE001
                    log.exception("on_price")
        return result

    async def confirmed(self, d: int, price: float) -> bool:
        """В сторону d уже открыта сделка, которая в прибыли не меньше confirm_r своего стопа (1R = вход − стоп)."""
        for s in await self.db.open_signals():
            risk = abs(s["entry"] - s["sl"])
            if s["direction"] == d and risk > 0 and d * (price - s["entry"]) >= self.confirm_r * risk:
                return True
        return False

    async def reversal_check(self, d: int, open_keys: set, open_dirs: set) -> int:
        """Стратегия дала сигнал d: открытые сделки в обратную сторону, которые в прибыли, закрываем по рынку."""
        opened = [s for s in await self.db.open_signals() if s["direction"] == -d]
        if not opened:
            return 0
        price = await self.fresh_price()
        if price is None:
            return 0
        n = 0
        for s in opened:
            moved = s["direction"] * (price - s["entry"]) / PIP
            if moved < self.reversal_min_pips:
                continue   # не в прибыли — сделку ведут стоп и безубыток
            if s.get("tp1") and s.get("part") and not s.get("part_at"):
                # половина ещё не зафиксирована — как в бэктесте, сделку ведут стоп и фиксация
                # (закрытие и до фиксации: просадка 44 % против 34 %, reports/winrate_research.md)
                continue
            await self.db.close_signal(s["id"], "rev", price)
            log.info("signal #%s closed on reversal at %.2f (%+.0f pips)", s["id"], price, moved)
            self.busy(f"рассылка закрытия сделки #{s['id']}")
            await self.on_close(s, "rev", price)
            open_keys.discard(s["strategy"])
            n += 1
        if n and not any(s["direction"] == -d for s in await self.db.open_signals()):
            open_dirs.discard(-d)
        return n

    async def _candles(self, tf: str, now: pd.Timestamp, cache: dict) -> pd.DataFrame:
        if tf not in cache:
            self.busy(f"запрос свечей {tf}")
            cache[tf] = closed_bars(await self.provider.candles(tf, CANDLES), tf, now)
        return cache[tf]

    async def _tick_strategy(self, st: LiveStrategy, now: pd.Timestamp, price: float,
                             cache: dict, open_keys: set, open_dirs: set | None = None,
                             fresh_dirs: set | None = None) -> NewSignal | None:
        tf = st.timeframe
        step = pd.Timedelta(minutes=TF_MINUTES[tf])
        naive_now = now.tz_convert(None)
        last_bar = self.last_bars.get(st.key)
        if last_bar is not None and naive_now < last_bar + 2 * step:
            return None  # новая свеча ещё не закрылась
        retry = self.retry_at.get(st.key)
        if retry is not None and naive_now < retry:
            return None  # выходные или задержка данных: не тратим лимит API

        df = await self._candles(tf, now, cache)
        if df.empty:
            return None
        self.dfs[tf] = df
        self.last_df = df
        bar = df.index[-1]
        if last_bar is not None and bar <= last_bar:
            self.retry_at[st.key] = naive_now + pd.Timedelta(minutes=5)
            return None
        self.retry_at.pop(st.key, None)
        self.last_bars[st.key] = bar
        await self.db.set_kv(self._kv_bar(st.key), bar.isoformat())
        if last_bar is None:
            return None  # не шлём старый сигнал при первом запуске
        raw = await self.direction(df, now, st)
        if raw and st.flat_adx > 0 and not await self.is_flat(st, now, cache, bar):
            raw = 0  # стратегия для флэта, а рынок в тренде
        prop_only = bool(raw) and self.adx_filtered(st, df)
        if raw and not prop_only:
            self.recent[st.key] = (bar, raw)
        if self.reversal_close and open_dirs and raw and not prop_only and -raw in open_dirs:
            await self.reversal_check(raw, open_keys, open_dirs)
        if await self.day_closed(now):
            return None  # торговый день закрыт после серии стопов — ждём завтра
        if st.key in open_keys:
            return None  # у этой стратегии уже есть открытая сделка (как в бэктесте)
        ev = await self.news_pause(now)
        news_mode = ev is not None and await self.trading_news()
        if ev is not None and not news_mode:
            log.info("signal skipped (%s): news %s at %s", st.key, ev.get("title"), ev.get("ts"))
            return None  # рядом важная новость США — рынок непредсказуем
        if news_mode:
            hot = await self.news_hot(now)
            if hot is not None:
                log.info("signal skipped (%s): release of %s at %s", st.key, hot.get("title"), hot.get("ts"))
                return None  # момент выхода новости: резкие движения в обе стороны
        top = await self.top_news(now, self.news_guard_min)
        if top is not None:
            log.info("signal skipped (%s): %s at %s soon", st.key, top.get("title"), top.get("ts"))
            return None  # перед NFP / CPI / ФРС сделки защищены — новых не открываем до конца паузы выхода

        d = raw
        if d == 0:
            return None
        against_news = self.breaking_against(d, now)
        if against_news:
            log.info("signal skipped (%s): %s against breaking news: %s", st.key, "BUY" if d == 1 else "SELL",
                     against_news.get("reason"))
            return None
        # повторный вход и новости на проп-счетах не проверены, отбой от уровней прошлого дня проп-челлендж
        # замедляет (reports/pdlevels_research.md) — туда не идут
        prop_skip = await self.prop_news(now) is not None or st.key in NO_PROP_KEYS
        if prop_only and prop_skip:
            log.info("signal skipped (%s): prop only, strong US news soon", st.key)
            return None
        if prop_only and not (self.has_prop and await self.has_prop()):
            log.info("signal skipped (%s): ADX %.0f ≥ %g, no prop accounts", st.key, self.last_adx, self.adx_max)
            return None
        wall = None if prop_only else await self.volume_wall(now, cache, d)
        if wall is not None:
            # самый объёмный уровень последних дней стоит прямо впереди — на обычных счетах сделка чаще упирается в него;
            # на проп-счетах фильтр челлендж замедляет (reports/volprofile_research.md) — туда сигнал идёт как раньше
            if prop_skip or not (self.has_prop and await self.has_prop()):
                log.info("signal skipped (%s): volume wall %.2f ahead of %s", st.key, wall, "BUY" if d == 1 else "SELL")
                return None
            log.info("signal (%s): volume wall %.2f ahead of %s — only for prop accounts", st.key, wall,
                     "BUY" if d == 1 else "SELL")
            prop_only = True
        if self.pin_hours > 0 and self.pin_against(await self._candles("1h", now, cache), d):
            log.info("signal skipped (%s): H1 pin bar against %s", st.key, "BUY" if d == 1 else "SELL")
            return None  # рынок уже показал разворот (молот на дне / звезда на вершине)
        open_dirs = open_dirs if open_dirs is not None else set()
        if -d in open_dirs:
            log.info("signal skipped (%s): %s while an opposite trade is open", st.key, "BUY" if d == 1 else "SELL")
            return None  # встречный сигнал: пока открыта сделка в другую сторону, не даём
        fresh_dirs = fresh_dirs if fresh_dirs is not None else set()
        if d in fresh_dirs:
            log.info("signal skipped (%s): another strategy already gave %s on this candle", st.key,
                     "BUY" if d == 1 else "SELL")
            return None  # две стратегии в одну сторону на одной свече — это одна сделка с двойным риском
        info = None
        try:
            if news_mode and self.news_event_bias is not None:
                # во время новости — свежая оценка именно этой новости вместе с геополитикой
                info = await self.news_event_bias(await self.market_text(now), ev)
            if info is None and self.news_bias is not None:
                info = await self.news_bias(await self.market_text(now))
        except Exception:  # noqa: BLE001 — без оценки новостей работаем по графику
            log.exception("news bias")
        side = {"bullish": 1, "bearish": -1}.get((info or {}).get("bias"), 0)
        strength = (info or {}).get("strength")
        # обычно — пропуск только против сильного фона (если NEWS_FILTER=1); в новости строже:
        # против сильного или умеренного фона сигнал не даём
        against = side == -d and (strength == "strong" or (news_mode and strength == "moderate"))
        if against and (self.news_block or news_mode):
            log.info("signal skipped (%s): %s news background against %s", st.key, strength,
                     "BUY" if d == 1 else "SELL")
            return None
        size = self.size_for(st.key, bar, d) * self.volume_mult(df) * self.strategy_risk.get(st.key, 1.0)
        return await self._emit(st, df, d, now, price, size, open_keys, open_dirs, fresh_dirs,
                                lambda lang: news_line(info, d, lang) + (news_event_line(ev, self.tz, lang) if news_mode else ""),
                                strong=side == d and strength == "strong", prop_only=prop_only, prop_skip=prop_skip)

    async def _emit(self, st: LiveStrategy, df: pd.DataFrame, d: int, now: pd.Timestamp, price: float, size: float,
                    open_keys: set, open_dirs: set, fresh_dirs: set, tail: Callable[[str], str],
                    strong: bool = False, prop_only: bool = False, prop_skip: bool = False) -> NewSignal:
        """Записывает сигнал и рассылает его. tail(lang) — строки в конце текста (фон новостей и т. п.)."""
        tf = st.timeframe
        # до этого места могли пройти секунды и минуты (свечи, оценка новостей) — вход по свежей цене
        entry = await self.fresh_price() or price
        sl_p, tp_p, tp1_p = self.targets(df, st.key)
        sl = entry - d * sl_p * PIP
        tp = entry + d * tp_p * PIP
        tp1 = entry + d * tp1_p * PIP if tp1_p else None
        part = self.partial_pct if tp1 else 0.0
        if self.confirm_size != 1.0 and st.key != "news" and await self.confirmed(d, entry):
            log.info("signal (%s): %s trade already in profit ≥ %gR — lot × %g", st.key,
                     "BUY" if d == 1 else "SELL", self.confirm_r, self.confirm_size)
            size *= self.confirm_size
        if self.size_cap > 0:
            size = min(size, self.size_cap)
        size = round(size, 4)
        sid = await self.db.add_signal(st.key, d, entry, sl, tp, tp1, part, prop_only=prop_only, size=size)
        if prop_only:
            log.info("signal #%s (%s) only for prop accounts", sid, st.key)
        open_keys.add(st.key)
        open_dirs.add(d)
        fresh_dirs.add(d)
        when = now.tz_convert(self.tz).strftime("%d.%m.%Y %H:%M")
        title = f"XAUUSD {tf.replace('min', 'm')} · #{sid}"
        img = render_signal(df, d, entry, sl, tp, title, tz=self.tz, tp1=tp1)
        ns = NewSignal(sid, d, entry, sl, tp, img,
                       per_lang(lambda lang: with_partial(format_signal(st, d, entry, sl, tp, sl_p, tp_p, when, lang),
                                                          tp1, tp1_p, part, lang)
                                + tail(lang)),
                       lambda **kw: render_signal(df, d, entry, kw.pop("sl", sl), kw.pop("tp", tp), title, tz=self.tz,
                                                  **{"tp1": tp1, **kw}), sl_p, tp_p,
                       strong=strong, tp1=tp1, tp1_pips=tp1_p, part=part,
                       prop_only=prop_only, size=size, prop_skip=prop_skip, key=st.key)
        self.busy(f"рассылка сигнала #{sid}")
        await self.on_signal(ns)
        if self.ai_brain is not None:   # в фоне, чтобы не задерживать сигнал и проверку рынка
            task = asyncio.create_task(self.ai_review(sid, st, df, d, entry, sl, tp, now))
            self._bg_tasks.add(task)
            task.add_done_callback(self._bg_tasks.discard)
        return ns

    async def ai_review(self, sid: int, st: LiveStrategy, df: pd.DataFrame, d: int, entry: float, sl: float,
                        tp: float, now: pd.Timestamp) -> dict | None:
        """Теневая оценка сигнала ИИ-мозгом: свечи D1/H4/H1 и сигнального ТФ, тренды, новости, календарь.
        Результат только пишется в базу (ai_reviews) — на торговлю не влияет."""
        from .ai_brain import build_context
        try:
            frames: dict = {"сигнальный ТФ": df}
            for label, tf, n in (("D1", "1day", 30), ("H4", "4h", 60), ("H1", "1h", 80)):
                try:
                    frames[label] = closed_bars(await self.provider.candles(tf, n), tf, now)
                except Exception:  # noqa: BLE001 — нет ТФ: ИИ увидит «нет данных»
                    frames[label] = None
            trends: dict = {}
            try:
                trends["D1"] = await self.daily_trend(now)
            except Exception:  # noqa: BLE001
                pass
            for label in ("H4", "H1"):
                f = frames.get(label)
                if f is not None and len(f) >= 50:
                    from .indicators import ema
                    trends[label] = 1 if f.close.iloc[-1] > ema(f.close, 50).iloc[-1] else -1
            news = None
            if self.news_bias is not None:
                try:
                    news = await self.news_bias(await self.market_text(now))   # кэш на час — лишних вызовов нет
                except Exception:  # noqa: BLE001
                    news = None
            try:
                events = [e for e in await self.db.events_between(
                    (now - pd.Timedelta(hours=1)).to_pydatetime(), (now + pd.Timedelta(hours=8)).to_pydatetime())
                    if e.get("impact") in ("High", "Medium")]
            except Exception:  # noqa: BLE001
                events = []
            sig = {"strategy": st.key, "tf": st.timeframe, "direction": d, "entry": entry, "sl": sl, "tp": tp}
            ctx = build_context(sig, frames, {k: v for k, v in trends.items() if v}, news, events, now)
            res = await self.ai_brain.review(ctx)
            if not res:
                log.info("ai brain: no review for signal #%s", sid)
                return None
            details = " | ".join(f"{k}: {res.get(k, '')}" for k in ("trend", "levels", "news", "risk"))
            await self.db.add_ai_review(sid, res["decision"], res.get("confidence", 0), res.get("reason", ""),
                                        details, self.ai_brain.model, res.get("tokens_in", 0),
                                        res.get("tokens_out", 0))
            log.info("ai brain #%s: %s (%s%%) — %s", sid, res["decision"], res.get("confidence"), res.get("reason"))
            return res
        except Exception:  # noqa: BLE001 — теневая оценка никогда не мешает торговле
            log.exception("ai brain review #%s", sid)
            return None

    def enable_reentry(self, bars: int) -> None:
        """Включить повторный вход после выноса стопа (только в портфеле стратегий)."""
        self.reentry_bars = bars
        if bars > 0 and self.multi and all(st.key != "re" for st in self.strategies):
            self.strategies.append(STRATEGIES["re"])

    def _note_reentry(self, s: dict, when: pd.Timestamp | None = None) -> None:
        if self.reentry_bars <= 0 or s.get("strategy") in ("re", "news"):
            return   # повторный вход только после сделок стратегий (так проверено на истории)
        when = when or pd.Timestamp.now(tz="UTC")
        bar = when.tz_convert(None).floor("15min")
        self.reentry_pending.append({"d": int(s["direction"]), "stop": float(s["sl"]), "bar": bar})
        log.info("signal #%s stopped: re-entry %s if a M15 close returns beyond %.2f by %s", s.get("id"),
                 "BUY" if s["direction"] == 1 else "SELL", s["sl"], bar + pd.Timedelta(minutes=15 * self.reentry_bars))

    def reentry_direction(self, df: pd.DataFrame) -> int:
        """Последняя закрытая свеча M15 вернулась за уровень недавнего стопа — сторона той сделки, иначе 0."""
        if not self.reentry_pending or df.empty:
            return 0
        b = df.index[-1]
        b = b.tz_convert(None) if b.tzinfo else b
        close = float(df["close"].iloc[-1])
        keep, d = [], 0
        for p in self.reentry_pending:
            last = p["bar"] + pd.Timedelta(minutes=15 * self.reentry_bars)
            if b > last:
                continue                                        # окно истекло
            if not d and b >= p["bar"] and p["d"] * (close - p["stop"]) > 0:
                d = p["d"]                                      # вынос стопа: цена вернулась
                continue
            keep.append(p)
        self.reentry_pending = keep
        return d

    def breaking_against(self, d: int, now: pd.Timestamp) -> dict | None:
        """Недавняя сильная срочная новость против стороны d — её оценка (сигнал против не даём), иначе None."""
        if self.breaking is None:
            return None
        side, until, info = self.breaking
        if now >= until:
            self.breaking = None
            return None
        return info if side == -d else None

    async def _breaking_tick(self, now: pd.Timestamp, cache: dict, open_keys: set, open_dirs: set,
                             fresh_dirs: set) -> NewSignal | None:
        """Раз в news_signal_every секунд — свежие заголовки. Сильная новость: запоминаем её сторону (сигналы против
        не даём breaking_block_min минут) и даём сигнал «news» в её сторону с половинным лотом."""
        if self.news_breaking is None or self.news_signal_every <= 0:
            return None
        if time.monotonic() - self._breaking_check < self.news_signal_every:
            return None
        self._breaking_check = time.monotonic()
        info = await self.news_breaking(await self.market_text(now))
        if not info or info.get("strength") != "strong":
            return None
        d = {"bullish": 1, "bearish": -1}.get(info.get("bias"), 0)
        if d == 0:
            return None
        self.breaking = (d, now + pd.Timedelta(minutes=self.breaking_block_min), info)
        side = "BUY" if d == 1 else "SELL"
        log.info("breaking news → %s: %s", side, info.get("reason"))
        if not self.news_signals:
            return None
        if await self.day_closed(now):
            return None
        if "news" in open_keys or d in fresh_dirs:
            return None   # сделка по новости уже открыта или в эту сторону сигнал уже был на этой проверке
        if -d in open_dirs:
            log.info("news signal skipped: %s while an opposite trade is open", side)
            return None   # как у стратегий: встречный сигнал, пока открыта сделка в другую сторону, не даём
        hot = await self.news_hot(now) if self.news_pause_min > 0 else None
        if hot is not None or await self.top_news(now, self.news_guard_min) is not None:
            return None   # момент выхода новости из календаря — рывки в обе стороны
        st = STRATEGIES["news"]
        df = await self._candles(st.timeframe, now, cache)
        if df.empty:
            return None
        self.dfs[st.timeframe] = df
        price = await self.fresh_price() or self.last_price
        if not price:
            return None
        return await self._emit(st, df, d, now, price, self.news_signal_size, open_keys, open_dirs, fresh_dirs,
                                lambda lang: breaking_line(info, lang), prop_skip=True)

    async def volume_wall(self, now: pd.Timestamp, cache: dict, d: int) -> float | None:
        """Уровень «стены объёма» (POC за wall_days прошлых дней по свечам M15), если он стоит по ходу сделки d
        ближе wall_atr ATR; иначе None. Ошибка данных — None (сигнал не теряем)."""
        if self.wall_days <= 0 or self.wall_atr <= 0:
            return None
        try:
            return wall_blocks(await self._candles("15min", now, cache), d, self.wall_days, self.wall_atr)
        except Exception:  # noqa: BLE001
            log.exception("volume wall")
            return None

    def adx_filtered(self, st: LiveStrategy, df: pd.DataFrame) -> bool:
        """Пробой при сильном разгоне рынка (ADX ≥ adx_max) — сигнал только для проп-счетов (reports/ideas_research.md)."""
        if self.adx_max <= 0 or st.key not in self.adx_keys or len(df) < 30:
            return False
        self.last_adx = float(adx(df, 14)[-1])
        return self.last_adx >= self.adx_max

    last_adx = 0.0

    def pin_against(self, h1: pd.DataFrame, d: int) -> bool:
        """На последних pin_hours закрытых свечах H1 есть пин-бар против направления d."""
        if self.pin_hours <= 0 or len(h1) < 21:
            return False
        return bool((pin_bar(h1)[-self.pin_hours:] == -d).any())

    def size_for(self, key: str, bar: pd.Timestamp, d: int) -> float:
        """Множитель лота: другая стратегия за confluence_min минут дала сигнал в ту же сторону — confluence_strong,
        иначе confluence_single (reports/profit_research.md)."""
        if self.confluence_min <= 0:
            return 1.0
        win = pd.Timedelta(minutes=self.confluence_min)
        agree = any(k != key and v[1] == d and pd.Timedelta(0) <= bar - v[0] < win for k, v in self.recent.items())
        return self.confluence_strong if agree else self.confluence_single

    def volume_mult(self, df: pd.DataFrame) -> float:
        """Множитель лота по тиковому объёму последней закрытой свечи: на сильном объёме пробои и входы чаще
        доходят до цели (reports/edge_research.md). Нет объёма (запасной источник свечей) — 1."""
        n = self.volume_bars
        if n <= 0 or "volume" not in df or len(df) < n + 1:
            return 1.0
        v = df["volume"].astype(float)
        avg = float(v.iloc[-n - 1:-1].mean())
        if not avg > 0:
            return 1.0
        r = float(v.iloc[-1]) / avg
        if r < self.volume_low:
            return self.volume_cut
        if r > self.volume_high:
            return self.volume_boost
        return 1.0

    async def direction(self, df: pd.DataFrame, now: pd.Timestamp, st: LiveStrategy | None = None) -> int:
        """Сигнал на последней закрытой свече: 1 BUY, -1 SELL, 0 нет.
        С фильтром дневного тренда сигнал против тренда пропускается; у составной стратегии
        берётся первая её часть, давшая сигнал по тренду."""
        st = st or self.strategy
        if st.key == "re":
            return self.reentry_direction(df)
        raw = [int(p(df)[-1]) for p in (st.parts or (st.signals,))]
        if not any(raw):
            return 0
        if not st.daily_trend:
            return next(x for x in raw if x)
        trend = await self.daily_trend(now)
        return next((x for x in raw if x and x == trend), 0)

    async def is_flat(self, st: LiveStrategy, now: pd.Timestamp, cache: dict, bar: pd.Timestamp) -> bool:
        """Флэт для стратегии st (reports/range_regime_research.md): ADX(14) последней H4, закрытой к началу свечи
        bar, ниже st.flat_adx. Ошибка данных — не флэт (сигнал пропускаем)."""
        try:
            return h4_is_flat(await self._candles("4h", now, cache), bar, st.flat_adx)
        except Exception:  # noqa: BLE001
            log.exception("flat check (%s)", st.key)
            return False

    async def daily_trend(self, now: pd.Timestamp) -> int:
        """Дневной тренд по EMA50 (запрашиваем дневные свечи только когда он нужен, один раз за день UTC)."""
        day = now.tz_convert("UTC").normalize()
        if self._trend is None or self._trend[0] != day:
            self._trend = (day, daily_trend_side(await self.provider.candles("1day", 150), now))
        return self._trend[1]

    async def expected(self, lang: str = "ru") -> str:
        now = pd.Timestamp.now(tz="UTC")
        if self.multi:
            trend = await self.daily_trend(now)
            lines = [t(lang, "exp_portfolio", n=len(self.strategies))]
            lines += [f"• {t(lang, f'strat_{st.key}')}" for st in self.strategies]
            lines += [t(lang, "exp_daily_trend",
                        trend=t(lang, "exp_trend_up" if trend >= 0 else "exp_trend_down")),
                      t(lang, "exp_confirm")]
            return "\n".join(lines)
        tf = self.strategy.timeframe
        df = self.dfs.get(tf)
        if df is None or df.empty:
            df = closed_bars(await self.provider.candles(tf, CANDLES), tf, now)
            self.dfs[tf] = self.last_df = df
        trend = await self.daily_trend(now) if self.strategy.daily_trend else 0
        return expected_setup(df, self.strategy.key, now, self.tz, lang, trend)

    async def run_forever(self, interval: int) -> None:
        while True:
            try:
                await self.tick()
                self.last_ok = time.monotonic()
                self.last_error = ""   # старая ошибка уже не причина, если проверка потом прошла
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 — бот не должен падать из-за сети
                self.last_error = f"{type(e).__name__}: {e}"[:300]
                # не ERROR: о долгом сбое админу сообщает проверка «рынок не проверяется N минут»
                log.warning("market check failed", exc_info=True)
            self.busy("")
            await asyncio.sleep(interval)
