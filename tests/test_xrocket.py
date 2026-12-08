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
    def test_normalize(self):
        cur = xr.norm_current({"id": "inv_9", "priceAmount": "100.00", "priceCurrency": "USDT", "status": "paid",
                               "links": {"telegramBotLink": "https://t.me/xRocket?start=inv_9"}})
        self.assertEqual((cur["id"], cur["link"], cur["amount"], cur["status"]),
                         ("inv_9", "https://t.me/xRocket?start=inv_9", 100.0, "paid"))
        leg = xr.norm_legacy({"id": 1, "status": "paid", "currency": "USDT", "amount": 100, "link": "L",
                              "payments": [{"paymentAmount": 99.5, "paid": "2026-12-06T03:00:00.000Z"}]})
        self.assertEqual((leg["id"], leg["amount"], leg["paid_ms"]), ("1", 99.5, 1796526000000))
        invs = [cur, leg, {"id": "2", "status": "active", "currency": "USDT"},
                {"id": "3", "status": "paid", "currency": "TONCOIN"}]
        self.assertEqual(list(xr.paid(invs)), ["inv_9", "1"])
        self.assertGreater(xr.paid_ms(cur), 0)                 # нет времени оплаты — сейчас

    def test_falls_back_to_legacy_and_remembers(self):
        calls = []

        async def http(self_, api, method, path, body=None, params=None):
            calls.append((api, path))
            if api == "current":
                raise xr.XRocketAuthError("401 Unauthorized", 401)
            return {"id": 5, "link": "https://t.me/xrocket?start=inv_5", "status": "active", "currency": "USDT"}

        async def go():
            xr._works.clear()
            with mock.patch.object(xr.XRocketPay, "_http", http):
                c = xr.XRocketPay("legacy-key")
                inv = await c.create_invoice(100, "d", "usdt:1", 7200)
                self.assertEqual((inv["id"], inv["link"]), ("5", "https://t.me/xrocket?start=inv_5"))
                await c.invoice("5")
            self.assertEqual(calls, [("current", "/invoices"), ("legacy", "/tg-invoices"), ("legacy", "/tg-invoices/5")])
        asyncio.run(go())

    def test_current_api_body_and_retry_on_400(self):
        bodies = []

        async def http(self_, api, method, path, body=None, params=None):
            bodies.append(dict(body))
            if len(bodies) == 1:
                raise xr.XRocketError("400 bad field", 400)
            return {"id": "inv_7", "priceAmount": "100.00", "priceCurrency": "USDT", "status": "active",
                    "links": {"telegramBotLink": "https://t.me/xRocket?start=inv_7"}}

        async def go():
            xr._works.clear()
            with mock.patch.object(xr.XRocketPay, "_http", http):
                inv = await xr.XRocketPay("k").create_invoice(100, "d", "usdt:1", 7200)
            self.assertEqual(inv["id"], "inv_7")
            self.assertEqual(bodies[0]["priceAmount"], "100.00")
            self.assertEqual(bodies[0]["expiresIn"], 7_200_000)
            self.assertTrue(bodies[0]["clientInvoiceId"].startswith("usdt-1-"))
            self.assertNotIn("expiresIn", bodies[1])
        asyncio.run(go())


class FlowTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=100.0, usdt_days=30, admin_ids={999},
                                  cryptobot_token="", xrocket_token="tok", usdt_plans="1:0")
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
                create = mock.AsyncMock(return_value={"id": "inv_77", "link": "https://t.me/xrocket?start=inv_77"})
                with mock.patch.object(xr.XRocketPay, "create_invoice", create):
                    await app.usdt_new_order(7, 7, "ru", None)
                    await app.usdt_new_order(7, 7, "ru", None)   # та же заявка — новый счёт не создаётся
                self.assertEqual(create.await_count, 1)
                self.assertEqual(create.await_args.args[0], 100.0)
                chat, text, kw = app.bot.sent[-1]
                self.assertIn("кнопку оплаты", text)
                self.assertNotIn(WALLET, text)                     # только xRocket: без адреса TRC20
                self.assertIn("100 USDT", text)
                kb = kw["reply_markup"].inline_keyboard
                self.assertEqual(kb[0][0].url, "https://t.me/xrocket?start=inv_77")
                self.assertEqual([r[0].callback_data.split(":")[1] for r in kb[1:]], ["chk", "cancel"])   # без бирж
                o = (await db.usdt_pending(7))[0]
                self.assertEqual(o["xr_invoice"], "inv_77")

                active = [{"id": "inv_77", "status": "active", "currency": "USDT", "amount": 100.0, "paid_ms": 0}]
                paid = [{"id": "inv_77", "status": "paid", "currency": "USDT", "amount": 100.0, "paid_ms": 0}]
                with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=[])):
                    with mock.patch.object(xr.XRocketPay, "invoices", mock.AsyncMock(return_value=active)):
                        self.assertEqual(await app.usdt_check(), 0)
                    with mock.patch.object(xr.XRocketPay, "invoices", mock.AsyncMock(return_value=paid)):
                        self.assertEqual(await app.usdt_check(), 1)
                        self.assertEqual(await app.usdt_check(), 0)
                o = await db.usdt_get(o["id"])
                self.assertEqual(o["status"], "paid")
                self.assertEqual(o["tx_id"], "xrocket:inv_77")
                self.assertEqual(await db.take_usdt_conn(7), 30)
                admin = [x[1] for x in app.bot.sent if x[0] == 999]
                self.assertEqual(len(admin), 1)
                self.assertIn("xRocket", admin[0])
                self.assertNotIn("tronscan", admin[0])
                await db.close()
        asyncio.run(go())

    def test_offer_without_trc20(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                await db.add_user(7, "trader", "Ali")
                await app.send_auto_invoice(7, "ru")
                chat, text, kw = app.bot.sent[-1]
                self.assertNotIn("TRC20", text)
                self.assertEqual(kw["reply_markup"].inline_keyboard[0][0].text, "💳 Оплатить")
                self.assertNotIn("TRC20", app.price_line("ru"))
                with mock.patch.object(botmod, "config", dataclasses.replace(botmod.config, xrocket_token="")):
                    await app.send_auto_invoice(7, "ru")
                    self.assertIn("TRC20", app.bot.sent[-1][1])          # без xRocket — как раньше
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
                self.assertEqual(len(kb), 3)                       # xRocket не создался — только CryptoBot
                self.assertNotIn(WALLET, text)
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
