"""Тексты бота: русский, английский, узбекский (латиница) здесь, остальные языки — в goldbot/locales/<код>.py.

В файле языка переведено всё, что видит обычный подписчик; чего там нет (длинные тексты автоторговли,
проп-счетов и оплаты) — берётся из языка FALLBACK этого файла (ru или en)."""
from __future__ import annotations

from importlib import import_module

DEFAULT = "ru"
BASE_LANGS = ("en", "ru", "uz")
# порядок = порядок кнопок выбора языка
EXTRA_LANGS = ("tr", "kk", "ky", "tg", "az", "tk", "ar", "fa", "ur", "hi", "es", "pt", "fr", "de", "id", "vi")
LOCALES = {code: import_module(f".locales.{code}", __package__) for code in EXTRA_LANGS}
LANGS = BASE_LANGS + EXTRA_LANGS
CHOOSE = "\n".join(["🌐 Выберите язык", "🌐 Choose your language", "🌐 Tilni tanlang"]
                   + [f"🌐 {m.CHOOSE}" for m in LOCALES.values()])

TEXTS: dict[str, dict[str, str]] = {
    # ── русский ──────────────────────────────────────────────────────────────
    "ru": {
        "lang_name": "🇷🇺 Русский",
        "lang_set": "✅ Язык: Русский",
        "btn_signal": "📊 Сигнал",
        "btn_fund": "📰 Новости",
        "btn_cal": "🗓 Календарь",
        "btn_sub": "💎 Подписка",
        "btn_profile": "👤 Профиль",
        "btn_app": "📱 Открыть приложение",
        "btn_app_menu": "Mini app 📱",
        "btn_lessons": "🎓 Уроки",
        "app_text": ("📱 <b>Приложение XAUUSD Gold</b>\n\nСтатистика с графиком, проп-панель, настройки и оплата — в одном окне. "
                     "Кнопки в чате работают как раньше, пользуйтесь тем, что удобнее 👇"),
        "app_off": "📱 Приложение скоро будет доступно.",
        "btn_lang": "🌐 Сменить язык",
        "btn_stats": "📈 Статистика",
        "market_open": ("🟢 <b>Рынок золота открыт</b>\n\n"
                        "Как только появится новый сетап, бот сразу пришлёт вам сигнал. Удачной торговли!"),
        "market_closed": "🔴 <b>Рынок золота закрыт</b> на ежедневный перерыв.\nОткроется {when}.",
        "market_closed_week": ("🔴 <b>Рынок золота закрыт на выходные</b>\n\n"
                               "Откроется {when}. Отдыхайте, новые сигналы будут на следующей неделе."),
        "btn_accept": "✅ Принять сигнал",
        "btn_decline": "❌ Отклонить",
        "accepted": "✅ Спасибо, что приняли наш сигнал #{id}! Мы сообщим вам о результате, когда сделка закроется.",
        "declined": "❌ Вы отклонили сигнал #{id}. Когда будет новый сигнал, мы вам сообщим. Спасибо!",
        "sig_already_closed": "Этот сигнал уже закрыт",
        "stats_head": ("📈 <b>Статистика сигналов</b>\n\n"
                       "Всего: {total} · ✅ TP: {tp} · ❌ SL: {sl} · ⏳ в работе: {open}\n"
                       "🎯 Винрейт: <b>{wr}</b>\n💰 Итог: <b>{pips} пипсов</b>\n\n"
                       "<b>Последние сигналы:</b>"),
        "stats_row": ("\n\n<b>#{id}</b> {when} {side}\n"
                      "📍 Вход {entry} · 🛑 SL {sl} · 🎯 TP {tp}\n{result}"),
        "stats_tp": "✅ Take Profit: выход {exit}, <b>+{pips} пипсов</b>",
        "stats_sl": "❌ Stop Loss: выход {exit}, −{pips} пипсов",
        "stats_open": "⏳ В работе",
        "stats_empty": "📈 Сигналов пока не было.",
        "stats_choose": "📈 За какой период показать статистику?",
        "btn_stats_week": "📅 Недельная",
        "btn_stats_month": "🗓 Месячная",
        "btn_stats_all": "📊 Общая",
        "stats_title_week": "Статистика за 7 дней",
        "stats_title_month": "Статистика за 30 дней",
        "stats_title_all": "Статистика за всё время",
        "stats_period_empty": "📈 {title}: сигналов не было.",
        "hello": ("👋 Привет, {name}!\n\n"
                  "Я бот сигналов по <b>золоту (XAUUSD)</b>.\n"
                  "• 📊 <b>Сигнал</b> — анализ рынка и ожидаемый сетап; подтверждённые сигналы приходят сами\n"
                  "• 📰 <b>Новости</b> — коротко, как новости влияют на золото и доллар\n"
                  "• 🗓 <b>Календарь</b> — CPI, NFP, FOMC: время и влияние\n\n"),
        "trader": "трейдер",
        "free_new": "✅ <b>Сигналы бесплатные</b> и будут приходить автоматически.",
        "st_free": "✅ Сигналы бесплатные и приходят автоматически",
        "sub_free": "✅ <b>Сигналы теперь бесплатные</b> для всех — подписка не нужна, они приходят автоматически.\nПлатная только 🤖 Автоторговля.",
        "st_start": "Нажмите /start",
        "inv_label": "{days} дней",
        "analyzing": "🔎 Анализирую рынок…",
        "quotes_fail": "Не удалось получить котировки, попробуйте через минуту.",
        "price_now": "\n\n💰 Цена сейчас: <b>{price}</b>",
        "open_signal": "\n\n📌 Открытый сигнал #{id}: {side} от {entry}, SL {sl}, TP {tp}",
        "analysis_head": "📊 <b>Анализ XAUUSD</b>",
        "news_wait": "⏳ Собираю свежие новости…",
        "news_fail": "Не удалось загрузить новости, попробуйте позже.",
        "profile": "🆔 {id}\n{status}\n🌐 Язык: {language}",
        "ask_capital": ("💰 <b>Какой у вас капитал (депозит) для торговли?</b>\n\n"
                        "Выберите кнопку или напишите сумму в долларах, например <code>150</code>. "
                        "По капиталу бот будет показывать в каждом сигнале ваш объём сделки (лот)."),
        "btn_skip": "Пропустить",
        "btn_capital": "💰 Изменить капитал",
        "cap_set": "✅ Капитал: <b>${cap}</b>\n📦 Ваш лот в сигналах: <b>{lot}</b>",
        "cap_skipped": "Хорошо. Капитал можно указать позже: 👤 Профиль или /capital",
        "cap_bad": "Напишите сумму числом, например <code>150</code>",
        "profile_cap": "\n💰 Капитал: ${cap} · лот {lot}",
        "profile_nocap": "\n💰 Капитал не указан (/capital)",
        "sig_lot": ("\n\n📦 <b>Ваш лот: {lot}</b> (капитал ${cap})\n"
                    "🛑 Если стоп: −${loss} ({loss_pct}%) · 🎯 Если тейк: +${profit}"),
        "sig_lot_warn": "\n⚠️ Капитал маленький: даже минимальный лот 0.01 — это риск {loss_pct}%, больше {pct}%.",
        "sig_nocap": "\n\n💰 Укажите свой капитал, и бот покажет ваш лот: /capital",
        "sig_rules": ("\n\n❗️ <b>Работайте строго так, как рекомендует бот</b>: этот лот, этот стоп и этот тейк. "
                      "Бывает 2–3 стопа подряд, это нормально. После {n} стопов подряд за день бот закрывает торговый день."),
        "day_closed": ("🛑 <b>Торговый день закрыт</b>\n\n"
                       "Мы взяли {n} стопа подряд. Сегодня больше не торгуем, чтобы сберечь депозит. Продолжим завтра 💪"),
        "day_closed_cap": "\n\n💰 Ваш капитал сейчас: <b>${cap}</b>",
        "late_hint_buy": "\n⏱ Цена уже выше <b>{limit}</b>? Вы опоздали, не входите.",
        "late_hint_sell": "\n⏱ Цена уже ниже <b>{limit}</b>? Вы опоздали, не входите.",
        "late": ("⚠️ <b>Сигнал #{id} {side}: вход уже неактуален</b>\n\n"
                 "Цена ушла от входа {entry} на {pips} пипсов и сейчас {price}.\n"
                 "Если вы ещё не открыли сделку, <b>не входите</b>: вы опоздали, риск стал больше, а прибыль меньше.\n"
                 "Кто уже в сделке, держите по плану: стоп и тейк те же."),
        "close_balance": ("\n\n💼 Ваш лот {lot}: <b>{pnl}</b>\n💰 Ваш баланс теперь: <b>${bal}</b>\n"
                          "<i>Если вы не открывали эту сделку, обновите капитал: /capital</i>"),
        "cancelled": "Отменено",
        'at_price': '💳 Стоимость автоторговли: <b>${usd} в месяц</b> (≈ {month_stars} ⭐).',
        'at_price_part': '\nОплата в Telegram Stars частями: <b>{stars} ⭐</b> (≈ ${usd}) за {days} дней.',
        'at_pay': '🤖 <b>Автоторговля платная</b> (сигналы при этом бесплатные).\nПосле оплаты бот сразу предложит подключить ваш счёт.',
        'inv_auto_title': 'Автоторговля XAUUSD — {days} дней',
        'inv_auto_desc': 'Бот сам открывает и закрывает сделки по сигналам на вашем счёте MetaTrader, со SL и TP.',
        'at_paid_ok': '✅ Автоторговля оплачена до <b>{until}</b>.',
        'at_until': '\n💳 Оплачено до {until}',
        'at_until_admin': '\n💳 Админ: без оплаты',
        'btn_extend': '💳 Продлить автоторговлю',
        'at_expiring': '⏰ Оплата автоторговли заканчивается <b>{until}</b>. После этого бот перестанет торговать и отключит ваш счёт. Чтобы продлить, оплатите ниже.',
        'at_expired': '⛔️ Оплата автоторговли закончилась, бот отключил ваш счёт и больше не торгует на нём. Подключить снова: 🤖 Автоторговля.',
        'btn_auto': '🤖 Автоторговля',
        'at_ask': '🤖 <b>Подключить бота к вашему торговому счёту?</b>\n\nБот сам будет открывать сделки по сигналам на вашем счёте MetaTrader 4/5, сразу ставить Stop Loss и Take Profit и закрывать сделки. Вам нужно только выбрать брокера и отправить логин и пароль.',
        'btn_yes_connect': '✅ Да, подключить',
        'btn_no_thanks': 'Нет, спасибо',
        'at_risks': '⚠️ <b>Перед подключением</b>\n\n• Торговля золотом рискованна: бывают стопы подряд, депозит может уменьшиться.\n• Бот торгует по своим сигналам автоматически, решения и риск остаются вашими.\n• Пароль передаётся в защищённый сервис MetaApi и в базе бота не хранится. Отключить счёт и удалить пароль можно в любой момент.\n• Риск на одну сделку: {risk}% от средств, не больше {max_lot} лота.{demo}',
        'at_demo_note': '\n\n🧪 Сейчас подключаются только <b>демо-счета</b>.',
        'at_real_note': '\n\n💼 Подключаются <b>реальные счета</b> и проп-счета <b>FundedNext</b>. Демо-счета не подключаются.',
        'at_err_demo': '❌ Демо-счета не подключаются. Подключите <b>реальный счёт</b> или проп-счёт <b>FundedNext</b>: 🤖 Автоторговля.',
        'at_err_readonly': '❌ Это инвесторский пароль (только просмотр): по нему бот не может открывать сделки. Введите <b>основной (торговый) пароль</b> счёта: 🤖 Автоторговля.',
        'btn_agree': '✅ Согласен, продолжить',
        'btn_cancel': 'Отмена',
        'at_platform': 'Какая у вас платформа?',
        'at_broker': '🏦 Выберите вашего брокера:',
        'btn_other_broker': '🔎 Другой брокер',
        'at_broker_name': 'Напишите название брокера латиницей, например <code>Exness</code>',
        'at_searching': '🔎 Ищу серверы «{q}»…',
        'at_servers': '🖥 Выберите сервер вашего счёта.\n\nОн указан в письме от брокера и в MetaTrader: в приложении на телефоне → Настройки → название счёта.',
        'at_no_servers': 'Не нашёл серверы для «{q}». Напишите название брокера по-другому или сразу имя сервера, например <code>Exness-MT5Real7</code>.',
        'btn_server_manual': '✍️ Ввести сервер вручную',
        'at_server_manual': 'Напишите имя сервера точно как в MetaTrader, например <code>Exness-MT5Real7</code>',
        'at_login': '🖥 Сервер: <b>{server}</b>\n\nОтправьте <b>номер счёта</b> (логин), только цифры.',
        'at_login_bad': 'Логин — это номер счёта, только цифры. Попробуйте ещё раз.',
        'at_password_admin': '🔑 Теперь отправьте пароль счёта.\n• <b>Инвесторский</b> — счёт только для цен и свечей: бот никогда не торгует по нему, пополнять не нужно.\n• <b>Основной (трейдера)</b> — бот будет и торговать по сигналам.\nСообщение с паролем я сразу удалю из чата.',
        'at_progress_setup': '⏳ MetaApi настраивает сервер брокера <b>{server}</b> (первое подключение к этому брокеру). Это может занять до 10 минут, я жду сам — ничего отправлять не нужно.',
        'at_progress_broker': '⏳ Счёт создан, терминал входит к брокеру. Ещё пара минут…',
        'at_err_setup': '⏳ MetaApi всё ещё настраивает сервер <b>{server}</b>. Настройка продолжается без вас — подключите счёт ещё раз минут через 10–15: 🤖 Автоторговля.',
        'at_err_billing': '❌ MetaApi отказал: на балансе MetaApi нет денег. Пополните баланс в app.metaapi.cloud (Billing) и подключите счёт снова: 🤖 Автоторговля.',
        'at_password': '🔑 Теперь отправьте <b>пароль трейдера</b> (основной, не инвесторский).\nСообщение с паролем я сразу удалю из чата.',
        'at_connecting': '⏳ Подключаю счёт <b>{login}</b> ({server}). Обычно это 1–3 минуты, у нового для сервиса брокера — до 10.',
        'at_price_only': '✅ <b>Счёт подключён для цен</b>\n\n🏦 {broker}\n🔢 {login} · {server}\n💰 Баланс: {balance}\n📈 Инструмент: {symbol}\n\nБот берёт с этого счёта цены и свечи для анализа и <b>не открывает по нему сделок</b> (инвесторский пароль, только чтение). Пополнять его не нужно.',
        'at_connected': '✅ <b>Счёт подключён!</b>\n\n🏦 {broker}\n🔢 {login} · {server}\n💰 Баланс: {balance}\n📈 Инструмент: {symbol}\n\nТеперь бот сам открывает сделки по сигналам, ставит Stop Loss и Take Profit и закрывает их. Риск на сделку: {risk}%. Управление: 🤖 Автоторговля.',
        'at_err_auth': '❌ Брокер не пускает этот счёт: неверный логин, пароль или сервер. Проверьте вход в MT5 с теми же данными (сервер — точно как в MT5) и попробуйте снова: 🤖 Автоторговля.',
        'at_err_server': '❌ Сервер «{server}» не найден. Выберите сервер из списка или проверьте название: 🤖 Автоторговля.',
        'at_err_real': '❌ Пока можно подключить только <b>демо-счёт</b>. Откройте демо-счёт у брокера и подключите его: 🤖 Автоторговля.',
        'at_err_gold': '❌ На этом счёте нет золота (XAUUSD). Подключите другой счёт.',
        'at_err_noterm': '❌ MetaApi не запустил терминал за 10 минут (состояние: <code>{detail}</code>). Логин и пароль тут ни при чём: до брокера дело не дошло. Проверьте на app.metaapi.cloud в разделе Billing, что баланс положительный и нет долга. Если всё оплачено — напишите в поддержку MetaApi (чат на сайте) и попробуйте снова: 🤖 Автоторговля.',
        'at_err_timeout': '❌ Терминал MetaApi не вошёл к брокеру за 10 минут (состояние: <code>{detail}</code>). Проверьте в MT5, что вход с этим логином, паролем и сервером проходит, и попробуйте ещё раз.',
        'at_err_other': '❌ Не удалось подключить счёт ({error}). Попробуйте позже.',
        'at_unavailable': '🤖 Автоторговля пока недоступна.',
        'at_busy': '⏳ Счёт ещё подключается, подождите пару минут.',
        'at_none': '🤖 <b>Автоторговля</b>\n\nБот может сам открывать и закрывать сделки по сигналам на вашем счёте MetaTrader 4/5, со Stop Loss и Take Profit. Нужно только выбрать брокера и отправить логин и пароль.',
        'at_status': '🤖 <b>Автоторговля</b>\n\n🏦 {broker}\n🔢 {login} · {server} {kind}\n💰 Баланс: {balance}\n⚙️ Статус: {state}\n📦 Риск на сделку: {risk}%, максимум {max_lot} лота',
        'at_kind_demo': '(демо)',
        'at_kind_real': '(реальный)',
        'at_on': '✅ включена',
        'at_paused': '⏸ на паузе',
        'at_global_off': '⛔️ временно остановлена админом',
        'btn_connect': '🔗 Автоподключение: реальный счёт',
        'btn_pause': '⏸ Пауза',
        'btn_resume': '▶️ Включить',
        'btn_disconnect': '🗑 Отключить счёт',
        'at_paused_ok': '⏸ Автоторговля на паузе. Новые сделки не открываются, уже открытые закроются по сигналу.',
        'at_resumed_ok': '▶️ Автоторговля включена.',
        'at_disconnected': '🗑 Счёт отключён, пароль удалён из сервиса. Подключить снова: 🤖 Автоторговля.',
        'at_declined_ok': 'Хорошо. Подключить автоторговлю можно в любое время: 🤖 Автоторговля.',
        'at_opened': '🤖 <b>Сделка открыта на вашем счёте</b> (сигнал #{id})\n{side} {symbol} · {lot} лота по {price}\n🛑 SL {sl} · 🎯 TP {tp}',
        'at_open_fail': '🤖 ⚠️ Не удалось открыть сделку по сигналу #{id} на вашем счёте: {error}',
        'at_closed': '🤖 Сделка по сигналу #{id} закрыта на вашем счёте{profit}',
        'at_closed_profit': ': <b>{pnl} {currency}</b>',
        'at_e_money': 'недостаточно средств',
        'at_e_market': 'рынок у брокера закрыт',
        'at_e_conn': 'нет связи со счётом, проверьте пароль',
        "close_tp": "✅ <b>Сигнал #{id} {side} закрыт по Take Profit</b>\n💰 Результат: <b>+{pips} пипсов</b>",
        "close_sl": "❌ <b>Сигнал #{id} {side} закрыт по Stop Loss</b>\n📉 Результат: −{pips} пипсов",
        "close_body": ("📍 Вход: {entry}\n🏁 Выход: {exit}\n🛑 SL {sl} · 🎯 TP {tp}\n\n"
                       "📊 Статистика бота: {tp_n} TP / {sl_n} SL"),
        "winrate": " (винрейт {wr}%)",
        "news_close": ("⚠️ <b>Закройте сделку #{id} ({side} от {entry}) прямо сейчас</b>\n\n"
                       "Через {mins} мин выходит важная новость США: <b>{title}</b> (🔴 высокая важность). "
                       "В такие минуты золото может резко прыгнуть на $10–30 и выбить стоп.\n\n"
                       "💰 Цена сейчас {price}, результат сделки: <b>{pips} пипсов</b>. "
                       "Закройте её по рынку, не дожидаясь новости. Бот больше не ведёт эту сделку."),
        "stats_news": "⚠️ закрыт перед новостью {exit} ({pips} п.)",
        "mr_head": "🌅 <b>Утренний разбор XAUUSD — {date}</b>\n",
        "mr_price": "💰 Цена сейчас: <b>{price}</b> ({ch} пипсов с открытия сессии {open})",
        "mr_night": "🌙 За ночь (азиатская сессия): хай {hi}, лой {lo}, диапазон {rng} пипсов",
        "mr_prev": "📏 Прошлый день: хай {hi}, лой {lo}",
        "mr_swept_hi": "⚡️ Ночью сняли ликвидность над хаем прошлого дня",
        "mr_swept_lo": "⚡️ Ночью сняли ликвидность под лоем прошлого дня",
        "mr_news": "📰 Фон новостей для золота: {arrow} {strength}",
        "mr_tfs": "🕒 Тренд по таймфреймам (EMA50): {tfs}",
        "mr_up": "🧭 Основной сценарий: <b>рост</b>. Покупатели контролируют рынок, тренд вверх. Пока цена выше ночного лоя {lo}, приоритет у BUY; пробой {hi} откроет продолжение.",
        "mr_down": "🧭 Основной сценарий: <b>снижение</b>. Продавцы контролируют рынок, тренд вниз. Пока цена ниже ночного хая {hi}, приоритет у SELL; пробой {lo} откроет продолжение.",
        "mr_mixed": "🧭 Сценарий: <b>неопределённость</b>. Ночное движение против дневного тренда. Ждём выхода из диапазона {lo}–{hi}; бот даст сигнал, когда сетап подтвердится.",
        "mr_nodata": "🌅 Утренний разбор: пока нет данных за сессию.",
        "news_bg": "📰 Фон новостей и геополитики для золота: {arrow} {strength} — {rel}",
        "news_strong": "сильный", "news_moderate": "умеренный", "news_weak": "слабый",
        "news_with": "<b>в пользу сделки</b>", "news_against": "<b>против сделки, будьте осторожны</b>",
        "news_neutral": "нейтрально",
        "news_event": "⚡️ <b>Сигнал во время новости</b>: {title} в {time}. Возможны резкие движения, расширение спреда и проскальзывание — используйте лот поменьше.",
        "close_mfe": "📈 Максимум в плюсе был: <b>+{pips} пипсов</b> (до {price})",
        "close_mfe_none": "📈 В плюс сделка не выходила",
        "close_mae": "📉 Максимальная просадка была: <b>−{pips} пипсов</b> (до {price})",
        "close_mae_none": "📉 Просадки почти не было",
        "signal": ("<b>{side} XAUUSD</b>\n\n"
                   "📍 Вход: <b>{entry}</b>\n"
                   "🛑 Stop Loss: <b>{sl}</b> ({sl_pips} пипсов)\n"
                   "🎯 Take Profit: <b>{tp}</b> ({tp_pips} пипсов)\n"
                   "⚖️ Риск/прибыль 1:{rr}\n"
                   "💡 У брокера цена чуть другая: SL и TP отсчитайте от <b>своей</b> цены входа.\n\n"
                   "📊 {strategy} · 🕒 {when}\n\n"
                   "<i>{note}. Прошлые результаты не гарантируют будущих.</i>"),
        "strat_combo": "ICT Silver Bullet + пробой азиатского диапазона",
        "strat_fvg": "OB + FVG + BOS по тренду EMA200",
        "exp_daily_trend": "📈 Дневной тренд (EMA50): {trend}.",
        "strat_donchian": "Пробой канала Дончиана 20 по тренду EMA200 (M15)",
        "note_donchian": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 1738 сделок, в плюсе 51%, +21R (R — риск сделки)",
        "exp_donchian": "Сигнал появится на M15, когда свеча закроется выше максимума (BUY) или ниже минимума (SELL) последних 20 свечей по тренду EMA200.",
        "exp_portfolio": "Бот следит сразу за {n} стратегиями:",
        "strat_fvg_m15": "OB + FVG + BOS по дневному тренду (M15)",
        "note_fvg_m15": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 670 сделок, в плюсе 54%, +90R (R — риск сделки)",
        "exp_fvg_m15": "Сигнал появится на M15, когда цена пробьёт последний свинг (BOS) и рядом будет FVG того же направления.",
        "strat_amd": "Манипуляция банка (AMD): Азия — диапазон, Лондон — вынос ликвидности, Нью-Йорк — вход (M15)",
        "note_amd": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 386 сделок, в плюсе 58%, +63R (R — риск сделки)",
        "exp_amd": "Сигнал появится на M15 в 12:00–16:00 по Лондону: если Лондон снял ликвидность только с одной стороны азиатского диапазона, а цена вернулась внутрь диапазона — вход в сторону лондонского выноса.",
        "strat_asia": "Пробой азиатского диапазона до 16:00 Лондона (M15)",
        "note_asia": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 613 сделок, в плюсе 51%, +22R (R — риск сделки)",
        "exp_asia": "Сигнал появится на M15 в 07:00–16:00 по Лондону, когда свеча впервые за день закроется выше максимума (BUY) или ниже минимума (SELL) азиатской сессии (00:00–07:00 Лондона).",
        "strat_donchian_h1": "Пробой канала Дончиана 100 H1 по дневному тренду",
        "note_donchian_h1": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 282 сделки, в плюсе 56%, +61R (R — риск сделки)",
        "exp_donchian_h1": "Сигнал появится, когда часовая свеча закроется выше максимума (BUY) или ниже минимума (SELL) последних 100 часов.",
        "strat_days5": "Пробой максимума / минимума 5 дней по дневному тренду",
        "note_days5": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 235 сделок, в плюсе 56%, +43R (R — риск сделки)",
        "exp_days5": "Сигнал появится на M15, когда свеча впервые за день закроется выше максимума (BUY) или ниже минимума (SELL) последних 5 дней.",
        "strat_kama_h4": "Пересечение KAMA H4 по дневному тренду",
        "note_kama_h4": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 196 сделок, в плюсе 57%, +30R (R — риск сделки)",
        "exp_kama_h4": "Сигнал появится, когда 4-часовая свеча закроется выше (BUY) или ниже (SELL) адаптивной средней Кауфмана (KAMA 10).",
        "strat_klinger_h4": "Klinger Volume Oscillator H4 по дневному тренду",
        "note_klinger_h4": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 289 сделок, в плюсе 55%, +33R (R — риск сделки)",
        "strat_pdl": "Отбой от максимума / минимума прошлого дня",
        "note_pdl": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 175 сделок, в плюсе 58%, +41R (R — риск сделки)",
        "exp_pdl": "Сигнал появится на M15, когда цена дойдёт до максимума прошлого дня и свеча закроется ниже него (SELL) или дойдёт до минимума прошлого дня и закроется выше него (BUY). Один сигнал за день.",
        "strat_fvg2_h1": "Два FVG пересекаются (H1)",
        "note_fvg2_h1": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 78 сделок, +0.14R в среднем; бот +883 % вместо +863 %",
        "exp_fvg2_h1": "Сигнал появится, когда на H1 цена снимет минимум (максимум), оставив медвежий (бычий) FVG, затем пробьёт этот FVG обратно, оставив встречный FVG, и вернётся в зону, где два FVG пересекаются: BUY (SELL). Вход на M15.",
        "strat_kc_flat": "Флэт: отбой от канала Кельтнера H1",
        "note_kc_flat": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 50 сделок, в плюсе 62%, +16R; бот +1252 % вместо +1180 %",
        "exp_kc_flat": "Только когда рынок во флэте (ADX H4 ниже 20). Сигнал появится на закрытии часа, когда свеча H1 коснётся нижней границы канала Кельтнера и закроется выше неё растущей (BUY) или коснётся верхней границы и закроется ниже неё падающей (SELL).",
        "strat_st_flat": "Флэт: стохастик H1 выходит из зоны 20 / 80",
        "note_st_flat": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 53 сделки, в плюсе 64%, +16R; бот +1252 % вместо +1180 %",
        "exp_st_flat": "Только когда рынок во флэте (ADX H4 ниже 18). Сигнал появится на закрытии часа, когда стохастик H1 поднимется выше 20 (BUY) или опустится ниже 80 (SELL).",
        "strat_re": "Повторный вход после выноса стопа",
        "note_re": "Прошлую сделку выбило стопом резким скачком, а цена вернулась за уровень стопа. Бэктест XAUUSD 12.2023–08.2026: 576 повторных входов, в плюсе 53 %, бот +780 % вместо +675 %",
        "exp_re": "Сигнал появится, если сделку выбьет стопом, а в течение 30 минут свеча M15 закроется обратно за уровнем стопа.",
        "strat_news": "Срочная новость",
        "note_news": "Сигнал по резкой новости (FXStreet, ForexLive, Google News, оценка Claude). На истории не проверяется — лот вдвое меньше обычного",
        "news_breaking": "⚡ <b>Срочная новость:</b> {reason}\n<i>{title}</i>",
        "exp_klinger_h4": "Сигнал появится на закрытии 4-часовой свечи, когда объёмный осциллятор Klinger пересечёт сигнальную линию вверх (BUY) или вниз (SELL).",
        "strat_squeeze": "Squeeze (Боллинджер в Кельтнере) по дневному тренду",
        "note_squeeze": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 468 сделок, в плюсе 54%, +69R (R — риск сделки)",
        "exp_squeeze": "Сигнал появится на M15, когда рынок выйдет из сжатия и свеча закроется за полосой Боллинджера.",
        "strat_liq_m15": "Снятие ликвидности за свингом по дневному тренду (M15)",
        "note_liq_m15": "Бэктест XAUUSD 12.2023–08.2026, стоп 2 ATR, 50% на +1R, остаток в безубыток, тейк 3R: 1072 сделок, в плюсе 52%, +62R (R — риск сделки)",
        "exp_liq_m15": "Сигнал появится на M15, когда цена проколет последний хай/лой свинга (снимет стопы) и закроется обратно по дневному тренду.",
        "note_combo": "Бэктест XAUUSD 2023–2026, SL 100 / TP 200 пипсов: 632 сделки, винрейт 36.6%, +6100 пипсов",
        "note_fvg": "Бэктест XAUUSD 2023–2026, SL 100 / TP 200 пипсов: 283 сделки, винрейт 37.8%, +3800 пипсов",
        "exp_trend_up": "вверх (ищем только BUY)",
        "exp_trend_down": "вниз (ищем только SELL)",
        "exp_fvg": ("Тренд по EMA200 на H1: {trend}.\n"
                    "Сигнал появится, когда цена пробьёт последний свинг (BOS) и рядом будет FVG того же направления."),
        "exp_asia_forming": "🌏 Азиатский диапазон формируется: {lo} – {hi}. Окно пробоя {start}–{end}.",
        "exp_asia_broken": "🌏 Пробой азиатского диапазона сегодня уже был.",
        "exp_asia_setup": ("🌏 Ожидаемый сетап: если свеча M15 закроется выше {hi} — BUY, "
                           "ниже {lo} — SELL (до {end})."),
        "exp_asia_next": "🌏 Следующее окно пробоя азиатского диапазона: {when}.",
        "exp_sb_window": "🎯 Silver Bullet: окно {start}–{end}. Открытие дня {open}, цена {pos} — ждём FVG на {side}.",
        "exp_above": "выше",
        "exp_below": "ниже",
        "exp_sb_next": "🎯 Следующее окно Silver Bullet: {when}.",
        "exp_confirm": "Как только сетап подтвердится, бот сам пришлёт сигнал.",
        "news_lang": "Russian",
        "news_head": "📰 <b>Фундаментальные новости: золото и доллар</b>\n\n",
        "news_none": "Свежих новостей по золоту и доллару за последние сутки не найдено.",
        "cal_head": "🗓 <b>Календарь новостей США</b> (время: {tz})\n",
        "cal_next": "<b>⏭ Ближайшие 3 дня</b>",
        "cal_none_next": "Важных новостей нет",
        "cal_past": "\n<b>⏮ Прошедшие 3 дня</b>",
        "cal_none_past": "Нет данных",
        "cal_legend": "\n🔴 высокая важность  🟠 средняя",
        "n_fact": "факт {v}",
        "n_forecast": "прогноз {v}",
        "n_prev": "пред. {v}",
        "usd_up": "доллар ⬆️, золото ⬇️",
        "usd_down": "доллар ⬇️, золото ⬆️",
        "fact_above": "факт выше прогноза",
        "fact_below": "факт ниже прогноза",
        "verdict": "Итог: {v}",
        "impact_default": "Может вызвать волатильность в долларе и золоте",
        "rule_nfp": "Сильная занятость → ФРС дольше держит ставку → доллар ⬆️, золото ⬇️",
        "rule_unemp": "Рост безработицы → ждут снижения ставки → доллар ⬇️, золото ⬆️",
        "rule_claims": "Больше заявок на пособие → слабый рынок труда → доллар ⬇️, золото ⬆️",
        "rule_cpi": "Инфляция выше прогноза → ставка дольше высокая → доллар ⬆️, золото ⬇️",
        "rule_pce": "Любимый индикатор инфляции ФРС: выше прогноза → доллар ⬆️, золото ⬇️",
        "rule_ppi": "Цены производителей выше прогноза → доллар ⬆️, золото ⬇️",
        "rule_rate": "Решение по ставке ФРС: повышение/жёсткий тон → доллар ⬆️, золото ⬇️; снижение → наоборот",
        "rule_fomc": "Речь ФРС: жёсткий тон → доллар ⬆️, золото ⬇️; мягкий → золото ⬆️",
        "rule_gdp": "Сильный ВВП → доллар ⬆️, золото ⬇️",
        "rule_retail": "Сильные продажи → доллар ⬆️, золото ⬇️",
        "rule_pmi": "Деловая активность выше прогноза → доллар ⬆️, золото ⬇️",
        "rule_jobs": "Больше вакансий/занятости → доллар ⬆️, золото ⬇️",
        "rule_sent": "Оптимизм потребителей → доллар ⬆️, золото ⬇️",
        "pre_head": "⏰ <b>Через 15 минут важная новость США</b>\n\n",
        "pre_forecast": "прогноз <b>{v}</b>",
        "pre_warn": "⚠️ Возможны резкие движения золота, будьте осторожны с входами.",
        "res_head": "🚨 <b>Вышла новость: {title}</b> ({when})\n\n",
        "res_fact": "📊 Факт: <b>{v}</b>",
        "res_forecast": "🎯 Прогноз: {v}",
        "res_prev": "⏮ Предыдущее: {v}",
    },
    # ── English ──────────────────────────────────────────────────────────────
    "en": {
        "lang_name": "🇬🇧 English",
        "lang_set": "✅ Language: English",
        "btn_signal": "📊 Signal",
        "btn_fund": "📰 News",
        "btn_cal": "🗓 Calendar",
        "btn_sub": "💎 Subscription",
        "btn_profile": "👤 Profile",
        "btn_app": "📱 Open the app",
        "btn_app_menu": "Mini app 📱",
        "btn_lessons": "🎓 Lessons",
        "app_text": ("📱 <b>XAUUSD Gold app</b>\n\nStats with charts, the prop dashboard, settings and payment in one window. "
                     "Chat buttons work as before, use whichever you like 👇"),
        "app_off": "📱 The app will be available soon.",
        "btn_lang": "🌐 Change language",
        "btn_stats": "📈 Statistics",
        "market_open": ("🟢 <b>The gold market is open</b>\n\n"
                        "As soon as there is a new setup, the bot will send you a signal. Good trading!"),
        "market_closed": "🔴 <b>The gold market is closed</b> for the daily break.\nIt opens {when}.",
        "market_closed_week": ("🔴 <b>The gold market is closed for the weekend</b>\n\n"
                               "It opens {when}. Have a rest, new signals next week."),
        "btn_accept": "✅ Accept signal",
        "btn_decline": "❌ Decline",
        "accepted": "✅ Thank you for accepting our signal #{id}! We'll let you know the result when the trade closes.",
        "declined": "❌ You declined signal #{id}. We'll let you know when there is a new signal. Thank you!",
        "sig_already_closed": "This signal is already closed",
        "stats_head": ("📈 <b>Signal statistics</b>\n\n"
                       "Total: {total} · ✅ TP: {tp} · ❌ SL: {sl} · ⏳ open: {open}\n"
                       "🎯 Win rate: <b>{wr}</b>\n💰 Result: <b>{pips} pips</b>\n\n"
                       "<b>Latest signals:</b>"),
        "stats_row": ("\n\n<b>#{id}</b> {when} {side}\n"
                      "📍 Entry {entry} · 🛑 SL {sl} · 🎯 TP {tp}\n{result}"),
        "stats_tp": "✅ Take Profit: exit {exit}, <b>+{pips} pips</b>",
        "stats_sl": "❌ Stop Loss: exit {exit}, −{pips} pips",
        "stats_open": "⏳ Open",
        "stats_empty": "📈 No signals yet.",
        "stats_choose": "📈 Which period should I show?",
        "btn_stats_week": "📅 Weekly",
        "btn_stats_month": "🗓 Monthly",
        "btn_stats_all": "📊 All time",
        "stats_title_week": "Statistics for 7 days",
        "stats_title_month": "Statistics for 30 days",
        "stats_title_all": "All-time statistics",
        "stats_period_empty": "📈 {title}: no signals.",
        "hello": ("👋 Hi, {name}!\n\n"
                  "I'm a <b>gold (XAUUSD)</b> signals bot.\n"
                  "• 📊 <b>Signal</b> — market analysis and the expected setup; confirmed signals arrive automatically\n"
                  "• 📰 <b>News</b> — in short, how the news affects gold and the dollar\n"
                  "• 🗓 <b>Calendar</b> — CPI, NFP, FOMC: time and impact\n\n"),
        "trader": "trader",
        "free_new": "✅ <b>Signals are free</b> and will arrive automatically.",
        "st_free": "✅ Signals are free and arrive automatically",
        "sub_free": "✅ <b>Signals are now free</b> for everyone — no subscription needed, they arrive automatically.\nOnly 🤖 Auto trading is paid.",
        "st_start": "Press /start",
        "inv_label": "{days} days",
        "analyzing": "🔎 Analyzing the market…",
        "quotes_fail": "Couldn't get quotes, please try again in a minute.",
        "price_now": "\n\n💰 Current price: <b>{price}</b>",
        "open_signal": "\n\n📌 Open signal #{id}: {side} from {entry}, SL {sl}, TP {tp}",
        "analysis_head": "📊 <b>XAUUSD analysis</b>",
        "news_wait": "⏳ Gathering the latest news…",
        "news_fail": "Couldn't load the news, please try later.",
        "profile": "🆔 {id}\n{status}\n🌐 Language: {language}",
        "ask_capital": ("💰 <b>What is your trading capital (deposit)?</b>\n\n"
                        "Tap a button or type the amount in dollars, e.g. <code>150</code>. "
                        "The bot will use it to show your trade size (lot) in every signal."),
        "btn_skip": "Skip",
        "btn_capital": "💰 Change capital",
        "cap_set": "✅ Capital: <b>${cap}</b>\n📦 Your lot in signals: <b>{lot}</b>",
        "cap_skipped": "OK. You can set your capital later: 👤 Profile or /capital",
        "cap_bad": "Please type the amount as a number, e.g. <code>150</code>",
        "profile_cap": "\n💰 Capital: ${cap} · lot {lot}",
        "profile_nocap": "\n💰 Capital not set (/capital)",
        "sig_lot": ("\n\n📦 <b>Your lot: {lot}</b> (capital ${cap})\n"
                    "🛑 If stop: −${loss} ({loss_pct}%) · 🎯 If take: +${profit}"),
        "sig_lot_warn": "\n⚠️ Small capital: even the minimum lot 0.01 risks {loss_pct}%, more than {pct}%.",
        "sig_nocap": "\n\n💰 Set your capital and the bot will show your lot: /capital",
        "sig_rules": ("\n\n❗️ <b>Trade exactly as the bot recommends</b>: this lot, this stop and this take profit. "
                      "2–3 losses in a row can happen, that's normal. After {n} stops in a row in a day the bot closes the trading day."),
        "day_closed": ("🛑 <b>Trading day closed</b>\n\n"
                       "We took {n} stops in a row. No more trading today, to protect the deposit. We'll continue tomorrow 💪"),
        "day_closed_cap": "\n\n💰 Your capital now: <b>${cap}</b>",
        "late_hint_buy": "\n⏱ Price already above <b>{limit}</b>? You're late, don't enter.",
        "late_hint_sell": "\n⏱ Price already below <b>{limit}</b>? You're late, don't enter.",
        "late": ("⚠️ <b>Signal #{id} {side}: entry is no longer valid</b>\n\n"
                 "Price has moved {pips} pips from the entry {entry} and is now {price}.\n"
                 "If you haven't opened the trade yet, <b>don't enter</b>: you're late, the risk is bigger and the profit smaller.\n"
                 "If you're already in, keep to the plan: same stop and take profit."),
        "close_balance": ("\n\n💼 Your lot {lot}: <b>{pnl}</b>\n💰 Your balance now: <b>${bal}</b>\n"
                          "<i>If you didn't open this trade, update your capital: /capital</i>"),
        "cancelled": "Cancelled",
        'at_price': '💳 Auto trading price: <b>${usd} per month</b> (≈ {month_stars} ⭐).',
        'at_price_part': '\nPaid in Telegram Stars in parts: <b>{stars} ⭐</b> (≈ ${usd}) for {days} days.',
        'at_pay': '🤖 <b>Auto trading is paid</b> (signals stay free).\nRight after payment the bot will offer to connect your account.',
        'inv_auto_title': 'XAUUSD auto trading — {days} days',
        'inv_auto_desc': 'The bot opens and closes trades on its signals in your MetaTrader account, with SL and TP.',
        'at_paid_ok': '✅ Auto trading is paid until <b>{until}</b>.',
        'at_until': '\n💳 Paid until {until}',
        'at_until_admin': '\n💳 Admin: free',
        'btn_extend': '💳 Extend auto trading',
        'at_expiring': '⏰ Your auto trading payment ends <b>{until}</b>. After that the bot stops trading and disconnects your account. To extend, pay below.',
        'at_expired': '⛔️ Your auto trading payment has ended; the bot disconnected your account and no longer trades it. Connect again: 🤖 Auto trading.',
        'btn_auto': '🤖 Auto trading',
        'at_ask': '🤖 <b>Connect the bot to your trading account?</b>\n\nThe bot will open trades on its signals in your MetaTrader 4/5 account, set Stop Loss and Take Profit right away and close the trades. You only need to choose your broker and send your login and password.',
        'btn_yes_connect': '✅ Yes, connect',
        'btn_no_thanks': 'No, thanks',
        'at_risks': '⚠️ <b>Before you connect</b>\n\n• Gold trading is risky: there can be several stop losses in a row and your deposit can shrink.\n• The bot trades its signals automatically; the decisions and the risk stay yours.\n• Your password goes to the secure MetaApi service and is not stored in the bot. You can disconnect the account and delete the password at any time.\n• Risk per trade: {risk}% of equity, no more than {max_lot} lot.{demo}',
        'at_demo_note': '\n\n🧪 Only <b>demo accounts</b> can be connected for now.',
        'at_real_note': '\n\n💼 <b>Real accounts</b> and <b>FundedNext</b> prop accounts can be connected. Demo accounts are not accepted.',
        'at_err_demo': '❌ Demo accounts are not accepted. Connect a <b>real account</b> or a <b>FundedNext</b> prop account: 🤖 Auto trading.',
        'at_err_readonly': '❌ This is an investor (read-only) password: the bot cannot open trades with it. Enter the account\'s <b>main (trading) password</b>: 🤖 Auto trading.',
        'btn_agree': '✅ I agree, continue',
        'btn_cancel': 'Cancel',
        'at_platform': 'Which platform do you use?',
        'at_broker': '🏦 Choose your broker:',
        'btn_other_broker': '🔎 Other broker',
        'at_broker_name': "Type your broker's name in Latin letters, for example <code>Exness</code>",
        'at_searching': '🔎 Looking for “{q}” servers…',
        'at_servers': "🖥 Choose your account's server.\n\nIt is in your broker's email and in MetaTrader: in the phone app → Settings → account name.",
        'at_no_servers': "No servers found for “{q}”. Type the broker's name differently or the server name itself, for example <code>Exness-MT5Real7</code>.",
        'btn_server_manual': '✍️ Type the server',
        'at_server_manual': 'Type the server name exactly as in MetaTrader, for example <code>Exness-MT5Real7</code>',
        'at_login': '🖥 Server: <b>{server}</b>\n\nSend your <b>account number</b> (login), digits only.',
        'at_login_bad': 'The login is your account number, digits only. Please try again.',
        'at_password_admin': '🔑 Now send the account password.\n• <b>Investor</b> — the account is used only for prices and candles: the bot never trades on it, no deposit needed.\n• <b>Main (trading)</b> — the bot will also trade on signals.\nI will delete the message with the password from the chat right away.',
        'at_progress_setup': '⏳ MetaApi is setting up the broker server <b>{server}</b> (first connection to this broker). This can take up to 10 minutes, I am waiting — no need to send anything.',
        'at_progress_broker': '⏳ Account created, the terminal is logging in to the broker. A couple more minutes…',
        'at_err_setup': '⏳ MetaApi is still setting up the server <b>{server}</b>. It keeps going without you — connect the account again in 10–15 minutes: 🤖 Auto trading.',
        'at_err_billing': '❌ MetaApi refused: the MetaApi balance is empty. Top it up at app.metaapi.cloud (Billing) and connect the account again: 🤖 Auto trading.',
        'at_password': '🔑 Now send your <b>trading password</b> (the main one, not the investor password).\nI will delete the message with the password from the chat right away.',
        'at_connecting': '⏳ Connecting account <b>{login}</b> ({server}). This usually takes 1–3 minutes, up to 10 for a broker new to the service.',
        'at_price_only': '✅ <b>Account connected for prices</b>\n\n🏦 {broker}\n🔢 {login} · {server}\n💰 Balance: {balance}\n📈 Symbol: {symbol}\n\nThe bot reads prices and candles from this account and <b>never opens trades on it</b> (investor read-only password). No deposit is needed.',
        'at_connected': '✅ <b>Account connected!</b>\n\n🏦 {broker}\n🔢 {login} · {server}\n💰 Balance: {balance}\n📈 Symbol: {symbol}\n\nThe bot now opens trades on its signals, sets Stop Loss and Take Profit and closes them. Risk per trade: {risk}%. Manage it: 🤖 Auto trading.',
        'at_err_auth': '❌ The broker did not accept the login, password or server. Check them and try again: 🤖 Auto trading.',
        'at_err_server': '❌ Server “{server}” not found. Choose a server from the list or check the name: 🤖 Auto trading.',
        'at_err_real': '❌ Only a <b>demo account</b> can be connected for now. Open a demo account with your broker and connect it: 🤖 Auto trading.',
        'at_err_gold': '❌ This account has no gold (XAUUSD). Connect another account.',
        'at_err_noterm': '❌ MetaApi did not start the terminal within 10 minutes (state: <code>{detail}</code>). Your login and password are not the problem: the broker was never reached. Check Billing on app.metaapi.cloud (positive balance, no debt). If everything is paid, contact MetaApi support (chat on the site) and try again: 🤖 Auto trading.',
        'at_err_timeout': '❌ The MetaApi terminal did not log in to the broker within 10 minutes (state: <code>{detail}</code>). Check in MT5 that this login, password and server work, then try again.',
        'at_err_other': '❌ Could not connect the account ({error}). Please try later.',
        'at_unavailable': '🤖 Auto trading is not available yet.',
        'at_busy': '⏳ The account is still connecting, please wait a couple of minutes.',
        'at_none': '🤖 <b>Auto trading</b>\n\nThe bot can open and close trades on its signals in your MetaTrader 4/5 account, with Stop Loss and Take Profit. You only need to choose your broker and send your login and password.',
        'at_status': '🤖 <b>Auto trading</b>\n\n🏦 {broker}\n🔢 {login} · {server} {kind}\n💰 Balance: {balance}\n⚙️ Status: {state}\n📦 Risk per trade: {risk}%, max {max_lot} lot',
        'at_kind_demo': '(demo)',
        'at_kind_real': '(real)',
        'at_on': '✅ on',
        'at_paused': '⏸ paused',
        'at_global_off': '⛔️ temporarily stopped by the admin',
        'btn_connect': '🔗 Auto-connect: real account',
        'btn_pause': '⏸ Pause',
        'btn_resume': '▶️ Turn on',
        'btn_disconnect': '🗑 Disconnect account',
        'at_paused_ok': '⏸ Auto trading paused. No new trades will open; open ones will close on the signal.',
        'at_resumed_ok': '▶️ Auto trading is on.',
        'at_disconnected': '🗑 Account disconnected, the password was deleted from the service. Connect again: 🤖 Auto trading.',
        'at_declined_ok': 'OK. You can connect auto trading any time: 🤖 Auto trading.',
        'at_opened': '🤖 <b>Trade opened in your account</b> (signal #{id})\n{side} {symbol} · {lot} lot at {price}\n🛑 SL {sl} · 🎯 TP {tp}',
        'at_open_fail': '🤖 ⚠️ Could not open the trade for signal #{id} in your account: {error}',
        'at_closed': '🤖 The trade for signal #{id} was closed in your account{profit}',
        'at_closed_profit': ': <b>{pnl} {currency}</b>',
        'at_e_money': 'not enough money',
        'at_e_market': 'the market is closed at your broker',
        'at_e_conn': 'no connection to the account, check the password',
        "close_tp": "✅ <b>Signal #{id} {side} closed at Take Profit</b>\n💰 Result: <b>+{pips} pips</b>",
        "close_sl": "❌ <b>Signal #{id} {side} closed at Stop Loss</b>\n📉 Result: −{pips} pips",
        "close_body": ("📍 Entry: {entry}\n🏁 Exit: {exit}\n🛑 SL {sl} · 🎯 TP {tp}\n\n"
                       "📊 Bot stats: {tp_n} TP / {sl_n} SL"),
        "winrate": " (win rate {wr}%)",
        "news_close": ("⚠️ <b>Close trade #{id} ({side} from {entry}) now</b>\n\n"
                       "In {mins} min a major US release is due: <b>{title}</b> (🔴 high impact). "
                       "Gold can jump $10–30 in those minutes and hit the stop.\n\n"
                       "💰 Price now {price}, trade result: <b>{pips} pips</b>. "
                       "Close it at market before the news. The bot no longer tracks this trade."),
        "stats_news": "⚠️ closed before news {exit} ({pips} p.)",
        "mr_head": "🌅 <b>Morning XAUUSD review — {date}</b>\n",
        "mr_price": "💰 Price now: <b>{price}</b> ({ch} pips since the session open at {open})",
        "mr_night": "🌙 Overnight (Asian session): high {hi}, low {lo}, range {rng} pips",
        "mr_prev": "📏 Previous day: high {hi}, low {lo}",
        "mr_swept_hi": "⚡️ Overnight, liquidity above the previous day's high was taken",
        "mr_swept_lo": "⚡️ Overnight, liquidity below the previous day's low was taken",
        "mr_news": "📰 News background for gold: {arrow} {strength}",
        "mr_tfs": "🕒 Trend by timeframe (EMA50): {tfs}",
        "mr_up": "🧭 Main scenario: <b>up</b>. Buyers are in control, the trend is up. While price holds above the overnight low {lo}, BUY has priority; a break of {hi} opens continuation.",
        "mr_down": "🧭 Main scenario: <b>down</b>. Sellers are in control, the trend is down. While price stays below the overnight high {hi}, SELL has priority; a break of {lo} opens continuation.",
        "mr_mixed": "🧭 Scenario: <b>unclear</b>. The overnight move is against the daily trend. Waiting for a break of the {lo}–{hi} range; the bot will signal once a setup is confirmed.",
        "mr_nodata": "🌅 Morning review: no session data yet.",
        "news_bg": "📰 News and geopolitics for gold: {arrow} {strength} — {rel}",
        "news_strong": "strong", "news_moderate": "moderate", "news_weak": "weak",
        "news_with": "<b>supports the trade</b>", "news_against": "<b>against the trade, be careful</b>",
        "news_neutral": "neutral",
        "news_event": "⚡️ <b>Signal during news</b>: {title} at {time}. Expect sharp moves, wider spreads and slippage — consider a smaller lot.",
        "close_mfe": "📈 Best profit during the trade: <b>+{pips} pips</b> (up to {price})",
        "close_mfe_none": "📈 The trade never went into profit",
        "close_mae": "📉 Max drawdown during the trade: <b>−{pips} pips</b> (down to {price})",
        "close_mae_none": "📉 Almost no drawdown",
        "signal": ("<b>{side} XAUUSD</b>\n\n"
                   "📍 Entry: <b>{entry}</b>\n"
                   "🛑 Stop Loss: <b>{sl}</b> ({sl_pips} pips)\n"
                   "🎯 Take Profit: <b>{tp}</b> ({tp_pips} pips)\n"
                   "⚖️ Risk/reward 1:{rr}\n"
                   "💡 Your broker's price differs a little: count SL and TP from <b>your own</b> entry price.\n\n"
                   "📊 {strategy} · 🕒 {when}\n\n"
                   "<i>{note}. Past results do not guarantee future ones.</i>"),
        "strat_combo": "ICT Silver Bullet + Asian range breakout",
        "strat_fvg": "OB + FVG + BOS with the EMA200 trend",
        "exp_daily_trend": "📈 Daily trend (EMA50): {trend}.",
        "strat_donchian": "Donchian 20 channel breakout with the EMA200 trend (M15)",
        "note_donchian": "XAUUSD backtest 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest at breakeven, take 3R: 1738 trades, 51% in profit, +21R (R = risk per trade)",
        "exp_donchian": "A signal appears on M15 when a candle closes above the high (BUY) or below the low (SELL) of the last 20 candles, with the EMA200 trend.",
        "exp_portfolio": "The bot watches {n} strategies at once:",
        "strat_fvg_m15": "OB + FVG + BOS with the daily trend (M15)",
        "note_fvg_m15": "XAUUSD backtest 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest at breakeven, take 3R: 670 trades, 54% in profit, +90R (R = risk per trade)",
        "exp_fvg_m15": "A signal appears on M15 when price breaks the last swing (BOS) with an FVG of the same direction nearby.",
        "strat_amd": "Bank manipulation (AMD): Asia range, London liquidity sweep, New York entry (M15)",
        "note_amd": "XAUUSD backtest 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest at breakeven, take 3R: 386 trades, 58% in profit, +63R (R = risk per trade)",
        "exp_amd": "A signal appears on M15 at 12:00–16:00 London time: if London swept liquidity on only one side of the Asian range and price returned inside the range, entry in the direction of the London move.",
        "strat_asia": "Asian range breakout until 16:00 London (M15)",
        "note_asia": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 613 trades, 51% in profit, +22R (R — trade risk)",
        "exp_asia": "A signal appears on M15 at 07:00–16:00 London time when a candle first closes above the high (BUY) or below the low (SELL) of the Asian session (00:00–07:00 London).",
        "strat_donchian_h1": "Donchian 100 H1 channel breakout with the daily trend",
        "note_donchian_h1": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 282 trades, 56% in profit, +61R (R — trade risk)",
        "exp_donchian_h1": "A signal appears when an hourly candle closes above the high (BUY) or below the low (SELL) of the last 100 hours.",
        "strat_days5": "5-day high / low breakout with the daily trend",
        "note_days5": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 235 trades, 56% in profit, +43R (R — trade risk)",
        "exp_days5": "A signal appears on M15 when a candle first closes above the high (BUY) or below the low (SELL) of the last 5 days.",
        "strat_kama_h4": "KAMA H4 cross with the daily trend",
        "note_kama_h4": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 196 trades, 57% in profit, +30R (R — trade risk)",
        "exp_kama_h4": "A signal appears when a 4-hour candle closes above (BUY) or below (SELL) Kaufman's adaptive moving average (KAMA 10).",
        "strat_klinger_h4": "Klinger Volume Oscillator H4 with the daily trend",
        "note_klinger_h4": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 289 trades, 55% in profit, +33R (R — trade risk)",
        "strat_pdl": "Rebound from the previous day's high / low",
        "note_pdl": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 175 trades, 58% in profit, +41R (R — trade risk)",
        "exp_pdl": "A signal appears on M15 when price reaches the previous day's high and the candle closes below it (SELL), or reaches the previous day's low and closes above it (BUY). One signal per day.",
        "strat_fvg2_h1": "Two overlapping FVGs (H1)",
        "note_fvg2_h1": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 78 trades, +0.14R on average; bot +883% instead of +863%",
        "exp_fvg2_h1": "A signal appears when on H1 price sweeps a low (high) leaving a bearish (bullish) FVG, then breaks back through that FVG leaving an opposite FVG, and returns to the zone where the two FVGs overlap: BUY (SELL). Entry on M15.",
        "strat_kc_flat": "Range: rebound from the Keltner channel H1",
        "note_kc_flat": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 50 trades, 62% in profit, +16R; bot +1252% instead of +1180%",
        "exp_kc_flat": "Only when the market is ranging (ADX H4 below 20). A signal appears at the hour close when an H1 candle touches the lower Keltner channel band and closes above it as a bullish candle (BUY), or touches the upper band and closes below it as a bearish candle (SELL).",
        "strat_st_flat": "Range: H1 stochastic leaves the 20 / 80 zone",
        "note_st_flat": "Backtest XAUUSD 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest to breakeven, take 3R: 53 trades, 64% in profit, +16R; bot +1252% instead of +1180%",
        "exp_st_flat": "Only when the market is ranging (ADX H4 below 18). A signal appears at the hour close when the H1 stochastic rises above 20 (BUY) or falls below 80 (SELL).",
        "strat_re": "Re-entry after a stop hunt",
        "note_re": "The previous trade was stopped by a sharp spike and price came back beyond the stop. Backtest XAUUSD 12.2023–08.2026: 576 re-entries, 53% in profit, bot +780% instead of +675%",
        "exp_re": "A signal appears if a trade is stopped and within 30 minutes an M15 candle closes back beyond the stop level.",
        "strat_news": "Breaking news",
        "note_news": "Signal on sharp breaking news (FXStreet, ForexLive, Google News, rated by Claude). Not backtestable — half the usual lot",
        "news_breaking": "⚡ <b>Breaking news:</b> {reason}\n<i>{title}</i>",
        "exp_klinger_h4": "A signal appears at a 4-hour candle close when the Klinger volume oscillator crosses its signal line up (BUY) or down (SELL).",
        "strat_squeeze": "Squeeze (Bollinger inside Keltner) with the daily trend",
        "note_squeeze": "XAUUSD backtest 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest at breakeven, take 3R: 468 trades, 54% in profit, +69R (R = risk per trade)",
        "exp_squeeze": "A signal appears on M15 when the market leaves a squeeze and a candle closes outside the Bollinger band.",
        "strat_liq_m15": "Swing liquidity sweep with the daily trend (M15)",
        "note_liq_m15": "XAUUSD backtest 12.2023–08.2026, stop 2 ATR, 50% at +1R, rest at breakeven, take 3R: 1072 trades, 52% in profit, +62R (R = risk per trade)",
        "exp_liq_m15": "A signal appears on M15 when price pierces the last swing high/low (takes the stops) and closes back, with the daily trend.",
        "note_combo": "XAUUSD backtest 2023–2026, SL 100 / TP 200 pips: 632 trades, win rate 36.6%, +6100 pips",
        "note_fvg": "XAUUSD backtest 2023–2026, SL 100 / TP 200 pips: 283 trades, win rate 37.8%, +3800 pips",
        "exp_trend_up": "up (looking for BUY only)",
        "exp_trend_down": "down (looking for SELL only)",
        "exp_fvg": ("H1 trend by EMA200: {trend}.\n"
                    "A signal appears when price breaks the last swing (BOS) with an FVG in the same direction nearby."),
        "exp_asia_forming": "🌏 The Asian range is forming: {lo} – {hi}. Breakout window {start}–{end}.",
        "exp_asia_broken": "🌏 The Asian range has already been broken today.",
        "exp_asia_setup": ("🌏 Expected setup: if an M15 candle closes above {hi} — BUY, "
                           "below {lo} — SELL (until {end})."),
        "exp_asia_next": "🌏 Next Asian range breakout window: {when}.",
        "exp_sb_window": ("🎯 Silver Bullet: window {start}–{end}. Day open {open}, price is {pos} — "
                          "waiting for a {side} FVG."),
        "exp_above": "above",
        "exp_below": "below",
        "exp_sb_next": "🎯 Next Silver Bullet window: {when}.",
        "exp_confirm": "As soon as the setup is confirmed, the bot will send the signal itself.",
        "news_lang": "English",
        "news_head": "📰 <b>Fundamental news: gold and the dollar</b>\n\n",
        "news_none": "No fresh gold or dollar news found in the last 24 hours.",
        "cal_head": "🗓 <b>US news calendar</b> (time: {tz})\n",
        "cal_next": "<b>⏭ Next 3 days</b>",
        "cal_none_next": "No important news",
        "cal_past": "\n<b>⏮ Past 3 days</b>",
        "cal_none_past": "No data",
        "cal_legend": "\n🔴 high impact  🟠 medium",
        "n_fact": "actual {v}",
        "n_forecast": "forecast {v}",
        "n_prev": "prev. {v}",
        "usd_up": "dollar ⬆️, gold ⬇️",
        "usd_down": "dollar ⬇️, gold ⬆️",
        "fact_above": "actual above forecast",
        "fact_below": "actual below forecast",
        "verdict": "Result: {v}",
        "impact_default": "May cause volatility in the dollar and gold",
        "rule_nfp": "Strong jobs → the Fed holds rates longer → dollar ⬆️, gold ⬇️",
        "rule_unemp": "Rising unemployment → rate cuts expected → dollar ⬇️, gold ⬆️",
        "rule_claims": "More jobless claims → weak labor market → dollar ⬇️, gold ⬆️",
        "rule_cpi": "Inflation above forecast → rates stay high longer → dollar ⬆️, gold ⬇️",
        "rule_pce": "The Fed's favorite inflation gauge: above forecast → dollar ⬆️, gold ⬇️",
        "rule_ppi": "Producer prices above forecast → dollar ⬆️, gold ⬇️",
        "rule_rate": "Fed rate decision: hike/hawkish tone → dollar ⬆️, gold ⬇️; cut → the opposite",
        "rule_fomc": "Fed speech: hawkish tone → dollar ⬆️, gold ⬇️; dovish → gold ⬆️",
        "rule_gdp": "Strong GDP → dollar ⬆️, gold ⬇️",
        "rule_retail": "Strong sales → dollar ⬆️, gold ⬇️",
        "rule_pmi": "Business activity above forecast → dollar ⬆️, gold ⬇️",
        "rule_jobs": "More job openings/employment → dollar ⬆️, gold ⬇️",
        "rule_sent": "Consumer optimism → dollar ⬆️, gold ⬇️",
        "pre_head": "⏰ <b>Important US news in 15 minutes</b>\n\n",
        "pre_forecast": "forecast <b>{v}</b>",
        "pre_warn": "⚠️ Sharp moves in gold are possible, be careful with entries.",
        "res_head": "🚨 <b>News released: {title}</b> ({when})\n\n",
        "res_fact": "📊 Actual: <b>{v}</b>",
        "res_forecast": "🎯 Forecast: {v}",
        "res_prev": "⏮ Previous: {v}",
    },
    # ── oʻzbekcha (lotin) ────────────────────────────────────────────────────
    "uz": {
        "lang_name": "🇺🇿 Oʻzbekcha",
        "lang_set": "✅ Til: Oʻzbekcha",
        "btn_signal": "📊 Signal",
        "btn_fund": "📰 Yangiliklar",
        "btn_cal": "🗓 Taqvim",
        "btn_sub": "💎 Obuna",
        "btn_profile": "👤 Profil",
        "btn_app": "📱 Ilovani ochish",
        "btn_app_menu": "Mini app 📱",
        "btn_lessons": "🎓 Darslar",
        "app_text": ("📱 <b>XAUUSD Gold ilovasi</b>\n\nGrafikli statistika, prop-panel, sozlamalar va toʻlov — bitta oynada. "
                     "Chatdagi tugmalar avvalgidek ishlaydi, qaysi biri qulay boʻlsa, shundan foydalaning 👇"),
        "app_off": "📱 Ilova tez orada ishga tushadi.",
        "btn_lang": "🌐 Tilni oʻzgartirish",
        "btn_stats": "📈 Statistika",
        "market_open": ("🟢 <b>Oltin bozori ochildi</b>\n\n"
                        "Yangi setap paydo boʻlishi bilan bot sizga darhol signal yuboradi. Omadli savdo!"),
        "market_closed": "🔴 <b>Oltin bozori yopildi</b> (kunlik tanaffus).\nOchiladi: {when}.",
        "market_closed_week": ("🔴 <b>Oltin bozori dam olish kunlariga yopildi</b>\n\n"
                               "Ochiladi: {when}. Dam oling, yangi signallar keyingi haftada."),
        "btn_accept": "✅ Signalni qabul qilish",
        "btn_decline": "❌ Rad etish",
        "accepted": "✅ Signalimiz #{id} ni qabul qilganingiz uchun rahmat! Savdo yopilganda natija haqida xabar beramiz.",
        "declined": "❌ Siz #{id} signalni rad etdingiz. Yangi signal boʻlganda sizga xabar beramiz. Rahmat!",
        "sig_already_closed": "Bu signal allaqachon yopilgan",
        "stats_head": ("📈 <b>Signallar statistikasi</b>\n\n"
                       "Jami: {total} · ✅ TP: {tp} · ❌ SL: {sl} · ⏳ ochiq: {open}\n"
                       "🎯 Winrate: <b>{wr}</b>\n💰 Natija: <b>{pips} pips</b>\n\n"
                       "<b>Oxirgi signallar:</b>"),
        "stats_row": ("\n\n<b>#{id}</b> {when} {side}\n"
                      "📍 Kirish {entry} · 🛑 SL {sl} · 🎯 TP {tp}\n{result}"),
        "stats_tp": "✅ Take Profit: chiqish {exit}, <b>+{pips} pips</b>",
        "stats_sl": "❌ Stop Loss: chiqish {exit}, −{pips} pips",
        "stats_open": "⏳ Ochiq",
        "stats_empty": "📈 Hali signallar boʻlmagan.",
        "stats_choose": "📈 Qaysi davr statistikasini koʻrsatay?",
        "btn_stats_week": "📅 Haftalik",
        "btn_stats_month": "🗓 Oylik",
        "btn_stats_all": "📊 Umumiy",
        "stats_title_week": "7 kunlik statistika",
        "stats_title_month": "30 kunlik statistika",
        "stats_title_all": "Umumiy statistika",
        "stats_period_empty": "📈 {title}: signallar boʻlmagan.",
        "hello": ("👋 Salom, {name}!\n\n"
                  "Men <b>oltin (XAUUSD)</b> boʻyicha signallar botiman.\n"
                  "• 📊 <b>Signal</b> — bozor tahlili va kutilayotgan setap; tasdiqlangan signallar oʻzi keladi\n"
                  "• 📰 <b>Yangiliklar</b> — yangiliklar oltin va dollarga qanday taʼsir qilishi, qisqacha\n"
                  "• 🗓 <b>Taqvim</b> — CPI, NFP, FOMC: vaqti va taʼsiri\n\n"),
        "trader": "treyder",
        "free_new": "✅ <b>Signallar bepul</b> va avtomatik keladi.",
        "st_free": "✅ Signallar bepul va avtomatik keladi",
        "sub_free": "✅ <b>Signallar endi hamma uchun bepul</b> — obuna kerak emas, ular avtomatik keladi.\nFaqat 🤖 Avtosavdo pullik.",
        "st_start": "/start ni bosing",
        "inv_label": "{days} kun",
        "analyzing": "🔎 Bozorni tahlil qilyapman…",
        "quotes_fail": "Narxlarni olib boʻlmadi, bir daqiqadan soʻng qayta urinib koʻring.",
        "price_now": "\n\n💰 Hozirgi narx: <b>{price}</b>",
        "open_signal": "\n\n📌 Ochiq signal #{id}: {side}, kirish {entry}, SL {sl}, TP {tp}",
        "analysis_head": "📊 <b>XAUUSD tahlili</b>",
        "news_wait": "⏳ Soʻnggi yangiliklarni yigʻyapman…",
        "news_fail": "Yangiliklarni yuklab boʻlmadi, keyinroq urinib koʻring.",
        "profile": "🆔 {id}\n{status}\n🌐 Til: {language}",
        "ask_capital": ("💰 <b>Savdo uchun kapitalingiz (depozit) qancha?</b>\n\n"
                        "Tugmani tanlang yoki summani dollarda yozing, masalan <code>150</code>. "
                        "Shu boʻyicha bot har bir signalda sizning savdo hajmingizni (lot) koʻrsatadi."),
        "btn_skip": "Oʻtkazib yuborish",
        "btn_capital": "💰 Kapitalni oʻzgartirish",
        "cap_set": "✅ Kapital: <b>${cap}</b>\n📦 Signallardagi lotingiz: <b>{lot}</b>",
        "cap_skipped": "Yaxshi. Kapitalni keyin koʻrsatish mumkin: 👤 Profil yoki /capital",
        "cap_bad": "Summani raqam bilan yozing, masalan <code>150</code>",
        "profile_cap": "\n💰 Kapital: ${cap} · lot {lot}",
        "profile_nocap": "\n💰 Kapital koʻrsatilmagan (/capital)",
        "sig_lot": ("\n\n📦 <b>Sizning lotingiz: {lot}</b> (kapital ${cap})\n"
                    "🛑 Stop boʻlsa: −${loss} ({loss_pct}%) · 🎯 Teyk boʻlsa: +${profit}"),
        "sig_lot_warn": "\n⚠️ Kapital kichik: hatto minimal lot 0.01 ham {loss_pct}% risk, bu {pct}% dan koʻp.",
        "sig_nocap": "\n\n💰 Kapitalingizni koʻrsating, bot lotingizni koʻrsatadi: /capital",
        "sig_rules": ("\n\n❗️ <b>Aynan bot tavsiya qilgandek savdo qiling</b>: shu lot, shu stop va shu teyk. "
                      "Ketma-ket 2–3 ta stop boʻlishi mumkin, bu normal. Kun davomida ketma-ket {n} ta stopdan keyin bot savdo kunini yopadi."),
        "day_closed": ("🛑 <b>Savdo kuni yopildi</b>\n\n"
                       "Ketma-ket {n} ta stop oldik. Depozitni asrash uchun bugun boshqa savdo qilmaymiz. Ertaga davom etamiz 💪"),
        "day_closed_cap": "\n\n💰 Hozirgi kapitalingiz: <b>${cap}</b>",
        "late_hint_buy": "\n⏱ Narx <b>{limit}</b> dan yuqorimi? Kech qoldingiz, kirmang.",
        "late_hint_sell": "\n⏱ Narx <b>{limit}</b> dan pastmi? Kech qoldingiz, kirmang.",
        "late": ("⚠️ <b>Signal #{id} {side}: kirish endi dolzarb emas</b>\n\n"
                 "Narx kirish {entry} dan {pips} pips uzoqlashdi va hozir {price}.\n"
                 "Agar savdoni hali ochmagan boʻlsangiz, <b>kirmang</b>: kech qoldingiz, risk kattaroq, foyda kamroq.\n"
                 "Savdoda boʻlsangiz, reja boʻyicha ushlab turing: stop va teyk oʻsha."),
        "close_balance": ("\n\n💼 Lotingiz {lot}: <b>{pnl}</b>\n💰 Balansingiz endi: <b>${bal}</b>\n"
                          "<i>Agar bu savdoni ochmagan boʻlsangiz, kapitalni yangilang: /capital</i>"),
        "cancelled": "Bekor qilindi",
        'at_price': '💳 Avtosavdo narxi: <b>oyiga ${usd}</b> (≈ {month_stars} ⭐).',
        'at_price_part': '\nTelegram Stars bilan qismlarga boʻlib toʻlanadi: <b>{stars} ⭐</b> (≈ ${usd}) — {days} kunga.',
        'at_pay': '🤖 <b>Avtosavdo pullik</b> (signallar esa bepul).\nToʻlovdan soʻng bot darhol hisobingizni ulashni taklif qiladi.',
        'inv_auto_title': 'XAUUSD avtosavdo — {days} kun',
        'inv_auto_desc': 'Bot MetaTrader hisobingizda signallar boʻyicha SL va TP bilan oʻzi savdo ochadi va yopadi.',
        'at_paid_ok': '✅ Avtosavdo <b>{until}</b> gacha toʻlangan.',
        'at_until': '\n💳 {until} gacha toʻlangan',
        'at_until_admin': '\n💳 Admin: bepul',
        'btn_extend': '💳 Avtosavdoni uzaytirish',
        'at_expiring': '⏰ Avtosavdo toʻlovi <b>{until}</b> da tugaydi. Shundan soʻng bot savdoni toʻxtatadi va hisobingizni uzadi. Uzaytirish uchun quyida toʻlang.',
        'at_expired': '⛔️ Avtosavdo toʻlovi tugadi, bot hisobingizni uzdi va unda savdo qilmaydi. Qayta ulash: 🤖 Avtosavdo.',
        'btn_auto': '🤖 Avtosavdo',
        'at_ask': '🤖 <b>Botni savdo hisobingizga ulaymizmi?</b>\n\nBot signallar boʻyicha MetaTrader 4/5 hisobingizda oʻzi savdo ochadi, darhol Stop Loss va Take Profit qoʻyadi va savdolarni yopadi. Faqat brokeringizni tanlab, login va parolni yuborasiz.',
        'btn_yes_connect': '✅ Ha, ulash',
        'btn_no_thanks': 'Yoʻq, rahmat',
        'at_risks': '⚠️ <b>Ulashdan oldin</b>\n\n• Oltin savdosi xavfli: ketma-ket stoplar boʻlishi, depozit kamayishi mumkin.\n• Bot oʻz signallari boʻyicha avtomatik savdo qiladi, qaror va xavf sizda qoladi.\n• Parol himoyalangan MetaApi xizmatiga uzatiladi va bot bazasida saqlanmaydi. Hisobni uzish va parolni oʻchirish istalgan vaqtda mumkin.\n• Bitta savdoga xavf: mablagʻning {risk}%, {max_lot} lotdan oshmaydi.{demo}',
        'at_demo_note': '\n\n🧪 Hozircha faqat <b>demo hisoblar</b> ulanadi.',
        'at_real_note': '\n\n💼 <b>Real hisoblar</b> va <b>FundedNext</b> prop hisoblari ulanadi. Demo hisoblar ulanmaydi.',
        'at_err_demo': '❌ Demo hisoblar ulanmaydi. <b>Real hisob</b> yoki <b>FundedNext</b> prop hisobini ulang: 🤖 Avtosavdo.',
        'at_err_readonly': '❌ Bu investor paroli (faqat koʻrish): u bilan bot savdo ocholmaydi. Hisobning <b>asosiy (savdo) parolini</b> kiriting: 🤖 Avtosavdo.',
        'btn_agree': '✅ Roziman, davom etish',
        'btn_cancel': 'Bekor qilish',
        'at_platform': 'Qaysi platformadan foydalanasiz?',
        'at_broker': '🏦 Brokeringizni tanlang:',
        'btn_other_broker': '🔎 Boshqa broker',
        'at_broker_name': 'Broker nomini lotin harflarida yozing, masalan <code>Exness</code>',
        'at_searching': '🔎 «{q}» serverlarini qidiryapman…',
        'at_servers': '🖥 Hisobingiz serverini tanlang.\n\nU brokerdan kelgan xatda va MetaTrader’da: telefondagi ilovada → Sozlamalar → hisob nomi.',
        'at_no_servers': '«{q}» uchun serverlar topilmadi. Broker nomini boshqacha yozing yoki server nomini yozing, masalan <code>Exness-MT5Real7</code>.',
        'btn_server_manual': '✍️ Serverni qoʻlda kiritish',
        'at_server_manual': 'Server nomini MetaTrader’dagidek aniq yozing, masalan <code>Exness-MT5Real7</code>',
        'at_login': '🖥 Server: <b>{server}</b>\n\n<b>Hisob raqamini</b> (login) yuboring, faqat raqamlar.',
        'at_login_bad': 'Login — bu hisob raqami, faqat raqamlar. Qaytadan urinib koʻring.',
        'at_password_admin': '🔑 Endi hisob parolini yuboring.\n• <b>Investor</b> — hisob faqat narx va shamlar uchun: bot unda hech qachon savdo qilmaydi, toʻldirish shart emas.\n• <b>Asosiy (treyder)</b> — bot signallar boʻyicha savdo ham qiladi.\nParolli xabarni chatdan darhol oʻchiraman.',
        'at_progress_setup': '⏳ MetaApi broker serverini sozlamoqda: <b>{server}</b> (bu brokerga birinchi ulanish). Bu 10 daqiqagacha choʻzilishi mumkin, men oʻzim kutaman — hech narsa yuborish shart emas.',
        'at_progress_broker': '⏳ Hisob yaratildi, terminal brokerga kirmoqda. Yana bir-ikki daqiqa…',
        'at_err_setup': '⏳ MetaApi hali ham <b>{server}</b> serverini sozlamoqda. Sozlash davom etadi — hisobni 10–15 daqiqadan keyin qayta ulang: 🤖 Avtosavdo.',
        'at_err_billing': '❌ MetaApi rad etdi: MetaApi balansida pul yoʻq. app.metaapi.cloud (Billing) da balansni toʻldiring va hisobni qayta ulang: 🤖 Avtosavdo.',
        'at_password': '🔑 Endi <b>treyder parolini</b> yuboring (asosiy, investor paroli emas).\nParolli xabarni chatdan darhol oʻchiraman.',
        'at_connecting': '⏳ <b>{login}</b> hisobini ulayapman ({server}). Odatda 1–3 daqiqa, xizmat uchun yangi brokerda — 10 daqiqagacha.',
        'at_price_only': '✅ <b>Hisob narxlar uchun ulandi</b>\n\n🏦 {broker}\n🔢 {login} · {server}\n💰 Balans: {balance}\n📈 Instrument: {symbol}\n\nBot bu hisobdan narx va shamlarni oladi va <b>unda savdo ochmaydi</b> (investor paroli, faqat oʻqish). Toʻldirish shart emas.',
        'at_connected': '✅ <b>Hisob ulandi!</b>\n\n🏦 {broker}\n🔢 {login} · {server}\n💰 Balans: {balance}\n📈 Instrument: {symbol}\n\nEndi bot signallar boʻyicha oʻzi savdo ochadi, Stop Loss va Take Profit qoʻyadi va yopadi. Bitta savdoga xavf: {risk}%. Boshqarish: 🤖 Avtosavdo.',
        'at_err_auth': '❌ Broker login, parol yoki serverni qabul qilmadi. Tekshirib, qaytadan urinib koʻring: 🤖 Avtosavdo.',
        'at_err_server': '❌ «{server}» serveri topilmadi. Roʻyxatdan server tanlang yoki nomini tekshiring: 🤖 Avtosavdo.',
        'at_err_real': '❌ Hozircha faqat <b>demo hisob</b> ulash mumkin. Brokerda demo hisob oching va uni ulang: 🤖 Avtosavdo.',
        'at_err_gold': '❌ Bu hisobda oltin (XAUUSD) yoʻq. Boshqa hisobni ulang.',
        'at_err_noterm': '❌ MetaApi 10 daqiqada terminalni ishga tushirmadi (holat: <code>{detail}</code>). Login va parol sabab emas: brokerga ulanishgacha yetib bormadi. app.metaapi.cloud saytida Billing boʻlimida balans musbat va qarz yoʻqligini tekshiring. Hammasi toʻlangan boʻlsa, MetaApi qoʻllab-quvvatlash xizmatiga yozing va qayta urinib koʻring: 🤖 Avtosavdo.',
        'at_err_timeout': '❌ MetaApi terminali 10 daqiqada brokerga kira olmadi (holat: <code>{detail}</code>). MT5 da shu login, parol va server bilan kirish ishlashini tekshiring va qayta urinib koʻring.',
        'at_err_other': '❌ Hisobni ulab boʻlmadi ({error}). Keyinroq urinib koʻring.',
        'at_unavailable': '🤖 Avtosavdo hozircha mavjud emas.',
        'at_busy': '⏳ Hisob hali ulanmoqda, bir-ikki daqiqa kuting.',
        'at_none': '🤖 <b>Avtosavdo</b>\n\nBot signallar boʻyicha MetaTrader 4/5 hisobingizda Stop Loss va Take Profit bilan oʻzi savdo ochib-yopishi mumkin. Faqat brokerni tanlab, login va parolni yuborasiz.',
        'at_status': '🤖 <b>Avtosavdo</b>\n\n🏦 {broker}\n🔢 {login} · {server} {kind}\n💰 Balans: {balance}\n⚙️ Holat: {state}\n📦 Bitta savdoga xavf: {risk}%, maksimum {max_lot} lot',
        'at_kind_demo': '(demo)',
        'at_kind_real': '(real)',
        'at_on': '✅ yoqilgan',
        'at_paused': '⏸ pauzada',
        'at_global_off': '⛔️ admin tomonidan vaqtincha toʻxtatilgan',
        'btn_connect': '🔗 Avtoulanish: real hisob',
        'btn_pause': '⏸ Pauza',
        'btn_resume': '▶️ Yoqish',
        'btn_disconnect': '🗑 Hisobni uzish',
        'at_paused_ok': '⏸ Avtosavdo pauzada. Yangi savdolar ochilmaydi, ochiqlari signal boʻyicha yopiladi.',
        'at_resumed_ok': '▶️ Avtosavdo yoqildi.',
        'at_disconnected': '🗑 Hisob uzildi, parol xizmatdan oʻchirildi. Qayta ulash: 🤖 Avtosavdo.',
        'at_declined_ok': 'Yaxshi. Avtosavdoni istalgan vaqtda ulash mumkin: 🤖 Avtosavdo.',
        'at_opened': '🤖 <b>Hisobingizda savdo ochildi</b> (signal #{id})\n{side} {symbol} · {lot} lot, narx {price}\n🛑 SL {sl} · 🎯 TP {tp}',
        'at_open_fail': '🤖 ⚠️ #{id} signal boʻyicha hisobingizda savdo ochib boʻlmadi: {error}',
        'at_closed': '🤖 #{id} signal boʻyicha savdo hisobingizda yopildi{profit}',
        'at_closed_profit': ': <b>{pnl} {currency}</b>',
        'at_e_money': 'mablagʻ yetarli emas',
        'at_e_market': 'brokerda bozor yopiq',
        'at_e_conn': 'hisob bilan aloqa yoʻq, parolni tekshiring',
        "close_tp": "✅ <b>Signal #{id} {side} Take Profit boʻyicha yopildi</b>\n💰 Natija: <b>+{pips} pips</b>",
        "close_sl": "❌ <b>Signal #{id} {side} Stop Loss boʻyicha yopildi</b>\n📉 Natija: −{pips} pips",
        "close_body": ("📍 Kirish: {entry}\n🏁 Chiqish: {exit}\n🛑 SL {sl} · 🎯 TP {tp}\n\n"
                       "📊 Bot statistikasi: {tp_n} TP / {sl_n} SL"),
        "winrate": " (winrate {wr}%)",
        "news_close": ("⚠️ <b>#{id} savdoni ({side}, {entry} dan) hozir yoping</b>\n\n"
                       "{mins} daqiqadan soʻng AQShning muhim yangiligi chiqadi: <b>{title}</b> (🔴 yuqori muhimlik). "
                       "Bunday daqiqalarda oltin $10–30 ga keskin sakrab, stopni urib ketishi mumkin.\n\n"
                       "💰 Hozirgi narx {price}, savdo natijasi: <b>{pips} pips</b>. "
                       "Yangilikni kutmasdan bozor narxida yoping. Bot bu savdoni endi kuzatmaydi."),
        "stats_news": "⚠️ yangilikdan oldin yopildi {exit} ({pips} p.)",
        "mr_head": "🌅 <b>XAUUSD ertalabki tahlil — {date}</b>\n",
        "mr_price": "💰 Hozirgi narx: <b>{price}</b> (sessiya ochilishidan {open} beri {ch} pips)",
        "mr_night": "🌙 Tunda (Osiyo sessiyasi): maksimum {hi}, minimum {lo}, diapazon {rng} pips",
        "mr_prev": "📏 Oldingi kun: maksimum {hi}, minimum {lo}",
        "mr_swept_hi": "⚡️ Tunda oldingi kun maksimumidan yuqoridagi likvidlik olindi",
        "mr_swept_lo": "⚡️ Tunda oldingi kun minimumidan pastdagi likvidlik olindi",
        "mr_news": "📰 Oltin uchun yangiliklar foni: {arrow} {strength}",
        "mr_tfs": "🕒 Taymfreymlar boʻyicha trend (EMA50): {tfs}",
        "mr_up": "🧭 Asosiy ssenariy: <b>oʻsish</b>. Bozorni xaridorlar boshqarmoqda, trend yuqoriga. Narx tungi minimum {lo} dan yuqori ekan, BUY ustuvor; {hi} yorib oʻtilsa davomi ochiladi.",
        "mr_down": "🧭 Asosiy ssenariy: <b>pasayish</b>. Bozorni sotuvchilar boshqarmoqda, trend pastga. Narx tungi maksimum {hi} dan past ekan, SELL ustuvor; {lo} yorib oʻtilsa davomi ochiladi.",
        "mr_mixed": "🧭 Ssenariy: <b>noaniq</b>. Tungi harakat kunlik trendga qarshi. {lo}–{hi} diapazonidan chiqishni kutamiz; setap tasdiqlanganda bot signal beradi.",
        "mr_nodata": "🌅 Ertalabki tahlil: sessiya boʻyicha hali maʼlumot yoʻq.",
        "news_bg": "📰 Oltin uchun yangiliklar va geosiyosat foni: {arrow} {strength} — {rel}",
        "news_strong": "kuchli", "news_moderate": "oʻrtacha", "news_weak": "kuchsiz",
        "news_with": "<b>savdo foydasiga</b>", "news_against": "<b>savdoga qarshi, ehtiyot boʻling</b>",
        "news_neutral": "neytral",
        "news_event": "⚡️ <b>Yangilik vaqtidagi signal</b>: {title}, soat {time}. Keskin harakat, spred kengayishi va sirpanish boʻlishi mumkin — kichikroq lot ishlating.",
        "close_mfe": "📈 Savdo davomida eng koʻp foyda: <b>+{pips} pips</b> ({price} gacha)",
        "close_mfe_none": "📈 Savdo foydaga chiqmadi",
        "close_mae": "📉 Eng katta pasayish: <b>−{pips} pips</b> ({price} gacha)",
        "close_mae_none": "📉 Deyarli pasayish boʻlmadi",
        "signal": ("<b>{side} XAUUSD</b>\n\n"
                   "📍 Kirish: <b>{entry}</b>\n"
                   "🛑 Stop Loss: <b>{sl}</b> ({sl_pips} pips)\n"
                   "🎯 Take Profit: <b>{tp}</b> ({tp_pips} pips)\n"
                   "⚖️ Risk/foyda 1:{rr}\n"
                   "💡 Brokerda narx biroz boshqacha: SL va TP ni <b>oʻzingizning</b> kirish narxingizdan hisoblang.\n\n"
                   "📊 {strategy} · 🕒 {when}\n\n"
                   "<i>{note}. Oʻtgan natijalar kelajakdagi natijalarni kafolatlamaydi.</i>"),
        "strat_combo": "ICT Silver Bullet + Osiyo diapazonini yorib oʻtish",
        "strat_fvg": "EMA200 trendi boʻyicha OB + FVG + BOS",
        "exp_daily_trend": "📈 Kunlik trend (EMA50): {trend}.",
        "strat_donchian": "EMA200 trendi boʻyicha Donchian 20 kanalini yorib oʻtish (M15)",
        "note_donchian": "XAUUSD bektesti 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsiz, teyk 3R: 1738 ta savdo, foydada 51%, +21R (R — savdo riski)",
        "exp_donchian": "Sham EMA200 trendi boʻyicha oxirgi 20 ta shamning maksimumidan yuqori (BUY) yoki minimumidan past (SELL) yopilganda M15 da signal chiqadi.",
        "exp_portfolio": "Bot birdaniga {n} ta strategiyani kuzatadi:",
        "strat_fvg_m15": "Kunlik trend boʻyicha OB + FVG + BOS (M15)",
        "note_fvg_m15": "XAUUSD bektesti 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsiz, teyk 3R: 670 ta savdo, foydada 54%, +90R (R — savdo riski)",
        "exp_fvg_m15": "Narx oxirgi svingni yorib oʻtganda (BOS) va yonida shu yoʻnalishdagi FVG boʻlganda M15 da signal chiqadi.",
        "strat_amd": "Bank manipulyatsiyasi (AMD): Osiyo — diapazon, London — likvidlikni olish, Nyu-York — kirish (M15)",
        "note_amd": "XAUUSD bektesti 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsiz, teyk 3R: 386 ta savdo, foydada 58%, +63R (R — savdo riski)",
        "exp_amd": "Signal London vaqti bilan 12:00–16:00 da M15 da chiqadi: agar London Osiyo diapazonining faqat bir tomonidagi likvidlikni olgan boʻlsa va narx diapazon ichiga qaytsa — London harakati yoʻnalishida kirish.",
        "strat_asia": "Osiyo diapazonini London vaqti 16:00 gacha yorib oʻtish (M15)",
        "note_asia": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 613 ta savdo, 51% foydada, +22R (R — savdo riski)",
        "exp_asia": "Signal London vaqti bilan 07:00–16:00 da M15 da chiqadi: sham kun davomida birinchi marta Osiyo sessiyasi (London 00:00–07:00) maksimumidan yuqori (BUY) yoki minimumidan past (SELL) yopilganda.",
        "strat_donchian_h1": "Kunlik trend boʻyicha Donchian 100 H1 kanalini yorib oʻtish",
        "note_donchian_h1": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 282 ta savdo, 56% foydada, +61R (R — savdo riski)",
        "exp_donchian_h1": "Soatlik sham oxirgi 100 soatning maksimumidan yuqori (BUY) yoki minimumidan past (SELL) yopilganda signal chiqadi.",
        "strat_days5": "Kunlik trend boʻyicha 5 kunlik maksimum / minimumni yorib oʻtish",
        "note_days5": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 235 ta savdo, 56% foydada, +43R (R — savdo riski)",
        "exp_days5": "Sham kun davomida birinchi marta oxirgi 5 kunning maksimumidan yuqori (BUY) yoki minimumidan past (SELL) yopilganda M15 da signal chiqadi.",
        "strat_kama_h4": "Kunlik trend boʻyicha KAMA H4 kesishishi",
        "note_kama_h4": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 196 ta savdo, 57% foydada, +30R (R — savdo riski)",
        "exp_kama_h4": "4 soatlik sham Kaufmanning moslashuvchan oʻrtachasidan (KAMA 10) yuqori (BUY) yoki past (SELL) yopilganda signal chiqadi.",
        "strat_klinger_h4": "Kunlik trend boʻyicha Klinger Volume Oscillator H4",
        "note_klinger_h4": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 289 ta savdo, 55% foydada, +33R (R — savdo riski)",
        "strat_pdl": "Oldingi kun maksimumi / minimumidan qaytish",
        "note_pdl": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 175 ta savdo, 58% foydada, +41R (R — savdo riski)",
        "exp_pdl": "Narx oldingi kun maksimumiga yetib, M15 sham undan past yopilsa (SELL) yoki oldingi kun minimumiga yetib, undan yuqori yopilsa (BUY), signal chiqadi. Kuniga bitta signal.",
        "strat_fvg2_h1": "Ikkita FVG kesishmasi (H1)",
        "note_fvg2_h1": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 78 ta savdo, oʻrtacha +0.14R; bot +863% oʻrniga +883%",
        "exp_fvg2_h1": "H1 da narx minimumni (maksimumni) yangilab, ayiq (buqa) FVG qoldirsa, keyin shu FVG ni teskari buzib oʻtib, qarama-qarshi FVG qoldirsa va ikkala FVG kesishgan zonaga qaytsa, signal chiqadi: BUY (SELL). Kirish M15 da.",
        "strat_kc_flat": "Flet: H1 Keltner kanalidan qaytish",
        "note_kc_flat": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 50 ta savdo, 62% foydada, +16R; bot +1180% oʻrniga +1252%",
        "exp_kc_flat": "Faqat bozor fletda boʻlganda (ADX H4 20 dan past). Soat yopilganda H1 sham Keltner kanalining pastki chegarasiga tegib, undan yuqorida oʻsuvchi sham boʻlib yopilsa (BUY) yoki yuqori chegarasiga tegib, undan pastda tushuvchi sham boʻlib yopilsa (SELL), signal chiqadi.",
        "strat_st_flat": "Flet: H1 stoxastik 20 / 80 zonasidan chiqadi",
        "note_st_flat": "Bektest XAUUSD 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsizlikka, teyk 3R: 53 ta savdo, 64% foydada, +16R; bot +1180% oʻrniga +1252%",
        "exp_st_flat": "Faqat bozor fletda boʻlganda (ADX H4 18 dan past). Soat yopilganda H1 stoxastik 20 dan yuqoriga chiqsa (BUY) yoki 80 dan pastga tushsa (SELL), signal chiqadi.",
        "strat_re": "Stop urib ketilgandan keyin qayta kirish",
        "note_re": "Oldingi savdo keskin sakrash bilan stopga urildi, narx esa stop darajasidan qaytdi. Bektest XAUUSD 12.2023–08.2026: 576 ta qayta kirish, 53% foydada, bot +675% oʻrniga +780%",
        "exp_re": "Savdo stopga urilsa va 30 daqiqa ichida M15 shami stop darajasidan orqaga yopilsa, signal chiqadi.",
        "strat_news": "Shoshilinch yangilik",
        "note_news": "Keskin yangilik boʻyicha signal (FXStreet, ForexLive, Google News, Claude bahosi). Tarixda tekshirib boʻlmaydi — lot odatdagidan ikki baravar kichik",
        "news_breaking": "⚡ <b>Shoshilinch yangilik:</b> {reason}\n<i>{title}</i>",
        "exp_klinger_h4": "4 soatlik sham yopilganda Klinger hajm ostsillyatori signal chizigʻini yuqoriga (BUY) yoki pastga (SELL) kesib oʻtsa, signal chiqadi.",
        "strat_squeeze": "Kunlik trend boʻyicha Squeeze (Keltner ichida Bollinger)",
        "note_squeeze": "XAUUSD bektesti 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsiz, teyk 3R: 468 ta savdo, foydada 54%, +69R (R — savdo riski)",
        "exp_squeeze": "Bozor siqilishdan chiqib, sham Bollinger chizigʻidan tashqarida yopilganda M15 da signal chiqadi.",
        "strat_liq_m15": "Kunlik trend boʻyicha sving ortidagi likvidlikni olish (M15)",
        "note_liq_m15": "XAUUSD bektesti 12.2023–08.2026, stop 2 ATR, +1R da 50%, qolgani zararsiz, teyk 3R: 1072 ta savdo, foydada 52%, +62R (R — savdo riski)",
        "exp_liq_m15": "Narx oxirgi sving maksimumi/minimumini teshib (stoplarni olib) kunlik trend boʻyicha qaytib yopilganda M15 da signal chiqadi.",
        "note_combo": "XAUUSD bektesti 2023–2026, SL 100 / TP 200 pips: 632 ta savdo, winrate 36.6%, +6100 pips",
        "note_fvg": "XAUUSD bektesti 2023–2026, SL 100 / TP 200 pips: 283 ta savdo, winrate 37.8%, +3800 pips",
        "exp_trend_up": "yuqoriga (faqat BUY qidiramiz)",
        "exp_trend_down": "pastga (faqat SELL qidiramiz)",
        "exp_fvg": ("H1 da EMA200 boʻyicha trend: {trend}.\n"
                    "Narx oxirgi swingni yorib oʻtganda (BOS) va yonida shu yoʻnalishdagi FVG boʻlsa, signal chiqadi."),
        "exp_asia_forming": "🌏 Osiyo diapazoni shakllanmoqda: {lo} – {hi}. Yorib oʻtish oynasi {start}–{end}.",
        "exp_asia_broken": "🌏 Bugun Osiyo diapazoni allaqachon yorib oʻtildi.",
        "exp_asia_setup": ("🌏 Kutilayotgan setap: M15 shami {hi} dan yuqorida yopilsa — BUY, "
                           "{lo} dan pastda yopilsa — SELL ({end} gacha)."),
        "exp_asia_next": "🌏 Osiyo diapazonini yorib oʻtishning keyingi oynasi: {when}.",
        "exp_sb_window": ("🎯 Silver Bullet: oyna {start}–{end}. Kun ochilishi {open}, narx {pos} — "
                          "{side} uchun FVG kutamiz."),
        "exp_above": "yuqorida",
        "exp_below": "pastda",
        "exp_sb_next": "🎯 Silver Bulletning keyingi oynasi: {when}.",
        "exp_confirm": "Setap tasdiqlanishi bilan bot signalni oʻzi yuboradi.",
        "news_lang": "Uzbek (Latin script)",
        "news_head": "📰 <b>Fundamental yangiliklar: oltin va dollar</b>\n\n",
        "news_none": "Oxirgi bir kunda oltin va dollar boʻyicha yangi xabarlar topilmadi.",
        "cal_head": "🗓 <b>AQSh yangiliklar taqvimi</b> (vaqt: {tz})\n",
        "cal_next": "<b>⏭ Yaqin 3 kun</b>",
        "cal_none_next": "Muhim yangiliklar yoʻq",
        "cal_past": "\n<b>⏮ Oʻtgan 3 kun</b>",
        "cal_none_past": "Maʼlumot yoʻq",
        "cal_legend": "\n🔴 yuqori muhimlik  🟠 oʻrta",
        "n_fact": "fakt {v}",
        "n_forecast": "prognoz {v}",
        "n_prev": "oldingi {v}",
        "usd_up": "dollar ⬆️, oltin ⬇️",
        "usd_down": "dollar ⬇️, oltin ⬆️",
        "fact_above": "fakt prognozdan yuqori",
        "fact_below": "fakt prognozdan past",
        "verdict": "Natija: {v}",
        "impact_default": "Dollar va oltinda keskin tebranishlarga olib kelishi mumkin",
        "rule_nfp": "Kuchli bandlik → FED stavkani uzoqroq ushlab turadi → dollar ⬆️, oltin ⬇️",
        "rule_unemp": "Ishsizlik oʻsishi → stavka pasayishi kutiladi → dollar ⬇️, oltin ⬆️",
        "rule_claims": "Nafaqa arizalari koʻpaydi → mehnat bozori zaif → dollar ⬇️, oltin ⬆️",
        "rule_cpi": "Inflyatsiya prognozdan yuqori → stavka uzoqroq yuqori qoladi → dollar ⬆️, oltin ⬇️",
        "rule_pce": "FEDning asosiy inflyatsiya koʻrsatkichi: prognozdan yuqori → dollar ⬆️, oltin ⬇️",
        "rule_ppi": "Ishlab chiqaruvchi narxlari prognozdan yuqori → dollar ⬆️, oltin ⬇️",
        "rule_rate": "FED stavka qarori: oshirish/qattiq ohang → dollar ⬆️, oltin ⬇️; pasaytirish → aksincha",
        "rule_fomc": "FED nutqi: qattiq ohang → dollar ⬆️, oltin ⬇️; yumshoq → oltin ⬆️",
        "rule_gdp": "Kuchli YaIM → dollar ⬆️, oltin ⬇️",
        "rule_retail": "Kuchli chakana savdo → dollar ⬆️, oltin ⬇️",
        "rule_pmi": "Ishbilarmonlik faolligi prognozdan yuqori → dollar ⬆️, oltin ⬇️",
        "rule_jobs": "Boʻsh ish oʻrinlari/bandlik koʻpaydi → dollar ⬆️, oltin ⬇️",
        "rule_sent": "Isteʼmolchilar optimizmi → dollar ⬆️, oltin ⬇️",
        "pre_head": "⏰ <b>15 daqiqadan soʻng AQShning muhim yangiligi</b>\n\n",
        "pre_forecast": "prognoz <b>{v}</b>",
        "pre_warn": "⚠️ Oltinda keskin harakatlar boʻlishi mumkin, savdoga kirishda ehtiyot boʻling.",
        "res_head": "🚨 <b>Yangilik chiqdi: {title}</b> ({when})\n\n",
        "res_fact": "📊 Fakt: <b>{v}</b>",
        "res_forecast": "🎯 Prognoz: {v}",
        "res_prev": "⏮ Oldingi: {v}",
    },
}


