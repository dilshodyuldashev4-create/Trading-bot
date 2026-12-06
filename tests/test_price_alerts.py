import os
import tempfile
import unittest

import numpy as np
import pandas as pd
from aiohttp.test_utils import TestClient, TestServer

from goldbot import bot as botmod
from goldbot import price_alerts as pa
from goldbot import webapp as wa
from goldbot.config import config
from goldbot.db import DB
from goldbot.i18n import LANGS, TEXTS
from goldbot.webapp_texts import TEXTS as WTEXTS
from tests.test_webapp import TOKEN, FakeBot, sign


def m15(n=400, start=2600.0):
    idx = pd.date_range("2026-12-01", periods=n, freq="15min", tz="UTC")
    c = start + np.cumsum(np.sin(np.arange(n) / 7))
    return pd.DataFrame({"open": c - 0.5, "high": c + 1, "low": c - 1, "close": c, "volume": 1.0}, index=idx)


class Eng:
    def __init__(self, price=2650.0):
        self.last_price = price
        self.dfs = {"15min": m15()}

    async def fresh_price(self, max_age=3, timeout=20):
        return self.last_price


class PureTests(unittest.TestCase):
    def test_parse_target(self):
        self.assertEqual(pa.parse_target("4300", 4250), 4300.0)
        self.assertEqual(pa.parse_target("4 300,5", 4250), 4300.5)
        self.assertEqual(pa.parse_target("$4300.25", None), 4300.25)
        self.assertIsNone(pa.parse_target("43000", 4250))   # опечатка — слишком далеко
        self.assertIsNone(pa.parse_target("abc", 4250))
        self.assertIsNone(pa.parse_target("0", 4250))

    def test_due(self):
        up = {"price": 4300.0, "above": 1}
        down = {"price": 4200.0, "above": 0}
        self.assertEqual(pa.due([up, down], 4250), [])
        self.assertEqual(pa.due([up, down], 4300.1), [up])
        self.assertEqual(pa.due([up, down], 4199), [down])
        self.assertEqual(pa.due([up], None), [])

    def test_texts_all_langs(self):
        keys = {"btn_alert", "alert_ask", "alert_set_up", "alert_set_down", "alert_hit", "alert_bad", "alert_max"}
        for lang in LANGS:
            self.assertTrue(keys <= set(TEXTS[lang]), lang)
        wkeys = {k for k in WTEXTS["ru"] if k.startswith(("alert", "chart_"))}
        for lang in WTEXTS:
            self.assertTrue(wkeys <= set(WTEXTS[lang]), lang)

    def test_candles_payload(self):
        df = m15(8)
        bars = wa.candles_payload(df, "15min")
        self.assertEqual(len(bars), 8)
        self.assertEqual(bars[0][0], int(df.index[0].timestamp()))
        h = wa.candles_payload(df, "1h")
        self.assertEqual(len(h), 2)
        self.assertEqual(h[0][2], round(float(df.high.iloc[:4].max()), 2))
        self.assertEqual(wa.candles_payload(None), [])


class AppTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._token = config.bot_token
        object.__setattr__(config, "bot_token", TOKEN)
        self.dir = tempfile.TemporaryDirectory()
        self.db = DB(os.path.join(self.dir.name, "t.db"))
        await self.db.connect()
        app = botmod.App.__new__(botmod.App)
        app.db, app.bot, app.engine, app.autotrader = self.db, FakeBot(), Eng(), None
        app.stars_cap = config.stars_invoice_max
        app._tasks = set()
        self.app = app
        await self.db.add_user(7, "u", "Dilshod")
        await self.db.set_lang(7, "ru")

    async def asyncTearDown(self):
        await self.db.close()
        self.dir.cleanup()
        object.__setattr__(config, "bot_token", self._token)

    async def test_set_and_fire(self):
        ok, text = await self.app.set_alert(7, "ru", "2700")
        self.assertTrue(ok)
        self.assertIn("вырастет", text)
        ok, _ = await self.app.set_alert(7, "ru", "2600")
        self.assertTrue(ok)
        mine = await self.db.price_alerts(7)
        self.assertEqual([(a["price"], a["above"]) for a in mine], [(2600.0, 0), (2700.0, 1)])
        self.assertEqual(await self.app.price_alert_tick(), 0)
        self.app.engine.last_price = 2701.2
        self.assertEqual(await self.app.price_alert_tick(), 1)
        self.assertIn("2700.00", self.app.bot.sent[-1][1])
        self.assertEqual([a["price"] for a in await self.db.price_alerts(7)], [2600.0])
        self.assertEqual(await self.app.price_alert_tick(), 0)   # сработавшее не повторяется

    async def test_limits(self):
        ok, text = await self.app.set_alert(7, "ru", "9999")
        self.assertFalse(ok)
        for p in range(pa.MAX_ALERTS):
            self.assertTrue((await self.app.set_alert(7, "ru", str(2660 + p)))[0])
        ok, text = await self.app.set_alert(7, "ru", "2700")
        self.assertFalse(ok)
        self.assertIn(str(pa.MAX_ALERTS), text)

    async def test_delete_only_own(self):
        aid = await self.db.add_price_alert(7, 2700, True)
        self.assertFalse(await self.db.del_price_alert(aid, 8))
        self.assertTrue(await self.db.del_price_alert(aid, 7))

    async def test_webapp_api(self):
        web = wa.WebApp(self.app)
        client = TestClient(TestServer(web.make_app()))
        await client.start_server()
        hdr = {"X-Init-Data": sign({"id": 7, "first_name": "Dilshod"})}
        try:
            r = await client.post("/api/candles", json={"tf": "1h"}, headers=hdr)
            j = await r.json()
            self.assertEqual(j["tf"], "1h")
            self.assertEqual(len(j["bars"]), 100)
            r = await client.post("/api/alert", json={"price": "2700"}, headers=hdr)
            j = await r.json()
            self.assertEqual(r.status, 200)
            self.assertEqual(j["alerts"][0]["price"], 2700.0)
            self.assertTrue(j["alerts"][0]["above"])
            r = await client.post("/api/alert", json={"price": "99999"}, headers=hdr)
            self.assertEqual(r.status, 400)
            self.assertTrue((await r.json())["text"])
            r = await client.post("/api/alert", json={"del": j["alerts"][0]["id"]}, headers=hdr)
            self.assertEqual((await r.json())["alerts"], [])
            r = await client.post("/api/market", json={}, headers=hdr)
            self.assertIn("alerts", await r.json())
            r = await client.get("/static/vendor/lightweight-charts.js")
            self.assertEqual(r.status, 200)
        finally:
            await client.close()
