"""Фильтр «стена объёма впереди» на проп-счетах (10.12.2026): симуляция FundedNext как в боте после PR 127
(стоп и тейк 4 ATR, открытые ≤ 2.5 %, вес по стратегиям, стоп дня в минусе, у 2-Step риск ×0.25 с −4 %).

    python scripts/volprofile_prop_research.py
"""
from __future__ import annotations
import dataclasses
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import prop_hole_research as H  # noqa: E402
from goldbot.data import load_mt5_csv, resample  # noqa: E402
from goldbot.volume_profile import profile_levels, wall_ahead  # noqa: E402

C, S, B = H.C, H.S, H.B
CFG = dataclasses.replace(S.BASE, dd_cut=4, dd_mult=0.25)


def m15(mirror):
    m5 = load_mt5_csv()
    if mirror:
        k = 2 * m5.close.mean()
        m5 = m5.assign(open=k - m5.open, high=k - m5.low, low=k - m5.high, close=k - m5.close)
    return resample(m5, "15min")


def filtered(D, df, lb=5, dist=1.0):
    poc, _, _ = profile_levels(df, "1D", lb)
    up, dn = wall_ahead(df, [poc], dist)
    sig = {k: np.where(((s == 1) & ~up) | ((s == -1) & ~dn), s, 0).astype(np.int8) for k, s in D["sig"].items()}
    return {**D, "sig": sig}


def row(name, D, DM):
    cells = []
    for plan in ("2step1", "2step2", "1step"):
        s = C.summary(D, C.PLANS[plan], CFG, B._ST)
        cells.append(f"{s['pass']:.0f}% / {s['fail']:.1f}% / {s['days']:.0f} дн.")
    for a, z in ((None, "2025-07-01"), ("2025-07-01", None)):
        s = C.summary(D, C.PLANS["2step1"], CFG, C.starts(D, since=a, until=z))
        cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    s = C.summary(D, C.PLANS["2step1"], dataclasses.replace(CFG, cost_r=0.05), B._ST)
    cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    s = C.summary(DM, C.PLANS["2step1"], CFG, C.starts(DM))
    cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    print(f"| {name} | " + " | ".join(cells) + " |", flush=True)


if __name__ == "__main__":
    df, dfm = m15(False), m15(True)
    assert len(df) == len(H.D["idx"])
    print("| Вариант | 2-Step этап 1 (успех / провал / дни) | этап 2 | 1-Step | до 07.25 (провал / дни) | после 07.25 "
          "| стресс 0.05R | зеркало |\n|---|---|---|---|---|---|---|---|")
    row("**как в боте**", H.D, H.DM)
    for lb, dist in ((5, 1.0), (5, 0.75), (3, 1.0), (5, 0.5)):
        row(f"+ стена {lb} дн. ближе {dist} ATR", filtered(H.D, df, lb, dist), filtered(H.DM, dfm, lb, dist))
