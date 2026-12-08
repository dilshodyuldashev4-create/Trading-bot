import asyncio
import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from goldbot import bot as botmod
from goldbot import usdt
from goldbot import xrocket as xr
from goldbot.config import config
from goldbot.db import DB
from tests.test_channel import make_app
from tests.test_usdt import WALLET


class ParseTests(unittest.TestCase):
    def test_parse_plans(self):
        self.assertEqual(usdt.parse_plans("1:0,3:10,6:15,12:20"), [(1, 0.0), (3, 10.0), (6, 15.0), (12, 20.0)])
        self.assertEqual(usdt.parse_plans("3:10, x, 3:50, 12:200"), [(1, 0.0), (3, 10.0), (12, 90.0)])
        self.assertEqual(usdt.parse_plans(""), [(1, 0.0)])
        self.assertEqual(usdt.plan_price(100, 12, 20), 960.0)
        self.assertEqual(usdt.plan_price(100, 3, 10), 270.0)


class PlanFlowTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=100.0, usdt_days=30, admin_ids={999},
                                  cryptobot_token="", xrocket_token="tok", usdt_plans="1:0,3:10,12:20",
                                  ref_discount_pct=0)
        self.p = mock.patch.object(botmod, "config", cfg)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_offer_lists_plans(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                await db.add_user(7, "trader", "Ali")
                await app.send_auto_invoice(7, "ru")
                _, text, kw = app.bot.sent[-1]
                self.assertIn("270 USDT", text)
                self.assertIn("960 USDT", text)
                kb = kw["reply_markup"].inline_keyboard
                self.assertEqual([r[0].callback_data for r in kb], ["usdt:new:1", "usdt:new:3", "usdt:new:12"])
                with mock.patch.object(botmod, "config", dataclasses.replace(botmod.config, usdt_plans="1:0")):
                    await app.send_auto_invoice(7, "ru")
                    kb = app.bot.sent[-1][2]["reply_markup"].inline_keyboard
                    self.assertEqual([r[0].callback_data for r in kb], ["usdt:new"])   # один тариф — как раньше
                await db.close()
        asyncio.run(go())

    def test_three_months_order_and_payment(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app._connecting = set()
                app.fmt_dt = lambda dt: "DT"
                await db.add_user(7, "trader", "Ali")
                await db.set_lang(7, "ru")
                create = mock.AsyncMock(side_effect=[{"id": "inv_3", "link": "https://t.me/xrocket?start=inv_3"},
                                                     {"id": "inv_1", "link": "https://t.me/xrocket?start=inv_1"}])
                with mock.patch.object(xr.XRocketPay, "create_invoice", create):
                    await app.usdt_new_order(7, 7, "ru", None, 3)
                    await app.usdt_new_order(7, 7, "ru", None, 3)     # та же заявка
                    await app.usdt_new_order(7, 7, "ru", None, 99)    # неизвестный срок — 1 месяц
                self.assertEqual(create.await_count, 2)
                self.assertEqual(create.await_args_list[0].args[0], 270.0)
                self.assertEqual(create.await_args_list[1].args[0], 100.0)
                o3 = next(o for o in await db.usdt_pending(7) if o["days"] == 90)
                self.assertIn("270 USDT", app.bot.sent[0][1])
                paid = [{"id": "inv_3", "status": "paid", "currency": "USDT", "amount": 270.0, "paid_ms": 0}]
                with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=[])), \
                        mock.patch.object(xr.XRocketPay, "invoices", mock.AsyncMock(return_value=paid)):
                    self.assertEqual(await app.usdt_check(), 1)
                self.assertEqual((await db.usdt_get(o3["id"]))["status"], "paid")
                self.assertEqual(await db.take_usdt_conn(7), 90)     # подключение на 90 дней
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