# ── проп-счета FundedNext ────────────────────────────────────────────────────
PROP_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "btn_prop": "🏆 Проп-фирма FundedNext",
        "btn_fundednext": "🏆 FundedNext",
        "btn_prop_register": "📝 Регистрация в FundedNext",
        "btn_prop_have": "✅ У меня уже есть счёт",
        "prop_intro": "🏆 <b>Проп-счёт FundedNext</b>\n\nFundedNext даёт торговать на своих деньгах: вы проходите челлендж и получаете финансируемый счёт с долей прибыли до 95%. Бот сам торгует по сигналам и соблюдает правила FundedNext: дневной и общий лимит просадки. Риск на сделку — обычно 0.5% счёта (на самых сильных сигналах 1%), никогда больше 1%; после первого стопа за день бот до завтра не торгует. Даже несколько стопов подряд не доводят до лимитов FundedNext.\n\n⚠️ <b>Важно при покупке счёта:</b>\n• платформа <b>MetaTrader 4 или 5</b>;\n• размер <b>до $25 000</b>: на счетах от $50 000 FundedNext запрещает ботов;\n• обязательно добавьте дополнение <b>«EA»</b> (или «VPS & EA»). Без него торговать ботом нельзя, счёт могут закрыть.{discount}",
        "prop_discount": "\n\n🎁 При покупке введите код <code>{code}</code> (нажмите, чтобы скопировать) — скидка {pct} на первую покупку.",
        "prop_plan_ask": "Какой у вас тип счёта FundedNext?",
        "prop_stage_ask": "<b>{plan}</b>: какой это счёт?",
        "prop_stage_phase1": "Челлендж, этап 1",
        "prop_stage_phase2": "Челлендж, этап 2",
        "prop_stage_funded": "Финансируемый (реальный) счёт",
        "prop_size_ask": "Размер счёта (начальный баланс)?",
        "prop_rules": "📋 <b>{plan} · {stage} · ${size}</b>\n\n<b>Правила FundedNext</b>\n• дневной лимит убытка: {daily}\n• общий лимит: {total}\n• цель этапа: {target}\n• минимум торговых дней: {days}\n• новый торговый день и лимиты — в {reset} (полночь сервера FundedNext: GMT+2, летом GMT+3)\n\n<b>Как торгует бот</b>\n• каждая сделка со Stop Loss; риск на сделку {risk}% = ${risk_usd}, на самые сильные сигналы {strong}% = ${strong_usd};\n• никогда больше {max_trade}% (${max_trade_usd}) на одну сделку и {max_open}% (${max_open_usd}) на все открытые вместе: два стопа подряд — всего −{two}% (${two_usd}) от счёта;\n• за день все сделки вместе, закрытые и открытые, — не больше {day_cap}% = ${day_cap_usd}; дальше бот до завтра не торгует;\n• до лимитов FundedNext бот держит запас ${guard_usd}: если подходит ближе — закрывает сделки и останавливается;\n• этап пройден — бот пришлёт отчёт, отключится от счёта и попросит логин следующего этапа.\n\nПароль передаётся в защищённый сервис MetaApi и в базе бота не хранится.",
        "prop_none": "нет",
        "prop_total_static": "{pct}% (средства не ниже ${floor})",
        "prop_total_trailing": "{pct}%, поднимается вслед за прибылью до начального баланса",
        "prop_target_none": "нет, это финансируемый счёт",
        "prop_target": "+{pct}% (баланс ${goal}), только закрытые сделки",
        "prop_servers": "🖥 Выберите сервер FundedNext. Он указан в письме от FundedNext и в личном кабинете.",
        "prop_connected": "✅ <b>Проп-счёт подключён!</b>\n\n🏆 {plan} · {stage} · ${size}\n🔢 {login} · {server}\n💰 Баланс: {balance}\n\nБот торгует по сигналам по правилам FundedNext. Управление: 🤖 Автоторговля.",
        "prop_status": "\n\n🏆 <b>{plan}</b> · {stage} · ${size}\n📉 Сегодня: −{day_loss}, осталось {day_left} из {day_limit}\n🛡 Общий лимит: средства не ниже {floor}\n📅 Торговых дней: {days}{target}{halt}",
        "prop_status_target": "\n🎯 Цель этапа: баланс {goal}",
        "prop_status_halt_daily": "\n⛔️ Дневной лимит: до полуночи FundedNext бот не торгует.",
        "prop_status_halt_total": "\n⛔️ Общий лимит: торговля остановлена.",
        "prop_halt_daily": "⛔️ <b>Дневной лимит проп-счёта</b>\n\nСредства {equity}, граница на сегодня {floor}. Бот закрыл сделок: {closed} и до полуночи по времени FundedNext новые не открывает. Завтра продолжит сам.",
        "prop_halt_total": "⛔️ <b>Общий лимит проп-счёта</b>\n\nСредства {equity}, общий лимит FundedNext {floor}. Бот закрыл сделок: {closed} и остановил торговлю, чтобы не потерять счёт. Включить снова: 🤖 Автоторговля → ▶️ Включить.",
        "prop_new_day": "🌅 Новый торговый день FundedNext, бот снова торгует на проп-счёте.",
        "prop_passed": "🎉 <b>{stage} пройден!</b>\n\n🏆 {plan} · ${size}\n💰 Баланс: {balance} (+{profit}%)\n🎯 Цель +{target}% выполнена\n📅 Торговых дней: {days}\n📉 Худший день: −{worst}%\n🛡 Макс. просадка: −{dd}%\n\nБот отключился от этого счёта. Когда FundedNext выдаст новый счёт ({next}), нажмите кнопку ниже и отправьте его логин и пароль.",
        "btn_prop_next": "🔗 Подключить: {next}",
        "prop_next_login": "🏆 Подключаем: <b>{stage}</b>, {plan} · ${size}",
        "at_e_prop": "лимит риска проп-счёта, сделка пропущена, чтобы не нарушить правила FundedNext",
    },
    "en": {
        "btn_prop": "🏆 Prop firm FundedNext",
        "btn_fundednext": "🏆 FundedNext",
        "btn_prop_register": "📝 Sign up at FundedNext",
        "btn_prop_have": "✅ I already have an account",
        "prop_intro": "🏆 <b>FundedNext prop account</b>\n\nFundedNext lets you trade its money: you pass a challenge and get a funded account with up to 95% profit split. The bot trades its signals and follows FundedNext rules: daily and overall drawdown limits. Risk per trade is usually 0.5% of the account (1% on the strongest signals), never more than 1%; after the first stop of the day the bot waits until tomorrow. Even several stops in a row do not reach the FundedNext limits.\n\n⚠️ <b>Important when buying the account:</b>\n• platform <b>MetaTrader 4 or 5</b>;\n• size <b>up to $25,000</b>: FundedNext does not allow bots on $50,000 and above;\n• be sure to add the <b>“EA”</b> add-on (or “VPS & EA”). Without it bot trading is not allowed and the account can be closed.{discount}",
        "prop_discount": "\n\n🎁 At checkout enter the code <code>{code}</code> (tap to copy) to get {pct} off your first purchase.",
        "prop_plan_ask": "Which FundedNext account type do you have?",
        "prop_stage_ask": "<b>{plan}</b>: which account is it?",
        "prop_stage_phase1": "Challenge, phase 1",
        "prop_stage_phase2": "Challenge, phase 2",
        "prop_stage_funded": "Funded (real) account",
        "prop_size_ask": "Account size (starting balance)?",
        "prop_rules": "📋 <b>{plan} · {stage} · ${size}</b>\n\n<b>FundedNext rules</b>\n• daily loss limit: {daily}\n• overall limit: {total}\n• phase target: {target}\n• minimum trading days: {days}\n• new trading day and limits reset at {reset} (FundedNext server midnight: GMT+2, GMT+3 in summer)\n\n<b>How the bot trades</b>\n• every trade has a Stop Loss; risk per trade {risk}% = ${risk_usd}, on the strongest signals {strong}% = ${strong_usd};\n• never more than {max_trade}% (${max_trade_usd}) on one trade and {max_open}% (${max_open_usd}) on all open trades together: two stops in a row are only −{two}% (${two_usd}) of the account;\n• per day all trades together, closed and open, — no more than {day_cap}% = ${day_cap_usd}; after that the bot waits until tomorrow;\n• the bot keeps ${guard_usd} away from the FundedNext limits: if it gets closer it closes trades and stops;\n• when a phase is passed the bot sends a report, disconnects and asks for the next phase login.\n\nYour password goes to the secure MetaApi service and is not stored in the bot.",
        "prop_none": "none",
        "prop_total_static": "{pct}% (equity not below ${floor})",
        "prop_total_trailing": "{pct}%, trails profit up to the starting balance",
        "prop_target_none": "none, this is a funded account",
        "prop_target": "+{pct}% (balance ${goal}), closed trades only",
        "prop_servers": "🖥 Choose your FundedNext server. It is in the FundedNext email and in your dashboard.",
        "prop_connected": "✅ <b>Prop account connected!</b>\n\n🏆 {plan} · {stage} · ${size}\n🔢 {login} · {server}\n💰 Balance: {balance}\n\nThe bot trades its signals under FundedNext rules. Manage it: 🤖 Auto trading.",
        "prop_status": "\n\n🏆 <b>{plan}</b> · {stage} · ${size}\n📉 Today: −{day_loss}, {day_left} left of {day_limit}\n🛡 Overall limit: equity not below {floor}\n📅 Trading days: {days}{target}{halt}",
        "prop_status_target": "\n🎯 Phase target: balance {goal}",
        "prop_status_halt_daily": "\n⛔️ Daily limit: no trading until FundedNext midnight.",
        "prop_status_halt_total": "\n⛔️ Overall limit: trading stopped.",
        "prop_halt_daily": "⛔️ <b>Prop account daily limit</b>\n\nEquity {equity}, today's floor {floor}. The bot closed {closed} trades and opens no new ones until midnight FundedNext time. It resumes by itself tomorrow.",
        "prop_halt_total": "⛔️ <b>Prop account overall limit</b>\n\nEquity {equity}, FundedNext overall limit {floor}. The bot closed {closed} trades and stopped trading so you don't lose the account. Turn it back on: 🤖 Auto trading → ▶️ Resume.",
        "prop_new_day": "🌅 New FundedNext trading day, the bot trades on your prop account again.",
        "prop_passed": "🎉 <b>{stage} passed!</b>\n\n🏆 {plan} · ${size}\n💰 Balance: {balance} (+{profit}%)\n🎯 Target +{target}% reached\n📅 Trading days: {days}\n📉 Worst day: −{worst}%\n🛡 Max drawdown: −{dd}%\n\nThe bot disconnected from this account. When FundedNext gives you the new account ({next}), press the button below and send its login and password.",
        "btn_prop_next": "🔗 Connect: {next}",
        "prop_next_login": "🏆 Connecting: <b>{stage}</b>, {plan} · ${size}",
        "at_e_prop": "prop account risk limit, trade skipped to keep FundedNext rules",
    },
    "uz": {
        "btn_prop": "🏆 Prop firma FundedNext",
        "btn_fundednext": "🏆 FundedNext",
        "btn_prop_register": "📝 FundedNext’da roʻyxatdan oʻtish",
        "btn_prop_have": "✅ Menda hisob bor",
        "prop_intro": "🏆 <b>FundedNext prop hisobi</b>\n\nFundedNext oʻz pulida savdo qilish imkonini beradi: challenge’dan oʻtasiz va foydaning 95% gacha ulushi bilan moliyalashtirilgan hisob olasiz. Bot signallar boʻyicha oʻzi savdo qiladi va FundedNext qoidalariga amal qiladi: kunlik va umumiy zarar limiti. Bitta savdoga xavf — odatda hisobning 0.5% (eng kuchli signallarda 1%), hech qachon 1% dan oshmaydi; kunning birinchi stopidan keyin bot ertagacha savdo qilmaydi. Ketma-ket bir nechta stop ham FundedNext limitlariga yetkazmaydi.\n\n⚠️ <b>Hisob sotib olayotganda muhim:</b>\n• platforma <b>MetaTrader 4 yoki 5</b>;\n• hajmi <b>$25 000 gacha</b>: $50 000 va undan katta hisoblarda FundedNext botlarni taqiqlaydi;\n• albatta <b>«EA»</b> (yoki «VPS & EA») qoʻshimchasini qoʻshing. Usiz bot bilan savdo qilish mumkin emas, hisob yopilishi mumkin.{discount}",
        "prop_discount": "\n\n🎁 Xarid paytida <code>{code}</code> kodini kiriting (nusxalash uchun bosing) — birinchi xaridga {pct} chegirma.",
        "prop_plan_ask": "FundedNext hisobingiz turi qaysi?",
        "prop_stage_ask": "<b>{plan}</b>: bu qaysi hisob?",
        "prop_stage_phase1": "Challenge, 1-bosqich",
        "prop_stage_phase2": "Challenge, 2-bosqich",
        "prop_stage_funded": "Moliyalashtirilgan (real) hisob",
        "prop_size_ask": "Hisob hajmi (boshlangʻich balans)?",
        "prop_rules": "📋 <b>{plan} · {stage} · ${size}</b>\n\n<b>FundedNext qoidalari</b>\n• kunlik zarar limiti: {daily}\n• umumiy limit: {total}\n• bosqich maqsadi: {target}\n• minimal savdo kunlari: {days}\n• yangi savdo kuni va limitlar — {reset} da (FundedNext server yarim tuni: GMT+2, yozda GMT+3)\n\n<b>Bot qanday savdo qiladi</b>\n• har bir savdo Stop Loss bilan; bitta savdoga xavf {risk}% = ${risk_usd}, eng kuchli signallarda {strong}% = ${strong_usd};\n• bitta savdoga hech qachon {max_trade}% (${max_trade_usd}) dan, barcha ochiq savdolarga birga {max_open}% (${max_open_usd}) dan koʻp emas: ketma-ket ikki stop — hisobning atigi −{two}% (${two_usd});\n• bir kunda barcha savdolar birga, yopilgan va ochiq, — {day_cap}% = ${day_cap_usd} dan koʻp emas; keyin bot ertagacha savdo qilmaydi;\n• bot FundedNext limitlaridan ${guard_usd} uzoqda turadi: yaqinlashsa savdolarni yopadi va toʻxtaydi;\n• bosqich oʻtilganda bot hisobot yuboradi, hisobdan uziladi va keyingi bosqich loginini soʻraydi.\n\nParol himoyalangan MetaApi xizmatiga uzatiladi va bot bazasida saqlanmaydi.",
        "prop_none": "yoʻq",
        "prop_total_static": "{pct}% (mablagʻ ${floor} dan past emas)",
        "prop_total_trailing": "{pct}%, foyda bilan boshlangʻich balansgacha koʻtariladi",
        "prop_target_none": "yoʻq, bu moliyalashtirilgan hisob",
        "prop_target": "+{pct}% (balans ${goal}), faqat yopilgan savdolar",
        "prop_servers": "🖥 FundedNext serverini tanlang. U FundedNext xatida va shaxsiy kabinetda koʻrsatilgan.",
        "prop_connected": "✅ <b>Prop hisob ulandi!</b>\n\n🏆 {plan} · {stage} · ${size}\n🔢 {login} · {server}\n💰 Balans: {balance}\n\nBot signallar boʻyicha FundedNext qoidalari asosida savdo qiladi. Boshqarish: 🤖 Avtosavdo.",
        "prop_status": "\n\n🏆 <b>{plan}</b> · {stage} · ${size}\n📉 Bugun: −{day_loss}, {day_limit} dan {day_left} qoldi\n🛡 Umumiy limit: mablagʻ {floor} dan past emas\n📅 Savdo kunlari: {days}{target}{halt}",
        "prop_status_target": "\n🎯 Bosqich maqsadi: balans {goal}",
        "prop_status_halt_daily": "\n⛔️ Kunlik limit: FundedNext yarim tunigacha bot savdo qilmaydi.",
        "prop_status_halt_total": "\n⛔️ Umumiy limit: savdo toʻxtatildi.",
        "prop_halt_daily": "⛔️ <b>Prop hisob kunlik limiti</b>\n\nMablagʻ {equity}, bugungi chegara {floor}. Bot {closed} ta savdoni yopdi va FundedNext vaqti bilan yarim tungacha yangisini ochmaydi. Ertaga oʻzi davom etadi.",
        "prop_halt_total": "⛔️ <b>Prop hisob umumiy limiti</b>\n\nMablagʻ {equity}, FundedNext umumiy limiti {floor}. Hisobni yoʻqotmaslik uchun bot {closed} ta savdoni yopdi va savdoni toʻxtatdi. Qayta yoqish: 🤖 Avtosavdo → ▶️ Yoqish.",
        "prop_new_day": "🌅 FundedNext’da yangi savdo kuni, bot prop hisobda yana savdo qiladi.",
        "prop_passed": "🎉 <b>{stage} oʻtildi!</b>\n\n🏆 {plan} · ${size}\n💰 Balans: {balance} (+{profit}%)\n🎯 Maqsad +{target}% bajarildi\n📅 Savdo kunlari: {days}\n📉 Eng yomon kun: −{worst}%\n🛡 Maks. pasayish: −{dd}%\n\nBot bu hisobdan uzildi. FundedNext yangi hisob ({next}) berganda, quyidagi tugmani bosing va uning login va parolini yuboring.",
        "btn_prop_next": "🔗 Ulash: {next}",
        "prop_next_login": "🏆 Ulanmoqda: <b>{stage}</b>, {plan} · ${size}",
        "at_e_prop": "prop hisob xavf limiti, FundedNext qoidalarini buzmaslik uchun savdo oʻtkazib yuborildi",
    },
}
for _lang, _texts in PROP_TEXTS.items():
    TEXTS[_lang].update(_texts)

