import asyncio
import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from goldbot import bot as botmod
from goldbot import cryptobot as cb
from goldbot import usdt
from goldbot.config import config
from goldbot.db import DB
from tests.test_channel import make_app
from tests.test_usdt import WALLET


class PureTests(unittest.TestCase):
    def test_paid_and_time(self):
        invs = [{"invoice_id": 1, "status": "paid", "asset": "USDT", "paid_at": "2026-12-06T03:00:00.000Z"},
                {"invoice_id": 2, "status": "active", "asset": "USDT"},
                {"invoice_id": 3, "status": "paid", "asset": "TON"}]
        self.assertEqual(list(cb.paid(invs)), [1])
        self.assertEqual(cb.paid_ms(invs[0]), 1796526000000)
        self.assertEqual(cb.paid_ms({}), 0)


class FlowTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=100.0, usdt_days=30, admin_ids={999},
                                  cryptobot_token="tok")
        self.p = mock.patch.object(botmod, "config", cfg)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_one_tap_payment(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app._connecting = set()
                app.fmt_dt = lambda dt: "DT"
                await db.add_user(7, "trader", "Ali")
                await db.set_lang(7, "ru")
                create = mock.AsyncMock(return_value={"invoice_id": 55, "bot_invoice_url": "https://t.me/CryptoBot?start=IV55"})
                with mock.patch.object(cb.CryptoPay, "create_invoice", create):
                    await app.usdt_new_order(7, 7, "ru", None)
                    await app.usdt_new_order(7, 7, "ru", None)   # та же заявка — новый счёт не создаётся
                self.assertEqual(create.await_count, 1)
                self.assertEqual(create.await_args.args[0], 100.0)
                chat, text, kw = app.bot.sent[-1]
                self.assertIn("кнопку оплаты", text)
                self.assertNotIn(WALLET, text)                    # есть счёт — адрес TRC20 и биржи не показываем
                self.assertEqual(kw["reply_markup"].inline_keyboard[0][0].url, "https://t.me/CryptoBot?start=IV55")
                o = (await db.usdt_pending(7))[0]
                self.assertEqual(o["cb_invoice"], 55)

                active = [{"invoice_id": 55, "status": "active", "asset": "USDT", "amount": "100.00"}]
                paid = [{"invoice_id": 55, "status": "paid", "asset": "USDT", "amount": "100.00",
                         "paid_at": "2026-12-06T03:00:00Z"}]
                with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=[])):
                    with mock.patch.object(cb.CryptoPay, "invoices", mock.AsyncMock(return_value=active)):
                        self.assertEqual(await app.usdt_check(), 0)
                    with mock.patch.object(cb.CryptoPay, "invoices", mock.AsyncMock(return_value=paid)):
                        self.assertEqual(await app.usdt_check(), 1)
                        self.assertEqual(await app.usdt_check(), 0)
                self.assertEqual((await db.usdt_get(o["id"]))["status"], "paid")
                self.assertEqual(await db.take_usdt_conn(7), 30)
                admin = [x[1] for x in app.bot.sent if x[0] == 999]
                self.assertEqual(len(admin), 1)
                self.assertIn("CryptoBot", admin[0])
                self.assertNotIn("tronscan", admin[0])
                await db.close()
        asyncio.run(go())

    def test_invoice_failure_keeps_transfer(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app.fmt_dt = lambda dt: "DT"
                await db.add_user(7, "trader", "Ali")
                with mock.patch.object(cb.CryptoPay, "create_invoice", mock.AsyncMock(side_effect=cb.CryptoPayError("x"))):
                    await app.usdt_new_order(7, 7, "ru", None)
                chat, text, kw = app.bot.sent[-1]
                self.assertIn(WALLET, text)
                self.assertIsNone(kw["reply_markup"].inline_keyboard[0][0].url)
                await db.close()
        asyncio.run(go())
