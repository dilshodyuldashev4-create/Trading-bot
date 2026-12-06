"""Что нового в каждой версии бота — и рассылка об этом подписчикам.

КАК ДОБАВИТЬ НОВУЮ ВЕРСИЮ: допишите запись В НАЧАЛО списка RELEASES —
новый номер версии и по пунктам, что появилось, на каждом языке бота (ru, en, uz).
После `git pull` и `docker compose up -d --build` бот один раз пришлёт админу
готовое сообщение (логотип + список новинок) с кнопками «Отправить всем» /
«Не отправлять». Подписчики получат его только после нажатия «Отправить всем».
Отправить последнее обновление можно и позже: /admin → «🆕 Обновление».
Обычный перезапуск или падение бота не присылают предложение повторно, а одну
версию нельзя случайно разослать дважды.
Если обновление без новых функций (мелкий фикс) — новую запись не добавляйте.
"""
from __future__ import annotations

import logging
from pathlib import Path

from .i18n import DEFAULT, base, norm

log = logging.getLogger(__name__)

LOGO = Path(__file__).parent / "assets" / "logo.jpg"
CAPTION_LIMIT = 1024  # подпись к фото в Telegram

RELEASES: list[dict] = [
    {
        "version": "2026-12-05.1",
        "ru": ["🌐 Бот теперь говорит на 19 языках: русский, английский, узбекский, турецкий, казахский, кыргызский, "
               "таджикский, азербайджанский, туркменский, арабский, персидский, урду, хинди, испанский, португальский, "
               "французский, немецкий, индонезийский и вьетнамский. Сменить язык: /language"],
        "en": ["🌐 The bot now speaks 19 languages: Russian, English, Uzbek, Turkish, Kazakh, Kyrgyz, Tajik, Azerbaijani, "
               "Turkmen, Arabic, Persian, Urdu, Hindi, Spanish, Portuguese, French, German, Indonesian and Vietnamese. "
               "Change the language: /language"],
        "uz": ["🌐 Bot endi 19 tilda gapiradi: rus, ingliz, oʻzbek, turk, qozoq, qirgʻiz, tojik, ozarbayjon, turkman, "
               "arab, fors, urdu, hind, ispan, portugal, fransuz, nemis, indonez va vyetnam tillarida. "
               "Tilni oʻzgartirish: /language"],
        "tr": ["🌐 Bot artık 19 dil konuşuyor, Türkçe de dahil. Dili değiştirmek için: /language"],
        "kk": ["🌐 Бот енді 19 тілде сөйлейді, соның ішінде қазақша. Тілді ауыстыру: /language"],
        "ky": ["🌐 Бот эми 19 тилде сүйлөйт, анын ичинде кыргызча. Тилди алмаштыруу: /language"],
        "tg": ["🌐 Бот акнун бо 19 забон гап мезанад, аз ҷумла тоҷикӣ. Иваз кардани забон: /language"],
        "az": ["🌐 Bot artıq 19 dildə danışır, o cümlədən Azərbaycan dilində. Dili dəyişmək: /language"],
        "tk": ["🌐 Bot indi 19 dilde gürleýär, şol sanda türkmen dilinde. Dili üýtgetmek: /language"],
        "ar": ["🌐 البوت يتحدث الآن 19 لغة، منها العربية. لتغيير اللغة: /language"],
        "fa": ["🌐 ربات اکنون به ۱۹ زبان صحبت می‌کند، از جمله فارسی. تغییر زبان: /language"],
        "ur": ["🌐 بوٹ اب 19 زبانیں بولتا ہے، جن میں اردو بھی شامل ہے۔ زبان بدلیں: /language"],
        "hi": ["🌐 बॉट अब 19 भाषाओं में बात करता है, जिनमें हिन्दी भी है। भाषा बदलें: /language"],
        "es": ["🌐 El bot ahora habla 19 idiomas, entre ellos el español. Cambiar el idioma: /language"],
        "pt": ["🌐 O bot agora fala 19 idiomas, incluindo o português. Mudar o idioma: /language"],
        "fr": ["🌐 Le bot parle désormais 19 langues, dont le français. Changer de langue : /language"],
        "de": ["🌐 Der Bot spricht jetzt 19 Sprachen, darunter Deutsch. Sprache ändern: /language"],
        "id": ["🌐 Bot kini berbicara dalam 19 bahasa, termasuk Bahasa Indonesia. Ganti bahasa: /language"],
        "vi": ["🌐 Bot giờ nói được 19 ngôn ngữ, trong đó có tiếng Việt. Đổi ngôn ngữ: /language"],
    },
    {
        "version": "2026-11-27.4",
        "ru": [
            "⚖️ Лот по силе стратегии: у стратегий, которые на истории зарабатывают больше на сделку, лот больше (×1.5), "
            "у слабых — меньше (×0.6). В среднем риск тот же. На истории 2023–2026 прибыль бота выросла с +755 % до +884 %, "
            "просадка та же",
        ],
        "en": [
            "⚖️ Lot by strategy strength: strategies that earn more per trade in history get a bigger lot (×1.5), "
            "weaker ones a smaller lot (×0.6). The average risk is the same. On 2023–2026 history the bot's profit grew "
            "from +755% to +884% with the same drawdown",
        ],
        "uz": [
            "⚖️ Strategiya kuchi boʻyicha lot: tarixda har bitimda koʻproq topadigan strategiyalarda lot kattaroq (×1.5), "
            "kuchsizlarida kichikroq (×0.6). Oʻrtacha risk oʻsha. 2023–2026 tarixida bot foydasi +755 % dan +884 % gacha "
            "oshdi, pasayish oʻsha",
        ],
    },
    {
        "version": "2026-11-27.3",
        "ru": [
            "📈 Лот по объёму: если на свече сигнала торгуют активнее обычного, лот больше (×1.25), если вяло — меньше (×0.75). "
            "В среднем риск тот же, но больше денег идёт на сильные сигналы",
            "🎯 У пяти трендовых стратегий тейк дальше — 4R вместо 3R: тренд часто идёт дальше. "
            "На истории 2023–2026 прибыль бота выросла с +665 % до +755 %, просадка почти та же",
        ],
        "en": [
            "📈 Lot by volume: if the signal candle trades more actively than usual, the lot is bigger (×1.25), if quietly — smaller (×0.75). "
            "The average risk is the same, but more money goes to strong signals",
            "🎯 Five trend strategies now have a farther take profit — 4R instead of 3R: trends often run further. "
            "On 2023–2026 history the bot's profit grew from +665% to +755% with almost the same drawdown",
        ],
        "uz": [
            "📈 Hajm boʻyicha lot: signal shamida savdo odatdagidan faolroq boʻlsa, lot kattaroq (×1.25), sust boʻlsa — kichikroq (×0.75). "
            "Oʻrtacha risk oʻsha, lekin koʻproq pul kuchli signallarga tushadi",
            "🎯 Beshta trend strategiyasida take profit uzoqroq — 3R oʻrniga 4R: trend koʻpincha uzoqroq ketadi. "
            "2023–2026 tarixida bot foydasi +665 % dan +755 % gacha oshdi, pasayish deyarli oʻsha",
        ],
    },
    {
        "version": "2026-11-27.2",
        "ru": [
            "🎁 Новая кнопка «🎁 Пригласить»: личная ссылка для друзей. За каждые 5 друзей — 7 дней "
            "автоторговли бесплатно, а если друг подключит автоторговлю — ещё 15 дней",
            "📤 Под сделкой, закрытой в плюсе, появилась кнопка «Поделиться результатом»: отправьте его друзьям "
            "вместе с вашей ссылкой",
        ],
        "en": [
            "🎁 New «🎁 Invite» button: your personal link for friends. Every 5 friends give you 7 days of "
            "free auto trading, and if a friend connects auto trading — 15 more days",
            "📤 A trade closed in profit now has a «Share the result» button: send it to friends together with your link",
        ],
        "uz": [
            "🎁 Yangi «🎁 Taklif qilish» tugmasi: doʻstlar uchun shaxsiy havola. Har 5 ta doʻst uchun 7 kun "
            "bepul avtosavdo, doʻstingiz avtosavdoni ulasa — yana 15 kun",
            "📤 Foyda bilan yopilgan bitim ostida «Natijani ulashish» tugmasi paydo boʻldi: uni havolangiz bilan "
            "doʻstlaringizga yuboring",
        ],
    },
    {
        "version": "2026-11-27.1",
        "ru": [
            "✨ Меню стало короче: «📰 Новости», «🗓 Календарь», «🏆 Проп-сигналы», а «Сигнал» и «Статистика» рядом",
            "📩 Сигналы стали короче и понятнее: главное (вход, стоп, тейк, ваш лот) видно сразу",
            "📱 В приложении карточки сигналов аккуратнее, а в профиле видно, сколько вы теряете по стопу и получаете по тейку",
        ],
        "en": [
            "✨ A shorter menu: «📰 News», «🗓 Calendar», «🏆 Prop signals», with «Signal» and «Statistics» side by side",
            "📩 Signals are shorter and clearer: the key info (entry, stop, take, your lot) is visible at once",
            "📱 In the app, signal cards are neater, and your profile shows what you lose at the stop and gain at the take",
        ],
        "uz": [
            "✨ Menyu qisqardi: «📰 Yangiliklar», «🗓 Taqvim», «🏆 Prop-signallar», «Signal» va «Statistika» yonma-yon",
            "📩 Signallar qisqaroq va tushunarliroq: asosiysi (kirish, stop, teyk, lotingiz) darhol koʻrinadi",
            "📱 Ilovada signal kartalari tartibli, profilda esa stopda qancha yoʻqotishingiz va teykda qancha olishingiz koʻrinadi",
        ],
    },
    {
        "version": "2026-11-26.1",
        "ru": [
            "🎓 Новая кнопка «Уроки»: видеокурс трейдинга с нуля до профи — 22 видео лучших трейдеров по порядку: "
            "основы, график и риск, стратегии и уровень профи. Выбирайте урок по номеру и переходите к следующему",
            "🇺🇿 Видео можно смотреть с узбекскими субтитрами: ⚙️ → Субтитры → Автоперевод → O'zbek",
            "✅ Стратегии, проверенные ботом на истории золота, отмечены галочкой. Курс есть и в приложении во вкладке «Уроки»",
        ],
        "en": [
            "🎓 New «Lessons» button: a trading video course from zero to pro — 22 videos by top traders in order: "
            "basics, charts and risk, strategies and pro level. Pick a lesson by number and move on to the next one",
            "🇺🇿 Videos can be watched with Uzbek subtitles: ⚙️ → Subtitles → Auto-translate → Uzbek",
            "✅ Strategies the bot tested on gold history are marked with a tick. The course is also in the app, «Learn» tab",
        ],
        "uz": [
            "🎓 Yangi «Darslar» tugmasi: noldan professionalgacha treyding videokursi — eng yaxshi treyderlarning 22 ta "
            "videosi tartib bilan: asoslar, grafik va risk, strategiyalar va professional daraja. Darsni raqami bo'yicha "
            "tanlang va keyingisiga o'ting",
            "🇺🇿 Videolarni o'zbekcha subtitr bilan ko'rish mumkin: ⚙️ → Subtitrlar → Avtotarjima → O'zbek",
            "✅ Bot oltin tarixida tekshirgan strategiyalar belgi bilan ko'rsatilgan. Kurs ilovada ham bor, «Darslar» bo'limida",
        ],
    },
    {
        "version": "2026-11-25.4",
        "ru": [
            "🎉 Сигналы теперь бесплатные для всех и навсегда: никакого пробного периода и подписки. Сигналы, "
            "проп-сигналы, итоги сделок, отчёты и новости приходят автоматически",
            "🤖 Платной осталась только автоторговля",
        ],
        "en": [
            "🎉 Signals are now free for everyone, for good: no trial and no subscription. Signals, prop signals, "
            "trade results, reports and news arrive automatically",
            "🤖 Only auto trading remains paid",
        ],
        "uz": [
            "🎉 Signallar endi hamma uchun butunlay bepul: sinov davri ham, obuna ham yoʻq. Signallar, prop-signallar, "
            "bitim natijalari, hisobotlar va yangiliklar avtomatik keladi",
            "🤖 Faqat avtosavdo pullik boʻlib qoldi",
        ],
    },
    {
        "version": "2026-11-25.3",
        "ru": [
            "📰 Проп-счета перед самыми сильными новостями США (зарплаты NFP, инфляция CPI, ставка ФРС): за 30 минут "
            "бот закрывает проп-сделки по рынку и не открывает новые, пока новость не выйдет. На истории так меньше "
            "проваленных челленджей и цель достигается быстрее. Обычные сигналы работают как раньше",
        ],
        "en": [
            "📰 Prop accounts before the strongest US news (NFP payrolls, CPI inflation, Fed rate): 30 minutes before, "
            "the bot closes prop trades at market and opens no new ones until the release is out. In the backtest this "
            "means fewer failed challenges and faster targets. Regular signals work as before",
        ],
        "uz": [
            "📰 AQShning eng kuchli yangiliklari (NFP ish haqi, CPI inflyatsiya, FRS stavkasi) oldidan prop-hisoblar: "
            "30 daqiqa oldin bot prop-bitimlarni bozor narxida yopadi va yangilik chiqmaguncha yangisini ochmaydi. "
            "Tarixda bu bilan challenge kamroq yiqiladi va maqsadga tezroq yetiladi. Oddiy signallar avvalgidek ishlaydi",
        ],
    },
    {
        "version": "2026-11-25.2",
        "ru": [
            "📱 У бота появилось приложение прямо в Telegram — нажмите кнопку «Mini app 📱» вверху меню "
            "(или «🟡 Gold App» слева от поля ввода). В нём живая цена и открытые сигналы, статистика с графиком "
            "доходности и историей сделок, проп-панель с прогрессом к цели и лимитами, настройки и оплата подписки",
            "💬 Обычные кнопки работают как раньше: пользуйтесь тем, что удобнее. Сигналы по-прежнему приходят сообщениями",
        ],
        "en": [
            "📱 The bot now has an app right inside Telegram — tap «Mini app 📱» at the top of the menu "
            "(or «🟡 Gold App» left of the message field). It shows the live price and open signals, stats with an "
            "equity curve and trade history, the prop dashboard with target progress and limits, settings and payment",
            "💬 Regular buttons work as before: use whichever you like. Signals still arrive as messages",
        ],
        "uz": [
            "📱 Botning Telegram ichidagi ilovasi paydo boʻldi — menyu tepasidagi «Mini app 📱» tugmasini bosing "
            "(yoki xabar maydoni chapidagi «🟡 Gold App»). Unda jonli narx va ochiq signallar, daromad grafigi va "
            "bitimlar tarixi bilan statistika, maqsad va limitlar koʻrsatilgan prop-panel, sozlamalar va toʻlov bor",
            "💬 Oddiy tugmalar avvalgidek ishlaydi: qaysi biri qulay boʻlsa, shundan foydalaning. Signallar avvalgidek xabar boʻlib keladi",
        ],
    },
    {
        "version": "2026-11-25.1",
        "ru": [
            "📱 Появилось приложение бота прямо в Telegram — кнопка «🟡 Gold App» слева от поля ввода (или /app). "
            "В нём живая цена и открытые сигналы, статистика с графиком доходности и историей сделок, проп-панель "
            "с прогрессом к цели и лимитами, настройки и оплата подписки",
            "💬 Кнопки в чате работают как раньше: пользуйтесь тем, что удобнее. Сигналы по-прежнему приходят сообщениями",
        ],
        "en": [
            "📱 The bot now has an app right inside Telegram — the «🟡 Gold App» button left of the message field (or /app). "
            "It shows the live price and open signals, stats with an equity curve and trade history, the prop dashboard "
            "with target progress and limits, settings and subscription payment",
            "💬 Chat buttons work as before: use whichever you like. Signals still arrive as messages",
        ],
        "uz": [
            "📱 Botning Telegram ichidagi ilovasi paydo boʻldi — xabar maydoni chapidagi «🟡 Gold App» tugmasi (yoki /app). "
            "Unda jonli narx va ochiq signallar, daromad grafigi va bitimlar tarixi bilan statistika, maqsad va "
            "limitlar koʻrsatilgan prop-panel, sozlamalar va obuna toʻlovi bor",
            "💬 Chatdagi tugmalar avvalgidek ishlaydi: qaysi biri qulay boʻlsa, shundan foydalaning. Signallar avvalgidek xabar boʻlib keladi",
        ],
    },
    {
        "version": "2026-11-24.4",
        "ru": [
            "🛡 Риск по умолчанию снижен с 2 % до 1 % на сделку: лот в сигналах и в автоторговле стал вдвое меньше. "
            "Прибыль меньше, но и просадки вдвое мельче",
        ],
        "en": [
            "🛡 Default risk lowered from 2% to 1% per trade: the lot in signals and in auto-trading is now half as big. "
            "Smaller profit, but drawdowns are half as deep",
        ],
        "uz": [
            "🛡 Standart risk savdo uchun 2 % dan 1 % gacha kamaytirildi: signallar va avtosavdodagi lot ikki baravar kichik. "
            "Foyda kamroq, lekin pasayishlar ham ikki baravar kichik",
        ],
    },
    {
        "version": "2026-11-24.3",
        "ru": [
            "🏆 Новая кнопка «Сигналы для проп-фирм»: выберите тип счёта, этап (челлендж 1, 2 или финансируемый) "
            "и размер счёта — бот будет присылать отдельные проп-сигналы с лотом и риском по вашему счёту",
            "⛔️ После первого стопа за день проп-сигналов до полуночи FundedNext больше нет — так бот на истории "
            "не провалил ни одного 2-Step",
            "💰 Бот сам ведёт баланс проп-счёта и напоминает, сколько осталось до цели, до дневного и общего лимита "
            "и сколько рисковать на следующую сделку. Обычные сигналы можно отключить, чтобы не путаться",
        ],
        "en": [
            "🏆 New button “Prop firm signals”: pick your account type, stage (challenge 1, 2 or funded) and size — "
            "the bot sends separate prop signals with the lot and risk sized to your account",
            "⛔️ After the first stop of the day there are no more prop signals until FundedNext midnight — with this "
            "rule the bot failed no 2-Step in history",
            "💰 The bot tracks your prop balance and reminds you how far you are from the target, the daily and "
            "overall limits and how much to risk on the next trade. Regular signals can be turned off",
        ],
        "uz": [
            "🏆 Yangi tugma «Prop-firma signallari»: hisob turi, bosqich (challenge 1, 2 yoki moliyalashtirilgan) "
            "va hajmni tanlang — bot hisobingizga mos lot va risk bilan alohida prop-signallar yuboradi",
            "⛔️ Kunning birinchi stopidan keyin FundedNext yarim tunigacha prop-signal boʻlmaydi — shu qoida bilan "
            "bot tarixda birorta ham 2-Step ni boy bermagan",
            "💰 Bot prop-hisob balansini oʻzi yuritadi va maqsad, kunlik va umumiy limitgacha qancha qolganini hamda "
            "keyingi bitimda qancha risk qilishni eslatadi. Oddiy signallarni oʻchirib qoʻyish mumkin",
        ],
    },
    {
        "version": "2026-11-24.2",
        "ru": [
            "📊 Новая стратегия: объёмный осциллятор Klinger на H4 по дневному тренду. "
            "На истории 2023–2026 прибыль бота выросла с +613 % до +660 %, а просадка стала меньше",
        ],
        "en": [
            "📊 New strategy: Klinger volume oscillator on H4 with the daily trend. "
            "On 2023–2026 history the bot's profit grew from +613% to +660% with a smaller drawdown",
        ],
        "uz": [
            "📊 Yangi strategiya: kunlik trend boʻyicha H4 da Klinger hajm ostsillyatori. "
            "2023–2026 tarixida bot foydasi +613 % dan +660 % gacha oshdi, pasayish esa kamaydi",
        ],
    },
    {
        "version": "2026-11-24.1",
        "ru": [
            "📊 Новая стратегия: пересечение адаптивной средней KAMA на H4 по дневному тренду. "
            "На истории 2023–2026 прибыль бота выросла с +583 % до +613 %",
        ],
        "en": [
            "📊 New strategy: KAMA adaptive moving average cross on H4 with the daily trend. "
            "On 2023–2026 history the bot's profit grew from +583% to +613%",
        ],
        "uz": [
            "📊 Yangi strategiya: kunlik trend boʻyicha H4 da KAMA moslashuvchan oʻrtachasi kesishishi. "
            "2023–2026 tarixida bot foydasi +583 % dan +613 % gacha oshdi",
        ],
    },
    {
        "version": "2026-11-18.2",
        "ru": [
            "📊 Новая стратегия: пробой максимума или минимума последних 5 дней по дневному тренду. "
            "На истории 2023–2026 прибыль бота выросла с +517 % до +583 %",
        ],
        "en": [
            "📊 New strategy: breakout of the last 5 days' high or low with the daily trend. "
            "On 2023–2026 history the bot's profit grew from +517% to +583%",
        ],
        "uz": [
            "📊 Yangi strategiya: kunlik trend boʻyicha oxirgi 5 kunning maksimumi yoki minimumini yorib oʻtish. "
            "2023–2026 tarixida bot foydasi +517 % dan +583 % gacha oshdi",
        ],
    },
    {
        "version": "2026-11-18.1",
        "ru": [
            "📊 Две новые стратегии: пробой азиатского диапазона на Лондоне и пробой канала Дончиана 100 часов "
            "по дневному тренду. На истории 2023–2026 прибыль бота выросла с +359 % до +517 %",
        ],
        "en": [
            "📊 Two new strategies: Asian range breakout in London and a 100-hour Donchian channel breakout "
            "with the daily trend. On 2023–2026 history the bot's profit grew from +359% to +517%",
        ],
        "uz": [
            "📊 Ikki yangi strategiya: Londonda Osiyo diapazonini yorib oʻtish va kunlik trend boʻyicha 100 soatlik "
            "Donchian kanalini yorib oʻtish. 2023–2026 tarixida bot foydasi +359 % dan +517 % gacha oshdi",
        ],
    },
    {
        "version": "2026-11-17.3",
        "ru": [
            "🏆 FundedNext: риск на одну сделку теперь не больше 1 % счёта (обычно 0.5 %), на все открытые вместе — "
            "не больше 1.5 %. Даже несколько стопов подряд не доводят до лимитов FundedNext",
        ],
        "en": [
            "🏆 FundedNext: risk per trade is now at most 1% of the account (usually 0.5%), all open trades together "
            "at most 1.5%. Even several stops in a row do not reach the FundedNext limits",
        ],
        "uz": [
            "🏆 FundedNext: bitta savdoga xavf endi hisobning 1 % dan oshmaydi (odatda 0.5 %), barcha ochiq savdolar "
            "birga — 1.5 % dan oshmaydi. Ketma-ket bir nechta stop ham FundedNext limitlariga yetkazmaydi",
        ],
    },
    {
        "version": "2026-11-17.2",
        "ru": [
            "📈 Пробои больше не входят, когда рынок уже сильно разогнан: на истории так меньше лишних стопов",
            "💪 Сильный сигнал: если две стратегии согласны, лот больше, одиночный сигнал — меньше",
            "🃏 Живая карточка: сигнал сам обновляется — ход сделки, фиксация части, итог",
            "🛡 Автоторговля не входит при слишком широком спреде и раз в минуту проверяет сделки на счетах",
            "🏆 FundedNext: в профиле видно, сколько цели этапа уже набрано, и сообщения на 50 % и 90 %",
        ],
        "en": [
            "📈 Breakouts no longer enter when the market is already overextended: fewer needless stops on history",
            "💪 Strong signal: when two strategies agree the lot is bigger, a single signal uses a smaller lot",
            "🃏 Live card: the signal updates itself with the trade progress, partial take and result",
            "🛡 Auto trading skips entries at a too wide spread and checks the trades on accounts every minute",
            "🏆 FundedNext: the profile shows how much of the phase target is done, plus messages at 50% and 90%",
        ],
        "uz": [
            "📈 Bozor juda tezlashganda breakout strategiyalari kirmaydi: tarixda ortiqcha stoplar kamaydi",
            "💪 Kuchli signal: ikki strategiya bir xil boʻlsa lot kattaroq, yakka signalda kichikroq",
            "🃏 Jonli karta: signal oʻzi yangilanadi — bitim holati, qisman olish va natija",
            "🛡 Avtosavdo spred juda keng boʻlsa kirmaydi va har daqiqada hisoblardagi bitimlarni tekshiradi",
            "🏆 FundedNext: profilda bosqich maqsadining qancha qismi bajarilgani va 50 % hamda 90 % da xabar",
        ],
    },
    {
        "version": "2026-11-17",
        "ru": [
            "💰 Фиксация прибыли: когда цена проходит столько же, сколько до стопа, бот пишет «закройте половину "
            "и перенесите стоп в безубыток», остаток идёт к дальнему тейку",
            "🔄 Если начинается разворот (сигнал в обратную сторону), бот пишет закрыть сделку в прибыли",
            "🤖 На счетах автоторговли бот делает всё это сам",
            "📅 Каждое воскресенье — итоги недели с картинкой",
        ],
        "en": [
            "💰 Profit taking: when price has moved as far as the stop distance, the bot says “close half and move "
            "the stop to breakeven”, the rest goes to a farther take profit",
            "🔄 If a reversal starts (a signal in the opposite direction), the bot says to close the trade in profit",
            "🤖 On auto trading accounts the bot does all of this itself",
            "📅 Every Sunday: weekly results with a picture",
        ],
        "uz": [
            "💰 Foydani olish: narx stopgacha boʻlgan masofaga yetganda bot «yarmini yoping va stopni zararsizlikka "
            "oʻtkazing» deb yozadi, qolgani uzoqroq takega boradi",
            "🔄 Burilish boshlansa (teskari signal), bot bitimni foyda bilan yopishni yozadi",
            "🤖 Avtosavdo hisoblarida bot bularning hammasini oʻzi qiladi",
            "📅 Har yakshanba — rasmli hafta natijalari",
        ],
    },
    {
        "version": "2026-11-14.2",
        "ru": [
            "➕ Можно подключить сколько угодно счетов: обычные у брокера и проп-счета FundedNext",
            "💳 Каждый счёт оплачивается отдельно, у каждого своя дата оплаты и свои кнопки "
            "«Пауза», «Продлить» и «Отключить» в «Автоторговле»",
        ],
        "en": [
            "➕ Connect as many accounts as you like: regular broker accounts and FundedNext prop accounts",
            "💳 Each account is paid separately and has its own paid-until date and its own "
            "“Pause”, “Extend” and “Disconnect” buttons in “Auto trading”",
        ],
        "uz": [
            "➕ Istalgancha hisob ulash mumkin: brokerdagi oddiy hisoblar va FundedNext prop hisoblari",
            "💳 Har bir hisob alohida to‘lanadi, har birining o‘z to‘lov sanasi va «Avtosavdo»da "
            "o‘z «Pauza», «Uzaytirish» va «Uzish» tugmalari bor",
        ],
    },
    {
        "version": "2026-11-14",
        "ru": [
            "🏆 Отдельная кнопка «FundedNext» в меню: бот торгует на проп-счёте по правилам FundedNext "
            "(риск на сделку, дневной стоп, учёт этапов челленджа)",
            "🔁 В «Автоторговле» можно переключаться между обычным и проп-счётом",
            "📰 Сигналы с учётом свежих новостей: бот не входит в рынок в момент выхода новости",
        ],
        "en": [
            "🏆 A separate “FundedNext” button in the menu: the bot trades your prop account by FundedNext rules "
            "(risk per trade, daily stop, challenge phase tracking)",
            "🔁 In “Auto trading” you can switch between your regular and prop account",
            "📰 Signals take fresh news into account: no entries at the moment a news release comes out",
        ],
        "uz": [
            "🏆 Menyuda alohida «FundedNext» tugmasi: bot prop hisobingizda FundedNext qoidalari bo‘yicha savdo qiladi "
            "(har bir bitim riski, kunlik stop, challenge bosqichlarini kuzatish)",
            "🔁 «Avtosavdo» bo‘limida oddiy va prop hisob o‘rtasida almashish mumkin",
            "📰 Signallar yangi yangiliklarni hisobga oladi: yangilik chiqqan paytda bot bozorga kirmaydi",
        ],
    },
]

