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
        # деньги партнёрам
        "refm_info": ("\n\n💸 <b>Деньги за друзей</b>: {pct} % с каждой оплаты автоторговли ваших друзей — вам в USDT.\n"
                      "Начислено: {earned} USDT · выплачено: {paid} USDT · <b>можно вывести: {balance} USDT</b> "
                      "(от {min} USDT)."),
        "refm_got": ("💸 <b>Ваш друг оплатил автоторговлю</b> — вам +{amount} USDT ({pct} % от оплаты).\n"
                     "Баланс: <b>{balance} USDT</b>."),
        "refm_can_withdraw": "\nНажмите кнопку ниже, чтобы вывести деньги в кошелёк @xRocket.",
        "refm_min": "\nВывести можно от {min} USDT.",
        "refm_btn": "💸 Вывести {amount} USDT",
        "refm_requested": ("✅ Заявка на выплату <b>{amount} USDT</b> отправлена. Деньги придут в кошелёк @xRocket "
                           "в Telegram, обычно в течение суток. Бот сообщит, когда выплата пройдёт."),
        "refm_pending": "⏳ Предыдущая заявка на выплату ещё в работе. Бот сообщит, когда она пройдёт.",
        "refm_paid_xr": "✅ <b>Выплата {amount} USDT отправлена</b> в ваш кошелёк @xRocket. Спасибо, что приглашаете друзей!",
        "refm_paid": "✅ <b>Выплата {amount} USDT отправлена.</b> Спасибо, что приглашаете друзей!",
        "refm_rejected": "❌ Заявка на выплату {amount} USDT отклонена, сумма вернулась на ваш баланс. Вопросы — администратору.",
    },
    "en": {
        "usdt_plans_head": "\n\n📅 <b>Choose a period</b> (the longer, the cheaper each month):",
        "usdt_plan_line1": "\n• {months} mo. — <b>{price} USDT</b>",
        "usdt_plan_line": "\n• {months} mo. — <b>{price} USDT</b> (−{pct}%, {per} USDT a month)",
        "usdt_plan_btn1": "💳 {months} mo. · {price} USDT",
        "usdt_plan_btn": "💳 {months} mo. · {price} USDT (−{pct}%)",
        "refm_info": ("\n\n💸 <b>Money for friends</b>: {pct}% of every auto trading payment of your friends goes to you in USDT.\n"
                      "Earned: {earned} USDT · paid: {paid} USDT · <b>available: {balance} USDT</b> (from {min} USDT)."),
        "refm_got": ("💸 <b>Your friend paid for auto trading</b> — +{amount} USDT for you ({pct}% of the payment).\n"
                     "Balance: <b>{balance} USDT</b>."),
        "refm_can_withdraw": "\nTap the button below to withdraw to your @xRocket wallet.",
        "refm_min": "\nYou can withdraw from {min} USDT.",
        "refm_btn": "💸 Withdraw {amount} USDT",
        "refm_requested": ("✅ Payout request for <b>{amount} USDT</b> sent. The money will arrive in your @xRocket wallet "
                           "in Telegram, usually within a day. The bot will tell you when it is paid."),
        "refm_pending": "⏳ Your previous payout request is still in progress. The bot will tell you when it is paid.",
        "refm_paid_xr": "✅ <b>{amount} USDT sent</b> to your @xRocket wallet. Thank you for inviting friends!",
        "refm_paid": "✅ <b>{amount} USDT paid.</b> Thank you for inviting friends!",
        "refm_rejected": "❌ The payout request for {amount} USDT was declined, the amount is back on your balance. Questions — ask the admin.",
    },
    "uz": {
        "usdt_plans_head": "\n\n📅 <b>Muddatni tanlang</b> (qancha uzoq boʻlsa, oyi shuncha arzon):",
        "usdt_plan_line1": "\n• {months} oy — <b>{price} USDT</b>",
        "usdt_plan_line": "\n• {months} oy — <b>{price} USDT</b> (−{pct} %, oyiga {per} USDT)",
        "usdt_plan_btn1": "💳 {months} oy · {price} USDT",
        "usdt_plan_btn": "💳 {months} oy · {price} USDT (−{pct} %)",
        "refm_info": ("\n\n💸 <b>Doʻstlar uchun pul</b>: doʻstlaringizning har bir avtosavdo toʻlovidan {pct} % — sizga USDT da.\n"
                      "Hisoblandi: {earned} USDT · toʻlandi: {paid} USDT · <b>yechish mumkin: {balance} USDT</b> "
                      "({min} USDT dan)."),
        "refm_got": ("💸 <b>Doʻstingiz avtosavdo uchun toʻladi</b> — sizga +{amount} USDT (toʻlovning {pct} %).\n"
                     "Balans: <b>{balance} USDT</b>."),
        "refm_can_withdraw": "\nPulni @xRocket hamyoniga yechish uchun quyidagi tugmani bosing.",
        "refm_min": "\nYechish {min} USDT dan mumkin.",
        "refm_btn": "💸 {amount} USDT yechish",
        "refm_requested": ("✅ <b>{amount} USDT</b> toʻlov soʻrovi yuborildi. Pul Telegramdagi @xRocket hamyoningizga, "
                           "odatda bir kun ichida keladi. Toʻlov oʻtganda bot xabar beradi."),
        "refm_pending": "⏳ Oldingi toʻlov soʻrovi hali bajarilmoqda. Toʻlov oʻtganda bot xabar beradi.",
        "refm_paid_xr": "✅ <b>{amount} USDT</b> @xRocket hamyoningizga yuborildi. Doʻstlarni taklif qilganingiz uchun rahmat!",
        "refm_paid": "✅ <b>{amount} USDT toʻlandi.</b> Doʻstlarni taklif qilganingiz uchun rahmat!",
        "refm_rejected": "❌ {amount} USDT toʻlov soʻrovi rad etildi, summa balansingizga qaytdi. Savollar — administratorga.",
    },
}