# защита проп-счёта: стоп дня после Stop Loss и меньший риск в просадке (reports/challenge_research.md)
PROP_GUARD_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "prop_rules_loss": "🛡 <b>Защита счёта</b>\n• после {n}-го Stop Loss за день бот до полуночи FundedNext новые сделки не открывает: убытки обычно идут сериями внутри одного дня;",
        "prop_rules_dd": "• если баланс опустился ниже начального на {dd}% (${dd_usd}), риск на сделку уменьшается с {risk}% до {low}%, пока баланс не вернётся выше.",
        "prop_rules_dd_trail": "• до плавающей границы общего лимита осталось {room}% (${room_usd}) или меньше — риск на сделку уменьшается с {risk}% до {low}%, пока запас не вырастет.",
        "prop_loss_stop": "🛡 Сделка закрылась по Stop Loss. Чтобы не потерять больше за день, бот до полуночи FundedNext новые сделки на проп-счёте не открывает. Завтра продолжит сам.",
        "prop_status_halt_loss": "\n🛡 Сегодня был Stop Loss: до полуночи FundedNext бот новые сделки не открывает.",
        "at_e_prop_loss": "сегодня уже был Stop Loss, до полуночи FundedNext новые сделки на проп-счёте не открываются",
        "at_e_day_loss": "сегодня на счёте уже {n} Stop Loss, до полуночи (время сервера) бот новые сделки не открывает — завтра продолжит сам",
        "at_e_day_side": "сегодня бот уже торгует в другую сторону, встречную сделку в тот же день не открывает",
        "at_e_prop_side": "на проп-счёте открыта сделка бота в другую сторону, встречную бот не открывает",
    },
    "en": {
        "prop_rules_loss": "🛡 <b>Account protection</b>\n• after stop loss number {n} in a day the bot opens no new trades until FundedNext midnight: losses usually come in streaks within one day;",
        "prop_rules_dd": "• if the balance falls {dd}% (${dd_usd}) below the starting balance, risk per trade drops from {risk}% to {low}% until the balance recovers.",
        "prop_rules_dd_trail": "• if the trailing overall limit is {room}% (${room_usd}) away or closer, risk per trade drops from {risk}% to {low}% until the room grows back.",
        "prop_loss_stop": "🛡 A trade closed at Stop Loss. To avoid losing more today, the bot opens no new trades on your prop account until FundedNext midnight. It resumes by itself tomorrow.",
        "prop_status_halt_loss": "\n🛡 There was a Stop Loss today: no new trades until FundedNext midnight.",
        "at_e_prop_loss": "there was already a Stop Loss today, no new prop account trades until FundedNext midnight",
        "at_e_day_loss": "there were already {n} stop losses on this account today, no new trades until server midnight — the bot resumes tomorrow",
        "at_e_day_side": "today the bot already trades the other way and does not open an opposite trade the same day",
        "at_e_prop_side": "the prop account has a bot trade open the other way, the bot does not open an opposite one",
    },
    "uz": {
        "prop_rules_loss": "🛡 <b>Hisob himoyasi</b>\n• kun davomida {n}-Stop Loss’dan keyin bot FundedNext yarim tunigacha yangi savdo ochmaydi: zararlar odatda bir kun ichida ketma-ket keladi;",
        "prop_rules_dd": "• balans boshlangʻichdan {dd}% (${dd_usd}) pastga tushsa, bitta savdoga xavf {risk}% dan {low}% gacha kamayadi, balans tiklanguncha.",
        "prop_rules_dd_trail": "• umumiy limitning suzuvchi chegarasigacha {room}% (${room_usd}) yoki kamroq qolsa, bitta savdoga xavf {risk}% dan {low}% gacha kamayadi, zaxira tiklanguncha.",
        "prop_loss_stop": "🛡 Savdo Stop Loss bilan yopildi. Bugun koʻproq yoʻqotmaslik uchun bot FundedNext yarim tunigacha prop hisobda yangi savdo ochmaydi. Ertaga oʻzi davom etadi.",
        "prop_status_halt_loss": "\n🛡 Bugun Stop Loss boʻldi: FundedNext yarim tunigacha yangi savdo ochilmaydi.",
        "at_e_prop_loss": "bugun Stop Loss boʻldi, FundedNext yarim tunigacha prop hisobda yangi savdo ochilmaydi",
        "at_e_day_loss": "bugun hisobda allaqachon {n} ta Stop Loss boʻldi, server yarim tunigacha bot yangi savdo ochmaydi — ertaga oʻzi davom etadi",
        "at_e_day_side": "bugun bot boshqa tomonga savdo qilyapti, shu kuni qarama-qarshi savdo ochmaydi",
        "at_e_prop_side": "prop hisobda bot boshqa tomonga savdo ochgan, qarama-qarshi savdo ochilmaydi",
    },
}
for _lang, _texts in PROP_GUARD_TEXTS.items():
    TEXTS[_lang].update(_texts)


