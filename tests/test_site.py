import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from goldbot import site
from tests.test_channel import make_app
from tests.test_referrals import new_db, run
from tests.test_story import sig


def text_of(nodes) -> str:
    out = []
    for n in nodes:
        if isinstance(n, str):
            out.append(n)
        else:
            out.append(text_of(n.get("children", [])))
    return " ".join(out)


class ContentTests(unittest.TestCase):
    def test_content_has_stats_months_and_link(self):
        now = datetime(2026, 12, 6, tzinfo=timezone.utc)
        rows = [sig(1, "tp", 2, now), sig(2, "sl", 3, now), sig(3, "tp", 40, now), sig(4, "open", 1, now)]
        for lang in site.LANGS:
            nodes = site.content(rows, lang, "FOREXCFD_BOT", now)
            txt = text_of(nodes)
            self.assertIn("50%", txt)                 # 30 дней: 1 TP, 1 SL
            self.assertIn("67%", txt)                 # всё время: 2 TP, 1 SL
            self.assertIn("12.2026", txt)
            self.assertIn("10.2026", txt)
            self.assertIn("t.me/FOREXCFD_BOT?start=site", json.dumps(nodes))
            self.assertLess(len(json.dumps(nodes, ensure_ascii=False).encode()), 64_000)   # лимит Telegraph

    def test_empty(self):
        self.assertTrue(site.content([], "ru", "B"))


class UpdateTests(unittest.TestCase):
    def test_create_then_edit(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await new_db(d)
                app = make_app(db)
                app._bot_name = "FOREXCFD_BOT"
                await db.add_signal("combo", 1, 2600.0, 2590.0, 2630.0)
                calls = []

                async def fake(self, method, data):
                    calls.append(method)
                    if method == "createAccount":
                        return {"access_token": "T"}
                    path = method.split("/", 1)[1] if "/" in method else f"XAUUSD-{len(calls)}"
                    return {"path": path, "url": f"https://telegra.ph/{path}"}
                with mock.patch.object(site.Telegraph, "_call", fake):
                    urls = await app.site_update()
                    self.assertEqual(set(urls), {"ru", "en", "uz"})
                    self.assertEqual(calls.count("createAccount"), 1)
                    self.assertEqual(calls.count("createPage"), 3)
                    admin = [x for x in app.bot.sent if "telegra.ph" in x[1]]
                    self.assertEqual(len(admin), len(app.bot.sent) and len(admin))
                    calls.clear()
                    urls2 = await app.site_update()
                    self.assertEqual(urls2, urls)
                    self.assertEqual([c.split("/")[0] for c in calls], ["editPage"] * 3)
                await db.close()
        run(go())
