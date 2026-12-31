"""База пользователей, подписок и сигналов (SQLite)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    joined_at TEXT NOT NULL,
    trial_until TEXT NOT NULL,
    paid_until TEXT,
    blocked INTEGER NOT NULL DEFAULT 0,
    lang TEXT,
    capital REAL
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    currency TEXT NOT NULL,
    charge_id TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    strategy TEXT NOT NULL,
    direction INTEGER NOT NULL,
    entry REAL NOT NULL,
    sl REAL NOT NULL,
    tp REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    closed_at TEXT
);
CREATE TABLE IF NOT EXISTS calendar_events (
    key TEXT PRIMARY KEY,
    ts TEXT NOT NULL,
    country TEXT,
    title TEXT,
    impact TEXT,
    forecast TEXT,
    previous TEXT,
    actual TEXT
);
CREATE TABLE IF NOT EXISTS signal_lots (
    signal_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    lot REAL NOT NULL,
    declined INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (signal_id, user_id)
);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS usdt_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    account_id INTEGER,
    amount INTEGER NOT NULL,
    days INTEGER NOT NULL,
    created_ms INTEGER NOT NULL,
    expires_ms INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    tx_id TEXT UNIQUE,
    paid_ms INTEGER
);
CREATE TABLE IF NOT EXISTS trade_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    meta_id TEXT NOT NULL,
    region TEXT NOT NULL,
    platform TEXT NOT NULL,
    server TEXT NOT NULL,
    login TEXT NOT NULL,
    symbol TEXT NOT NULL,
    broker TEXT,
    currency TEXT,
    demo INTEGER NOT NULL DEFAULT 1,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    paid_until TEXT,
    prop_plan TEXT,
    prop_stage TEXT,
    prop_size REAL,
    prop_day TEXT,
    prop_day_balance REAL,
    prop_peak REAL,
    prop_halt TEXT,
    prop_days INTEGER,
    prop_last_day TEXT,
    prop_min_equity REAL,
    prop_worst_day REAL
);
CREATE TABLE IF NOT EXISTS auto_trades (
    signal_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    position_id TEXT,
    volume REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    error TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (signal_id, account_id)
);
CREATE TABLE IF NOT EXISTS prop_subs (
    user_id INTEGER PRIMARY KEY,
    plan TEXT NOT NULL,
    stage TEXT NOT NULL,
    size REAL NOT NULL,
    balance REAL NOT NULL,
    day TEXT,
    day_balance REAL,
    peak REAL,
    days INTEGER NOT NULL DEFAULT 0,
    last_day TEXT,
    enabled INTEGER NOT NULL DEFAULT 1,
    only_prop INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prop_trades (
    signal_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    direction INTEGER NOT NULL,
    entry REAL NOT NULL,
    sl REAL NOT NULL,
    tp REAL NOT NULL,
    lot REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    declined INTEGER NOT NULL DEFAULT 0,
    pnl REAL,
    msg_id INTEGER,
    created_at TEXT NOT NULL,
    closed_at TEXT,
    PRIMARY KEY (signal_id, user_id)
);
CREATE TABLE IF NOT EXISTS price_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    price REAL NOT NULL,
    above INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS price_alerts_user ON price_alerts(user_id);
CREATE TABLE IF NOT EXISTS funnel (
    user_id INTEGER NOT NULL,
    step TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, step)
);
CREATE TABLE IF NOT EXISTS ai_reviews (
    signal_id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    decision TEXT NOT NULL,
    confidence INTEGER NOT NULL DEFAULT 0,
    reason TEXT,
    details TEXT,
    model TEXT,
    tokens_in INTEGER NOT NULL DEFAULT 0,
    tokens_out INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ai_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    direction INTEGER NOT NULL,
    entry REAL NOT NULL,
    sl REAL NOT NULL,
    tp REAL NOT NULL,
    confidence INTEGER NOT NULL DEFAULT 0,
    reason TEXT,
    details TEXT,
    model TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    closed_at TEXT,
    exit REAL,
    r REAL
);
CREATE TABLE IF NOT EXISTS ai_trader_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT,
    tokens_in INTEGER NOT NULL DEFAULT 0,
    tokens_out INTEGER NOT NULL DEFAULT 0
);
"""


# колонки проп-счёта (prop_plan пусто — обычный счёт)
PROP_COLUMNS = (("prop_plan", "TEXT"), ("prop_stage", "TEXT"), ("prop_size", "REAL"), ("prop_day", "TEXT"),
                ("prop_day_balance", "REAL"), ("prop_peak", "REAL"), ("prop_halt", "TEXT"),
                ("prop_days", "INTEGER"), ("prop_last_day", "TEXT"), ("prop_min_equity", "REAL"),
                ("prop_worst_day", "REAL"))


# деньги партнёрам (процент от оплат приглашённых друзей) и отзывы подписчиков
SCHEMA_MORE = """
CREATE TABLE IF NOT EXISTS ref_earnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref_id INTEGER NOT NULL,
    friend_id INTEGER NOT NULL,
    tx TEXT NOT NULL UNIQUE,
    cents INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ref_payouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref_id INTEGER NOT NULL,
    cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    note TEXT,
    created_at TEXT NOT NULL,
    done_at TEXT
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    stars INTEGER NOT NULL,
    text TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    created_at TEXT NOT NULL
);
"""

# итог сделки автоторговли у брокера: заполняет AutoTrader.sync_results по истории сделок MetaApi.
# synced: 0 — ещё не забрали, 1 — итог есть, 2 — у брокера не нашли (счёт удалён, история пустая)
RESULT_COLUMNS = (("open_price", "REAL"), ("close_price", "REAL"), ("profit", "REAL"), ("currency", "TEXT"),
                  ("closed_at", "TEXT"), ("synced", "INTEGER NOT NULL DEFAULT 0"))


def now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat()


def _parse(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s) if s else None


