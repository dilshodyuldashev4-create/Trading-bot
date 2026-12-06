import asyncio
import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from goldbot import bot as botmod
from goldbot import cryptobot as cb
from goldbot import usdt
from goldbot import xrocket as xr
from goldbot.config import config
from goldbot.db import DB
from tests.test_channel import make_app
from tests.test_usdt import WALLET


class PureTests(unittest.TestCase):
    def test_paid_time_amount(self):
        invs = [{"id": 1, "status": "paid", "currency": "USDT", "amount": 100,
                 "payments": [{"paymentAmount": 100, "paid": "2026-12-06T03:00:00.000Z"}]},
                {"id": 2, "status": "active", "currency": "USDT"},
                {"id": 3, "status": "paid", "currency": "TONCOIN"}]
        self.assertEqual(list(xr.paid(invs)), [1])
        self.assertEqual(xr.paid_ms(invs[0]), 1796526000000)
        self.assertEqual(xr.paid_ms({}), 0)
        self.assertEqual(xr.received(invs[0]), 100.0)
        self.assertEqual(xr.received({"amount": 99.5}), 99.5)


class FlowTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=100.0, usdt_days=30, admin_ids={999},
                                  cryptobot_token="", xrocket_token="tok")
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
                create = mock.AsyncMock(return_value={"id": 77, "link": "https://t.me/xrocket?start=inv_77"})
                with mock.patch.object(xr.XRocketPay, "create_invoice", create):
                    await app.usdt_new_order(7, 7, "ru", None)
                    await app.usdt_new_order(7, 7, "ru", None)   # та же заявка — новый счёт не создаётся
                self.assertEqual(create.await_count, 1)
                self.assertEqual(create.await_args.args[0], 100.0)
                chat, text, kw = app.bot.sent[-1]
                self.assertIn("xRocket", text)
                self.assertIn(WALLET, text)
                kb = kw["reply_markup"].inline_keyboard
                self.assertEqual(kb[0][0].url, "https://t.me/xrocket?start=inv_77")
                self.assertIsNone(kb[1][0].url)                    # кнопки CryptoBot нет — токена нет
                o = (await db.usdt_pending(7))[0]
                self.assertEqual(o["xr_invoice"], 77)

                active = [{"id": 77, "status": "active", "currency": "USDT", "amount": 100}]
                paid = [{"id": 77, "status": "paid", "currency": "USDT", "amount": 100,
                         "payments": [{"paymentAmount": 100, "paid": "2026-12-06T03:00:00Z"}]}]
                with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=[])):
                    with mock.patch.object(xr.XRocketPay, "invoices", mock.AsyncMock(return_value=active)):
                        self.assertEqual(await app.usdt_check(), 0)
                    with mock.patch.object(xr.XRocketPay, "invoices", mock.AsyncMock(return_value=paid)):
                        self.assertEqual(await app.usdt_check(), 1)
                        self.assertEqual(await app.usdt_check(), 0)
                o = await db.usdt_get(o["id"])
                self.assertEqual(o["status"], "paid")
                self.assertEqual(o["tx_id"], "xrocket:77")
                self.assertEqual(await db.take_usdt_conn(7), 30)
                admin = [x[1] for x in app.bot.sent if x[0] == 999]
                self.assertEqual(len(admin), 1)
                self.assertIn("xRocket", admin[0])
                self.assertNotIn("tronscan", admin[0])
                await db.close()
        asyncio.run(go())

    def test_both_buttons_and_failure(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app.fmt_dt = lambda dt: "DT"
                await db.add_user(7, "trader", "Ali")
                cfg = dataclasses.replace(botmod.config, cryptobot_token="cbt")
                with mock.patch.object(botmod, "config", cfg), \
                        mock.patch.object(cb.CryptoPay, "create_invoice", mock.AsyncMock(
                            return_value={"invoice_id": 5, "bot_invoice_url": "https://t.me/CryptoBot?start=IV5"})), \
                        mock.patch.object(xr.XRocketPay, "create_invoice", mock.AsyncMock(
                            side_effect=xr.XRocketError("unsupported"))):
                    await app.usdt_new_order(7, 7, "ru", None)
                chat, text, kw = app.bot.sent[-1]
                kb = kw["reply_markup"].inline_keyboard
                self.assertEqual(kb[0][0].url, "https://t.me/CryptoBot?start=IV5")
                self.assertIsNone(kb[1][0].url)                    # xRocket не создался — только CryptoBot
                self.assertIn(WALLET, text)
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
