import unittest

import numpy as np
import pandas as pd

from goldbot.backtest import run_backtest
from goldbot.strategies.sessions import asian_range_breakout, bank_manipulation, silver_bullet
from goldbot.strategies.xadz import xadz_signals


def make_df(prices, start="2025-03-10 00:00", freq="15min", spread=0.0):
    idx = pd.date_range(start, periods=len(prices), freq=freq)
    p = np.asarray(prices, dtype=float)
    return pd.DataFrame({"open": p, "high": p + 0.5, "low": p - 0.5, "close": p,
                         "volume": 1.0, "spread": spread}, index=idx)


class BacktestTests(unittest.TestCase):
    def test_tp_and_sl(self):
        df = make_df([100] * 5 + [100 + i for i in range(1, 40)])
        sig = np.zeros(len(df), dtype=np.int8)
        sig[3] = 1
        r = run_backtest(df, sig, sl_pips=30, tp_pips=60)
        self.assertEqual((r.n, r.wins, r.total_pips), (1, 1, 60))
        sig[3] = -1
        r = run_backtest(df, sig, sl_pips=30, tp_pips=60)
        self.assertEqual((r.n, r.wins, r.total_pips), (1, 0, -30))

    def test_both_hit_counts_as_loss(self):
        df = make_df([100] * 10)
        df.iloc[5, df.columns.get_loc("high")] = 110
        df.iloc[5, df.columns.get_loc("low")] = 90
        sig = np.zeros(len(df), dtype=np.int8)
        sig[2] = 1
        self.assertEqual(run_backtest(df, sig, 30, 60).trades[0].result, "SL")


class StrategyTests(unittest.TestCase):
    def test_xadz_alternates(self):
        p = list(np.linspace(100, 50, 300)) + list(np.linspace(50, 150, 600)) + list(np.linspace(150, 60, 600))
        sig = xadz_signals(make_df(p), chan_len=190)
        flips = sig[sig != 0]
        self.assertTrue(len(flips) >= 2)
        self.assertTrue(all(a != b for a, b in zip(flips, flips[1:])))

    def test_asian_breakout_once_per_day(self):
        # 10.03.2025 Лондон = UTC (до перехода на летнее время)
        p = [100.0] * 28 + [100.0 + i for i in range(1, 30)]  # 00:00–07:00 флэт, потом рост
        sig = asian_range_breakout(make_df(p))
        self.assertEqual(int((sig != 0).sum()), 1)
        self.assertEqual(int(sig[sig != 0][0]), 1)

    def test_silver_bullet_window(self):
        df = make_df([100.0] * 96, start="2025-03-12 00:00")  # NY = UTC-4 после 9 марта
        # бычий FVG на 14:15 UTC = 10:15 NY
        i = df.index.get_loc(pd.Timestamp("2025-03-12 14:15"))
        df.iloc[i, df.columns.get_loc("low")] = 102
        df.iloc[i, df.columns.get_loc("close")] = 103
        sig = silver_bullet(df)
        self.assertEqual(int(sig[i]), 1)
        self.assertEqual(int((sig != 0).sum()), 1)


if __name__ == "__main__":
    unittest.main()


class DailyTrendTests(unittest.TestCase):
    def test_daily_trend_side_uses_closed_days_only(self):
        from goldbot.live_strategy import daily_trend_side
        idx = pd.date_range("2025-01-01", periods=80, freq="1D")
        up = pd.DataFrame({"close": np.linspace(2000, 2800, 80)}, index=idx)
        now = pd.Timestamp("2025-03-21 10:00", tz="UTC")       # 80-й день ещё не закрыт
        self.assertEqual(daily_trend_side(up, now), 1)
        down = up.copy()
        down["close"] = down["close"].to_numpy()[::-1]
        self.assertEqual(daily_trend_side(down, now), -1)
        # резкий провал в текущий (незакрытый) день тренд не меняет
        spike = up.copy()
        spike.iloc[-1, 0] = 100
        self.assertEqual(daily_trend_side(spike, now), 1)

    def test_research_trend_filter(self):
        from goldbot.strategies.research import htf_trend, with_trend
        df = make_df(np.linspace(100, 300, 96 * 70), start="2025-01-01 00:00")
        tr = htf_trend(df, "1D", 50)
        self.assertEqual(int(tr[-1]), 1)
        sig = np.zeros(len(df), dtype=np.int8)
        sig[-10], sig[-5] = 1, -1
        out = with_trend(lambda _: sig)(df)
        self.assertEqual((int(out[-10]), int(out[-5])), (1, 0))