class DB:
    def __init__(self, path: str):
        self.path = path
        self.conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.executescript(SCHEMA)
        await self.conn.executescript(SCHEMA_MORE)
        cur = await self.conn.execute("PRAGMA table_info(users)")
        cols = [r[1] for r in await cur.fetchall()]
        if "lang" not in cols:  # старая база — добавляем колонки
            await self.conn.execute("ALTER TABLE users ADD COLUMN lang TEXT")
        if "capital" not in cols:
            await self.conn.execute("ALTER TABLE users ADD COLUMN capital REAL")
        if "autotrade_until" not in cols:  # оплачена автоторговля до
            await self.conn.execute("ALTER TABLE users ADD COLUMN autotrade_until TEXT")
        if "autotrade_asked" not in cols:  # бот уже спросил про автоторговлю
            await self.conn.execute("ALTER TABLE users ADD COLUMN autotrade_asked INTEGER NOT NULL DEFAULT 0")
        cur = await self.conn.execute("PRAGMA table_info(signals)")
        scols = [r[1] for r in await cur.fetchall()]
        if "exit_price" not in scols:  # цена закрытия вручную (перед важной новостью)
            await self.conn.execute("ALTER TABLE signals ADD COLUMN exit_price REAL")
        for c in ("mfe", "mae"):  # макс. ход в плюс / в минус по сделке, пипсы
            if c not in scols:
                await self.conn.execute(f"ALTER TABLE signals ADD COLUMN {c} REAL DEFAULT 0")
        # фиксация части прибыли: уровень, какая доля закрывается, когда закрыта (пусто — ещё нет)
        for c, typ in (("tp1", "REAL"), ("part", "REAL DEFAULT 0"), ("part_at", "TEXT")):
            if c not in scols:
                await self.conn.execute(f"ALTER TABLE signals ADD COLUMN {c} {typ}")
        # prop_only — сигнал только для проп-счетов (фильтр ADX), size — множитель лота (согласие стратегий)
        for c, typ in (("prop_only", "INTEGER NOT NULL DEFAULT 0"), ("size", "REAL NOT NULL DEFAULT 1")):
            if c not in scols:
                await self.conn.execute(f"ALTER TABLE signals ADD COLUMN {c} {typ}")
        cur = await self.conn.execute("PRAGMA table_info(usdt_orders)")
        ucols = [r[1] for r in await cur.fetchall()]
        for c, typ in (("cb_invoice", "INTEGER"), ("cb_url", "TEXT"),     # счёт CryptoBot к заявке
                       ("xr_invoice", "TEXT"), ("xr_url", "TEXT")):       # счёт xRocket к заявке (id — строка)
            if c not in ucols:
                await self.conn.execute(f"ALTER TABLE usdt_orders ADD COLUMN {c} {typ}")
        cur = await self.conn.execute("PRAGMA table_info(signal_lots)")
        lcols = [r[1] for r in await cur.fetchall()]
        # живая карточка: сообщение, его подпись и нажал ли подписчик «Принять»/«Отклонить»
        for c, typ in (("msg_id", "INTEGER"), ("caption", "TEXT"), ("decided", "INTEGER NOT NULL DEFAULT 0")):
            if c not in lcols:
                await self.conn.execute(f"ALTER TABLE signal_lots ADD COLUMN {c} {typ}")
        if "referred_by" not in cols:  # кто пригласил (реферальная ссылка /start ref_<id>)
            await self.conn.execute("ALTER TABLE users ADD COLUMN referred_by INTEGER")
        if "bonus_days" not in cols:  # бесплатные дни автоторговли за друзей, пока нет подключённого счёта
            await self.conn.execute("ALTER TABLE users ADD COLUMN bonus_days INTEGER NOT NULL DEFAULT 0")
        if "source" not in cols:  # метка рекламы из ссылки /start <метка> (воронка /ads)
            await self.conn.execute("ALTER TABLE users ADD COLUMN source TEXT")
        if "access_until" not in cols:  # бот платный (BOT_PRICE_USD): доступ ко всему боту оплачен до
            await self.conn.execute("ALTER TABLE users ADD COLUMN access_until TEXT")
        if "autotrade_credits" not in cols:  # оплаченные, но ещё не подключённые счета
            await self.conn.execute("ALTER TABLE users ADD COLUMN autotrade_credits INTEGER NOT NULL DEFAULT 0")
        cur = await self.conn.execute("PRAGMA table_info(trade_accounts)")
        tcols = [r[1] for r in await cur.fetchall()]
        for c, typ in PROP_COLUMNS:  # проп-счёт FundedNext: тип, этап, размер и состояние лимитов
            if c not in tcols:
                await self.conn.execute(f"ALTER TABLE trade_accounts ADD COLUMN {c} {typ}")
        if "id" not in tcols:
            await self._migrate_many_accounts()
        cur = await self.conn.execute("PRAGMA table_info(trade_accounts)")
        if "read_only" not in [r[1] for r in await cur.fetchall()]:  # вход по инвесторскому паролю: только цены
            await self.conn.execute("ALTER TABLE trade_accounts ADD COLUMN read_only INTEGER NOT NULL DEFAULT 0")
        cur = await self.conn.execute("PRAGMA table_info(trade_accounts)")
        if "risk_pct" not in [r[1] for r in await cur.fetchall()]:  # риск на сделку, выбранный подписчиком
            await self.conn.execute("ALTER TABLE trade_accounts ADD COLUMN risk_pct REAL")
        cur = await self.conn.execute("PRAGMA table_info(trade_accounts)")
        bcols = [r[1] for r in await cur.fetchall()]
        for c in ("boost_start", "boost_goal"):  # режим «Разгон»: баланс при включении и цель (пусто — выкл.)
            if c not in bcols:
                await self.conn.execute(f"ALTER TABLE trade_accounts ADD COLUMN {c} REAL")
        cur = await self.conn.execute("PRAGMA table_info(auto_trades)")
        acols = [r[1] for r in await cur.fetchall()]
        for c, typ in RESULT_COLUMNS:  # итог сделки у брокера (MetaApi): цены входа/выхода, прибыль
            if c not in acols:
                await self.conn.execute(f"ALTER TABLE auto_trades ADD COLUMN {c} {typ}")
        # воронка: шаги, которые были до неё, берём из счетов и заявок USDT (повторный запуск ничего не меняет)
        await self.conn.execute("INSERT OR IGNORE INTO funnel (user_id, step, created_at) "
                                "SELECT user_id, 'connected', MIN(created_at) FROM trade_accounts GROUP BY user_id")
        await self.conn.execute(
            "INSERT OR IGNORE INTO funnel (user_id, step, created_at) SELECT user_id, 'pay_open', "
            "strftime('%Y-%m-%dT%H:%M:%S+00:00', MIN(created_ms) / 1000, 'unixepoch') "
            "FROM usdt_orders WHERE account_id IS NULL GROUP BY user_id")
        await self.conn.commit()

    async def _migrate_many_accounts(self) -> None:
        """Старая база: один счёт на подписчика и оплата автоторговли в users. Переносим в новую схему:
        у счёта свой id и своя оплата (paid_until); сделки автоторговли привязаны к счёту."""
        old_cols = ("user_id, meta_id, region, platform, server, login, symbol, broker, currency, demo, enabled, "
                    "created_at, " + ", ".join(c for c, _ in PROP_COLUMNS))
        await self.conn.execute("ALTER TABLE trade_accounts RENAME TO trade_accounts_old")
        await self.conn.execute("ALTER TABLE auto_trades RENAME TO auto_trades_old")
        await self.conn.executescript(SCHEMA)
        await self.conn.execute(
            f"INSERT INTO trade_accounts ({old_cols}, paid_until) SELECT {', '.join('o.' + c.strip() for c in old_cols.split(','))}, "
            "u.autotrade_until FROM trade_accounts_old o LEFT JOIN users u ON u.id=o.user_id")
        await self.conn.execute(
            "INSERT OR IGNORE INTO auto_trades (signal_id, account_id, user_id, position_id, volume, status, error, "
            "created_at) SELECT o.signal_id, COALESCE(a.id, 0), o.user_id, o.position_id, o.volume, o.status, "
            "o.error, o.created_at FROM auto_trades_old o LEFT JOIN trade_accounts a ON a.user_id=o.user_id")
        # оплатил автоторговлю, но счёт ещё не подключил — одно оплаченное подключение
        await self.conn.execute(
            "UPDATE users SET autotrade_credits=autotrade_credits+1 WHERE autotrade_until>? "
            "AND id NOT IN (SELECT user_id FROM trade_accounts)", (_iso(now()),))
        await self.conn.execute("DROP TABLE trade_accounts_old")
        await self.conn.execute("DROP TABLE auto_trades_old")

    async def close(self) -> None:
        if self.conn:
            await self.conn.close()

    # ── пользователи ────────────────────────────────────────────────────────
    async def add_user(self, uid: int, username: str | None, first_name: str | None) -> bool:
        """Создаёт пользователя (сигналы бесплатные, пробного периода нет). True — если новый.
        Колонки trial_until / paid_until остались от старой платной подписки и больше не используются."""
        cur = await self.conn.execute("SELECT id FROM users WHERE id=?", (uid,))
        if await cur.fetchone():
            await self.conn.execute("UPDATE users SET username=?, first_name=?, blocked=0 WHERE id=?",
                                    (username, first_name, uid))
            await self.conn.commit()
            return False
        t = now()
        await self.conn.execute(
            "INSERT INTO users (id, username, first_name, joined_at, trial_until) VALUES (?,?,?,?,?)",
            (uid, username, first_name, _iso(t), _iso(t)))
        await self.conn.commit()
        return True

    async def get_user(self, uid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM users WHERE id=?", (uid,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def set_lang(self, uid: int, lang: str) -> None:
        await self.conn.execute("UPDATE users SET lang=? WHERE id=?", (lang, uid))
        await self.conn.commit()

    # ── оповещения о цене ────────────────────────────────────────────────
    async def add_price_alert(self, uid: int, price: float, above: bool) -> int:
        cur = await self.conn.execute("INSERT INTO price_alerts (user_id, price, above, created_at) VALUES (?,?,?,?)",
                                      (uid, price, int(above), _iso(now())))
        await self.conn.commit()
        return cur.lastrowid

    async def price_alerts(self, uid: int | None = None) -> list[dict]:
        """Активные оповещения подписчика (или всех, если uid не задан), по возрастанию цены."""
        q, args = "SELECT * FROM price_alerts", ()
        if uid is not None:
            q, args = q + " WHERE user_id=?", (uid,)
        cur = await self.conn.execute(q + " ORDER BY price", args)
        return [dict(r) for r in await cur.fetchall()]

    async def del_price_alert(self, alert_id: int, uid: int | None = None) -> bool:
        """Удаляет оповещение (только своё, если задан uid). True — было что удалить."""
        q, args = "DELETE FROM price_alerts WHERE id=?", (alert_id,)
        if uid is not None:
            q, args = q + " AND user_id=?", (alert_id, uid)
        cur = await self.conn.execute(q, args)
        await self.conn.commit()
        return cur.rowcount > 0

    async def set_capital(self, uid: int, capital: float) -> None:
        """Капитал в $; 0 — пользователь пропустил вопрос."""
        await self.conn.execute("UPDATE users SET capital=? WHERE id=?", (capital, uid))
        await self.conn.commit()

    async def add_capital(self, uid: int, delta: float) -> float:
        """Прибавляет результат сделки к капиталу (не ниже 0), возвращает новый капитал."""
        await self.conn.execute("UPDATE users SET capital=MAX(0, ROUND(COALESCE(capital,0)+?, 2)) WHERE id=?",
                                (delta, uid))
        await self.conn.commit()
        cur = await self.conn.execute("SELECT capital FROM users WHERE id=?", (uid,))
        row = await cur.fetchone()
        return row[0] if row else 0.0

    async def user_capitals(self) -> dict[int, float | None]:
        cur = await self.conn.execute("SELECT id, capital FROM users")
        return {r[0]: r[1] for r in await cur.fetchall()}

    async def user_langs(self) -> dict[int, str | None]:
        """id → выбранный язык (None, если ещё не выбирал)."""
        cur = await self.conn.execute("SELECT id, lang FROM users")
        return {r[0]: r[1] for r in await cur.fetchall()}

    async def lang_stats(self) -> dict[str, int]:
        cur = await self.conn.execute("SELECT COALESCE(lang, '—'), COUNT(*) FROM users GROUP BY 1")
        return {r[0]: r[1] for r in await cur.fetchall()}

    async def set_blocked(self, uid: int, blocked: bool = True) -> None:
        await self.conn.execute("UPDATE users SET blocked=? WHERE id=?", (int(blocked), uid))
        await self.conn.commit()

    # ── платный доступ ко всему боту (BOT_PRICE_USD) ────────────────────────
    async def access_map(self) -> dict[int, datetime]:
        """id → до какого времени оплачен доступ к боту (только у кого он когда-либо был)."""
        cur = await self.conn.execute("SELECT id, access_until FROM users WHERE access_until IS NOT NULL")
        return {r[0]: d for r in await cur.fetchall() if (d := _parse(r[1]))}

    async def set_access(self, uid: int, until: datetime | None) -> None:
        await self.conn.execute("UPDATE users SET access_until=? WHERE id=?", (_iso(until) if until else None, uid))
        await self.conn.commit()

    async def extend_access(self, uid: int, days: int) -> datetime:
        """Продлевает доступ на days дней (от сейчас или от конца текущего доступа)."""
        cur = await self.conn.execute("SELECT access_until FROM users WHERE id=?", (uid,))
        row = await cur.fetchone()
        base = max(now(), _parse(row[0] if row else None) or now())
        until = base + timedelta(days=days)
        await self.set_access(uid, until)
        return until

    async def sync_accounts_paid(self, uid: int, until: datetime) -> None:
        """Автоторговля входит в доступ: счета подписчика оплачены не меньше, чем до конца доступа."""
        for acc in await self.user_accounts(uid):
            if (_parse(acc.get("paid_until")) or now()) < until:
                await self.conn.execute("UPDATE trade_accounts SET paid_until=? WHERE id=?", (_iso(until), acc["id"]))
        await self.conn.commit()

    async def access_from_autotrade(self) -> int:
        """Один раз при переходе на платный бот: кто уже оплатил автоторговлю, получает доступ
        до конца оплаченного срока своего счёта. Возвращает, скольким дан доступ."""
        cur = await self.conn.execute(
            "SELECT user_id, MAX(paid_until) FROM trade_accounts WHERE paid_until IS NOT NULL GROUP BY user_id")
        n, t = 0, now()
        for uid, until in await cur.fetchall():
            d = _parse(until)
            u = await self.get_user(uid)
            if d and d > t and u and (_parse(u.get("access_until")) or t) < d:
                await self.conn.execute("UPDATE users SET access_until=? WHERE id=?", (_iso(d), uid))
                n += 1
        await self.conn.commit()
        return n

    async def active_user_ids(self) -> list[int]:
        """Кому слать сигналы: всем, кто не заблокировал бота (сигналы бесплатные)."""
        return await self.all_user_ids()

    async def all_user_ids(self) -> list[int]:
        cur = await self.conn.execute("SELECT id FROM users WHERE blocked=0")
        return [r[0] for r in await cur.fetchall()]

    async def all_users(self) -> list[dict]:
        cur = await self.conn.execute("SELECT * FROM users ORDER BY joined_at")
        return [dict(r) for r in await cur.fetchall()]

    async def stats(self) -> dict:
        q = {
            "total": "SELECT COUNT(*) FROM users",
            "blocked": "SELECT COUNT(*) FROM users WHERE blocked=1",
            "signals": "SELECT COUNT(*) FROM signals WHERE prop_only=0",
            "tp": "SELECT COUNT(*) FROM signals WHERE status='tp' AND prop_only=0",
            "sl": "SELECT COUNT(*) FROM signals WHERE status='sl' AND prop_only=0",
            # закрыты в плюсе после фиксации части: в безубыток или при развороте
            "be": "SELECT COUNT(*) FROM signals WHERE status IN ('be','rev') AND prop_only=0",
            "revenue": "SELECT COALESCE(SUM(amount),0) FROM payments WHERE currency!='USDT'",   # ⭐
            "revenue_usdt": "SELECT COALESCE(SUM(amount),0) FROM payments WHERE currency='USDT'",   # центы
        }
        out = {}
        for k, sql in q.items():
            cur = await self.conn.execute(sql)
            out[k] = (await cur.fetchone())[0]
        return out

    # ── платежи ─────────────────────────────────────────────────────────────
    async def add_payment(self, uid: int, amount: int, currency: str, charge_id: str) -> None:
        await self.conn.execute(
            "INSERT INTO payments (user_id, amount, currency, charge_id, created_at) VALUES (?,?,?,?,?)",
            (uid, amount, currency, charge_id, _iso(now())))
        await self.conn.commit()

    # ── деньги партнёрам: процент от оплат приглашённых друзей ─────────────────
    async def add_ref_earning(self, ref_id: int, friend_id: int, tx: str, cents: int) -> bool:
        """Начисление пригласившему за оплату друга (одна оплата — одно начисление). False — уже было."""
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO ref_earnings (ref_id, friend_id, tx, cents, created_at) VALUES (?,?,?,?,?)",
            (ref_id, friend_id, tx, cents, _iso(now())))
        await self.conn.commit()
        return cur.rowcount > 0

    async def ref_balance(self, ref_id: int) -> int:
        """Сколько центов можно вывести: начислено минус выплаченное и ожидающее выплаты."""
        cur = await self.conn.execute(
            "SELECT COALESCE((SELECT SUM(cents) FROM ref_earnings WHERE ref_id=?), 0) - "
            "COALESCE((SELECT SUM(cents) FROM ref_payouts WHERE ref_id=? AND status IN ('pending','paid')), 0)",
            (ref_id, ref_id))
        return int((await cur.fetchone())[0] or 0)

    async def ref_earned(self, ref_id: int) -> tuple[int, int]:
        """(всего начислено, всего выплачено) в центах."""
        cur = await self.conn.execute(
            "SELECT COALESCE((SELECT SUM(cents) FROM ref_earnings WHERE ref_id=?), 0), "
            "COALESCE((SELECT SUM(cents) FROM ref_payouts WHERE ref_id=? AND status='paid'), 0)", (ref_id, ref_id))
        a, b = await cur.fetchone()
        return int(a or 0), int(b or 0)

    async def add_ref_payout(self, ref_id: int, cents: int) -> int | None:
        """Заявка на выплату. None — уже есть ожидающая."""
        cur = await self.conn.execute("SELECT 1 FROM ref_payouts WHERE ref_id=? AND status='pending'", (ref_id,))
        if await cur.fetchone():
            return None
        cur = await self.conn.execute("INSERT INTO ref_payouts (ref_id, cents, created_at) VALUES (?,?,?)",
                                      (ref_id, cents, _iso(now())))
        await self.conn.commit()
        return cur.lastrowid

    async def get_ref_payout(self, pid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM ref_payouts WHERE id=?", (pid,))
        r = await cur.fetchone()
        return dict(r) if r else None

    async def finish_ref_payout(self, pid: int, status: str, note: str = "") -> bool:
        """pending → paid / rejected. False — заявка уже не ожидает."""
        cur = await self.conn.execute(
            "UPDATE ref_payouts SET status=?, note=?, done_at=? WHERE id=? AND status='pending'",
            (status, note, _iso(now()), pid))
        await self.conn.commit()
        return cur.rowcount > 0

    async def ref_payouts(self, status: str | None = None, n: int = 20) -> list[dict]:
        q, args = "SELECT * FROM ref_payouts", ()
        if status:
            q, args = q + " WHERE status=?", (status,)
        cur = await self.conn.execute(q + " ORDER BY id DESC LIMIT ?", (*args, n))
        return [dict(r) for r in await cur.fetchall()]

    # ── отзывы подписчиков ──────────────────────────────────────────────────
    async def add_review(self, uid: int, stars: int, text: str = "") -> int:
        cur = await self.conn.execute("INSERT INTO reviews (user_id, stars, text, created_at) VALUES (?,?,?,?)",
                                      (uid, stars, text, _iso(now())))
        await self.conn.commit()
        return cur.lastrowid

    async def get_review(self, rid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM reviews WHERE id=?", (rid,))
        r = await cur.fetchone()
        return dict(r) if r else None

    async def update_review(self, rid: int, **fields) -> None:
        keys = [k for k in fields if k in ("stars", "text", "status")]
        if keys:
            await self.conn.execute(f"UPDATE reviews SET {', '.join(f'{k}=?' for k in keys)} WHERE id=?",
                                    (*(fields[k] for k in keys), rid))
            await self.conn.commit()

    async def published_reviews(self, n: int = 10) -> list[dict]:
        cur = await self.conn.execute(
            "SELECT r.*, u.first_name FROM reviews r LEFT JOIN users u ON u.id=r.user_id "
            "WHERE r.status='published' ORDER BY r.id DESC LIMIT ?", (n,))
        return [dict(r) for r in await cur.fetchall()]

    async def review_stats(self) -> tuple[int, float]:
        """(сколько оценок, средняя оценка) по всем отзывам."""
        cur = await self.conn.execute("SELECT COUNT(*), AVG(stars) FROM reviews")
        n, avg = await cur.fetchone()
        return int(n or 0), float(avg or 0)

    # ── сигналы ─────────────────────────────────────────────────────────────
    async def add_signal(self, strategy: str, direction: int, entry: float, sl: float, tp: float,
                         tp1: float | None = None, part: float = 0, prop_only: bool = False,
                         size: float = 1.0) -> int:
        cur = await self.conn.execute(
            "INSERT INTO signals (created_at, strategy, direction, entry, sl, tp, tp1, part, prop_only, size) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (_iso(now()), strategy, direction, entry, sl, tp, tp1, part, int(prop_only), size))
        await self.conn.commit()
        return cur.lastrowid

    async def open_signals(self) -> list[dict]:
        cur = await self.conn.execute("SELECT * FROM signals WHERE status='open'")
        return [dict(r) for r in await cur.fetchall()]

    async def set_excursion(self, sid: int, mfe: float, mae: float) -> None:
        await self.conn.execute("UPDATE signals SET mfe=?, mae=? WHERE id=?", (mfe, mae, sid))
        await self.conn.commit()

    async def set_tp1(self, sid: int, tp1: float) -> None:
        """Уровень фиксации части (перед важной новостью — текущая цена)."""
        await self.conn.execute("UPDATE signals SET tp1=? WHERE id=?", (tp1, sid))
        await self.conn.commit()

    async def set_partial(self, sid: int) -> str:
        """Часть прибыли зафиксирована, остаток в безубытке."""
        at = _iso(now())
        await self.conn.execute("UPDATE signals SET part_at=? WHERE id=?", (at, sid))
        await self.conn.commit()
        return at

    async def signals_between(self, a: datetime, b: datetime) -> list[dict]:
        """Сигналы подписчикам, созданные в [a, b) (без сигналов только для проп-счетов)."""
        cur = await self.conn.execute("SELECT * FROM signals WHERE created_at>=? AND created_at<? AND prop_only=0 "
                                      "ORDER BY id", (_iso(a), _iso(b)))
        return [dict(r) for r in await cur.fetchall()]

    async def lots_between(self, a: datetime, b: datetime) -> list[dict]:
        """Лоты подписчиков по сигналам, созданным в [a, b) (без «Отклонить»)."""
        cur = await self.conn.execute(
            "SELECT l.user_id, l.lot, l.signal_id FROM signal_lots l JOIN signals s ON s.id=l.signal_id "
            "WHERE s.created_at>=? AND s.created_at<? AND l.declined=0 AND l.lot>0", (_iso(a), _iso(b)))
        return [dict(r) for r in await cur.fetchall()]

    async def close_signal(self, sid: int, status: str, exit_price: float | None = None) -> None:
        await self.conn.execute("UPDATE signals SET status=?, closed_at=?, exit_price=? WHERE id=?",
                                (status, _iso(now()), exit_price, sid))
        await self.conn.commit()

    async def add_signal_lot(self, sid: int, uid: int, lot: float, msg_id: int | None = None,
                             caption: str | None = None) -> None:
        """Какой лот бот показал подписчику в сигнале — по нему потом считаем его результат.
        msg_id и caption — сообщение с сигналом и его подпись (для живой карточки)."""
        await self.conn.execute(
            "INSERT OR REPLACE INTO signal_lots (signal_id, user_id, lot, msg_id, caption) VALUES (?,?,?,?,?)",
            (sid, uid, lot, msg_id, caption))
        await self.conn.commit()

    async def signal_cards(self, sid: int) -> list[dict]:
        """Карточки сигнала у подписчиков: user_id, msg_id, caption, declined (только с сохранённым сообщением)."""
        cur = await self.conn.execute(
            "SELECT user_id, msg_id, caption, declined, decided FROM signal_lots WHERE signal_id=? AND msg_id IS NOT NULL",
            (sid,))
        return [dict(r) for r in await cur.fetchall()]

    async def card_msg(self, sid: int, uid: int) -> int | None:
        cur = await self.conn.execute("SELECT msg_id FROM signal_lots WHERE signal_id=? AND user_id=?", (sid, uid))
        row = await cur.fetchone()
        return row[0] if row else None

    async def signal_lots(self, sid: int) -> dict[int, float]:
        """Кто получил сигнал и с каким лотом — без тех, кто нажал «Отклонить»."""
        cur = await self.conn.execute("SELECT user_id, lot FROM signal_lots WHERE signal_id=? AND declined=0",
                                      (sid,))
        return {r[0]: r[1] for r in await cur.fetchall()}

    async def set_decision(self, sid: int, uid: int, declined: bool, lot: float = 0) -> None:
        """«Принять» / «Отклонить» под сигналом."""
        await self.conn.execute(
            "INSERT INTO signal_lots (signal_id, user_id, lot, declined, decided) VALUES (?,?,?,?,1) "
            "ON CONFLICT(signal_id, user_id) DO UPDATE SET declined=excluded.declined, decided=1",
            (sid, uid, lot, int(declined)))
        await self.conn.commit()

    async def declined_users(self, sid: int) -> set[int]:
        cur = await self.conn.execute("SELECT user_id FROM signal_lots WHERE signal_id=? AND declined=1", (sid,))
        return {r[0] for r in await cur.fetchall()}

    # ── ИИ-мозг (теневой режим) ─────────────────────────────────────────────
    async def add_ai_review(self, sid: int, decision: str, confidence: int, reason: str, details: str,
                            model: str, tokens_in: int = 0, tokens_out: int = 0) -> None:
        await self.conn.execute(
            "INSERT OR REPLACE INTO ai_reviews (signal_id, created_at, decision, confidence, reason, details, model, "
            "tokens_in, tokens_out) VALUES (?,?,?,?,?,?,?,?,?)",
            (sid, _iso(now()), decision, int(confidence), reason, details, model, int(tokens_in), int(tokens_out)))
        await self.conn.commit()

    async def ai_review_rows(self) -> list[dict]:
        """Сигналы с оценкой ИИ, от новых к старым: поля signals + decision, confidence, reason, tokens."""
        cur = await self.conn.execute(
            "SELECT s.*, a.decision, a.confidence, a.reason, a.tokens_in, a.tokens_out "
            "FROM ai_reviews a JOIN signals s ON s.id=a.signal_id ORDER BY s.id DESC")
        return [dict(r) for r in await cur.fetchall()]

    # ── ИИ-трейдер (виртуальные сделки Claude) ───────────────────────────────
    async def add_ai_call(self, action: str, reason: str, tokens_in: int = 0, tokens_out: int = 0) -> None:
        await self.conn.execute(
            "INSERT INTO ai_trader_calls (created_at, action, reason, tokens_in, tokens_out) VALUES (?,?,?,?,?)",
            (_iso(now()), action, reason, int(tokens_in), int(tokens_out)))
        await self.conn.commit()

    async def ai_call_stats(self) -> dict:
        """Сколько раз спросили Claude, сколько из них «ждать», и токены."""
        cur = await self.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(action='wait'),0), COALESCE(SUM(tokens_in),0), "
            "COALESCE(SUM(tokens_out),0), MAX(created_at) FROM ai_trader_calls")
        n, waits, tin, tout, last = await cur.fetchone()
        return {"calls": n, "waits": waits, "tokens_in": tin, "tokens_out": tout, "last": last}

    async def add_ai_trade(self, d: int, entry: float, sl: float, tp: float, confidence: int, reason: str,
                           details: str, model: str, at: datetime | None = None) -> int:
        cur = await self.conn.execute(
            "INSERT INTO ai_trades (created_at, direction, entry, sl, tp, confidence, reason, details, model) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (_iso(at or now()), int(d), float(entry), float(sl), float(tp), int(confidence), reason, details, model))
        await self.conn.commit()
        return cur.lastrowid

    async def open_ai_trades(self) -> list[dict]:
        cur = await self.conn.execute("SELECT * FROM ai_trades WHERE status='open' ORDER BY id")
        return [dict(r) for r in await cur.fetchall()]

    async def close_ai_trade(self, tid: int, status: str, exit_price: float, r: float) -> None:
        await self.conn.execute(
            "UPDATE ai_trades SET status=?, closed_at=?, exit=?, r=? WHERE id=? AND status='open'",
            (status, _iso(now()), float(exit_price), float(r), tid))
        await self.conn.commit()

    async def ai_trade_rows(self, limit: int = 1000) -> list[dict]:
        """ИИ-сделки от новых к старым."""
        cur = await self.conn.execute("SELECT * FROM ai_trades ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in await cur.fetchall()]

    async def get_signal(self, sid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM signals WHERE id=?", (sid,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def closed_since(self, since: datetime) -> list[str]:
        """Статусы сигналов, созданных после since и уже закрытых, от последнего к первому."""
        cur = await self.conn.execute(
            "SELECT status FROM signals WHERE created_at>=? AND status!='open' AND prop_only=0 ORDER BY id DESC",
            (_iso(since),))
        return [r[0] for r in await cur.fetchall()]

    async def last_signals(self, n: int = 10) -> list[dict]:
        cur = await self.conn.execute("SELECT * FROM signals WHERE prop_only=0 ORDER BY id DESC LIMIT ?", (n,))
        return [dict(r) for r in await cur.fetchall()]

    # ── календарь ───────────────────────────────────────────────────────────
    async def upsert_events(self, events: list[dict]) -> None:
        await self.conn.executemany(
            "INSERT INTO calendar_events (key, ts, country, title, impact, forecast, previous, actual) "
            "VALUES (:key,:ts,:country,:title,:impact,:forecast,:previous,:actual) "
            "ON CONFLICT(key) DO UPDATE SET forecast=excluded.forecast, previous=excluded.previous, "
            "actual=COALESCE(NULLIF(excluded.actual,''), calendar_events.actual), ts=excluded.ts",
            events)
        await self.conn.commit()

    async def events_between(self, a: datetime, b: datetime) -> list[dict]:
        cur = await self.conn.execute(
            "SELECT * FROM calendar_events WHERE ts>=? AND ts<=? ORDER BY ts", (_iso(a), _iso(b)))
        return [dict(r) for r in await cur.fetchall()]

    # ── автоторговля ────────────────────────────────────────────────────────
    async def set_autotrade_asked(self, uid: int) -> None:
        await self.conn.execute("UPDATE users SET autotrade_asked=1 WHERE id=?", (uid,))
        await self.conn.commit()

    async def not_asked_autotrade(self) -> list[int]:
        """Подписчики, которых бот ещё не спрашивал про автоторговлю и у кого нет счёта."""
        cur = await self.conn.execute(
            "SELECT id FROM users WHERE blocked=0 AND autotrade_asked=0 "
            "AND id NOT IN (SELECT user_id FROM trade_accounts)")
        return [r[0] for r in await cur.fetchall()]

    # ── счета автоторговли (у подписчика может быть несколько, у каждого своя оплата) ───────────
    async def save_trade_account(self, uid: int, meta_id: str, region: str, platform: str, server: str,
                                 login: str, symbol: str, broker: str, currency: str, demo: bool,
                                 paid_until: datetime | None = None, read_only: bool = False) -> int:
        """Новый счёт подписчика; возвращает его id. read_only — вход по инвесторскому паролю (только цены)."""
        cur = await self.conn.execute(
            "INSERT INTO trade_accounts (user_id, meta_id, region, platform, server, login, symbol, broker, "
            "currency, demo, enabled, created_at, paid_until, read_only) VALUES (?,?,?,?,?,?,?,?,?,?,1,?,?,?)",
            (uid, meta_id, region, platform, server, login, symbol, broker, currency, int(demo), _iso(now()),
             _iso(paid_until) if paid_until else None, int(read_only)))
        await self.conn.execute("INSERT OR IGNORE INTO funnel (user_id, step, created_at) VALUES (?,?,?)",
                                (uid, "connected", _iso(now())))
        await self.conn.commit()
        return int(cur.lastrowid)

    async def set_prop(self, aid: int, plan: str, stage: str, size: float, day: str, day_balance: float,
                       peak: float) -> None:
        await self.conn.execute(
            "UPDATE trade_accounts SET prop_plan=?, prop_stage=?, prop_size=?, prop_day=?, prop_day_balance=?, "
            "prop_peak=?, prop_halt='', prop_days=0, prop_last_day='', prop_min_equity=?, prop_worst_day=0 "
            "WHERE id=?", (plan, stage, size, day, day_balance, peak, min(peak, day_balance), aid))
        await self.conn.commit()

    async def update_prop_state(self, aid: int, **fields) -> None:
        """prop_day, prop_day_balance, prop_peak, prop_halt, prop_days, prop_last_day, prop_min_equity …"""
        allowed = {"prop_day", "prop_day_balance", "prop_peak", "prop_halt", "prop_days", "prop_last_day",
                   "prop_min_equity", "prop_worst_day", "prop_stage"}
        keys = [k for k in fields if k in allowed]
        if not keys:
            return
        await self.conn.execute(f"UPDATE trade_accounts SET {', '.join(k + '=?' for k in keys)} WHERE id=?",
                                (*(fields[k] for k in keys), aid))
        await self.conn.commit()

    async def stop_losses_since(self, aid: int, since: datetime) -> int:
        """Сколько сделок автоторговли на счёте закрылось по Stop Loss начиная с since."""
        cur = await self.conn.execute(
            "SELECT COUNT(*) FROM auto_trades a JOIN signals s ON s.id = a.signal_id "
            "WHERE a.account_id=? AND a.position_id IS NOT NULL AND a.position_id != '' "
            "AND s.status='sl' AND s.closed_at>=?", (aid, _iso(since)))
        return int((await cur.fetchone())[0])

    async def stop_loss_signals_since(self, aid: int, since: datetime) -> list[int]:
        """Сигналы со сделкой бота на счёте, закрытые по Stop Loss начиная с since."""
        cur = await self.conn.execute(
            "SELECT a.signal_id FROM auto_trades a JOIN signals s ON s.id = a.signal_id "
            "WHERE a.account_id=? AND a.position_id IS NOT NULL AND a.position_id != '' "
            "AND s.status='sl' AND s.closed_at>=?", (aid, _iso(since)))
        return [int(r[0]) for r in await cur.fetchall()]

    async def first_direction_since(self, aid: int, since: datetime) -> int:
        """Сторона первой сделки бота на счёте с since (1 BUY, -1 SELL, 0 — сделок не было)."""
        cur = await self.conn.execute(
            "SELECT s.direction FROM auto_trades a JOIN signals s ON s.id = a.signal_id "
            "WHERE a.account_id=? AND a.position_id IS NOT NULL AND a.position_id != '' AND a.signal_id > 0 "
            "AND s.created_at>=? ORDER BY s.created_at, s.id LIMIT 1", (aid, _iso(since)))
        row = await cur.fetchone()
        return int(row[0]) if row else 0

    async def close_account_auto_trades(self, aid: int) -> None:
        await self.conn.execute("UPDATE auto_trades SET status='closed' WHERE account_id=? AND status='open'", (aid,))
        await self.conn.commit()

    async def get_account(self, aid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM trade_accounts WHERE id=?", (aid,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def user_accounts(self, uid: int) -> list[dict]:
        cur = await self.conn.execute("SELECT * FROM trade_accounts WHERE user_id=? ORDER BY id", (uid,))
        return [dict(r) for r in await cur.fetchall()]

    async def get_trade_account(self, uid: int) -> dict | None:
        """Первый счёт подписчика (есть ли у него вообще подключённый счёт)."""
        accs = await self.user_accounts(uid)
        return accs[0] if accs else None

    async def delete_account(self, aid: int) -> None:
        await self.conn.execute("DELETE FROM trade_accounts WHERE id=?", (aid,))
        await self.conn.commit()

    async def set_account_risk(self, aid: int, risk_pct: float | None) -> None:
        """Риск на сделку для обычного счёта, % средств (None — как у всех, AUTOTRADE_RISK_PCT)."""
        await self.conn.execute("UPDATE trade_accounts SET risk_pct=? WHERE id=?", (risk_pct, aid))
        await self.conn.commit()

    async def set_boost(self, aid: int, start: float | None, goal: float | None = None) -> None:
        """Режим «Разгон» счёта: start — баланс при включении, goal — баланс-цель; None — выключить."""
        await self.conn.execute("UPDATE trade_accounts SET boost_start=?, boost_goal=? WHERE id=?",
                                (start, goal if start is not None else None, aid))
        await self.conn.commit()

    async def open_trades_on(self, aid: int) -> int:
        """Сколько сделок бота сейчас открыто на счёте."""
        cur = await self.conn.execute("SELECT COUNT(*) FROM auto_trades WHERE account_id=? AND status='open' "
                                      "AND signal_id>0", (aid,))
        return int((await cur.fetchone())[0])

    async def set_trade_enabled(self, aid: int, enabled: bool) -> None:
        await self.conn.execute("UPDATE trade_accounts SET enabled=? WHERE id=?", (int(enabled), aid))
        await self.conn.commit()

    async def trade_accounts(self, enabled_only: bool = False, exempt: frozenset[int] = frozenset()) -> list[dict]:
        """Счета для автоторговли; enabled_only — включённые и оплаченные (exempt — админы, им оплата не нужна)."""
        if not enabled_only:
            cur = await self.conn.execute("SELECT * FROM trade_accounts ORDER BY id")
            return [dict(r) for r in await cur.fetchall()]
        cur = await self.conn.execute(
            "SELECT a.* FROM trade_accounts a JOIN users u ON u.id=a.user_id WHERE a.enabled=1 AND u.blocked=0 "
            "ORDER BY a.id")
        t = now()
        return [dict(r) for r in await cur.fetchall()
                if r["user_id"] in exempt or (_parse(r["paid_until"]) or t) > t]

    async def extend_account(self, aid: int, days: int) -> datetime:
        """Продлевает оплату счёта на days дней (от сегодня или от конца текущей оплаты)."""
        acc = await self.get_account(aid)
        base = max(now(), _parse((acc or {}).get("paid_until")) or now())
        until = base + timedelta(days=days)
        await self.conn.execute("UPDATE trade_accounts SET paid_until=? WHERE id=?", (_iso(until), aid))
        await self.conn.commit()
        return until

    async def add_credit(self, uid: int, n: int = 1) -> int:
        """+n оплаченных подключений нового счёта; возвращает, сколько их теперь."""
        await self.conn.execute("UPDATE users SET autotrade_credits=autotrade_credits+? WHERE id=?", (n, uid))
        await self.conn.commit()
        return await self.credits(uid)

    async def credits(self, uid: int) -> int:
        cur = await self.conn.execute("SELECT autotrade_credits FROM users WHERE id=?", (uid,))
        row = await cur.fetchone()
        return int(row[0] or 0) if row else 0

    async def use_credit(self, uid: int) -> bool:
        cur = await self.conn.execute(
            "UPDATE users SET autotrade_credits=autotrade_credits-1 WHERE id=? AND autotrade_credits>0", (uid,))
        await self.conn.commit()
        return cur.rowcount > 0

    async def extend_autotrade(self, uid: int, days: int) -> datetime:
        """Выдать автоторговлю (/grantauto): продлить все счета подписчика, а если счетов нет —
        одно бесплатное подключение. Возвращает, до какого времени."""
        accs = await self.user_accounts(uid)
        if not accs:   # подключение на days дней (обычный кредит дал бы AUTOTRADE_DAYS)
            await self.add_usdt_conn(uid, days)
            return now() + timedelta(days=days)
        return max([await self.extend_account(a["id"], days) for a in accs])

    # ── приглашения друзей ───────────────────────────────────────────────────
    async def set_referrer(self, uid: int, ref: int) -> bool:
        """Запоминает, кто пригласил uid (один раз, не сам себя, пригласивший должен быть в базе)."""
        if ref == uid or not await self.get_user(ref):
            return False
        cur = await self.conn.execute(
            "UPDATE users SET referred_by=? WHERE id=? AND referred_by IS NULL", (ref, uid))
        await self.conn.commit()
        return cur.rowcount > 0

    async def ref_count(self, uid: int) -> int:
        """Сколько приглашённых друзей начали пользоваться ботом (выбрали язык)."""
        cur = await self.conn.execute(
            "SELECT COUNT(*) FROM users WHERE referred_by=? AND lang IS NOT NULL", (uid,))
        return (await cur.fetchone())[0]

    async def top_referrers(self, n: int = 10) -> list[dict]:
        cur = await self.conn.execute(
            "SELECT r.id, r.username, r.first_name, COUNT(*) AS friends FROM users u JOIN users r "
            "ON r.id=u.referred_by WHERE u.lang IS NOT NULL GROUP BY r.id ORDER BY friends DESC LIMIT ?", (n,))
        return [dict(r) for r in await cur.fetchall()]

    async def top_referrers_between(self, since: str, until: str, n: int = 10) -> list[dict]:
        """Кто привёл больше всех друзей, пришедших (joined_at) в [since, until) — для конкурса месяца."""
        cur = await self.conn.execute(
            "SELECT r.id, r.first_name, COUNT(*) AS friends, MAX(u.joined_at) AS last FROM users u JOIN users r "
            "ON r.id=u.referred_by WHERE u.lang IS NOT NULL AND u.joined_at>=? AND u.joined_at<? "
            "GROUP BY r.id ORDER BY friends DESC, last ASC LIMIT ?", (since, until, n))
        return [dict(r) for r in await cur.fetchall()]

    async def referred_total(self) -> int:
        cur = await self.conn.execute("SELECT COUNT(*) FROM users WHERE referred_by IS NOT NULL AND lang IS NOT NULL")
        return (await cur.fetchone())[0]

    # ── воронка и метки рекламы (/ads) ──────────────────────────────────────
    async def set_source(self, uid: int, source: str) -> bool:
        """Метка рекламы, по которой пришёл подписчик (только первая)."""
        cur = await self.conn.execute("UPDATE users SET source=? WHERE id=? AND source IS NULL", (source, uid))
        await self.conn.commit()
        return cur.rowcount > 0

    async def funnel_mark(self, uid: int, step: str) -> bool:
        """Отмечает шаг воронки (первый раз). True — если отмечен сейчас."""
        cur = await self.conn.execute("INSERT OR IGNORE INTO funnel (user_id, step, created_at) VALUES (?,?,?)",
                                      (uid, step, _iso(now())))
        await self.conn.commit()
        return cur.rowcount > 0

    async def funnel_steps(self, uid: int) -> dict[str, str]:
        cur = await self.conn.execute("SELECT step, created_at FROM funnel WHERE user_id=?", (uid,))
        return {r[0]: r[1] for r in await cur.fetchall()}

    async def funnel_report(self, since: datetime | None = None, exclude: frozenset[int] = frozenset()) -> list[dict]:
        """Воронка по меткам: пришли (/start) → выбрали язык → подключили счёт → открыли оплату → оплатили,
        и выручка (⭐ и центы USDT). Метка '' — без метки, 'ref' — по приглашению друга. since — пришли не раньше."""
        ex = ",".join(str(int(x)) for x in exclude) or "0"
        cur = await self.conn.execute(
            "SELECT CASE WHEN u.source IS NOT NULL THEN u.source WHEN u.referred_by IS NOT NULL THEN 'ref' "
            "ELSE '' END AS src, COUNT(*) AS started, SUM(u.lang IS NOT NULL) AS lang, "
            "SUM(EXISTS(SELECT 1 FROM funnel f WHERE f.user_id=u.id AND f.step='connected')) AS connected, "
            "SUM(EXISTS(SELECT 1 FROM funnel f WHERE f.user_id=u.id AND f.step='pay_open')) AS pay_open, "
            "SUM(EXISTS(SELECT 1 FROM payments p WHERE p.user_id=u.id)) AS paid, "
            "COALESCE(SUM((SELECT SUM(amount) FROM payments p WHERE p.user_id=u.id AND currency='USDT')),0) AS usdt, "
            "COALESCE(SUM((SELECT SUM(amount) FROM payments p WHERE p.user_id=u.id AND currency!='USDT')),0) AS stars "
            f"FROM users u WHERE u.id NOT IN ({ex}) AND u.joined_at>=? GROUP BY src ORDER BY started DESC",
            (_iso(since) if since else "",))
        return [dict(r) for r in await cur.fetchall()]

    async def remind_connect_candidates(self, joined_since: datetime, joined_before: datetime, step: str) -> list[dict]:
        """Пришли в [joined_since, joined_before), выбрали язык, не заблокировали бота, счёт не подключили,
        к оплате не переходили и напоминания step ещё не было."""
        cur = await self.conn.execute(
            "SELECT id, lang FROM users WHERE blocked=0 AND lang IS NOT NULL AND joined_at>=? AND joined_at<? "
            "AND id NOT IN (SELECT user_id FROM funnel WHERE step IN ('connected', 'pay_open', ?)) "
            "AND id NOT IN (SELECT user_id FROM trade_accounts)",
            (_iso(joined_since), _iso(joined_before), step))
        return [dict(r) for r in await cur.fetchall()]

    async def remind_pay_candidates(self, opened_since: datetime, opened_before: datetime, step: str) -> list[dict]:
        """Открыли оплату в [opened_since, opened_before), но не оплатили и счёт не подключили; step ещё не было."""
        cur = await self.conn.execute(
            "SELECT u.id, u.lang FROM users u JOIN funnel f ON f.user_id=u.id AND f.step='pay_open' "
            "WHERE u.blocked=0 AND f.created_at>=? AND f.created_at<? "
            "AND u.id NOT IN (SELECT user_id FROM payments) "
            "AND u.id NOT IN (SELECT user_id FROM funnel WHERE step IN ('connected', ?)) "
            "AND u.id NOT IN (SELECT user_id FROM trade_accounts)",
            (_iso(opened_since), _iso(opened_before), step))
        return [dict(r) for r in await cur.fetchall()]

    async def add_bonus_days(self, uid: int, days: int) -> int:
        await self.conn.execute("UPDATE users SET bonus_days=bonus_days+? WHERE id=?", (days, uid))
        await self.conn.commit()
        return await self.bonus_days(uid)

    async def bonus_days(self, uid: int) -> int:
        cur = await self.conn.execute("SELECT bonus_days FROM users WHERE id=?", (uid,))
        row = await cur.fetchone()
        return int(row[0] or 0) if row else 0

    async def take_bonus_days(self, uid: int) -> int:
        """Забирает все бонусные дни (для подключения счёта); возвращает, сколько было."""
        days = await self.bonus_days(uid)
        if days:
            await self.conn.execute("UPDATE users SET bonus_days=0 WHERE id=?", (uid,))
            await self.conn.commit()
        return days

    @staticmethod
    def paid_until(acc: dict | None) -> datetime | None:
        return _parse((acc or {}).get("paid_until"))

    async def autotrade_expired_accounts(self, exempt: frozenset[int] = frozenset()) -> list[dict]:
        """Подключённые счета, у которых оплата закончилась (или не было)."""
        t = now()
        return [a for a in await self.trade_accounts()
                if a["user_id"] not in exempt and (_parse(a["paid_until"]) or t) <= t]

    async def autotrade_expiring(self, within: timedelta, exempt: frozenset[int] = frozenset()) -> list[dict]:
        """Счета, у которых оплата кончается в ближайшее время."""
        a, b = _iso(now()), _iso(now() + within)
        cur = await self.conn.execute(
            "SELECT * FROM trade_accounts WHERE paid_until>? AND paid_until<=?", (a, b))
        return [dict(r) for r in await cur.fetchall() if r["user_id"] not in exempt]

    # ── сделки автоторговли: по сигналу на каждом счёте ─────────────────────
    async def save_auto_trade(self, sid: int, aid: int, uid: int, position_id: str | None, volume: float,
                              status: str, error: str) -> None:
        await self.conn.execute(
            "INSERT OR REPLACE INTO auto_trades (signal_id, account_id, user_id, position_id, volume, status, error, "
            "created_at) VALUES (?,?,?,?,?,?,?,?)", (sid, aid, uid, position_id, volume, status, error, _iso(now())))
        await self.conn.commit()

    async def get_auto_trade(self, sid: int, aid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM auto_trades WHERE signal_id=? AND account_id=?", (sid, aid))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def auto_trades(self, sid: int, status: str | None = None) -> list[dict]:
        if status:
            cur = await self.conn.execute("SELECT * FROM auto_trades WHERE signal_id=? AND status=?", (sid, status))
        else:
            cur = await self.conn.execute("SELECT * FROM auto_trades WHERE signal_id=?", (sid,))
        return [dict(r) for r in await cur.fetchall()]

    async def open_auto_trades(self) -> list[dict]:
        """Все сделки автоторговли со статусом open или error, с данными их сигнала."""
        cur = await self.conn.execute(
            "SELECT t.*, s.status AS signal_status, s.direction, s.entry, s.sl, s.tp, s.part_at, s.created_at "
            "AS signal_at, s.closed_at AS signal_closed_at, s.prop_only, s.size, s.strategy FROM auto_trades t JOIN signals s ON s.id=t.signal_id "
            "WHERE t.status IN ('open','error') AND t.signal_id>0")
        return [dict(r) for r in await cur.fetchall()]

    async def delete_auto_trade(self, sid: int, aid: int) -> None:
        await self.conn.execute("DELETE FROM auto_trades WHERE signal_id=? AND account_id=?", (sid, aid))
        await self.conn.commit()

    async def set_auto_trade_status(self, sid: int, aid: int, status: str) -> None:
        await self.conn.execute("UPDATE auto_trades SET status=? WHERE signal_id=? AND account_id=?",
                                (status, sid, aid))
        await self.conn.commit()

    # ── итоги сделок автоторговли у брокера ───────────────────────────────────
    async def pending_auto_results(self) -> list[dict]:
        """Сделки бота у брокера, итог которых ещё не забрали: сделка или её сигнал уже закрыты."""
        cur = await self.conn.execute(
            "SELECT t.*, s.status AS signal_status FROM auto_trades t JOIN signals s ON s.id=t.signal_id "
            "WHERE t.signal_id>0 AND COALESCE(t.position_id,'')!='' AND t.synced=0 "
            "AND (t.status='closed' OR s.status!='open') ORDER BY t.created_at")
        return [dict(r) for r in await cur.fetchall()]

    async def save_auto_result(self, sid: int, aid: int, synced: int = 1, open_price: float | None = None,
                               close_price: float | None = None, profit: float | None = None,
                               currency: str | None = None, closed_at: str | None = None) -> None:
        await self.conn.execute(
            "UPDATE auto_trades SET open_price=?, close_price=?, profit=?, currency=?, closed_at=?, synced=? "
            "WHERE signal_id=? AND account_id=?",
            (open_price, close_price, profit, currency, closed_at, synced, sid, aid))
        await self.conn.commit()

    async def auto_results(self, since: datetime | None = None, uid: int | None = None) -> list[dict]:
        """Закрытые у брокера сделки автоторговли с итогом (с since, у подписчика uid) и данными сигнала и счёта."""
        q = ("SELECT t.*, s.direction, s.entry AS signal_entry, a.login, a.demo, a.prop_plan "
             "FROM auto_trades t JOIN signals s ON s.id=t.signal_id LEFT JOIN trade_accounts a ON a.id=t.account_id "
             "WHERE t.synced=1")
        args: list = []
        if since is not None:
            q += " AND t.closed_at>=?"
            args.append(_iso(since))
        if uid is not None:
            q += " AND t.user_id=?"
            args.append(uid)
        cur = await self.conn.execute(q + " ORDER BY t.closed_at", args)
        return [dict(r) for r in await cur.fetchall()]

    # ── оплата USDT TRC20 (goldbot/usdt.py) ────────────────────────────────────
    async def usdt_create(self, uid: int, chat_id: int, account_id: int | None, amount: int, days: int,
                          created_ms: int, expires_ms: int) -> int:
        cur = await self.conn.execute(
            "INSERT INTO usdt_orders (user_id, chat_id, account_id, amount, days, created_ms, expires_ms) "
            "VALUES (?,?,?,?,?,?,?)", (uid, chat_id, account_id, amount, days, created_ms, expires_ms))
        await self.conn.commit()
        return cur.lastrowid

    async def usdt_get(self, oid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM usdt_orders WHERE id=?", (oid,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def usdt_pending(self, uid: int | None = None) -> list[dict]:
        sql, args = "SELECT * FROM usdt_orders WHERE status='pending'", ()
        if uid is not None:
            sql, args = sql + " AND user_id=?", (uid,)
        cur = await self.conn.execute(sql + " ORDER BY id", args)
        return [dict(r) for r in await cur.fetchall()]

    async def usdt_open(self, late_since_ms: int) -> list[dict]:
        """Заявки, на которые ещё засчитываем перевод: открытые и просроченные после late_since_ms (подписчик
        заплатил в последние минуты, а перевод подтвердился уже после срока). Их суммы остаются занятыми."""
        cur = await self.conn.execute(
            "SELECT * FROM usdt_orders WHERE status='pending' OR (status='expired' AND expires_ms>=?) ORDER BY id",
            (late_since_ms,))
        return [dict(r) for r in await cur.fetchall()]

    async def usdt_busy_amounts(self, since_ms: int) -> set[int]:
        """Суммы, которые нельзя выдавать новой заявке: открытые и недавно закрытые без оплаты (вдруг
        подписчик заплатит с опозданием — его перевод не должен засчитаться другому)."""
        cur = await self.conn.execute(
            "SELECT amount FROM usdt_orders WHERE status='pending' OR (status!='paid' AND expires_ms>=?)", (since_ms,))
        return {r[0] for r in await cur.fetchall()}

    async def usdt_recent(self, n: int = 15) -> list[dict]:
        cur = await self.conn.execute("SELECT * FROM usdt_orders ORDER BY id DESC LIMIT ?", (n,))
        return [dict(r) for r in await cur.fetchall()]

    async def usdt_expire(self, now_ms: int) -> list[dict]:
        """Просроченные заявки помечает expired и возвращает их (перевод после срока — вручную через админа)."""
        cur = await self.conn.execute(
            "SELECT * FROM usdt_orders WHERE status='pending' AND expires_ms<?", (now_ms,))
        rows = [dict(r) for r in await cur.fetchall()]
        if rows:
            await self.conn.execute("UPDATE usdt_orders SET status='expired' WHERE status='pending' AND expires_ms<?",
                                    (now_ms,))
            await self.conn.commit()
        return rows

    async def usdt_cancel(self, oid: int, uid: int) -> bool:
        cur = await self.conn.execute(
            "UPDATE usdt_orders SET status='cancelled' WHERE id=? AND user_id=? AND status='pending'", (oid, uid))
        await self.conn.commit()
        return cur.rowcount > 0

    async def usdt_used_tx(self) -> set[str]:
        cur = await self.conn.execute("SELECT tx_id FROM usdt_orders WHERE tx_id IS NOT NULL")
        return {r[0] for r in await cur.fetchall()}

    async def usdt_set_cryptobot(self, oid: int, invoice_id: int, url: str) -> None:
        await self.conn.execute("UPDATE usdt_orders SET cb_invoice=?, cb_url=? WHERE id=?", (invoice_id, url, oid))
        await self.conn.commit()

    async def usdt_set_xrocket(self, oid: int, invoice_id: str, url: str) -> None:
        await self.conn.execute("UPDATE usdt_orders SET xr_invoice=?, xr_url=? WHERE id=?", (invoice_id, url, oid))
        await self.conn.commit()

    async def usdt_mark_paid(self, oid: int, tx_id: str, paid_ms: int) -> bool:
        """Заявку — в оплаченные (один раз; один перевод — только на одну заявку). Принимает и
        просроченную заявку (ручное подтверждение админом)."""
        try:
            cur = await self.conn.execute(
                "UPDATE usdt_orders SET status='paid', tx_id=?, paid_ms=? WHERE id=? AND status IN ('pending','expired')",
                (tx_id, paid_ms, oid))
            await self.conn.commit()
        except Exception:  # noqa: BLE001 — tx_id уже засчитан на другую заявку
            await self.conn.rollback()
            return False
        return cur.rowcount > 0

    async def _usdt_conns(self, uid: int) -> list[int]:
        raw = await self.get_kv(f"usdt_conn:{uid}")
        try:
            return [int(x) for x in json.loads(raw)] if raw else []
        except (ValueError, TypeError):
            return []

    async def add_usdt_conn(self, uid: int, days: int) -> int:
        """+1 подключение нового счёта, оплаченное в USDT на days дней; возвращает, сколько их теперь."""
        conns = await self._usdt_conns(uid) + [int(days)]
        await self.set_kv(f"usdt_conn:{uid}", json.dumps(conns))
        return len(conns)

    async def usdt_conns(self, uid: int) -> int:
        return len(await self._usdt_conns(uid))

    async def take_usdt_conn(self, uid: int) -> int:
        """Забирает одно оплаченное в USDT подключение; возвращает его дни (0 — нет)."""
        conns = await self._usdt_conns(uid)
        if not conns:
            return 0
        days = conns.pop(0)
        await self.set_kv(f"usdt_conn:{uid}", json.dumps(conns))
        return days

    # ── key-value ───────────────────────────────────────────────────────────
    async def get_kv(self, k: str, default: str | None = None) -> str | None:
        cur = await self.conn.execute("SELECT v FROM kv WHERE k=?", (k,))
        row = await cur.fetchone()
        return row[0] if row else default

    async def set_kv(self, k: str, v: str) -> None:
        await self.conn.execute("INSERT INTO kv (k, v) VALUES (?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                                (k, v))
        await self.conn.commit()

    # ── сигналы для проп-фирм (goldbot/prop_signals.py) ────────────────────────
    async def get_prop_sub(self, uid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM prop_subs WHERE user_id=?", (uid,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def save_prop_sub(self, uid: int, plan: str, stage: str, size: float, balance: float | None = None) -> None:
        """Анкета проп-подписчика: новый счёт или этап — баланс, торговые дни и день начинаются заново
        (выбор «только проп-сигналы» сохраняется)."""
        bal = size if balance is None else balance
        old = await self.get_prop_sub(uid)
        await self.conn.execute(
            "INSERT OR REPLACE INTO prop_subs (user_id, plan, stage, size, balance, day, day_balance, peak, days, "
            "last_day, enabled, only_prop, created_at) VALUES (?,?,?,?,?,NULL,?,?,0,NULL,1,?,?)",
            (uid, plan, stage, size, bal, bal, max(bal, size), int(bool(old and old.get("only_prop"))), _iso(now())))
        await self.conn.commit()

    async def update_prop_sub(self, uid: int, **fields) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        await self.conn.execute(f"UPDATE prop_subs SET {cols} WHERE user_id=?", (*fields.values(), uid))
        await self.conn.commit()

    async def prop_subs(self, enabled_only: bool = True) -> list[dict]:
        q = "SELECT * FROM prop_subs" + (" WHERE enabled=1" if enabled_only else "")
        cur = await self.conn.execute(q)
        return [dict(r) for r in await cur.fetchall()]

    async def add_prop_trade(self, sid: int, uid: int, direction: int, entry: float, sl: float, tp: float,
                             lot: float, msg_id: int | None = None) -> None:
        await self.conn.execute(
            "INSERT OR REPLACE INTO prop_trades (signal_id, user_id, direction, entry, sl, tp, lot, msg_id, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)", (sid, uid, direction, entry, sl, tp, lot, msg_id, _iso(now())))
        await self.conn.commit()

    async def open_prop_trades(self, uid: int | None = None, sid: int | None = None) -> list[dict]:
        q, args = "SELECT * FROM prop_trades WHERE status='open'", []
        if uid is not None:
            q, args = q + " AND user_id=?", [*args, uid]
        if sid is not None:
            q, args = q + " AND signal_id=?", [*args, sid]
        cur = await self.conn.execute(q, args)
        return [dict(r) for r in await cur.fetchall()]

    async def closed_prop_trades(self, uid: int, limit: int = 100) -> list[dict]:
        """Закрытые проп-сделки пользователя (без тех, от которых он отказался), новые сверху — история в приложении."""
        cur = await self.conn.execute(
            "SELECT * FROM prop_trades WHERE user_id=? AND status!='open' AND declined=0 "
            "ORDER BY COALESCE(closed_at, created_at) DESC, signal_id DESC LIMIT ?", (uid, limit))
        return [dict(r) for r in await cur.fetchall()]

    async def get_prop_trade(self, sid: int, uid: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM prop_trades WHERE signal_id=? AND user_id=?", (sid, uid))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def close_prop_trade(self, sid: int, uid: int, status: str, pnl: float | None) -> bool:
        """Закрывает проп-сделку; False — уже была закрыта (чтобы не посчитать результат дважды)."""
        cur = await self.conn.execute(
            "UPDATE prop_trades SET status=?, pnl=?, closed_at=? WHERE signal_id=? AND user_id=? AND status='open'",
            (status, pnl, _iso(now()), sid, uid))
        await self.conn.commit()
        return cur.rowcount > 0

    async def prop_day_r(self, since: datetime, weights: dict[str, float] | None = None) -> float:
        """Итог проп-потока с since в R (каждый проп-сигнал один раз): тейк +тейк/стоп, стоп −1, перед новостью — по
        результату одной из сделок. Нужен для стопа дня «только если день в минусе» (PROP_DAY_NEG_ONLY).
        weights — вес риска стратегии (PROP_STRATEGY_RISK): R сделки × вес, как баланс в симуляции челленджа
        (тейк donchian ×0.6 не перекрывает стоп asia ×1.5)."""
        cur = await self.conn.execute(
            "SELECT p.signal_id, MAX(p.entry), MAX(p.sl), MAX(p.tp), MAX(p.status), MAX(p.pnl / NULLIF(p.lot, 0)), "
            "MAX(s.strategy) FROM prop_trades p LEFT JOIN signals s ON s.id = p.signal_id "
            "WHERE p.status != 'open' AND p.closed_at >= ? GROUP BY p.signal_id", (_iso(since),))
        total = 0.0
        for _, e, sl, tp, st, pnl_per_lot, key in await cur.fetchall():
            dist = abs(e - sl) or 1e-9
            w = (weights or {}).get(key or "", 1.0)
            if st == "tp":
                total += w * abs(tp - e) / dist
            elif st == "sl":
                total -= w
            elif pnl_per_lot is not None:
                total += w * pnl_per_lot / (100 * dist)
        return total

    async def set_prop_declined(self, sid: int, uid: int, declined: bool) -> None:
        await self.conn.execute("UPDATE prop_trades SET declined=? WHERE signal_id=? AND user_id=?",
                                (int(declined), sid, uid))
        await self.conn.commit()