HEAD = {
    "ru": "🚀 <b>XAUUSD GOLD — новая версия бота!</b>\n\nЧто нового:",
    "en": "🚀 <b>XAUUSD GOLD — a new version of the bot!</b>\n\nWhat's new:",
    "uz": "🚀 <b>XAUUSD GOLD — botning yangi versiyasi!</b>\n\nNimalar yangi:",
    "tr": "🚀 <b>XAUUSD GOLD — botun yeni sürümü!</b>\n\nYenilikler:",
    "kk": "🚀 <b>XAUUSD GOLD — боттың жаңа нұсқасы!</b>\n\nНе жаңа:",
    "ky": "🚀 <b>XAUUSD GOLD — боттун жаңы версиясы!</b>\n\nЭмне жаңы:",
    "tg": "🚀 <b>XAUUSD GOLD — версияи нави бот!</b>\n\nЧӣ нав аст:",
    "ar": "🚀 <b>XAUUSD GOLD — إصدار جديد من البوت!</b>\n\nما الجديد:",
    "es": "🚀 <b>XAUUSD GOLD — ¡nueva versión del bot!</b>\n\nNovedades:",
    "hi": "🚀 <b>XAUUSD GOLD — बॉट का नया संस्करण!</b>\n\nक्या नया है:",
    "id": "🚀 <b>XAUUSD GOLD — versi baru bot!</b>\n\nApa yang baru:",
    "az": "🚀 <b>XAUUSD GOLD — botun yeni versiyası!</b>\n\nYeniliklər:",
    "tk": "🚀 <b>XAUUSD GOLD — botuň täze wersiýasy!</b>\n\nTäzelikler:",
    "fa": "🚀 <b>XAUUSD GOLD — نسخه جدید ربات!</b>\n\nچه چیزی جدید است:",
    "ur": "🚀 <b>XAUUSD GOLD — بوٹ کا نیا ورژن!</b>\n\nنیا کیا ہے:",
    "pt": "🚀 <b>XAUUSD GOLD — nova versão do bot!</b>\n\nNovidades:",
    "fr": "🚀 <b>XAUUSD GOLD — nouvelle version du bot !</b>\n\nNouveautés :",
    "de": "🚀 <b>XAUUSD GOLD — neue Version des Bots!</b>\n\nNeuigkeiten:",
    "vi": "🚀 <b>XAUUSD GOLD — phiên bản mới của bot!</b>\n\nCó gì mới:",
}
FOOT = {
    "ru": "👉 Чтобы пользоваться новыми функциями, нажмите /start",
    "en": "👉 To use the new features, press /start",
    "uz": "👉 Yangi funksiyalardan foydalanish uchun /start ni bosing",
    "tr": "👉 Yeni özellikleri kullanmak için /start tuşuna basın",
    "kk": "👉 Жаңа мүмкіндіктерді пайдалану үшін /start басыңыз",
    "ky": "👉 Жаңы мүмкүнчүлүктөрдү колдонуу үчүн /start басыңыз",
    "tg": "👉 Барои истифодаи имкониятҳои нав /start-ро пахш кунед",
    "ar": "👉 لاستخدام الميزات الجديدة اضغط /start",
    "es": "👉 Para usar las novedades, pulsa /start",
    "hi": "👉 नई सुविधाओं का उपयोग करने के लिए /start दबाएँ",
    "id": "👉 Untuk memakai fitur baru, tekan /start",
    "az": "👉 Yeni funksiyalardan istifadə etmək üçün /start basın",
    "tk": "👉 Täze mümkinçiliklerden peýdalanmak üçin /start basyň",
    "fa": "👉 برای استفاده از امکانات جدید /start را بزنید",
    "ur": "👉 نئی سہولیات استعمال کرنے کے لیے /start دبائیں",
    "pt": "👉 Para usar as novidades, toque em /start",
    "fr": "👉 Pour utiliser les nouveautés, appuyez sur /start",
    "de": "👉 Um die neuen Funktionen zu nutzen, tippen Sie auf /start",
    "vi": "👉 Để dùng tính năng mới, nhấn /start",
}