# ── несколько счетов у одного подписчика, оплата за каждый ───────────────────
MULTI_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "at_header": "🤖 <b>Автоторговля</b> · счетов: {n}",
        "btn_connect_more": "➕ Подключить ещё один счёт",
        "at_acc": "🏦 {broker}\n🔢 {login} · {server} {kind}\n💰 Баланс: {balance}\n⚙️ Статус: {state}",
        "at_acc_risk": "\n📦 Риск на сделку: {risk}%, максимум {max_lot} лота",
        "at_acc_real": "\n💵 Итог у брокера: неделя <b>{week}</b> · месяц <b>{month}</b> · всего <b>{all}</b> (сделок: {n}, в плюсе: {win})",
        "at_week_real": "\n\n🤖 Ваша автоторговля за неделю, итог у брокера: <b>{pnl}</b> (сделок: {n}, в плюсе: {win})",
        "at_pay_each": "\n\n💳 Каждый счёт оплачивается отдельно, можно подключить сколько угодно счетов.",
        "at_paid_credit": "✅ Оплачено подключение нового счёта. {days} дней считаются с момента подключения.",
        "at_paid_acc": "✅ Счёт <b>{login}</b> оплачен до <b>{until}</b>.",
        "inv_auto_acc_title": "Автоторговля: счёт {login}, {days} дней",
        "btn_pause_acc": "⏸ Пауза · {login}",
        "btn_resume_acc": "▶️ Включить · {login}",
        "btn_extend_acc": "💳 Продлить · {login}",
        "btn_disc_acc": "🗑 Отключить · {login}",
        "at_acc_prefix": "🔢 Счёт {login}\n",
        "at_expiring_acc": "⏰ Оплата автоторговли на счёте <b>{login}</b> заканчивается <b>{until}</b>. После этого бот отключит этот счёт. Чтобы продлить, оплатите ниже.",
        "at_expired_acc": "⛔️ Оплата автоторговли на счёте <b>{login}</b> закончилась, бот отключил этот счёт. Подключить снова: 🤖 Автоторговля.",
    },
    "en": {
        "at_header": "🤖 <b>Auto trading</b> · accounts: {n}",
        "btn_connect_more": "➕ Connect another account",
        "at_acc": "🏦 {broker}\n🔢 {login} · {server} {kind}\n💰 Balance: {balance}\n⚙️ Status: {state}",
        "at_acc_risk": "\n📦 Risk per trade: {risk}%, max {max_lot} lot",
        "at_acc_real": "\n💵 Broker result: week <b>{week}</b> · month <b>{month}</b> · total <b>{all}</b> (trades: {n}, in profit: {win})",
        "at_week_real": "\n\n🤖 Your auto trading this week, broker result: <b>{pnl}</b> (trades: {n}, in profit: {win})",
        "at_pay_each": "\n\n💳 Each account is paid separately; you can connect as many accounts as you like.",
        "at_paid_credit": "✅ A new account connection is paid. The {days} days start when you connect it.",
        "at_paid_acc": "✅ Account <b>{login}</b> is paid until <b>{until}</b>.",
        "inv_auto_acc_title": "Auto trading: account {login}, {days} days",
        "btn_pause_acc": "⏸ Pause · {login}",
        "btn_resume_acc": "▶️ Resume · {login}",
        "btn_extend_acc": "💳 Extend · {login}",
        "btn_disc_acc": "🗑 Disconnect · {login}",
        "at_acc_prefix": "🔢 Account {login}\n",
        "at_expiring_acc": "⏰ Auto trading on account <b>{login}</b> is paid until <b>{until}</b>. After that the bot disconnects this account. To extend, pay below.",
        "at_expired_acc": "⛔️ Auto trading on account <b>{login}</b> has expired, the bot disconnected this account. Connect again: 🤖 Auto trading.",
    },
    "uz": {
        "at_header": "🤖 <b>Avtosavdo</b> · hisoblar: {n}",
        "btn_connect_more": "➕ Yana bitta hisob ulash",
        "at_acc": "🏦 {broker}\n🔢 {login} · {server} {kind}\n💰 Balans: {balance}\n⚙️ Holat: {state}",
        "at_acc_risk": "\n📦 Bitta savdoga xavf: {risk}%, maksimum {max_lot} lot",
        "at_acc_real": "\n💵 Broker natijasi: hafta <b>{week}</b> · oy <b>{month}</b> · jami <b>{all}</b> (savdolar: {n}, foydada: {win})",
        "at_week_real": "\n\n🤖 Haftalik avtosavdongiz, broker natijasi: <b>{pnl}</b> (savdolar: {n}, foydada: {win})",
        "at_pay_each": "\n\n💳 Har bir hisob alohida toʻlanadi, istalgancha hisob ulash mumkin.",
        "at_paid_credit": "✅ Yangi hisobni ulash toʻlandi. {days} kun hisob ulangan paytdan boshlab hisoblanadi.",
        "at_paid_acc": "✅ <b>{login}</b> hisobi <b>{until}</b> gacha toʻlangan.",
        "inv_auto_acc_title": "Avtosavdo: {login} hisobi, {days} kun",
        "btn_pause_acc": "⏸ Pauza · {login}",
        "btn_resume_acc": "▶️ Yoqish · {login}",
        "btn_extend_acc": "💳 Uzaytirish · {login}",
        "btn_disc_acc": "🗑 Uzish · {login}",
        "at_acc_prefix": "🔢 Hisob {login}\n",
        "at_expiring_acc": "⏰ <b>{login}</b> hisobidagi avtosavdo toʻlovi <b>{until}</b> da tugaydi. Shundan soʻng bot bu hisobni uzadi. Uzaytirish uchun quyida toʻlang.",
        "at_expired_acc": "⛔️ <b>{login}</b> hisobidagi avtosavdo toʻlovi tugadi, bot bu hisobni uzdi. Qayta ulash: 🤖 Avtosavdo.",
    },
}
for _lang, _texts in MULTI_TEXTS.items():
    TEXTS[_lang].update(_texts)


