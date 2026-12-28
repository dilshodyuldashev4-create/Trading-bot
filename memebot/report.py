"""Итог виртуальных покупок новых токенов (текст для Telegram). Только чтение базы — можно звать из бота по золоту."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import time

from .sim import Position

RULES = {
    "all": "Все подряд (без проверок)",
    "fast": "Сразу при запуске + быстрая проверка",
    "safe": "Через 10 мин + полная проверка",
    "hype": "Полная проверка + шум (X, Telegram, покупатели)",
    "dev": "Сразу + быстрая проверка + история создателя",
}
CHAINS = {"solana": "Solana", "bsc": "BNB Chain", "eth": "Ethereum"}


def _money(x: float) -> str:
    return f"{'+' if x >= 0 else '−'}${abs(x):,.2f}".replace(",", " ")


def _spaced(reason: str) -> str:
    """В сгруппированной причине число заменено на N и съело пробел: «держит N%» → «держит N %»."""
    return re.sub(r"(?<![A-Za-z])N(?=[^\s,.)])", "N ", reason)


SUSPECT_PEAK = 100.0   # до исправления 28.12.2026 пик считался и по ценам из пустых пулов — такие сделки под сомнением


def suspect(p: Position) -> bool:
    """Старая сделка (до честного учёта), у которой пик от x100: пик и продажи могли быть по цене из пустого пула."""
    return not p.honest and p.peak_mult >= SUSPECT_PEAK


def summarize(positions: list[Position]) -> dict:
    spent = sum(p.spent() for p in positions)
    back = sum(p.cash + p.value() for p in positions)
    peaks = [p.peak_mult for p in positions]
    return {"n": len(positions), "open": sum(p.status == "open" for p in positions), "spent": spent, "back": back,
            "pnl": back - spent, "pct": (100 * (back - spent) / spent) if spent else 0.0,
            "x2": sum(m >= 2 for m in peaks), "x10": sum(m >= 10 for m in peaks),
            "x100": sum(m >= 100 for m in peaks), "x1000": sum(m >= 1000 for m in peaks),
            "zero": sum(p.status == "closed" and p.cash <= 0 for p in positions),
            "rug": sum(p.reason == "вынули ликвидность" for p in positions),
            "best": max(positions, key=lambda p: p.pnl(), default=None)}


def build_report(db_path: str, since: float | None = None) -> str:
    if not os.path.exists(db_path):
        return "🪙 Агент новых токенов ещё не запускался (нет базы)."
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = db.execute("SELECT data FROM positions" + (" WHERE opened_at>=?" if since else ""),
                          (since,) if since else ()).fetchall()
        rejects = db.execute("SELECT chain, level, reason, n FROM rejects ORDER BY n DESC").fetchall()
        first = db.execute("SELECT MIN(opened_at) FROM positions").fetchone()[0]
    finally:
        db.close()
    pos = [Position(**json.loads(r[0])) for r in rows]
    days = (time.time() - first) / 86400 if first else 0
    lines = ["🪙 <b>Новые токены — виртуальные покупки</b>",
             f"Ставка в каждой покупке ${pos[0].stake:.0f} из USDT, все расходы учтены. "
             f"Идёт {days:.1f} дн." if pos else "Покупок ещё не было."]
    for rule, title in RULES.items():
        rp = [p for p in pos if p.rule == rule]
        if not rp:
            continue
        s = summarize(rp)
        lines.append(f"\n<b>{title}</b>")
        lines.append(f"Покупок {s['n']} (открыто {s['open']}), вложено ${s['spent']:.0f}, итог {_money(s['pnl'])} "
                     f"({s['pct']:+.0f} %)")
        bad = [p for p in rp if suspect(p)]
        if bad:
            clean = summarize([p for p in rp if not suspect(p)])
            lines.append(f"⚠️ Под сомнением {len(bad)} шт. (до 28.12 пик считался по цене пустого пула: "
                         + ", ".join(f"{p.symbol} x{p.peak_mult:.0f}" for p in sorted(bad, key=lambda p: -p.peak_mult)[:3])
                         + f"). Без них итог {_money(clean['pnl'])} ({clean['pct']:+.0f} %)")
        lines.append(f"Доходили до x2: {s['x2']}, x10: {s['x10']}, x100: {s['x100']}, x1000: {s['x1000']}. "
                     f"В ноль: {s['zero']}, вынули ликвидность: {s['rug']}")
        per_chain = []
        for c, cname in CHAINS.items():
            cp = [p for p in rp if p.chain == c]
            if cp:
                cs = summarize(cp)
                per_chain.append(f"{cname} {cs['n']} шт. {cs['pct']:+.0f} %")
        if per_chain:
            lines.append(" · ".join(per_chain))
        b = max((p for p in rp if not suspect(p)), key=lambda p: p.pnl(), default=None)
        if b and b.pnl() > 0:
            lines.append(f"Лучшая: {b.symbol} ({CHAINS.get(b.chain, b.chain)}) пик x{b.peak_mult:.1f}, {_money(b.pnl())}")
    if rejects:
        lines.append("\n<b>Защита: почему токены отсеяны</b>")
        for level, title in (("fast", "быстрая"), ("dev", "создатель"), ("full", "полная")):
            rr = [(r, n) for c, lv, r, n in rejects if lv == level]
            if not rr:
                continue
            total = sum(n for _, n in rr)
            agg: dict[str, int] = {}
            for r, n in rr:
                agg[r] = agg.get(r, 0) + n
            passed = agg.pop("прошёл", 0)
            top = sorted(agg.items(), key=lambda x: -x[1])[:5]
            lines.append(f"{title.capitalize()}: проверено {total}, прошли {passed} ({100 * passed / total:.0f} %). "
                         + "; ".join(f"{_spaced(r)} — {n}" for r, n in top))
    return "\n".join(lines)
