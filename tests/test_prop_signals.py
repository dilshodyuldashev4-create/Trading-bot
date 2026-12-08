import asyncio
import os
import tempfile
import unittest
from datetime import datetime, timezone

from goldbot import prop_signals as ps
from goldbot.db import DB
from goldbot.engine import NewSignal, format_signal
from goldbot.i18n import per_lang
from goldbot.live_strategy import STRATEGIES
from tests.test_channel import make_app

CFG = dict(risk_pct=0.5, strong_pct=1.0, strong=False, guard_pct=0.5, cap=3.0, max_trade=1.0, dd_pct=2.0,
           dd_mult=0.25)


def sub(**kw):
    base = {"user_id": 1, "plan": "2step", "stage": "phase1", "size": 10_000.0, "balance": 10_000.0,
            "day_balance": 10_000.0, "peak": 10_000.0, "days": 0, "enabled": 1, "only_prop": 0}
    return {**base, **kw}


class PureTests(unittest.TestCase):
    def test_lot_by_account_and_rules(self):
        # 0.5 % от $10 000 = $50, стоп $20 на 1 унцию → 0.02 лота
        self.assertEqual(ps.plan_trade(sub(), [], 20.0, **CFG)["lot"], 0.02)
        # $100 000: $500 → 0.25
        self.assertEqual(ps.plan_trade(sub(size=100_000.0, balance=100_000.0, day_balance=100_000.0,
                                           peak=100_000.0), [], 20.0, **CFG)["lot"], 0.25)
        # цель этапа (+8 %) уже есть — минимальный лот
        p = ps.plan_trade(sub(balance=10_800.0), [], 20.0, **CFG)
        self.assertEqual((p["lot"], p["reason"]), (0.01, "goal"))
        # 2-Step: баланс −2 % — риск ещё обычный ($50 → при стопе $5 лот 0.1), с −4 % — ×0.25 → $12.5 → 0.02
        self.assertEqual(ps.plan_trade(sub(balance=9_800.0), [], 5.0, **CFG)["lot"], 0.1)
        self.assertEqual(ps.plan_trade(sub(balance=9_600.0, day_balance=9_600.0), [], 5.0, **CFG)["lot"], 0.02)
        # 1-Step (общий лимит 6 %): риск ×0.25 уже с −2 %
        self.assertEqual(ps.plan_trade(sub(plan="1step", balance=9_800.0), [], 5.0, **CFG)["lot"], 0.02)
        # открытые сделки уже держат 2.5 % — новой нет
        trades = [{"lot": 0.125, "sl": 1980.0, "entry": 2000.0, "direction": 1}]
        self.assertEqual(ps.plan_trade(sub(), trades, 20.0, **CFG)["lot"], 0.0)

    def test_take_profit_and_hits(self):
        self.assertEqual(ps.prop_tp(2000, 1990, 2030, 1, 1.0, 1.5), 2015)
        self.assertEqual(ps.prop_tp(2000, 2010, 1970, -1, 1.0, 1.5), 1985)
        self.assertEqual(ps.prop_tp(2000, 1990, 2030, 1, 0.0, 1.5), 2030)   # фиксация выключена — тейк сигнала
        tr = {"direction": 1, "entry": 2000.0, "sl": 1990.0, "tp": 2015.0}
        self.assertEqual(ps.hit(tr, 1989.9), "sl")
        self.assertEqual(ps.hit(tr, 2015.0), "tp")
        self.assertIsNone(ps.hit(tr, 2005.0))
        self.assertAlmostEqual(ps.trade_pips(tr, "tp"), 150)

    def test_hit_range_catches_wicks(self):
        tr = {"direction": 1, "entry": 2000.0, "sl": 1990.0, "tp": 2015.0}
        self.assertEqual(ps.hit_range(tr, 2005.0, 2015.2, 2001.0), "tp")     # тейк тенью между опросами
        self.assertEqual(ps.hit_range(tr, 2005.0, 2010.0, 1989.0), "sl")
        self.assertEqual(ps.hit_range(tr, 2005.0, 2016.0, 1989.0), "sl")     # оба — стоп, как в бэктесте
        self.assertIsNone(ps.hit_range(tr, 2005.0, 2014.0, 1991.0))
        sell = {"direction": -1, "entry": 2000.0, "sl": 2010.0, "tp": 1985.0}
        self.assertEqual(ps.hit_range(sell, 1995.0, 1999.0, 1984.9), "tp")

    def test_opposite_trade(self):
        trades = [{"signal_id": 96, "direction": 1}]
        self.assertEqual(ps.opposite_trade(trades, -1)["signal_id"], 96)
        self.assertIsNone(ps.opposite_trade(trades, 1))
        self.assertIsNone(ps.opposite_trade([], -1))

    def test_prop_levels(self):
        self.assertEqual(ps.prop_levels(2000, 1990, 2030, 1, 1.0, 2.0, 2.0), (1980, 2020))
        self.assertEqual(ps.prop_levels(2000, 2010, 1970, -1, 1.0, 2.0, 2.0), (2020, 1980))
        self.assertEqual(ps.prop_levels(2000, 1990, 2030, 1, 1.0, 1.5, 1.0), (1990, 2015))   # как было до 01.12.2026

    def test_state_and_trading_days(self):
        t = datetime(2026, 11, 24, 10, tzinfo=timezone.utc)
        upd = ps.apply_result(sub(), 50.0, t, "Europe/Athens")
        self.assertEqual((upd["balance"], upd["days"]), (10_050.0, 1))
        again = ps.apply_result(sub(**upd), -20.0, t, "Europe/Athens")
        self.assertNotIn("days", again)   # тот же день — торговых дней не прибавляется
        st = ps.state(sub(**upd), risk_pct=0.5, cap=3.0, max_trade=1.0, dd_pct=2.0, dd_mult=0.25)
        self.assertAlmostEqual(st["to_goal"], 750.0)
        self.assertAlmostEqual(st["total_floor"], 9_000.0)
        self.assertAlmostEqual(st["day_left"], 350.0)   # дневной стоп бота 3 % = $300 от баланса начала дня 10 000
        self.assertEqual((st["risk_pct"], st["risk_usd"]), (0.5, 50.0))
        funded = ps.state(sub(stage="funded"), risk_pct=0.5, cap=3.0, max_trade=1.0, dd_pct=2.0, dd_mult=0.25)
        self.assertIsNone(funded["goal"])


