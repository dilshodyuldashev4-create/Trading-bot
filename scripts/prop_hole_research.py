"""Почему проп-счёт «застревает» в минусе: защита «баланс ниже −2 % — риск ×0.25» (PROP_DD_PCT / PROP_DD_MULT).

Симуляция как в боте после PR 101 (стоп и тейк по 4 ATR, открытые ≤ 2.5 %, вес риска по стратегиям,
стоп дня только в минусе). Сравниваем варианты защиты: с обычного старта и со старта в яме −2.5 %.

    python scripts/prop_hole_research.py
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import prop_speed2_research as S2  # noqa: E402
from prop_speed_research import B, C, D, DM  # noqa: E402
import prop_speed_research as S  # noqa: E402

_src = S2._src.replace("    bal = 100.0\n", "    bal = START_BAL\n")
assert "START_BAL" in _src
exec(_src, C.__dict__)
C.OPEN_CAP, C.RW, C.MAXPER, C.DAYNEG, C.START_BAL = 2.5, S2.W_H1, 1, True, 100.0

V = [("**как в боте: −2 % → риск ×0.25**", dict(dd_cut=2, dd_mult=0.25)),
     ("−2 % → ×0.5", dict(dd_cut=2, dd_mult=0.5)),
     ("−3 % → ×0.5", dict(dd_cut=3, dd_mult=0.5)),
     ("−4 % → ×0.5", dict(dd_cut=4, dd_mult=0.5)),
     ("−5 % → ×0.5", dict(dd_cut=5, dd_mult=0.5)),
     ("−4 % → ×0.25", dict(dd_cut=4, dd_mult=0.25)),
     ("−3 % → ×0.25", dict(dd_cut=3, dd_mult=0.25)),
     ("без защиты", dict(dd_cut=0))]


def cell(s):
    return f"{s['pass']:.0f}% / {s['fail']:.1f}% / {s['days']:.0f} дн. (30 дн.: {s['p30']:.0f}%, 60: {s['p60']:.0f}%)"


def _row(v):
    name, kw = v
    cfg = dataclasses.replace(S.BASE, **kw)
    cells = []
    for start in (100.0, 97.5):
        C.START_BAL = start
        for plan in ("2step1", "1step") if start == 100.0 else ("2step1",):
            cells.append(cell(C.summary(D, C.PLANS[plan], cfg, B._ST)))
    C.START_BAL = 100.0
    s = C.summary(D, C.PLANS["2step1"], dataclasses.replace(cfg, cost_r=0.05), B._ST)
    cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    s = C.summary(DM, C.PLANS["2step1"], cfg, C.starts(DM))
    cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    return f"| {name} | " + " | ".join(cells) + " |"


if __name__ == "__main__":
    from multiprocessing import Pool
    print("| Защита | 2-Step этап 1 (пройдено / провал / медиана дней) | 1-Step | 2-Step этап 1 со старта −2.5 % "
          "| стресс 0.05R | зеркало |")
    print("|---|---|---|---|---|---|")
    with Pool() as p:
        for row in p.imap(_row, V):
            print(row, flush=True)
