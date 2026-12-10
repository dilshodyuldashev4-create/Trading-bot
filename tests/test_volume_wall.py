"""«Стена объёма» впереди по ходу сделки (reports/volprofile_research.md)."""
import asyncio
import unittest

import numpy as np
import pandas as pd

from goldbot.config import Config
from goldbot.engine import SignalEngine
from goldbot.volume_profile import profile_levels, wall_blocks


def days(close_now: float, wall: float = 2010.0, n_days: int = 6) -> pd.DataFrame:
    """n_days дней M15: цена ходит 2000–2020, у wall объём в 20 раз больше; последняя свеча закрылась у close_now."""
    idx = pd.date_range("2025-03-03", periods=96 * n_days, freq="15min")
    close = 2000 + (np.arange(len(idx)) % 41) * 0.5          # пила 2000 … 2020
    vol = np.where(np.abs(close - wall) < 0.6, 2000.0, 100.0)
    close[-1] = close_now
    return pd.DataFrame({"open": close, "high": close + 0.5, "low": close - 0.5, "close": close, "volume": vol},
                        index=idx)


class VolumeWallTests(unittest.TestCase):
    def test_poc_is_heavy_level(self):
        poc, vah, val = profile_levels(days(2005.0), "1D", 5)
        self.assertTrue(np.isnan(poc[0]))                       # в первый день прошлых дней нет
        self.assertAlmostEqual(poc[-1], 2010.0, delta=0.6)
        self.assertLess(val[-1], poc[-1]); self.assertGreater(vah[-1], poc[-1])

    def test_blocks_only_towards_wall(self):
        df = days(2009.6)                                        # ATR ≈ 1 $, стена на 0.4–0.9 $ выше
        self.assertIsNotNone(wall_blocks(df, 1))                 # покупка упирается в стену
        self.assertIsNone(wall_blocks(df, -1))                   # продажа уходит от неё
        df = days(2010.9)                                        # стена ниже — мешает продаже
        self.assertIsNone(wall_blocks(df, 1))
        self.assertIsNotNone(wall_blocks(df, -1))
        self.assertIsNone(wall_blocks(days(2004.0), 1))          # далеко — не мешает

    def test_no_volume_or_off(self):
        df = days(2009.6)
        self.assertIsNone(wall_blocks(df.assign(volume=0.0), 1))
        self.assertIsNone(wall_blocks(df.drop(columns="volume"), 1))
        self.assertIsNone(wall_blocks(df, 1, days=0))
        self.assertIsNone(wall_blocks(df.iloc[-10:], 1))

    def test_engine_volume_wall(self):
        eng = SignalEngine(None, None, "all", 100, 300, "UTC", None, None)
        now = pd.Timestamp("2025-03-09 01:00", tz="UTC")
        cache = {"15min": days(2009.6)}
        self.assertIsNone(asyncio.run(eng.volume_wall(now, cache, 1)))   # выключено по умолчанию
        eng.wall_days, eng.wall_atr = 5, 1.0
        self.assertIsNotNone(asyncio.run(eng.volume_wall(now, cache, 1)))
        self.assertIsNone(asyncio.run(eng.volume_wall(now, cache, -1)))

    def test_config_default(self):
        c = Config()
        self.assertEqual((c.volume_wall_days, c.volume_wall_atr), (5, 1.0))


if __name__ == "__main__":
    unittest.main()