class FlowTests(unittest.TestCase):
    def test_separate_stream_day_stop_and_balance(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                for uid in (1, 2, 3):
                    await db.add_user(uid, "u", "U")
                    await db.set_lang(uid, "ru")
                await db.save_prop_sub(1, "2step", "phase1", 10_000)
                await db.update_prop_sub(1, only_prop=1)          # только проп-сигналы
                await db.save_prop_sub(3, "1step", "phase1", 25_000)  # проп + обычные
                app = make_app(db)
                st = STRATEGIES["combo"]

                async def signal(entry, sl, tp):
                    sid = await db.add_signal("combo", 1, entry, sl, tp)
                    s = NewSignal(sid, 1, entry, sl, tp, b"PNG",
                                  per_lang(lambda lang: format_signal(st, 1, entry, sl, tp, 100, 300, "now", lang)))
                    app.bot.sent.clear()
                    await app.broadcast_signal(s)
                    return sid

                sid = await signal(2900, 2890, 2930)
                by = {}
                for chat, text, _ in app.bot.sent:
                    by.setdefault(chat, []).append(text)
                self.assertEqual(len(by[1]), 1)
                self.assertIn("ПРОП-СИГНАЛ", by[1][0])              # только проп-сигнал
                self.assertIn("2920.00", by[1][0])                   # тейк проп-счёта: 2 стопа сигнала
                self.assertIn("2880.00", by[1][0])                   # стоп проп-счёта: 2 стопа сигнала (PROP_SL_MULT)
                self.assertIn("0.02", by[1][0])                      # $50 / $20 → 0.025, вниз до 0.02 лота
                self.assertEqual(len(by[3]), 2)                      # и проп, и обычный
                self.assertTrue(all("ПРОП" not in x for x in by[2])) # обычный подписчик — без изменений
                self.assertEqual(len(by[2]), 1)

                # стоп обычного сигнала (2890) проп-сделку не закрывает: у неё свой стоп дальше
                await app.prop_signal_closed(await db.get_signal(sid), "sl", 2889.0)
                self.assertEqual(len(await db.open_prop_trades(1)), 1)
                app.bot.sent.clear()
                await app.prop_check(2879.0)                         # стоп проп-сделки
                self.assertEqual((await db.get_prop_sub(1))["balance"], 9_960.0)
                msg = [x for x in app.bot.sent if x[0] == 1][0][1]
                self.assertIn("Stop Loss", msg)
                self.assertIn("Торговый день для проп-счёта остановлен", msg)
                self.assertIn("До общего лимита", msg)
                self.assertTrue(await app.ps_day_stopped())

                await signal(2900, 2890, 2930)                       # после стопа — проп-сигналов нет
                chats = [x[0] for x in app.bot.sent]
                self.assertNotIn(1, chats)
                self.assertEqual(chats.count(3), 1)
                self.assertIn(2, chats)

                # итог обычного сигнала тому, кто получает только проп-сигналы, не приходит
                app.bot.sent.clear()
                await db.set_kv("ps_day_stop", "")
                s = await db.get_signal(sid)
                await db.close_signal(sid, "tp")
                await app.broadcast_close(s, "tp", 2930)
                self.assertNotIn(1, [x[0] for x in app.bot.sent])
                await db.close()
        asyncio.run(go())

    def test_no_opposite_prop_signal_while_prop_trade_is_open(self):
        """Обычный сигнал ушёл в безубыток, проп-сделка BUY ещё открыта: SELL-сигнал проп-подписчику не даём."""
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                for uid in (1, 2):
                    await db.add_user(uid, "u", "U")
                    await db.set_lang(uid, "ru")
                await db.save_prop_sub(1, "2step", "phase1", 10_000)
                app = make_app(db)
                st = STRATEGIES["combo"]

                async def signal(d, entry, sl, tp):
                    sid = await db.add_signal("combo", d, entry, sl, tp)
                    s = NewSignal(sid, d, entry, sl, tp, b"PNG",
                                  per_lang(lambda lang: format_signal(st, d, entry, sl, tp, 100, 300, "now", lang)))
                    app.bot.sent.clear()
                    await app.broadcast_signal(s)
                    return sid

                buy = await signal(1, 2900, 2890, 2930)
                await db.close_signal(buy, "be", 2900)              # обычный — безубыток, проп-сделка открыта
                self.assertEqual(len(await db.open_prop_trades(1)), 1)
                await signal(-1, 2895, 2905, 2865)
                to1 = [x[1] for x in app.bot.sent if x[0] == 1]
                self.assertTrue(any("пропущен" in x and f"#{buy}" in x for x in to1))
                self.assertFalse(any("ПРОП-СИГНАЛ" in x for x in to1))
                self.assertEqual(len(await db.open_prop_trades(1)), 1)
                self.assertTrue(any(x[0] == 2 for x in app.bot.sent))   # обычный SELL — как раньше
                await app.prop_check(2920.0)                            # BUY по тейку — встречные снова можно
                await signal(-1, 2915, 2925, 2885)
                self.assertTrue(any("ПРОП-СИГНАЛ" in x[1] for x in app.bot.sent if x[0] == 1))
                await db.close()
        asyncio.run(go())

    def test_prop_take_profit_on_candle_wick(self):
        """Тейк проп-сделки задет тенью свечи между опросами цены — сделка закрывается по тейку."""
        import pandas as pd

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                await db.add_user(1, "u", "U")
                await db.set_lang(1, "ru")
                await db.save_prop_sub(1, "2step", "phase1", 10_000)
                app = make_app(db)
                st = STRATEGIES["combo"]
                sid = await db.add_signal("combo", 1, 2900, 2890, 2930)
                await app.broadcast_signal(NewSignal(sid, 1, 2900, 2890, 2930, b"PNG", per_lang(
                    lambda lang: format_signal(st, 1, 2900, 2890, 2930, 100, 300, "now", lang))))
                t0 = pd.Timestamp.now(tz="UTC").tz_convert(None).floor("min")
                old = pd.DataFrame({"open": [2900.0], "high": [2925.0], "low": [2899.0], "close": [2900.0]},
                                   index=[t0 - pd.Timedelta(hours=1)])   # свеча до сигнала не считается
                await app.prop_check(2905.0, old)
                self.assertEqual(len(await db.open_prop_trades(1)), 1)
                bars = pd.DataFrame({"open": [2904.0], "high": [2920.5], "low": [2903.0], "close": [2905.0]},
                                    index=[t0 + pd.Timedelta(minutes=1)])
                await app.prop_check(2905.0, bars)
                self.assertEqual(await db.open_prop_trades(1), [])
                self.assertEqual((await db.get_prop_trade(sid, 1))["status"], "tp")
                await db.close()
        asyncio.run(go())

    def test_day_stop_only_when_day_negative_and_strategy_weight(self):
        """Тейк, потом стоп в тот же день: день в плюсе — проп-сигналы идут дальше. Вес риска стратегии меняет лот."""
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                await db.add_user(1, "u", "U")
                await db.set_lang(1, "ru")
                await db.save_prop_sub(1, "2step", "phase1", 100_000)
                await db.update_prop_sub(1, only_prop=1)
                app = make_app(db)
                st = STRATEGIES["combo"]

                async def signal(d, entry, sl, tp, key=""):
                    sid = await db.add_signal("combo", d, entry, sl, tp)
                    s = NewSignal(sid, d, entry, sl, tp, b"PNG",
                                  per_lang(lambda lang: format_signal(st, d, entry, sl, tp, 100, 300, "now", lang)),
                                  key=key)
                    app.bot.sent.clear()
                    await app.broadcast_signal(s)
                    return sid

                a = await signal(1, 2900, 2890, 2930, key="squeeze")      # вес ×1.5: $750 / $20 → 0.37
                b = await signal(1, 2900, 2890, 2930, key="donchian")     # вес ×0.6: $300 / $20 → 0.15
                lots = {x["signal_id"]: x["lot"] for x in await db.open_prop_trades(1)}
                self.assertEqual((lots[a], lots[b]), (0.37, 0.15))
                await app.close_prop_trade((await db.get_prop_trade(a, 1)), "tp", 2920)   # +1R
                await app.close_prop_trade((await db.get_prop_trade(b, 1)), "sl", 2880)   # −1R: день 0 — не в минусе
                self.assertFalse(await app.ps_day_stopped())
                c = await signal(-1, 2900, 2910, 2870)
                self.assertTrue(any("ПРОП-СИГНАЛ" in x[1] for x in app.bot.sent if x[0] == 1))
                await app.close_prop_trade((await db.get_prop_trade(c, 1)), "sl", 2920)   # день −1R — стоп дня
                self.assertTrue(await app.ps_day_stopped())
                await db.close()
        asyncio.run(go())

    def test_prop_day_r_weights_by_strategy(self):
        """Итог дня для стопа дня — в R с весом стратегии, как баланс в симуляции: тейк donchian (×0.6) и стоп asia
        (×1.5) — день в минусе, хотя без весов было бы 0."""
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                since = datetime(2000, 1, 1, tzinfo=timezone.utc)
                a = await db.add_signal("donchian", 1, 2900, 2890, 2930)
                b = await db.add_signal("asia", -1, 2900, 2910, 2870)
                await db.add_prop_trade(a, 1, 1, 2900.0, 2880.0, 2920.0, 0.15)
                await db.add_prop_trade(b, 1, -1, 2900.0, 2920.0, 2880.0, 0.37)
                await db.close_prop_trade(a, 1, "tp", 300.0)
                await db.close_prop_trade(b, 1, "sl", -740.0)
                self.assertAlmostEqual(await db.prop_day_r(since), 0.0)
                w = {"asia": 1.5, "donchian": 0.6}
                self.assertAlmostEqual(await db.prop_day_r(since, w), -0.9)
                await db.close()
        asyncio.run(go())

    def test_target_reached_offers_next_stage(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                await db.add_user(1, "u", "U")
                await db.set_lang(1, "en")
                await db.save_prop_sub(1, "lite", "phase1", 10_000)
                await db.update_prop_sub(1, balance=10_790.0, days=5)
                app = make_app(db)
                await db.add_prop_trade(7, 1, 1, 2000.0, 1990.0, 2015.0, 0.1)
                await app.prop_check(2016.0)                         # +$150 → цель +8 % есть
                text, kw = app.bot.sent[-1][1], app.bot.sent[-1][2]
                self.assertIn("Stage target reached", text)
                self.assertEqual(kw["reply_markup"].inline_keyboard[0][0].callback_data, "ps:next")
                self.assertEqual((await db.get_prop_sub(1))["balance"], 10_940.0)
                await db.close()
        asyncio.run(go())

    def test_only_prop_gets_no_regular_messages(self):
        async def go():
            import pandas as pd
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                for uid in (1, 2):
                    await db.add_user(uid, "u", "U")
                await db.save_prop_sub(1, "2step", "phase1", 10_000)
                await db.update_prop_sub(1, only_prop=1)
                app = make_app(db)
                # серия стопов обычных сигналов: «торговый день закрыт» — только обычным подписчикам
                await app.broadcast_day_closed(3)
                self.assertEqual([x[0] for x in app.bot.sent], [2])
                # итоги дня по обычным сигналам — тоже
                app.bot.sent.clear()
                sid = await db.add_signal("combo", 1, 2900, 2890, 2930)
                await db.close_signal(sid, "sl")
                self.assertTrue(await app.daily_report(pd.Timestamp("2026-11-25 22:10", tz="UTC")))
                self.assertEqual([x[0] for x in app.bot.sent], [2])
                # выключил проп-сигналы — обычные снова приходят
                await db.update_prop_sub(1, enabled=0)
                self.assertEqual(await app.ps_only_uids(), set())
                await db.close()
        asyncio.run(go())

    def test_menu_button_wins_over_waiting_input(self):
        from goldbot import bot as botmod
        from goldbot.i18n import t
        self.assertIn(t("ru", "btn_propsig"), botmod.MENU_TEXTS)
        self.assertIn(t("uz", "btn_auto"), botmod.MENU_TEXTS)


if __name__ == "__main__":
    unittest.main()
