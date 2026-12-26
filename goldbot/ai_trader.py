"""ИИ-трейдер в тестовом режиме: Claude сам смотрит график и новости и решает — BUY, SELL или ждать,
со своим стопом и тейком. Сделки ВИРТУАЛЬНЫЕ: сообщение получает только админ, бот сам следит за стопом
и тейком по живой цене и считает итог в R (/aitrader). Подписчики, автоторговля и проп-счета не затрагиваются.

Зачем так: стратегию на ИИ честно не проверить на истории (модель «знает» прошлое), поэтому её проверяем
вперёд — 1–2 месяца виртуальных сделок. Если итог в плюсе на 30+ сделках, можно обсуждать подключение к торговле.

Расход: один вызов Claude раз в AI_TRADER_MIN минут, пока рынок открыт и у ИИ нет открытой сделки
(~$0.04 за вызов на Opus 5.5 → не больше ~$20 в месяц). При пустом балансе Anthropic (ai_status) не зовётся."""
from __future__ import annotations

import html
import json
import logging
import time
from typing import Awaitable, Callable, Optional

import pandas as pd

from . import ai_status
from .ai_brain import _bars
from .data import PIP
from .engine import TF_MINUTES, closed_bars, market_open

log = logging.getLogger(__name__)

# пределы, в которых сделку ИИ принимаем (иначе считаем ответ «ждать»)
MIN_SL_PIPS, MAX_SL_PIPS = 30.0, 800.0     # стоп от $3 до $80
MIN_RR, MAX_RR = 1.0, 6.0                  # тейк от 1R до 6R
IDEAS_KEEP = 5                             # сколько последних идей ИИ хранить для /aitrader
STATS_DAYS = 60                            # за сколько дней показывать ИИ итоги сигналов основного бота
MAX_HOLD_H = 48                            # дольше — закрываем по рынку («по времени»)
# цена Opus 5.5 за 1M токенов (вход, выход) — для прикидки расхода в /aitrader
PRICE = {"opus": (4.0, 20.0)}

SCHEMA = {
    "type": "object",
    "properties": {
        "trend": {"type": "string", "description": "одной фразой: тренд на D1/H4/H1"},
        "levels": {"type": "string", "description": "одной фразой: ключевые уровни поддержки и сопротивления рядом"},
        "news": {"type": "string", "description": "одной фразой: новости и календарь — что важно сейчас"},
        "action": {"type": "string", "enum": ["buy", "sell", "wait"]},
        "sl": {"type": "number", "description": "цена стопа (для wait — 0)"},
        "tp": {"type": "number", "description": "цена тейка (для wait — 0)"},
        "confidence": {"type": "integer", "description": "уверенность, 0–100"},
        "reason": {"type": "string", "description": "почему, по-русски одной короткой фразой"},
        "idea": {"type": "string",
                 "description": "одной фразой: твоя идея, как сделать бота прибыльнее (по итогам сделок и рынку), "
                                "или пусто, если новой идеи нет"},
    },
    "required": ["trend", "levels", "news", "action", "sl", "tp", "confidence", "reason", "idea"],
    "additionalProperties": False,
}

PROMPT = f"""Ты опытный трейдер золота (XAUUSD). Ты торгуешь сам: раз в час смотришь на рынок и решаешь —
купить (buy), продать (sell) или ждать (wait). Вход — по рынку, по текущей цене из данных ниже.
Правила:
- Входи только при ясной картине: тренд старших таймфреймов, понятный уровень для стопа, место до тейка.
  Нет такой картины — wait. Лучше пропустить час, чем войти наугад.
- Стоп ставь за ближайшую значимую структуру (минимум/максимум свечей, уровень), не ближе {MIN_SL_PIPS / 10:.0f}$
  и не дальше {MAX_SL_PIPS / 10:.0f}$ от входа (1$ = 10 пипсов). Тейк — у следующего уровня: не меньше 1.5 стопа
  и не больше {MAX_RR:.0f} стопов.
- Учитывай календарь: за 30 минут до сильной новости США (NFP, CPI, ФРС) лучше не входить.
- Учитывай свои прошлые сделки (ниже): не повторяй одну и ту же ошибку.
- Ниже правила основного бота (когда он даёт сигнал и когда нет) и итоги его сигналов. Это опыт, проверенный
  историей: уважай его фильтры (не входи там, где бот не входит), смотри, какие стратегии и направления сейчас
  работают, и не входи против открытой сделки бота без сильной причины. Но решение принимай сам.
- Ты не ограничен стратегиями бота: используй свои знания (price action, ликвидность, сессии, уровни,
  поведение золота на новостях, корреляции с долларом) и ищи входы, которых у бота нет. Цель — максимальная
  прибыль при разумном риске.
- В поле idea коротко предложи, что изменить в боте или в своей торговле, чтобы зарабатывать больше, —
  только если видишь это из данных (итоги стратегий, свои ошибки). Нет новой идеи — оставь пустым.
- Не выдумывай данные, которых нет ниже. Цены пиши числом с двумя знаками.
Все ответы по-русски, коротко."""

