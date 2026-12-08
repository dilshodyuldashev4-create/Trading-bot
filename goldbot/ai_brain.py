"""ИИ-«мозг» в теневом режиме: Claude смотрит на каждый сигнал как опытный трейдер золота и говорит,
взял бы он сделку или пропустил бы, с причиной. Торговлю это НЕ меняет — оценки только пишутся в базу
(таблица ai_reviews), а /aibrain сравнивает итоги сигналов, которые ИИ взял бы, и тех, что пропустил бы.
Если через несколько недель «пропущенные» в сумме убыточны, можно будет включить ИИ как фильтр.

Идея (несколько точек зрения на сделку — тренд, уровни, новости, риск) взята из открытого проекта
TradingAgents (TauricResearch, Apache-2.0); код свой."""
from __future__ import annotations

import html
import json
import logging
import time

import pandas as pd

from . import ai_status
from .data import PIP

log = logging.getLogger(__name__)

SCHEMA = {
    "type": "object",
    "properties": {
        "trend": {"type": "string", "description": "одной фразой: тренд на D1/H4/H1 и куда смотрит сделка"},
        "levels": {"type": "string", "description": "одной фразой: ближайшие уровни, хватает ли места до тейка"},
        "news": {"type": "string", "description": "одной фразой: новости и календарь — за или против"},
        "risk": {"type": "string", "description": "одной фразой: главный риск сделки"},
        "decision": {"type": "string", "enum": ["take", "skip"]},
        "confidence": {"type": "integer", "description": "уверенность в решении, 0–100"},
        "reason": {"type": "string", "description": "итог по-русски одной короткой фразой"},
    },
    "required": ["trend", "levels", "news", "risk", "decision", "confidence", "reason"],
    "additionalProperties": False,
}

PROMPT = """Ты опытный трейдер золота (XAUUSD) и риск-менеджер. Механическая стратегия только что дала сигнал.
Твоя задача — как человек посмотреть на всю картину и решить, взял бы ты эту сделку или пропустил бы.
Разбери по очереди: 1) тренд на старших таймфреймах (D1, H4, H1) — по нему сделка или против;
2) уровни: максимумы/минимумы прошлых дней и недавние экстремумы — нет ли сильного уровня прямо перед тейком,
не входим ли мы в самый конец движения (вход после длинного импульса без отката);
3) новости: фон новостей и важные события в календаре в ближайшие часы;
4) риск: что может пойти не так.
Помни: стратегии отобраны бэктестом и в среднем прибыльны, поэтому skip — только когда видишь конкретную
причину против, а не из общей осторожности. Не выдумывай данные, которых нет ниже.
Все ответы по-русски, коротко."""


def _bars(df: pd.DataFrame | None, n: int) -> str:
    if df is None or df.empty:
        return "нет данных"
    rows = []
    for ts, r in df.tail(n).iterrows():
        vol = f" v{int(r['volume'])}" if "volume" in df.columns and pd.notna(r.get("volume")) and r["volume"] else ""
        rows.append(f"{pd.Timestamp(ts):%m-%d %H:%M} O{r['open']:.2f} H{r['high']:.2f} L{r['low']:.2f} "
                    f"C{r['close']:.2f}{vol}")
    return "\n".join(rows)


def build_context(sig: dict, frames: dict[str, pd.DataFrame | None], trends: dict[str, int],
                  news: dict | None, events: list[dict], now: pd.Timestamp) -> str:
    """Текст для Claude: сигнал, свечи нескольких таймфреймов, тренды, новости и календарь."""
    d = sig["direction"]
    side = "BUY" if d == 1 else "SELL"
    sl_pips = abs(sig["entry"] - sig["sl"]) / PIP
    tp_pips = abs(sig["tp"] - sig["entry"]) / PIP
    parts = [
        f"Время (UTC): {now:%Y-%m-%d %H:%M} ({now:%A})",
        f"Сигнал: {side} XAUUSD по стратегии {sig['strategy']} (таймфрейм {sig.get('tf') or '?'}), "
        f"вход {sig['entry']:.2f}, стоп {sig['sl']:.2f} ({sl_pips:.0f} пипсов), тейк {sig['tp']:.2f} "
        f"({tp_pips:.0f} пипсов, {tp_pips / sl_pips:.1f}R)" if sl_pips else "",
    ]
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
    for label, n in (("D1", 15), ("H4", 30), ("H1", 48), ("сигнальный ТФ", 40)):
        parts.append(f"\nСвечи {label} (последние {n}):\n{_bars(frames.get(label), n)}")
    return "\n".join(p for p in parts if p)


