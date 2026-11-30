"""Больше выигрышных сделок: фиксация части раньше, стоп шире, тейк ближе — как меняются процент побед и итог.

    python scripts/winrate_research.py
"""
from __future__ import annotations
import inspect, sys, warnings
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
warnings.filterwarnings("ignore")
import edge_research as E
import day_guard_research as G
import indicator_research as R
import news_research as N

KEYS10 = N.KEYS10
src = inspect.getsource(N.simulate)
for a, b in [("e + d * 3.0 * dist", "e + d * TP.get(k, P['tp']) * dist"),
             ("* dist, e + d * dist", "* dist, e + d * P['pr'] * dist"),
             ("res += 0.5 * (part_px", "res += P['pf'] * (part_px"),
             ("rest -= 0.5", "rest -= P['pf']"),
             ("dist = sl_p[i] * PIP", "dist = sl_p[i] * PIP * P['slm']"),
             ("if part_done and (cl - e) * d > 0 and opp[j] == -d:", "if (part_done or not P['revpart']) and (cl - e) * d > P['revmin'] and opp[j] == -d:")]:
    assert a in src, a
    src = src.replace(a, b)
g = dict(N.__dict__); g["TP"] = {}; g["P"] = {}
exec(src, g)
E._g["simulate"] = g["simulate"]; E.sim = g["simulate"]
TREND5 = E.TREND5
W = {**{k: 1.5 for k in ("squeeze", "donchian_h1", "days5", "amd", "kama_h4", "klinger_h4")},
     **{k: 0.6 for k in ("asia", "liq_m15", "donchian")}}
VOL = E.vol(1.0, 1.5)


def size(x, F):
    return VOL(x, F) * W.get(x["key"], 1.0)


def run(D, df, pin, Ex, F, P, trend=4.0, slip=0.0):
    base = dict(tp=3.0, pr=1.0, pf=0.5, slm=1.0, revpart=True, revmin=0.0)
    g["P"] = {**base, **P}
    # копия E.run, но с процентом побед
    D2 = dict(D); D2["sig"] = {**D["sig"], **Ex}
    opp = np.zeros(len(df), dtype=int)
    for k in KEYS10:
        opp = np.where(opp == 0, D2["sig"][k], opp)
    g["TP"] = {k: trend for k in TREND5} if trend else {}
    trades = g["simulate"](D2, dict(c=df.close.to_numpy(), opp=opp), KEYS10)
    for x in trades:
        x["r"] -= slip / x["dist"]
    sigs = np.stack([D2["sig"][k] for k in KEYS10])
    trades = [x for x in trades if pin[x["sig"]] != -x["d"] and not F["hot"][x["i"]]]
    sizes = {}
    for x in trades:
        ki = KEYS10.index(x["key"]); lo = max(0, x["sig"] - 3)
        k = int((np.delete(sigs[:, lo:x["sig"] + 1], ki, axis=0) == x["d"]).any(axis=1).sum())
        sizes[id(x)] = (0.75 if k == 0 else 1.5) * size(x, F)
    G.KEYS = KEYS10
    t, _ = G.portfolio(trades, df.index, G.Guard(day_sl=4), sizes)
    rep = G.report(t, df.index)
    r = np.array([x["r"] for x in t])
    rep["win"] = 100 * (r > 0.02).mean()
    rep["loss"] = 100 * (r < -0.5).mean()
    rep["avgw"] = r[r > 0.02].mean(); rep["avgl"] = r[r < -0.02].mean()
    y = df.index[[x["i"] for x in t]].year
    rep["w26"] = 100 * (r[y == 2026] > 0.02).mean()
    return rep


def variants():
    return [
        ("**как сейчас**: 50 % на +1R, безубыток, тейк 3R (трендовые 4R)", {}, 4.0),
        ("50 % на +0.7R", dict(pr=0.7), 4.0),
        ("50 % на +0.5R", dict(pr=0.5), 4.0),
        ("70 % на +0.7R", dict(pr=0.7, pf=0.7), 4.0),
        ("70 % на +0.5R", dict(pr=0.5, pf=0.7), 4.0),
        ("50 % на +1R, тейк 2R у всех", dict(tp=2.0), 2.0),
        ("стоп 2.5 ATR (тейки в R те же)", dict(slm=1.25), 4.0),
        ("стоп 3 ATR", dict(slm=1.5), 4.0),
        ("стоп 2.5 ATR + 50 % на +0.7R", dict(slm=1.25, pr=0.7), 4.0),
        ("встречный сигнал закрывает сделку в плюсе и до фиксации (как в живом боте)", dict(revpart=False), 4.0),
    ]


HEAD = ("| Вариант | Сделок | Побед | Стопов | Средняя победа | Итог | Просадка | 2026: побед | до 07.2025 | после 07.2025 | Стресс +0.30 $ | Зеркало |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|")


def main():
    real, mir = E.load_all()
    L = [HEAD]; print(HEAD, flush=True)
    for name, P, tr in variants():
        s = run(*real, P, tr); ss = run(*real, P, tr, slip=R.SLIP); sm = run(*mir, P, tr)
        L.append(f"| {name} | {s['n']} | {s['win']:.0f} % | {s['loss']:.0f} % | +{s['avgw']:.2f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % "
                 f"| {s['w26']:.0f} % | {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "winrate_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
