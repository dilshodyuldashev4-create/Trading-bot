"""Продажа у дна после резкого падения и вход у ролловера (смена дня у брокера): проверка на боте как сейчас.

    python scripts/rollover_research.py
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import winrate_research as W
import indicator_research as R
from goldbot.indicators import atr

KEYS10 = W.KEYS10
_run = W.run


def run(D, df, pin, Ex, F, mask=None, slip=0.0):
    if mask is None:
        return _run(D, df, pin, Ex, F, {}, 4.0, slip=slip)
    D2 = dict(D); sig = {**D["sig"], **Ex}
    D2["sig"] = {k: (np.where(mask(np.asarray(v), F), v, 0).astype(np.int8) if k in KEYS10 else v) for k, v in sig.items()}
    return _run(D2, df, pin, {}, F, {}, 4.0, slip=slip)


def feats(df, F):
    a = atr(df, 14).to_numpy()
    c = df.close.to_numpy()
    for n in (4, 8, 16):   # ход цены за 1, 2, 4 часа в ATR M15
        F[f"mv{n}"] = np.nan_to_num((c - np.r_[np.full(n, np.nan), c[:-n]]) / a)
    F["rng"] = np.nan_to_num(((df.high - df.low).to_numpy()) / a)       # размер сигнальной свечи
    t = df.index + pd.Timedelta(minutes=15)                              # время входа (UTC)
    F["mins"] = np.asarray(t.hour * 60 + t.minute)
    return F


def chase(col, th):
    return lambda s, F: ~(((s == 1) & (F[col] >= th)) | ((s == -1) & (F[col] <= -th)))


def bigbar(th):
    return lambda s, F: F["rng"] < th


def no_window(a, b):
    return lambda s, F: ~((F["mins"] >= a) & (F["mins"] < b))


def variants():
    V = [("**как сейчас**", None)]
    V += [("без входа 21:00–23:00 UTC (ролловер, у брокера 23:00–01:00)", no_window(21 * 60, 23 * 60)),
          ("без входа 21:30–22:30 UTC", no_window(21 * 60 + 30, 22 * 60 + 30)),
          ("без входа 21:45–23:00 UTC", no_window(21 * 60 + 45, 23 * 60)),
          ("без входа 22:00–00:00 UTC (открытие Азии)", no_window(22 * 60, 24 * 60))]
    for col, name in (("mv4", "1 час"), ("mv8", "2 часа"), ("mv16", "4 часа")):
        for th in (3, 4, 5):
            V.append((f"не входить по ходу, если цена за {name} прошла ≥ {th} ATR в сторону сделки", chase(col, th)))
    for th in (2.5, 3.5):
        V.append((f"не входить после сигнальной свечи ≥ {th} ATR", bigbar(th)))
    return V


HEAD = ("| Вариант | Сделок | Побед | Итог | Просадка | до 07.2025 | после 07.2025 | Стресс +0.30 $ | Зеркало |\n"
        "|---|---|---|---|---|---|---|---|---|")


def main():
    real, mir = W.E.load_all()
    real = (*real[:4], feats(real[1], real[4])); mir = (*mir[:4], feats(mir[1], mir[4]))
    L = [HEAD]; print(HEAD, flush=True)
    for name, m in variants():
        s = run(*real, mask=m); ss = run(*real, mask=m, slip=R.SLIP); sm = run(*mir, mask=m)
        L.append(f"| {name} | {s['n']} | {s['win']:.0f} % | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['a']:+.0f} % | {s['b']:+.0f} % "
                 f"| {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "rollover_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
