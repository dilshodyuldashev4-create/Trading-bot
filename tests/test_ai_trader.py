import asyncio
import os
import tempfile
import unittest

import pandas as pd

from goldbot import ai_trader
from goldbot.ai_trader import AITrader, bot_stats_text, check_trade, hit, report, rules_text, trade_r
from goldbot.db import DB
from goldbot.live_strategy import STRATEGIES
from goldbot.results import signal_r

NOW = pd.Timestamp("2026-12-29 14:00", tz="UTC")   # вторник, рынок открыт


class FakeProvider:
    async def candles(self, tf, n):
        idx = pd.date_range(end=NOW.tz_convert(None) - pd.Timedelta(days=1), periods=n, freq="1h")
        return pd.DataFrame({"open": 4300.0, "high": 4305.0, "low": 4295.0, "close": 4300.0, "volume": 100},
                            index=idx)


class FakeEngine:
    def __init__(self):
        self.price = 4300.0
        self.dfs = {}
        self.provider = FakeProvider()
        self.news_bias = None
        self.strategies = [STRATEGIES["asia"], STRATEGIES["pdl"]]
        self.news_pause_min, self.max_sl_streak, self.news_block = 30, 3, True

    async def fresh_price(self, max_age=3, timeout=20):
        return self.price

    async def daily_trend(self, now):
        return 1


def run(coro):
    return asyncio.run(coro)


class CheckTests(unittest.TestCase):
    def test_check_trade(self):
        self.assertEqual(check_trade("buy", 4300, 4290, 4320), (1, ""))
        self.assertEqual(check_trade("sell", 4300, 4310, 4280), (-1, ""))
        self.assertEqual(check_trade("wait", 4300, 0, 0)[0], 0)
        self.assertEqual(check_trade("buy", 4300, 4310, 4320)[0], 0)    # стоп выше цены у покупки
        self.assertEqual(check_trade("buy", 4300, 4299, 4320)[0], 0)    # стоп 10 пипсов — слишком близко
        self.assertEqual(check_trade("buy", 4300, 4290, 4305)[0], 0)    # тейк 0.5R
        self.assertEqual(check_trade("buy", 4300, 4290, 4400)[0], 0)    # тейк 10R

    def test_hit_and_r(self):
        t = {"direction": 1, "entry": 4300.0, "sl": 4290.0, "tp": 4320.0, "created_at": "2026-12-29T14:00:00+00:00"}
        self.assertIsNone(hit(t, 4305, None))
        self.assertEqual(hit(t, 4321, None), ("tp", 4320.0))
        self.assertEqual(hit(t, 4289, None), ("sl", 4290.0))
        bars = pd.DataFrame({"high": [4322.0], "low": [4301.0]}, index=[pd.Timestamp("2026-12-29 14:05")])
        self.assertEqual(hit(t, 4310, bars), ("tp", 4320.0))   # тейк задет тенью между опросами
        self.assertEqual(trade_r(t, 4320), 2.0)
        self.assertEqual(trade_r(t, 4295), -0.5)


