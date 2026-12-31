"""Настройки из переменных окружения (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _ids(v: str) -> set[int]:
    return {int(x) for x in v.replace(";", ",").split(",") if x.strip().isdigit()}


@dataclass(frozen=True)
class Config:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    admin_ids: set[int] = field(default_factory=lambda: _ids(os.getenv("ADMIN_IDS", "")))
    db_path: str = os.getenv("DB_PATH", "goldbot.db")

    # рынок
    data_provider: str = os.getenv("DATA_PROVIDER", "twelvedata")   # twelvedata | oanda
    twelvedata_key: str = os.getenv("TWELVEDATA_API_KEY", "")
    oanda_token: str = os.getenv("OANDA_TOKEN", "")
    oanda_live: bool = os.getenv("OANDA_LIVE", "0") == "1"
    # откуда брать текущую цену каждые CHECK_INTERVAL секунд: пусто — тот же источник,
    # goldapi — gold-api.com (бесплатно, без ключа), finnhub — Finnhub (золото только в платном тарифе)
    price_provider: str = os.getenv("PRICE_PROVIDER", "")
    # Swissquote — бесплатная цена брокера в реальном времени без ключа; идёт первой, PRICE_PROVIDER — запасной
    swissquote: bool = os.getenv("SWISSQUOTE", "1") != "0"
    finnhub_key: str = os.getenv("FINNHUB_API_KEY", "")
    finnhub_symbol: str = os.getenv("FINNHUB_SYMBOL", "OANDA:XAU_USD")
    check_interval: int = int(os.getenv("CHECK_INTERVAL", "15"))     # секунд
    strategy: str = os.getenv("STRATEGY", "all")  # all | ключ стратегии | несколько через запятую (см. .env.example)
    sl_pips: float = float(os.getenv("SL_PIPS", "100"))
    tp_pips: float = float(os.getenv("TP_PIPS", "200"))
    # стоп и тейк по волатильности: SL_ATR × ATR(14) и TP_ATR × ATR(14) свечей стратегии, у каждого сигнала свои.
    # 0 — фиксированные SL_PIPS / TP_PIPS. Стоп не меньше SL_MIN_PIPS.
    sl_atr: float = float(os.getenv("SL_ATR", "2"))
    tp_atr: float = float(os.getenv("TP_ATR", "3"))
    sl_min_pips: float = float(os.getenv("SL_MIN_PIPS", "50"))
    # фиксация части прибыли (reports/manage_research.md): цена прошла PARTIAL_R стопов — закрыть PARTIAL_PCT %
    # позиции и перенести стоп остатка в безубыток; тейк остатка — FINAL_TP_R стопов (PARTIAL_R=0 — выключено,
    # тогда тейк по TP_ATR / TP_PIPS как раньше)
    partial_r: float = float(os.getenv("PARTIAL_R", "1"))
    partial_pct: float = float(os.getenv("PARTIAL_PCT", "50"))
    final_tp_r: float = float(os.getenv("FINAL_TP_R", "3"))
    # трендовые стратегии (reports/edge_research.md): тейк остатка — TREND_TP_R стопов вместо FINAL_TP_R
    # (тренд у них часто идёт дальше 3R). amd — с 22.12.2026 (reports/profit7_research.md).
    # Проп-счета не меняются: там свой тейк PROP_TP_R. 0 — как у всех
    trend_tp_r: float = float(os.getenv("TREND_TP_R", "4"))
    trend_tp_keys: tuple[str, ...] = tuple(x.strip() for x in os.getenv(
        "TREND_TP_KEYS", "squeeze,donchian_h1,days5,kama_h4,klinger_h4,amd").split(",") if x.strip())
    # 1 — закрывать сделку в прибыли, когда стратегия бота даёт сигнал в обратную сторону (разворот)
    reversal_close: bool = os.getenv("REVERSAL_CLOSE", "1") not in ("0", "false", "no", "")
    reversal_min_pips: float = float(os.getenv("REVERSAL_MIN_PIPS", "10"))
    # тренд или боковик (reports/ideas_research.md): стратегии пробоя ADX_KEYS не дают сигнал подписчикам и
    # на обычные счета, когда ADX(14) их таймфрейма ≥ ADX_MAX (рынок уже разогнан). На проп-счетах — как раньше:
    # такой сигнал торгуется только там (по симуляции челленджей фильтр на проп-счетах хуже). 0 — выключено
    adx_max: float = float(os.getenv("ADX_MAX", "25"))
    adx_keys: tuple[str, ...] = tuple(
        x.strip() for x in os.getenv("ADX_KEYS", "squeeze,donchian").split(",") if x.strip())
    # свечной анализ (reports/candle_research.md): пин-бар H1 против сигнала на последних CANDLE_PIN_HOURS
    # закрытых свечах H1 (молот на дне — не продаём, падающая звезда на вершине — не покупаем). 0 — выключено
    candle_pin_hours: int = int(os.getenv("CANDLE_PIN_HOURS", "2"))
    # две стратегии согласны (reports/profit_research.md): другая стратегия дала сигнал в ту же сторону за
    # последние CONFLUENCE_MIN минут — лот × CONFLUENCE_STRONG, иначе × CONFLUENCE_SINGLE (обычные счета и лот
    # в сигнале; проп-счета — как раньше). 1 и 1 — выключено
    confluence_min: int = int(os.getenv("CONFLUENCE_MIN", "60"))
    confluence_single: float = float(os.getenv("CONFLUENCE_SINGLE", "0.75"))
    confluence_strong: float = float(os.getenv("CONFLUENCE_STRONG", "1.5"))
    # тиковый объём сигнальной свечи (reports/edge_research.md): объём ниже VOLUME_LOW от среднего за
    # VOLUME_BARS прошлых свечей — лот × VOLUME_CUT, выше VOLUME_HIGH — × VOLUME_BOOST (в среднем риск тот же).
    # Обычные счета и лот в сигнале; проп-счета — как раньше. Нет объёма в свечах — × 1. VOLUME_BARS=0 — выключено
    # вес риска по стратегиям (reports/edge2_research.md): у стратегий с большей прибылью на сделку лот больше,
    # у слабых — меньше, в среднем риск тот же. Обычные счета и лот в сигнале; проп-счета — как раньше.
    # pdl и повторный вход re ×1.5 — с 22.12.2026 (reports/profit7_research.md)
    # «ключ:множитель» через запятую, кого нет в списке — × 1; пусто — выключено
    strategy_risk: dict[str, float] = field(default_factory=lambda: {
        k.strip(): float(v) for k, v in (x.split(":") for x in os.getenv(
            "STRATEGY_RISK", "squeeze:1.5,donchian_h1:1.5,days5:1.5,amd:1.5,kama_h4:1.5,klinger_h4:1.5,"
                             "pdl:1.5,re:1.5,asia:0.6,liq_m15:0.6,donchian:0.6").split(",") if ":" in x)})
    # потолок множителя лота (согласие × объём × вес стратегии): не больше SIZE_CAP % риска при базовом 1 %
    # (reports/trade_0112_research.md: ×1.5 — худший день −6.7 % вместо −9.1 %, прибыль +675 % вместо +884 %); 0 — без потолка.
    # С 29.12.2026 — 2: +1180 % вместо +983 %, просадка 25.6 % вместо 22.5 %, лучше на обеих половинах истории
    # (reports/profit7_research.md). Проп-счета не затрагивает
    size_cap: float = float(os.getenv("SIZE_CAP", "2"))
    # рынок подтвердил направление (reports/profit6_research.md): в ту же сторону открыта сделка в прибыли ≥ CONFIRM_R
    # её стопа — лот нового сигнала × CONFIRM_SIZE (потолок SIZE_CAP тот же). +823 % против +781 %; × 2 вместо × 1.5 —
    # с 22.12.2026 (reports/profit7_research.md). 1 — выключить
    confirm_size: float = float(os.getenv("CONFIRM_SIZE", "2"))
    confirm_r: float = float(os.getenv("CONFIRM_R", "1.0"))
    # повторный вход после выноса стопа (reports/reentry_research.md): стоп, а закрытие M15 в течение REENTRY_BARS
    # свечей вернулось за уровень стопа — сигнал в ту же сторону. 0 — выключить
    reentry_bars: int = int(os.getenv("REENTRY_BARS", "2"))
    volume_bars: int = int(os.getenv("VOLUME_BARS", "20"))
    volume_low: float = float(os.getenv("VOLUME_LOW", "1.0"))
    volume_high: float = float(os.getenv("VOLUME_HIGH", "1.5"))
    volume_cut: float = float(os.getenv("VOLUME_CUT", "0.75"))
    volume_boost: float = float(os.getenv("VOLUME_BOOST", "1.25"))
    # «стена объёма» (reports/volprofile_research.md): цена с наибольшим тиковым объёмом за VOLUME_WALL_DAYS прошлых
    # дней стоит по ходу сделки ближе VOLUME_WALL_ATR ATR (M15) — на обычные счета сигнал не даём (+917 % против +883 %),
    # на проп-счета идёт как раньше (там фильтр замедляет челлендж). 0 — выключить
    volume_wall_days: int = int(os.getenv("VOLUME_WALL_DAYS", "5"))
    volume_wall_atr: float = float(os.getenv("VOLUME_WALL_ATR", "1.0"))
    # лот по капиталу подписчика (по умолчанию risk 1%): table — таблица ($50→0.01, $100→0.02, $200→0.03, +0.01 за $100),
    # risk — стоп забирает не больше LOT_RISK_PCT % капитала
    # «вы опоздали»: если цена ушла от входа в сторону тейка на столько пипсов — предупреждаем не входить
    late_pips: float = float(os.getenv("LATE_PIPS", "30"))
    # после стольких стопов подряд за день бот закрывает торговый день (0 — не закрывать)
    max_sl_streak: int = int(os.getenv("MAX_SL_STREAK", "0"))
    lot_mode: str = os.getenv("LOT_MODE", "risk")
    lot_risk_pct: float = float(os.getenv("LOT_RISK_PCT", "1"))

    # подписка
    # сигналы бесплатные для всех; TRIAL_DAYS / SUB_DAYS / SUB_PRICE_STARS больше не действуют

    # пауза сигналов вокруг важных новостей США (минуты до и после; 0 — выключено)
    news_pause_min: int = int(os.getenv("NEWS_PAUSE_MIN", "30"))
    news_pause_impact: tuple[str, ...] = tuple(
        x.strip() for x in os.getenv("NEWS_PAUSE_IMPACT", "High").split(",") if x.strip())

    # 1 — не давать сигнал против сильного фона новостей (оценка Claude раз в час); 0 — только писать фон
    news_filter: bool = os.getenv("NEWS_FILTER", "1") not in ("0", "false", "no", "")
    # как часто обновлять оценку фона новостей, минут (раньше — раз в час)
    news_bias_min: int = int(os.getenv("NEWS_BIAS_MIN", "15"))
    # срочные новости: каждые NEWS_BREAKING_SEC секунд — новые заголовки из NEWS_BREAKING_FEEDS, оценка Claude только
    # если появились новые. Сильная новость — NEWS_BREAKING_BLOCK_MIN минут без сигналов против неё и сигнал «news» в её
    # сторону с лотом × NEWS_SIGNAL_SIZE (NEWS_SIGNALS=0 — только блокировать). NEWS_BREAKING_SEC=0 — выключить
    news_breaking_sec: int = int(os.getenv("NEWS_BREAKING_SEC", "120"))
    news_signals: bool = os.getenv("NEWS_SIGNALS", "1") not in ("0", "false", "no", "")
    news_signal_size: float = float(os.getenv("NEWS_SIGNAL_SIZE", "0.5"))
    news_breaking_block_min: int = int(os.getenv("NEWS_BREAKING_BLOCK_MIN", "60"))
    news_breaking_feeds: tuple[str, ...] = tuple(
        u.strip() for u in os.getenv(
            "NEWS_BREAKING_FEEDS",
            # FXStreet напрямую (раньше с сервера отвечал 403 — тогда остаются остальные) и через Google News,
            # ForexLive — быстрая лента срочных заголовков, Google News за последний час
            "https://www.fxstreet.com/rss/news,"
            "https://news.google.com/rss/search?q=site:fxstreet.com+gold+OR+XAUUSD+when:1h&hl=en-US&gl=US&ceid=US:en,"
            "https://www.forexlive.com/feed/news,"
            "https://news.google.com/rss/search?q=gold+OR+XAUUSD+OR+Fed+OR+war+OR+missile+OR+sanctions+OR+tariffs"
            "+when:1h&hl=en-US&gl=US&ceid=US:en").split(",") if u.strip())

    # за сколько минут до важной новости США закрывать открытые сделки и предупреждать всех (0 — выкл.)
    news_close_min: int = int(os.getenv("NEWS_CLOSE_MIN", "30"))
    # 1 — торговать и во время важных новостей: без паузы и без закрытия сделок перед новостью,
    # сигнал проверяется свежей оценкой новости и геополитики; админ переключает /newstrade on|off
    news_trade: bool = os.getenv("NEWS_TRADE", "1") not in ("0", "false", "no", "")
    # и в этом режиме не входить за NEWS_HOT_BEFORE минут до выхода новости и NEWS_HOT_AFTER минут после
    news_hot_before: int = int(os.getenv("NEWS_HOT_BEFORE", "10"))
    news_hot_after: int = int(os.getenv("NEWS_HOT_AFTER", "15"))
    # проп-счета: за столько минут до NFP, CPI и решения ФРС закрыть их сделки и не входить до конца паузы
    # выхода новости (reports/news_research.md; 0 — выкл.). Какие новости — шаблон по названию в календаре
    prop_news_close_min: int = int(os.getenv("PROP_NEWS_CLOSE_MIN", "30"))
    # все счета: за столько минут до NFP, CPI и ФРС сделкам в прибыли — половину закрыть и стоп в безубыток,
    # в прибыли ≥ NEWS_GUARD_CLOSE_R стопов — закрыть целиком; новых входов нет до +NEWS_HOT_AFTER мин после
    # новости (reports/nfp_close_research.md; 0 — выкл.)
    news_guard_min: int = int(os.getenv("NEWS_GUARD_MIN", "30"))
    news_guard_close_r: float = float(os.getenv("NEWS_GUARD_CLOSE_R", "2"))
    prop_news_titles: str = os.getenv("PROP_NEWS_TITLES", r"non-farm|\bcpi\b|federal funds rate|fomc statement")
    # утренний разбор рынка в это местное время (пн–пт); пусто — выключен
    morning_review: str = os.getenv("MORNING_REVIEW", "08:00")
    # итоги недели всем в воскресенье в это местное время; пусто — выключено
    weekly_report: str = os.getenv("WEEKLY_REPORT", "12:00")
    # итоги торгового дня всем и в канал, когда рынок золота закрывается (пн–пт, 17:00 по Нью-Йорку:
    # 21:00 UTC летом, 22:00 UTC зимой), через DAILY_REPORT_DELAY_MIN минут; DAILY_REPORT=0 — выключено,
    # DAILY_REPORT_EMPTY=0 — не отправлять в день без сделок
    daily_report: bool = os.getenv("DAILY_REPORT", "1") not in ("0", "false", "no", "")
    daily_report_delay_min: int = int(os.getenv("DAILY_REPORT_DELAY_MIN", "5"))
    daily_report_empty: bool = os.getenv("DAILY_REPORT_EMPTY", "1") not in ("0", "false", "no", "")
    # админам: сообщения об ошибках бота (не чаще раза в ALERT_REPEAT_MIN минут на одну и ту же ошибку),
    # о том, что рынок не проверяется дольше ALERT_STALL_MIN минут, и о перезапуске
    admin_alerts: bool = os.getenv("ADMIN_ALERTS", "1") not in ("0", "false", "no", "")
    alert_repeat_min: int = int(os.getenv("ALERT_REPEAT_MIN", "30"))
    alert_stall_min: int = int(os.getenv("ALERT_STALL_MIN", "5"))
    # нет связи с Telegram дольше ALERT_TG_MIN минут — админу одно сообщение, когда связь вернётся
    # (короткие обрывы бот переживает сам и о них не пишет)
    alert_tg_min: int = int(os.getenv("ALERT_TG_MIN", "5"))
    # внешний сторож: бот раз в HEALTHCHECK_SEC секунд отмечается по ссылке HEALTHCHECK_URL (бесплатно — healthchecks.io).
    # Отметки нет (сервер выключен, бот упал) — сервис сам пишет в Telegram. Рынок не проверяется или нет связи с
    # Telegram — бот шлёт /fail, сервис тоже сообщит. Пусто — выключено
    healthcheck_url: str = os.getenv("HEALTHCHECK_URL", "").strip()
    healthcheck_sec: int = int(os.getenv("HEALTHCHECK_SEC", "300"))
    # прокси для связи с Telegram, если хостинг или провайдер её режет: http://user:pass@host:port
    # или socks5://user:pass@host:port. Пусто — напрямую
    telegram_proxy: str = os.getenv("TELEGRAM_PROXY", "").strip()
    # копия базы каждый день в BACKUP_TIME (местное время): в папку backups рядом с базой (хранится BACKUP_KEEP
    # штук) и файлом админам в Telegram (BACKUP_TO_ADMIN=0 — не присылать); пусто — выключено
    backup_time: str = os.getenv("BACKUP_TIME", "03:00")
    backup_keep: int = int(os.getenv("BACKUP_KEEP", "7"))
    backup_to_admin: bool = os.getenv("BACKUP_TO_ADMIN", "1") not in ("0", "false", "no", "")

    # новости
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
    # ИИ-мозг в теневом режиме: Claude оценивает каждый сигнал («взял бы»/«пропустил бы»), торговлю не меняет;
    # итоги — /aibrain у админа. AI_BRAIN=0 — выключить. AI_BRAIN_MODEL — модель (пусто — ANTHROPIC_MODEL)
    ai_brain: bool = os.getenv("AI_BRAIN", "1") not in ("0", "false", "no", "")
    ai_brain_model: str = os.getenv("AI_BRAIN_MODEL", "").strip() or os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
    # ИИ-трейдер (виртуальные сделки): Claude раз в AI_TRADER_MIN минут, пока рынок открыт и нет его открытой сделки,
    # сам смотрит график и новости и решает — BUY, SELL или ждать, со своим стопом и тейком. Сделки виртуальные:
    # сообщения только админу, бот сам считает итог (/aitrader). Подписчиков, автоторговлю и проп НЕ трогает.
    # AI_TRADER=0 — выключить (или /aitrader off). AI_TRADER_MODEL — модель (пусто — ANTHROPIC_MODEL)
    ai_trader: bool = os.getenv("AI_TRADER", "1") not in ("0", "false", "no", "")
    ai_trader_model: str = os.getenv("AI_TRADER_MODEL", "").strip() or os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
    ai_trader_min: int = int(os.getenv("AI_TRADER_MIN", "60"))
    # испытательный срок: через столько дней после первого ответа Claude — итог админу (0 — без итога)
    ai_trader_trial_days: int = int(os.getenv("AI_TRADER_TRIAL_DAYS", "30"))
    # разбор графика по скриншоту (Claude): сколько разборов в день бесплатно у подписчика (админам без лимита);
    # 0 — выключить
    chart_ai_daily: int = int(os.getenv("CHART_AI_DAILY", "3"))
    news_feeds: tuple[str, ...] = tuple(
        u.strip() for u in os.getenv(
            "NEWS_FEEDS",
            # Google News отдаёт свежие заголовки и серверам в дата-центрах (FXStreet отвечает 403)
            "https://news.google.com/rss/search?q=gold+price+OR+XAUUSD+OR+bullion+when:1d"
            "&hl=en-US&gl=US&ceid=US:en,"
            "https://news.google.com/rss/search?q=%22Federal+Reserve%22+OR+Fed+OR+dollar+OR+inflation"
            "+OR+%22Treasury+yields%22+when:1d&hl=en-US&gl=US&ceid=US:en,"
            # геополитика: войны, санкции, конфликты, пошлины
            "https://news.google.com/rss/search?q=war+OR+sanctions+OR+geopolitical+OR+missile+OR+ceasefire"
            "+OR+Iran+OR+Israel+OR+Ukraine+OR+Taiwan+OR+tariffs+when:1d&hl=en-US&gl=US&ceid=US:en,"
            "https://www.investing.com/rss/news_11.rss,"
            "https://www.investing.com/rss/news_95.rss",
        ).split(",") if u.strip()
    )
    display_tz: str = os.getenv("DISPLAY_TZ", "Asia/Tashkent")

    # автоторговля на счетах подписчиков через MetaApi (metaapi.cloud); без токена функция выключена
    metaapi_token: str = os.getenv("METAAPI_TOKEN", "")
    metaapi_region: str = os.getenv("METAAPI_REGION", "")           # пусто — регион по умолчанию MetaApi
    # какие счета подключают подписчики: real — реальные и проп-счета FundedNext (демо нет), demo — только демо
    # и проп-счета, any — любые. Админ может подключить любой счёт. (Прежний AUTOTRADE_DEMO_ONLY больше не читается.)
    autotrade_accounts: str = os.getenv("AUTOTRADE_ACCOUNTS", "any").strip().lower()
    autotrade_demo_only: bool = autotrade_accounts == "demo"
    autotrade_real_only: bool = autotrade_accounts == "real"
    autotrade_risk_pct: float = float(os.getenv("AUTOTRADE_RISK_PCT", os.getenv("LOT_RISK_PCT", "1")))
    autotrade_max_lot: float = float(os.getenv("AUTOTRADE_MAX_LOT", "1"))
    # риск на сделку, который подписчик может выбрать для своего счёта (кнопка «Риск» в меню автоторговли):
    # спокойный, обычный, смелый. Пусто — выбора нет, у всех AUTOTRADE_RISK_PCT
    autotrade_risk_choices: tuple[float, ...] = tuple(
        float(x) for x in os.getenv("AUTOTRADE_RISK_CHOICES", "0.5,1,2").replace(" ", "").split(",") if x)
    # режим «🚀 Разгон» обычного счёта (кнопка в меню автоторговли, reports/boost_research.md): риск BOOST_RISK_PCT %
    # на сделку с ростом лота от средств, не больше BOOST_MAX_OPEN сделок бота сразу; баланс вырос в BOOST_GOAL_X раз —
    # разгон выключается сам (цель), упал на BOOST_STOP_PCT % от начала — тоже (защита). Риск выше 2 % по бэктесту
    # хуже: ×10 реже, слив чаще. BOOST_RISK_PCT=0 — кнопки нет
    boost_risk_pct: float = float(os.getenv("BOOST_RISK_PCT", "2"))
    boost_max_open: int = int(os.getenv("BOOST_MAX_OPEN", "3"))
    boost_goal_x: float = float(os.getenv("BOOST_GOAL_X", "10"))
    boost_stop_pct: float = float(os.getenv("BOOST_STOP_PCT", "50"))
    autotrade_symbol: str = os.getenv("AUTOTRADE_SYMBOL", "")       # пусто — бот сам находит XAUUSD/GOLD у брокера
    # автоторговля платная: AUTOTRADE_MONTH_USD долларов за 30 дней (админам бесплатно), оплата Telegram Stars по
    # курсу STARS_PER_USD (1000 ⭐ подписчик покупает ≈ за $20 → 50 ⭐ за $1; $500 ≈ 25 000 ⭐). Один счёт Telegram —
    # не больше STARS_INVOICE_MAX ⭐, поэтому оплата идёт частями: за раз — столько дней, сколько помещается в лимит
    # (не больше AUTOTRADE_DAYS), по той же цене в месяц. Старые AUTOTRADE_PRICE_STARS / AUTOTRADE_PRICE_USD не действуют.
    autotrade_month_usd: float = float(os.getenv("AUTOTRADE_MONTH_USD", "500"))
    # бот платный целиком: BOT_PRICE_USD USDT за BOT_ACCESS_DAYS дней — сигналы, проп-сигналы, отчёты, разбор
    # графика, мини-приложение и автоторговля (входит в цену). Без оплаты бот показывает только экран оплаты.
    # Бесплатно: админам и тем, кому админ дал доступ командой /grant. 0 — бот бесплатный, как раньше.
    bot_price_usd: float = float(os.getenv("BOT_PRICE_USD", "1000") or 0)
    bot_access_days: int = int(os.getenv("BOT_ACCESS_DAYS", "30") or 30)
    stars_per_usd: float = float(os.getenv("STARS_PER_USD", "50"))
    stars_invoice_max: int = int(os.getenv("STARS_INVOICE_MAX", "10000"))
    autotrade_days: int = int(os.getenv("AUTOTRADE_DAYS", "30"))
    # админам автоторговля бесплатно (1). 0 — админ платит, как все (проверить оплату самому; подарить себе дни:
    # /grantauto). Счета админа и при 0 не отключаются из MetaApi — с них идут цены, просто не торгуют без оплаты.
    autotrade_admin_free: bool = os.getenv("AUTOTRADE_ADMIN_FREE", "1").strip().lower() not in ("0", "false", "no", "off")
    # оплата автоторговли в USDT (сеть TRON, TRC20) прямо на кошелёк владельца — goldbot/usdt.py. Пусто — кнопки нет.
    # Цена USDT_PRICE (по умолчанию = AUTOTRADE_MONTH_USD) за USDT_DAYS дней (по умолчанию 30). Бот сам проверяет
    # перевод через TronGrid; TRONGRID_API_KEY необязателен (бесплатный ключ на trongrid.io даёт больше запросов).
    usdt_wallet: str = os.getenv("USDT_TRC20_WALLET", "").strip()
    trongrid_api_key: str = os.getenv("TRONGRID_API_KEY", "").strip()
    usdt_price: float = float(os.getenv("USDT_PRICE", "0") or 0)          # 0 — как AUTOTRADE_MONTH_USD
    usdt_days: int = int(os.getenv("USDT_DAYS", "30"))
    # оплата сразу за несколько месяцев со скидкой: «месяцев:скидка %» через запятую (месяц = USDT_DAYS дней).
    # 1:0,3:10,6:15,12:20 при 100 USDT → 100 / 270 / 510 / 960 USDT. Только «1:0» — как раньше, одна кнопка.
    usdt_plans: str = os.getenv("USDT_PLANS", "1:0,3:10,6:15,12:20")
    usdt_order_min: int = int(os.getenv("USDT_ORDER_MIN", "120"))         # сколько минут ждём перевод по заявке
    usdt_check_sec: int = int(os.getenv("USDT_CHECK_SEC", "30"))
    # биржи берут комиссию за вывод — бот показывает сумму «с комиссией» для каждой (Имя:комиссия USDT через запятую;
    # кошелёк вроде Trust Wallet / TronLink платит комиссию в TRX, поэтому 0). Комиссии бирж меняются — проверяйте.
    usdt_fees: str = os.getenv("USDT_FEES", "Binance:1,Bybit:1,OKX:1,HTX:1,MEXC:1,Trust Wallet / TronLink:0")
    # если пришло чуть меньше/больше (биржа взяла другую комиссию) — засчитать, если разница не больше стольких USDT
    usdt_tolerance: float = float(os.getenv("USDT_TOLERANCE", "2"))
    # оплата той же заявки в одно касание через @CryptoBot (goldbot/cryptobot.py): токен Crypto Pay. Пусто — кнопки нет.
    cryptobot_token: str = os.getenv("CRYPTOBOT_TOKEN", "").strip()
    cryptobot_testnet: bool = os.getenv("CRYPTOBOT_TESTNET", "0").strip().lower() in ("1", "true", "yes", "on")
    # то же через @xRocket (goldbot/xrocket.py), если CryptoBot недоступен: токен Rocket Pay. Пусто — кнопки нет.
    xrocket_token: str = os.getenv("XROCKET_TOKEN", "").strip()
    xrocket_api_url: str = os.getenv("XROCKET_API_URL", "").strip()   # пусто — https://pay.xrocket.tg
    # приглашение друзей: за каждые REF_FRIENDS друзей, которые начали пользоваться ботом, — REF_DAYS дней
    # автоторговли бесплатно; когда приглашённый друг впервые оплатит автоторговлю — ещё REF_PAID_DAYS дней (0 — выкл.)
    # конкурс приглашений: кто привёл больше всех друзей за календарный месяц (UTC), получает дни автоторговли —
    # CONTEST_PRIZES за 1, 2, 3… место через запятую (пусто или 0 — конкурса нет), не меньше CONTEST_MIN друзей
    contest_prizes: tuple[int, ...] = tuple(int(x) for x in os.getenv("CONTEST_PRIZES", "30,15,7").replace(" ", "").split(",")
                                            if x.isdigit() and int(x) > 0)
    contest_min: int = int(os.getenv("CONTEST_MIN", "3"))
    # публичные страницы с результатами на telegra.ph (goldbot/site.py): обновлять раз в SITE_EVERY_H часов, 0 — выкл.
    site_every_h: float = float(os.getenv("SITE_EVERY_H", "6") or 0)
    ref_friends: int = int(os.getenv("REF_FRIENDS", "5"))
    ref_days: int = int(os.getenv("REF_DAYS", "7"))
    ref_paid_days: int = int(os.getenv("REF_PAID_DAYS", "15"))
    # кто пригласил REF_DISCOUNT_FRIENDS друзей и больше — скидка REF_DISCOUNT_PCT % на автоторговлю (USDT; 0 — выкл.)
    ref_discount_friends: int = int(os.getenv("REF_DISCOUNT_FRIENDS", "10"))
    ref_discount_pct: float = float(os.getenv("REF_DISCOUNT_PCT", "50"))
    # деньги партнёрам: с каждой оплаты автоторговли приглашённого друга пригласившему REF_COMMISSION_PCT % в USDT
    # (0 — выкл.). Вывести можно от REF_PAYOUT_MIN USDT; каждую выплату подтверждает админ, бот платит через @xRocket
    # (нужен XROCKET_TOKEN и USDT на балансе приложения xRocket) или админ платит сам и жмёт «Выплачено».
    # отзывы: в REVIEW_TIME (местное время), если сигналы за 7 дней в плюсе, бот просит оценить его до REVIEW_BATCH
    # подписчиков в день — кто с ботом не меньше REVIEW_MIN_DAYS дней и кого не спрашивали REVIEW_EVERY_DAYS дней.
    # 4–5 ⭐ — просим пару слов; админ одобряет, отзыв попадает в /reviews, на сайт с результатами и в канал. Пусто — выкл.
    review_time: str = os.getenv("REVIEW_TIME", "19:00")
    review_batch: int = int(os.getenv("REVIEW_BATCH", "40"))
    review_min_days: int = int(os.getenv("REVIEW_MIN_DAYS", "7"))
    review_every_days: int = int(os.getenv("REVIEW_EVERY_DAYS", "60"))
    ref_commission_pct: float = float(os.getenv("REF_COMMISSION_PCT", "20"))
    ref_payout_min: float = float(os.getenv("REF_PAYOUT_MIN", "10"))
    # защита обычного счёта от плохих дней (reports/day_guard_research.md), день — по времени сервера (PROP_DAY_TZ):
    # после AUTOTRADE_DAY_LOSSES Stop Loss за день — до завтра без новых сделок (0 — выкл.); AUTOTRADE_DAY_SIDE=1 —
    # за день только в сторону первой сделки дня; баланс ниже своего максимума на AUTOTRADE_DD_PCT % — риск ×
    # AUTOTRADE_DD_MULT, пока не вернётся (0 — выкл.)
    autotrade_day_losses: int = int(os.getenv("AUTOTRADE_DAY_LOSSES", "4"))
    autotrade_day_side: bool = os.getenv("AUTOTRADE_DAY_SIDE", "0") not in ("0", "false", "no", "")
    autotrade_dd_pct: float = float(os.getenv("AUTOTRADE_DD_PCT", "0"))
    autotrade_dd_mult: float = float(os.getenv("AUTOTRADE_DD_MULT", "0.5"))
    # проверка подключённых счетов раз в ACCOUNT_CHECK_MIN минут (0 — выкл.): нет связи с брокером (сменили пароль,
    # демо истёк), счёт выключен или удалён в MetaApi, торговля запрещена, мало свободной маржи — подписчику и
    # админу сообщение сразу, а не когда сделка не откроется. AUTOTRADE_PAUSE_DD — средства обычного счёта ниже
    # своего максимума на столько % — бот ставит автоторговлю на паузу и спрашивает подписчика (0 — выкл.)
    account_check_min: int = int(os.getenv("ACCOUNT_CHECK_MIN", "30"))
    autotrade_pause_dd: float = float(os.getenv("AUTOTRADE_PAUSE_DD", "15"))
    # проп-счета FundedNext, всё в % от размера счёта: риск на сделку и на сильный сигнал (больше PROP_MAX_TRADE_PCT ≤ 1 %
    # бот не ставит), за день все сделки вместе — не больше PROP_RISK_CAP ≤ 3 %, подушка до лимитов
    # FundedNext (ближе — бот закрывает сделки и останавливается), что закрывать у лимита:
    # all — всё на счёте / bot — только сделки бота / none — ничего
    prop_risk_pct: float = float(os.getenv("PROP_RISK_PCT", "0.5"))
    prop_strong_risk_pct: float = float(os.getenv("PROP_STRONG_RISK_PCT", "1"))  # сильный сигнал
    prop_max_trade_pct: float = min(float(os.getenv("PROP_MAX_TRADE_PCT", "1")), 1.0)
    prop_risk_cap: float = min(float(os.getenv("PROP_RISK_CAP", "3")), 3.0)
    prop_guard_pct: float = float(os.getenv("PROP_GUARD_PCT", "0.5"))
    prop_max_lot: float = float(os.getenv("PROP_MAX_LOT", "5"))
    prop_close: str = os.getenv("PROP_CLOSE", "all")
    prop_day_tz: str = os.getenv("PROP_DAY_TZ", "Europe/Athens")   # полночь сервера FundedNext
    # защита проп-счёта (см. reports/challenge_research.md): после стольких Stop Loss за день — до завтра без новых
    # сделок (0 — выкл.); баланс ниже размера счёта на PROP_DD_PCT % — риск × PROP_DD_MULT (0 — выкл.)
    prop_day_losses: int = int(os.getenv("PROP_DAY_LOSSES", "1"))
    # 1 — стоп дня только если день после этого стопа в минусе (тейк раньше в тот же день — торговля идёт дальше);
    # вместе с PROP_STRATEGY_RISK этап 1 2-Step за 24 дня вместо 29, провалов нет (reports/prop_speed2_research.md)
    prop_day_neg_only: bool = os.getenv("PROP_DAY_NEG_ONLY", "1") not in ("0", "false", "no", "")
    # множитель риска проп-сделки по стратегии (выбран по первой половине истории, проверен на второй); 1 у остальных
    prop_strategy_risk: dict[str, float] = field(default_factory=lambda: {
        k.strip(): float(v) for k, v in (x.split(":") for x in os.getenv(
            "PROP_STRATEGY_RISK", "squeeze:1.5,days5:1.5,asia:1.5,kama_h4:1.5,amd:1.5,donchian:0.6,klinger_h4:0.6"
        ).split(",") if ":" in x)})
    prop_dd_pct: float = float(os.getenv("PROP_DD_PCT", "2"))
    prop_dd_mult: float = float(os.getenv("PROP_DD_MULT", "0.25"))
    # тейк проп-счёта в стопах, когда включена фиксация части (PARTIAL_R): 1.5 — как раньше (3 ATR при стопе 2 ATR).
    # Фиксация, безубыток и закрытие при развороте на проп-счетах не делаются — по симуляции челленджей с ними хуже
    # PROP_SL_MULT: стоп проп-сделки — во столько раз дальше стопа сигнала (лот меньше, риск в $ тот же);
    # с PROP_SL_MULT=2 и PROP_TP_R=2 (стоп и тейк по 4 ATR) прибыльных 59 % вместо 45 %, прибыль ×2, этап 1 челленджа
    # за 29 дней вместо 65 (reports/prop_winrate_research.md). 1 и 1.5 — как было до 01.12.2026
    prop_tp_r: float = float(os.getenv("PROP_TP_R", "2"))
    prop_sl_mult: float = max(1.0, float(os.getenv("PROP_SL_MULT", "2")))
    # 1 — на проп-счетах тоже фиксация части, безубыток и закрытие при развороте (тогда PROP_TP_R не используется)
    prop_partial: bool = os.getenv("PROP_PARTIAL", "0") not in ("0", "false", "no", "")
    # прогноз челленджа: медиана дней до цели этапа по симуляции (reports/challenge_research.md, обе защиты)
    # в профиле проп-счёта и сообщения, когда пройдено 50 % и 90 % цели
    prop_milestones: bool = os.getenv("PROP_MILESTONES", "1") not in ("0", "false", "no", "")
    # кнопка «Регистрация в FundedNext» и промокод на скидку при первой покупке
    fundednext_url: str = os.getenv("FUNDEDNEXT_URL", "https://fundednext.com")
    fundednext_code: str = os.getenv("FUNDEDNEXT_CODE", "REFHGUTBT")
    fundednext_discount: str = os.getenv("FUNDEDNEXT_DISCOUNT", "5%")
    # 1 — анализировать рынок по свечам и цене с подключённого в боте счёта админа (через MetaApi), а
    # Twelve Data / goldapi — запасной источник, на который бот переключается сразу, если MetaApi не ответил
    market_from_broker: bool = os.getenv("MARKET_FROM_BROKER", "1") not in ("0", "false", "no", "")
    # защита от широкого спреда: спред у брокера больше AUTOTRADE_MAX_SPREAD_PCT % стопа — бот ждёт до
    # AUTOTRADE_SPREAD_WAIT секунд, пока он станет нормальным, иначе сделку на этом счёте не открывает (0 — выкл.)
    autotrade_max_spread_pct: float = float(os.getenv("AUTOTRADE_MAX_SPREAD_PCT", "10"))
    autotrade_spread_wait: int = int(os.getenv("AUTOTRADE_SPREAD_WAIT", "60"))
    # сверка счетов: раз в столько секунд бот сверяет сделки на счетах с сигналами (0 — выкл.)
    reconcile_sec: int = int(os.getenv("RECONCILE_SEC", "60"))
    # живая карточка: сигнал у подписчика обновляется (ход сделки, фиксация, итог) раз в LIVE_CARD_MIN минут
    live_card: bool = os.getenv("LIVE_CARD", "1") not in ("0", "false", "no", "")
    live_card_min: int = int(os.getenv("LIVE_CARD_MIN", "5"))
    # ссылка на независимую статистику счёта (Myfxbook и т.п.) — кнопка в «Статистика» (пусто — нет кнопки)
    myfxbook_url: str = os.getenv("MYFXBOOK_URL", "")
    # Telegram-канал: туда же уходит всё, что получают подписчики (сигналы, итоги, отчёты, новости).
    # Обычно задавать не нужно: добавьте бота админом в канал, и он подключит его сам (/channel).
    # Можно указать вручную: @имя_канала или числовой ID (-100…). CHANNEL_LANG — язык постов: ru, en, uz
    channel_id: str = os.getenv("CHANNEL_ID", "")
    channel_lang: str = os.getenv("CHANNEL_LANG", "ru")

    # Mini App (приложение в Telegram): кнопка слева от поля ввода у всех подписчиков.
    # WEBAPP_URL — постоянный https-адрес (свой домен / именованный туннель). Пусто — адрес быстрого туннеля,
    # который бот сам берёт у контейнера cloudflared (WEBAPP_TUNNEL, в docker-compose уже задан).
    webapp_on: bool = os.getenv("WEBAPP", "1") not in ("0", "false", "no", "")
    webapp_url: str = os.getenv("WEBAPP_URL", "").rstrip("/")
    webapp_tunnel: str = os.getenv("WEBAPP_TUNNEL", "")
    webapp_port: int = int(os.getenv("WEBAPP_PORT", "8080"))
    webapp_button: str = os.getenv("WEBAPP_BUTTON", "🟡 Gold App")


config = Config()
