import asyncio
import dataclasses
import os
import tempfile
import time
import unittest
from unittest import mock

import pandas as pd

from goldbot import bot as botmod
from goldbot import health
from goldbot.config import config
from goldbot.db import DB
from tests.test_channel import make_app


class WatchdogTests(unittest.TestCase):
    def test_ping_url(self):
        self.assertEqual(health.ping_url("https://hc-ping.com/abc/", True), "https://hc-ping.com/abc")
        self.assertEqual(health.ping_url("https://hc-ping.com/abc", False), "https://hc-ping.com/abc/fail")

    def test_state_and_first_ping_tells_admin(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app.alerts = None
                app.engine.last_ok, app.engine.stage, app.engine.stage_since = time.monotonic(), "", time.monotonic()
                app.engine.last_error = ""
                cfg = dataclasses.replace(config, healthcheck_url="https://hc-ping.com/x", admin_ids={999},
                                          admin_alerts=True, alert_stall_min=5, check_interval=60)
                with mock.patch.object(botmod, "config", cfg), \
                        mock.patch.object(botmod, "market_open", lambda ts: True):
                    self.assertEqual(app.watchdog_state(), (True, ""))
                    app.engine.last_ok = time.monotonic() - 3600
                    ok, why = app.watchdog_state()
                    self.assertFalse(ok)
                    self.assertIn("60 min", why)
                    ping = mock.AsyncMock(return_value=True)
                    with mock.patch.object(health, "ping", ping):
                        await app.watchdog_ping()
                        await app.watchdog_ping()
                    self.assertEqual(ping.await_args.args[:2], ("https://hc-ping.com/x", False))
                    self.assertEqual(len([x for x in app.bot.sent if x[0] == 999]), 1)   # «сторож подключён» — один раз
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