Notify = Callable[[str], Awaitable[None]]


def check_trade(action: str, price: float, sl: float, tp: float) -> tuple[int, str]:
    """Проверка ответа ИИ: (направление 1/−1, "") или (0, почему не принят)."""
    if action not in ("buy", "sell"):
        return 0, "ждать"
    d = 1 if action == "buy" else -1
    risk, reward = d * (price - sl) / PIP, d * (tp - price) / PIP
    if risk <= 0 or reward <= 0:
        return 0, "стоп или тейк не с той стороны от цены"
    if not MIN_SL_PIPS <= risk <= MAX_SL_PIPS:
        return 0, f"стоп {risk:.0f} пипсов — вне пределов {MIN_SL_PIPS:.0f}–{MAX_SL_PIPS:.0f}"
    rr = reward / risk
    if not MIN_RR <= rr <= MAX_RR:
        return 0, f"тейк {rr:.1f}R — вне пределов {MIN_RR:.0f}–{MAX_RR:.0f}R"
    return d, ""


def trade_r(t: dict, exit_price: float) -> float:
    """Итог сделки в R (в стопах): +2 — заработали два риска, −1 — стоп."""
    risk = abs(t["entry"] - t["sl"])
    return round(t["direction"] * (exit_price - t["entry"]) / risk, 2) if risk else 0.0


def hit(t: dict, price: float, bars: pd.DataFrame | None) -> tuple[str, float] | None:
    """Задет стоп или тейк (по цене и по high/low свечей с открытия; если оба в одной свече — стоп)."""
    hi = lo = price
    if bars is not None and not bars.empty and t.get("created_at"):
        created = pd.Timestamp(t["created_at"])
        created = created.tz_convert(None) if created.tzinfo else created
        part = bars[bars.index >= created.floor("min")]
        if not part.empty:
            hi, lo = max(hi, float(part["high"].max())), min(lo, float(part["low"].min()))
    d = t["direction"]
    best, worst = (hi, lo) if d == 1 else (lo, hi)
    if d * (worst - t["sl"]) <= 0:
        return "sl", t["sl"]
    if d * (best - t["tp"]) >= 0:
        return "tp", t["tp"]
    return None


def history_text(rows: list[dict], n: int = 6) -> str:
    done = [r for r in rows if r["status"] != "open"][:n]
    if not done:
        return "Твоих прошлых сделок пока нет."
    lines = [f"{r['created_at'][:16]} {'BUY' if r['direction'] == 1 else 'SELL'} от {r['entry']:.2f}: "
             f"{ {'tp': 'тейк', 'sl': 'стоп', 'time': 'по времени'}.get(r['status'], r['status'])} "
             f"{(r['r'] or 0):+.1f}R — {r['reason']}" for r in done]
    return "Твои последние сделки (новые сверху):\n" + "\n".join(lines)


