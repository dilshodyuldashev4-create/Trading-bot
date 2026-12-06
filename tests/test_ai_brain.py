import asyncio
import os
import tempfile
import unittest

import pandas as pd

from goldbot import ai_brain
from goldbot.db import DB
from goldbot.engine import SignalEngine
from goldbot.market import Replay
from goldbot.results import signal_r
from tests.test_bot_core import m5_frame


class FakeBrain:
    model = "fake-model"

    def __init__(self):
        self.contexts = []

    async def review(self, ctx):
        self.contexts.append(ctx)
        n = len(self.contexts)
        return {"decision": "skip" if n % 2 == 0 else "take", "confidence": 70, "reason": f"причина <{n}>",
                "trend": "вверх", "levels": "чисто", "news": "нет", "risk": "откат",
                "tokens_in": 1000, "tokens_out": 200}


class AIBrainTests(unittest.TestCase):
    def test_shadow_reviews_are_saved_and_trading_unchanged(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []

                async def on_signal(s):
                    sent.append(s)

                async def on_close(*a):
                    pass

                df = m5_frame()
                prov = Replay(df, start=300)
                eng = SignalEngine(db, prov, "combo", 30, 60, "Asia/Tashkent", on_signal, on_close)
                brain = FakeBrain()
                eng.ai_brain = brain
                while prov.pos < len(df):
                    prov.step()
                    t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                    await eng.tick(now=t)
                    if eng._bg_tasks:
                        await asyncio.gather(*list(eng._bg_tasks))
                self.assertTrue(sent)
                rows = await db.ai_review_rows()
                # каждый сигнал оценён, и ни один сигнал не пропал из-за ИИ
                self.assertEqual(len(rows), len(sent))
                self.assertIn("Сигнал:", brain.contexts[0])
                self.assertIn("Свечи H4", brain.contexts[0])
                self.assertEqual({r["decision"] for r in rows} <= {"take", "skip"}, True)
                text = ai_brain.report(rows, signal_r)
                self.assertIn("ИИ взял бы", text)
                self.assertIn("&lt;", text)   # причина экранирована для HTML
                await db.close()
        asyncio.run(go())

    def test_report_math(self):
        def row(i, decision, status, d=1):
            return {"id": i, "decision": decision, "confidence": 60, "reason": "r", "strategy": "x",
                    "direction": d, "entry": 100.0, "sl": 99.0, "tp": 103.0, "status": status,
                    "part": 0, "part_at": None, "tp1": None, "exit_price": None}
        rows = [row(i, "take", "tp") for i in range(20)] + [row(100 + i, "skip", "sl") for i in range(12)]
        text = ai_brain.report(rows, signal_r)
        self.assertIn("ИИ взял бы: 20 сделок, в плюсе 100%, итог <b>+60.0R</b>", text)
        self.assertIn("ИИ пропустил бы: 12 сделок, в плюсе 0%, итог <b>-12.0R</b>", text)
        self.assertIn("Фильтр помог бы", text)
        rows = [row(i, "take", "sl") for i in range(20)] + [row(100 + i, "skip", "tp") for i in range(12)]
        self.assertIn("Фильтр не помог бы", ai_brain.report(rows, signal_r))
        self.assertIn("Оценок пока нет", ai_brain.report([], signal_r))
        self.assertIn("Пока рано", ai_brain.report(rows[:5], signal_r))

    def test_no_key_no_call(self):
        old = {k: os.environ.pop(k, None) for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
        try:
            self.assertIsNone(asyncio.run(ai_brain.AIBrain("m").review("ctx")))
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
