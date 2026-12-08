"""Метки рекламы в ссылках t.me/<бот>?start=<метка> и воронка для админа (/ads).

Воронка: пришёл (/start) → выбрал язык → подключил счёт → открыл оплату → оплатил.
Метка — любой параметр /start, кроме ref_<id> (приглашение друга, считается отдельно как «ref»).
"""
from __future__ import annotations

import html
import re

# Telegram пропускает в параметре /start только A-Z a-z 0-9 _ - и не длиннее 64 символов
SOURCE_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
RESERVED = ("ref_",)          # ref_<id> — приглашение друга, не реклама
NAMES = {"": "без метки (нашли бота сами)", "ref": "по приглашению друга"}

# напоминания застрявшим: (шаг, через сколько часов после события, не позже скольких часов)
REMIND_CONNECT = (("rem_connect1", 24, 7 * 24), ("rem_connect2", 72, 10 * 24))
REMIND_PAY = (("rem_pay1", 2, 7 * 24), ("rem_pay2", 24, 10 * 24))
REMIND_GAP_H = 20             # между первым и вторым напоминанием не меньше


def parse_source(arg: str | None) -> str | None:
    """Метка из параметра /start или None (пусто, приглашение друга, недопустимые символы)."""
    arg = (arg or "").strip()
    if not arg or arg.startswith(RESERVED) or not SOURCE_RE.match(arg):
        return None
    return arg


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "—"


def money(usdt_cents: int, stars: int) -> str:
    parts = []
    if usdt_cents:
        parts.append(f"{usdt_cents / 100:g} USDT")
    if stars:
        parts.append(f"{stars} ⭐")
    return " + ".join(parts) or "0"


def row_text(r: dict) -> str:
    s = r["started"]
    return (f"👆 старт {s} → 🌐 язык {r['lang']} → 🔗 счёт {r['connected']} ({pct(r['connected'], s)})"
            f" → 💳 оплата {r['pay_open']} → ✅ оплатили {r['paid']} ({pct(r['paid'], s)})"
            f"\n💰 {money(r['usdt'], r['stars'])}")


def report(rows: list[dict], links: dict[str, str], period: str) -> str:
    """Текст отчёта: сначала вся воронка, потом по каждой метке. links — метка → ссылка (созданные /ads new)."""
    zero = {"started": 0, "lang": 0, "connected": 0, "pay_open": 0, "paid": 0, "usdt": 0, "stars": 0}
    by = {r["src"]: r for r in rows}
    total = {k: sum(r[k] for r in rows) for k in zero}
    out = [f"📣 <b>Реклама и воронка</b> ({period})", "", "<b>Все вместе</b>", row_text(total)]
    ads = [s for s in by if s not in NAMES] + [s for s in links if s not in by]
    ads.sort(key=lambda s: (-(by.get(s, zero)["paid"]), -(by.get(s, zero)["started"]), s))
    for s in ads:
        out += ["", f"🏷 <b>{html.escape(s)}</b>" + (f"\n{links[s]}" if s in links else ""),
                row_text(by.get(s, zero))]
    for s in ("", "ref"):
        if s in by:
            out += ["", f"<b>{NAMES[s]}</b>", row_text(by[s])]
    if not ads:
        out += ["", "Рекламных ссылок пока нет. Создайте: <code>/ads new tgads1</code>"]
    return "\n".join(out)
