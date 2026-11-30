"""Тейк проп-сигналов чуть ближе 1.5R: запас на разницу цен брокеров и недобор (XAUUSD 02.2024–08.2026).

Повод: проп-сигнал #96 (BUY 3673.84, SL 3652.84, TP 3705.34 = 1.5R) — у брокера пользователя максимум был ≈3704.1,
тейк не взят, цена ушла к стопу. Проверяем, что будет, если ставить тейк на 1.5R минус запас ($0.5 … $3)
или 1.3–1.45R, на тех же правилах, что в боте (10 стратегий, по одной сделке на стратегию, без встречных,
стоп дня после первого SL по полуночи FundedNext, «обе защиты» в челлендже).

1) Поток проп-сделок в R: доля прибыльных, R на сделку, итог, просадка; обе половины истории, стресс +0.1R,
   зеркальный график. «Недобор» — сделки, что подошли к тейку ближе чем на $2 и закрылись по стопу.
2) Челленджи FundedNext (challenge_research.attempt): 2-Step этап 1 / этап 2 / 1-Step / финансируемый 90 дней.

    python scripts/prop_tp_buffer_research.py
"""
from __future__ import annotations

import inspect
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import challenge_research as C  # noqa: E402
from goldbot.data import PIP, load_mt5_csv, resample  # noqa: E402
from goldbot.strategies.popular import days_breakout, donchian_h1, kama_h4, klinger_h4  # noqa: E402
from goldbot.strategies.research import htf_trend  # noqa: E402
from goldbot.strategies.sessions import asian_breakout_day  # noqa: E402

KEYS10 = ("squeeze", "donchian", "fvg_m15", "liq_m15", "amd", "asia", "donchian_h1", "days5", "kama_h4", "klinger_h4")

# тейк в attempt: 1.5R минус запас (TPB = (R, запас в $))
_src = inspect.getsource(C.attempt).replace(
    "tp_d = cfg.tp_r * dist if cfg.tp_r else tp_a[i] * PIP",
    "tp_d = TPB[0] * dist - TPB[1]")
_src = _src.replace("if d == 0 or k in open_keys or -d in open_dirs or d in fresh:",
                    "if d == 0 or k in open_keys or (NO_OPP and -d in open_dirs) or d in fresh:")
assert "TPB" in _src and "NO_OPP" in _src
exec(_src, C.__dict__)
C.TPB = (1.5, 0.0)
C.NO_OPP = True   # встречных сделок нет (как в боте после исправления)
PROP = C.Cfg(keys=KEYS10, day_losses=1, dd_cut=2, dd_mult=0.25)


def load(mirror: bool = False):
    D = C.load(mirror)
    m5 = load_mt5_csv()
    if mirror:
        k = 2 * m5.close.mean()
        m5 = m5.assign(open=k - m5.open, high=k - m5.low, low=k - m5.high, close=k - m5.close)
    df = resample(m5, "15min")
    tr = htf_trend(df, "1D", 50)
    D["sig"]["asia"] = np.asarray(asian_breakout_day(df), dtype=np.int8)
    for k, s in (("donchian_h1", donchian_h1(df)), ("days5", days_breakout(df, 5)),
                 ("kama_h4", kama_h4(df)), ("klinger_h4", klinger_h4(df))):
        D["sig"][k] = np.where(np.asarray(s) == tr, np.asarray(s), 0).astype(np.int8)
    ath = D["idx"].tz_localize("UTC").tz_convert("Europe/Athens").tz_localize(None).normalize()
    D["day"] = np.asarray(ath.asi8)   # день — по полуночи FundedNext, как в боте
    return D


