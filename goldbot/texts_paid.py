"""Тексты платного доступа ко всему боту (BOT_PRICE_USD) на всех языках бота."""
from __future__ import annotations

PAID: dict[str, dict[str, str]] = {
    "ru": {
        "pw_text": ("🔒 <b>Бот платный</b>\n\nДоступ ко всему боту — <b>{price} USDT за {days} дней</b>: сигналы по золоту "
                    "XAUUSD, проп-сигналы, отчёты и статистика, разбор графика, мини-приложение и автоторговля на ваших "
                    "счетах (входит в цену).\n\nБез оплаты бот не работает. Нажмите кнопку ниже, чтобы оплатить."),
        "pw_btn": "💳 Оплатить {price} USDT",
        "pw_off": "🔒 Бот платный. Оплата сейчас недоступна — напишите администратору.",
        "pw_order_head": "💵 <b>Доступ к боту: {days} дней</b>",
        "pw_order_onetap": ("💵 <b>Доступ к боту: {days} дней</b>\n\nСумма: <b>{amount} USDT</b>\n\n"
                            "👇 Нажмите кнопку оплаты ниже и выберите удобный способ: кошелёк в Telegram, другая "
                            "криптовалюта или биржа.\n\n⏳ Счёт действует до <b>{until}</b>.\n"
                            "✅ После оплаты бот сам откроет доступ за 1–2 минуты."),
        "pw_paid": "✅ Оплата получена! Доступ к боту открыт до <b>{until}</b>. Автоторговля входит в цену.",
        "pw_expiring": "⏰ Доступ к боту закончится <b>{until}</b>. Продлите, чтобы сигналы и автоторговля не остановились.",
        "pw_expired": "🔒 Доступ к боту закончился — сигналы и автоторговля остановлены. Продлить можно кнопкой ниже.",
        "pw_granted": "🎁 Вам открыт доступ к боту до <b>{until}</b>.",
        "pw_forever": "бессрочно",
        "pw_status": "\n\n🔓 Доступ к боту оплачен до <b>{until}</b>.",
    },
    "en": {
        "pw_text": ("🔒 <b>The bot is paid</b>\n\nAccess to the whole bot — <b>{price} USDT for {days} days</b>: XAUUSD gold "
                    "signals, prop signals, reports and statistics, chart analysis, the mini app and auto trading on your "
                    "accounts (included in the price).\n\nThe bot does not work without payment. Tap the button below to pay."),
        "pw_btn": "💳 Pay {price} USDT",
        "pw_off": "🔒 The bot is paid. Payment is not available right now — please contact the admin.",
        "pw_order_head": "💵 <b>Bot access: {days} days</b>",
        "pw_order_onetap": ("💵 <b>Bot access: {days} days</b>\n\nAmount: <b>{amount} USDT</b>\n\n"
                            "👇 Tap the pay button below and choose any way to pay: Telegram wallet, another crypto or "
                            "an exchange.\n\n⏳ The invoice is valid until <b>{until}</b>.\n"
                            "✅ After payment the bot opens access by itself in 1–2 minutes."),
        "pw_paid": "✅ Payment received! Bot access is open until <b>{until}</b>. Auto trading is included.",
        "pw_expiring": "⏰ Your bot access ends on <b>{until}</b>. Renew it so signals and auto trading don't stop.",
        "pw_expired": "🔒 Your bot access has ended — signals and auto trading are stopped. Renew with the button below.",
        "pw_granted": "🎁 You have been given access to the bot until <b>{until}</b>.",
        "pw_forever": "no end date",
        "pw_status": "\n\n🔓 Bot access is paid until <b>{until}</b>.",
    },
    "uz": {
        "pw_text": ("🔒 <b>Bot pullik</b>\n\nButun botdan foydalanish — <b>{days} kunga {price} USDT</b>: XAUUSD oltin "
                    "signallari, prop-signallar, hisobotlar va statistika, grafik tahlili, mini-ilova va hisoblaringizda "
                    "avtosavdo (narxga kiradi).\n\nToʻlovsiz bot ishlamaydi. Toʻlash uchun pastdagi tugmani bosing."),
        "pw_btn": "💳 {price} USDT toʻlash",
        "pw_off": "🔒 Bot pullik. Hozir toʻlov mavjud emas — administratorga yozing.",
        "pw_order_head": "💵 <b>Botdan foydalanish: {days} kun</b>",
        "pw_order_onetap": ("💵 <b>Botdan foydalanish: {days} kun</b>\n\nSumma: <b>{amount} USDT</b>\n\n"
                            "👇 Pastdagi toʻlov tugmasini bosing va qulay usulni tanlang: Telegramdagi hamyon, boshqa "
                            "kriptovalyuta yoki birja.\n\n⏳ Hisob <b>{until}</b> gacha amal qiladi.\n"
                            "✅ Toʻlovdan soʻng bot 1–2 daqiqada foydalanishni oʻzi ochadi."),
        "pw_paid": "✅ Toʻlov qabul qilindi! Bot <b>{until}</b> gacha ochiq. Avtosavdo narxga kiradi.",
        "pw_expiring": "⏰ Botdan foydalanish muddati <b>{until}</b> da tugaydi. Signallar va avtosavdo toʻxtamasligi uchun uzaytiring.",
        "pw_expired": "🔒 Botdan foydalanish muddati tugadi — signallar va avtosavdo toʻxtatildi. Pastdagi tugma bilan uzaytiring.",
        "pw_granted": "🎁 Sizga <b>{until}</b> gacha botdan foydalanish ochildi.",
        "pw_forever": "muddatsiz",
        "pw_status": "\n\n🔓 Botdan foydalanish <b>{until}</b> gacha toʻlangan.",
    },
    "tr": {
        "pw_text": ("🔒 <b>Bot ücretlidir</b>\n\nTüm bota erişim — <b>{days} gün için {price} USDT</b>: XAUUSD altın "
                    "sinyalleri, prop sinyalleri, raporlar ve istatistikler, grafik analizi, mini uygulama ve "
                    "hesaplarınızda otomatik işlem (fiyata dahil).\n\nÖdeme olmadan bot çalışmaz. Ödemek için aşağıdaki düğmeye dokunun."),
        "pw_btn": "💳 {price} USDT öde",
        "pw_off": "🔒 Bot ücretlidir. Ödeme şu anda kullanılamıyor — lütfen yöneticiye yazın.",
        "pw_order_head": "💵 <b>Bot erişimi: {days} gün</b>",
        "pw_order_onetap": ("💵 <b>Bot erişimi: {days} gün</b>\n\nTutar: <b>{amount} USDT</b>\n\n"
                            "👇 Aşağıdaki ödeme düğmesine dokunun ve bir yöntem seçin: Telegram cüzdanı, başka bir kripto "
                            "veya borsa.\n\n⏳ Fatura <b>{until}</b> tarihine kadar geçerlidir.\n"
                            "✅ Ödemeden sonra bot erişimi 1–2 dakika içinde kendisi açar."),
        "pw_paid": "✅ Ödeme alındı! Bot erişimi <b>{until}</b> tarihine kadar açık. Otomatik işlem dahildir.",
        "pw_expiring": "⏰ Bot erişiminiz <b>{until}</b> tarihinde bitiyor. Sinyaller ve otomatik işlem durmasın diye yenileyin.",
        "pw_expired": "🔒 Bot erişiminiz sona erdi — sinyaller ve otomatik işlem durduruldu. Aşağıdaki düğmeyle yenileyin.",
        "pw_granted": "🎁 Size <b>{until}</b> tarihine kadar bot erişimi verildi.",
        "pw_forever": "süresiz",
        "pw_status": "\n\n🔓 Bot erişimi <b>{until}</b> tarihine kadar ödendi.",
    },
    "kk": {
        "pw_text": ("🔒 <b>Бот ақылы</b>\n\nБүкіл ботқа қолжетімділік — <b>{days} күнге {price} USDT</b>: XAUUSD алтын "
                    "сигналдары, проп-сигналдар, есептер мен статистика, графикті талдау, мини-қосымша және "
                    "шоттарыңыздағы автосауда (бағаға кіреді).\n\nТөлемсіз бот жұмыс істемейді. Төлеу үшін төмендегі түймені басыңыз."),
        "pw_btn": "💳 {price} USDT төлеу",
        "pw_off": "🔒 Бот ақылы. Қазір төлем қолжетімсіз — әкімшіге жазыңыз.",
        "pw_order_head": "💵 <b>Ботқа қолжетімділік: {days} күн</b>",
        "pw_order_onetap": ("💵 <b>Ботқа қолжетімділік: {days} күн</b>\n\nСомасы: <b>{amount} USDT</b>\n\n"
                            "👇 Төмендегі төлем түймесін басып, ыңғайлы тәсілді таңдаңыз: Telegram әмияны, басқа "
                            "криптовалюта немесе биржа.\n\n⏳ Шот <b>{until}</b> дейін жарамды.\n"
                            "✅ Төлемнен кейін бот 1–2 минутта қолжетімділікті өзі ашады."),
        "pw_paid": "✅ Төлем алынды! Бот <b>{until}</b> дейін ашық. Автосауда бағаға кіреді.",
        "pw_expiring": "⏰ Ботқа қолжетімділік <b>{until}</b> аяқталады. Сигналдар мен автосауда тоқтамас үшін ұзартыңыз.",
        "pw_expired": "🔒 Ботқа қолжетімділік аяқталды — сигналдар мен автосауда тоқтатылды. Төмендегі түймемен ұзартыңыз.",
        "pw_granted": "🎁 Сізге <b>{until}</b> дейін ботқа қолжетімділік ашылды.",
        "pw_forever": "мерзімсіз",
        "pw_status": "\n\n🔓 Ботқа қолжетімділік <b>{until}</b> дейін төленген.",
    },
    "ky": {
        "pw_text": ("🔒 <b>Бот акы төлөнүүчү</b>\n\nБүт ботко кирүү — <b>{days} күнгө {price} USDT</b>: XAUUSD алтын "
                    "сигналдары, проп-сигналдар, отчёттор жана статистика, графикти талдоо, мини-тиркеме жана "
                    "эсептериңиздеги автосоода (баага кирет).\n\nТөлөмсүз бот иштебейт. Төлөө үчүн төмөнкү баскычты басыңыз."),
        "pw_btn": "💳 {price} USDT төлөө",
        "pw_off": "🔒 Бот акы төлөнүүчү. Азыр төлөм жеткиликсиз — администраторго жазыңыз.",
        "pw_order_head": "💵 <b>Ботко кирүү: {days} күн</b>",
        "pw_order_onetap": ("💵 <b>Ботко кирүү: {days} күн</b>\n\nСумма: <b>{amount} USDT</b>\n\n"
                            "👇 Төмөнкү төлөм баскычын басып, ыңгайлуу ыкманы тандаңыз: Telegram капчыгы, башка "
                            "криптовалюта же биржа.\n\n⏳ Эсеп <b>{until}</b> чейин жарактуу.\n"
                            "✅ Төлөмдөн кийин бот 1–2 мүнөттө кирүүнү өзү ачат."),
        "pw_paid": "✅ Төлөм алынды! Бот <b>{until}</b> чейин ачык. Автосоода баага кирет.",
        "pw_expiring": "⏰ Ботко кирүү <b>{until}</b> бүтөт. Сигналдар жана автосоода токтобошу үчүн узартыңыз.",
        "pw_expired": "🔒 Ботко кирүү мөөнөтү бүттү — сигналдар жана автосоода токтотулду. Төмөнкү баскыч менен узартыңыз.",
        "pw_granted": "🎁 Сизге <b>{until}</b> чейин ботко кирүү ачылды.",
        "pw_forever": "мөөнөтсүз",
        "pw_status": "\n\n🔓 Ботко кирүү <b>{until}</b> чейин төлөнгөн.",
    },
    "tg": {
        "pw_text": ("🔒 <b>Бот пулакӣ аст</b>\n\nДастрасӣ ба тамоми бот — <b>{price} USDT барои {days} рӯз</b>: сигналҳои "
                    "тиллои XAUUSD, проп-сигналҳо, ҳисоботҳо ва омор, таҳлили график, мини-барнома ва савдои худкор "
                    "дар ҳисобҳои шумо (ба нарх дохил аст).\n\nБе пардохт бот кор намекунад. Барои пардохт тугмаи поёнро пахш кунед."),
        "pw_btn": "💳 Пардохти {price} USDT",
        "pw_off": "🔒 Бот пулакӣ аст. Ҳозир пардохт дастрас нест — ба маъмур нависед.",
        "pw_order_head": "💵 <b>Дастрасӣ ба бот: {days} рӯз</b>",
        "pw_order_onetap": ("💵 <b>Дастрасӣ ба бот: {days} рӯз</b>\n\nМаблағ: <b>{amount} USDT</b>\n\n"
                            "👇 Тугмаи пардохтро дар поён пахш кунед ва усули қулайро интихоб кунед: ҳамёни Telegram, "
                            "криптовалютаи дигар ё биржа.\n\n⏳ Ҳисоб то <b>{until}</b> эътибор дорад.\n"
                            "✅ Пас аз пардохт бот дар 1–2 дақиқа дастрасиро худаш мекушояд."),
        "pw_paid": "✅ Пардохт гирифта шуд! Бот то <b>{until}</b> кушода аст. Савдои худкор ба нарх дохил аст.",
        "pw_expiring": "⏰ Дастрасӣ ба бот <b>{until}</b> тамом мешавад. Барои қатъ нашудани сигналҳо ва савдои худкор дароз кунед.",
        "pw_expired": "🔒 Дастрасӣ ба бот тамом шуд — сигналҳо ва савдои худкор қатъ шуданд. Бо тугмаи поён дароз кунед.",
        "pw_granted": "🎁 Ба шумо то <b>{until}</b> дастрасӣ ба бот кушода шуд.",
        "pw_forever": "бемӯҳлат",
        "pw_status": "\n\n🔓 Дастрасӣ ба бот то <b>{until}</b> пардохт шудааст.",
    },
    "az": {
        "pw_text": ("🔒 <b>Bot ödənişlidir</b>\n\nBütün bota giriş — <b>{days} gün üçün {price} USDT</b>: XAUUSD qızıl "
                    "siqnalları, prop siqnalları, hesabatlar və statistika, qrafik təhlili, mini tətbiq və "
                    "hesablarınızda avtoticarət (qiymətə daxildir).\n\nÖdənişsiz bot işləmir. Ödəmək üçün aşağıdakı düyməyə toxunun."),
        "pw_btn": "💳 {price} USDT ödə",
        "pw_off": "🔒 Bot ödənişlidir. Hazırda ödəniş mümkün deyil — administratora yazın.",
        "pw_order_head": "💵 <b>Bota giriş: {days} gün</b>",
        "pw_order_onetap": ("💵 <b>Bota giriş: {days} gün</b>\n\nMəbləğ: <b>{amount} USDT</b>\n\n"
                            "👇 Aşağıdakı ödəniş düyməsinə toxunun və rahat üsulu seçin: Telegram pul kisəsi, başqa "
                            "kriptovalyuta və ya birja.\n\n⏳ Hesab <b>{until}</b> tarixinədək etibarlıdır.\n"
                            "✅ Ödənişdən sonra bot 1–2 dəqiqəyə girişi özü açır."),
        "pw_paid": "✅ Ödəniş alındı! Bot <b>{until}</b> tarixinədək açıqdır. Avtoticarət daxildir.",
        "pw_expiring": "⏰ Bota girişiniz <b>{until}</b> bitir. Siqnallar və avtoticarət dayanmasın deyə uzadın.",
        "pw_expired": "🔒 Bota girişiniz bitdi — siqnallar və avtoticarət dayandırıldı. Aşağıdakı düymə ilə uzadın.",
        "pw_granted": "🎁 Sizə <b>{until}</b> tarixinədək bota giriş açıldı.",
        "pw_forever": "müddətsiz",
        "pw_status": "\n\n🔓 Bota giriş <b>{until}</b> tarixinədək ödənilib.",
    },
    "tk": {
        "pw_text": ("🔒 <b>Bot tölegli</b>\n\nTutuş bota giriş — <b>{days} gün üçin {price} USDT</b>: XAUUSD altyn "
                    "signallary, prop signallary, hasabatlar we statistika, grafik derňewi, mini goşundy we "
                    "hasaplaryňyzda awtosöwda (bahasyna girýär).\n\nTölegsiz bot işlemeýär. Tölemek üçin aşakdaky düwmä basyň."),
        "pw_btn": "💳 {price} USDT töle",
        "pw_off": "🔒 Bot tölegli. Häzir töleg elýeterli däl — administratora ýazyň.",
        "pw_order_head": "💵 <b>Bota giriş: {days} gün</b>",
        "pw_order_onetap": ("💵 <b>Bota giriş: {days} gün</b>\n\nMukdar: <b>{amount} USDT</b>\n\n"
                            "👇 Aşakdaky töleg düwmesine basyň we amatly usuly saýlaň: Telegram gapjyk, başga "
                            "kriptowalýuta ýa-da birža.\n\n⏳ Hasap <b>{until}</b> çenli hereket edýär.\n"
                            "✅ Tölegden soň bot 1–2 minutda girişi özi açýar."),
        "pw_paid": "✅ Töleg alyndy! Bot <b>{until}</b> çenli açyk. Awtosöwda bahasyna girýär.",
        "pw_expiring": "⏰ Bota girişiňiz <b>{until}</b> gutarýar. Signallar we awtosöwda durmaz ýaly uzaldyň.",
        "pw_expired": "🔒 Bota girişiňiz gutardy — signallar we awtosöwda saklandy. Aşakdaky düwme bilen uzaldyň.",
        "pw_granted": "🎁 Size <b>{until}</b> çenli bota giriş açyldy.",
        "pw_forever": "möhletsiz",
        "pw_status": "\n\n🔓 Bota giriş <b>{until}</b> çenli tölenen.",
    },
    "ar": {
        "pw_text": ("🔒 <b>البوت مدفوع</b>\n\nالوصول إلى البوت بالكامل — <b>{price} USDT لمدة {days} يومًا</b>: إشارات الذهب "
                    "XAUUSD، إشارات شركات التمويل، التقارير والإحصاءات، تحليل الرسم البياني، التطبيق المصغر والتداول "
                    "الآلي على حساباتك (مشمول في السعر).\n\nلا يعمل البوت بدون دفع. اضغط الزر أدناه للدفع."),
        "pw_btn": "💳 ادفع {price} USDT",
        "pw_off": "🔒 البوت مدفوع. الدفع غير متاح الآن — يرجى مراسلة المسؤول.",
        "pw_order_head": "💵 <b>الوصول إلى البوت: {days} يومًا</b>",
        "pw_order_onetap": ("💵 <b>الوصول إلى البوت: {days} يومًا</b>\n\nالمبلغ: <b>{amount} USDT</b>\n\n"
                            "👇 اضغط زر الدفع أدناه واختر الطريقة المناسبة: محفظة Telegram أو عملة رقمية أخرى أو منصة "
                            "تداول.\n\n⏳ الفاتورة صالحة حتى <b>{until}</b>.\n"
                            "✅ بعد الدفع يفتح البوت الوصول تلقائيًا خلال 1–2 دقيقة."),
        "pw_paid": "✅ تم استلام الدفع! البوت مفتوح حتى <b>{until}</b>. التداول الآلي مشمول.",
        "pw_expiring": "⏰ ينتهي وصولك إلى البوت في <b>{until}</b>. جدّده حتى لا تتوقف الإشارات والتداول الآلي.",
        "pw_expired": "🔒 انتهى وصولك إلى البوت — توقفت الإشارات والتداول الآلي. جدّده بالزر أدناه.",
        "pw_granted": "🎁 تم منحك الوصول إلى البوت حتى <b>{until}</b>.",
        "pw_forever": "بلا تاريخ انتهاء",
        "pw_status": "\n\n🔓 الوصول إلى البوت مدفوع حتى <b>{until}</b>.",
    },
    "fa": {
        "pw_text": ("🔒 <b>ربات پولی است</b>\n\nدسترسی به کل ربات — <b>{price} USDT برای {days} روز</b>: سیگنال‌های طلای "
                    "XAUUSD، سیگنال‌های پراپ، گزارش‌ها و آمار، تحلیل نمودار، مینی‌اپ و معامله خودکار روی حساب‌های شما "
                    "(در قیمت گنجانده شده).\n\nربات بدون پرداخت کار نمی‌کند. برای پرداخت دکمه زیر را بزنید."),
        "pw_btn": "💳 پرداخت {price} USDT",
        "pw_off": "🔒 ربات پولی است. پرداخت اکنون در دسترس نیست — به مدیر پیام دهید.",
        "pw_order_head": "💵 <b>دسترسی به ربات: {days} روز</b>",
        "pw_order_onetap": ("💵 <b>دسترسی به ربات: {days} روز</b>\n\nمبلغ: <b>{amount} USDT</b>\n\n"
                            "👇 دکمه پرداخت زیر را بزنید و روش دلخواه را انتخاب کنید: کیف پول Telegram، رمزارز دیگر "
                            "یا صرافی.\n\n⏳ صورتحساب تا <b>{until}</b> معتبر است.\n"
                            "✅ پس از پرداخت، ربات ظرف ۱–۲ دقیقه خودش دسترسی را باز می‌کند."),
        "pw_paid": "✅ پرداخت دریافت شد! ربات تا <b>{until}</b> باز است. معامله خودکار شامل است.",
        "pw_expiring": "⏰ دسترسی شما به ربات در <b>{until}</b> تمام می‌شود. تمدید کنید تا سیگنال‌ها و معامله خودکار متوقف نشوند.",
        "pw_expired": "🔒 دسترسی شما به ربات تمام شد — سیگنال‌ها و معامله خودکار متوقف شدند. با دکمه زیر تمدید کنید.",
        "pw_granted": "🎁 دسترسی به ربات تا <b>{until}</b> برای شما باز شد.",
        "pw_forever": "بدون تاریخ پایان",
        "pw_status": "\n\n🔓 دسترسی به ربات تا <b>{until}</b> پرداخت شده است.",
    },
    "ur": {
        "pw_text": ("🔒 <b>بوٹ ادائیگی والا ہے</b>\n\nپورے بوٹ تک رسائی — <b>{days} دن کے لیے {price} USDT</b>: XAUUSD سونے "
                    "کے سگنل، پراپ سگنل، رپورٹس اور اعداد و شمار، چارٹ تجزیہ، منی ایپ اور آپ کے اکاؤنٹس پر خودکار "
                    "ٹریڈنگ (قیمت میں شامل)۔\n\nادائیگی کے بغیر بوٹ کام نہیں کرتا۔ ادائیگی کے لیے نیچے بٹن دبائیں۔"),
        "pw_btn": "💳 {price} USDT ادا کریں",
        "pw_off": "🔒 بوٹ ادائیگی والا ہے۔ ابھی ادائیگی دستیاب نہیں — ایڈمن کو لکھیں۔",
        "pw_order_head": "💵 <b>بوٹ تک رسائی: {days} دن</b>",
        "pw_order_onetap": ("💵 <b>بوٹ تک رسائی: {days} دن</b>\n\nرقم: <b>{amount} USDT</b>\n\n"
                            "👇 نیچے ادائیگی کا بٹن دبائیں اور آسان طریقہ منتخب کریں: Telegram والیٹ، کوئی اور کرپٹو "
                            "یا ایکسچینج۔\n\n⏳ بل <b>{until}</b> تک درست ہے۔\n"
                            "✅ ادائیگی کے بعد بوٹ 1–2 منٹ میں خود رسائی کھول دے گا۔"),
        "pw_paid": "✅ ادائیگی موصول ہو گئی! بوٹ <b>{until}</b> تک کھلا ہے۔ خودکار ٹریڈنگ شامل ہے۔",
        "pw_expiring": "⏰ آپ کی بوٹ تک رسائی <b>{until}</b> کو ختم ہو رہی ہے۔ سگنل اور خودکار ٹریڈنگ نہ رکیں، اس لیے تجدید کریں۔",
        "pw_expired": "🔒 آپ کی بوٹ تک رسائی ختم ہو گئی — سگنل اور خودکار ٹریڈنگ روک دی گئی۔ نیچے بٹن سے تجدید کریں۔",
        "pw_granted": "🎁 آپ کو <b>{until}</b> تک بوٹ تک رسائی دی گئی ہے۔",
        "pw_forever": "بغیر اختتامی تاریخ",
        "pw_status": "\n\n🔓 بوٹ تک رسائی <b>{until}</b> تک ادا شدہ ہے۔",
    },
    "hi": {
        "pw_text": ("🔒 <b>बॉट पेड है</b>\n\nपूरे बॉट का एक्सेस — <b>{days} दिनों के लिए {price} USDT</b>: XAUUSD गोल्ड "
                    "सिग्नल, प्रॉप सिग्नल, रिपोर्ट और आँकड़े, चार्ट विश्लेषण, मिनी ऐप और आपके खातों पर ऑटो ट्रेडिंग "
                    "(कीमत में शामिल)।\n\nभुगतान के बिना बॉट काम नहीं करता। भुगतान के लिए नीचे बटन दबाएँ।"),
        "pw_btn": "💳 {price} USDT भुगतान करें",
        "pw_off": "🔒 बॉट पेड है। अभी भुगतान उपलब्ध नहीं है — कृपया एडमिन को लिखें।",
        "pw_order_head": "💵 <b>बॉट एक्सेस: {days} दिन</b>",
        "pw_order_onetap": ("💵 <b>बॉट एक्सेस: {days} दिन</b>\n\nराशि: <b>{amount} USDT</b>\n\n"
                            "👇 नीचे भुगतान बटन दबाएँ और कोई भी तरीका चुनें: Telegram वॉलेट, दूसरी क्रिप्टो या "
                            "एक्सचेंज।\n\n⏳ बिल <b>{until}</b> तक मान्य है।\n"
                            "✅ भुगतान के बाद बॉट 1–2 मिनट में खुद एक्सेस खोल देगा।"),
        "pw_paid": "✅ भुगतान मिल गया! बॉट <b>{until}</b> तक खुला है। ऑटो ट्रेडिंग शामिल है।",
        "pw_expiring": "⏰ आपका बॉट एक्सेस <b>{until}</b> को खत्म होगा। सिग्नल और ऑटो ट्रेडिंग न रुकें, इसलिए रिन्यू करें।",
        "pw_expired": "🔒 आपका बॉट एक्सेस खत्म हो गया — सिग्नल और ऑटो ट्रेडिंग रुक गए। नीचे बटन से रिन्यू करें।",
        "pw_granted": "🎁 आपको <b>{until}</b> तक बॉट एक्सेस दिया गया है।",
        "pw_forever": "बिना समाप्ति तिथि",
        "pw_status": "\n\n🔓 बॉट एक्सेस <b>{until}</b> तक भुगतान किया हुआ है।",
    },
    "es": {
        "pw_text": ("🔒 <b>El bot es de pago</b>\n\nAcceso a todo el bot — <b>{price} USDT por {days} días</b>: señales de oro "
                    "XAUUSD, señales prop, informes y estadísticas, análisis de gráficos, la mini app y trading automático "
                    "en tus cuentas (incluido en el precio).\n\nEl bot no funciona sin pago. Pulsa el botón de abajo para pagar."),
        "pw_btn": "💳 Pagar {price} USDT",
        "pw_off": "🔒 El bot es de pago. El pago no está disponible ahora — escribe al administrador.",
        "pw_order_head": "💵 <b>Acceso al bot: {days} días</b>",
        "pw_order_onetap": ("💵 <b>Acceso al bot: {days} días</b>\n\nImporte: <b>{amount} USDT</b>\n\n"
                            "👇 Pulsa el botón de pago de abajo y elige cómo pagar: billetera de Telegram, otra cripto o "
                            "un exchange.\n\n⏳ La factura es válida hasta <b>{until}</b>.\n"
                            "✅ Tras el pago, el bot abre el acceso solo en 1–2 minutos."),
        "pw_paid": "✅ ¡Pago recibido! El bot está abierto hasta <b>{until}</b>. El trading automático está incluido.",
        "pw_expiring": "⏰ Tu acceso al bot termina el <b>{until}</b>. Renuévalo para que las señales y el trading automático no se detengan.",
        "pw_expired": "🔒 Tu acceso al bot ha terminado — las señales y el trading automático se detuvieron. Renueva con el botón de abajo.",
        "pw_granted": "🎁 Se te ha dado acceso al bot hasta <b>{until}</b>.",
        "pw_forever": "sin fecha de fin",
        "pw_status": "\n\n🔓 El acceso al bot está pagado hasta <b>{until}</b>.",
    },
    "pt": {
        "pw_text": ("🔒 <b>O bot é pago</b>\n\nAcesso a todo o bot — <b>{price} USDT por {days} dias</b>: sinais de ouro "
                    "XAUUSD, sinais prop, relatórios e estatísticas, análise de gráfico, o mini app e trading automático "
                    "nas suas contas (incluído no preço).\n\nO bot não funciona sem pagamento. Toque no botão abaixo para pagar."),
        "pw_btn": "💳 Pagar {price} USDT",
        "pw_off": "🔒 O bot é pago. O pagamento não está disponível agora — escreva ao administrador.",
        "pw_order_head": "💵 <b>Acesso ao bot: {days} dias</b>",
        "pw_order_onetap": ("💵 <b>Acesso ao bot: {days} dias</b>\n\nValor: <b>{amount} USDT</b>\n\n"
                            "👇 Toque no botão de pagamento abaixo e escolha como pagar: carteira do Telegram, outra "
                            "cripto ou uma corretora.\n\n⏳ A fatura vale até <b>{until}</b>.\n"
                            "✅ Após o pagamento, o bot libera o acesso sozinho em 1–2 minutos."),
        "pw_paid": "✅ Pagamento recebido! O bot está liberado até <b>{until}</b>. O trading automático está incluído.",
        "pw_expiring": "⏰ Seu acesso ao bot termina em <b>{until}</b>. Renove para que os sinais e o trading automático não parem.",
        "pw_expired": "🔒 Seu acesso ao bot terminou — sinais e trading automático foram parados. Renove pelo botão abaixo.",
        "pw_granted": "🎁 Você recebeu acesso ao bot até <b>{until}</b>.",
        "pw_forever": "sem data de término",
        "pw_status": "\n\n🔓 O acesso ao bot está pago até <b>{until}</b>.",
    },
    "fr": {
        "pw_text": ("🔒 <b>Le bot est payant</b>\n\nAccès à tout le bot — <b>{price} USDT pour {days} jours</b> : signaux or "
                    "XAUUSD, signaux prop, rapports et statistiques, analyse de graphique, la mini-app et le trading "
                    "automatique sur vos comptes (inclus dans le prix).\n\nLe bot ne fonctionne pas sans paiement. Appuyez sur le bouton ci-dessous pour payer."),
        "pw_btn": "💳 Payer {price} USDT",
        "pw_off": "🔒 Le bot est payant. Le paiement n’est pas disponible pour le moment — écrivez à l’administrateur.",
        "pw_order_head": "💵 <b>Accès au bot : {days} jours</b>",
        "pw_order_onetap": ("💵 <b>Accès au bot : {days} jours</b>\n\nMontant : <b>{amount} USDT</b>\n\n"
                            "👇 Appuyez sur le bouton de paiement ci-dessous et choisissez un moyen : portefeuille "
                            "Telegram, autre crypto ou plateforme d’échange.\n\n⏳ La facture est valable jusqu’au <b>{until}</b>.\n"
                            "✅ Après le paiement, le bot ouvre l’accès tout seul en 1–2 minutes."),
        "pw_paid": "✅ Paiement reçu ! Le bot est ouvert jusqu’au <b>{until}</b>. Le trading automatique est inclus.",
        "pw_expiring": "⏰ Votre accès au bot se termine le <b>{until}</b>. Renouvelez-le pour que les signaux et le trading automatique ne s’arrêtent pas.",
        "pw_expired": "🔒 Votre accès au bot est terminé — signaux et trading automatique arrêtés. Renouvelez avec le bouton ci-dessous.",
        "pw_granted": "🎁 Vous avez reçu l’accès au bot jusqu’au <b>{until}</b>.",
        "pw_forever": "sans date de fin",
        "pw_status": "\n\n🔓 L’accès au bot est payé jusqu’au <b>{until}</b>.",
    },
    "de": {
        "pw_text": ("🔒 <b>Der Bot ist kostenpflichtig</b>\n\nZugang zum ganzen Bot — <b>{price} USDT für {days} Tage</b>: "
                    "XAUUSD-Goldsignale, Prop-Signale, Berichte und Statistiken, Chartanalyse, die Mini-App und "
                    "automatischer Handel auf Ihren Konten (im Preis enthalten).\n\nOhne Zahlung funktioniert der Bot nicht. Tippen Sie unten, um zu bezahlen."),
        "pw_btn": "💳 {price} USDT bezahlen",
        "pw_off": "🔒 Der Bot ist kostenpflichtig. Zahlung ist gerade nicht möglich — bitte schreiben Sie dem Admin.",
        "pw_order_head": "💵 <b>Bot-Zugang: {days} Tage</b>",
        "pw_order_onetap": ("💵 <b>Bot-Zugang: {days} Tage</b>\n\nBetrag: <b>{amount} USDT</b>\n\n"
                            "👇 Tippen Sie unten auf Bezahlen und wählen Sie einen Weg: Telegram-Wallet, andere Krypto "
                            "oder eine Börse.\n\n⏳ Die Rechnung gilt bis <b>{until}</b>.\n"
                            "✅ Nach der Zahlung öffnet der Bot den Zugang selbst in 1–2 Minuten."),
        "pw_paid": "✅ Zahlung erhalten! Der Bot ist bis <b>{until}</b> freigeschaltet. Automatischer Handel ist enthalten.",
        "pw_expiring": "⏰ Ihr Bot-Zugang endet am <b>{until}</b>. Verlängern Sie, damit Signale und automatischer Handel nicht stoppen.",
        "pw_expired": "🔒 Ihr Bot-Zugang ist abgelaufen — Signale und automatischer Handel sind gestoppt. Verlängern mit dem Button unten.",
        "pw_granted": "🎁 Sie haben Zugang zum Bot bis <b>{until}</b> erhalten.",
        "pw_forever": "ohne Enddatum",
        "pw_status": "\n\n🔓 Der Bot-Zugang ist bis <b>{until}</b> bezahlt.",
    },
    "id": {
        "pw_text": ("🔒 <b>Bot ini berbayar</b>\n\nAkses ke seluruh bot — <b>{price} USDT untuk {days} hari</b>: sinyal emas "
                    "XAUUSD, sinyal prop, laporan dan statistik, analisis grafik, mini app, dan trading otomatis di akun "
                    "Anda (termasuk dalam harga).\n\nBot tidak berfungsi tanpa pembayaran. Ketuk tombol di bawah untuk membayar."),
        "pw_btn": "💳 Bayar {price} USDT",
        "pw_off": "🔒 Bot ini berbayar. Pembayaran sedang tidak tersedia — silakan hubungi admin.",
        "pw_order_head": "💵 <b>Akses bot: {days} hari</b>",
        "pw_order_onetap": ("💵 <b>Akses bot: {days} hari</b>\n\nJumlah: <b>{amount} USDT</b>\n\n"
                            "👇 Ketuk tombol bayar di bawah dan pilih cara yang nyaman: dompet Telegram, kripto lain atau "
                            "bursa.\n\n⏳ Tagihan berlaku sampai <b>{until}</b>.\n"
                            "✅ Setelah pembayaran, bot membuka akses sendiri dalam 1–2 menit."),
        "pw_paid": "✅ Pembayaran diterima! Bot terbuka sampai <b>{until}</b>. Trading otomatis sudah termasuk.",
        "pw_expiring": "⏰ Akses bot Anda berakhir pada <b>{until}</b>. Perpanjang agar sinyal dan trading otomatis tidak berhenti.",
        "pw_expired": "🔒 Akses bot Anda telah berakhir — sinyal dan trading otomatis dihentikan. Perpanjang dengan tombol di bawah.",
        "pw_granted": "🎁 Anda diberi akses ke bot sampai <b>{until}</b>.",
        "pw_forever": "tanpa batas waktu",
        "pw_status": "\n\n🔓 Akses bot dibayar sampai <b>{until}</b>.",
    },
    "vi": {
        "pw_text": ("🔒 <b>Bot có trả phí</b>\n\nTruy cập toàn bộ bot — <b>{price} USDT cho {days} ngày</b>: tín hiệu vàng "
                    "XAUUSD, tín hiệu prop, báo cáo và thống kê, phân tích biểu đồ, mini app và giao dịch tự động trên "
                    "tài khoản của bạn (đã gồm trong giá).\n\nBot không hoạt động nếu chưa thanh toán. Nhấn nút bên dưới để thanh toán."),
        "pw_btn": "💳 Thanh toán {price} USDT",
        "pw_off": "🔒 Bot có trả phí. Hiện chưa thể thanh toán — vui lòng nhắn cho quản trị viên.",
        "pw_order_head": "💵 <b>Truy cập bot: {days} ngày</b>",
        "pw_order_onetap": ("💵 <b>Truy cập bot: {days} ngày</b>\n\nSố tiền: <b>{amount} USDT</b>\n\n"
                            "👇 Nhấn nút thanh toán bên dưới và chọn cách thuận tiện: ví Telegram, tiền mã hóa khác hoặc "
                            "sàn giao dịch.\n\n⏳ Hóa đơn có hiệu lực đến <b>{until}</b>.\n"
                            "✅ Sau khi thanh toán, bot tự mở quyền truy cập trong 1–2 phút."),
        "pw_paid": "✅ Đã nhận thanh toán! Bot mở đến <b>{until}</b>. Đã gồm giao dịch tự động.",
        "pw_expiring": "⏰ Quyền truy cập bot của bạn kết thúc vào <b>{until}</b>. Hãy gia hạn để tín hiệu và giao dịch tự động không dừng.",
        "pw_expired": "🔒 Quyền truy cập bot đã hết — tín hiệu và giao dịch tự động đã dừng. Gia hạn bằng nút bên dưới.",
        "pw_granted": "🎁 Bạn được cấp quyền truy cập bot đến <b>{until}</b>.",
        "pw_forever": "không thời hạn",
        "pw_status": "\n\n🔓 Quyền truy cập bot đã thanh toán đến <b>{until}</b>.",
    },
}