class AIBrain:
    def __init__(self, model: str, effort: str = "low"):
        self.model, self.effort = model, effort
        self.paused_until = 0.0   # после ошибки баланса/ключа не дёргаем API полчаса

    @staticmethod
    def available() -> bool:
        return ai_status.usable()

    async def review(self, context: str) -> dict | None:
        """Мнение Claude по сигналу: {decision: take|skip, confidence, reason, trend, levels, news, risk}.
        None — нет ключа, ошибка или отказ."""
        if not self.available() or time.time() < self.paused_until:
            return None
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
            log.warning("ai brain error %s: %s", e.status_code, e.message)
            ai_status.note_error(e)
            if e.status_code in (400, 401, 402, 403) and any(
                    w in str(e.message).lower() for w in ("credit", "balance", "billing", "api key", "permission")):
                self.paused_until = time.time() + 1800
            return None
        except anthropic.APIConnectionError:
            log.warning("ai brain connection error")
            return None
        ai_status.note_ok()
        if resp.stop_reason in ("refusal", "max_tokens"):
            return None
        try:
            data = json.loads(next(b.text for b in resp.content if b.type == "text"))
        except (StopIteration, ValueError):
            return None
        if data.get("decision") not in ("take", "skip"):
            return None
        usage = getattr(resp, "usage", None)
        data["tokens_in"] = getattr(usage, "input_tokens", 0) or 0
        data["tokens_out"] = getattr(usage, "output_tokens", 0) or 0
        return data


def report(rows: list[dict], r_of) -> str:
    """Отчёт /aibrain. rows — сигналы с оценкой ИИ (поля signals + decision, confidence, reason);
    r_of(row) — итог сигнала в R или None, если сделка открыта."""
    closed = [(r, r_of(r)) for r in rows]
    closed = [(r, x) for r, x in closed if x is not None]
    total = len(rows)
    if not total:
        return ("🧠 <b>ИИ-мозг (теневой режим)</b>\n\nОценок пока нет. Claude оценивает каждый новый сигнал, "
                "торговлю это не меняет. Загляните через неделю.")

    def line(name: str, items: list[float]) -> str:
        if not items:
            return f"{name}: 0 сделок"
        wins = sum(1 for x in items if x > 0)
        return (f"{name}: {len(items)} сделок, в плюсе {wins / len(items):.0%}, "
                f"итог <b>{sum(items):+.1f}R</b> (в среднем {sum(items) / len(items):+.2f}R)")

    take = [x for r, x in closed if r["decision"] == "take"]
    skip = [x for r, x in closed if r["decision"] == "skip"]
    allr = take + skip
    out = ["🧠 <b>ИИ-мозг (теневой режим)</b>", "",
           f"Оценено сигналов: {total}, закрыто: {len(closed)}.", "",
           line("✅ ИИ взял бы", take), line("⛔ ИИ пропустил бы", skip), line("📊 Все сигналы", allr), ""]
    if len(closed) < 30:
        out.append(f"Для вывода нужно хотя бы 30 закрытых сделок (сейчас {len(closed)}). Пока рано судить.")
    elif sum(skip) < 0 and sum(take) > sum(allr):
        out.append(f"Фильтр помог бы: без «пропущенных» итог {sum(take):+.1f}R вместо {sum(allr):+.1f}R. "
                   "Можно обсуждать включение.")
    else:
        out.append("Фильтр не помог бы: сигналы, которые ИИ пропустил бы, в сумме не убыточны. Оставляем бота как есть.")
    last = rows[:5]
    if last:
        out += ["", "Последние оценки:"]
        for r in last:
            mark = "✅" if r["decision"] == "take" else "⛔"
            res = r_of(r)
            res_s = f"{res:+.1f}R" if res is not None else "открыт"
            out.append(f"{mark} #{r['id']} {'BUY' if r['direction'] == 1 else 'SELL'} {r['strategy']} "
                       f"({r['confidence']}%) — {res_s}: {html.escape(str(r['reason']))}")
    return "\n".join(out)