def stream(D, tp_r=1.5, buf=0.0, cost_r=0.0, since=None, until=None, near=2.0, no_opp=True):
    """Сделки проп-потока (1R риска на сделку): список (R, недобор), недобор — до тейка не хватило < near $, итог — стоп."""
    o, h, l, spr, sl_a, idx, day = (D[k] for k in ("o", "h", "l", "spr", "sl", "idx", "day"))
    lo = np.searchsorted(idx, pd.Timestamp(since or "2024-02-01"))
    hi = np.searchsorted(idx, pd.Timestamp(until)) if until else len(o) - 1
    sigs = [(k, D["sig"][k]) for k in KEYS10]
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
                r = (t["sl"] - t["e"]) * d / t["dist"] - cost_r
                out.append((r, (t["tp"] - t["best"]) * d < near))
                if r < 0 and day[i] == t["day"]:
                    dsl += 1
                continue
            if (good >= t["tp"]) if d == 1 else (good <= t["tp"]):
                out.append(((t["tp"] - t["e"]) * d / t["dist"] - cost_r, False))
                continue
            t["best"] = max(t["best"], good) if d == 1 else min(t["best"], good)
            still.append(t)
        open_tr = still
        if dsl >= 1:
            continue
        keys = {t["k"] for t in open_tr}
        dirs = {t["d"] for t in open_tr}
        fresh = set()
        for k, s in sigs:
            d = int(s[i])
            if d == 0 or k in keys or (no_opp and -d in dirs) or d in fresh:
                continue
            e = o[i + 1] + (spr[i + 1] if d == 1 else 0.0)
            dist = sl_a[i] * PIP
            open_tr.append(dict(k=k, d=d, e=e, dist=dist, sl=e - d * dist, tp=e + d * (tp_r * dist - buf),
                                day=day[i], best=e))
            keys.add(k)
            dirs.add(d)
            fresh.add(d)
    return out


def stats(tr):
    r = np.array([x for x, _ in tr], dtype=float)
    eq = np.cumsum(r)
    dd = float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq))
    miss = sum(m for _, m in tr)
    return f"{len(r)} | {100 * np.mean(r > 0):.1f}% | {r.mean():+.3f}R | {r.sum():+.0f}R | {dd:.0f}R | {miss}"


VARIANTS = [("**как сейчас: 1.5R**", 1.5, 0.0)] + [
    (f"1.5R − ${b:g}", 1.5, b) for b in (0.5, 1.0, 1.5, 2.0, 3.0)] + [
    ("1.45R", 1.45, 0.0), ("1.4R", 1.4, 0.0), ("1.3R", 1.3, 0.0),
    ("1.5R, встречные сделки разрешены (как было в боте до исправления, худший случай)", 1.5, 0.0, True)]


def _stream_row(item):
    name, r, b, *opp = item
    no = not opp
    cells = [stats(stream(_DS[False], r, b, no_opp=no))]
    for a, z in (("2024-02-01", "2025-07-01"), ("2025-07-01", None)):
        cells.append(f"{sum(x for x, _ in stream(_DS[False], r, b, since=a, until=z, no_opp=no)):+.0f}R")
    cells.append(f"{sum(x for x, _ in stream(_DS[False], r, b, cost_r=0.1, no_opp=no)):+.0f}R")
    cells.append(f"{sum(x for x, _ in stream(_DS[True], r, b, no_opp=no)):+.0f}R")
    return f"| {name} | " + " | ".join(cells) + " |"


def _chal_row(item):
    name, r, b, *opp = item
    C.TPB = (r, b)
    C.NO_OPP = not opp
    D = _DS[False]
    cells = []
    for key in ("2step1", "2step2", "1step"):
        s = C.summary(D, C.PLANS[key], PROP, _ST)
        cells.append(f"{s['pass']:.0f}% / {s['fail']:.1f}% / {s['days']:.0f} дн.")
    s = C.summary(D, C.PLANS["2step1"], PROP, _ST)
    cells.append(f"{s['p30']:.0f}% / {s['p60']:.0f}%")
    lost, _, med = C.funded(D, PROP, _ST, 90)
    s = C.summary(D, C.PLANS["2step1"], __import__("dataclasses").replace(PROP, cost_r=0.1), _ST)
    return f"| {name} | " + " | ".join(cells) + f" | {lost:.1f}% / {med:+.1f}% | {s['pass']:.0f}% / {s['fail']:.1f}% / {s['days']:.0f} дн. |"


_DS = {False: load(False), True: load(True)}
_ST = C.starts(_DS[False])

if __name__ == "__main__":
    from multiprocessing import Pool
    print("## Поток проп-сделок 02.2024–08.2026 (1R на сделку)\n")
    print("| Тейк | Сделок | Прибыльных | R/сделку | Итог | Просадка | Недобор <$2 → стоп | до 07.25 | после 07.25 | стресс +0.1R | зеркало |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    with Pool() as p:
        for row in p.imap(_stream_row, VARIANTS):
            print(row, flush=True)
    print("\n## Челленджи FundedNext (успех / провал / медиана дней)\n")
    print("| Тейк | 2-Step этап 1 | 2-Step этап 2 | 1-Step | этап 1 за 30 / 60 дн. | Финансируемый 90 дн. | этап 1, стресс +0.1R |")
    print("|---|---|---|---|---|---|---|")
    with Pool() as p:
        for row in p.imap(_chal_row, VARIANTS):
            print(row, flush=True)