def norm(lang: str | None) -> str:
    return lang if lang in TEXTS else DEFAULT


def base(lang: str | None) -> str:
    """Ближайший из ru/en/uz — для частей, переведённых только на них (картинки, уроки, видеокурс, changelog)."""
    lang = norm(lang)
    return LOCALES[lang].FALLBACK if lang in LOCALES else lang


def t(lang: str | None, key: str, **kw) -> str:
    s = TEXTS[norm(lang)].get(key) or TEXTS[DEFAULT][key]
    return s.format(**kw) if kw else s


# прежние подписи кнопок меню: у подписчиков может остаться старая клавиатура, нажатие должно работать
OLD_BUTTONS: dict[str, set[str]] = {
    "btn_fund": {"📰 Фундаментальные новости", "📰 Fundamental news", "📰 Fundamental yangiliklar"},
    "btn_cal": {"🗓 Календарь новостей", "🗓 News calendar", "🗓 Yangiliklar taqvimi"},
    "btn_propsig": {"🏆 Сигналы для проп-фирм", "🏆 Prop firm signals", "🏆 Prop-firma signallari"},
}


def variants(key: str) -> set[str]:
    """Все переводы ключа (и прежние подписи кнопки) — чтобы ловить нажатия кнопок меню на любом языке."""
    return {TEXTS[lang][key] for lang in TEXTS} | OLD_BUTTONS.get(key, set())


def per_lang(make) -> dict[str, str]:
    """{язык: текст} для рассылок."""
    return {lang: make(lang) for lang in TEXTS}


# фиксация части прибыли, безубыток, закрытие при развороте, итоги недели
MANAGE_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "sig_partial": "💰 Фиксация {pct}%: <b>{tp1}</b> ({tp1_pips} пипсов), затем стоп в безубыток\n",
        "partial": ("💰 <b>Сигнал #{id} {side}: фиксируем {pct}% прибыли</b>\n\n"
                    "Цена дошла до {tp1} (+{pips} пипсов), сейчас {price}.\n"
                    "1️⃣ Закройте <b>{pct}%</b> лота.\n"
                    "2️⃣ Перенесите Stop Loss остатка в <b>безубыток: {entry}</b> (цена входа).\n"
                    "3️⃣ Остаток держите до Take Profit <b>{tp}</b>.\n\n"
                    "Теперь сделка уже не может закрыться в минус."),
        "news_lock_head": ("⚠️ Через {mins} мин важная новость США: <b>{title}</b> — золото может резко прыгнуть. "
                           "Защищаем прибыль заранее.\n\n"),
        "partial_lot": "\n\n📦 Ваш лот {lot}: закройте <b>{close}</b>, оставьте {left}. Зафиксировано ≈ <b>+${pnl}</b>",
        "partial_min": ("\n\n📦 Ваш лот {lot} нельзя разделить: просто перенесите стоп в безубыток "
                        "или закройте сделку целиком, если хотите забрать прибыль сейчас."),
        "at_partial": ("💰 Сделка #{id}: бот закрыл <b>{closed}</b> лота с прибылью и перенёс стоп остатка ({left}) "
                       "в безубыток: <b>{stop}</b>."),
        "at_partial_be": "🛡 Сделка #{id}: лот минимальный, поэтому бот перенёс стоп в безубыток: <b>{stop}</b>.",
        "close_be": ("🛡 <b>Сигнал #{id} {side}: остаток закрыт в безубыток</b>\n"
                     "💰 Итог сделки: <b>+{pips} пипсов</b>"),
        "close_rev": ("🔄 <b>Сигнал #{id} {side}: начинается разворот, закройте сделку сейчас</b>\n\n"
                      "Бот видит сигнал в обратную сторону. Закройте сделку по рынку (цена {price}), "
                      "не дожидаясь тейка.\n💰 Итог сделки: <b>+{pips} пипсов</b>"),
        "part_split": ("\n💰 {pct}% лота закрыто на {tp1}: {p1} пипсов, остаток {rest}% закрыт на {exit}: "
                       "{p2} пипсов. Итог на весь лот: <b>{total} пипсов</b>"),
        "close_part_note": "\n💰 Из них {pct}% зафиксировано на {tp1}: {pips} пипсов на весь лот",
        "stats_be": "🛡 Фиксация на {tp1}, остаток в безубыток: <b>{pips} пипсов</b>",
        "stats_rev": "🔄 Закрыт при развороте {exit}: <b>{pips} пипсов</b>",
        "stats_open_part": "⏳ В работе, часть зафиксирована на {tp1}, стоп в безубытке",
        "weekly_title": "Итоги недели",
        "weekly_head": ("📅 <b>Итоги недели {start} – {end}</b>\n\n"
                        "📊 Сигналов: {n} · ✅ в плюсе: {win} · ❌ Stop Loss: {sl}{open}\n"
                        "🎯 Закрыто в плюсе: <b>{wr}</b>\n💰 Итог: <b>{pips} пипсов</b>"),
        "weekly_open": " · ⏳ в работе: {n}",
        "weekly_best": "\n🏆 Лучшая сделка: #{id} {side}, <b>+{pips} пипсов</b>",
        "weekly_lot": "\n\n💼 Ваш результат по лотам из сигналов: <b>{pnl}</b>",
        "weekly_none": "📅 <b>Итоги недели {start} – {end}</b>\n\nНа этой неделе сигналов не было.",
    },
    "en": {
        "sig_partial": "💰 Take {pct}%: <b>{tp1}</b> ({tp1_pips} pips), then stop to breakeven\n",
        "partial": ("💰 <b>Signal #{id} {side}: take {pct}% profit</b>\n\n"
                    "Price reached {tp1} (+{pips} pips), now {price}.\n"
                    "1️⃣ Close <b>{pct}%</b> of the lot.\n"
                    "2️⃣ Move the Stop Loss of the rest to <b>breakeven: {entry}</b> (entry price).\n"
                    "3️⃣ Keep the rest until Take Profit <b>{tp}</b>.\n\n"
                    "The trade can no longer close at a loss."),
        "news_lock_head": ("⚠️ A major US release is due in {mins} min: <b>{title}</b> — gold can jump sharply. "
                           "Protecting the profit in advance.\n\n"),
        "partial_lot": "\n\n📦 Your lot {lot}: close <b>{close}</b>, keep {left}. Locked in ≈ <b>+${pnl}</b>",
        "partial_min": ("\n\n📦 Your lot {lot} can't be split: just move the stop to breakeven, "
                        "or close the whole trade if you want the profit now."),
        "at_partial": ("💰 Trade #{id}: the bot closed <b>{closed}</b> lot in profit and moved the stop of the rest ({left}) "
                       "to breakeven: <b>{stop}</b>."),
        "at_partial_be": "🛡 Trade #{id}: the lot is minimal, so the bot moved the stop to breakeven: <b>{stop}</b>.",
        "close_be": ("🛡 <b>Signal #{id} {side}: the rest closed at breakeven</b>\n"
                     "💰 Trade result: <b>+{pips} pips</b>"),
        "close_rev": ("🔄 <b>Signal #{id} {side}: a reversal is starting, close the trade now</b>\n\n"
                      "The bot sees a signal in the opposite direction. Close the trade at market (price {price}) "
                      "without waiting for the take.\n💰 Trade result: <b>+{pips} pips</b>"),
        "part_split": ("\n💰 {pct}% of the lot closed at {tp1}: {p1} pips, the rest {rest}% closed at {exit}: "
                       "{p2} pips. Result on the whole lot: <b>{total} pips</b>"),
        "close_part_note": "\n💰 Of which {pct}% was taken at {tp1}: {pips} pips on the whole lot",
        "stats_be": "🛡 Partial at {tp1}, rest at breakeven: <b>{pips} pips</b>",
        "stats_rev": "🔄 Closed on reversal {exit}: <b>{pips} pips</b>",
        "stats_open_part": "⏳ Open, part taken at {tp1}, stop at breakeven",
        "weekly_title": "Weekly results",
        "weekly_head": ("📅 <b>Weekly results {start} – {end}</b>\n\n"
                        "📊 Signals: {n} · ✅ in profit: {win} · ❌ Stop Loss: {sl}{open}\n"
                        "🎯 Closed in profit: <b>{wr}</b>\n💰 Total: <b>{pips} pips</b>"),
        "weekly_open": " · ⏳ open: {n}",
        "weekly_best": "\n🏆 Best trade: #{id} {side}, <b>+{pips} pips</b>",
        "weekly_lot": "\n\n💼 Your result with the lots from the signals: <b>{pnl}</b>",
        "weekly_none": "📅 <b>Weekly results {start} – {end}</b>\n\nThere were no signals this week.",
    },
    "uz": {
        "sig_partial": "💰 {pct}% ini olish: <b>{tp1}</b> ({tp1_pips} pips), keyin stop zararsizlikka\n",
        "partial": ("💰 <b>Signal #{id} {side}: foydaning {pct}% ini olamiz</b>\n\n"
                    "Narx {tp1} ga yetdi (+{pips} pips), hozir {price}.\n"
                    "1️⃣ Lotning <b>{pct}%</b> ini yoping.\n"
                    "2️⃣ Qolgan qismning Stop Lossini <b>zararsizlikka: {entry}</b> (kirish narxi) oʻtkazing.\n"
                    "3️⃣ Qolganini Take Profit <b>{tp}</b> gacha ushlang.\n\n"
                    "Endi bitim zarar bilan yopilmaydi."),
        "news_lock_head": ("⚠️ {mins} daqiqadan soʻng AQShning muhim yangiligi: <b>{title}</b> — oltin keskin sakrashi mumkin. "
                           "Foydani oldindan himoya qilamiz.\n\n"),
        "partial_lot": "\n\n📦 Sizning lotingiz {lot}: <b>{close}</b> ni yoping, {left} qoldiring. Olingan foyda ≈ <b>+${pnl}</b>",
        "partial_min": ("\n\n📦 {lot} lotni boʻlib boʻlmaydi: stopni zararsizlikka oʻtkazing "
                        "yoki foydani hozir olmoqchi boʻlsangiz, bitimni toʻliq yoping."),
        "at_partial": ("💰 Bitim #{id}: bot <b>{closed}</b> lotni foyda bilan yopdi va qolgan qism ({left}) stopini "
                       "zararsizlikka oʻtkazdi: <b>{stop}</b>."),
        "at_partial_be": "🛡 Bitim #{id}: lot minimal, shuning uchun bot stopni zararsizlikka oʻtkazdi: <b>{stop}</b>.",
        "close_be": ("🛡 <b>Signal #{id} {side}: qolgan qism zararsiz yopildi</b>\n"
                     "💰 Bitim natijasi: <b>+{pips} pips</b>"),
        "close_rev": ("🔄 <b>Signal #{id} {side}: burilish boshlanmoqda, bitimni hozir yoping</b>\n\n"
                      "Bot teskari tomonga signal koʻrmoqda. Bitimni bozor narxida yoping (narx {price}), "
                      "takeni kutmang.\n💰 Bitim natijasi: <b>+{pips} pips</b>"),
        "part_split": ("\n💰 Lotning {pct}% i {tp1} da yopildi: {p1} pips, qolgan {rest}% {exit} da yopildi: "
                       "{p2} pips. Butun lotga natija: <b>{total} pips</b>"),
        "close_part_note": "\n💰 Shundan {pct}% {tp1} da olingan: butun lotga {pips} pips",
        "stats_be": "🛡 {tp1} da qisman olindi, qolgani zararsiz: <b>{pips} pips</b>",
        "stats_rev": "🔄 Burilishda yopildi {exit}: <b>{pips} pips</b>",
        "stats_open_part": "⏳ Ochiq, bir qismi {tp1} da olingan, stop zararsizlikda",
        "weekly_title": "Hafta natijalari",
        "weekly_head": ("📅 <b>Hafta natijalari {start} – {end}</b>\n\n"
                        "📊 Signallar: {n} · ✅ foydada: {win} · ❌ Stop Loss: {sl}{open}\n"
                        "🎯 Foyda bilan yopilgan: <b>{wr}</b>\n💰 Jami: <b>{pips} pips</b>"),
        "weekly_open": " · ⏳ ochiq: {n}",
        "weekly_best": "\n🏆 Eng yaxshi bitim: #{id} {side}, <b>+{pips} pips</b>",
        "weekly_lot": "\n\n💼 Signallardagi lotlar boʻyicha natijangiz: <b>{pnl}</b>",
        "weekly_none": "📅 <b>Hafta natijalari {start} – {end}</b>\n\nBu hafta signallar boʻlmadi.",
    },
}
for _lang, _texts in MANAGE_TEXTS.items():
    TEXTS[_lang].update(_texts)