def latest() -> dict | None:
    return RELEASES[0] if RELEASES else None


def release_text(release: dict, lang: str | None) -> str:
    lang = norm(lang)
    items = release.get(lang) or release.get(base(lang)) or release[DEFAULT]
    lines = "\n".join(f"• {x}" for x in items)
    b = base(lang)
    return f"{HEAD.get(lang, HEAD.get(b, HEAD[DEFAULT]))}\n\n{lines}\n\n{FOOT.get(lang, FOOT.get(b, FOOT[DEFAULT]))}"


def find(version: str) -> dict | None:
    return next((r for r in RELEASES if r["version"] == version), None)


def offered_key() -> str:
    return "release_offered"


def sent_key(version: str) -> str:
    return f"release_sent:{version}"


async def to_offer(db) -> dict | None:
    """Новая версия, которую ещё не предлагали админу, — и сразу пометить как предложенную.

    Пометка ставится до отправки: перезапуск или падение бота не присылают предложение снова.
    """
    rel = latest()
    if not rel or await db.get_kv(offered_key()) == rel["version"]:
        return None
    await db.set_kv(offered_key(), rel["version"])
    return rel


async def claim_send(db, version: str, force: bool = False) -> bool:
    """True — можно рассылать (и версия сразу помечена как разосланная). False — уже разослана.

    Двойное нажатие кнопки или кнопка у второго админа не разошлёт одно и то же дважды.
    """
    if not force and await db.get_kv(sent_key(version)):
        return False
    await db.set_kv(sent_key(version), "1")
    return True
