import unittest
from datetime import datetime, timedelta, timezone

from aiohttp.test_utils import TestClient, TestServer

from goldbot import story
from goldbot import webapp as wa
from tests.test_price_alerts import AppTests


def sig(i, status, days_ago, now):
    ts = (now - timedelta(days=days_ago)).isoformat()
    return {"id": i, "direction": 1, "entry": 2600.0, "sl": 2590.0, "tp": 2630.0, "status": status,
            "created_at": ts, "closed_at": ts, "exit_price": None}


class StoryTests(unittest.TestCase):
    def test_summary_last_30_days(self):
        now = datetime.now(timezone.utc)
        rows = [sig(1, "tp", 2, now), sig(2, "sl", 3, now), sig(3, "tp", 40, now), sig(4, "open", 1, now)]
        s = story.summary(rows, now=now)
        self.assertEqual(s["n"], 2)
        self.assertEqual(s["wr"], 50)
        self.assertEqual(len(s["pts"]), 3)

    def test_render_png_all_langs(self):
        now = datetime.now(timezone.utc)
        rows = [sig(i, "tp" if i % 3 else "sl", i, now) for i in range(1, 20)]
        for lang in ("ru", "en", "uz", "kk", "ar"):
            png = story.render(rows, lang, "FOREXCFD_BOT")
            self.assertTrue(png.startswith(b"\x89PNG"), lang)
        self.assertTrue(story.render([], "ru").startswith(b"\x89PNG"))


class StoryApiTests(AppTests):
    async def test_story_endpoint_public(self):
        client = TestClient(TestServer(wa.WebApp(self.app).make_app()))
        await client.start_server()
        try:
            r = await client.get("/story/ru.png")
            self.assertEqual(r.status, 200)
            self.assertEqual(r.headers["Content-Type"], "image/png")
            self.assertTrue((await r.read()).startswith(b"\x89PNG"))
            self.assertEqual((await client.get("/story/../x.png")).status, 404)
        finally:
            await client.close()
