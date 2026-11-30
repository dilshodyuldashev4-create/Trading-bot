"""Как поднять долю прибыльных проп-сделок и что это делает с прибылью и челленджем (XAUUSD 02.2024–08.2026).

Правила как в боте (prop_tp_buffer_research.py: 10 стратегий, без встречных, стоп дня после первого SL).
Варианты: тейк ближе (1.0–1.2R), безубыток после +1R, фиксация 50 % на +1R + безубыток, стоп шире при том же
тейке в $, без самых слабых стратегий. «Прибыльных» — сделки с результатом > 0; «без убытка» — ≥ 0 (с безубытком).

    python scripts/prop_winrate_research.py
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import prop_tp_buffer_research as B  # noqa: E402
from prop_tp_buffer_research import C, KEYS10, PROP  # noqa: E402
from goldbot.data import PIP  # noqa: E402


def stream(D, keys=KEYS10, tp_r=1.5, be_r=0.0, part_r=0.0, part=0.5, cost_r=0.0, since=None, until=None):
    """Сделки проп-потока: список (стратегия, R). Риск 1R на сделку (стоп D['sl'])."""
    o, h, l, spr, sl_a, idx, day = (D[k] for k in ("o", "h", "l", "spr", "sl", "idx", "day"))
    lo = np.searchsorted(idx, pd.Timestamp(since or "2024-02-01"))
    hi = np.searchsorted(idx, pd.Timestamp(until)) if until else len(o) - 1
    sigs = [(k, D["sig"][k]) for k in keys]
    open_tr, out = [], []
    cur, dsl = None, 0
    for i in range(lo, hi):
        if day[i] != cur:
            cur, dsl = day[i], 0
        still = []
        for t in open_tr:
            d = t["d"]
            bad = l[i] if d == 1 else h[i] + spr[i]
            good = h[i] if d == 1 else l[i] + spr[i]
            if (bad <= t["sl"]) if d == 1 else (bad >= t["sl"]):
                r = t["got"] + t["w"] * (t["sl"] - t["e"]) * d / t["dist"] - cost_r
                out.append((t["k"], r))
                if r < 0 and day[i] == t["day"]:
                    dsl += 1
                continue
            if (good >= t["tp"]) if d == 1 else (good <= t["tp"]):
                out.append((t["k"], t["got"] + t["w"] * (t["tp"] - t["e"]) * d / t["dist"] - cost_r))
                continue
            if part_r and not t["be"] and (good - t["e"]) * d >= part_r * t["dist"]:
                t["got"] += part * part_r
                t["w"] -= part
                t["sl"], t["be"] = t["e"] + d * spr[i], True
            if be_r and not t["be"] and (good - t["e"]) * d >= be_r * t["dist"]:
                t["sl"], t["be"] = t["e"] + d * spr[i], True
            still.append(t)
        open_tr = still
        if dsl >= 1:
            continue
        ks = {t["k"] for t in open_tr}
        dirs = {t["d"] for t in open_tr}
        fresh = set()
        for k, s in sigs:
            d = int(s[i])
            if d == 0 or k in ks or -d in dirs or d in fresh:
                continue
            e = o[i + 1] + (spr[i + 1] if d == 1 else 0.0)
            dist = sl_a[i] * PIP
            open_tr.append(dict(k=k, d=d, e=e, dist=dist, sl=e - d * dist, tp=e + d * tp_r * dist,
                                day=day[i], be=False, got=0.0, w=1.0))
            ks.add(k)
            dirs.add(d)
            fresh.add(d)
    return out


def stats(tr):
    r = np.array([x for _, x in tr], dtype=float)
    eq = np.cumsum(r)
    dd = float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq))
    return (f"{len(r)} | **{100 * np.mean(r > 1e-9):.0f}%** | {100 * np.mean(r > -0.05):.0f}% | {r.mean():+.3f}R | "
            f"{r.sum():+.0f}R | {dd:.0f}R")


def with_sl(D, mult):
    """Стоп шире в mult раз (тейк в R задаётся отдельно)."""
    return D if mult == 1 else {**D, "sl": D["sl"] * mult}


# (название, стратегии, тейк R, безубыток R, фиксация R, множитель стопа)
V = [("**как сейчас: тейк 1.5R**", KEYS10, 1.5, 0, 0, 1),
     ("тейк 1.2R", KEYS10, 1.2, 0, 0, 1),
     ("тейк 1.0R", KEYS10, 1.0, 0, 0, 1),
     ("безубыток после +1R, тейк 1.5R", KEYS10, 1.5, 1.0, 0, 1),
     ("безубыток после +0.7R, тейк 1.5R", KEYS10, 1.5, 0.7, 0, 1),
     ("50 % на +1R, безубыток, тейк 1.5R", KEYS10, 1.5, 0, 1.0, 1),
     ("50 % на +1R, безубыток, тейк 2R", KEYS10, 2.0, 0, 1.0, 1),
     ("50 % на +0.7R, безубыток, тейк 1.5R", KEYS10, 1.5, 0, 0.7, 1),
     ("стоп ×1.25, тейк тот же в $ (1.2R)", KEYS10, 1.2, 0, 0, 1.25),
     ("стоп ×1.5, тейк тот же в $ (1.0R)", KEYS10, 1.0, 0, 0, 1.5)] + [
    (f"стоп ×{m:g}, тейк {t:g}R" + (" ✅" if (m, t) == (2.0, 1.0) else ""), KEYS10, t, 0, 0, m)
    for m, t in ((1.35, 1.5 / 1.35), (1.5, 1.2), (1.5, 0.8), (1.75, 1.5 / 1.75), (1.75, 1.0), (2.0, 0.75),
                 (2.0, 0.9), (2.0, 1.0), (2.25, 0.75), (2.5, 0.6), (2.5, 0.8))]


def _per_strategy():
    tr = stream(B._DS[False])
    rows = ["| Стратегия | Сделок | Прибыльных | Без убытка | R/сделку | Итог | Просадка |", "|---|---|---|---|---|---|---|"]
    for k in KEYS10:
        rows.append(f"| {k} | " + stats([x for x in tr if x[0] == k]) + " |")
    return "\n".join(rows)


def _row(v):
    name, keys, tp, be, part, m = v
    D, Dm = with_sl(B._DS[False], m), with_sl(B._DS[True], m)
    kw = dict(keys=keys, tp_r=tp, be_r=be, part_r=part)
    cells = [stats(stream(D, **kw))]
    for a, z in (("2024-02-01", "2025-07-01"), ("2025-07-01", None)):
        cells.append(f"{sum(x for _, x in stream(D, since=a, until=z, **kw)):+.0f}R")
    cells.append(f"{sum(x for _, x in stream(D, cost_r=0.1, **kw)):+.0f}R")
    cells.append(f"{sum(x for _, x in stream(Dm, **kw)):+.0f}R")
    C.TPB = (tp, 0.0)
    cfg = dataclasses.replace(PROP, keys=keys, be_r=be, part_r=part)
    s1 = C.summary(D, C.PLANS["2step1"], cfg, B._ST)
    s3 = C.summary(D, C.PLANS["1step"], cfg, B._ST)
    lost, _, med = C.funded(D, cfg, B._ST, 90)
    cells += [f"{s1['pass']:.0f}% / {s1['fail']:.1f}% / {s1['days']:.0f} дн. (за 30 дн. {s1['p30']:.0f}%)",
              f"{s3['pass']:.0f}% / {s3['fail']:.1f}% / {s3['days']:.0f} дн.", f"{lost:.1f}% / {med:+.1f}%"]
    return f"| {name} | " + " | ".join(cells) + " |"


if __name__ == "__main__":
    from multiprocessing import Pool
    print("## Проп-поток по стратегиям (тейк 1.5R)\n")
    print(_per_strategy())
    print("\n## Варианты\n")
    print("| Вариант | Сделок | Прибыльных | Без убытка | R/сделку | Итог | Просадка | до 07.25 | после 07.25 | стресс +0.1R | зеркало "
          "| 2-Step этап 1 | 1-Step | Финансируемый 90 дн. |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    with Pool() as p:
        for row in p.imap(_row, V):
            print(row, flush=True)
