"""Сообщения админу о сбоях бота и ежедневная копия базы."""
from __future__ import annotations

import logging
import sqlite3
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .tg_safe import is_stale_query

log = logging.getLogger(__name__)


# короткие обрывы связи сервера с Telegram: aiogram сам переподключается, админу о каждом — не пишем
NET_ERRORS = ("TelegramNetworkError", "TelegramServerError", "ClientConnectorError", "ServerDisconnectedError")


def is_net_error(text: str) -> bool:
    # «Failed to fetch updates» — сбой опроса Telegram (в т.ч. TelegramRetryAfter «Flood control» на GetUpdates):
    # aiogram сам ждёт и повторяет, сигналы и ответы не теряются
    return any(x in text for x in NET_ERRORS) or "Failed to fetch updates" in text


class AlertHandler(logging.Handler):
    """Собирает ошибки (ERROR и выше) из логов бота; App раз в несколько секунд отправляет их админам.
    Одна и та же ошибка (то же место и тот же текст шаблона) — не чаще раза в repeat секунд.
    Ошибки связи с Telegram в очередь не попадают: только время последней (net_at) — App сообщит,
    если связь не работала дольше нескольких минут."""

    def __init__(self, repeat: float = 1800, maxlen: int = 200):
        super().__init__(logging.ERROR)
        self.repeat = repeat
        self.queue: deque[tuple[str, str]] = deque(maxlen=maxlen)
        self.sent: dict[str, float] = {}      # ключ ошибки → когда отправили
        self.skipped: dict[str, int] = {}     # сколько раз повторилась после отправки
        self.net_at: float | None = None      # когда была последняя ошибка связи с Telegram (time.monotonic)
        self.net_error = ""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            key = f"{record.name}:{record.msg}"
            text = record.getMessage()
            if record.exc_info and record.exc_info[1] is not None:
                e = record.exc_info[1]
                text += f"\n{type(e).__name__}: {e}"
            if is_stale_query(text):   # кнопка уже сработала, просто ответ опоздал — админу не нужно
                return
            if is_net_error(text):
                self.net_at, self.net_error = time.monotonic(), text[:500]
                return
            self.queue.append((key, text[:1500]))
        except Exception:  # noqa: BLE001 — логирование не должно ронять бота
            pass

    def take(self, now: float | None = None) -> list[str]:
        """Что отправить сейчас: новые ошибки и те, что повторились после паузы (с числом повторов)."""
        now = time.monotonic() if now is None else now
        out = []
        while self.queue:
            key, text = self.queue.popleft()
            last = self.sent.get(key)
            if last is not None and now - last < self.repeat:
                self.skipped[key] = self.skipped.get(key, 0) + 1
                continue
            n = self.skipped.pop(key, 0)
            self.sent[key] = now
            out.append(text + (f"\n(повторялась ещё {n} раз)" if n else ""))
        return out

    def net_down(self, quiet: float = 90, now: float | None = None) -> bool:
        """Связь с Telegram сейчас сбоит: ошибка связи была за последние quiet секунд."""
        now = time.monotonic() if now is None else now
        return self.net_at is not None and now - self.net_at < quiet


def ping_url(base: str, ok: bool) -> str:
    """Адрес отметки внешнего сторожа: всё хорошо — сама ссылка, беда — ссылка + /fail (healthchecks.io)."""
    base = base.strip().rstrip("/")
    return base if ok else base + "/fail"


async def ping(base: str, ok: bool, reason: str = "", timeout: float = 15) -> bool:
    """Отметка у внешнего сторожа. True — сервис её принял."""
    import aiohttp
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as s:
            async with s.post(ping_url(base, ok), data=reason.encode()[:10_000]) as r:
                return 200 <= r.status < 300
    except Exception as e:  # noqa: BLE001
        log.warning("healthcheck ping: %s", e)
        return False