def rules_text(engine) -> str:
    """Правила основного бота (какие стратегии, когда он даёт сигнал и когда нет) — из его текущих настроек.
    Берутся из движка при каждом вопросе, так что после смены настроек ИИ сразу видит новые."""
    g = lambda k, default=0: getattr(engine, k, default)  # noqa: E731
    out = ["Правила основного бота (механические стратегии, отобраны бэктестом 2023–2026):"]
    for st in getattr(engine, "strategies", []):
        out.append(f"- {st.key}: {st.title}" + (" — только по дневному тренду" if st.daily_trend else ""))
    if g("sl_atr") and g("tp_atr"):
        out.append(f"Стоп {g('sl_atr'):g} ATR(14) сигнального ТФ (не меньше {g('sl_min_pips', 50):.0f} пипсов).")
    if g("partial_r"):
        out.append(f"На +{g('partial_r'):g}R фиксирует {g('partial_pct', 0.5):.0%} и переносит стоп в безубыток; "
                   f"тейк остатка {g('final_r') or '-'}R (трендовые стратегии {g('trend_r') or '-'}R).")
    no = []
    if g("news_pause_min"):
        no.append(f"за {g('news_pause_min')} мин до важной новости США")
    if g("news_hot_before") or g("news_hot_after"):
        no.append(f"от {g('news_hot_before')} мин до и {g('news_hot_after')} мин после выхода новости")
    if g("news_block", False):
        no.append("против сильного фона новостей")
    if g("max_sl_streak"):
        no.append(f"после {g('max_sl_streak')} стопов подряд за день — до завтра")
    if g("pin_hours"):
        no.append(f"при пин-баре H1 против сигнала на последних {g('pin_hours')} свечах")
    if g("adx_max"):
        no.append(f"трендовые стратегии при ADX ≥ {g('adx_max'):g} (только проп)")
    if g("wall_days"):
        no.append(f"при «стене объёма» за {g('wall_days')} дней впереди по ходу сделки (только проп)")
    if g("breaking_block_min"):
        no.append(f"{g('breaking_block_min')} мин против сильной срочной новости")
    if no:
        out.append("Сигнал НЕ даётся: " + "; ".join(no) + ".")
    if g("confirm_size", 1.0) > 1:
        out.append(f"Лот ×{g('confirm_size'):g}, если в ту же сторону уже открыта сделка в прибыли ≥ "
                   f"{g('confirm_r', 1.0):g}R.")
    if g("reentry_bars"):
        out.append("После выноса стопа и возврата цены за стоп — повторный вход в ту же сторону.")
    return "\n".join(out)


def bot_stats_text(rows: list[dict], open_rows: list[dict], r_of, days: int) -> str:
    """Итоги сигналов основного бота за days дней по стратегиям и по направлению, последние сигналы и открытые.
    Только цены и итоги сигналов — данных подписчиков здесь нет."""
    closed = [(r, r_of(r)) for r in rows if r.get("status") != "open"]
    closed = [(r, x) for r, x in closed if x is not None]
    if not closed and not open_rows:
        return "Сигналов основного бота за последние дни нет."
    out = [f"Итоги сигналов основного бота за {days} дней (R — в стопах):"]

    def line(name: str, xs: list[float]) -> str:
        wins = sum(1 for x in xs if x > 0)
        return f"- {name}: {len(xs)} сделок, в плюсе {wins / len(xs):.0%}, итог {sum(xs):+.1f}R"
    by: dict[str, list[float]] = {}
    for r, x in closed:
        by.setdefault(r["strategy"], []).append(x)
    for k, xs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        out.append(line(k, xs))
    for d, name in ((1, "все BUY"), (-1, "все SELL")):
        xs = [x for r, x in closed if r["direction"] == d]
        if xs:
            out.append(line(name, xs))
    if closed:
        out.append("Последние закрытые сигналы бота (новые сверху):")
        for r, x in sorted(closed, key=lambda rx: -rx[0]["id"])[:10]:
            out.append(f"  {str(r['created_at'])[:16]} {'BUY' if r['direction'] == 1 else 'SELL'} {r['strategy']} "
                       f"от {r['entry']:.2f}: {r['status']} {x:+.1f}R")
    if open_rows:
        out.append("Сейчас у бота открыты: " + "; ".join(
            f"{'BUY' if r['direction'] == 1 else 'SELL'} {r['strategy']} от {r['entry']:.2f} (стоп {r['sl']:.2f}, "
            f"тейк {r['tp']:.2f})" for r in open_rows))
    else:
        out.append("Сейчас у бота открытых сигналов нет.")
    return "\n".join(out)


