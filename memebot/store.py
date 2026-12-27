"""База агента (отдельный файл SQLite, бот по золоту её только читает для /meme)."""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import asdict

from .safety import is_scam_reason as safety_scam
from .sim import Position

SCHEMA = """
CREATE TABLE IF NOT EXISTS seen (
    chain TEXT, token TEXT, pool TEXT, dex TEXT, symbol TEXT, created TEXT,
    price REAL, liq REAL, seen_at REAL, fast TEXT, full TEXT, hype INTEGER,
    PRIMARY KEY (chain, token));
CREATE INDEX IF NOT EXISTS seen_at_i ON seen(seen_at);
CREATE TABLE IF NOT EXISTS positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, chain TEXT, token TEXT, rule TEXT, status TEXT,
    opened_at REAL, data TEXT);
CREATE INDEX IF NOT EXISTS pos_status_i ON positions(status);
CREATE TABLE IF NOT EXISTS rejects (chain TEXT, level TEXT, reason TEXT, n INTEGER,
    PRIMARY KEY (chain, level, reason));
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
"""


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(seen)")}
        for c in ("creator", "dev"):             # добавлены позже (проверка создателя) — старая база дополняется
            if c not in cols:
                self.db.execute(f"ALTER TABLE seen ADD COLUMN {c} TEXT")
        self.db.execute("CREATE INDEX IF NOT EXISTS seen_creator_i ON seen(chain, creator)")
        self.db.commit()

    # ---- новые токены ----
    def is_seen(self, chain: str, token: str) -> bool:
        return self.db.execute("SELECT 1 FROM seen WHERE chain=? AND token=?", (chain, token)).fetchone() is not None

    def add_seen(self, p: dict, now: float):
        self.db.execute("INSERT OR IGNORE INTO seen (chain, token, pool, dex, symbol, created, price, liq, seen_at) "
                        "VALUES (?,?,?,?,?,?,?,?,?)",
                        (p["chain"], p["token"], p["pool"], p["dex"], p["symbol"], p["created"], p["price"],
                         p["liq"], now))
        self.db.commit()

    def set_check(self, chain: str, token: str, level: str, reasons: list[str], hype: int | None = None):
        self.db.execute(f"UPDATE seen SET {level}=?{', hype=?' if hype is not None else ''} WHERE chain=? AND token=?",
                        (json.dumps(reasons, ensure_ascii=False), *([hype] if hype is not None else []), chain, token))
        for r in reasons[:1] if reasons else []:      # считаем главную причину отказа
            self.db.execute("INSERT INTO rejects VALUES (?,?,?,1) ON CONFLICT(chain, level, reason) DO UPDATE SET n=n+1",
                            (chain, level, _short(r)))
        if not reasons:
            self.db.execute("INSERT INTO rejects VALUES (?,?,'прошёл',1) ON CONFLICT(chain, level, reason) "
                            "DO UPDATE SET n=n+1", (chain, level))
        self.db.commit()

    def set_creator(self, chain: str, token: str, creator: str):
        if creator:
            self.db.execute("UPDATE seen SET creator=? WHERE chain=? AND token=?", (creator, chain, token))
            self.db.commit()

    def creator_history(self, chain: str, creator: str, token: str) -> dict:
        """Другие токены этого создателя, что агент видел за 2 дня: сколько и сколько из них оказались обманом
        (признаки обмана в проверке или у виртуальной покупки вынули ликвидность)."""
        rows = self.db.execute("SELECT token, fast, full FROM seen WHERE chain=? AND creator=? AND token<>?",
                               (chain, creator, token)).fetchall()
        bad = 0
        for t, fast, full in rows:
            reasons = (json.loads(fast) if fast else []) + (json.loads(full) if full else [])
            rugged = self.db.execute("SELECT 1 FROM positions WHERE chain=? AND token=? AND data LIKE ? LIMIT 1",
                                     (chain, t, f'%"reason": {json.dumps("вынули ликвидность")}%')).fetchone()
            if safety_scam(reasons) or rugged:
                bad += 1
        return {"n": len(rows), "bad": bad}

    def due_full(self, chain: str, now: float, delay_min: float, limit: int) -> list[dict]:
        rows = self.db.execute(
            "SELECT token, pool, dex, symbol, created, seen_at FROM seen WHERE chain=? AND full IS NULL "
            "AND seen_at <= ? AND seen_at >= ? ORDER BY seen_at DESC LIMIT ?",
            (chain, now - delay_min * 60, now - (delay_min + 30) * 60, limit)).fetchall()
        return [dict(zip(("token", "pool", "dex", "symbol", "created", "seen_at"), r)) for r in rows]

    def fast_result(self, chain: str, token: str) -> list[str] | None:
        r = self.db.execute("SELECT fast FROM seen WHERE chain=? AND token=?", (chain, token)).fetchone()
        return json.loads(r[0]) if r and r[0] else None

    def prune(self, now: float):
        self.db.execute("DELETE FROM seen WHERE seen_at < ? AND token NOT IN (SELECT token FROM positions)",
                        (now - 2 * 86400,))
        self.db.commit()

    # ---- позиции ----
    def buys_last_hour(self, chain: str, rule: str, now: float) -> int:
        return self.db.execute("SELECT COUNT(*) FROM positions WHERE chain=? AND rule=? AND opened_at>?",
                               (chain, rule, now - 3600)).fetchone()[0]

    def add_position(self, p: Position) -> int:
        cur = self.db.execute("INSERT INTO positions (chain, token, rule, status, opened_at, data) VALUES (?,?,?,?,?,?)",
                              (p.chain, p.token, p.rule, p.status, p.opened_at, json.dumps(asdict(p))))
        self.db.commit()
        return cur.lastrowid

    def save_position(self, pid: int, p: Position):
        self.db.execute("UPDATE positions SET status=?, data=? WHERE id=?", (p.status, json.dumps(asdict(p)), pid))

    def commit(self):
        self.db.commit()

    def open_positions(self) -> list[tuple[int, Position]]:
        return [(i, Position(**json.loads(d))) for i, d in
                self.db.execute("SELECT id, data FROM positions WHERE status='open'").fetchall()]

    def get_kv(self, k: str) -> str | None:
        r = self.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return r[0] if r else None

    def set_kv(self, k: str, v: str):
        self.db.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (k, v))
        self.db.commit()


def _short(reason: str) -> str:
    """Причины с числами группируются: «один кошелёк держит 42 %» → «один кошелёк держит N %»."""
    import re
    return re.sub(r"\$?\d[\d\s.,]*", "N", reason).strip()


def now() -> float:
    return time.time()