class LoopTests(unittest.TestCase):
    def test_virtual_trade_open_close_and_no_real_signals(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                eng, msgs, ctxs = FakeEngine(), [], []

                async def notify(text):
                    msgs.append(text)

                async def ask(ctx):
                    ctxs.append(ctx)
                    return {"action": "buy", "sl": 4290.0, "tp": 4320.0, "confidence": 70, "reason": "отбой <от> уровня",
                            "trend": "вверх", "levels": "4290", "news": "тихо", "idea": "Добавить фильтр по сессии Лондона",
                            "tokens_in": 8000, "tokens_out": 800}

                tr = AITrader(eng, db, "claude-opus-5-5", notify)
                tr.ask = ask
                await tr.step(NOW)
                self.assertEqual(len(ctxs), 1)
                self.assertIn("Правила основного бота", ctxs[0])
                self.assertIn("Текущая цена XAUUSD: 4300.00", ctxs[0])
                trades = await db.open_ai_trades()
                self.assertEqual(len(trades), 1)
                self.assertIn("начал работу", msgs[0])
                self.assertIn("ИИ-сделка #1", msgs[1])
                self.assertIn("&lt;от&gt;", msgs[1])
                # пока сделка открыта — Claude не спрашиваем
                await tr.step(NOW + pd.Timedelta(hours=2))
                self.assertEqual(len(ctxs), 1)
                eng.price = 4321.0
                await tr.step(NOW + pd.Timedelta(hours=3))
                rows = await db.ai_trade_rows()
                self.assertEqual(rows[0]["status"], "tp")
                self.assertEqual(rows[0]["r"], 2.0)
                self.assertIn("+2.0R", msgs[-1])
                # основной бот и подписчики не затронуты
                self.assertEqual(await db.last_signals(), [])
                text = report(rows, await db.ai_call_stats(), "claude-opus-5-5", True,
                              await ai_trader.load_ideas(db))
                self.assertIn("+2.0R", text)
                self.assertIn("фильтр по сессии", text)
                self.assertIn("~$0.05", text)
                # испытательный срок: через 30 дней — один итог
                self.assertFalse(await tr.trial_check(NOW + pd.Timedelta(days=29)))
                self.assertTrue(await tr.trial_check(NOW + pd.Timedelta(days=30, hours=1)))
                self.assertIn("Испытательный срок ИИ-трейдера закончен", msgs[-1])
                self.assertIn("1 сделок, в плюсе 100%, итог <b>+2.0R</b>", msgs[-1])
                self.assertIn("судить рано", msgs[-1])
                self.assertFalse(await tr.trial_check(NOW + pd.Timedelta(days=31)))
                # выключен — не спрашиваем
                await db.set_kv("ai_trader_off", "1")
                await db.set_kv("ai_trader_last", "0")
                await tr.step(NOW + pd.Timedelta(hours=5))
                self.assertEqual(len(ctxs), 1)
                await db.close()
        run(go())

    def test_wait_and_rejected_do_not_open(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                answers = [{"action": "wait", "sl": 0, "tp": 0, "confidence": 0, "reason": "нет картины", "idea": ""},
                           {"action": "sell", "sl": 4290.0, "tp": 4280.0, "confidence": 60, "reason": "x",
                            "idea": ""}]

                async def ask(ctx):
                    return answers.pop(0)

                async def notify(text):
                    self.assertIn("начал работу", text)   # кроме старта испытательного срока — ни одной сделки

                tr = AITrader(FakeEngine(), db, "m", notify)
                tr.ask = ask
                await tr.step(NOW)
                await db.set_kv("ai_trader_last", "0")
                await tr.step(NOW + pd.Timedelta(hours=1))
                self.assertEqual(await db.ai_trade_rows(), [])
                self.assertEqual((await db.ai_call_stats())["calls"], 2)
                # рынок закрыт — ничего
                await db.set_kv("ai_trader_last", "0")
                await tr.step(pd.Timestamp("2026-12-26 14:00", tz="UTC"))
                self.assertEqual((await db.ai_call_stats())["calls"], 2)
                await db.close()
        run(go())


class TextTests(unittest.TestCase):
    def test_drawdown(self):
        self.assertEqual(ai_trader.max_drawdown([2, -1, -1, 3, -2]), 2)
        self.assertEqual(ai_trader.max_drawdown([1, 1]), 0)

    def test_rules_and_stats(self):
        txt = rules_text(FakeEngine())
        self.assertIn("asia", txt)
        self.assertIn("за 30 мин до важной новости", txt)
        self.assertIn("после 3 стопов", txt)
        rows = [{"id": 1, "strategy": "asia", "direction": 1, "entry": 4300.0, "sl": 4290.0, "tp": 4320.0,
                 "status": "tp", "created_at": "2026-12-20T10:00:00+00:00"},
                {"id": 2, "strategy": "pdl", "direction": -1, "entry": 4300.0, "sl": 4310.0, "tp": 4280.0,
                 "status": "sl", "created_at": "2026-12-21T10:00:00+00:00"}]
        st = bot_stats_text(rows, [], lambda r: {"tp": 2.0, "sl": -1.0}[r["status"]], 60)
        self.assertIn("asia: 1 сделок, в плюсе 100%, итог +2.0R", st)
        self.assertIn("все SELL", st)
        self.assertIn("открытых сигналов нет", st)
        self.assertNotIn("user", st)
        self.assertIsNotNone(signal_r)


if __name__ == "__main__":
    unittest.main()