def build_context(price: float, frames: dict[str, pd.DataFrame | None], trends: dict[str, int],
                  news: dict | None, events: list[dict], history: str, now: pd.Timestamp,
                  rules: str = "", bot_stats: str = "") -> str:
    parts = [f"Время (UTC): {now:%Y-%m-%d %H:%M} ({now:%A})", f"Текущая цена XAUUSD: {price:.2f}"]
    if rules:
        parts.append(rules)
    if bot_stats:
        parts.append(bot_stats)
    if trends:
        parts.append("Тренд по EMA50: " + ", ".join(f"{k} {'вверх' if v > 0 else 'вниз'}" for k, v in trends.items()))
    if news and news.get("bias"):
        parts.append(f"Фон новостей: {news.get('bias')}, сила {news.get('strength', '?')}. {news.get('reason', '')}")
    else:
        parts.append("Фон новостей: нет оценки")
    if events:
        parts.append("Календарь (ближайшие часы): " + "; ".join(
            f"{e.get('ts', '')[:16]} {e.get('country', '')} {e.get('title', '')} ({e.get('impact', '')}) "
            f"прогноз {e.get('forecast') or '-'}" for e in events[:8]))
    else:
        parts.append("Календарь: важных событий в ближайшие часы нет")
    parts.append(history)
    for label, n in (("D1", 20), ("H4", 30), ("H1", 48), ("M15", 48)):
        parts.append(f"\nСвечи {label} (последние {n}, время UTC):\n{_bars(frames.get(label), n)}")
    return "\n".join(parts)


async def load_ideas(db) -> list[dict]:
    try:
        return json.loads(await db.get_kv("ai_trader_ideas") or "[]")
    except ValueError:
        return []


def max_drawdown(rs: list[float]) -> float:
    """Самая глубокая просадка серии итогов в R (от пика до дна), положительным числом."""
    peak = cur = dd = 0.0
    for x in rs:
        cur += x
        peak = max(peak, cur)
        dd = max(dd, peak - cur)
    return dd


def trial_text(trades: list[dict], bot_rs: list[float], days: int, start: str, cost: float | None) -> str:
    """Итог испытательного срока: сделки ИИ против сигналов основного бота за то же время."""
    closed = sorted((t for t in trades if t["status"] != "open"), key=lambda t: t["id"])
    rs = [t["r"] or 0 for t in closed]
    out = [f"🏁 <b>Испытательный срок ИИ-трейдера закончен</b> ({days} дней с {start})", ""]
    if rs:
        wins = sum(1 for x in rs if x > 0)
        out += [f"🤖 ИИ: {len(rs)} сделок, в плюсе {wins / len(rs):.0%}, итог <b>{sum(rs):+.1f}R</b>, "
                f"просадка {max_drawdown(rs):.1f}R."]
    else:
        out += ["🤖 ИИ за это время не закрыл ни одной сделки."]
    if bot_rs:
        wins = sum(1 for x in bot_rs if x > 0)
        out.append(f"📡 Сигналы бота: {len(bot_rs)} сделок, в плюсе {wins / len(bot_rs):.0%}, "
                   f"итог <b>{sum(bot_rs):+.1f}R</b>, просадка {max_drawdown(bot_rs):.1f}R.")
    if cost is not None:
        out.append(f"💸 Расход Anthropic на ИИ-трейдера: ~${cost:.2f}.")
    out.append("")
    if len(rs) < 30:
        out.append(f"Вывод: сделок мало ({len(rs)} из нужных 30), судить рано. Советую продлить тест ещё на месяц.")
    elif sum(rs) > 0 and max_drawdown(rs) < max(sum(rs), 1):
        out.append("Вывод: ИИ в плюсе. Можно обсуждать подключение к торговле малым лотом.")
    else:
        out.append("Вывод: ИИ не заработал — к реальной торговле не подключаем.")
    out.append("Виртуальные сделки продолжаются, пока не выключите: /aitrader off.")
    return "\n".join(out)


def cost_usd(model: str, tokens_in: int, tokens_out: int) -> float | None:
    for k, (pin, pout) in PRICE.items():
        if k in model:
            return (tokens_in * pin + tokens_out * pout) / 1e6
    return None


