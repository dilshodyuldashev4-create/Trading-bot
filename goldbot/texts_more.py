"""Тексты новых функций (ru/en/uz; остальные языки берут их из своего языка-запаски — ru или en):
тарифы на несколько месяцев, деньги партнёрам, проверка и пауза счетов, отзывы."""
from __future__ import annotations

MORE: dict[str, dict[str, str]] = {
    "ru": {
        # оплата сразу за несколько месяцев
        "usdt_plans_head": "\n\n📅 <b>Выберите срок</b> (чем дольше, тем дешевле месяц):",
        "usdt_plan_line1": "\n• {months} мес. — <b>{price} USDT</b>",
        "usdt_plan_line": "\n• {months} мес. — <b>{price} USDT</b> (−{pct} %, {per} USDT в месяц)",
        "usdt_plan_btn1": "💳 {months} мес. · {price} USDT",
        "usdt_plan_btn": "💳 {months} мес. · {price} USDT (−{pct} %)",
    },
    "en": {
        "usdt_plans_head": "\n\n📅 <b>Choose a period</b> (the longer, the cheaper each month):",
        "usdt_plan_line1": "\n• {months} mo. — <b>{price} USDT</b>",
        "usdt_plan_line": "\n• {months} mo. — <b>{price} USDT</b> (−{pct}%, {per} USDT a month)",
        "usdt_plan_btn1": "💳 {months} mo. · {price} USDT",
        "usdt_plan_btn": "💳 {months} mo. · {price} USDT (−{pct}%)",
    },
    "uz": {
        "usdt_plans_head": "\n\n📅 <b>Muddatni tanlang</b> (qancha uzoq boʻlsa, oyi shuncha arzon):",
        "usdt_plan_line1": "\n• {months} oy — <b>{price} USDT</b>",
        "usdt_plan_line": "\n• {months} oy — <b>{price} USDT</b> (−{pct} %, oyiga {per} USDT)",
        "usdt_plan_btn1": "💳 {months} oy · {price} USDT",
        "usdt_plan_btn": "💳 {months} oy · {price} USDT (−{pct} %)",
    },
}
