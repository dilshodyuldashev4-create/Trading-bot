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

# отзывы — их видит каждый подписчик, поэтому перевод на все 19 языков
_RV = ("rv_ask", "rv_btn_later", "rv_ask_text", "rv_ask_fix", "rv_btn_skip", "rv_thanks", "rv_head", "rv_none",
       "rv_published")
REVIEWS: dict[str, tuple[str, ...]] = {
    "ru": ("⭐ <b>Как вам бот?</b>\nОцените от 1 до 5, это займёт секунду.", "Не сейчас",
           "🙏 Спасибо! Напишите пару слов: что понравилось? Лучшие отзывы увидят другие трейдеры (только ваше имя).",
           "🙏 Спасибо за честность! Напишите, что улучшить. Это прочитает только администратор.", "Без текста",
           "✅ Спасибо за отзыв!", "💬 <b>Отзывы подписчиков</b>\n⭐ {avg} из 5 · оценок: {n}", "💬 Отзывов пока нет.",
           "🎉 Ваш отзыв опубликован. Спасибо!"),
    "en": ("⭐ <b>How do you like the bot?</b>\nRate it from 1 to 5, it takes a second.", "Not now",
           "🙏 Thank you! Write a few words: what do you like? The best reviews will be shown to other traders (first name only).",
           "🙏 Thanks for being honest! Write what we should improve. Only the admin will read it.", "No text",
           "✅ Thank you for the review!", "💬 <b>What subscribers say</b>\n⭐ {avg} of 5 · ratings: {n}", "💬 No reviews yet.",
           "🎉 Your review is published. Thank you!"),
    "uz": ("⭐ <b>Bot sizga yoqyaptimi?</b>\n1 dan 5 gacha baholang, bir soniya oladi.", "Hozir emas",
           "🙏 Rahmat! Bir-ikki soʻz yozing: nima yoqdi? Eng yaxshi fikrlarni boshqa treyderlar koʻradi (faqat ismingiz).",
           "🙏 Halolligingiz uchun rahmat! Nimani yaxshilash kerakligini yozing. Buni faqat administrator oʻqiydi.", "Matnsiz",
           "✅ Fikringiz uchun rahmat!", "💬 <b>Obunachilar fikri</b>\n⭐ 5 dan {avg} · baholar: {n}", "💬 Hozircha fikrlar yoʻq.",
           "🎉 Fikringiz eʼlon qilindi. Rahmat!"),
    "tr": ("⭐ <b>Botu nasıl buldunuz?</b>\n1'den 5'e kadar puan verin, bir saniye sürer.", "Şimdi değil",
           "🙏 Teşekkürler! Birkaç kelime yazın: neyi beğendiniz? En iyi yorumları diğer traderlar görecek (sadece adınız).",
           "🙏 Dürüstlüğünüz için teşekkürler! Neyi iyileştirmemiz gerektiğini yazın. Bunu sadece yönetici okuyacak.", "Metinsiz",
           "✅ Yorumunuz için teşekkürler!", "💬 <b>Abonelerin yorumları</b>\n⭐ 5 üzerinden {avg} · puan: {n}", "💬 Henüz yorum yok.",
           "🎉 Yorumunuz yayınlandı. Teşekkürler!"),
    "kk": ("⭐ <b>Бот ұнай ма?</b>\n1-ден 5-ке дейін бағалаңыз, бір секунд алады.", "Қазір емес",
           "🙏 Рақмет! Бірер сөз жазыңыз: не ұнады? Үздік пікірлерді басқа трейдерлер көреді (тек атыңыз).",
           "🙏 Шынайылығыңызға рақмет! Нені жақсарту керегін жазыңыз. Мұны тек әкімші оқиды.", "Мәтінсіз",
           "✅ Пікіріңізге рақмет!", "💬 <b>Жазылушылар пікірі</b>\n⭐ 5-тен {avg} · баға: {n}", "💬 Әзірге пікір жоқ.",
           "🎉 Пікіріңіз жарияланды. Рақмет!"),
    "ky": ("⭐ <b>Бот жактыбы?</b>\n1ден 5ке чейин баалаңыз, бир секунд алат.", "Азыр эмес",
           "🙏 Рахмат! Бир-эки сөз жазыңыз: эмне жакты? Мыкты пикирлерди башка трейдерлер көрөт (атыңыз гана).",
           "🙏 Чынчылдыгыңыз үчүн рахмат! Эмнени жакшыртуу керек экенин жазыңыз. Муну администратор гана окуйт.", "Тексти жок",
           "✅ Пикириңиз үчүн рахмат!", "💬 <b>Жазылуучулардын пикири</b>\n⭐ 5тен {avg} · баа: {n}", "💬 Азырынча пикир жок.",
           "🎉 Пикириңиз жарыяланды. Рахмат!"),
    "tg": ("⭐ <b>Бот ба шумо писанд аст?</b>\nАз 1 то 5 баҳо диҳед, як сония мегирад.", "Ҳоло не",
           "🙏 Ташаккур! Якчанд сухан нависед: чӣ писанд омад? Беҳтарин фикрҳоро дигар трейдерҳо мебинанд (танҳо номатон).",
           "🙏 Барои ростқавлӣ ташаккур! Нависед, чиро беҳтар кунем. Инро танҳо администратор мехонад.", "Бе матн",
           "✅ Барои фикратон ташаккур!", "💬 <b>Фикри обунашудагон</b>\n⭐ {avg} аз 5 · баҳо: {n}", "💬 Ҳоло фикр нест.",
           "🎉 Фикри шумо нашр шуд. Ташаккур!"),
    "az": ("⭐ <b>Bot xoşunuza gəlir?</b>\n1-dən 5-ə qədər qiymət verin, bir saniyə çəkir.", "İndi yox",
           "🙏 Təşəkkürlər! Bir neçə söz yazın: nə xoşunuza gəldi? Ən yaxşı rəyləri digər treyderlər görəcək (yalnız adınız).",
           "🙏 Səmimiyyətiniz üçün təşəkkürlər! Nəyi yaxşılaşdırmalı olduğumuzu yazın. Bunu yalnız admin oxuyacaq.", "Mətnsiz",
           "✅ Rəyiniz üçün təşəkkürlər!", "💬 <b>Abunəçilərin rəyləri</b>\n⭐ 5-dən {avg} · qiymət: {n}", "💬 Hələ rəy yoxdur.",
           "🎉 Rəyiniz dərc olundu. Təşəkkürlər!"),
    "tk": ("⭐ <b>Bot size ýaraýarmy?</b>\n1-den 5-e çenli baha beriň, bir sekunt alar.", "Häzir däl",
           "🙏 Sag boluň! Birnäçe söz ýazyň: näme ýarady? Iň gowy pikirleri beýleki treýderler görer (diňe adyňyz).",
           "🙏 Dogruçyllygyňyz üçin sag boluň! Nämäni gowulandyrmalydygyny ýazyň. Muny diňe administrator okar.", "Tekstsiz",
           "✅ Pikiriňiz üçin sag boluň!", "💬 <b>Abonentleriň pikirleri</b>\n⭐ 5-den {avg} · baha: {n}", "💬 Häzirlikçe pikir ýok.",
           "🎉 Pikiriňiz çap edildi. Sag boluň!"),
    "ar": ("⭐ <b>ما رأيك في البوت؟</b>\nقيّمه من 1 إلى 5، يستغرق ثانية.", "ليس الآن",
           "🙏 شكرًا! اكتب بضع كلمات: ما الذي أعجبك؟ أفضل الآراء سيراها متداولون آخرون (اسمك الأول فقط).",
           "🙏 شكرًا على صراحتك! اكتب ما الذي يجب تحسينه. سيقرأه المسؤول فقط.", "بدون نص",
           "✅ شكرًا على رأيك!", "💬 <b>آراء المشتركين</b>\n⭐ {avg} من 5 · التقييمات: {n}", "💬 لا توجد آراء بعد.",
           "🎉 تم نشر رأيك. شكرًا!"),
    "fa": ("⭐ <b>ربات را چطور می‌بینید؟</b>\nاز ۱ تا ۵ امتیاز دهید، یک ثانیه طول می‌کشد.", "الان نه",
           "🙏 ممنون! چند کلمه بنویسید: چه چیزی را دوست داشتید؟ بهترین نظرها را معامله‌گران دیگر می‌بینند (فقط نام شما).",
           "🙏 ممنون از صداقتتان! بنویسید چه چیزی را بهتر کنیم. فقط مدیر آن را می‌خواند.", "بدون متن",
           "✅ ممنون از نظرتان!", "💬 <b>نظر مشترکان</b>\n⭐ {avg} از ۵ · امتیازها: {n}", "💬 هنوز نظری نیست.",
           "🎉 نظر شما منتشر شد. ممنون!"),
    "ur": ("⭐ <b>بوٹ آپ کو کیسا لگا؟</b>\n1 سے 5 تک ریٹنگ دیں، ایک سیکنڈ لگے گا۔", "ابھی نہیں",
           "🙏 شکریہ! چند الفاظ لکھیں: کیا پسند آیا؟ بہترین آراء دوسرے ٹریڈرز دیکھیں گے (صرف آپ کا نام)۔",
           "🙏 ایمانداری کا شکریہ! لکھیں کہ کیا بہتر کریں۔ اسے صرف ایڈمن پڑھے گا۔", "بغیر متن",
           "✅ آپ کی رائے کا شکریہ!", "💬 <b>سبسکرائبرز کی آراء</b>\n⭐ 5 میں سے {avg} · ریٹنگز: {n}", "💬 ابھی کوئی رائے نہیں۔",
           "🎉 آپ کی رائے شائع ہو گئی۔ شکریہ!"),
    "hi": ("⭐ <b>बॉट आपको कैसा लगा?</b>\n1 से 5 तक रेटिंग दें, एक सेकंड लगेगा।", "अभी नहीं",
           "🙏 धन्यवाद! कुछ शब्द लिखें: क्या पसंद आया? सबसे अच्छी राय दूसरे ट्रेडर देखेंगे (सिर्फ आपका नाम)।",
           "🙏 ईमानदारी के लिए धन्यवाद! लिखें कि क्या बेहतर करें। इसे सिर्फ एडमिन पढ़ेगा।", "बिना टेक्स्ट",
           "✅ आपकी राय के लिए धन्यवाद!", "💬 <b>सब्सक्राइबर्स की राय</b>\n⭐ 5 में से {avg} · रेटिंग: {n}", "💬 अभी कोई राय नहीं।",
           "🎉 आपकी राय प्रकाशित हो गई। धन्यवाद!"),
    "es": ("⭐ <b>¿Qué te parece el bot?</b>\nPuntúalo del 1 al 5, toma un segundo.", "Ahora no",
           "🙏 ¡Gracias! Escribe unas palabras: ¿qué te gusta? Las mejores opiniones las verán otros traders (solo tu nombre).",
           "🙏 ¡Gracias por tu sinceridad! Escribe qué deberíamos mejorar. Solo lo leerá el administrador.", "Sin texto",
           "✅ ¡Gracias por tu opinión!", "💬 <b>Opiniones de suscriptores</b>\n⭐ {avg} de 5 · valoraciones: {n}", "💬 Aún no hay opiniones.",
           "🎉 Tu opinión se ha publicado. ¡Gracias!"),
    "pt": ("⭐ <b>O que acha do bot?</b>\nDê uma nota de 1 a 5, leva um segundo.", "Agora não",
           "🙏 Obrigado! Escreva algumas palavras: do que você gosta? As melhores avaliações serão vistas por outros traders (só seu nome).",
           "🙏 Obrigado pela sinceridade! Escreva o que devemos melhorar. Só o administrador vai ler.", "Sem texto",
           "✅ Obrigado pela avaliação!", "💬 <b>Avaliações dos assinantes</b>\n⭐ {avg} de 5 · notas: {n}", "💬 Ainda não há avaliações.",
           "🎉 Sua avaliação foi publicada. Obrigado!"),
    "fr": ("⭐ <b>Que pensez-vous du bot ?</b>\nNotez-le de 1 à 5, cela prend une seconde.", "Pas maintenant",
           "🙏 Merci ! Écrivez quelques mots : qu'aimez-vous ? Les meilleurs avis seront montrés aux autres traders (prénom seulement).",
           "🙏 Merci pour votre franchise ! Écrivez ce que nous devons améliorer. Seul l'administrateur le lira.", "Sans texte",
           "✅ Merci pour votre avis !", "💬 <b>Avis des abonnés</b>\n⭐ {avg} sur 5 · notes : {n}", "💬 Pas encore d'avis.",
           "🎉 Votre avis est publié. Merci !"),
    "de": ("⭐ <b>Wie gefällt Ihnen der Bot?</b>\nBewerten Sie ihn von 1 bis 5, das dauert eine Sekunde.", "Nicht jetzt",
           "🙏 Danke! Schreiben Sie ein paar Worte: Was gefällt Ihnen? Die besten Bewertungen sehen andere Trader (nur Vorname).",
           "🙏 Danke für Ihre Ehrlichkeit! Schreiben Sie, was wir verbessern sollen. Nur der Admin liest es.", "Ohne Text",
           "✅ Danke für Ihre Bewertung!", "💬 <b>Was Abonnenten sagen</b>\n⭐ {avg} von 5 · Bewertungen: {n}", "💬 Noch keine Bewertungen.",
           "🎉 Ihre Bewertung ist veröffentlicht. Danke!"),
    "id": ("⭐ <b>Bagaimana menurut Anda botnya?</b>\nBeri nilai 1 sampai 5, hanya sedetik.", "Nanti saja",
           "🙏 Terima kasih! Tulis beberapa kata: apa yang Anda suka? Ulasan terbaik akan dilihat trader lain (hanya nama depan).",
           "🙏 Terima kasih atas kejujurannya! Tulis apa yang perlu diperbaiki. Hanya admin yang membacanya.", "Tanpa teks",
           "✅ Terima kasih atas ulasannya!", "💬 <b>Ulasan pelanggan</b>\n⭐ {avg} dari 5 · penilaian: {n}", "💬 Belum ada ulasan.",
           "🎉 Ulasan Anda diterbitkan. Terima kasih!"),
    "vi": ("⭐ <b>Bạn thấy bot thế nào?</b>\nChấm điểm từ 1 đến 5, chỉ mất một giây.", "Để sau",
           "🙏 Cảm ơn! Viết vài lời: bạn thích điều gì? Những đánh giá tốt nhất sẽ hiển thị cho trader khác (chỉ tên của bạn).",
           "🙏 Cảm ơn sự thẳng thắn! Hãy viết điều cần cải thiện. Chỉ quản trị viên đọc được.", "Không viết",
           "✅ Cảm ơn đánh giá của bạn!", "💬 <b>Đánh giá của người theo dõi</b>\n⭐ {avg}/5 · lượt chấm: {n}", "💬 Chưa có đánh giá.",
           "🎉 Đánh giá của bạn đã được đăng. Cảm ơn!"),
}
REVIEW_TEXTS: dict[str, dict[str, str]] = {lang: dict(zip(_RV, v)) for lang, v in REVIEWS.items()}
