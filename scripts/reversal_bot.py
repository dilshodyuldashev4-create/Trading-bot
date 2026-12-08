"""Часть 2 reversal_research: разворот «снятие уровня + слом структуры на M5» 13-й стратегией в боте как сейчас
(12 стратегий с pdl и fvg2_h1, +883 %). У новой стратегии свой короткий стоп за пиком прокола и дальний тейк N·R,
без фиксации 50 % — её сделки считаются по свечам M5 и вставляются в портфель бота (риск, потолки, стоп дня — общие).

    python scripts/reversal_research.py bot     # таблица: reports/reversal_bot_table.md
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdlevels_research as PL
import indicator_research as R
import reversal_research as RV
from goldbot.strategies.popular import prev_day_rebound
from goldbot.strategies.ifvg import double_fvg_h1

P6, NC, W = PL.P6, PL.NC, PL.W
ROOT = Path(__file__).resolve().parent.parent


def rev_trades(m5, df15, kw, ex):
    """Сделки новой стратегии (M5 или M15), переведённые на индексы M15 бота, и массив сигналов M15."""
    kw = dict(kw); kind = kw.pop("kind", "S"); tf = kw.pop("tf", "5min")
    if tf != "5min":
        m5 = RV.resample(m5, tf)
    S = RV.setups(m5, kind, **kw)
    tr = RV.trade(m5, S, one=True, **ex)
    pos15 = df15.index.get_indexer
    t5 = m5.index
    sig = np.zeros(len(df15), dtype=np.int8)
    out = []
    for x in tr:
        si = pos15([t5[x["i"] - 1].floor("15min")])[0]
        ei = pos15([t5[x["i"]].floor("15min")])[0]
        xj = pos15([t5[min(x["j"], len(t5) - 1)].floor("15min")])[0]
        if min(si, ei, xj) < 0:
            continue
        sig[si] = x["d"]
        out.append(dict(key="rev", i=ei, j=max(xj, ei), d=x["d"], r=x["r"], sig=si, cut=False, dist=x["dist"]))
    return out, sig


def brun(real, m5, kw=None, ex=None, slip=0.0, w=1.0):
    D, df, pin, Ex, F = real
    extra = {"pdl": prev_day_rebound(df), "fvg2_h1": double_fvg_h1(df)}
    rv = []
    if kw is not None:
        rv, sig = rev_trades(m5, df, kw, ex)
        extra["rev"] = sig
    keys = list(extra)
    NC.KEYS10 = PL.KEYS10 + keys
    W.W.update({k: 1.0 for k in keys}); W.W["rev"] = w
    got = []; orig_rep = P6.G.report
    orig_sim = W.g["simulate"]

    def sim(D2, ctx, ks, cut=None):
        out = orig_sim(D2, ctx, [k for k in ks if k != "rev"], cut)
        if "rev" in ks:
            out += [dict(x) for x in rv]
        return out

    def rep_(t, idx):
        got.extend(t); return orig_rep(t, idx)
    P6.G.report = rep_; W.g["simulate"] = sim
    try:
        rep = P6.run((D, df, pin, {**Ex, **extra}, F), slip=slip, mom=1.5, mom_r=1.0)
    finally:
        P6.G.report = orig_rep; W.g["simulate"] = orig_sim; NC.KEYS10 = PL.KEYS10
        for k in keys:
            W.W.pop(k, None)
    mine = [x for x in got if x["key"] == "rev"]
    rep["np"] = len(mine)
    rep["rp"] = float(np.mean([x["r"] for x in mine])) if mine else 0.0
    return rep


def variants():
    base = dict(level="d1", K=72)
    V = [("**как сейчас** (12 стратегий, +883 %)", None, None, 1.0)]
    for tp in (6.0, 8.0, 10.0, 12.0):
        V.append((f"+ снятие хая/лоя вчера + слом M5, тейк {tp:.0f}R", base, dict(tp_r=tp), 1.0))
    V += [("+ то же, тейк 10R, вес 0.5", base, dict(tp_r=10.0), 0.5),
          ("+ то же, тейк 10R, вес 0.75", base, dict(tp_r=10.0), 0.75),
          ("+ то же, тейк 10R, фрактал 1", dict(base, p=1), dict(tp_r=10.0), 1.0),
          ("+ то же, тейк 10R, фрактал 3", dict(base, p=3), dict(tp_r=10.0), 1.0),
          ("+ то же, тейк 10R, ждём слом до 3 ч", dict(base, K=36), dict(tp_r=10.0), 1.0),
          ("+ то же, тейк 10R, ждём слом до 12 ч", dict(base, K=144), dict(tp_r=10.0), 1.0),
          ("+ то же, тейк 10R, стоп +0.25 ATR", dict(base, buf=0.25), dict(tp_r=10.0), 1.0),
          ("+ снятие хая/лоя недели + слом M5, тейк 10R", dict(level="week", K=72), dict(tp_r=10.0), 1.0),
          ("+ снятие вчера + слом M5, как в боте (50 % на 1R, 3R)", base, dict(bot=True), 1.0),
          ("+ снятие вчера + слом M5, стоп 30 п / тейк 300 п", base, dict(fixed=(3.0, 30.0)), 1.0),
          ("+ двойная вершина/дно M15, тейк 10R", dict(kind="D", tf="15min"), dict(tp_r=10.0), 1.0),
          ("+ двойная вершина/дно M15, стоп 30 п / тейк 300 п", dict(kind="D", tf="15min"), dict(fixed=(3.0, 30.0)), 1.0)]
    D = dict(kind="D", tf="15min")
    for tp in (6.0, 8.0, 12.0, 15.0):
        V.append((f"+ двойная вершина/дно M15, тейк {tp:.0f}R", D, dict(tp_r=tp), 1.0))
    for k, v, nm in (("p", 2, "свинги 2/2"), ("p", 4, "свинги 4/4"), ("tol", 0.2, "допуск 0.2 ATR"), ("tol", 0.5, "допуск 0.5 ATR"),
                     ("K", 96, "ждём слом до 24 ч"), ("buf", 0.25, "стоп +0.25 ATR")):
        V.append((f"+ двойная вершина/дно M15, тейк 10R, {nm}", dict(D, **{k: v}), dict(tp_r=10.0), 1.0))
    V += [("+ двойная вершина/дно M15, тейк 10R, вес 0.5", D, dict(tp_r=10.0), 0.5),
          ("+ двойная вершина/дно M15, как в боте (50 % на 1R, 3R)", D, dict(bot=True), 1.0),
          ("+ двойная вершина/дно M30, тейк 10R", dict(kind="D", tf="30min"), dict(tp_r=10.0), 1.0),
          ("+ двойная вершина/дно M5, тейк 10R", dict(kind="D", tf="5min"), dict(tp_r=10.0), 1.0)]
    return V


def main():
    real, mir = PL.W.E.load_all()
    m5, mm5 = RV.load()
    H = ("| Вариант | Сделок всего | Сделок новой | Её средний R | Итог | Просадка | Итог/просадка | до 07.2025 | после 07.2025 "
         "| Стресс +0.30 $ | Зеркало |\n|---|---|---|---|---|---|---|---|---|---|---|")
    L = [H]; print(H, flush=True)
    for name, kw, ex, w in variants():
        s = brun(real, m5, kw, ex, w=w)
        ss = brun(real, m5, kw, ex, slip=R.SLIP, w=w)
        sm = brun(mir, mm5, kw, ex, w=w)
        L.append(f"| {name} | {s['n']} | {s['np']} | {s['rp']:+.2f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['tot'] / s['dd']:.1f} "
                 f"| {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (ROOT / "reports" / "reversal_bot_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
