import asyncio
import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from goldbot import bot as botmod
from goldbot import xrocket as xr
from goldbot.config import config
from goldbot.db import DB
from tests.test_channel import make_app


class PartnerTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, admin_ids={999}, ref_commission_pct=20, ref_payout_min=10,
                                  xrocket_token="tok", ref_paid_days=0)
        self.p = mock.patch.object(botmod, "config", cfg)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_commission_and_payout(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                for uid in (1, 2):
                    await db.add_user(uid, None, f"U{uid}")
                    await db.set_lang(uid, "ru")
                await db.set_referrer(2, 1)
                self.assertEqual(await app.ref_commission(2, 27000, "tx1"), 5400)   # 20 % от 270 USDT
                self.assertEqual(await app.ref_commission(2, 27000, "tx1"), 0)      # та же оплата — один раз
                self.assertEqual(await app.ref_commission(1, 10000, "tx2"), 0)      # без пригласившего
                self.assertEqual(await db.ref_balance(1), 5400)
                chat, text, kw = app.bot.sent[-1]
                self.assertEqual(chat, 1)
                self.assertIn("+54 USDT", text)
                self.assertEqual(kw["reply_markup"].inline_keyboard[0][0].callback_data, "refm:req")

                self.assertIn("54 USDT", await app.refm_request(1, "ru"))
                self.assertIn("ещё в работе", await app.refm_request(1, "ru"))
                self.assertEqual(await db.ref_balance(1), 0)
                admin = [x for x in app.bot.sent if x[0] == 999][-1]
                pid = int(admin[2]["reply_markup"].inline_keyboard[0][0].callback_data.split(":")[2])
                pay = mock.AsyncMock(side_effect=[xr.XRocketError("no balance"), {"payoutId": 77, "status": "finished"}])
                with mock.patch.object(xr.XRocketPay, "payout", pay):
                    self.assertIn("не выплатил", await app.refm_finish(pid, "send"))
                    self.assertTrue((await app.refm_finish(pid, "send")).startswith("✅"))
                self.assertEqual(pay.await_args.args[:2], (1, 54.0))
                self.assertEqual((await db.get_ref_payout(pid))["status"], "paid")
                self.assertIn("уже закрыта", await app.refm_finish(pid, "no"))
                self.assertEqual(await db.ref_earned(1), (5400, 5400))

                await app.ref_commission(2, 10000, "tx3")      # 20 USDT → отклонённая заявка возвращает баланс
                await app.refm_request(1, "ru")
                pid2 = (await db.ref_payouts("pending"))[0]["id"]
                self.assertTrue((await app.refm_finish(pid2, "no")).startswith("❌"))
                self.assertEqual(await db.ref_balance(1), 2000)
                await db.close()
        asyncio.run(go())

    def test_payout_request_below_minimum(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                await db.add_user(1, None, "A")
                self.assertIn("от 10 USDT", await app.refm_request(1, "ru"))
                self.assertIsNone(app.refm_kb("ru", 500))
                await db.close()
        asyncio.run(go())


class PayoutApiTests(unittest.TestCase):
    def test_current_body(self):
        bodies = []

        async def http(self_, api, method, path, body=None, params=None):
            bodies.append((path, body))
            return {"payoutId": 1, "status": "pending"}

        async def go():
            xr._works.clear()
            with mock.patch.object(xr.XRocketPay, "_http", http):
                await xr.XRocketPay("k").payout(5, 12.5, "refpay-1", "d")
            path, body = bodies[0]
            self.assertEqual(path, "/payouts")
            self.assertEqual((body["target"], body["targetType"], body["asset"], body["amount"]),
                             ("5", "telegram_user_id", "USDT", "12.50"))
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
