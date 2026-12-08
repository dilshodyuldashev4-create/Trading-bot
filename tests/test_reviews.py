import asyncio
import dataclasses
import os
import tempfile
import unittest
from datetime import timedelta
from unittest import mock

import pandas as pd

from goldbot import bot as botmod
from goldbot import site
from goldbot.config import config
from goldbot.db import DB, now
from tests.test_channel import make_app


class ReviewTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, admin_ids={999}, admin_alerts=True, review_time="19:00", review_batch=10,
                                  review_min_days=7, review_every_days=60, display_tz="UTC")
        self.p = mock.patch.object(botmod, "config", cfg)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_ask_only_after_good_week_and_once(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                for uid in (1, 2):
                    await db.add_user(uid, None, f"U{uid}")
                old = (now() - timedelta(days=30)).isoformat()
                await db.conn.execute("UPDATE users SET joined_at=? WHERE id=1", (old,))
                await db.conn.commit()
                t = pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(hours=20)
                sid = await db.add_signal("combo", 1, 2900, 2890, 2920)
                await db.close_signal(sid, "sl")
                self.assertEqual(await app.review_ask(t), 0)                       # неделя в минусе — не просим
                sid = await db.add_signal("combo", 1, 2900, 2890, 2950)
                await db.close_signal(sid, "tp")
                self.assertEqual(await app.review_ask(t + pd.Timedelta(days=1)), 1)  # только U1 (U2 новенький)
                self.assertEqual(app.bot.sent[-1][0], 1)
                self.assertEqual(await app.review_ask(t + pd.Timedelta(days=2)), 0)  # 60 дней не спрашиваем снова
                self.assertEqual(await app.review_ask(t - pd.Timedelta(hours=5)), 0)  # до REVIEW_TIME — нет
                await db.close()
        asyncio.run(go())

    def test_review_flow_publish_and_site(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                await db.add_user(1, "ali", "Ali")
                await db.set_lang(1, "ru")
                rid = await db.add_review(1, 5)
                await app.review_done(1, rid, "Отличные сигналы")
                admin = [x for x in app.bot.sent if x[0] == 999][-1]
                self.assertIn("Отличные сигналы", admin[1])
                self.assertEqual(admin[2]["reply_markup"].inline_keyboard[0][0].callback_data, f"rv:pub:{rid}")
                self.assertIn("пока нет", await app.reviews_text("ru"))
                self.assertIn("опубликован", await app.review_decide(rid, True))
                self.assertIn("уже обработан", await app.review_decide(rid, False))
                txt = await app.reviews_text("ru")
                self.assertIn("⭐⭐⭐⭐⭐ «Отличные сигналы»", txt)
                self.assertIn("Ali", txt)
                low = await db.add_review(1, 2)
                await app.review_done(1, low, "Мало сигналов")
                self.assertEqual((await db.get_review(low))["status"], "private")   # 1–3 ⭐ — только админу
                self.assertEqual(len(await db.published_reviews()), 1)
                nodes = site.content([], "ru", "bot", reviews=await db.published_reviews())
                self.assertIn("Отзывы подписчиков", str(nodes))
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