# согласие стратегий, живая карточка, защита от спреда, сверка счетов, прогноз челленджа, Myfxbook
EXTRA_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "sig_strong": "\n💪 <b>Сильный сигнал</b>: по истории у таких сигналов результат лучше, лот больше обычного в {x} раза",
        "card_partial": "✅ <b>Зафиксировано {pct}%</b> на {tp1}, стоп остатка в безубытке ({entry})",
        "card_live": "⏳ <b>Сделка идёт</b>: {r}R ({pips} пипсов), цена {price} · обновлено {time}",
        "card_tp": "🏁 <b>Закрыта по Take Profit</b>: {pips} пипсов",
        "card_sl": "🏁 <b>Закрыта по Stop Loss</b>: {pips} пипсов",
        "card_be": "🏁 <b>Остаток закрыт в безубыток</b>: итог {pips} пипсов",
        "card_rev": "🏁 <b>Закрыта на развороте</b>: {pips} пипсов",
        "card_news": "🏁 <b>Закрыта перед новостью</b>: {pips} пипсов",
        "at_e_spread": "у брокера слишком широкий спред (скачок на новости или ночью), бот не стал входить по плохой цене",
        "rc_sl_fixed": "🛡 Сделка #{id}: у неё не было Stop Loss, бот поставил его: <b>{stop}</b>.",
        "rc_zombie": "🧹 Сделка #{id}: сигнал уже закрыт, а сделка оставалась открытой. Бот закрыл её.{profit}",
        "rc_duplicate": ("♻️ По сигналу #{id} на счёте оказалась вторая, лишняя сделка (лот {lot}) — бот её закрыл{profit}. "
                         "Основная сделка по сигналу остаётся."),
        "rc_reopened": ("🔁 Сделка #{id} сначала не открылась, бот открыл её повторно: лот <b>{lot}</b>, "
                        "цена {price}, SL {sl}, TP {tp}."),
        "prop_progress": "\n📈 Цель этапа: {bar} {done}% (прибыль {profit}% из {target}%, осталось {left})",
        "prop_typical": "\n⏱ Обычно этап занимает около {days} дней (по проверке бота на истории; это не обещание)",
        "prop_milestone": ("🎯 <b>Пройдено {pct}% цели этапа</b>\n{bar}\nПрибыль {profit}% из {target}%, "
                           "осталось {left}.\n\nНичего не трогайте руками: бот сам доведёт этап и соблюдёт лимиты."),
        "myfxbook_text": "✅ Независимая статистика реального счёта бота (Myfxbook): её нельзя подправить вручную.",
        "btn_myfxbook": "✅ Проверенная статистика",
        "chan_cta": "\n\n🤖 Бесплатные сигналы с лотом под ваш депозит и автоторговля: @{bot}",
    },
    "en": {
        "sig_strong": "\n💪 <b>Strong signal</b>: such signals did better in history, the lot is {x} times the usual",
        "card_partial": "✅ <b>{pct}% taken</b> at {tp1}, stop of the rest at breakeven ({entry})",
        "card_live": "⏳ <b>Trade running</b>: {r}R ({pips} pips), price {price} · updated {time}",
        "card_tp": "🏁 <b>Closed at Take Profit</b>: {pips} pips",
        "card_sl": "🏁 <b>Closed at Stop Loss</b>: {pips} pips",
        "card_be": "🏁 <b>The rest closed at breakeven</b>: total {pips} pips",
        "card_rev": "🏁 <b>Closed on reversal</b>: {pips} pips",
        "card_news": "🏁 <b>Closed before the news</b>: {pips} pips",
        "at_e_spread": "the broker spread is too wide (news or night spike), the bot did not enter at a bad price",
        "rc_sl_fixed": "🛡 Trade #{id} had no Stop Loss, the bot set it: <b>{stop}</b>.",
        "rc_zombie": "🧹 Trade #{id}: the signal was already closed but the trade stayed open. The bot closed it.{profit}",
        "rc_duplicate": ("♻️ Signal #{id} had a second, extra trade on the account (lot {lot}) — the bot closed it{profit}. "
                         "The main trade of the signal stays open."),
        "rc_reopened": ("🔁 Trade #{id} did not open at first, the bot opened it again: lot <b>{lot}</b>, "
                        "price {price}, SL {sl}, TP {tp}."),
        "prop_progress": "\n📈 Phase target: {bar} {done}% (profit {profit}% of {target}%, {left} to go)",
        "prop_typical": "\n⏱ A phase usually takes about {days} days (bot test on history; not a promise)",
        "prop_milestone": ("🎯 <b>{pct}% of the phase target reached</b>\n{bar}\nProfit {profit}% of {target}%, "
                           "{left} to go.\n\nDon't trade by hand: the bot will finish the phase and keep the limits."),
        "myfxbook_text": "✅ Independent statistics of the bot's real account (Myfxbook): they can't be edited by hand.",
        "btn_myfxbook": "✅ Verified statistics",
        "chan_cta": "\n\n🤖 Free signals with a lot sized to your deposit, and auto-trading: @{bot}",
    },
    "uz": {
        "sig_strong": "\n💪 <b>Kuchli signal</b>: tarixda bunday signallar natijasi yaxshiroq, lot odatdagidan {x} baravar katta",
        "card_partial": "✅ <b>{pct}% olindi</b> {tp1} da, qolgan qism stopi zararsizlikda ({entry})",
        "card_live": "⏳ <b>Bitim davom etmoqda</b>: {r}R ({pips} pips), narx {price} · yangilandi {time}",
        "card_tp": "🏁 <b>Take Profit bilan yopildi</b>: {pips} pips",
        "card_sl": "🏁 <b>Stop Loss bilan yopildi</b>: {pips} pips",
        "card_be": "🏁 <b>Qolgan qism zararsiz yopildi</b>: jami {pips} pips",
        "card_rev": "🏁 <b>Burilishda yopildi</b>: {pips} pips",
        "card_news": "🏁 <b>Yangilikdan oldin yopildi</b>: {pips} pips",
        "at_e_spread": "brokerda spred juda keng (yangilik yoki tungi sakrash), bot yomon narxda kirmadi",
        "rc_sl_fixed": "🛡 Bitim #{id} da Stop Loss yoʻq edi, bot uni qoʻydi: <b>{stop}</b>.",
        "rc_zombie": "🧹 Bitim #{id}: signal allaqachon yopilgan, bitim esa ochiq qolgan edi. Bot uni yopdi.{profit}",
        "rc_duplicate": ("♻️ #{id} signal bo‘yicha hisobda ikkinchi, ortiqcha bitim bor edi (lot {lot}) — bot uni yopdi{profit}. "
                         "Signalning asosiy bitimi ochiq qoladi."),
        "rc_reopened": ("🔁 Bitim #{id} avval ochilmadi, bot uni qayta ochdi: lot <b>{lot}</b>, "
                        "narx {price}, SL {sl}, TP {tp}."),
        "prop_progress": "\n📈 Bosqich maqsadi: {bar} {done}% (foyda {profit}%, maqsad {target}%, qoldi {left})",
        "prop_typical": "\n⏱ Bosqich odatda taxminan {days} kun davom etadi (botning tarixdagi sinovi; vaʼda emas)",
        "prop_milestone": ("🎯 <b>Bosqich maqsadining {pct}% i bajarildi</b>\n{bar}\nFoyda {profit}%, maqsad {target}%, "
                           "qoldi {left}.\n\nQoʻlda savdo qilmang: bot bosqichni oʻzi yakunlaydi va limitlarga rioya qiladi."),
        "myfxbook_text": "✅ Bot real hisobining mustaqil statistikasi (Myfxbook): uni qoʻlda oʻzgartirib boʻlmaydi.",
        "btn_myfxbook": "✅ Tasdiqlangan statistika",
        "chan_cta": "\n\n🤖 Depozitingizga mos lotli bepul signallar va avtosavdo: @{bot}",
    },
}
for _lang, _texts in EXTRA_TEXTS.items():
    TEXTS[_lang].update(_texts)

# ── итоги торгового дня (goldbot/daily_report.py) ──────────────────────────
DAILY_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "daily_head": ("📊 <b>Итоги торгового дня {date}</b>\n\n"
                       "✅ В плюсе: <b>{win}</b> · ❌ В минусе: <b>{loss}</b>{flat}{open}\n"
                       "🎯 Винрейт: <b>{wr}</b>\n💰 Итог дня: <b>{pips} пипсов</b>"),
        "daily_flat": " · ➖ в ноль: {n}",
        "daily_open": " · ⏳ в работе: {n}",
        "daily_row": "{icon} #{id} {side} {entry} → {how}: <b>{pips}</b>",
        "daily_row_open": "⏳ #{id} {side} {entry}: в работе",
        "daily_row_open_part": "⏳ #{id} {side} {entry}: в работе, часть зафиксирована, стоп в безубытке",
        "daily_how_tp": "TP {exit}",
        "daily_how_tp_part": "фиксация + TP {exit}",
        "daily_how_be": "фиксация {tp1} + безубыток",
        "daily_how_sl": "SL {exit}",
        "daily_how_rev": "разворот {exit}",
        "daily_how_news": "закрыт перед новостью {exit}",
        "daily_more": "\n… и ещё {n} на картинке",
        "daily_none": "📊 <b>Итоги торгового дня {date}</b>\n\nСегодня рынок не дал сетапа: сделок не было, депозит в сохранности.",
        "daily_lot": "\n\n💼 Ваш результат за день по лотам из сигналов: <b>{pnl}</b>",
    },
    "en": {
        "daily_head": ("📊 <b>Trading day results {date}</b>\n\n"
                       "✅ Wins: <b>{win}</b> · ❌ Losses: <b>{loss}</b>{flat}{open}\n"
                       "🎯 Win rate: <b>{wr}</b>\n💰 Day result: <b>{pips} pips</b>"),
        "daily_flat": " · ➖ breakeven: {n}",
        "daily_open": " · ⏳ open: {n}",
        "daily_row": "{icon} #{id} {side} {entry} → {how}: <b>{pips}</b>",
        "daily_row_open": "⏳ #{id} {side} {entry}: still open",
        "daily_row_open_part": "⏳ #{id} {side} {entry}: still open, part taken, stop at breakeven",
        "daily_how_tp": "TP {exit}",
        "daily_how_tp_part": "partial + TP {exit}",
        "daily_how_be": "partial {tp1} + breakeven",
        "daily_how_sl": "SL {exit}",
        "daily_how_rev": "reversal {exit}",
        "daily_how_news": "closed before the news {exit}",
        "daily_more": "\n… and {n} more on the picture",
        "daily_none": "📊 <b>Trading day results {date}</b>\n\nNo setup today: no trades, your deposit is safe.",
        "daily_lot": "\n\n💼 Your result today with the lots from the signals: <b>{pnl}</b>",
    },
    "uz": {
        "daily_head": ("📊 <b>Savdo kuni natijalari {date}</b>\n\n"
                       "✅ Foydada: <b>{win}</b> · ❌ Zararda: <b>{loss}</b>{flat}{open}\n"
                       "🎯 Winrate: <b>{wr}</b>\n💰 Kun natijasi: <b>{pips} pips</b>"),
        "daily_flat": " · ➖ zararsiz: {n}",
        "daily_open": " · ⏳ ochiq: {n}",
        "daily_row": "{icon} #{id} {side} {entry} → {how}: <b>{pips}</b>",
        "daily_row_open": "⏳ #{id} {side} {entry}: hali ochiq",
        "daily_row_open_part": "⏳ #{id} {side} {entry}: hali ochiq, bir qismi olindi, stop zararsizlikda",
        "daily_how_tp": "TP {exit}",
        "daily_how_tp_part": "qisman + TP {exit}",
        "daily_how_be": "qisman {tp1} + zararsiz",
        "daily_how_sl": "SL {exit}",
        "daily_how_rev": "burilish {exit}",
        "daily_how_news": "yangilikdan oldin yopildi {exit}",
        "daily_more": "\n… yana {n} tasi rasmda",
        "daily_none": "📊 <b>Savdo kuni natijalari {date}</b>\n\nBugun setap boʻlmadi: bitim yoʻq, depozitingiz butun.",
        "daily_lot": "\n\n💼 Signallardagi lotlar boʻyicha bugungi natijangiz: <b>{pnl}</b>",
    },
}
for _lang, _texts in DAILY_TEXTS.items():
    TEXTS[_lang].update(_texts)

# ── сигналы для проп-фирм: анкета, отдельный поток, напоминания (goldbot/prop_signals.py) ─────────────
PROPSIG_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "btn_propsig": "🏆 Проп-сигналы",
        "ps_intro": ("🏆 <b>Сигналы для проп-фирм (FundedNext и др.)</b>\n\n"
                     "Отдельный поток сигналов для тех, кто проходит челлендж или торгует на финансируемом счёте:\n"
                     "• лот и риск в $ посчитаны по вашему счёту: обычно 0.5% на сделку, никогда больше 1%;\n"
                     "• после первого Stop Loss за день проп-сигналов до полуночи FundedNext больше нет: "
                     "по проверке на истории 2023–2026 это главное, что спасает счёт;\n"
                     "• баланс ниже начального на 2% — риск снижается в 4 раза, пока счёт не восстановится;\n"
                     "• тейк ближе, без фиксации части и безубытка: держите до SL или TP;\n"
                     "• бот сам ведёт ваш баланс и напоминает, сколько осталось до цели и до лимитов.\n\n"
                     "На истории с этими правилами бот не провалил ни одного 2-Step (0 из 755 попыток). "
                     "Это не гарантия: рынок может вести себя иначе.\n\nЗаполните короткую анкету 👇"),
        "btn_ps_start": "📝 Заполнить анкету",
        "ps_plan_ask": "1/3. Какой у вас тип счёта? Если у вас другая проп-фирма — выберите самый похожий по правилам.",
        "ps_stage_ask": "2/3. <b>{plan}</b>: какой у вас этап?",
        "ps_size_ask": "3/3. Размер счёта (начальный баланс)? Выберите или напишите сумму, например <code>10000</code>.",
        "ps_size_bad": "Не понял сумму. Напишите размер счёта числом от $1 000, например <code>25000</code>.",
        "ps_only_ask": ("Обычные сигналы бота рассчитаны на личный счёт: другой риск и тейк. "
                        "<b>Отключить обычные сигналы</b>, чтобы не путаться, и получать только проп-сигналы?"),
        "btn_ps_only": "🔕 Отключить обычные, только проп",
        "btn_ps_both": "🔔 Нет, присылать все сигналы",
        "ps_saved": "✅ <b>Анкета сохранена.</b> Проп-сигналы будут приходить сами.\n{mode}\n\n",
        "ps_mode_only": "🔕 Обычные сигналы отключены: приходят только проп-сигналы.",
        "ps_mode_both": "🔔 Приходят и обычные сигналы, и проп-сигналы.",
        "btn_ps_balance": "✏️ Обновить баланс",
        "btn_ps_edit": "📝 Изменить счёт или этап",
        "btn_ps_only_on": "🔕 Только проп-сигналы",
        "btn_ps_only_off": "🔔 Получать и обычные сигналы",
        "btn_ps_off": "⛔️ Выключить проп-сигналы",
        "ps_balance_ask": "Напишите текущий баланс вашего проп-счёта (закрытые сделки), например <code>10250</code>.",
        "ps_balance_set": "✅ Баланс обновлён.\n\n",
        "ps_off": "⛔️ Проп-сигналы выключены, обычные сигналы снова приходят. Включить: 🏆 Проп-сигналы.",
        "ps_rem": ("🏆 <b>{plan} · {stage} · ${size}</b>\n"
                   "💰 Баланс: <b>{balance}</b> ({profit}%)\n{goal}"
                   "📉 До дневного лимита: <b>{day_left}</b> (на сегодня не ниже {day_floor})\n"
                   "🛡 До общего лимита: <b>{total_left}</b> (баланс не ниже {floor})\n"
                   "⚖️ Риск на следующую сделку: <b>{risk}% = {risk_usd}</b>{low}{stop}"),
        "ps_rem_goal": "🎯 До цели: <b>{left}</b> {bar} {done}% · торговых дней {days}/{min_days}\n",
        "ps_rem_passed": "🎯 Цель этапа выполнена! Торговых дней {days}/{min_days}: дальше минимальный лот 0.01.\n",
        "ps_rem_funded": "🎯 Финансируемый счёт: цели нет, главное — не трогать лимиты.\n",
        "ps_rem_low": "\n🛡 Баланс ниже начального на 2% и больше: риск снижен, пока счёт не восстановится.",
        "ps_rem_stop": "\n⛔️ Сегодня был стоп: проп-сигналов до {reset} не будет.",
        "ps_signal": ("🏆 <b>ПРОП-СИГНАЛ #{id}</b> · XAUUSD {side}\n\n"
                      "📍 Вход: <b>{entry}</b>\n"
                      "🛑 Stop Loss: <b>{sl}</b> ({sl_pips} пипсов)\n"
                      "🎯 Take Profit: <b>{tp}</b> ({tp_pips} пипсов)\n\n"
                      "💼 Ваш лот: <b>{lot}</b> (счёт ${size})\n"
                      "🛑 Риск: <b>−{risk_usd}</b> ({risk_pct}% счёта) · 🎯 Прибыль: <b>+{profit_usd}</b>{note}\n\n"
                      "📌 Без фиксации и безубытка: держите до SL или TP.\n"
                      "Если сделка закроется по стопу, новых проп-сигналов до {reset} не будет."),
        "ps_note_goal": "\n🎯 Цель этапа уже есть — минимальный лот, только чтобы набрать торговые дни.",
        "ps_note_low": "\n🛡 Баланс ниже начального на 2%+: риск снижен.",
        "ps_accepted": "✅ Проп-сигнал #{id} принят. Результат и новый баланс пришлю, когда сделка закроется.",
        "ps_declined": "❌ Проп-сигнал #{id} отклонён: в ваш баланс он не войдёт.",
        "ps_close_tp": "✅ <b>Проп-сигнал #{id} {side}: Take Profit</b> {exit}\n💼 Лот {lot}: <b>{pnl}</b>\n\n",
        "ps_close_sl": "❌ <b>Проп-сигнал #{id} {side}: Stop Loss</b> {exit}\n💼 Лот {lot}: <b>{pnl}</b>\n\n",
        "ps_close_news": "📰 <b>Проп-сигнал #{id} {side}: закройте по рынку</b> {exit} перед важной новостью\n💼 Лот {lot}: <b>{pnl}</b>\n\n",
        "ps_day_stop": ("\n\n⛔️ <b>Торговый день для проп-счёта остановлен.</b> После первого стопа за день новых "
                        "проп-сигналов до {reset} не будет: так счёт не уходит в серию убытков."),
        "ps_passed": "\n\n🎉 <b>Цель этапа выполнена!</b> Когда FundedNext выдаст следующий счёт, нажмите кнопку ниже.",
        "ps_passed_days": ("\n\n🎯 <b>Цель по прибыли выполнена!</b> Осталось набрать торговых дней: {days}/{min_days}. "
                           "До этого бот даёт минимальный лот 0.01, чтобы не потерять результат."),
        "btn_ps_next": "➡️ Перейти: {next}",
        "ps_next_done": "✅ Новый этап: <b>{stage}</b>. Баланс и торговые дни начаты заново.\n\n",
        "ps_failed": ("\n\n⛔️ <b>Баланс дошёл до общего лимита счёта.</b> Проп-сигналы остановлены. Если счёт ещё "
                      "живой — обновите баланс; новый счёт — заполните анкету заново."),
        "ps_morning": "🌅 <b>Ваш проп-счёт на сегодня</b>\n\n",
        "ps_skipped_limit": "⚠️ Проп-сигнал #{id} пропущен: по вашему счёту риск не помещается в лимиты (открытые сделки или дневной лимит).",
        "ps_skipped_opposite": "ℹ️ Проп-сигнал #{id} {side} пропущен: у вас открыта проп-сделка #{open_id} в другую сторону. Встречные сделки на проп-счёте бот не даёт — держите #{open_id} до её SL или TP.",
    },
    "en": {
        "btn_propsig": "🏆 Prop signals",
        "ps_intro": ("🏆 <b>Prop firm signals (FundedNext and others)</b>\n\n"
                     "A separate signal stream for traders on a challenge or a funded account:\n"
                     "• lot and risk in $ are sized to your account: usually 0.5% per trade, never more than 1%;\n"
                     "• after the first Stop Loss of the day there are no more prop signals until FundedNext midnight: "
                     "in tests on 2023–2026 history this is what saves the account;\n"
                     "• balance 2% below the start — risk is cut 4 times until the account recovers;\n"
                     "• closer take profit, no partial close or breakeven: hold until SL or TP;\n"
                     "• the bot tracks your balance and reminds you how far you are from the target and the limits.\n\n"
                     "With these rules the bot failed no 2-Step in history (0 of 755 attempts). "
                     "This is not a guarantee: the market can behave differently.\n\nFill in a short form 👇"),
        "btn_ps_start": "📝 Fill in the form",
        "ps_plan_ask": "1/3. What is your account type? If you use another prop firm, pick the one with the closest rules.",
        "ps_stage_ask": "2/3. <b>{plan}</b>: which stage are you on?",
        "ps_size_ask": "3/3. Account size (starting balance)? Pick one or type the amount, e.g. <code>10000</code>.",
        "ps_size_bad": "I didn't get the amount. Type the account size as a number from $1,000, e.g. <code>25000</code>.",
        "ps_only_ask": ("The bot's regular signals are made for a personal account: different risk and take profit. "
                        "<b>Turn off regular signals</b> so you don't mix them up, and get only prop signals?"),
        "btn_ps_only": "🔕 Turn off regular, prop only",
        "btn_ps_both": "🔔 No, send all signals",
        "ps_saved": "✅ <b>Form saved.</b> Prop signals will arrive automatically.\n{mode}\n\n",
        "ps_mode_only": "🔕 Regular signals are off: you get only prop signals.",
        "ps_mode_both": "🔔 You get both regular and prop signals.",
        "btn_ps_balance": "✏️ Update balance",
        "btn_ps_edit": "📝 Change account or stage",
        "btn_ps_only_on": "🔕 Prop signals only",
        "btn_ps_only_off": "🔔 Get regular signals too",
        "btn_ps_off": "⛔️ Turn off prop signals",
        "ps_balance_ask": "Type the current balance of your prop account (closed trades), e.g. <code>10250</code>.",
        "ps_balance_set": "✅ Balance updated.\n\n",
        "ps_off": "⛔️ Prop signals are off, regular signals are back. Turn on: 🏆 Prop signals.",
        "ps_rem": ("🏆 <b>{plan} · {stage} · ${size}</b>\n"
                   "💰 Balance: <b>{balance}</b> ({profit}%)\n{goal}"
                   "📉 To the daily limit: <b>{day_left}</b> (today not below {day_floor})\n"
                   "🛡 To the overall limit: <b>{total_left}</b> (balance not below {floor})\n"
                   "⚖️ Risk on the next trade: <b>{risk}% = {risk_usd}</b>{low}{stop}"),
        "ps_rem_goal": "🎯 To the target: <b>{left}</b> {bar} {done}% · trading days {days}/{min_days}\n",
        "ps_rem_passed": "🎯 Stage target reached! Trading days {days}/{min_days}: minimum lot 0.01 from now on.\n",
        "ps_rem_funded": "🎯 Funded account: no target, the main thing is to stay away from the limits.\n",
        "ps_rem_low": "\n🛡 Balance is 2% or more below the start: risk is reduced until the account recovers.",
        "ps_rem_stop": "\n⛔️ There was a stop today: no prop signals until {reset}.",
        "ps_signal": ("🏆 <b>PROP SIGNAL #{id}</b> · XAUUSD {side}\n\n"
                      "📍 Entry: <b>{entry}</b>\n"
                      "🛑 Stop Loss: <b>{sl}</b> ({sl_pips} pips)\n"
                      "🎯 Take Profit: <b>{tp}</b> ({tp_pips} pips)\n\n"
                      "💼 Your lot: <b>{lot}</b> (account ${size})\n"
                      "🛑 Risk: <b>−{risk_usd}</b> ({risk_pct}% of the account) · 🎯 Profit: <b>+{profit_usd}</b>{note}\n\n"
                      "📌 No partial close or breakeven: hold until SL or TP.\n"
                      "If the trade hits the stop, there will be no more prop signals until {reset}."),
        "ps_note_goal": "\n🎯 The stage target is already reached — minimum lot, only to collect trading days.",
        "ps_note_low": "\n🛡 Balance is 2%+ below the start: risk is reduced.",
        "ps_accepted": "✅ Prop signal #{id} accepted. I'll send the result and your new balance when the trade closes.",
        "ps_declined": "❌ Prop signal #{id} declined: it won't count in your balance.",
        "ps_close_tp": "✅ <b>Prop signal #{id} {side}: Take Profit</b> {exit}\n💼 Lot {lot}: <b>{pnl}</b>\n\n",
        "ps_close_sl": "❌ <b>Prop signal #{id} {side}: Stop Loss</b> {exit}\n💼 Lot {lot}: <b>{pnl}</b>\n\n",
        "ps_close_news": "📰 <b>Prop signal #{id} {side}: close at market</b> {exit} before important news\n💼 Lot {lot}: <b>{pnl}</b>\n\n",
        "ps_day_stop": ("\n\n⛔️ <b>The trading day for the prop account is stopped.</b> After the first stop of the day there "
                        "will be no new prop signals until {reset}: this keeps the account out of a losing streak."),
        "ps_passed": "\n\n🎉 <b>Stage target reached!</b> When FundedNext gives you the next account, press the button below.",
        "ps_passed_days": ("\n\n🎯 <b>Profit target reached!</b> Trading days still needed: {days}/{min_days}. "
                           "Until then the bot gives the minimum lot 0.01 so you don't lose the result."),
        "btn_ps_next": "➡️ Move to: {next}",
        "ps_next_done": "✅ New stage: <b>{stage}</b>. Balance and trading days start over.\n\n",
        "ps_failed": ("\n\n⛔️ <b>The balance reached the account's overall limit.</b> Prop signals are stopped. If the account "
                      "is still alive, update the balance; for a new account, fill in the form again."),
        "ps_morning": "🌅 <b>Your prop account today</b>\n\n",
        "ps_skipped_limit": "⚠️ Prop signal #{id} skipped: for your account the risk doesn't fit the limits (open trades or the daily limit).",
        "ps_skipped_opposite": "ℹ️ Prop signal #{id} {side} skipped: you have prop trade #{open_id} open the other way. The bot gives no opposite trades on a prop account — hold #{open_id} until its SL or TP.",
    },
    "uz": {
        "btn_propsig": "🏆 Prop-signallar",
        "ps_intro": ("🏆 <b>Prop-firma signallari (FundedNext va boshqalar)</b>\n\n"
                     "Challenge oʻtayotgan yoki moliyalashtirilgan hisobda savdo qilayotganlar uchun alohida signallar:\n"
                     "• lot va $ dagi risk hisobingizga qarab hisoblanadi: odatda bitimga 0.5%, hech qachon 1% dan koʻp emas;\n"
                     "• kunning birinchi Stop Lossidan keyin FundedNext yarim tunigacha prop-signal boʻlmaydi: "
                     "2023–2026 tarixidagi sinovda hisobni aynan shu saqlaydi;\n"
                     "• balans boshlangʻichdan 2% past — hisob tiklanguncha risk 4 barobar kamayadi;\n"
                     "• take profit yaqinroq, qisman yopish va zararsizlik yoʻq: SL yoki TP gacha ushlang;\n"
                     "• bot balansingizni oʻzi yuritadi va maqsad hamda limitlargacha qancha qolganini eslatadi.\n\n"
                     "Shu qoidalar bilan tarixda bot birorta ham 2-Step ni boy bermagan (755 urinishdan 0). "
                     "Bu kafolat emas: bozor boshqacha boʻlishi mumkin.\n\nQisqa anketani toʻldiring 👇"),
        "btn_ps_start": "📝 Anketani toʻldirish",
        "ps_plan_ask": "1/3. Hisobingiz turi qanday? Boshqa prop-firma boʻlsa, qoidalari eng yaqinini tanlang.",
        "ps_stage_ask": "2/3. <b>{plan}</b>: qaysi bosqichdasiz?",
        "ps_size_ask": "3/3. Hisob hajmi (boshlangʻich balans)? Tanlang yoki summani yozing, masalan <code>10000</code>.",
        "ps_size_bad": "Summani tushunmadim. Hisob hajmini $1 000 dan katta son bilan yozing, masalan <code>25000</code>.",
        "ps_only_ask": ("Botning oddiy signallari shaxsiy hisob uchun: risk va take profit boshqacha. "
                        "Chalkashmaslik uchun <b>oddiy signallarni oʻchirib</b>, faqat prop-signallarni olasizmi?"),
        "btn_ps_only": "🔕 Oddiylarini oʻchirish, faqat prop",
        "btn_ps_both": "🔔 Yoʻq, hamma signallar kelsin",
        "ps_saved": "✅ <b>Anketa saqlandi.</b> Prop-signallar oʻzi keladi.\n{mode}\n\n",
        "ps_mode_only": "🔕 Oddiy signallar oʻchirildi: faqat prop-signallar keladi.",
        "ps_mode_both": "🔔 Oddiy signallar ham, prop-signallar ham keladi.",
        "btn_ps_balance": "✏️ Balansni yangilash",
        "btn_ps_edit": "📝 Hisob yoki bosqichni oʻzgartirish",
        "btn_ps_only_on": "🔕 Faqat prop-signallar",
        "btn_ps_only_off": "🔔 Oddiy signallar ham kelsin",
        "btn_ps_off": "⛔️ Prop-signallarni oʻchirish",
        "ps_balance_ask": "Prop-hisobingizning hozirgi balansini yozing (yopilgan bitimlar), masalan <code>10250</code>.",
        "ps_balance_set": "✅ Balans yangilandi.\n\n",
        "ps_off": "⛔️ Prop-signallar oʻchirildi, oddiy signallar yana keladi. Yoqish: 🏆 Prop-signallar.",
        "ps_rem": ("🏆 <b>{plan} · {stage} · ${size}</b>\n"
                   "💰 Balans: <b>{balance}</b> ({profit}%)\n{goal}"
                   "📉 Kunlik limitgacha: <b>{day_left}</b> (bugun {day_floor} dan past emas)\n"
                   "🛡 Umumiy limitgacha: <b>{total_left}</b> (balans {floor} dan past emas)\n"
                   "⚖️ Keyingi bitim riski: <b>{risk}% = {risk_usd}</b>{low}{stop}"),
        "ps_rem_goal": "🎯 Maqsadgacha: <b>{left}</b> {bar} {done}% · savdo kunlari {days}/{min_days}\n",
        "ps_rem_passed": "🎯 Bosqich maqsadi bajarildi! Savdo kunlari {days}/{min_days}: endi minimal lot 0.01.\n",
        "ps_rem_funded": "🎯 Moliyalashtirilgan hisob: maqsad yoʻq, asosiysi — limitlarga yaqinlashmaslik.\n",
        "ps_rem_low": "\n🛡 Balans boshlangʻichdan 2% va undan koʻp past: hisob tiklanguncha risk kamaytirildi.",
        "ps_rem_stop": "\n⛔️ Bugun stop boʻldi: {reset} gacha prop-signal boʻlmaydi.",
        "ps_signal": ("🏆 <b>PROP-SIGNAL #{id}</b> · XAUUSD {side}\n\n"
                      "📍 Kirish: <b>{entry}</b>\n"
                      "🛑 Stop Loss: <b>{sl}</b> ({sl_pips} pips)\n"
                      "🎯 Take Profit: <b>{tp}</b> ({tp_pips} pips)\n\n"
                      "💼 Sizning lotingiz: <b>{lot}</b> (hisob ${size})\n"
                      "🛑 Risk: <b>−{risk_usd}</b> (hisobning {risk_pct}%) · 🎯 Foyda: <b>+{profit_usd}</b>{note}\n\n"
                      "📌 Qisman yopish va zararsizlik yoʻq: SL yoki TP gacha ushlang.\n"
                      "Bitim stop bilan yopilsa, {reset} gacha boshqa prop-signal boʻlmaydi."),
        "ps_note_goal": "\n🎯 Bosqich maqsadi bajarilgan — faqat savdo kunlarini yigʻish uchun minimal lot.",
        "ps_note_low": "\n🛡 Balans boshlangʻichdan 2%+ past: risk kamaytirildi.",
        "ps_accepted": "✅ Prop-signal #{id} qabul qilindi. Bitim yopilganda natija va yangi balansni yuboraman.",
        "ps_declined": "❌ Prop-signal #{id} rad etildi: balansingizga kirmaydi.",
        "ps_close_tp": "✅ <b>Prop-signal #{id} {side}: Take Profit</b> {exit}\n💼 Lot {lot}: <b>{pnl}</b>\n\n",
        "ps_close_sl": "❌ <b>Prop-signal #{id} {side}: Stop Loss</b> {exit}\n💼 Lot {lot}: <b>{pnl}</b>\n\n",
        "ps_close_news": "📰 <b>Prop-signal #{id} {side}: bozor narxida yoping</b> {exit}, muhim yangilikdan oldin\n💼 Lot {lot}: <b>{pnl}</b>\n\n",
        "ps_day_stop": ("\n\n⛔️ <b>Prop-hisob uchun savdo kuni toʻxtatildi.</b> Kunning birinchi stopidan keyin {reset} gacha "
                        "yangi prop-signal boʻlmaydi: shunda hisob zararlar seriyasiga tushmaydi."),
        "ps_passed": "\n\n🎉 <b>Bosqich maqsadi bajarildi!</b> FundedNext keyingi hisobni berganda, quyidagi tugmani bosing.",
        "ps_passed_days": ("\n\n🎯 <b>Foyda maqsadi bajarildi!</b> Yana savdo kunlari kerak: {days}/{min_days}. "
                           "Ungacha natijani yoʻqotmaslik uchun bot minimal lot 0.01 beradi."),
        "btn_ps_next": "➡️ Oʻtish: {next}",
        "ps_next_done": "✅ Yangi bosqich: <b>{stage}</b>. Balans va savdo kunlari qaytadan boshlandi.\n\n",
        "ps_failed": ("\n\n⛔️ <b>Balans hisobning umumiy limitiga yetdi.</b> Prop-signallar toʻxtatildi. Hisob hali tirik "
                      "boʻlsa — balansni yangilang; yangi hisob uchun anketani qaytadan toʻldiring."),
        "ps_morning": "🌅 <b>Bugungi prop-hisobingiz</b>\n\n",
        "ps_skipped_limit": "⚠️ Prop-signal #{id} oʻtkazib yuborildi: hisobingiz uchun risk limitlarga sigʻmaydi (ochiq bitimlar yoki kunlik limit).",
        "ps_skipped_opposite": "ℹ️ Prop-signal #{id} {side} oʻtkazib yuborildi: sizda boshqa tomonga ochiq #{open_id} prop-bitim bor. Prop hisobda bot qarama-qarshi bitim bermaydi — #{open_id} ni SL yoki TP gacha ushlang.",
    },
}
for _lang, _texts in PROPSIG_TEXTS.items():
    TEXTS[_lang].update(_texts)

