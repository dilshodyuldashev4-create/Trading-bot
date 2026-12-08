"""Метки рекламы (/start <метка>), воронка /ads и напоминания застрявшим."""
import asyncio
import os
import tempfile
import unittest
from datetime import timedelta

from goldbot import funnel
from goldbot.db import DB, _iso, now
from tests.test_channel import make_app


def run(coro):
    return asyncio.run(coro)


async def setup(d):
    db = DB(os.path.join(d, "t.db"))
    await db.connect()
    app = make_app(db)
    app.autotrader = object()          # автоторговля включена
    app.is_admin = lambda uid: uid == 999
    return db, app


async def user(db, uid, lang="ru", joined=None, source=None):
    await db.add_user(uid, None, f"U{uid}")
    if lang:
        await db.set_lang(uid, lang)
    if joined is not None:
        await db.conn.execute("UPDATE users SET joined_at=? WHERE id=?", (_iso(joined), uid))
        await db.conn.commit()
    if source:
        await db.set_source(uid, source)


async def set_step_time(db, uid, step, when):
    await db.conn.execute("UPDATE funnel SET created_at=? WHERE user_id=? AND step=?", (_iso(when), uid, step))
    await db.conn.commit()


class SourceTests(unittest.TestCase):
    def test_parse_source(self):
        self.assertEqual(funnel.parse_source("tgads1"), "tgads1")
        self.assertEqual(funnel.parse_source("tg-ads_2"), "tg-ads_2")
        self.assertIsNone(funnel.parse_source(""))
        self.assertIsNone(funnel.parse_source(None))
        self.assertIsNone(funnel.parse_source("ref_123"))          # приглашение друга — не реклама
        self.assertIsNone(funnel.parse_source("bad label"))
        self.assertIsNone(funnel.parse_source("x" * 65))

    def test_source_saved_once(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, _ = await setup(d)
                await user(db, 1)
                self.assertTrue(await db.set_source(1, "tgads1"))
                self.assertFalse(await db.set_source(1, "tgads2"))  # первая метка остаётся
                self.assertEqual((await db.get_user(1))["source"], "tgads1")
                await db.close()
        run(go())


class ReportTests(unittest.TestCase):
    def test_funnel_by_source(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app = await setup(d)
                for uid in (1, 2, 3):
                    await user(db, uid, source="tgads1")
                await user(db, 4, lang=None, source="tgads1")         # нажал старт, язык не выбрал
                await user(db, 5)                                     # без метки
                await user(db, 6, source="tgads2")
                await user(db, 7)
                await db.set_referrer(7, 5)                           # по приглашению друга
                await user(db, 999, source="tgads1")                  # админ в отчёт не идёт
                await db.save_trade_account(1, "m1", "london", "mt5", "S", "111", "XAUUSD", "B", "USD", False)
                await db.funnel_mark(2, "pay_open")
                await db.funnel_mark(1, "pay_open")
                await db.add_payment(1, 10000, "USDT", "tx1")         # 100 USDT в центах
                await db.add_payment(6, 500, "XTR", "c1")
                rows = {r["src"]: r for r in await db.funnel_report(exclude=frozenset({999}))}
                a = rows["tgads1"]
                self.assertEqual((a["started"], a["lang"], a["connected"], a["pay_open"], a["paid"], a["usdt"]),
                                 (4, 3, 1, 2, 1, 10000))
                self.assertEqual(rows["tgads2"]["stars"], 500)
                self.assertEqual(rows[""]["started"], 1)
                self.assertEqual(rows["ref"]["started"], 1)
                # отчёт: все вместе, метки с ссылками, созданная, но пустая метка тоже видна
                self.assertIn("tgads3", await app.ads_new("tgads3"))
                self.assertIn("Формат", await app.ads_new("ref_1"))
                text = await app.ads_report(None)
                self.assertIn("Все вместе", text)
                self.assertIn("👆 старт 8", text)                    # ADMIN_IDS в тестах пуст — 999 тут считается
                self.assertIn("t.me/GoldTestBot?start=tgads3", text)
                self.assertLess(text.index("tgads1"), text.index("tgads2"))   # больше оплат — выше
                self.assertIn("100 USDT", text)
                self.assertIn("по приглашению друга", text)
                # за период: старые подписчики не попадают
                await db.conn.execute("UPDATE users SET joined_at=? WHERE id=5", (_iso(now() - timedelta(days=30)),))
                await db.conn.commit()
                rows = {r["src"]: r for r in await db.funnel_report(now() - timedelta(days=7), frozenset({999}))}
                self.assertNotIn("", rows)
                await db.close()
        run(go())

    def test_backfill_from_existing_accounts_and_orders(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, _ = await setup(d)
                await user(db, 1)
                await user(db, 2)
                await db.conn.execute("INSERT INTO trade_accounts (user_id, meta_id, region, platform, server, login, "
                                      "symbol, created_at) VALUES (1,'m','l','mt5','s','1','XAUUSD',?)", (_iso(now()),))
                await db.usdt_create(2, 2, None, 100_000_000, 30, 1_700_000_000_000, 1_700_000_600_000)
                await db.conn.commit()
                await db.connect()                                    # перезапуск: шаги берутся из старых данных
                self.assertIn("connected", await db.funnel_steps(1))
                steps = await db.funnel_steps(2)
                self.assertTrue(steps["pay_open"].startswith("2023-11-14T22:13:20"))
                await db.close()
        run(go())


class RemindTests(unittest.TestCase):
    def test_connect_and_pay_reminders(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app = await setup(d)
                t0 = now()
                self.assertEqual(await app.funnel_remind(t0), 0)      # первый запуск только запоминает время
                await user(db, 10, joined=t0 - timedelta(days=30))    # старый подписчик — не трогаем
                await user(db, 1, "de")                               # новый, счёт не подключил
                await user(db, 2)                                     # подключил счёт
                await db.save_trade_account(2, "m", "l", "mt5", "s", "1", "XAUUSD", "B", "USD", False)
                await user(db, 3)                                     # открыл оплату и бросил
                await db.funnel_mark(3, "pay_open")
                await user(db, 4)                                     # открыл оплату и оплатил
                await db.funnel_mark(4, "pay_open")
                await db.add_payment(4, 10000, "USDT", "tx")
                await user(db, 999)                                   # админ
                self.assertEqual(await app.funnel_remind(t0 + timedelta(hours=1)), 0)   # рано
                # через 3 часа — только тот, кто бросил оплату
                self.assertEqual(await app.funnel_remind(t0 + timedelta(hours=3)), 1)
                self.assertEqual(app.bot.sent[-1][0], 3)
                self.assertIn("оплату", app.bot.sent[-1][1])
                self.assertEqual(app.bot.sent[-1][2]["reply_markup"].inline_keyboard[0][0].callback_data, "at:yes")
                # через сутки с небольшим: первое про счёт (на языке подписчика), второе про оплату
                sent = await app.funnel_remind(t0 + timedelta(hours=25))
                self.assertEqual(sent, 2)
                to = {c: txt for c, txt, _ in app.bot.sent}
                self.assertIn("MT4/MT5", to[1])
                self.assertIn("Konto", to[1])
                self.assertEqual(await app.funnel_remind(t0 + timedelta(hours=26)), 0)   # не повторяем
                # через 3 дня — второе (последнее) про счёт
                self.assertEqual(await app.funnel_remind(t0 + timedelta(hours=73)), 1)
                self.assertEqual(await app.funnel_remind(t0 + timedelta(days=9)), 0)
                got = [c for c, _, _ in app.bot.sent]
                self.assertEqual(got.count(1), 2)
                self.assertEqual(got.count(3), 2)
                for uid in (2, 4, 10, 999):
                    self.assertNotIn(uid, got)
                await db.close()
        run(go())

    def test_off_switch_and_no_autotrade(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app = await setup(d)
                await db.set_kv("funnel_since", _iso(now() - timedelta(days=5)))
                await user(db, 1, joined=now() - timedelta(days=2))
                await db.set_kv("funnel_remind_off", "1")
                self.assertEqual(await app.funnel_remind(), 0)
                await db.set_kv("funnel_remind_off", "0")
                app.autotrader = None
                self.assertEqual(await app.funnel_remind(), 0)
                app.autotrader = object()
                self.assertEqual(await app.funnel_remind(), 1)
                await db.close()
        run(go())


if __name__ == "__main__":
    unittest.main()
