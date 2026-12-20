import asyncio
import os
import tempfile
import unittest
from datetime import timedelta

import numpy as np
import pandas as pd

from goldbot.chart import render_signal
from goldbot.db import DB, now
from goldbot.econ_calendar import impact_text
from goldbot.engine import SignalEngine
from goldbot.market import Replay


def run(coro):
    return asyncio.run(coro)


def m5_frame(days=6, start="2025-03-10 00:00"):
    idx = pd.date_range(start, periods=days * 288, freq="5min")
    rng = np.random.default_rng(1)
    p = 2900 + np.cumsum(rng.normal(0, 0.8, len(idx)))
    return pd.DataFrame({"open": p, "high": p + 0.6, "low": p - 0.6, "close": p + 0.1,
                         "volume": 1.0, "spread": 0.0}, index=idx)


class DBTests(unittest.TestCase):
    def test_signals_free_for_everyone(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                self.assertTrue(await db.add_user(1, "a", "A"))
                self.assertFalse(await db.add_user(1, "a", "A"))
                self.assertTrue(await db.add_user(2, "b", "B"))
                # старый подписчик с давно закончившимся пробным периодом тоже получает сигналы
                await db.conn.execute("UPDATE users SET trial_until=?, paid_until=NULL WHERE id=2",
                                      ((now() - timedelta(days=30)).isoformat(),))
                await db.conn.commit()
                self.assertEqual(sorted(await db.active_user_ids()), [1, 2])
                self.assertEqual(sorted(await db.not_asked_autotrade()), [1, 2])
                await db.set_blocked(1)
                self.assertEqual(await db.active_user_ids(), [2])
                await db.close()
        run(go())


class EngineTests(unittest.TestCase):
    def test_replay_generates_and_closes_signals(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent, closed = [], []

                async def on_signal(s):
                    sent.append(s)

                async def on_close(s, status, price):
                    closed.append(status)

                df = m5_frame()
                prov = Replay(df, start=300)
                eng = SignalEngine(db, prov, "combo", 30, 60, "Asia/Tashkent", on_signal, on_close)
                while prov.pos < len(df):
                    prov.step()
                    t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                    await eng.tick(now=t)
                self.assertTrue(sent, "ожидали хотя бы один сигнал")
                self.assertTrue(sent[0].image.startswith(b"\x89PNG"))
                self.assertIn("XAUUSD", sent[0].text)
                self.assertTrue(set(closed) <= {"tp", "sl"} and closed)
                text = await eng.expected()
                self.assertIn("Silver Bullet", text)
                await db.close()
        run(go())


class FreshPriceTests(unittest.TestCase):
    def test_signal_button_shows_live_price_not_last_check(self):
        """Ответ на «Сигнал» берёт цену в момент ответа: last_price из прошлой проверки мог устареть на минуты."""
        class Prov(Replay):
            def __init__(self):
                self.p, self.fail = 3872.45, False

            async def price(self):
                if self.fail:
                    raise RuntimeError("down")
                return self.p

        async def go():
            async def nop(*a):
                pass
            prov = Prov()
            eng = SignalEngine(None, prov, "combo", 30, 60, "Asia/Tashkent", nop, nop)
            self.assertEqual(await eng.fresh_price(), 3872.45)
            prov.p = 3867.88
            self.assertEqual(await eng.fresh_price(), 3872.45)   # только что обновили — без лишнего запроса
            eng.last_price_at -= 60                               # прошла минута
            self.assertEqual(await eng.fresh_price(), 3867.88)
            prov.fail = True
            eng.last_price_at -= 60
            self.assertEqual(await eng.fresh_price(), 3867.88)   # источник молчит — последняя известная
        run(go())


class MiscTests(unittest.TestCase):
    def test_chart(self):
        df = m5_frame(1)
        png = render_signal(df, -1, df.close.iloc[-1], df.close.iloc[-1] + 10, df.close.iloc[-1] - 20, "t")
        self.assertTrue(png.startswith(b"\x89PNG"))

    def test_calendar_impact(self):
        self.assertIn("доллар ⬆️", impact_text("Non-Farm Employment Change", "150K", "250K"))
        self.assertIn("золото ⬆️", impact_text("CPI m/m", "0.3%", "0.1%"))
        self.assertIn("золото ⬆️", impact_text("Unemployment Rate", "4.1%", "4.3%"))
        self.assertIn("ФРС", impact_text("FOMC Statement", "", ""))


if __name__ == "__main__":
    unittest.main()


class MarketHoursTests(unittest.TestCase):
    def test_market_open(self):
        from goldbot.engine import market_open
        ts = lambda s: pd.Timestamp(s, tz="UTC")  # noqa: E731
        # ноябрь: Нью-Йорк = UTC-5
        self.assertTrue(market_open(ts("2026-11-06 21:59")))   # пт 16:59 NY
        self.assertFalse(market_open(ts("2026-11-06 22:30")))  # пт 17:30 NY
        self.assertFalse(market_open(ts("2026-11-07 12:00")))  # суббота
        self.assertFalse(market_open(ts("2026-11-08 22:59")))  # вс 17:59 NY
        self.assertTrue(market_open(ts("2026-11-08 23:00")))   # вс 18:00 NY — открытие
        self.assertFalse(market_open(ts("2026-11-10 22:30")))  # вт 17:30 NY — перерыв
        self.assertTrue(market_open(ts("2026-11-10 15:00")))   # вт день

    def test_holidays(self):
        from goldbot.chart import drawable
        from goldbot.engine import market_open, next_open
        ts = lambda s: pd.Timestamp(s, tz="UTC")  # noqa: E731
        self.assertTrue(market_open(ts("2026-12-24 18:40")))    # чт 13:40 NY — ещё торгуется
        self.assertFalse(market_open(ts("2026-12-24 18:50")))   # чт 13:50 NY — раннее закрытие перед Рождеством
        self.assertFalse(market_open(ts("2026-12-25 15:00")))   # Рождество
        self.assertEqual(next_open(ts("2026-12-24 18:50")), ts("2026-12-27 23:00"))  # пт 25.12 закрыт → вс 18:00 NY
        self.assertTrue(market_open(ts("2026-12-31 15:00")))    # 31.12 — обычный день
        self.assertFalse(market_open(ts("2027-01-01 15:00")))   # Новый год
        self.assertEqual(next_open(ts("2026-12-31 22:30")), ts("2027-01-03 23:00"))  # 1.01 пятница → вс
        self.assertFalse(market_open(ts("2030-01-01 15:00")))   # вт 1.01 закрыт до 18:00 NY
        self.assertEqual(next_open(ts("2030-01-01 15:00")), ts("2030-01-01 23:00"))
        self.assertTrue(market_open(ts("2030-01-01 23:30")))
        self.assertTrue(drawable("Статистика за неделю") and drawable("Weekly stats"))
        self.assertFalse(drawable("साप्ताहिक आँकड़े") or drawable("إحصائيات الأسبوع"))

    def test_tick_makes_no_requests_on_weekend(self):
        class Boom(Replay):
            async def price(self):
                raise AssertionError("запрос в выходные")

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()

                async def noop(*a):
                    pass

                eng = SignalEngine(db, Boom(m5_frame()), "combo", 30, 60, "UTC", noop, noop)
                self.assertIsNone(await eng.tick(now=pd.Timestamp("2026-11-07 12:00", tz="UTC")))
                await db.close()
        run(go())


class ComboTrendTests(unittest.TestCase):
    def test_signals_only_with_daily_trend(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []

                async def on_signal(s):
                    sent.append(s)

                async def on_close(s, status, price):
                    pass

                df = m5_frame(days=20, start="2025-03-03 00:00")
                prov = Replay(df, start=300)
                eng = SignalEngine(db, prov, "fvg_m15", 30, 60, "Asia/Tashkent", on_signal, on_close)
                trends = []
                while prov.pos < len(df):
                    prov.step()
                    t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                    n = len(sent)
                    await eng.tick(now=t)
                    if len(sent) > n:
                        trends.append((sent[-1].direction, await eng.daily_trend(t)))
                self.assertTrue(trends, "ожидали хотя бы один сигнал")
                self.assertTrue(all(a == b for a, b in trends))
                text = await eng.expected()
                self.assertIn("EMA50", text)
                await db.close()
        run(go())

    def test_all_strategies_at_once(self):
        from goldbot.live_strategy import PORTFOLIO

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []

                async def on_signal(s):
                    open_same = [x for x in await db.open_signals() if x["id"] != s.id and x["strategy"] == key_of[s.id]]
                    self.assertFalse(open_same, "у стратегии уже была открытая сделка")
                    sent.append(s)

                async def on_close(s, status, price):
                    pass

                key_of = {}
                orig = db.add_signal

                async def add_signal(strategy, *a, **kw):
                    sid = await orig(strategy, *a, **kw)
                    key_of[sid] = strategy
                    return sid
                db.add_signal = add_signal

                df = m5_frame(days=8, start="2025-03-03 00:00")
                prov = Replay(df, start=600)
                eng = SignalEngine(db, prov, "all", 30, 60, "Asia/Tashkent", on_signal, on_close)
                self.assertEqual([st.key for st in eng.strategies], list(PORTFOLIO))
                while prov.pos < len(df):
                    prov.step()
                    t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                    await eng.tick(now=t)
                self.assertGreater(len({key_of[s.id] for s in sent}), 1, "сигналы должны идти от разных стратегий")
                text = await eng.expected()
                self.assertIn(str(len(PORTFOLIO)), text)
                await db.close()
        run(go())


class AllLiveStrategiesTests(unittest.TestCase):
    def test_every_strategy_runs_and_explains_setup(self):
        from goldbot.live_strategy import STRATEGIES

        async def go(key):
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []

                async def on_signal(s):
                    sent.append(s)

                async def on_close(s, status, price):
                    pass

                df = m5_frame(days=6, start="2025-03-03 00:00")
                prov = Replay(df, start=600)
                eng = SignalEngine(db, prov, key, 30, 60, "Asia/Tashkent", on_signal, on_close)
                while prov.pos < len(df):
                    prov.step(3)
                    t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                    await eng.tick(now=t)
                for lang in ("ru", "en", "uz"):
                    self.assertTrue(await eng.expected(lang))
                await db.close()

        for key in STRATEGIES:
            with self.subTest(key=key):
                run(go(key))


class HybridProviderTests(unittest.TestCase):
    def test_price_and_candles_from_different_sources(self):
        from goldbot.market import Hybrid

        class Src:
            def __init__(self, p):
                self.p, self.calls = p, []

            async def candles(self, tf, count):
                self.calls.append(("candles", tf))
                return "df"

            async def price(self):
                self.calls.append(("price",))
                return self.p

            async def close(self):
                pass

        a, b = Src(1.0), Src(2.0)
        h = Hybrid(a, b)
        self.assertEqual(run(h.price()), 2.0)
        self.assertEqual(run(h.candles("5min", 10)), "df")
        self.assertEqual(a.calls, [("candles", "5min")])
        self.assertEqual(b.calls, [("price",)])


class GoldApiTests(unittest.TestCase):
    def test_parses_price(self):
        from goldbot.market import GoldApiPrice

        g = GoldApiPrice()

        async def fake_get(url, **kw):
            return {"name": "Gold", "price": 4062.899902, "symbol": "XAU"}
        g._get = fake_get
        self.assertAlmostEqual(run(g.price()), 4062.899902)

        async def empty(url, **kw):
            return {"error": "x"}
        g._get = empty
        with self.assertRaises(RuntimeError):
            run(g.price())

    def test_make_provider_goldapi(self):
        from types import SimpleNamespace
        from goldbot.market import GoldApiPrice, Hybrid, make_provider
        cfg = SimpleNamespace(data_provider="twelvedata", twelvedata_key="k", price_provider="goldapi",
                              finnhub_key="", finnhub_symbol="")
        p = make_provider(cfg)
        self.assertIsInstance(p, Hybrid)
        # Swissquote первым, gold-api.com — запасной
        self.assertEqual([type(x).__name__ for x in p.p.sources], ["SwissquotePrice", "GoldApiPrice", "TwelveData"])
        cfg.swissquote = False
        self.assertIsInstance(make_provider(cfg).p, GoldApiPrice)

    def test_swissquote_parses_bid(self):
        from goldbot.market import SwissquotePrice
        sq = SwissquotePrice()

        async def fake_get(url, **kw):
            return [{"topo": {"platform": "SwissquoteLtd", "server": "Live1"},
                     "spreadProfilePrices": [{"spreadProfile": "standard", "bid": 3619.10, "ask": 3619.90},
                                             {"spreadProfile": "prime", "bid": 3619.80, "ask": 3620.10}],
                     "ts": 1}]
        sq._get = fake_get
        self.assertAlmostEqual(run(sq.price()), 3619.80)

        async def empty(url, **kw):
            return []
        sq._get = empty
        with self.assertRaises(RuntimeError):
            run(sq.price())

    def test_first_of_falls_back(self):
        from goldbot.market import FirstOf, Provider

        class P(Provider):
            def __init__(self, v): self.v = v
            async def candles(self, tf, count): ...
            async def price(self):
                if self.v is None:
                    raise RuntimeError("down")
                return self.v
        f = FirstOf(P(None), P(3620.0))
        self.assertEqual(run(f.price()), 3620.0)
        self.assertEqual(f.used, "P")
        with self.assertRaises(RuntimeError):
            run(FirstOf(P(None)).price())


class NewsPauseTests(unittest.TestCase):
    def test_pause_around_high_usd_news(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                t0 = pd.Timestamp("2026-11-06 13:30", tz="UTC")
                ev = lambda title, imp, ts: {"key": title, "ts": ts.isoformat(), "country": "USD", "title": title,
                                             "impact": imp, "forecast": "", "previous": "", "actual": ""}
                await db.upsert_events([ev("Non-Farm Employment Change", "High", t0),
                                        ev("Factory Orders", "Medium", t0 + pd.Timedelta(hours=3))])
                eng = SignalEngine(db, None, "combo", 100, 200, "UTC", None, None)
                self.assertIsNone(await eng.news_pause(t0))          # по умолчанию выключено
                eng.news_pause_min = 30
                self.assertEqual((await eng.news_pause(t0 - pd.Timedelta(minutes=20)))["title"],
                                 "Non-Farm Employment Change")
                self.assertIsNotNone(await eng.news_pause(t0 + pd.Timedelta(minutes=29)))
                self.assertIsNone(await eng.news_pause(t0 + pd.Timedelta(minutes=45)))
                self.assertIsNone(await eng.news_pause(t0 + pd.Timedelta(hours=3)))  # Medium не блокирует
                eng.news_pause_impact = ("High", "Medium")
                self.assertIsNotNone(await eng.news_pause(t0 + pd.Timedelta(hours=3)))
                await db.close()
        run(go())


class ExcursionTests(unittest.TestCase):
    def test_tracks_best_and_worst_move(self):
        from goldbot.bot import excursion_text

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                closed = []

                async def on_close(s, status, price):
                    closed.append((s, status))
                eng = SignalEngine(db, None, "combo", 100, 200, "UTC", None, on_close)
                await db.add_signal("combo", -1, 4070.0, 4080.0, 4050.0)   # SELL
                for p in (4066.5, 4071.0, 4064.0, 4075.0, 4080.5):          # +60 пипсов, потом стоп
                    await eng.check_open(p)
                s, status = closed[0]
                self.assertEqual(status, "sl")
                self.assertAlmostEqual(s["mfe"], 60, places=3)
                self.assertIn("+60", excursion_text("ru", s, "sl"))
                self.assertIn("4064.00", excursion_text("ru", s, "sl"))
                await db.add_signal("combo", 1, 4000.0, 3990.0, 4020.0)    # BUY: просадка 35, потом тейк
                for p in (3996.5, 4010.0, 4020.0):
                    await eng.check_open(p)
                s, status = closed[1]
                self.assertEqual(status, "tp")
                self.assertIn("−35", excursion_text("ru", s, "tp"))
                await db.close()
        run(go())


class WickHitTests(unittest.TestCase):
    """Тейк, задетый тенью свечи между опросами цены, тоже фиксируется (случай сигнала #16)."""

    def test_tp_by_candle_low(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                closed = []

                async def on_close(s, status, price):
                    closed.append((s["id"], status))
                eng = SignalEngine(db, None, "combo", 100, 200, "UTC", None, on_close)
                sid = await db.add_signal("combo", -1, 3982.40, 3990.40, 3970.40)   # SELL
                created = pd.Timestamp((await db.get_signal(sid))["created_at"]).tz_convert(None)
                await eng.check_open(3975.70)                     # по текущей цене тейк не достигнут
                self.assertEqual(closed, [])
                old = pd.DataFrame({"open": [3960.0], "high": [3961.0], "low": [3955.0], "close": [3960.0]},
                                   index=[created - pd.Timedelta(minutes=10)])
                await eng.check_open(3975.70, old)                # свечи до сигнала не считаются
                self.assertEqual(closed, [])
                bars = pd.DataFrame({"open": [3976.0], "high": [3977.0], "low": [3968.99], "close": [3975.7]},
                                    index=[created])
                await eng.check_open(3975.70, bars)               # тень свечи задела тейк
                self.assertEqual(closed, [(sid, "tp")])
                # в одной свече задеты и стоп, и тейк — считаем стоп, как в бэктесте
                sid2 = await db.add_signal("combo", 1, 4000.0, 3990.0, 4020.0)
                created = pd.Timestamp((await db.get_signal(sid2))["created_at"]).tz_convert(None)
                both = pd.DataFrame({"open": [4000.0], "high": [4021.0], "low": [3989.0], "close": [4000.0]},
                                    index=[created])
                await eng.check_open(4000.0, both)
                self.assertEqual(closed[-1], (sid2, "sl"))
                await db.close()
        run(go())


class ExcursionChartTests(unittest.TestCase):
    def test_close_chart_with_max_lines(self):
        df = m5_frame(days=1)
        e = float(df.close.iloc[-1])
        png = render_signal(df, -1, e, e + 10, e - 20, "XAUUSD · #1 · STOP LOSS", mfe=60, mae=100)
        self.assertTrue(png.startswith(b"\x89PNG"))


class NewsBiasFilterTests(unittest.TestCase):
    def test_strong_background_blocks_opposite_signals(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent, seen = [], []

                async def on_signal(s):
                    sent.append(s)

                async def on_close(s, status, price):
                    pass

                async def bias(market):
                    seen.append(market)
                    return {"bias": "bullish", "strength": "strong", "reason": ""}  # SELL запрещены

                df = m5_frame(days=20, start="2025-03-03 00:00")
                prov = Replay(df, start=300)
                eng = SignalEngine(db, prov, "fvg_m15", 30, 60, "UTC", on_signal, on_close)
                eng.news_bias, eng.news_block = bias, True
                while prov.pos < len(df):
                    prov.step()
                    await eng.tick(now=(df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC"))
                self.assertTrue(seen, "фильтр должен был спрашиваться")
                self.assertIn("XAUUSD", seen[0])
                self.assertTrue(all(s.direction == 1 for s in sent))
                self.assertIn("в пользу сделки", sent[0].texts["ru"])
                await db.close()
        run(go())

    def test_news_trade_mode(self):
        """Торговля в новости: без паузы, со свежей оценкой новости; против умеренного фона — пропуск."""
        async def go():
            with tempfile.TemporaryDirectory() as d:
                ev = {"title": "CPI m/m", "ts": "2025-03-12T12:30:00+00:00", "country": "USD", "impact": "High"}

                async def run_replay(trade_on):
                    sent, asked = [], []
                    db = DB(os.path.join(d, f"t{int(trade_on)}.db"))
                    await db.connect()

                    async def on_signal(s):
                        sent.append(s)

                    async def on_close(s, status, price):
                        pass

                    async def pause(now):
                        return ev  # каждая свеча — рядом с важной новостью

                    async def flag():
                        return trade_on

                    async def event_bias(market, e):
                        asked.append(e["title"])
                        return {"bias": "bullish", "strength": "moderate", "reason": "war"}

                    df = m5_frame(days=20, start="2025-03-03 00:00")
                    prov = Replay(df, start=300)
                    eng = SignalEngine(db, prov, "fvg_m15", 30, 60, "UTC", on_signal, on_close)
                    eng.news_pause, eng.news_trade, eng.news_event_bias = pause, flag, event_bias
                    while prov.pos < len(df):
                        prov.step()
                        await eng.tick(now=(df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC"))
                    await db.close()
                    return sent, asked

                sent, asked = await run_replay(False)
                self.assertEqual((sent, asked), ([], []))           # выключено — пауза, как раньше
                sent, asked = await run_replay(True)
                self.assertTrue(sent)
                self.assertIn("CPI m/m", asked)
                self.assertTrue(all(s.direction == 1 for s in sent))  # SELL против умеренного фона не даём
                self.assertIn("Сигнал во время новости", sent[0].texts["ru"])
                self.assertIn("12:30", sent[0].texts["ru"])
        run(go())

    def test_no_entry_at_news_release(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                t0 = pd.Timestamp("2026-11-13 13:30", tz="UTC")
                await db.upsert_events([{"key": "cpi", "ts": t0.isoformat(), "country": "USD", "title": "CPI m/m",
                                         "impact": "High", "forecast": "", "previous": "", "actual": ""}])
                eng = SignalEngine(db, None, "combo", 100, 200, "UTC", None, None)
                m = lambda x: t0 + pd.Timedelta(minutes=x)  # noqa: E731
                self.assertIsNone(await eng.news_hot(m(-15)))           # за 15 минут до — можно
                self.assertIsNotNone(await eng.news_hot(m(-10)))
                self.assertIsNotNone(await eng.news_hot(m(0)))          # сам выход новости
                self.assertIsNotNone(await eng.news_hot(m(14)))
                self.assertIsNone(await eng.news_hot(m(15)))            # через 15 минут — снова можно
                eng.news_hot_before = eng.news_hot_after = 0
                self.assertIsNone(await eng.news_hot(m(0)))
                await db.close()
        run(go())

    def test_strong_bias_mapping(self):
        from goldbot.news import NewsService

        async def go():
            svc = NewsService((), "m")
            old = os.environ.pop("ANTHROPIC_API_KEY", None), os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)
            try:
                self.assertEqual(await svc.strong_bias(), 0)          # без ключа — не мешаем сигналам
                os.environ["ANTHROPIC_API_KEY"] = "x"

                async def headlines():
                    return [{"title": "Gold jumps as war escalates", "summary": ""}]
                answers = iter([{"bias": "bullish", "strength": "strong", "reason": "war"}])

                async def ask(items, market):
                    return next(answers)
                svc.headlines, svc._ask_bias = headlines, ask
                self.assertEqual(await svc.strong_bias("XAUUSD 4000"), 1)
                self.assertEqual(await svc.strong_bias(), 1)          # из кэша, второй раз не спрашиваем
            finally:
                os.environ.pop("ANTHROPIC_API_KEY", None)
                for k, v in zip(("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"), old):
                    if v is not None:
                        os.environ[k] = v
        run(go())


class NewsLineTests(unittest.TestCase):
    def test_line_only_writes(self):
        from goldbot.engine import news_line
        self.assertEqual(news_line(None, 1), "")
        self.assertIn("против сделки", news_line({"bias": "bearish", "strength": "strong"}, 1))
        self.assertIn("➡️", news_line({"bias": "neutral", "strength": "weak"}, -1, "en"))


class TradeStartTests(unittest.TestCase):
    def test_no_signals_before_start_and_morning_review(self):
        from goldbot.engine import session_open

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                df = m5_frame(days=6, start="2025-03-09 00:00")
                prov = Replay(df, start=len(df))
                eng = SignalEngine(db, prov, "combo", 100, 200, "Asia/Tashkent", None, None)
                ts = lambda s: pd.Timestamp(s, tz="Asia/Tashkent").tz_convert("UTC")
                # летом в США сессия открывается в 03:00 по Ташкенту
                self.assertEqual(session_open(ts("2025-03-12 05:00")).tz_convert("Asia/Tashkent").hour, 3)
                eng._trend = (ts("2025-03-14 08:00").normalize(), 1)
                text = await eng.morning_review("ru", ts("2025-03-14 08:00"),
                                                {"bias": "bullish", "strength": "strong"})
                for part in ("Утренний разбор", "Прошлый день", "Цена сейчас", "ценарий"):
                    self.assertIn(part, text)
                await db.close()
        run(go())


class NewsCloseTests(unittest.TestCase):
    def test_open_trades_closed_before_high_news(self):
        from goldbot.bot import stats_text

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                t0 = pd.Timestamp("2026-11-06 13:30", tz="UTC")
                await db.upsert_events([{"key": "nfp", "ts": t0.isoformat(), "country": "USD",
                                         "title": "Non-Farm Employment Change", "impact": "High",
                                         "forecast": "", "previous": "", "actual": ""}])
                got = []

                async def on_news_close(s, price, ev, mins):
                    got.append((s["id"], price, ev["title"], mins))
                eng = SignalEngine(db, None, "combo", 100, 200, "UTC", None, None)
                eng.on_news_close = on_news_close
                sid = await db.add_signal("combo", -1, 4070.0, 4080.0, 4050.0)
                trade_news = [True]

                async def flag():
                    return trade_news[0]
                eng.news_trade, eng.news_close_min = flag, 30
                # торговля в новости включена — сделку не закрываем
                self.assertEqual(await eng.news_close_check(t0 - pd.Timedelta(minutes=29), 4065.0), 0)
                trade_news[0] = False
                eng.news_close_min = 0
                self.assertEqual(await eng.news_close_check(t0 - pd.Timedelta(minutes=29), 4065.0), 0)  # выключено
                eng.news_close_min = 30
                self.assertEqual(await eng.news_close_check(t0 - pd.Timedelta(minutes=45), 4065.0), 0)  # рано
                self.assertEqual(await eng.news_close_check(t0 - pd.Timedelta(minutes=29), 4065.0), 1)
                self.assertEqual(got, [(sid, 4065.0, "Non-Farm Employment Change", 29)])
                self.assertEqual(await db.open_signals(), [])
                rows = await db.last_signals(10)
                self.assertEqual(rows[0]["status"], "news")
                self.assertIn("+50", stats_text("ru", rows, "UTC"))
                await db.close()
        run(go())


class PropNewsCloseTests(unittest.TestCase):
    def test_prop_part_closed_before_top_news_only(self):
        """За 30 минут до NFP / CPI / ФРС закрывается только проп-часть (один раз), сигнал остаётся открытым;
        другие важные новости (пособия) проп-сделки не закрывают; до конца паузы выхода — без проп-входов."""
        import re as _re

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                t0 = pd.Timestamp("2026-11-06 13:30", tz="UTC")
                ev = lambda k, title, ts: {"key": k, "ts": ts.isoformat(), "country": "USD", "title": title,  # noqa: E731
                                           "impact": "High", "forecast": "", "previous": "", "actual": ""}
                await db.upsert_events([ev("nfp", "Non-Farm Employment Change", t0),
                                        ev("cl", "Unemployment Claims", t0 + pd.Timedelta(days=6))])
                got = []

                async def hook(s, price, e, mins):
                    got.append((s["id"], e["title"], mins))
                eng = SignalEngine(db, None, "combo", 100, 200, "UTC", None, None)
                eng.on_prop_news_close = hook
                sid = await db.add_signal("combo", 1, 4070.0, 4060.0, 4100.0)
                m = lambda x: t0 + pd.Timedelta(minutes=x)  # noqa: E731
                self.assertEqual(await eng.prop_news_close_check(m(-29), 4075.0), 0)   # выключено
                eng.prop_news_min = 30
                eng.prop_news_re = _re.compile(r"non-farm|\bcpi\b|federal funds rate|fomc statement", _re.I)
                self.assertEqual(await eng.prop_news_close_check(m(-45), 4075.0), 0)   # рано
                self.assertEqual(await eng.prop_news_close_check(m(-29), 4075.0), 1)
                self.assertEqual(await eng.prop_news_close_check(m(-20), 4075.0), 0)   # уже закрыли
                self.assertEqual(got, [(sid, "Non-Farm Employment Change", 29)])
                self.assertEqual(len(await db.open_signals()), 1)                     # обычный сигнал открыт
                self.assertIsNotNone(await eng.prop_news(m(-30)))
                self.assertIsNotNone(await eng.prop_news(m(14)))                      # пауза выхода
                self.assertIsNone(await eng.prop_news(m(15)))
                self.assertIsNone(await eng.prop_news(m(-31)))
                self.assertIsNone(await eng.prop_news(t0 + pd.Timedelta(days=6, minutes=-10)))  # пособия
                await db.close()
        run(go())


class NewsGuardTests(unittest.TestCase):
    def test_profit_protected_before_nfp(self):
        """За 30 минут до NFP: сделка в прибыли ≥ 2R закрывается целиком, в меньшей прибыли — часть по текущей
        цене и безубыток, в минусе и проп-сделка не трогаются; второй раз не срабатывает; новых входов нет
        до +15 мин после новости; пособия по безработице защиту не включают."""
        import re as _re
        from goldbot.results import signal_pips

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                t0 = pd.Timestamp("2026-12-04 13:30", tz="UTC")
                ev = lambda k, title, ts: {"key": k, "ts": ts.isoformat(), "country": "USD", "title": title,  # noqa: E731
                                           "impact": "High", "forecast": "", "previous": "", "actual": ""}
                await db.upsert_events([ev("nfp", "Non-Farm Employment Change", t0),
                                        ev("cl", "Unemployment Claims", t0 + pd.Timedelta(days=6))])
                closed, locked = [], []

                async def on_close(s, price, e, mins):
                    closed.append((s["id"], price, mins))

                async def on_lock(s, price, e, mins):
                    locked.append((s["id"], s["tp1"], mins))
                eng = SignalEngine(db, None, "combo", 100, 200, "UTC", None, None)
                eng.on_news_close, eng.on_news_lock = on_close, on_lock
                eng.prop_news_re = _re.compile(r"non-farm|\bcpi\b|federal funds rate|fomc statement", _re.I)
                # SELL от 3707, стоп 3727 (риск $20): при 3645 прибыль 3.1R — закрыть
                big = await db.add_signal("combo", -1, 3707.0, 3727.0, 3627.0, 3687.0, 0.5)
                # SELL от 3655, стоп 3675: при 3645 прибыль 0.5R — половину и безубыток
                small = await db.add_signal("combo", -1, 3655.0, 3675.0, 3595.0, 3635.0, 0.5)
                # BUY от 3650 в минусе — не трогаем
                loss = await db.add_signal("combo", 1, 3650.0, 3630.0, 3710.0, 3670.0, 0.5)
                prop = await db.add_signal("combo", -1, 3700.0, 3720.0, 3640.0, prop_only=True)
                m = lambda x: t0 + pd.Timedelta(minutes=x)  # noqa: E731
                self.assertEqual(await eng.news_guard_check(m(-29), 3645.0), 0)   # выключено
                eng.news_guard_min = 30
                self.assertEqual(await eng.news_guard_check(m(-45), 3645.0), 0)   # рано
                self.assertEqual(await eng.news_guard_check(m(-29), 3645.0), 2)
                self.assertEqual(closed, [(big, 3645.0, 29)])
                self.assertEqual(locked, [(small, 3645.0, 29)])
                self.assertEqual(await eng.news_guard_check(m(-20), 3640.0), 0)   # уже сделано
                rows = {r["id"]: r for r in await db.last_signals(10)}
                self.assertEqual(rows[big]["status"], "news")
                self.assertAlmostEqual(signal_pips(rows[big]), 620)
                self.assertTrue(rows[small]["part_at"])
                self.assertEqual(rows[small]["tp1"], 3645.0)
                self.assertEqual(rows[loss]["status"], "open")
                self.assertFalse(rows[loss]["part_at"])
                self.assertIn(prop, {s["id"] for s in await db.open_signals()})
                self.assertEqual(await eng.news_guard_check(m(1), 3640.0), 0)     # новость вышла — поздно
                # новых входов нет с −30 до +15 мин
                self.assertIsNotNone(await eng.top_news(m(-30), eng.news_guard_min))
                self.assertIsNotNone(await eng.top_news(m(14), eng.news_guard_min))
                self.assertIsNone(await eng.top_news(m(15), eng.news_guard_min))
                self.assertIsNone(await eng.top_news(m(-31), eng.news_guard_min))
                self.assertIsNone(await eng.top_news(t0 + pd.Timedelta(days=6, minutes=-10), eng.news_guard_min))
                await db.close()
        run(go())


class OppositeSignalTests(unittest.TestCase):
    def test_no_opposite_signal_while_trade_open(self):
        """Пока открыта сделка BUY, другая стратегия не даёт SELL (и наоборот); второй сигнал в ту же
        сторону на той же свече тоже не даём — это была бы одна сделка с двойным риском."""
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []

                async def on_signal(s):
                    sent.append(s)

                async def on_close(s, status, price):
                    pass

                df = m5_frame(days=6, start="2025-03-03 00:00")
                prov = Replay(df, start=600)
                eng = SignalEngine(db, prov, "squeeze,donchian,fvg_m15", 1000, 2000, "UTC", on_signal, on_close)
                want = {"squeeze": 1, "donchian": -1, "fvg_m15": 1}

                async def direction(df_, now_, st=None):
                    return want[st.key]
                eng.direction = direction
                t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                await eng.tick(now=t)          # первый запуск: только запоминаем свечу
                prov.step(3)
                t += pd.Timedelta(minutes=15)
                await eng.tick(now=t)
                self.assertEqual([s.direction for s in sent], [1], "SELL против BUY и дубль BUY не должны прийти")
                await db.close()
        run(go())


class AtrStopTests(unittest.TestCase):
    def test_sl_tp_by_atr(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                eng = SignalEngine(db, Replay(m5_frame()), "squeeze", 100, 200, "UTC", None, None)
                df = m5_frame(days=2)
                self.assertEqual(eng.sl_tp_pips(df), (100, 200))       # ATR выключен — фиксированные
                eng.sl_atr, eng.tp_atr, eng.sl_min_pips = 2, 3, 10
                df = df.assign(high=df.close + 5, low=df.close - 5)    # ход свечи ~10 $ = 100 пипсов
                sl, tp = eng.sl_tp_pips(df)
                self.assertAlmostEqual(sl, 200, delta=20)
                self.assertEqual(tp, round(sl * 1.5 / 10) * 10)
                eng.sl_min_pips = 500
                self.assertEqual(eng.sl_tp_pips(df)[0], 500)          # не меньше минимума
                await db.close()
        run(go())


class BreakingNewsTests(unittest.TestCase):
    def _engine(self, db, prov, sent, keys="squeeze"):
        async def on_signal(s):
            sent.append(s)

        async def on_close(s, status, price):
            pass
        return SignalEngine(db, prov, keys, 1000, 2000, "UTC", on_signal, on_close)

    def test_strong_news_gives_signal_and_blocks_opposite(self):
        """Сильная срочная новость: сигнал «news» в её сторону с половинным лотом, стратегии против — нет."""
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []
                df = m5_frame(days=6, start="2025-03-03 00:00")
                prov = Replay(df, start=600)
                eng = self._engine(db, prov, sent)
                calls = []

                async def breaking(market):
                    calls.append(market)
                    return {"bias": "bullish", "strength": "strong", "reason": "удар по Ирану",
                            "headlines": ["Missile strike"]}
                eng.news_breaking, eng.news_signal_every, eng.news_signal_size = breaking, 120, 0.5

                async def direction(df_, now_, st=None):
                    return -1                                   # стратегия хочет SELL
                eng.direction = direction
                t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                await eng.tick(now=t)
                self.assertEqual(len(calls), 1)
                self.assertEqual([(s.key, s.direction, s.size) for s in sent], [("news", 1, 0.5)])
                self.assertIn("удар по Ирану", sent[0].text)
                prov.step(3)
                t += pd.Timedelta(minutes=15)
                await eng.tick(now=t)                           # следующая свеча: стратегия хочет SELL
                self.assertEqual([s.key for s in sent], ["news"], "SELL против новости не должен прийти")
                self.assertIsNotNone(eng.breaking_against(-1, t))
                self.assertIsNone(eng.breaking_against(-1, t + pd.Timedelta(hours=2)))
                await db.close()
        run(go())

    def test_weak_news_changes_nothing(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []
                df = m5_frame(days=6, start="2025-03-03 00:00")
                prov = Replay(df, start=600)
                eng = self._engine(db, prov, sent)

                async def breaking(market):
                    return {"bias": "bearish", "strength": "moderate", "reason": "", "headlines": []}
                eng.news_breaking, eng.news_signal_every = breaking, 120
                t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                await eng.tick(now=t)
                self.assertEqual(sent, [])
                self.assertIsNone(eng.breaking)
                await db.close()
        run(go())


class SizeCapTests(unittest.TestCase):
    def test_lot_multiplier_capped(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []

                async def on_signal(s):
                    sent.append(s)
                df = m5_frame(days=6, start="2025-03-03 00:00")
                prov = Replay(df, start=600)
                eng = SignalEngine(db, prov, "squeeze", 1000, 2000, "UTC", on_signal, None)
                eng.strategy_risk = {"squeeze": 1.5}
                eng.confluence_min, eng.confluence_single, eng.confluence_strong = 60, 1.5, 1.5
                eng.size_cap = 1.5

                async def direction(df_, now_, st=None):
                    return 1
                eng.direction = direction
                t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                await eng.tick(now=t)
                prov.step(3)
                await eng.tick(now=t + pd.Timedelta(minutes=15))
                self.assertEqual([s.size for s in sent], [1.5])      # 1.5 × 1.5 = 2.25 → потолок 1.5
                await db.close()
        run(go())


class ConfirmSizeTests(unittest.TestCase):
    def test_lot_bigger_when_same_side_trade_in_profit(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                sent = []

                async def on_signal(s):
                    sent.append(s)
                df = m5_frame(days=6, start="2025-03-03 00:00")
                prov = Replay(df, start=600)
                eng = SignalEngine(db, prov, "squeeze", 1000, 2000, "UTC", on_signal, None)
                eng.confirm_size, eng.confirm_r, eng.size_cap = 1.5, 1.0, 1.5
                px = float(df.close.iloc[prov.pos - 1])
                # открытая покупка другой стратегии: вход на 20 ниже цены, стоп ещё на 10 ниже → в прибыли 2R
                await db.add_signal("amd", 1, px - 20, px - 30, px + 50, None, 0.0)
                self.assertTrue(await eng.confirmed(1, px))
                self.assertFalse(await eng.confirmed(-1, px))
                self.assertFalse(await eng.confirmed(1, px - 15))   # в прибыли 0.5R — мало

                async def direction(df_, now_, st=None):
                    return 1
                eng.direction = direction
                t = (df.index[prov.pos - 1] + pd.Timedelta(minutes=5)).tz_localize("UTC")
                await eng.tick(now=t)
                prov.step(3)
                await eng.tick(now=t + pd.Timedelta(minutes=15))
                self.assertEqual([s.size for s in sent], [1.5])
                await db.close()
        run(go())


class BreakingFeedTests(unittest.TestCase):
    def test_only_new_headlines_go_to_claude(self):
        import time as _t
        from goldbot.news import NewsService

        async def go():
            ns = NewsService(("a",), "m")
            feed = [{"title": "Gold rises on Fed", "summary": "", "ts": _t.time() - 60}]
            asked = []

            async def fetch_all(feeds):
                return list(feed)

            async def ask(items, market, system=None):
                asked.append([i["title"] for i in items])
                return {"bias": "bullish", "strength": "strong", "reason": "x"}
            ns._fetch_all, ns._ask_bias = fetch_all, ask
            self.assertIsNone(await ns.breaking())             # первый раз только запоминаем
            self.assertIsNone(await ns.breaking())             # нового нет
            feed.insert(0, {"title": "Missile attack on Israel", "summary": "", "ts": _t.time()})
            r = await ns.breaking()
            self.assertEqual(asked, [["Missile attack on Israel"]])
            self.assertEqual(r["headlines"], ["Missile attack on Israel"])
        from unittest import mock
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test"}):
            run(go())


class ReentryTests(unittest.TestCase):
    def test_reentry_after_stop_hunt(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                eng = SignalEngine(db, Replay(m5_frame()), "squeeze,donchian", 1000, 2000, "UTC", None, None)
                eng.enable_reentry(2)
                self.assertEqual([s.key for s in eng.strategies], ["squeeze", "donchian", "re"])
                stop_t = pd.Timestamp("2026-12-01 00:07", tz="UTC")
                eng._note_reentry({"id": 1, "strategy": "squeeze", "direction": -1, "sl": 3624.0}, stop_t)
                eng._note_reentry({"id": 2, "strategy": "news", "direction": -1, "sl": 3624.0}, stop_t)
                self.assertEqual(len(eng.reentry_pending), 1)        # после сделки по новости — нет

                def bars(start, close):
                    return pd.DataFrame({"open": [3620.0], "high": [3626.0], "low": [3610.0], "close": [close]},
                                        index=[pd.Timestamp(start)])
                self.assertEqual(eng.reentry_direction(bars("2026-12-01 00:00", 3625.0)), 0)   # закрылась выше стопа
                self.assertEqual(eng.reentry_direction(bars("2026-12-01 00:15", 3612.0)), -1)  # вернулась — SELL
                self.assertEqual(eng.reentry_pending, [])
                eng._note_reentry({"id": 3, "strategy": "squeeze", "direction": -1, "sl": 3624.0}, stop_t)
                self.assertEqual(eng.reentry_direction(bars("2026-12-01 00:45", 3612.0)), 0)   # окно 30 мин прошло
                self.assertEqual(eng.reentry_pending, [])
                await db.close()
        run(go())