# ── приглашение друзей и «Поделиться результатом» ───────────────────────────
REF_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "btn_invite": "🎁 Пригласить",
        "btn_invite_share": "📤 Отправить приглашение",
        "btn_share": "📤 Поделиться результатом",
        "ref_unavailable": "🎁 Приглашения сейчас недоступны, попробуйте позже.",
        "ref_head": ("🎁 <b>Пригласите друзей</b>\n\nВаша личная ссылка:\n{link}\n\n"
                     "Отправьте её друзьям или в свои чаты. Кто перейдёт по ней и начнёт пользоваться ботом, "
                     "засчитается вам.\n\n👥 Уже пришли по вашей ссылке: <b>{n}</b>"),
        "ref_reward": ("\n\n🤖 <b>Награда:</b> за каждые {friends} друзей — {days} дней автоторговли бесплатно. "
                       "До следующей награды: {left}."),
        "ref_paid_reward": "\n💎 Друг оплатил автоторговлю — вам ещё {days} дней бесплатно.",
        "ref_bonus": ("\n\n🎉 У вас <b>{days}</b> бесплатных дней автоторговли. Подключите счёт в «🤖 Автоторговля», "
                      "платить не нужно."),
        "ref_share_text": ("🟡 Бесплатные сигналы по золоту (XAUUSD) с лотом под ваш депозит. "
                           "Я пользуюсь, присоединяйся:"),
        "ref_joined": "🎉 <b>{name}</b> присоединился(ась) по вашей ссылке! Всего друзей: <b>{n}</b>.",
        "ref_left": "\nЕщё {left} — и вы получите {days} дней автоторговли бесплатно.",
        "ref_got_ext": "🎁 <b>Награда: +{days} дней автоторговли.</b> Ваши счета оплачены до {until}.",
        "ref_got_bonus": ("🎁 <b>Награда: +{days} дней автоторговли.</b> Всего бесплатных дней: {total}. "
                          "Подключите счёт в «🤖 Автоторговля», платить не нужно."),
        "ref_friend_paid": "💎 Приглашённый вами друг подключил автоторговлю. Спасибо, что рекомендуете нас!",
        "fn_connect1": '🤖 Хотите, чтобы бот торговал за вас? Подключите счёт MT4/MT5 за пару минут — сделки по сигналам будут открываться и закрываться сами.',
        "fn_connect2": '⏰ Напоминаем: бот может сам открывать и закрывать сделки по сигналам на вашем счёте. Сигналы остаются бесплатными, автоторговля — по желанию. Больше напоминать не будем.',
        "fn_pay": '💳 Вы начали оплату автоторговли, но не завершили её. Если что-то не получилось, нажмите кнопку ниже — бот создаст новую заявку.',
        "share_win": "✅ Сигнал по золоту XAUUSD #{id} {side} закрыт в плюсе: +{pips} пипсов. Сигналы бесплатные:",
    },
    "en": {
        "btn_invite": "🎁 Invite",
        "btn_invite_share": "📤 Send invitation",
        "btn_share": "📤 Share the result",
        "ref_unavailable": "🎁 Invitations are not available right now, please try later.",
        "ref_head": ("🎁 <b>Invite your friends</b>\n\nYour personal link:\n{link}\n\n"
                     "Send it to friends or your chats. Everyone who opens it and starts using the bot "
                     "counts for you.\n\n👥 Joined with your link: <b>{n}</b>"),
        "ref_reward": ("\n\n🤖 <b>Reward:</b> every {friends} friends give you {days} days of free auto-trading. "
                       "Until the next reward: {left}."),
        "ref_paid_reward": "\n💎 A friend pays for auto-trading — you get {days} more free days.",
        "ref_bonus": ("\n\n🎉 You have <b>{days}</b> free days of auto-trading. Connect an account in «🤖 Auto trading», "
                      "no payment needed."),
        "ref_share_text": "🟡 Free gold (XAUUSD) signals with a lot sized to your deposit. I use it, join me:",
        "ref_joined": "🎉 <b>{name}</b> joined with your link! Friends in total: <b>{n}</b>.",
        "ref_left": "\n{left} more and you get {days} days of free auto-trading.",
        "ref_got_ext": "🎁 <b>Reward: +{days} days of auto-trading.</b> Your accounts are paid until {until}.",
        "ref_got_bonus": ("🎁 <b>Reward: +{days} days of auto-trading.</b> Free days in total: {total}. "
                          "Connect an account in «🤖 Auto trading», no payment needed."),
        "ref_friend_paid": "💎 A friend you invited connected auto-trading. Thank you for recommending us!",
        "fn_connect1": '🤖 Want the bot to trade for you? Connect your MT4/MT5 account in a couple of minutes and trades from the signals will open and close by themselves.',
        "fn_connect2": "⏰ A reminder: the bot can open and close signal trades on your account by itself. Signals stay free, auto-trading is optional. We won't remind you again.",
        "fn_pay": "💳 You started paying for auto-trading but didn't finish. If something went wrong, tap the button below and the bot will create a new payment.",
        "share_win": "✅ Gold XAUUSD signal #{id} {side} closed in profit: +{pips} pips. Signals are free:",
    },
    "uz": {
        "btn_invite": "🎁 Taklif qilish",
        "btn_invite_share": "📤 Taklif yuborish",
        "btn_share": "📤 Natijani ulashish",
        "ref_unavailable": "🎁 Takliflar hozircha mavjud emas, keyinroq urinib koʻring.",
        "ref_head": ("🎁 <b>Doʻstlaringizni taklif qiling</b>\n\nSizning shaxsiy havolangiz:\n{link}\n\n"
                     "Uni doʻstlaringizga yoki chatlaringizga yuboring. Havola orqali kirib, botdan foydalana "
                     "boshlagan har bir kishi sizga hisoblanadi.\n\n👥 Havolangiz orqali kelganlar: <b>{n}</b>"),
        "ref_reward": ("\n\n🤖 <b>Mukofot:</b> har {friends} ta doʻst uchun — {days} kun bepul avtosavdo. "
                       "Keyingi mukofotgacha: {left}."),
        "ref_paid_reward": "\n💎 Doʻstingiz avtosavdoni toʻlasa — sizga yana {days} kun bepul.",
        "ref_bonus": ("\n\n🎉 Sizda <b>{days}</b> kun bepul avtosavdo bor. «🤖 Avtosavdo» boʻlimida hisobni ulang, "
                      "toʻlash shart emas."),
        "ref_share_text": ("🟡 Oltin (XAUUSD) boʻyicha bepul signallar, lot depozitingizga mos. "
                           "Men foydalanaman, sen ham qoʻshil:"),
        "ref_joined": "🎉 <b>{name}</b> havolangiz orqali qoʻshildi! Jami doʻstlar: <b>{n}</b>.",
        "ref_left": "\nYana {left} ta — va {days} kun bepul avtosavdo olasiz.",
        "ref_got_ext": "🎁 <b>Mukofot: +{days} kun avtosavdo.</b> Hisoblaringiz {until} gacha toʻlangan.",
        "ref_got_bonus": ("🎁 <b>Mukofot: +{days} kun avtosavdo.</b> Jami bepul kunlar: {total}. "
                          "«🤖 Avtosavdo» boʻlimida hisobni ulang, toʻlash shart emas."),
        "ref_friend_paid": "💎 Siz taklif qilgan doʻstingiz avtosavdoni uladi. Bizni tavsiya qilganingiz uchun rahmat!",
        "fn_connect1": '🤖 Bot siz uchun savdo qilishini xohlaysizmi? MT4/MT5 hisobingizni bir necha daqiqada ulang — signallar boʻyicha bitimlar oʻzi ochiladi va yopiladi.',
        "fn_connect2": '⏰ Eslatma: bot hisobingizda signallar boʻyicha bitimlarni oʻzi ochib-yopishi mumkin. Signallar bepul qoladi, avtosavdo — ixtiyoriy. Boshqa eslatmaymiz.',
        "fn_pay": '💳 Avtosavdo uchun toʻlovni boshladingiz, lekin yakunlamadingiz. Biror narsa chiqmagan boʻlsa, pastdagi tugmani bosing — bot yangi toʻlov yaratadi.',
        "share_win": "✅ Oltin XAUUSD signali #{id} {side} foyda bilan yopildi: +{pips} pips. Signallar bepul:",
    },
}
for _lang, _texts in REF_TEXTS.items():
    TEXTS[_lang].update(_texts)

# ── разбор графика по скриншоту (goldbot/chart_vision.py) ────────────────────
CHART_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "btn_chart": "📷 Разбор графика",
        "chart_hint": ("📷 <b>Разбор графика по скриншоту</b>\n\nПришлите скриншот своего графика (MT4/MT5, TradingView). "
                       "Бот посмотрит его вместе со своими данными и ответит: тренд, уровни, где вход и стоп "
                       "и стоит ли входить сейчас.\n\nМожно добавить подпись с вопросом, например: "
                       "«хочу купить, где стоп?».\n\n🎁 Бесплатно разборов в день: {limit}."),
        "chart_hint_admin": "\n\n👑 У вас без лимита.",
        "chart_wait": "🔎 Смотрю ваш график…",
        "chart_head": "📷 <b>Разбор вашего графика</b>",
        "chart_left": "🎁 Осталось разборов сегодня: {left} из {limit}.",
        "chart_limit": ("⏳ Лимит на сегодня исчерпан (разборов в день: {limit}). Новые разборы будут доступны завтра. "
                        "А пока посмотрите сигнал бота: «📊 Сигнал»."),
        "chart_off": "📷 Разбор графика сейчас недоступен, попробуйте позже.",
        "chart_fail": "⚠️ Не получилось разобрать картинку. Попробуйте ещё раз или пришлите скриншот почётче.",
        "chart_busy": "⏳ Предыдущий разбор ещё готовится, подождите немного.",
        "chart_disclaimer": "<i>Это не финансовый совет. Решение о сделке принимаете вы.</i>",
    },
    "en": {
        "btn_chart": "📷 Chart check",
        "chart_hint": ("📷 <b>Chart check by screenshot</b>\n\nSend a screenshot of your chart (MT4/MT5, TradingView). "
                       "The bot will look at it together with its own data and tell you the trend, the levels, "
                       "where to enter and put the stop, and whether to enter now.\n\nYou can add a caption with a "
                       "question, for example: “I want to buy, where is the stop?”.\n\n🎁 Free: {limit} checks a day."),
        "chart_hint_admin": "\n\n👑 No limit for you.",
        "chart_wait": "🔎 Looking at your chart…",
        "chart_head": "📷 <b>Your chart check</b>",
        "chart_left": "🎁 Checks left today: {left} of {limit}.",
        "chart_limit": ("⏳ Today's limit is used up ({limit} checks a day). New checks will be available tomorrow. "
                        "Meanwhile, see the bot's signal: «📊 Signal»."),
        "chart_off": "📷 Chart check is not available right now, please try later.",
        "chart_fail": "⚠️ Could not analyze the picture. Try again or send a clearer screenshot.",
        "chart_busy": "⏳ The previous check is still in progress, please wait a little.",
        "chart_disclaimer": "<i>This is not financial advice. The trading decision is yours.</i>",
    },
    "uz": {
        "btn_chart": "📷 Grafik tahlili",
        "chart_hint": ("📷 <b>Skrinshot boʻyicha grafik tahlili</b>\n\nGrafigingiz skrinshotini yuboring (MT4/MT5, "
                       "TradingView). Bot uni oʻz maʼlumotlari bilan birga koʻrib chiqadi va javob beradi: trend, "
                       "darajalar, qayerda kirish va stop, hozir kirish kerakmi.\n\nSavol bilan izoh qoʻshish mumkin, "
                       "masalan: «sotib olmoqchiman, stop qayerda?».\n\n🎁 Bepul: kuniga {limit} ta tahlil."),
        "chart_hint_admin": "\n\n👑 Siz uchun cheklov yoʻq.",
        "chart_wait": "🔎 Grafigingizni koʻryapman…",
        "chart_head": "📷 <b>Grafigingiz tahlili</b>",
        "chart_left": "🎁 Bugun qolgan tahlillar: {left} / {limit}.",
        "chart_limit": ("⏳ Bugungi limit tugadi (kuniga {limit} ta tahlil). Yangi tahlillar ertaga boʻladi. "
                        "Hozircha bot signalini koʻring: «📊 Signal»."),
        "chart_off": "📷 Grafik tahlili hozircha mavjud emas, keyinroq urinib koʻring.",
        "chart_fail": "⚠️ Rasmni tahlil qilib boʻlmadi. Qayta urinib koʻring yoki aniqroq skrinshot yuboring.",
        "chart_busy": "⏳ Oldingi tahlil hali tayyorlanmoqda, biroz kuting.",
        "chart_disclaimer": "<i>Bu moliyaviy maslahat emas. Bitim boʻyicha qarorni siz qabul qilasiz.</i>",
    },
}
for _lang, _texts in CHART_TEXTS.items():
    TEXTS[_lang].update(_texts)


# ── оплата автоторговли в USDT TRC20 (goldbot/usdt.py) ────────────────────────
USDT_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "usdt_ref_discount": "\n\n🎁 Ваша скидка {pct}% за {friends}+ приглашённых друзей (без скидки {full} USDT).",
        "ref_discount": "\n🏷 Пригласите {friends} друзей — скидка {pct}% на автоторговлю навсегда. Осталось: {left}.",
        "ref_discount_on": "\n🏷 У вас скидка <b>{pct}%</b> на автоторговлю за приглашённых друзей!",
        "at_price_usdt": "💳 Стоимость автоторговли: <b>{price} USDT</b> за {days} дней. Оплата в USDT, сеть TRON (TRC20).",
        "usdt_offer": ("💵 <b>Оплата в USDT (TRC20)</b>\n\n{price} USDT за {days} дней. Нажмите кнопку — бот даст адрес "
                       "и точную сумму. После перевода бот сам найдёт его в блокчейне и включит автоторговлю."),
        "btn_usdt": "💵 Оплатить USDT (TRC20)",
        "usdt_order": ("💵 <b>Оплата автоторговли: {days} дней</b>\n\n"
                       "К нам должно прийти: <code>{amount}</code> USDT\n"
                       "Сеть: <b>TRON (TRC20)</b>. Адрес:\n<code>{wallet}</code>\n\n"
                       "💡 Биржа берёт комиссию за вывод, поэтому вписывать нужно чуть больше. "
                       "<b>Нажмите ниже, откуда переводите</b> — бот скажет точную сумму с комиссией.\n\n"
                       "⏳ Заявка действует до <b>{until}</b>.\n"
                       "✅ Бот сам найдёт перевод в блокчейне и включит автоторговлю за 1–3 минуты. Если пришло "
                       "чуть меньше или больше (до {tol} USDT) — тоже засчитается.\n"
                       "🔎 Если бот не нашёл перевод, пришлите сюда его TxID (хеш транзакции из истории вывода).\n\n"
                       "⚠️ Только USDT и только сеть TRC20."),
        "usdt_fee": ("🏦 <b>{name}</b>: в поле суммы впишите\n<code>{send}</code> USDT\n\n"
                     "{name} возьмёт около {fee} USDT комиссии, к нам придёт {amount}. Сеть — TRC20, адрес:\n<code>{wallet}</code>"),
        "usdt_fee_wallet": ("👛 <b>{name}</b>: впишите\n<code>{send}</code> USDT\n\n"
                            "Комиссию сеть возьмёт в TRX, держите на кошельке немного TRX. Адрес:\n<code>{wallet}</code>"),
        "usdt_tx_noorder": "Нет открытой заявки на оплату. Создайте её: 🤖 Автоторговля → оплатить.",
        "usdt_tx_used": "Этот перевод уже засчитан.",
        "usdt_tx_notfound": ("Перевод с таким TxID пока не найден на нашем кошельке. Проверьте, что это USDT в сети "
                             "TRC20 на наш адрес, и пришлите ещё раз через пару минут."),
        "usdt_tx_small": "Сумма перевода меньше нужной больше чем на {tol} USDT. Напишите администратору.",
        "usdt_tx_other": "Этот перевод совпадает с заявкой другого подписчика, поэтому автоматически не засчитан. Напишите администратору, он проверит.",
        "usdt_tx_error": "Не получилось проверить перевод, попробуйте через минуту.",
        "btn_usdt_check": "🔄 Я оплатил — проверить",
        "btn_usdt_cancel": "❌ Отменить",
        "usdt_busy": "⏳ Сейчас много открытых заявок на оплату. Попробуйте через несколько минут.",
        "usdt_expired": ("⌛️ Заявка на оплату {amount} USDT закрыта: перевод не пришёл вовремя. Если вы уже перевели — "
                         "бот засчитает перевод, как только он подтвердится (или пришлите сюда его TxID). Новая заявка: 🤖 Автоторговля."),
        "usdt_off": "Оплата USDT сейчас недоступна.",
        "usdt_found": "✅ Оплата найдена, автоторговля оплачена!",
        "usdt_not_yet": ("Перевод пока не найден. Обычно он появляется через 1–3 минуты после отправки. Бот проверяет "
                         "сам и сразу напишет, когда деньги придут."),
        "usdt_closed": "Эта заявка уже закрыта.",
        "usdt_cancelled": "Заявка отменена.",
    },
    "en": {
        "usdt_ref_discount": "\n\n🎁 Your {pct}% discount for {friends}+ invited friends (full price {full} USDT).",
        "ref_discount": "\n🏷 Invite {friends} friends and get {pct}% off auto trading for good. Left: {left}.",
        "ref_discount_on": "\n🏷 You have a <b>{pct}%</b> auto trading discount for inviting friends!",
        "at_price_usdt": "💳 Auto trading price: <b>{price} USDT</b> for {days} days. Paid in USDT on the TRON network (TRC20).",
        "usdt_offer": ("💵 <b>Pay with USDT (TRC20)</b>\n\n{price} USDT for {days} days. Tap the button and the bot will "
                       "give you the address and the exact amount. After the transfer the bot finds it on the "
                       "blockchain and turns auto trading on by itself."),
        "btn_usdt": "💵 Pay with USDT (TRC20)",
        "usdt_order": ("💵 <b>Auto trading payment: {days} days</b>\n\n"
                       "We must receive: <code>{amount}</code> USDT\n"
                       "Network: <b>TRON (TRC20)</b>. Address:\n<code>{wallet}</code>\n\n"
                       "💡 Exchanges charge a withdrawal fee, so you need to enter a bit more. "
                       "<b>Tap below where you send from</b> and the bot will tell you the exact amount with the fee.\n\n"
                       "⏳ This request is valid until <b>{until}</b>.\n"
                       "✅ The bot finds the transfer on the blockchain and turns auto trading on in 1–3 minutes. "
                       "If a little less or more arrives (up to {tol} USDT), it still counts.\n"
                       "🔎 If the bot doesn't find it, send the TxID (transaction hash from your withdrawal history) here.\n\n"
                       "⚠️ USDT only, TRC20 network only."),
        "usdt_fee": ("🏦 <b>{name}</b>: enter this amount\n<code>{send}</code> USDT\n\n"
                     "{name} takes about {fee} USDT fee, we receive {amount}. Network TRC20, address:\n<code>{wallet}</code>"),
        "usdt_fee_wallet": ("👛 <b>{name}</b>: enter\n<code>{send}</code> USDT\n\n"
                            "The network fee is paid in TRX, keep a little TRX in the wallet. Address:\n<code>{wallet}</code>"),
        "usdt_tx_noorder": "You have no open payment request. Create one: 🤖 Auto trading → pay.",
        "usdt_tx_used": "This transfer has already been counted.",
        "usdt_tx_notfound": ("No transfer with this TxID on our wallet yet. Check it's USDT on TRC20 to our address and "
                             "send it again in a couple of minutes."),
        "usdt_tx_small": "The amount is short by more than {tol} USDT. Please message the admin.",
        "usdt_tx_other": "This transfer matches another subscriber's order, so it was not credited automatically. Please message the admin to check it.",
        "usdt_tx_error": "Could not check the transfer, try again in a minute.",
        "btn_usdt_check": "🔄 I've paid — check",
        "btn_usdt_cancel": "❌ Cancel",
        "usdt_busy": "⏳ Too many open payment requests right now. Please try again in a few minutes.",
        "usdt_expired": ("⌛️ The request to pay {amount} USDT is closed: the transfer did not arrive in time. If you have "
                         "already paid, the bot will still credit it once it is confirmed (or send its TxID here). New request: 🤖 Auto trading."),
        "usdt_off": "USDT payment is not available right now.",
        "usdt_found": "✅ Payment found, auto trading is paid!",
        "usdt_not_yet": ("The transfer is not found yet. It usually shows up 1–3 minutes after sending. The bot keeps "
                         "checking and will message you as soon as it arrives."),
        "usdt_closed": "This request is already closed.",
        "usdt_cancelled": "Request cancelled.",
    },
    "uz": {
        "usdt_ref_discount": "\n\n🎁 {friends}+ taklif qilingan doʻst uchun {pct}% chegirmangiz (chegirmasiz {full} USDT).",
        "ref_discount": "\n🏷 {friends} ta doʻst taklif qiling — avtosavdoga doimiy {pct}% chegirma. Qoldi: {left}.",
        "ref_discount_on": "\n🏷 Doʻstlarni taklif qilganingiz uchun avtosavdoga <b>{pct}%</b> chegirmangiz bor!",
        "at_price_usdt": "💳 Avtosavdo narxi: <b>{price} USDT</b> — {days} kunga. Toʻlov USDT, TRON tarmogʻi (TRC20).",
        "usdt_offer": ("💵 <b>USDT (TRC20) bilan toʻlash</b>\n\n{price} USDT — {days} kunga. Tugmani bosing — bot manzil va "
                       "aniq summani beradi. Oʻtkazmadan soʻng bot uni blokcheynda oʻzi topadi va avtosavdoni yoqadi."),
        "btn_usdt": "💵 USDT (TRC20) bilan toʻlash",
        "usdt_order": ("💵 <b>Avtosavdo toʻlovi: {days} kun</b>\n\n"
                       "Bizga kelishi kerak: <code>{amount}</code> USDT\n"
                       "Tarmoq: <b>TRON (TRC20)</b>. Manzil:\n<code>{wallet}</code>\n\n"
                       "💡 Birja chiqarish uchun komissiya oladi, shuning uchun biroz koʻproq yozish kerak. "
                       "<b>Quyida qayerdan oʻtkazayotganingizni bosing</b> — bot komissiya bilan aniq summani aytadi.\n\n"
                       "⏳ Ariza <b>{until}</b> gacha amal qiladi.\n"
                       "✅ Bot oʻtkazmani blokcheynda oʻzi topadi va 1–3 daqiqada avtosavdoni yoqadi. Biroz kam yoki "
                       "koʻp kelsa ({tol} USDT gacha) — baribir hisoblanadi.\n"
                       "🔎 Bot topmasa, bu yerga TxID (chiqarish tarixidagi tranzaksiya xeshi) yuboring.\n\n"
                       "⚠️ Faqat USDT va faqat TRC20 tarmogʻi."),
        "usdt_fee": ("🏦 <b>{name}</b>: summa maydoniga yozing\n<code>{send}</code> USDT\n\n"
                     "{name} taxminan {fee} USDT komissiya oladi, bizga {amount} keladi. Tarmoq TRC20, manzil:\n<code>{wallet}</code>"),
        "usdt_fee_wallet": ("👛 <b>{name}</b>: yozing\n<code>{send}</code> USDT\n\n"
                            "Tarmoq komissiyasi TRX bilan olinadi, hamyonda biroz TRX saqlang. Manzil:\n<code>{wallet}</code>"),
        "usdt_tx_noorder": "Ochiq toʻlov arizasi yoʻq. Yarating: 🤖 Avtosavdo → toʻlash.",
        "usdt_tx_used": "Bu oʻtkazma allaqachon hisoblangan.",
        "usdt_tx_notfound": ("Bu TxID bilan oʻtkazma hamyonimizda hali topilmadi. TRC20 tarmogʻida USDT ekanini va "
                             "manzil toʻgʻriligini tekshiring, bir necha daqiqadan soʻng qayta yuboring."),
        "usdt_tx_small": "Summa kerakligidan {tol} USDT dan koʻproq kam. Administratorga yozing.",
        "usdt_tx_other": "Bu oʻtkazma boshqa obunachining buyurtmasiga mos keladi, shuning uchun avtomatik hisoblanmadi. Administratorga yozing, u tekshiradi.",
        "usdt_tx_error": "Oʻtkazmani tekshirib boʻlmadi, bir daqiqadan soʻng urinib koʻring.",
        "btn_usdt_check": "🔄 Toʻladim — tekshirish",
        "btn_usdt_cancel": "❌ Bekor qilish",
        "usdt_busy": "⏳ Hozir ochiq arizalar juda koʻp. Bir necha daqiqadan soʻng urinib koʻring.",
        "usdt_expired": ("⌛️ {amount} USDT toʻlov arizasi yopildi: oʻtkazma oʻz vaqtida kelmadi. Agar allaqachon "
                         "oʻtkazgan boʻlsangiz, bot uni tasdiqlangach hisoblaydi (yoki bu yerga TxID yuboring). Yangi ariza: 🤖 Avtosavdo."),
        "usdt_off": "USDT bilan toʻlov hozircha mavjud emas.",
        "usdt_found": "✅ Toʻlov topildi, avtosavdo toʻlandi!",
        "usdt_not_yet": ("Oʻtkazma hali topilmadi. Odatda u yuborilgandan 1–3 daqiqa soʻng koʻrinadi. Bot oʻzi "
                         "tekshiradi va pul kelishi bilan darhol yozadi."),
        "usdt_closed": "Bu ariza allaqachon yopilgan.",
        "usdt_cancelled": "Ariza bekor qilindi.",
    },
}
for _lang, _texts in USDT_TEXTS.items():
    TEXTS[_lang].update(_texts)