def report(rows: list[dict], calls: dict, model: str, enabled: bool, ideas: list[dict] | None = None) -> str:
    """Текст /aitrader: итог виртуальных сделок ИИ."""
    closed = [r for r in rows if r["status"] != "open"]
    opened = [r for r in rows if r["status"] == "open"]
    out = ["🤖 <b>ИИ-трейдер (виртуальные сделки)</b>", ""]
    if not rows:
        out.append("Сделок пока нет. Claude раз в час смотрит рынок и входит, только когда видит ясную картину.")
    else:
        rs = [r["r"] or 0 for r in closed]
        if rs:
            wins = sum(1 for x in rs if x > 0)
            out.append(f"Закрыто сделок: {len(rs)}, в плюсе {wins / len(rs):.0%}, итог <b>{sum(rs):+.1f}R</b> "
                       f"(в среднем {sum(rs) / len(rs):+.2f}R на сделку).")
            out.append(f"При риске 1 % на сделку это примерно {sum(rs):+.1f} % к счёту.")
        if opened:
            out.append(f"Открыто сейчас: {len(opened)}.")
        out.append("")
        if len(closed) < 30:
            out.append(f"Для вывода нужно хотя бы 30 закрытых сделок (сейчас {len(closed)}). Пока рано судить.")
        elif sum(rs) > 0:
            out.append("ИИ в плюсе на 30+ сделках — можно обсуждать подключение к торговле малым лотом.")
        else:
            out.append("ИИ не заработал на 30+ сделках — к реальной торговле его не подключаем.")
        out += ["", "Последние сделки:"]
        for r in rows[:6]:
            side = "🟢 BUY" if r["direction"] == 1 else "🔴 SELL"
            res = "открыта" if r["status"] == "open" else f"{(r['r'] or 0):+.1f}R"
            out.append(f"#{r['id']} {side} {r['entry']:.2f} — {res}: {html.escape(str(r['reason']))}")
    if ideas:
        out += ["", "💡 Идеи ИИ, как сделать бота прибыльнее (сами в бота не попадают — сначала бэктест):"]
        out += [f"• {i['at']}: {html.escape(i['text'])}" for i in ideas]
    out.append("")
    out.append(f"Вопросов Claude: {calls.get('calls', 0)}, из них «ждать»: {calls.get('waits', 0)}.")
    usd = cost_usd(model, calls.get("tokens_in", 0), calls.get("tokens_out", 0))
    if usd is not None:
        out.append(f"Расход Anthropic на ИИ-трейдера: ~${usd:.2f}.")
    out.append(f"ИИ-трейдер {'включён' if enabled else 'выключен'}, модель {html.escape(model)}. "
               f"{'Выключить: /aitrader off' if enabled else 'Включить: /aitrader on'}")
    return "\n".join(out)


