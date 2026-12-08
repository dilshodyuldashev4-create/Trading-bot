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
        # проверка счетов и пауза при просадке
        "at_w_broker": ("❌ <b>Брокер не пускает бота на этот счёт.</b> Обычно это значит, что сменился пароль "
                        "или демо-счёт истёк. Пока это так, сделки по сигналам здесь не откроются.\n\n"
                        "Что сделать: проверьте вход в MT5 с этим логином и паролем. Пароль менялся — отключите счёт "
                        "в «🤖 Автоторговля» и подключите заново с новым паролем."),
        "at_w_undeployed": ("❌ <b>Счёт выключен в сервисе подключения.</b> Сделки здесь не откроются. "
                            "Нажмите «🤖 Автоторговля» → «▶️ Включить» или подключите счёт заново."),
        "at_w_gone": ("❌ <b>Подключение этого счёта удалено.</b> Сделки здесь не откроются. Отключите его в "
                      "«🤖 Автоторговля» и подключите заново."),
        "at_w_trade_off": ("⛔️ <b>Брокер запретил торговлю на этом счёте</b> (или подключён инвесторский пароль). "
                           "Сделки здесь не откроются. Проверьте счёт у брокера или подключите его с основным паролем."),
        "at_w_margin": ("⚠️ <b>На счёте почти не осталось свободных денег под новые сделки</b> (свободная маржа меньше "
                        "10 % средств). Новые сделки могут не открыться. Пополните счёт или уменьшите риск."),
        "at_w_ok": "✅ Со счётом снова всё в порядке, бот торгует по сигналам.",
        "at_dd_pause": ("⏸ <b>Автоторговля на паузе</b>\n\nСредства счёта опустились на <b>{dd} %</b> ниже максимума "
                        "({peak} → {equity}). Бот остановил новые сделки, чтобы вы сами решили, что дальше. "
                        "Открытые сделки остаются со своими стопами.\n\nЕсли вы сами вывели деньги со счёта, "
                        "просто нажмите «Продолжить»."),
        "at_btn_dd_resume": "▶️ Продолжить торговлю",
        "at_btn_dd_keep": "⏸ Оставить на паузе",
        "at_dd_resumed": "▶️ Автоторговля снова включена. Максимум счёта теперь считается от нынешних средств.",
        "at_dd_kept": "⏸ Хорошо, счёт на паузе. Включить снова: «🤖 Автоторговля» → «▶️ Включить».",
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
        "at_w_broker": ("❌ <b>The broker does not let the bot into this account.</b> Usually the password changed "
                        "or the demo account expired. Until it is fixed, signal trades will not open here.\n\n"
                        "What to do: check MT5 login with this login and password. If the password changed, disconnect "
                        "the account in «🤖 Auto trading» and connect it again with the new password."),
        "at_w_undeployed": ("❌ <b>The account is turned off in the connection service.</b> Trades will not open here. "
                            "Tap «🤖 Auto trading» → «▶️ Resume» or connect the account again."),
        "at_w_gone": ("❌ <b>This account's connection was deleted.</b> Trades will not open here. Disconnect it in "
                      "«🤖 Auto trading» and connect it again."),
        "at_w_trade_off": ("⛔️ <b>The broker disabled trading on this account</b> (or an investor password is connected). "
                           "Trades will not open here. Check the account with the broker or connect it with the main password."),
        "at_w_margin": ("⚠️ <b>Almost no free money left for new trades</b> (free margin below 10% of equity). "
                        "New trades may not open. Top up the account or lower the risk."),
        "at_w_ok": "✅ The account is fine again, the bot trades the signals.",
        "at_dd_pause": ("⏸ <b>Auto trading paused</b>\n\nThe account equity fell <b>{dd}%</b> below its peak "
                        "({peak} → {equity}). The bot stopped new trades so you can decide what to do next. "
                        "Open trades keep their stops.\n\nIf you withdrew money yourself, just tap «Continue»."),
        "at_btn_dd_resume": "▶️ Continue trading",
        "at_btn_dd_keep": "⏸ Keep paused",
        "at_dd_resumed": "▶️ Auto trading is on again. The account peak now counts from the current equity.",
        "at_dd_kept": "⏸ OK, the account stays paused. To turn it back on: «🤖 Auto trading» → «▶️ Resume».",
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
        "at_w_broker": ("❌ <b>Broker botni bu hisobga kiritmayapti.</b> Odatda parol oʻzgargan yoki demo-hisob "
                        "muddati tugagan boʻladi. Shu holatda bu yerda signal boʻyicha bitimlar ochilmaydi.\n\n"
                        "Nima qilish kerak: MT5 ga shu login va parol bilan kirib koʻring. Parol oʻzgargan boʻlsa, hisobni "
                        "«🤖 Avtosavdo» da uzing va yangi parol bilan qayta ulang."),
        "at_w_undeployed": ("❌ <b>Hisob ulash xizmatida oʻchirilgan.</b> Bu yerda bitimlar ochilmaydi. "
                            "«🤖 Avtosavdo» → «▶️ Yoqish» ni bosing yoki hisobni qayta ulang."),
        "at_w_gone": ("❌ <b>Bu hisobning ulanishi oʻchirilgan.</b> Bu yerda bitimlar ochilmaydi. Uni «🤖 Avtosavdo» da "
                      "uzing va qayta ulang."),
        "at_w_trade_off": ("⛔️ <b>Broker bu hisobda savdoni taqiqlagan</b> (yoki investor paroli ulangan). "
                           "Bitimlar ochilmaydi. Hisobni brokerda tekshiring yoki asosiy parol bilan ulang."),
        "at_w_margin": ("⚠️ <b>Hisobda yangi bitimlar uchun boʻsh pul deyarli qolmadi</b> (boʻsh marja vositalarning "
                        "10 % dan kam). Yangi bitimlar ochilmasligi mumkin. Hisobni toʻldiring yoki riskni kamaytiring."),
        "at_w_ok": "✅ Hisob yana joyida, bot signallar boʻyicha savdo qilmoqda.",
        "at_dd_pause": ("⏸ <b>Avtosavdo pauzada</b>\n\nHisob vositalari maksimumdan <b>{dd} %</b> pastga tushdi "
                        "({peak} → {equity}). Keyin nima qilishni oʻzingiz hal qilishingiz uchun bot yangi bitimlarni "
                        "toʻxtatdi. Ochiq bitimlar oʻz stoplari bilan qoladi.\n\nPulni oʻzingiz yechib olgan "
                        "boʻlsangiz, «Davom ettirish» ni bosing."),
        "at_btn_dd_resume": "▶️ Savdoni davom ettirish",
        "at_btn_dd_keep": "⏸ Pauzada qoldirish",
        "at_dd_resumed": "▶️ Avtosavdo yana yoqildi. Hisob maksimumi endi hozirgi vositalardan hisoblanadi.",
        "at_dd_kept": "⏸ Yaxshi, hisob pauzada. Qayta yoqish: «🤖 Avtosavdo» → «▶️ Yoqish».",
    },
}
