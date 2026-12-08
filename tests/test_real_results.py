"""Настоящий итог автоторговли у брокера: история сделок MetaApi → база → меню, субботний отчёт, /real."""
import asyncio
import tempfile
import unittest

from goldbot import autotrade as at
from goldbot.bot import real_report, real_result_line
from tests.test_autotrade import FakeApi, make_db, trader


def deal(pid, entry, price, vol, profit=0.0, commission=0.0, swap=0.0, time="2026-12-07T10:00:00.000Z"):
    return {"positionId": pid, "entryType": entry, "price": price, "volume": vol, "profit": profit,
            "commission": commission, "swap": swap, "time": time}


class PositionResultTests(unittest.TestCase):
    def test_full_and_partial_close(self):
        deals = [deal("7", "DEAL_ENTRY_IN", 2650.5, 0.10, commission=-0.7),
                 deal("7", "DEAL_ENTRY_OUT", 2655.5, 0.05, profit=25, time="2026-12-07T11:00:00.000Z")]
        self.assertIsNone(at.position_result(deals))   # закрыта половина — ждём
        deals.append(deal("7", "DEAL_ENTRY_OUT", 2650.5, 0.05, profit=0, swap=-0.3, time="2026-12-07T12:00:00Z"))
        res = at.position_result(deals)
        self.assertEqual(res["open_price"], 2650.5)
        self.assertEqual(res["close_price"], 2653.0)
        self.assertEqual(res["profit"], 24.0)
        self.assertTrue(res["closed_at"].startswith("2026-12-07T12:00:00"))
        self.assertIsNone(at.position_result([]))

    def test_slippage_and_summary(self):
        self.assertAlmostEqual(at.slippage_pips(1, 2650.0, 2650.3), 3)    # BUY дороже сигнала — хуже
        self.assertAlmostEqual(at.slippage_pips(-1, 2650.0, 2650.3), -3)  # SELL дороже — лучше
        self.assertIsNone(at.slippage_pips(1, None, 2650))
        rows = [{"profit": 10, "currency": "USD", "direction": 1, "signal_entry": 2650, "open_price": 2650.2},
                {"profit": -4, "currency": "USD", "direction": -1, "signal_entry": 2650, "open_price": 2650.4},
                {"profit": 500, "currency": "USC", "direction": 1, "signal_entry": 2650, "open_price": 2650.6}]
        s = at.summarize_results(rows)
        self.assertEqual(s["pnl"], {"USD": 6, "USC": 500})
        self.assertEqual((s["n"], s["win"]), (3, 2))
        self.assertAlmostEqual(s["slip_avg"], 4 / 3)
        self.assertAlmostEqual(s["slip_max"], 6)
        self.assertEqual(at.fmt_pnl(s["pnl"]), "+500.00 USC, +6.00 USD")
        self.assertEqual(at.fmt_pnl({"USD": -1234.5}), "−1 234.50 USD")


class SyncResultsTests(unittest.TestCase):
    def test_sync_saves_broker_result_once(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = FakeApi()
                tr = trader(db, api)
                await tr.connect(1, "mt5", "Exness-MT5Trial7", "1", "p")
                sid = await db.add_signal("combo", 1, 2650.0, 2630.0, 2690.0)
                res = await tr.open_signal(sid, 1, 20, 40)
                self.assertTrue(res[0].ok, res[0].error)
                pos = str(1000 + len(api.trades))
                calls = []

                async def deals_by_time(acc_id, region, start, end, offset=0, limit=1000):
                    calls.append((start, end, offset))
                    return [deal(pos, "DEAL_ENTRY_IN", 2650.4, 0.05, commission=-0.35),
                            deal(pos, "DEAL_ENTRY_OUT", 2670.4, 0.05, profit=100),
                            {"type": "DEAL_TYPE_BALANCE", "profit": 1000}]
                api.deals_by_time = deals_by_time

                self.assertEqual(await tr.sync_results(), 0)   # сигнал ещё открыт — не трогаем
                self.assertEqual(calls, [])
                await db.close_signal(sid, "tp", 2690.0)
                self.assertEqual(await tr.sync_results(), 1)
                self.assertEqual(await tr.sync_results(), 0)   # второй раз не запрашиваем
                self.assertEqual(len(calls), 1)
                rows = await db.auto_results(uid=1)
                self.assertEqual(len(rows), 1)
                r = rows[0]
                self.assertEqual((r["open_price"], r["close_price"], r["profit"], r["currency"]),
                                 (2650.4, 2670.4, 99.65, "USD"))
                self.assertAlmostEqual(at.slippage_pips(r["direction"], r["signal_entry"], r["open_price"]), 4)
                self.assertEqual(await db.auto_results(uid=2), [])

                line = real_result_line("ru", rows, at=at._parse_time("2026-12-08T00:00:00Z"))
                self.assertIn("неделя <b>+99.65 USD</b>", line)
                self.assertIn("сделок: 1, в плюсе: 1", line)
                self.assertEqual(real_result_line("ru", []), "")
                rep = real_report(rows, "Автоторговля за 7 дней")
                self.assertIn("+99.65 USD", rep)
                self.assertIn("в среднем <b>+4.0 п</b>", rep)
                self.assertIn("демо", rep)
                self.assertIn("пока нет", real_report([], "X"))
                await db.close()
        asyncio.run(go())

    def test_deleted_account_and_missing_position_given_up(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = FakeApi()
                tr = trader(db, api)
                await tr.connect(1, "mt5", "Exness-MT5Trial7", "1", "p")
                acc = (await db.user_accounts(1))[0]
                sid = await db.add_signal("combo", 1, 2650.0, 2630.0, 2690.0)
                await db.save_auto_trade(sid, acc["id"], 1, "555", 0.05, "closed", "")

                async def none(*a, **kw):
                    return []
                api.deals_by_time = none
                await db.close_signal(sid, "sl", 2630.0)
                await tr.sync_results()   # свежая сделка: история брокера могла не обновиться — ждём
                self.assertEqual(len(await db.pending_auto_results()), 1)
                self.assertEqual(await tr.sync_results(give_up_days=0), 0)   # давно и нет у брокера — бросаем
                self.assertEqual(await db.pending_auto_results(), [])

                sid2 = await db.add_signal("combo", 1, 2650.0, 2630.0, 2690.0)
                await db.save_auto_trade(sid2, 999, 1, "777", 0.05, "closed", "")   # счёт уже удалён
                await tr.sync_results()
                self.assertEqual(await db.pending_auto_results(), [])
                self.assertEqual(await db.auto_results(), [])
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
