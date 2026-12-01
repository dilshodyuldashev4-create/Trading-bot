"""Ещё быстрее челлендж FundedNext: идеи поверх PR 100 (стоп и тейк по 4 ATR, открытые сделки ≤ 2.5 %).

Вес риска по стратегиям (выбран по первой половине истории, проверка — вторая), без слабой стратегии,
две сделки на стратегию, стоп дня только если день в минусе, риск 0.6–0.75 %.

    python scripts/prop_speed2_research.py
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import prop_speed_research as S  # noqa: E402
from prop_speed_research import B, C, D, DM  # noqa: E402

_txt = (Path(__file__).resolve().parent / "challenge_research.py").read_text()
_src = _txt[_txt.index("def attempt("):_txt.index("\ndef starts(")]
for a, b in (
        ("r = min(r, 2.8, 2.8 - open_risk,", "r = min(r, cfg.max_trade, OPEN_CAP - open_risk,"),
        ("tp_d = cfg.tp_r * dist if cfg.tp_r else tp_a[i] * PIP", "tp_d = TPB[0] * dist - TPB[1]"),
        ("if d == 0 or k in open_keys or -d in open_dirs or d in fresh:",
         "if d == 0 or sum(t['k'] == k for t in open_tr) >= MAXPER or (NO_OPP and -d in open_dirs) or d in fresh:"),
        ("            r = cfg.risk\n", "            r = cfg.risk * RW.get(k, 1.0)\n"),
        ("if halted or (cfg.day_losses and day_sl >= cfg.day_losses):",
         "if halted or (cfg.day_losses and day_sl >= cfg.day_losses and (not DAYNEG or bal < day_bal)):")):
    assert a in _src, a
    _src = _src.replace(a, b)
exec(_src, C.__dict__)
C.OPEN_CAP, C.RW, C.MAXPER, C.DAYNEG = 2.5, {}, 1, False

W_H1 = {"squeeze": 1.5, "days5": 1.5, "asia": 1.5, "kama_h4": 1.5, "amd": 1.5, "donchian": 0.6, "klinger_h4": 0.6}
NO_DON = tuple(k for k in S.BASE.keys if k != "donchian")

# (название, поля Cfg, RW, MAXPER, DAYNEG)
V = [("**как в боте (PR 100)**", {}, {}, 1, False),
     ("вес риска по стратегиям (×1.5 сильные, ×0.6 donchian и klinger_h4)", {}, W_H1, 1, False),
     ("donchian ×0.5", {}, {"donchian": 0.5}, 1, False),
     ("без donchian", dict(keys=NO_DON), {}, 1, False),
     ("2 сделки на стратегию", {}, {}, 2, False),
     ("стоп дня, только если день в минусе", {}, {}, 1, True),
     ("риск 0.6 %", dict(risk=0.6), {}, 1, False),
     ("риск 0.75 %", dict(risk=0.75), {}, 1, False),
     ("вес по стратегиям + 2 сделки на стратегию", {}, W_H1, 2, False),
     ("вес по стратегиям + стоп дня только в минусе", {}, W_H1, 1, True)]


def _row(v):
    name, kw, rw, mp, dn = v
    C.RW, C.MAXPER, C.DAYNEG = rw, mp, dn
    cfg = dataclasses.replace(S.BASE, **kw)
    cells = []
    for plan in ("2step1", "2step2", "1step"):
        s = C.summary(D, C.PLANS[plan], cfg, B._ST)
        cells.append(f"{s['pass']:.0f}% / {s['fail']:.1f}% / {s['days']:.0f} дн." +
                     (f" (30 дн.: {s['p30']:.0f}%)" if plan == "2step1" else ""))
    for a, z in ((None, "2025-07-01"), ("2025-07-01", None)):
        s = C.summary(D, C.PLANS["2step1"], cfg, C.starts(D, since=a, until=z))
        cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    s = C.summary(D, C.PLANS["2step1"], dataclasses.replace(cfg, cost_r=0.05), B._ST)
    cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    s = C.summary(DM, C.PLANS["2step1"], cfg, C.starts(DM))
    cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    lost, _, med = C.funded(D, cfg, B._ST, 90)
    cells.append(f"{lost:.1f}% / {med:+.1f}%")
    return f"| {name} | " + " | ".join(cells) + " |"


if __name__ == "__main__":
    from multiprocessing import Pool
    print("| Вариант | 2-Step этап 1 | 2-Step этап 2 | 1-Step | этап 1 до 07.25 (провал / дни) | после 07.25 | стресс 0.05R "
          "| зеркало | финансируемый 90 дн. |")
    print("|---|---|---|---|---|---|---|---|---|")
    with Pool() as p:
        for row in p.imap(_row, V):
            print(row, flush=True)