class AITrader:
    """Цикл ИИ-трейдера. engine — SignalEngine (цена, свечи, тренд, новости), notify — сообщение админу."""

    def __init__(self, engine, db, model: str, notify: Notify, every_min: int = 60, effort: str = "low",
                 trial_days: int = 30):
        self.engine, self.db, self.model, self.notify = engine, db, model, notify
        self.trial_days = trial_days
        self.every = max(5, every_min) * 60
        self.effort = effort
        self.paused_until = 0.0
        self.ask: Optional[Callable[[str], Awaitable[dict | None]]] = None   # подмена в тестах

    async def enabled(self) -> bool:
        return await self.db.get_kv("ai_trader_off") != "1"

    async def step(self, now: pd.Timestamp | None = None) -> None:
        """Один проход: следим за открытыми сделками; если их нет и пора — спрашиваем Claude."""
        now = now or pd.Timestamp.now(tz="UTC")
        await self.trial_check(now)
        if not market_open(now):
            return
        trades = await self.db.open_ai_trades()
        if trades:
            await self.watch(trades, now)
            if await self.db.open_ai_trades():
                return
        if not await self.enabled():
            return
        last = float(await self.db.get_kv("ai_trader_last") or 0)
        if time.time() - last < self.every:
            return
        if self.ask is None and (not ai_status.usable() or time.time() < self.paused_until):
            return
        await self.db.set_kv("ai_trader_last", str(time.time()))
        await self.think(now)

    def _bars(self) -> pd.DataFrame | None:
        """Самые мелкие свечи, что уже есть у движка (для теней между опросами цены)."""
        tfs = [tf for tf in self.engine.dfs if tf in TF_MINUTES]
        if not tfs:
            return None
        return self.engine.dfs[min(tfs, key=lambda tf: TF_MINUTES[tf])]

    async def watch(self, trades: list[dict], now: pd.Timestamp) -> None:
        price = await self.engine.fresh_price(max_age=30)
        if price is None:
            return
        bars = self._bars()
        for t in trades:
            res = hit(t, price, bars)
            if res is None:
                created = pd.Timestamp(t["created_at"])
                if now - created < pd.Timedelta(hours=MAX_HOLD_H):
                    continue
                res = ("time", price)
            status, exit_price = res
            r = -1.0 if status == "sl" else trade_r(t, exit_price)
            await self.db.close_ai_trade(t["id"], status, exit_price, r)
            word = {"tp": "✅ по тейку", "sl": "❌ по стопу", "time": f"⏱ по времени ({MAX_HOLD_H} ч)"}[status]
            log.info("ai trade #%s closed %s at %.2f: %+.2fR", t["id"], status, exit_price, r)
            await self.notify(f"🤖 ИИ-сделка #{t['id']} закрыта {word} на {exit_price:.2f}: <b>{r:+.1f}R</b>\n"
                              f"(виртуальная, итоги — /aitrader)")

    async def context(self, price: float, now: pd.Timestamp) -> str:
        from .indicators import ema
        frames: dict = {}
        for label, tf, n in (("D1", "1day", 60), ("H4", "4h", 80), ("H1", "1h", 80), ("M15", "15min", 60)):
            df = self.engine.dfs.get(tf)
            try:
                if df is None or len(df) < n // 2:
                    df = closed_bars(await self.engine.provider.candles(tf, n), tf, now)
            except Exception:  # noqa: BLE001 — нет ТФ: ИИ увидит «нет данных»
                df = None
            frames[label] = df
        trends: dict = {}
        try:
            trends["D1"] = await self.engine.daily_trend(now)
        except Exception:  # noqa: BLE001
            pass
        for label in ("H4", "H1"):
            f = frames.get(label)
            if f is not None and len(f) >= 50:
                trends[label] = 1 if f.close.iloc[-1] > ema(f.close, 50).iloc[-1] else -1
        news = None
        if self.engine.news_bias is not None:
            try:
                news = await self.engine.news_bias(await self.engine.market_text(now))
            except Exception:  # noqa: BLE001
                news = None
        try:
            events = [e for e in await self.db.events_between(
                (now - pd.Timedelta(hours=1)).to_pydatetime(), (now + pd.Timedelta(hours=8)).to_pydatetime())
                if e.get("impact") in ("High", "Medium")]
        except Exception:  # noqa: BLE001
            events = []
        hist = history_text(await self.db.ai_trade_rows(20))
        stats = ""
        try:
            from .results import signal_r
            since = (now - pd.Timedelta(days=STATS_DAYS)).to_pydatetime()
            rows = await self.db.signals_between(since, now.to_pydatetime())
            opened = [r for r in await self.db.open_signals() if not r.get("prop_only")]
            stats = bot_stats_text(rows, opened, signal_r, STATS_DAYS)
        except Exception:  # noqa: BLE001 — без статистики бота ИИ всё равно может решать
            log.exception("ai trader: bot stats")
        return build_context(price, frames, {k: v for k, v in trends.items() if v}, news, events, hist, now,
                             rules_text(self.engine), stats)

    async def think(self, now: pd.Timestamp) -> int | None:
        """Спросить Claude и, если он входит, открыть виртуальную сделку. Номер сделки или None."""
        try:
            price = await self.engine.fresh_price()
            if price is None:
                return None
            ctx = await self.context(price, now)
            res = await (self.ask or self._ask)(ctx)
            if not res:
                return None
            action = res.get("action", "wait")
            if not await self.db.get_kv("ai_trader_start"):   # испытательный срок начинается с первого ответа
                await self.db.set_kv("ai_trader_start", now.isoformat())
                await self.notify(f"🤖 <b>ИИ-трейдер начал работу.</b> Испытательный срок — {self.trial_days} дней: "
                                  "Claude сам даёт виртуальные сделки только вам, бот считает итог. "
                                  "В конце пришлю сравнение с сигналами бота. Итоги в любой момент: /aitrader")
            await self.save_idea(str(res.get("idea") or "").strip())
            await self.db.add_ai_call(action, str(res.get("reason", "")), res.get("tokens_in", 0),
                                      res.get("tokens_out", 0))
            if action == "wait":
                log.info("ai trader: wait — %s", res.get("reason"))
                return None
            entry = await self.engine.fresh_price() or price   # вход по цене после ответа ИИ
            sl, tp = float(res.get("sl") or 0), float(res.get("tp") or 0)
            d, why = check_trade(action, entry, sl, tp)
            if not d:
                log.info("ai trader: %s rejected (%s) — %s", action, why, res.get("reason"))
                return None
            details = " | ".join(f"{k}: {res.get(k, '')}" for k in ("trend", "levels", "news"))
            tid = await self.db.add_ai_trade(d, entry, sl, tp, int(res.get("confidence") or 0),
                                             str(res.get("reason", "")), details, self.model,
                                             now.to_pydatetime())
            risk, reward = abs(entry - sl) / PIP, abs(tp - entry) / PIP
            log.info("ai trade #%s %s %.2f sl %.2f tp %.2f", tid, action, entry, sl, tp)
            e = html.escape
            await self.notify(
                f"🤖 <b>ИИ-сделка #{tid}</b> (виртуальная, только для вас)\n\n"
                f"{'🟢 BUY' if d == 1 else '🔴 SELL'} XAUUSD по {entry:.2f}\n"
                f"Стоп {sl:.2f} ({risk:.0f} п) · Тейк {tp:.2f} ({reward:.0f} п, {reward / risk:.1f}R)\n"
                f"Уверенность {int(res.get('confidence') or 0)} %\n\n"
                f"💬 {e(str(res.get('reason', '')))}\n"
                f"📈 {e(str(res.get('trend', '')))}\n🧱 {e(str(res.get('levels', '')))}\n"
                f"📰 {e(str(res.get('news', '')))}\n\n"
                "Бот сам проследит за стопом и тейком и посчитает итог. Подписчикам и на счета не отправляется.")
            return tid
        except Exception:  # noqa: BLE001 — ИИ-трейдер никогда не мешает основному боту
            log.exception("ai trader")
            return None

    async def trial_check(self, now: pd.Timestamp) -> bool:
        """Испытательный срок: отсчёт с первого ответа Claude (kv ai_trader_start); через trial_days дней —
        один раз итог админу. True — итог отправлен сейчас."""
        start = await self.db.get_kv("ai_trader_start")
        if self.trial_days <= 0 or not start or await self.db.get_kv("ai_trader_trial_done"):
            return False
        t0 = pd.Timestamp(start)
        if now - t0 < pd.Timedelta(days=self.trial_days):
            return False
        await self.db.set_kv("ai_trader_trial_done", now.isoformat())
        from .results import signal_r
        trades = [t for t in await self.db.ai_trade_rows() if pd.Timestamp(t["created_at"]) >= t0]
        bot = await self.db.signals_between(t0.to_pydatetime(), now.to_pydatetime())
        bot_rs = [x for x in (signal_r(r) for r in bot if r.get("status") != "open") if x is not None]
        calls = await self.db.ai_call_stats()
        await self.notify(trial_text(trades, bot_rs, self.trial_days, t0.tz_convert("UTC").strftime("%d.%m.%Y"),
                                     cost_usd(self.model, calls["tokens_in"], calls["tokens_out"])))
        return True

    async def save_idea(self, idea: str) -> None:
        """Идеи ИИ, как улучшить бота: последние IDEAS_KEEP разных — для /aitrader."""
        if len(idea) < 10:
            return
        ideas = await load_ideas(self.db)
        if idea in [i["text"] for i in ideas]:
            return
        ideas.insert(0, {"at": pd.Timestamp.now(tz="UTC").strftime("%d.%m %H:%M"), "text": idea[:300]})
        await self.db.set_kv("ai_trader_ideas", json.dumps(ideas[:IDEAS_KEEP], ensure_ascii=False))

    async def _ask(self, context: str) -> dict | None:
        import anthropic

        client = anthropic.AsyncAnthropic(timeout=120, max_retries=2)
        try:
            resp = await client.beta.messages.create(
                model=self.model,
                max_tokens=3000,
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=PROMPT,
                messages=[{"role": "user", "content": context}],
            )
        except anthropic.APIStatusError as e:
            log.warning("ai trader error %s: %s", e.status_code, e.message)
            ai_status.note_error(e)
            if e.status_code in (400, 401, 402, 403):
                self.paused_until = time.time() + 1800
            return None
        except anthropic.APIConnectionError:
            log.warning("ai trader connection error")
            return None
        ai_status.note_ok()
        if resp.stop_reason in ("refusal", "max_tokens"):
            return None
        try:
            data = json.loads(next(b.text for b in resp.content if b.type == "text"))
        except (StopIteration, ValueError):
            return None
        usage = getattr(resp, "usage", None)
        data["tokens_in"] = getattr(usage, "input_tokens", 0) or 0
        data["tokens_out"] = getattr(usage, "output_tokens", 0) or 0
        return data

    async def loop(self, every: float = 30) -> None:
        import asyncio
        while True:
            try:
                await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.exception("ai trader loop")
            await asyncio.sleep(every)
