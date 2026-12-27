"""Бот платный целиком (BOT_PRICE_USD): экран оплаты, оплата доступа в USDT, рассылки только оплатившим."""
import asyncio
import dataclasses
import os
import tempfile
import time
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest import mock

from aiogram.types import CallbackQuery, Message

from goldbot import bot as botmod
from goldbot import usdt
from goldbot.config import config
from goldbot.db import DB, now
from tests.test_channel import make_app

WALLET = "T" + "A" * 33
OTHER = "T" + "B" * 33
ADMIN = 999


class PaidBotTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=100.0, usdt_days=30, admin_ids={ADMIN},
                                  bot_price_usd=1000.0, bot_access_days=30, xrocket_token="", cryptobot_token="")
        self.p = mock.patch.object(botmod, "config", cfg)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def run_db(self, fn):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app._connecting = set()
                app._access = {}
                app.fmt_dt = lambda dt: "DT"
                try:
                    await fn(db, app)
                finally:
                    await db.close()
        asyncio.run(go())

    def test_no_access_without_payment_admin_free(self):
        async def fn(db, app):
            await db.add_user(7, "trader", "Ali")
            self.assertFalse(app.has_access(7))
            self.assertTrue(app.has_access(ADMIN))
            self.assertFalse(app.at_free(7))
            await app.paywall(7, "ru")
            text, kw = app.bot.sent[-1][1], app.bot.sent[-1][2]
            self.assertIn("1000 USDT", text)
            self.assertEqual(kw["reply_markup"].inline_keyboard[0][0].callback_data, "usdt:bot")
        self.run_db(fn)

    def test_access_order_paid_opens_bot_and_autotrade(self):
        async def fn(db, app):
            await db.add_user(7, "trader", "Ali")
            await db.set_lang(7, "ru")
            await db.save_trade_account(7, "m", "london", "mt5", "Srv", "111", "XAUUSD", "B", "USD", False,
                                        paid_until=now() + timedelta(days=2))
            await app.usdt_new_order(7, 7, "ru", botmod.ACCESS_AID)
            o = (await db.usdt_pending(7))[0]
            self.assertEqual(o["days"], 30)
            self.assertTrue(1000_010_000 <= o["amount"] <= 1000_990_000)   # 1000 USDT + метка в центах
            self.assertIn("Доступ к боту", app.bot.sent[-1][1])
            pay = [usdt.Transfer("t_ok", o["amount"], int(time.time() * 1000), OTHER)]
            with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=pay)):
                self.assertEqual(await app.usdt_check(), 1)
            self.assertTrue(app.has_access(7))
            self.assertTrue(app.at_free(7))                 # автоторговля входит в цену
            self.assertEqual(await db.usdt_conns(7), 0)     # отдельное подключение автоторговли не начислено
            acc = (await db.user_accounts(7))[0]
            self.assertGreater(db.paid_until(acc), now() + timedelta(days=29))   # счёт оплачен до конца доступа
            self.assertTrue(any("Доступ к боту открыт" in (x[1] or "") for x in app.bot.sent if x[0] == 7))
            admin = [x[1] for x in app.bot.sent if x[0] == ADMIN]
            self.assertEqual(len(admin), 1)
            self.assertIn("Доступ к боту", admin[0])
            # данные сохранены в базе — после перезапуска доступ остаётся
            self.assertIn(7, await db.access_map())
        self.run_db(fn)

    def test_no_referral_discount_on_access(self):
        async def fn(db, app):
            await db.add_user(7, None, "Ali")
            with mock.patch.object(app, "ref_discount", mock.AsyncMock(return_value=50.0)):
                await app.usdt_new_order(7, 7, "ru", botmod.ACCESS_AID)
            o = (await db.usdt_pending(7))[0]
            self.assertGreaterEqual(o["amount"], 1000_000_000)
        self.run_db(fn)

    def test_broadcast_and_send_only_to_paid(self):
        async def fn(db, app):
            for uid in (7, 8, ADMIN):
                await db.add_user(uid, None, "U")
            app._access[8] = now() + timedelta(days=5)
            app._access[7] = now() - timedelta(minutes=1)   # доступ закончился
            n = await app.broadcast(await db.active_user_ids(), lambda u: app.bot.send_message(u, "signal"))
            self.assertEqual(n, 2)
            self.assertEqual(sorted(x[0] for x in app.bot.sent), [8, ADMIN])
            app.bot.sent.clear()
            self.assertFalse(await app._send(7, lambda: app.bot.send_message(7, "x")))
            self.assertTrue(await app._send(7, lambda: app.bot.send_message(7, "x"), always=True))
            n = await app.broadcast(await db.active_user_ids(), lambda u: app.bot.send_message(u, "ad"), paid_only=False)
            self.assertEqual(n, 3)
        self.run_db(fn)

    def test_paid_autotrade_users_keep_access_until_paid_date(self):
        async def fn(db, app):
            await db.add_user(7, None, "Paid")
            await db.add_user(8, None, "Expired")
            until = now() + timedelta(days=12)
            await db.save_trade_account(7, "m", "london", "mt5", "S", "1", "XAUUSD", "B", "USD", False, paid_until=until)
            await db.save_trade_account(8, "m", "london", "mt5", "S", "2", "XAUUSD", "B", "USD", False,
                                        paid_until=now() - timedelta(days=1))
            await app.load_access()
            self.assertTrue(app.has_access(7))
            self.assertFalse(app.has_access(8))
            self.assertLess(abs((app.access_until(7) - until).total_seconds()), 1)
            await db.set_access(7, None)                     # переход делается один раз
            await app.load_access()
            self.assertFalse(app.has_access(7))
        self.run_db(fn)

    def test_grant_forever_and_expiry_reminders(self):
        async def fn(db, app):
            await db.add_user(7, None, "Friend")
            await db.add_user(8, None, "Ending")
            await app.grant_access(7, 7, 36500)
            self.assertTrue(app.has_access(7))
            self.assertIn("бессрочно", app.bot.sent[-1][1])
            app._access[8] = now() + timedelta(hours=5)
            await app.access_billing()
            await app.access_billing()                       # одно напоминание
            msgs = [x for x in app.bot.sent if x[0] == 8]
            self.assertEqual(len(msgs), 1)
            self.assertIn("закончится", msgs[0][1])
            self.assertEqual(msgs[0][2]["reply_markup"].inline_keyboard[0][0].callback_data, "usdt:bot")
        self.run_db(fn)

    def test_middleware_shows_paywall(self):
        async def fn(db, app):
            await db.add_user(7, None, "Ali")
            await db.set_lang(7, "ru")
            await db.set_capital(7, 1000)
            mw = botmod.AccessMiddleware(app)
            handler = mock.AsyncMock(return_value="ok")
            user = SimpleNamespace(id=7)

            def msg(text):
                m = mock.MagicMock(spec=Message)
                m.text, m.successful_payment = text, None
                m.chat = SimpleNamespace(id=7, type="private")
                return m

            self.assertIsNone(await mw(handler, msg("📊 Статистика"), {"event_from_user": user}))
            handler.assert_not_called()
            self.assertIn("Бот платный", app.bot.sent[-1][1])
            self.assertEqual(await mw(handler, msg("/start"), {"event_from_user": user}), "ok")
            cb = mock.MagicMock(spec=CallbackQuery)
            cb.data, cb.answer = "usdt:bot", mock.AsyncMock()
            self.assertEqual(await mw(handler, cb, {"event_from_user": user}), "ok")
            cb.data, cb.message = "at:yes", SimpleNamespace(chat=SimpleNamespace(id=7))
            handler.reset_mock()
            self.assertIsNone(await mw(handler, cb, {"event_from_user": user}))
            handler.assert_not_called()
            app._access[7] = now() + timedelta(days=1)       # оплатил — всё работает
            self.assertEqual(await mw(handler, msg("📊 Статистика"), {"event_from_user": user}), "ok")
        self.run_db(fn)


if __name__ == "__main__":
    unittest.main()
