import dataclasses
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

from goldbot import bot as botmod
from goldbot.config import config
from tests.test_channel import make_app
from tests.test_referrals import new_db, run


async def friend(db, uid, ref, joined):
    await db.add_user(uid, None, f"U{uid}")
    await db.set_referrer(uid, ref)
    await db.set_lang(uid, "ru")
    await db.conn.execute("UPDATE users SET joined_at=? WHERE id=?", (joined, uid))
    await db.conn.commit()


class ContestTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, contest_prizes=(30, 15), contest_min=2, admin_ids={999},
                                  ref_friends=0, ref_days=0)
        self.p = mock.patch.object(botmod, "config", cfg)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_month_bounds(self):
        s, e = botmod.App.month_bounds(datetime(2026, 1, 15, tzinfo=timezone.utc), back=1)
        self.assertEqual((s.isoformat()[:10], e.isoformat()[:10]), ("2025-12-01", "2026-01-01"))
        s, e = botmod.App.month_bounds(datetime(2026, 12, 6, tzinfo=timezone.utc))
        self.assertEqual((s.isoformat()[:10], e.isoformat()[:10]), ("2026-12-01", "2027-01-01"))

    def test_leaderboard_and_award(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await new_db(d)
                app = make_app(db)
                app.fmt_dt = lambda dt: "01.01.2027 05:00"
                for uid, name in ((1, "Ali"), (2, "Vali"), (3, "Sami")):
                    await db.add_user(uid, None, name)
                    await db.set_lang(uid, "ru")
                nov, dec = "2026-11-20T10:00:00+00:00", "2026-12-03T10:00:00+00:00"
                for i in range(3):
                    await friend(db, 100 + i, 1, dec)        # Ali — 3 друга в декабре
                await friend(db, 200, 2, dec)                 # Vali — 1 в декабре
                await friend(db, 201, 2, nov)                 # и 1 в ноябре (не считается)
                now = datetime(2026, 12, 6, tzinfo=timezone.utc)
                text = await app.contest_text(2, "ru", now)
                self.assertIn("Ali — 3", text)
                self.assertIn("Vali — 1", text)
                self.assertIn("<b>2</b> место", text)
                self.assertIn("🥇 30", text)

                jan = datetime(2027, 1, 1, 1, tzinfo=timezone.utc)
                self.assertEqual(await app.contest_award(datetime(2026, 12, 6, tzinfo=timezone.utc)), 0)  # первый запуск
                self.assertEqual(await app.contest_award(jan), 1)     # Vali меньше 2 друзей — без приза
                self.assertEqual(await app.contest_award(jan), 0)     # один раз
                self.assertEqual(await db.bonus_days(1), 30)
                self.assertEqual(await db.bonus_days(2), 0)
                self.assertTrue(any("1 место" in x[1] for x in app.bot.sent if x[0] == 1))
                self.assertTrue(any("Конкурс" in x[1] for x in app.bot.sent if x[0] == 999))
                await db.close()
        run(go())

    def test_off(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await new_db(d)
                app = make_app(db)
                with mock.patch.object(botmod, "config", dataclasses.replace(config, contest_prizes=())):
                    self.assertEqual(await app.contest_text(1, "ru"), "")
                    self.assertEqual(await app.contest_award(), 0)
                await db.close()
        run(go())