# ── выбор риска на сделку для своего счёта автоторговли ─────────────────────
RISK_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "btn_risk_acc": "⚖️ Риск {risk}% · {login}",
        "btn_back": "⬅️ Назад",
        "risk_low": "🛡 Спокойный",
        "risk_mid": "⚖️ Обычный",
        "risk_high": "🔥 Смелый",
        "at_risk_line": "{name} — {risk}% (на счёте $10 000 стоп ≈ −${usd})",
        "at_risk_ask": "⚖️ <b>Риск на сделку · счёт {login}</b>\n\nСейчас: <b>{risk}%</b> от средств.\n\n{examples}\n\n"
                       "Больше риск — больше прибыль в хорошие месяцы, но и просадки глубже. "
                       "Тейк, стоп и сигналы те же, меняется только лот.",
        "at_risk_set": "✅ Счёт <b>{login}</b>: риск {name} <b>{risk}%</b> на сделку. Действует со следующего сигнала.",
        "at_risk_high_note": "\n\n⚠️ Смелый риск: серия стопов уменьшит депозит быстрее. "
                             "Выбирайте его, только если готовы к просадке 40–60 %.",
    },
    "en": {
        "btn_risk_acc": "⚖️ Risk {risk}% · {login}",
        "btn_back": "⬅️ Back",
        "risk_low": "🛡 Calm",
        "risk_mid": "⚖️ Normal",
        "risk_high": "🔥 Bold",
        "at_risk_line": "{name} — {risk}% (on a $10,000 account a stop ≈ −${usd})",
        "at_risk_ask": "⚖️ <b>Risk per trade · account {login}</b>\n\nNow: <b>{risk}%</b> of equity.\n\n{examples}\n\n"
                       "Higher risk means more profit in good months, but deeper drawdowns. "
                       "Take profit, stop and signals stay the same; only the lot size changes.",
        "at_risk_set": "✅ Account <b>{login}</b>: {name} risk <b>{risk}%</b> per trade. Applies from the next signal.",
        "at_risk_high_note": "\n\n⚠️ Bold risk: a run of stops shrinks the deposit faster. "
                             "Choose it only if you can accept a 40–60% drawdown.",
    },
    "uz": {
        "btn_risk_acc": "⚖️ Xavf {risk}% · {login}",
        "btn_back": "⬅️ Orqaga",
        "risk_low": "🛡 Ehtiyotkor",
        "risk_mid": "⚖️ Oddiy",
        "risk_high": "🔥 Dadil",
        "at_risk_line": "{name} — {risk}% ($10 000 hisobda stop ≈ −${usd})",
        "at_risk_ask": "⚖️ <b>Bitta savdoga xavf · hisob {login}</b>\n\nHozir: <b>{risk}%</b> mablagʻdan.\n\n{examples}\n\n"
                       "Xavf katta boʻlsa, yaxshi oylarda foyda koʻproq, lekin pasayishlar ham chuqurroq. "
                       "Take, stop va signallar oʻsha-oʻsha, faqat lot oʻzgaradi.",
        "at_risk_set": "✅ Hisob <b>{login}</b>: {name} xavf <b>{risk}%</b> har savdoga. Keyingi signaldan amal qiladi.",
        "at_risk_high_note": "\n\n⚠️ Dadil xavf: ketma-ket stoplar depozitni tezroq kamaytiradi. "
                             "Faqat 40–60 % pasayishga tayyor boʻlsangiz tanlang.",
    },
}
for _lang, _texts in RISK_TEXTS.items():
    TEXTS[_lang].update(_texts)


# ── режим «🚀 Разгон» обычного счёта (reports/boost_research.md) ─────────────
BOOST_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "at_boost_btn_off": "🚀 Разгон: выкл · {login}",
        "at_boost_btn_on": "🚀 Разгон: ВКЛ ✅ · {login}",
        "at_boost_line": "\n🚀 Разгон: начало {start} {cur} → цель {goal} {cur}",
        "at_boost_on": "🚀 <b>Разгон включён · счёт {login}</b>\n\n"
                       "• Риск <b>{risk}%</b> на сделку, лот растёт вместе с депозитом\n"
                       "• Не больше {n} сделок сразу\n"
                       "• Цель: <b>{start} → {goal} {cur}</b> (×{x}) — дальше разгон выключится сам\n"
                       "• Защита: баланс {stop} {cur} (−{pct}%) — разгон тоже выключится\n\n"
                       "По истории 2024–2026 гг. так депозит вырастал в 10 раз примерно в 8 запусках из 10, "
                       "в среднем за 5–6 месяцев; примерно в 1 из 20 раньше срабатывала защита −50 %. "
                       "Риск выше 2 % проверили: ×10 бывает реже, а слив чаще, поэтому разгон идёт на 2 %. "
                       "Прошлые результаты не гарантируют будущих.\n\nВыключить — та же кнопка.",
        "at_boost_small": "\n\n⚠️ <b>Маленький депозит на обычном счёте.</b> Самый маленький лот 0.01 при обычном "
                          "стопе ≈ <b>{risk}%</b> счёта за сделку — это намного больше нормы, на истории такой "
                          "депозит падал вдвое примерно в половине запусков. Для разгона $100 откройте "
                          "<b>центовый счёт</b> (Exness Standard Cent и т.п.): там лот можно считать точно.",
        "at_boost_off": "Разгон на счёте <b>{login}</b> выключен. Риск снова <b>{risk}%</b> на сделку.",
        "at_boost_nobal": "Не получилось узнать баланс счёта <b>{login}</b>. Попробуйте ещё раз через минуту.",
        "at_boost_goal": "🎉 <b>Цель разгона достигнута · счёт {login}</b>\n\n{start} → <b>{balance} {cur}</b> "
                         "(×{x}). Разгон выключен, дальше обычный риск. Хотите ещё — включите снова.",
        "at_boost_stop": "🛡 <b>Защита разгона · счёт {login}</b>\n\nБаланс {balance} {cur} (начало {start}). "
                         "Разгон выключен, дальше обычный риск.",
        "at_e_boost_max": "в разгоне уже открыто {n} сделки, новую бот не открывает",
    },
    "en": {
        "at_boost_btn_off": "🚀 Boost: off · {login}",
        "at_boost_btn_on": "🚀 Boost: ON ✅ · {login}",
        "at_boost_line": "\n🚀 Boost: start {start} {cur} → goal {goal} {cur}",
        "at_boost_on": "🚀 <b>Boost is on · account {login}</b>\n\n"
                       "• Risk <b>{risk}%</b> per trade, the lot grows with the deposit\n"
                       "• At most {n} trades at once\n"
                       "• Goal: <b>{start} → {goal} {cur}</b> (×{x}), then boost turns off by itself\n"
                       "• Protection: at a balance of {stop} {cur} (−{pct}%) boost also turns off\n\n"
                       "On 2024–2026 history this grew the deposit 10× in about 8 runs out of 10, "
                       "in 5–6 months on average; in about 1 run in 20 the −50% protection came first. "
                       "We tested risk above 2%: 10× happens less often and blow-ups more often, so boost uses 2%. "
                       "Past results do not guarantee future ones.\n\nTo turn it off, tap the same button.",
        "at_boost_small": "\n\n⚠️ <b>Small deposit on a standard account.</b> The smallest lot 0.01 with a usual "
                          "stop ≈ <b>{risk}%</b> of the account per trade, far above normal; on history such a "
                          "deposit halved in about half of the runs. To boost $100, open a <b>cent account</b> "
                          "(Exness Standard Cent etc.): there the lot can be sized exactly.",
        "at_boost_off": "Boost on account <b>{login}</b> is off. Risk is back to <b>{risk}%</b> per trade.",
        "at_boost_nobal": "Could not get the balance of account <b>{login}</b>. Please try again in a minute.",
        "at_boost_goal": "🎉 <b>Boost goal reached · account {login}</b>\n\n{start} → <b>{balance} {cur}</b> "
                         "(×{x}). Boost is off, normal risk from now on. Want more? Turn it on again.",
        "at_boost_stop": "🛡 <b>Boost protection · account {login}</b>\n\nBalance {balance} {cur} (start {start}). "
                         "Boost is off, normal risk from now on.",
        "at_e_boost_max": "boost already has {n} trades open, the bot does not open a new one",
    },
    "uz": {
        "at_boost_btn_off": "🚀 Tezlashtirish: oʻchiq · {login}",
        "at_boost_btn_on": "🚀 Tezlashtirish: YONIQ ✅ · {login}",
        "at_boost_line": "\n🚀 Tezlashtirish: boshlanish {start} {cur} → maqsad {goal} {cur}",
        "at_boost_on": "🚀 <b>Tezlashtirish yoqildi · hisob {login}</b>\n\n"
                       "• Har savdoga <b>{risk}%</b> xavf, lot depozit bilan birga oʻsadi\n"
                       "• Bir vaqtda {n} tadan ortiq savdo yoʻq\n"
                       "• Maqsad: <b>{start} → {goal} {cur}</b> (×{x}), keyin oʻzi oʻchadi\n"
                       "• Himoya: balans {stop} {cur} (−{pct}%) boʻlsa ham oʻchadi\n\n"
                       "2024–2026 tarixida depozit 10 baravar taxminan 10 ta urinishdan 8 tasida oʻsgan, "
                       "oʻrtacha 5–6 oyda; taxminan 20 tadan 1 tasida avval −50 % himoya ishlagan. "
                       "2 % dan yuqori xavf tekshirildi: ×10 kamroq, yoʻqotish koʻproq, shuning uchun 2 %. "
                       "Oʻtgan natijalar kelajakni kafolatlamaydi.\n\nOʻchirish uchun oʻsha tugmani bosing.",
        "at_boost_small": "\n\n⚠️ <b>Oddiy hisobda kichik depozit.</b> Eng kichik lot 0.01 oddiy stopda ≈ "
                          "<b>{risk}%</b> hisobni xavf ostiga qoʻyadi, bu me'yordan ancha koʻp; tarixda bunday depozit "
                          "taxminan yarim urinishda ikki baravar kamaygan. $100 ni tezlashtirish uchun "
                          "<b>sentli hisob</b> oching (Exness Standard Cent va h.k.): u yerda lot aniq hisoblanadi.",
        "at_boost_off": "<b>{login}</b> hisobida tezlashtirish oʻchirildi. Xavf yana <b>{risk}%</b>.",
        "at_boost_nobal": "<b>{login}</b> hisobi balansini bilib boʻlmadi. Bir daqiqadan keyin qayta urinib koʻring.",
        "at_boost_goal": "🎉 <b>Tezlashtirish maqsadiga yetildi · hisob {login}</b>\n\n{start} → "
                         "<b>{balance} {cur}</b> (×{x}). Tezlashtirish oʻchdi, endi oddiy xavf. Yana xohlasangiz — qayta yoqing.",
        "at_boost_stop": "🛡 <b>Tezlashtirish himoyasi · hisob {login}</b>\n\nBalans {balance} {cur} "
                         "(boshlanish {start}). Tezlashtirish oʻchdi, endi oddiy xavf.",
        "at_e_boost_max": "tezlashtirishda allaqachon {n} ta savdo ochiq, bot yangisini ochmaydi",
    },
}
for _lang, _texts in BOOST_TEXTS.items():
    TEXTS[_lang].update(_texts)

# оповещения о цене (goldbot/price_alerts.py)
ALERT_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "btn_alert": "🔔 Оповещение о цене",
        "alert_ask": "🔔 <b>Оповещение о цене</b>\n\nЗолото сейчас: <b>{price}</b>\n\n"
                     "Напишите цену, например <code>{example}</code>, и я сообщу, когда золото до неё дойдёт.{list}",
        "alert_list": "\n\n<b>Ваши оповещения:</b>\n{items}",
        "alert_item_up": "⬆️ {price}",
        "alert_item_down": "⬇️ {price}",
        "alert_set_up": "✅ Сообщу, когда золото вырастет до <b>{price}</b> (сейчас {now}).",
        "alert_set_down": "✅ Сообщу, когда золото упадёт до <b>{price}</b> (сейчас {now}).",
        "alert_hit": "🔔 <b>Золото дошло до {price}!</b>\n\n💰 Цена сейчас: <b>{now}</b>",
        "alert_bad": "Не понял цену. Напишите число не дальше 25 % от текущей цены, например <code>{example}</code>.",
        "alert_max": "У вас уже {n} оповещений — это максимум. Удалите одно, чтобы добавить новое.",
        "alert_deleted": "🗑 Оповещение {price} удалено.",
        "alert_no_price": "Цена пока недоступна, попробуйте через минуту.",
    },
    "en": {
        "btn_alert": "🔔 Price alert",
        "alert_ask": "🔔 <b>Price alert</b>\n\nGold now: <b>{price}</b>\n\n"
                     "Send a price, for example <code>{example}</code>, and I'll tell you when gold gets there.{list}",
        "alert_list": "\n\n<b>Your alerts:</b>\n{items}",
        "alert_item_up": "⬆️ {price}",
        "alert_item_down": "⬇️ {price}",
        "alert_set_up": "✅ I'll tell you when gold rises to <b>{price}</b> (now {now}).",
        "alert_set_down": "✅ I'll tell you when gold falls to <b>{price}</b> (now {now}).",
        "alert_hit": "🔔 <b>Gold reached {price}!</b>\n\n💰 Price now: <b>{now}</b>",
        "alert_bad": "I didn't get the price. Send a number within 25% of the current price, for example <code>{example}</code>.",
        "alert_max": "You already have {n} alerts, the maximum. Delete one to add a new one.",
        "alert_deleted": "🗑 Alert {price} deleted.",
        "alert_no_price": "The price isn't available yet, try again in a minute.",
    },
    "uz": {
        "btn_alert": "🔔 Narx haqida xabar",
        "alert_ask": "🔔 <b>Narx haqida xabar</b>\n\nOltin hozir: <b>{price}</b>\n\n"
                     "Narxni yozing, masalan <code>{example}</code>, oltin unga yetganda xabar beraman.{list}",
        "alert_list": "\n\n<b>Sizning xabarlaringiz:</b>\n{items}",
        "alert_item_up": "⬆️ {price}",
        "alert_item_down": "⬇️ {price}",
        "alert_set_up": "✅ Oltin <b>{price}</b> gacha koʻtarilganda xabar beraman (hozir {now}).",
        "alert_set_down": "✅ Oltin <b>{price}</b> gacha tushganda xabar beraman (hozir {now}).",
        "alert_hit": "🔔 <b>Oltin {price} ga yetdi!</b>\n\n💰 Hozirgi narx: <b>{now}</b>",
        "alert_bad": "Narxni tushunmadim. Hozirgi narxdan 25 % dan uzoq boʻlmagan son yozing, masalan <code>{example}</code>.",
        "alert_max": "Sizda allaqachon {n} ta xabar bor — bu maksimum. Yangisini qoʻshish uchun bittasini oʻchiring.",
        "alert_deleted": "🗑 {price} xabari oʻchirildi.",
        "alert_no_price": "Narx hozircha mavjud emas, bir daqiqadan soʻng urinib koʻring.",
    },
}
for _lang, _texts in ALERT_TEXTS.items():
    TEXTS[_lang].update(_texts)

# оплата через @CryptoBot (goldbot/cryptobot.py)
CB_TEXTS: dict[str, dict[str, str]] = {
    "ru": {"usdt_cb_btn": "💎 Оплатить в CryptoBot — 1 касание",
           "usdt_cb_hint": "⚡️ <b>Быстрее всего — кнопка «Оплатить в CryptoBot» ниже:</b> оплата прямо в Telegram, "
                           "без копирования адреса. Автоторговля включится сама через 1–2 минуты.\n\nИли переводом на адрес:\n\n"},
    "en": {"usdt_cb_btn": "💎 Pay in CryptoBot — 1 tap",
           "usdt_cb_hint": "⚡️ <b>Fastest: the «Pay in CryptoBot» button below</b> pays right inside Telegram, "
                           "no address to copy. Auto trading turns on by itself in 1–2 minutes.\n\nOr transfer to the address:\n\n"},
    "uz": {"usdt_cb_btn": "💎 CryptoBot orqali toʻlash — 1 bosish",
           "usdt_cb_hint": "⚡️ <b>Eng tezi — pastdagi «CryptoBot orqali toʻlash» tugmasi:</b> toʻlov toʻgʻridan-toʻgʻri Telegramda, "
                           "manzilni nusxalash shart emas. Avtosavdo 1–2 daqiqada oʻzi yoqiladi.\n\nYoki manzilga oʻtkazma:\n\n"},
}
for _lang, _texts in CB_TEXTS.items():
    TEXTS[_lang].update(_texts)

# конкурс приглашений месяца
CONTEST_TEXTS: dict[str, dict[str, str]] = {'ru': {'contest_head': '\n\n🏆 <b>Конкурс месяца</b>\nКто пригласит больше всех друзей до {date}, получит дни автоторговли бесплатно: {prizes} (от {min} друзей).',
        'contest_row': '{place} {name} — {n}',
        'contest_none': 'Пока никого — станьте первым!',
        'contest_you': '\n\n👤 Вы: <b>{place}</b> место, {n} друзей в этом месяце.',
        'contest_won': '🏆 <b>Вы заняли {place} место в конкурсе приглашений!</b> Друзей за месяц: {n}. Спасибо!',
        'contest_off': 'Конкурс сейчас не проводится.'},
 'en': {'contest_head': '\n\n🏆 <b>Monthly contest</b>\nInvite the most friends before {date} and get free auto trading days: {prizes} (from {min} friends).',
        'contest_row': '{place} {name} — {n}',
        'contest_none': 'Nobody yet — be the first!',
        'contest_you': '\n\n👤 You: place <b>{place}</b>, {n} friends this month.',
        'contest_won': '🏆 <b>You took place {place} in the invite contest!</b> Friends this month: {n}. Thank you!',
        'contest_off': 'There is no contest right now.'},
 'uz': {'contest_head': '\n\n🏆 <b>Oy tanlovi</b>\n{date} gacha eng koʻp doʻst taklif qilganlar bepul avtosavdo kunlarini oladi: {prizes} ({min} doʻstdan).',
        'contest_row': '{place} {name} — {n}',
        'contest_none': 'Hozircha hech kim yoʻq — birinchi boʻling!',
        'contest_you': '\n\n👤 Siz: <b>{place}</b>-oʻrin, bu oy {n} doʻst.',
        'contest_won': '🏆 <b>Siz taklif tanlovida {place}-oʻrinni egalladingiz!</b> Oy davomida doʻstlar: {n}. Rahmat!',
        'contest_off': 'Hozir tanlov oʻtkazilmayapti.'}}
for _lang, _texts in CONTEST_TEXTS.items():
    TEXTS[_lang].update(_texts)

# оплата через @xRocket (goldbot/xrocket.py)
XR_TEXTS: dict[str, dict[str, str]] = {
    "ru": {"usdt_xr_btn": "🚀 Оплатить в xRocket — 1 касание",
           "usdt_xr_hint": "⚡️ <b>Быстрее всего — кнопка «Оплатить в xRocket» ниже:</b> оплата прямо в Telegram, "
                           "без копирования адреса. Автоторговля включится сама через 1–2 минуты.\n\nИли переводом на адрес:\n\n",
           "usdt_pay_hint": "⚡️ <b>Быстрее всего — кнопка оплаты ниже:</b> оплата прямо в Telegram, "
                            "без копирования адреса. Автоторговля включится сама через 1–2 минуты.\n\nИли переводом на адрес:\n\n"},
    "en": {"usdt_xr_btn": "🚀 Pay in xRocket — 1 tap",
           "usdt_xr_hint": "⚡️ <b>Fastest: the «Pay in xRocket» button below</b> pays right inside Telegram, "
                           "no address to copy. Auto trading turns on by itself in 1–2 minutes.\n\nOr transfer to the address:\n\n",
           "usdt_pay_hint": "⚡️ <b>Fastest: a pay button below</b> pays right inside Telegram, "
                            "no address to copy. Auto trading turns on by itself in 1–2 minutes.\n\nOr transfer to the address:\n\n"},
    "uz": {"usdt_xr_btn": "🚀 xRocket orqali toʻlash — 1 bosish",
           "usdt_xr_hint": "⚡️ <b>Eng tezi — pastdagi «xRocket orqali toʻlash» tugmasi:</b> toʻlov toʻgʻridan-toʻgʻri Telegramda, "
                           "manzilni nusxalash shart emas. Avtosavdo 1–2 daqiqada oʻzi yoqiladi.\n\nYoki manzilga oʻtkazma:\n\n",
           "usdt_pay_hint": "⚡️ <b>Eng tezi — pastdagi toʻlov tugmasi:</b> toʻlov toʻgʻridan-toʻgʻri Telegramda, "
                            "manzilni nusxalash shart emas. Avtosavdo 1–2 daqiqada oʻzi yoqiladi.\n\nYoki manzilga oʻtkazma:\n\n"},
}
# заявка, когда есть счёт в одно касание: только кнопка оплаты, без адреса TRC20 и бирж
XR_TEXTS["ru"]["usdt_onetap_order"] = (
    "💵 <b>Оплата автоторговли: {days} дней</b>\n\nСумма: <b>{amount} USDT</b>\n\n"
    "👇 Нажмите кнопку оплаты ниже и выберите удобный способ: кошелёк в Telegram, другая криптовалюта или биржа.\n\n"
    "⏳ Счёт действует до <b>{until}</b>.\n✅ После оплаты бот сам включит автоторговлю за 1–2 минуты.")
XR_TEXTS["en"]["usdt_onetap_order"] = (
    "💵 <b>Auto trading payment: {days} days</b>\n\nAmount: <b>{amount} USDT</b>\n\n"
    "👇 Tap the pay button below and choose any way to pay: Telegram wallet, another crypto or an exchange.\n\n"
    "⏳ The invoice is valid until <b>{until}</b>.\n✅ After payment the bot turns on auto trading by itself in 1–2 minutes.")
XR_TEXTS["uz"]["usdt_onetap_order"] = (
    "💵 <b>Avtosavdo toʻlovi: {days} kun</b>\n\nSumma: <b>{amount} USDT</b>\n\n"
    "👇 Pastdagi toʻlov tugmasini bosing va qulay usulni tanlang: Telegramdagi hamyon, boshqa kriptovalyuta yoki birja.\n\n"
    "⏳ Hisob <b>{until}</b> gacha amal qiladi.\n✅ Toʻlovdan soʻng bot avtosavdoni 1–2 daqiqada oʻzi yoqadi.")
# включена оплата в одно касание (xRocket/CryptoBot): без упоминаний TRC20 и адреса
XR_TEXTS["ru"].update({
    "usdt_offer_onetap": ("💳 <b>Оплата автоторговли</b>\n\n{price} USDT за {days} дней. Нажмите «Оплатить» и выберите "
                          "удобный способ: кошелёк в Telegram, криптовалюта или биржа. После оплаты бот сам включит автоторговлю."),
    "usdt_price_onetap": "💳 Стоимость автоторговли: <b>{price} USDT</b> за {days} дней."})
XR_TEXTS["en"].update({
    "usdt_offer_onetap": ("💳 <b>Auto trading payment</b>\n\n{price} USDT for {days} days. Tap «Pay» and choose any way: "
                          "Telegram wallet, crypto or an exchange. After payment the bot turns on auto trading by itself."),
    "usdt_price_onetap": "💳 Auto trading price: <b>{price} USDT</b> for {days} days."})
XR_TEXTS["uz"].update({
    "usdt_offer_onetap": ("💳 <b>Avtosavdo toʻlovi</b>\n\n{price} USDT — {days} kunga. «Toʻlash» tugmasini bosing va qulay "
                          "usulni tanlang: Telegramdagi hamyon, kriptovalyuta yoki birja. Toʻlovdan soʻng bot avtosavdoni oʻzi yoqadi."),
    "usdt_price_onetap": "💳 Avtosavdo narxi: <b>{price} USDT</b> — {days} kunga."})
for _lang, _texts in XR_TEXTS.items():
    TEXTS[_lang].update(_texts)

# тексты новых функций (goldbot/texts_more.py); отзывы переведены на все языки
from .texts_more import MORE as _MORE, REVIEW_TEXTS as _RVT  # noqa: E402
for _lang, _texts in _MORE.items():
    TEXTS[_lang].update(_texts)
for _lang, _texts in _RVT.items():
    (TEXTS[_lang] if _lang in TEXTS else LOCALES[_lang].TEXTS).update(_texts)

# новые языки: свой перевод поверх языка-запаски (ru или en), чтобы у каждого языка были все ключи
for _code, _mod in LOCALES.items():
    TEXTS[_code] = {**TEXTS[_mod.FALLBACK], **_mod.TEXTS}

# кнопка «Оплатить» (оплата в одно касание) — на каждом языке
for _code, _txt in {
        "ru": "💳 Оплатить", "en": "💳 Pay", "uz": "💳 Toʻlash", "ar": "💳 ادفع", "az": "💳 Ödə", "de": "💳 Bezahlen",
        "es": "💳 Pagar", "fa": "💳 پرداخت", "fr": "💳 Payer", "hi": "💳 भुगतान करें", "id": "💳 Bayar",
        "kk": "💳 Төлеу", "ky": "💳 Төлөө", "pt": "💳 Pagar", "tg": "💳 Пардохт", "tk": "💳 Töle", "tr": "💳 Öde",
        "ur": "💳 ادائیگی کریں", "vi": "💳 Thanh toán"}.items():
    if _code in TEXTS:
        TEXTS[_code]["usdt_btn_onetap"] = _txt

# бот платный целиком (BOT_PRICE_USD) — экран оплаты, продление, доступ от админа
from .texts_paid import PAID as _PAID  # noqa: E402
for _code, _texts in _PAID.items():
    if _code in LOCALES:   # новые языки: перевод в своём модуле, как остальные их тексты
        LOCALES[_code].TEXTS.update(_texts)
    if _code in TEXTS:
        TEXTS[_code].update(_texts)

LANG_BUTTONS = tuple((code, TEXTS[code]["lang_name"]) for code in LANGS)
