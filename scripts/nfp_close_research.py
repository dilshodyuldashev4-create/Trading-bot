"""Перед NFP / CPI / ФРС: закрывать сделки, фиксировать прибыль или переносить стоп в безубыток?
Проверка на боте как сейчас (10 стратегий + повторный вход после выноса стопа, потолок риска 1.5 %).

Повод — 04.12.2026: продажи в большой прибыли перед NFP, золото выросло на ~$90 за минуты, прибыль ушла.

    python scripts/nfp_close_research.py      # отчёт: reports/nfp_close_research.md
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import inspect
import winrate_research as W
import reentry_research as RE
import news_research as N
import indicator_research as R

# симуляция W с режимами действия перед новостью (CM): all — закрыть всё; profit — закрыть только сделки в плюсе;
# be — сделкам в плюсе стоп в безубыток; lock — в плюсе закрыть половину и безубыток; big / bigonly — в прибыли
# ≥ BIG R закрыть (big — остальным в плюсе безубыток); lockbig — ≥ BIG R закрыть, остальным в плюсе lock
src = inspect.getsource(N.simulate)
for a, b in [("e + d * 3.0 * dist", "e + d * TP.get(k, P['tp']) * dist"),
             ("* dist, e + d * dist", "* dist, e + d * P['pr'] * dist"),
             ("res += 0.5 * (part_px", "res += P['pf'] * (part_px"),
             ("rest -= 0.5", "rest -= P['pf']"),
             ("dist = sl_p[i] * PIP", "dist = sl_p[i] * PIP * P['slm']"),
             ("if part_done and (cl - e) * d > 0 and opp[j] == -d:",
              "if (part_done or not P['revpart']) and (cl - e) * d > P['revmin'] and opp[j] == -d:"),
             ("""                    px = o[j] + (spr[j] if d == -1 else 0.0)
                    res += rest * (px - e) * d / dist
                    cut_hit = True
                    break""",
              """                    px = o[j] + (spr[j] if d == -1 else 0.0)
                    pr = (px - e) * d
                    if CM == 'all' or (CM == 'profit' and pr > MINP * dist) or (CM in ('big', 'lockbig', 'bigonly') and pr >= BIG * dist) \
                            or (CM == 'lockpart' and part_done and pr > MINP * dist):
                        res += rest * (px - e) * d / dist
                        cut_hit = True
                        break
                    if CM in ('be', 'big') and pr > MINP * dist:
                        stop = e + d * spr[j] if (e + d * spr[j] - stop) * d > 0 else stop
                    if CM in ('lock', 'lockbig', 'lockpart') and pr > MINP * dist:
                        if not part_done:
                            res += 0.5 * pr / dist
                            rest -= 0.5
                            part_done = True
                        stop = e + d * spr[j] if (e + d * spr[j] - stop) * d > 0 else stop""")]:
    assert a in src, a
    src = src.replace(a, b)
g = dict(N.__dict__); g.update(TP={}, P={}, CM="all", MINP=0.0, BIG=1.0)
exec(src, g)
W.g["simulate"] = g["simulate"]

KEYS10 = W.KEYS10


def run(real, mode=None, mins=30, events="top3", block=False, slip=0.0, news_slip=0.0, minp=0.0, big=1.0, P=None):
    D, df, pin, Ex, F = real
    idx = df.index
    ev = N.tier1() if events == "top3" else N.high_approx(idx)
    F2 = dict(F)
    if block:   # после закрытия новых входов нет до +15 мин после новости
        F2["hot"] = F["hot"] | N.window_mask(idx, ev, mins, 15)
    cut = N.cut_mask(idx, ev, mins) if mode else None
    g["CM"], g["MINP"], g["BIG"] = mode or "all", minp, big
    orig = W.g["simulate"]
    hot = N.window_mask(idx, N.tier1(), 5, 15) if news_slip else None

    def sim(D2, ctx, keys):
        g["P"], g["TP"] = {**W.g["P"], **(P or {})}, W.g["TP"]   # параметры бота ставит RE.trades_of
        out = orig(D2, ctx, keys, cut)
        if hot is not None:   # вход или выход в −5…+15 мин от новости дороже на news_slip $
            for x in out:
                x["r"] -= news_slip * (int(hot[x["i"]]) + int(hot[min(x["j"], len(idx) - 1)])) / x["dist"]
        return out
    W.g["simulate"] = sim
    try:
        base = RE.trades_of(D, df, pin, Ex, F2, list(KEYS10), slip)
        t = RE.trades_of(D, df, pin, Ex, F2, list(KEYS10) + ["re"], slip, {"re": RE.reentry_sig(D, df, base, "stop", 2)})
    finally:
        W.g["simulate"] = orig
    RE.G.KEYS = list(KEYS10) + ["re"]
    rep = RE.G.report(t, idx)
    # сделки, открытые в момент новости (держались через выход)
    evs = np.array(N.tier1(), dtype="datetime64[ns]")
    ti, tj = idx.values[[x["i"] for x in t]], idx.values[[min(x["j"], len(idx) - 1) for x in t]]
    pos = np.searchsorted(evs, ti)
    through = [k for k in range(len(t)) if pos[k] < len(evs) and tj[k] >= evs[pos[k]]]
    rep["thr"] = len(through)
    rep["thr_r"] = float(np.mean([t[k]["r"] for k in through])) if through else 0.0
    rep["worst"] = min(x["r"] for x in t)
    return rep


def variants():
    # (название, режим, минут до новости, какие новости, без новых входов, порог «закрыть целиком» в R)
    return [("**как было**: держать сделки через новость", None, 30, "top3", False, 2.0),
            ("только не входить за 30 мин до и 15 мин после", None, 30, "top3", True, 2.0),
            ("закрыть все сделки за 30 мин до NFP / CPI / ФРС", "all", 30, "top3", False, 2.0),
            ("закрыть все за 30 мин + не входить", "all", 30, "top3", True, 2.0),
            ("закрыть все за 60 мин + не входить", "all", 60, "top3", True, 2.0),
            ("закрыть все за 15 мин + не входить", "all", 15, "top3", True, 2.0),
            ("закрыть все за 30 мин до любой важной (High) новости + не входить", "all", 30, "high", True, 2.0),
            ("за 30 мин: прибыльные закрыть, убыточные оставить + не входить", "profit", 30, "top3", True, 2.0),
            ("за 30 мин: прибыль ≥ 2R закрыть, остальное оставить + не входить", "bigonly", 30, "top3", True, 2.0),
            ("за 30 мин: прибыльным стоп в безубыток + не входить", "be", 30, "top3", True, 2.0),
            ("за 30 мин: прибыльным половину закрыть + безубыток + не входить", "lock", 30, "top3", True, 2.0),
            ("**новое**: в прибыли — половину + безубыток, ≥ 2R — закрыть + не входить", "lockbig", 30, "top3", True, 2.0),
            ("то же, ≥ 3R — закрыть", "lockbig", 30, "top3", True, 3.0),
            ("то же, ≥ 1.5R — закрыть", "lockbig", 30, "top3", True, 1.5),
            ("то же, за 60 мин", "lockbig", 60, "top3", True, 2.0)]


HEAD = ("| Вариант | Сделок | Держали через новость | Их средний R | Итог | Просадка | до 07.2025 | после 07.2025 "
        "| Стресс +0.30 $ | Стресс новостей +1 $ | Зеркало |\n|---|---|---|---|---|---|---|---|---|---|---|")


def main():
    real, mir = W.E.load_all()
    L = [HEAD]; print(HEAD, flush=True)
    for name, mode, mins, ev, block, big in variants():
        s = run(real, mode, mins, ev, block, big=big)
        ss = run(real, mode, mins, ev, block, slip=R.SLIP, big=big)
        sn = run(real, mode, mins, ev, block, slip=R.SLIP, news_slip=1.0, big=big)
        sm = run(mir, mode, mins, ev, block, big=big)
        L.append(f"| {name} | {s['n']} | {s['thr']} | {s['thr_r']:+.2f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['a']:+.0f} % "
                 f"| {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sn['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "nfp_close_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