class BankManipulationTests(unittest.TestCase):
    def test_london_sweeps_high_then_ny_pullback(self):
        # 10.03.2025, Лондон = UTC: Азия 00–07 в диапазоне 100±0.5, Лондон выносит хай (105), Нью-Йорк возвращается в диапазон
        p = [100] * 28 + [105] * 4 + [102] * 16 + [100] * 20 + [100] * 28
        df = make_df(p)
        follow, classic = bank_manipulation(df), bank_manipulation(df, follow=False)
        i = int(np.flatnonzero(follow)[0])
        self.assertEqual(follow[i], 1)       # по направлению лондонского выноса
        self.assertEqual(classic[i], -1)     # классика: разворот
        self.assertEqual(df.index[i].hour, 12)
        self.assertEqual(np.count_nonzero(follow), 1)

    def test_both_sides_swept_no_signal(self):
        p = [100] * 28 + [105] * 4 + [95] * 4 + [100] * 40
        self.assertEqual(np.count_nonzero(bank_manipulation(make_df(p))), 0)


class NewStrategiesTests(unittest.TestCase):
    """Пробой Азии до 16:00 Лондона и Дончиан 100 H1 (reports/indicator_research.md)."""

    def test_donchian_h1_signal_on_hour_close_only(self):
        from goldbot.strategies.popular import donchian_h1
        # 110 часов в боковике, затем рост: пробой максимума последних 100 часов
        prices = [100.0] * (110 * 4) + [100 + i for i in range(1, 13)]
        df = make_df(prices)
        sig = donchian_h1(df)
        hits = np.flatnonzero(sig)
        self.assertEqual(len(hits), 1)
        self.assertEqual(sig[hits[0]], 1)
        self.assertEqual(df.index[hits[0]].minute, 45)   # свеча M15, которой закрывается час
        # тот же сигнал, когда это последняя свеча (как в боте), и нет сигнала по незакрытому часу
        self.assertEqual(donchian_h1(df.iloc[:hits[0] + 1])[-1], 1)
        for k in range(1, 4):
            self.assertEqual(donchian_h1(df.iloc[:hits[0] + 1 - k])[-1], 0)

    def test_asia_breakout_until_16_london(self):
        from goldbot.strategies.sessions import asian_breakout_day
        # зима: Лондон = UTC. Азия 00–07 в диапазоне, пробой вверх в 14:00 — после окна старой стратегии (11:00)
        n = 15 * 4
        prices = [100.0] * (14 * 4) + [103.0] * (n - 14 * 4)
        df = make_df(prices, start="2025-01-13 00:00")
        sig = asian_breakout_day(df)
        self.assertEqual(sig[14 * 4], 1)
        self.assertEqual(int(np.abs(sig).sum()), 1)          # один сигнал в день
        self.assertEqual(int(np.abs(asian_range_breakout(df)).sum()), 0)

    def test_portfolio_has_new_strategies(self):
        from goldbot.live_strategy import PORTFOLIO, STRATEGIES
        self.assertIn("asia", PORTFOLIO)
        self.assertIn("donchian_h1", PORTFOLIO)
        self.assertTrue(STRATEGIES["donchian_h1"].daily_trend)
        self.assertFalse(STRATEGIES["asia"].daily_trend)

    def test_days_breakout(self):
        from goldbot.live_strategy import PORTFOLIO, STRATEGIES
        from goldbot.strategies.popular import days_breakout
        # 6 дней боковика 99.5–100.5, на 7-й день рост выше максимума 5 дней: один сигнал BUY в этот день
        prices = [100.0] * (6 * 96) + [100.0] * 40 + [102.0] * 56
        df = make_df(prices, start="2025-01-06 00:00")
        sig = days_breakout(df)
        self.assertEqual(int(np.abs(sig).sum()), 1)
        self.assertEqual(sig[6 * 96 + 40], 1)
        self.assertIn("days5", PORTFOLIO)
        self.assertTrue(STRATEGIES["days5"].daily_trend)

    def test_prev_day_rebound(self):
        from goldbot.engine import NO_PROP_KEYS
        from goldbot.live_strategy import PORTFOLIO, STRATEGIES
        from goldbot.strategies.popular import prev_day_rebound
        # вчера 99.5–100.5 (high/low = close ± 0.5); сегодня рост к 100.4, затем свеча до 100.9 с закрытием 100.2
        prices = [100.0] * 96 + [100.0] * 20 + [100.4] * 4
        df = make_df(prices, start="2025-01-06 00:00")
        i = len(df) - 2
        df.iloc[i, df.columns.get_loc("open")] = 100.4
        df.iloc[i, df.columns.get_loc("high")] = 100.9
        df.iloc[i, df.columns.get_loc("close")] = 100.2
        df.iloc[i + 1, df.columns.get_loc("open")] = 100.4
        df.iloc[i + 1, df.columns.get_loc("high")] = 100.9
        df.iloc[i + 1, df.columns.get_loc("close")] = 100.2
        sig = prev_day_rebound(df)
        self.assertEqual(sig[i], -1)                 # дошла до максимума вчера и закрылась ниже — SELL
        self.assertEqual(int(np.abs(sig).sum()), 1)  # второй такой же свечи сигнала нет: один за день
        self.assertEqual(int(np.abs(sig[:96]).sum()), 0)
        self.assertIn("pdl", PORTFOLIO)
        self.assertFalse(STRATEGIES["pdl"].daily_trend)
        self.assertIn("pdl", NO_PROP_KEYS)            # на проп-счета не идёт

    def test_double_fvg_h1(self):
        from goldbot.engine import NO_PROP_KEYS
        from goldbot.live_strategy import PORTFOLIO, STRATEGIES
        from goldbot.strategies.ifvg import double_fvg_h1
        # часы (open, high, low, close): ровно, свинг-лой 99.0, снятие с медвежьим FVG 97.5–98.5,
        # закрытие выше FVG, бычий FVG 97.8–98.2 → пересечение 97.8–98.2, возврат к 98.2 в 31-м часу
        hours = [(100, 100.5, 99.5, 100)] * 20 + [
            (100, 100.3, 99.0, 99.8), (99.8, 100.4, 99.6, 100.2), (100.2, 100.5, 99.7, 100.1),
            (100.1, 100.4, 99.6, 99.9), (99.9, 100.0, 98.5, 98.6), (98.6, 98.7, 97.0, 97.2),
            (97.2, 97.5, 96.8, 97.0), (97.0, 97.8, 96.9, 97.7), (97.7, 98.9, 97.6, 98.8),
            (98.8, 99.5, 98.2, 99.4), (99.4, 99.6, 99.0, 99.2), (99.2, 99.3, 98.0, 98.4)] + [(98.4, 98.8, 98.3, 98.5)] * 4
        rows = []
        for o, h, l, c in hours:  # 4 свечи M15 на час: к максимуму, к минимуму, к закрытию, закрытие
            m = (o + c) / 2
            rows += [(o, h, min(o, c), m), (m, max(o, c), l, m), (m, max(m, c), min(m, c), c), (c, c, c, c)]
        idx = pd.date_range("2025-03-10 00:00", periods=len(rows), freq="15min")
        df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx).assign(volume=1.0, spread=0.0)
        sig = double_fvg_h1(df)
        hit = np.nonzero(sig)[0]
        self.assertEqual(len(hit), 1)
        self.assertEqual(sig[hit[0]], 1)                 # BUY
        self.assertEqual(hit[0] // 4, 31)                # в часе возврата к пересечению FVG
        self.assertEqual(double_fvg_h1(df.iloc[:31 * 4]).sum(), 0)  # до возврата сигнала нет
        self.assertIn("fvg2_h1", PORTFOLIO)
        self.assertFalse(STRATEGIES["fvg2_h1"].daily_trend)
        self.assertIn("fvg2_h1", NO_PROP_KEYS)           # на проп-счета не идёт

    def test_flat_strategies(self):
        """kc_flat / st_flat: вход на закрытии часа и только во флэте (ADX H4 ниже порога)."""
        from goldbot.engine import NO_PROP_KEYS
        from goldbot.live_strategy import PORTFOLIO, STRATEGIES
        from goldbot.strategies.flat import h4_is_flat, keltner_flat, keltner_h1, stoch_flat, stoch_h1
        rng = np.random.default_rng(1)
        n = 4 * 24 * 60
        idx = pd.date_range("2025-03-03 00:00", periods=n, freq="15min")
        # боковик: синусоида с шумом — ADX низкий, цена ходит от края к краю
        c = 2000 + 8 * np.sin(np.arange(n) / 40) + rng.normal(0, 0.6, n).cumsum() * 0.05
        o = np.r_[c[0], c[:-1]]
        df = pd.DataFrame({"open": o, "high": np.maximum(o, c) + 0.4, "low": np.minimum(o, c) - 0.4, "close": c,
                           "volume": 1.0, "spread": 0.0}, index=idx)
        for raw, full in ((keltner_h1, keltner_flat), (stoch_h1, stoch_flat)):
            r, f = raw(df), full(df)
            hit = np.nonzero(r)[0]
            self.assertTrue(len(hit) > 0)
            self.assertTrue((idx[hit].minute == 45).all())        # только на свече M15, которой закрывается час
            self.assertTrue(np.isin(np.nonzero(f)[0], hit).all())  # флэт только убирает сигналы
            self.assertEqual(raw(df.iloc[:-1])[-1], 0)            # незакрытый час сигнала не даёт
        # тренд: цена растёт ровно — ADX высокий, флэта нет
        up = df.assign(open=df.open + np.arange(n) * 0.5, high=df.high + np.arange(n) * 0.5,
                       low=df.low + np.arange(n) * 0.5, close=df.close + np.arange(n) * 0.5)
        h4 = up.resample("4h", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
        self.assertFalse(h4_is_flat(h4, up.index[-1], 20))
        self.assertEqual(keltner_flat(up).sum() + abs(stoch_flat(up)).sum(), 0)
        for key in ("kc_flat", "st_flat"):
            self.assertIn(key, PORTFOLIO)
            self.assertIn(key, NO_PROP_KEYS)                         # на проп-счета не идут
            self.assertGreater(STRATEGIES[key].flat_adx, 0)
            self.assertFalse(STRATEGIES[key].daily_trend)

    def test_kama_h4_signal_on_h4_close_only(self):
        from goldbot.live_strategy import PORTFOLIO, STRATEGIES
        from goldbot.strategies.popular import kama_h4
        # 10 дней боковика, затем рост: BUY на свече M15, которой закрывается H4 (xx:45 при H4 с 00:00 UTC)
        prices = [100.0 + 0.3 * ((i // 4) % 2) for i in range(10 * 96)] + [100.0 + 0.05 * i for i in range(96)]
        df = make_df(prices, start="2025-01-06 00:00")
        sig = kama_h4(df)
        hits = np.flatnonzero(sig == 1)
        self.assertTrue(len(hits) >= 1)
        last = hits[-1]
        self.assertEqual(df.index[last].hour % 4, 3)
        self.assertEqual(df.index[last].minute, 45)
        # пока H4 не закрылась, сигнала нет
        for k in range(1, 4):
            self.assertEqual(kama_h4(df.iloc[:last + 1 - k])[-1], 0)
        self.assertEqual(kama_h4(df.iloc[:last + 1])[-1], 1)
        self.assertIn("kama_h4", PORTFOLIO)
        self.assertTrue(STRATEGIES["kama_h4"].daily_trend)

    def test_klinger_h4(self):
        from goldbot.live_strategy import PORTFOLIO, STRATEGIES
        from goldbot.strategies.popular import klinger_h4
        # боковик, затем рост на растущем объёме: BUY только на свече M15, которой закрывается H4
        prices = [100.0 + 0.3 * ((i // 16) % 2) for i in range(10 * 96)] + [100.0 + 0.05 * i for i in range(96)]
        df = make_df(prices, start="2025-01-06 00:00")
        df["volume"] = np.r_[np.full(10 * 96, 100.0), np.linspace(200, 600, 96)]
        sig = klinger_h4(df)
        hits = np.flatnonzero(sig == 1)
        self.assertTrue(len(hits) >= 1)
        last = hits[-1]
        self.assertEqual((df.index[last].hour % 4, df.index[last].minute), (3, 45))
        for k in range(1, 4):
            self.assertEqual(klinger_h4(df.iloc[:last + 1 - k])[-1], 0)
        # без объёма (источник свечей не отдаёт volume) сигналов нет
        self.assertEqual(int(np.abs(klinger_h4(df.assign(volume=0.0))).sum()), 0)
        self.assertIn("klinger_h4", PORTFOLIO)
        self.assertTrue(STRATEGIES["klinger_h4"].daily_trend)
