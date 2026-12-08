import asyncio
import dataclasses
import os
import tempfile
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest import mock

from goldbot import bot as botmod
from goldbot.autotrade import MetaApiError
from goldbot.config import config
from goldbot.db import DB, now
from tests.test_channel import make_app


class FakeApi:
    def __init__(self):
        self.meta = {"state": "DEPLOYED", "connectionStatus": "CONNECTED"}
        self.info = {"balance": 1000, "equity": 1000, "freeMargin": 1000, "currency": "USD", "tradeAllowed": True}
        self.gone = False

    async def get_account(self, mid, timeout=90):
        if self.gone:
            raise MetaApiError("not found", "NotFoundError", 404)
        return dict(self.meta)

    async def account_info(self, mid, region, timeout=90):
        return dict(self.info)


class WatchTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, admin_ids={999}, admin_alerts=True, autotrade_pause_dd=15)
        self.p = mock.patch.object(botmod, "config", cfg)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    async def _app(self, d):
        db = DB(os.path.join(d, "t.db"))
        await db.connect()
        app = make_app(db)
        app._connecting = set()
        self.api = FakeApi()
        app.autotrader = SimpleNamespace(api=self.api, free_ids=frozenset(),
                                         price_only=lambda acc: bool(acc.get("read_only")))
        await db.add_user(7, None, "Ali")
        await db.set_lang(7, "ru")
        aid = await db.save_trade_account(7, "m1", "london", "mt5", "Srv", "111", "XAUUSD", "B", "USD", False,
                                          paid_until=now() + timedelta(days=10))
        return db, app, aid

    def test_problem_told_once_after_two_checks_and_fixed(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app, aid = await self._app(d)
                self.assertEqual(await app.account_watch(), 0)
                self.api.meta["connectionStatus"] = "DISCONNECTED_FROM_BROKER"
                self.assertEqual(await app.account_watch(), 0)      # первая проверка — ждём
                self.assertEqual(await app.account_watch(), 1)      # вторая подряд — сообщаем
                self.assertEqual(await app.account_watch(), 0)      # и больше не повторяем
                user = [x[1] for x in app.bot.sent if x[0] == 7]
                admin = [x[1] for x in app.bot.sent if x[0] == 999]
                self.assertIn("сменился пароль", user[-1])
                self.assertIn("111", admin[-1])
                self.api.meta["connectionStatus"] = "CONNECTED"
                self.assertEqual(await app.account_watch(), 1)      # снова в порядке
                self.assertIn("снова всё в порядке", app.bot.sent[-1][1])
                self.api.gone = True
                await app.account_watch()
                await app.account_watch()
                self.assertIn("удалено", app.bot.sent[-2][1] + app.bot.sent[-1][1])
                await db.close()
        asyncio.run(go())

    def test_margin_and_trade_off(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app, aid = await self._app(d)
                acc = await db.get_account(aid)
                self.api.info["freeMargin"] = 50
                self.assertEqual((await app.account_problem(acc))[0], "margin")
                self.api.info["tradeAllowed"] = False
                self.assertEqual((await app.account_problem(acc))[0], "trade_off")
                await db.close()
        asyncio.run(go())

    def test_drawdown_pause_and_resume(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app, aid = await self._app(d)
                await app.account_watch()                           # максимум 1000
                self.api.info["equity"] = 900
                await app.account_watch()
                self.assertEqual((await db.get_account(aid))["enabled"], 1)   # −10 % — ещё торгуем
                self.api.info["equity"] = 840
                self.assertEqual(await app.account_watch(), 1)
                self.assertEqual((await db.get_account(aid))["enabled"], 0)   # −16 % — пауза
                chat, text, kw = app.bot.sent[-2]
                self.assertEqual(chat, 7)
                self.assertIn("16.0 %", text)
                self.assertEqual(kw["reply_markup"].inline_keyboard[0][0].callback_data, f"acw:go:{aid}")
                await app.account_watch()                           # на паузе — не проверяем
                self.assertTrue(await app.dd_resume(7, aid))
                self.assertFalse(await app.dd_resume(8, aid))       # чужой счёт
                self.assertEqual(await app.account_watch(), 0)      # максимум теперь 840
                self.assertEqual(await db.get_kv(f"acw_peak:{aid}"), "840.00")
                self.api.info["equity"] = 800
                self.assertEqual(await app.account_watch(), 0)      # −4.8 % от нового максимума
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