def market_stalled(idle: float, interval: float, stage: str, stage_for: float, send_grace: float = 1200) -> bool:
    """Проверка рынка давно не заканчивалась. Рассылка сигнала многим подписчикам идёт минутами —
    это не сбой, пока она не тянется дольше send_grace секунд."""
    if idle <= interval * 2:
        return False
    return not (stage.startswith("рассылка") and stage_for < send_grace)


def stall_reason(error: str, stage: str, stage_for: float) -> str:
    """Почему проверка рынка не проходит — понятной строкой для админа."""
    if error:
        return f"Последняя ошибка: {error}"
    if stage:
        return f"Ошибок нет, проверка не закончилась: идёт «{stage}» уже {stage_for / 60:.0f} мин"
    return "Ошибок нет, проверка не закончилась"


@dataclass
class Watch:
    """Состояние «что-то не работает дольше limit секунд»: сообщить один раз и сообщить, когда починилось."""
    limit: float
    bad_since: float | None = None
    alerted: bool = False

    def update(self, bad: bool, now: float | None = None) -> str | None:
        """'down' — пора сообщить о сбое, 'up' — снова работает, None — ничего."""
        now = time.monotonic() if now is None else now
        if bad:
            if self.bad_since is None:
                self.bad_since = now
            if not self.alerted and now - self.bad_since >= self.limit:
                self.alerted = True
                return "down"
            return None
        self.bad_since = None
        if self.alerted:
            self.alerted = False
            return "up"
        return None


def backup_db(db_path: str, keep: int = 7, when: datetime | None = None) -> Path:
    """Копия базы SQLite (безопасно на ходу) в папку backups рядом с базой; старые сверх keep удаляются."""
    src_path = Path(db_path)
    folder = src_path.parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{src_path.stem}-{(when or datetime.now()):%Y-%m-%d}.db"
    src, dst = sqlite3.connect(src_path), sqlite3.connect(out)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    old = sorted(folder.glob(f"{src_path.stem}-*.db"))
    for p in old[:-keep] if keep > 0 else []:
        p.unlink(missing_ok=True)
    return out


TG_FILE_LIMIT = 45 * 1024 * 1024   # бот может прислать файл до 50 МБ — берём с запасом
# таблицы, без которых не сверить сигналы и сделки с бэктестом (остальное выкидывается, если не влезает)
TRADE_TABLES = ("signals", "signal_lots", "auto_trades", "prop_trades", "prop_subs", "calendar_events",
                "trade_accounts", "kv")


def _table_rows(con: sqlite3.Connection) -> dict[str, int]:
    names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    return {n: con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in names}


def export_db(db_path: str, stem: str, limit: int = TG_FILE_LIMIT) -> tuple[list[tuple[str, bytes]], str]:
    """Копия базы для отправки в Telegram: сжатая gzip; если больше limit — только таблицы сделок;
    если и так велика — части по limit (склеить: cat a.001 a.002 > a.db.gz). Возвращает (файлы, пояснение)."""
    import gzip
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "copy.db"
        src, dst = sqlite3.connect(db_path), sqlite3.connect(copy)
        try:
            src.backup(dst)
        finally:
            src.close()
        try:
            rows = _table_rows(dst)
            dst.execute("VACUUM")
            data = gzip.compress(copy.read_bytes(), 6)
            note = "вся база"
            if len(data) > limit:
                for n in rows:
                    if n not in TRADE_TABLES:
                        dst.execute(f'DROP TABLE "{n}"')
                dst.commit()
                dst.execute("VACUUM")
                data = gzip.compress(copy.read_bytes(), 6)
                note = "только таблицы сигналов и сделок (вся база не влезает в 50 МБ)"
        finally:
            dst.close()
    big = ", ".join(f"{n} {c}" for n, c in sorted(rows.items(), key=lambda x: -x[1])[:6])
    note += f". Строк: {big}"
    name = f"{stem}.db.gz"
    if len(data) <= limit:
        return [(name, data)], note
    parts = [data[i:i + limit] for i in range(0, len(data), limit)]
    return [(f"{name}.{k + 1:03d}", part) for k, part in enumerate(parts)], note + f". Разбито на {len(parts)} части"

