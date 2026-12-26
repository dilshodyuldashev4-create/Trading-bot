"""Настройки агента новых токенов. Всё из переменных окружения (.env), у всего есть значения по умолчанию."""
import os


def _f(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _ids(s: str) -> list[int]:
    return [int(x) for x in s.replace(" ", "").split(",") if x.strip().lstrip("-").isdigit()]


class Config:
    def __init__(self):
        self.db_path = os.getenv("MEME_DB", "/data/memebot.db")
        self.bot_token = os.getenv("BOT_TOKEN", "")
        self.admin_ids = _ids(os.getenv("ADMIN_IDS", ""))
        # сети: solana, bsc, eth (через запятую)
        self.chains = [c.strip() for c in os.getenv("MEME_CHAINS", "solana,bsc,eth").split(",") if c.strip()]
        self.stake_usd = _f("MEME_STAKE_USD", 10)          # виртуальная покупка, $
        self.max_buys_hour = int(_f("MEME_MAX_BUYS_HOUR", 6))   # на одну сеть и один набор правил
        self.safe_delay_min = _f("MEME_SAFE_DELAY_MIN", 10)    # «проверенные»: через сколько минут после запуска
        self.safe_min_liq = _f("MEME_SAFE_MIN_LIQ", 5000)      # «проверенные»: минимум ликвидности, $
        self.max_hold_days = _f("MEME_MAX_HOLD_DAYS", 7)
        self.scan_sec = _f("MEME_SCAN_SEC", 45)
        self.price_sec = _f("MEME_PRICE_SEC", 60)
        self.report_hour = int(_f("MEME_REPORT_HOUR_UTC", 4))  # 04:00 UTC = 09:00 Ташкент
        # шум в X (Twitter): платно, $0.005 за запрос. Пусто — не используется.
        self.x_bearer = os.getenv("X_BEARER_TOKEN", "")


config = Config()
