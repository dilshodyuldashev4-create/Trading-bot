"""Ещё идеи для прибыли (05.12.2026), проверка на боте как сейчас (после PR 106):
10 стратегий + повторный вход, потолок риска 1.5 %, стоп дня после 4-го SL, защита перед NFP/CPI/ФРС.

  A. Безубыток с запасом: после фиксации 50 % на +1R стоп не в 0, а в +0.1…+0.3R.
  B. Закрытие всех сделок в пятницу вечером (риск гэпа на выходных).
  C. Плавающий вес стратегий: раз в месяц по результату последних 6/12 месяцев.
  D. Лот больше, если в ту же сторону уже открыта сделка в прибыли (рынок подтвердил направление).

    python scripts/profit6_research.py      # таблица: reports/profit6_table.md
"""
from __future__ import annotations
import inspect, sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import nfp_close_research as NC
import indicator_research as R

W, G, RE = NC.W, NC.RE.G, NC.RE
G = W.G

# --- A + B: правки симуляции сделки -------------------------------------------------------------
src = NC.src
for a, b in [("new_stop = e + d * spr[j]", "new_stop = e + d * (spr[j] + P.get('beb', 0.0) * dist)"),
             ("                if cut is not None and cut[j] and j > ent:",
              """                if FRI is not None and FRI[j] and j > ent:
                    px = o[j] + (spr[j] if d == -1 else 0.0)
                    res += rest * (px - e) * d / dist
                    break
                if cut is not None and cut[j] and j > ent:""")]:
    assert a in src, a
    src = src.replace(a, b)
NC.g["FRI"] = None
exec(src, NC.g)
W.g["simulate"] = NC.g["simulate"]

# --- D: правка портфеля — множитель лота, если в ту же сторону открыта сделка в прибыли -----------
psrc = inspect.getsource(G.portfolio)
a = "        r = RISK * sizes[id(x)]\n"
assert a in psrc
psrc = psrc.replace(a, a + """        if MOM and any(t["d"] == x["d"] and (CL[i - 1] - OP[t["i"]]) * t["d"] >= MOM_R * t["dist"] for t in opened):
            r = min(RISK * CAPM, r * MOM)
        if NEG and any(t["d"] == x["d"] and (CL[i - 1] - OP[t["i"]]) * t["d"] <= -NEG_R * t["dist"] for t in opened):
            r *= NEG
""")
G.MOM, G.MOM_R, G.CAPM, G.CL, G.OP, G.NEG, G.NEG_R = 0.0, 1.0, 1.5, None, None, 0.0, 0.5
exec(psrc, G.__dict__)

BASE_W = dict(W.W)
_size0 = W.size


def fri_mask(idx, hour):
    """Бары пятницы с hour:00 (время сервера) и позже — сделки закрываются по open первого такого бара."""
    return np.asarray((idx.dayofweek == 4) & (idx.hour >= hour))


def rolling_weights(t, idx, months, hi=1.5, lo=0.6, mode="rank"):
    """Вес стратегии на каждый месяц по сделкам, закрытым за прошлые `months` месяцев (без заглядывания вперёд)."""
    keys = [k for k in NC.KEYS10]
    df = pd.DataFrame(dict(key=[x["key"] for x in t], r=[x["r"] for x in t],
                           end=idx[[min(x["j"], len(idx) - 1) for x in t]]))
    out = {}
    for m in pd.period_range(idx[0].to_period("M"), idx[-1].to_period("M"), freq="M"):
        st = m.start_time
        w = df[(df.end < st) & (df.end >= st - pd.DateOffset(months=months))]
        if len(w) < 60:
            out[m] = dict(BASE_W)
            continue
        mean = w.groupby("key").r.mean().reindex(keys).fillna(0.0)
        if mode == "rank":   # лучшие 6 ×hi, худшие 3 ×lo, остальная ×1 — как сейчас, только по свежим данным
            order = list(mean.sort_values(ascending=False).index)
            out[m] = {k: (hi if n < 6 else (lo if n >= 7 else 1.0)) for n, k in enumerate(order)}
        else:                # мягко: текущий вес × (0.75…1.25) по свежему результату
            z = (mean - mean.mean()) / (mean.std() or 1.0)
            out[m] = {k: BASE_W.get(k, 1.0) * float(np.clip(1 + 0.25 * z[k], 0.75, 1.25)) for k in keys}
    return out


def run(real, slip=0.0, P=None, fri=None, wts=None, mom=0.0, mom_r=1.0, neg=0.0, neg_r=0.5):
    D, df, pin, Ex, F = real
    idx = df.index
    NC.g["FRI"] = fri_mask(idx, fri) if fri is not None else None
    G.MOM, G.MOM_R, G.CL, G.OP = mom, mom_r, df.close.to_numpy(), D["o"]
    G.NEG, G.NEG_R = neg, neg_r
    if wts is not None:
        per = idx.to_period("M")
        W.size = lambda x, F: W.VOL(x, F) * wts[per[x["sig"]]].get(x["key"], 1.0)
    try:
        return NC.run(real, "lockbig", 30, "top3", True, slip=slip, big=2.0, P=P)
    finally:
        W.size = _size0
        NC.g["FRI"] = None
        G.MOM = G.NEG = 0.0


def taken(real):
    """Сделки бота как сейчас (для расчёта плавающих весов)."""
    D, df, pin, Ex, F = real
    G.CL, G.OP = df.close.to_numpy(), D["o"]
    NC.g["FRI"] = None
    orig = W.g["simulate"]

    def sim(D2, ctx, keys):
        NC.g["P"], NC.g["TP"] = W.g["P"], W.g["TP"]
        return orig(D2, ctx, keys, None)
    W.g["simulate"] = sim
    try:
        base = RE.trades_of(D, df, pin, Ex, F, list(NC.KEYS10))
        return RE.trades_of(D, df, pin, Ex, F, list(NC.KEYS10) + ["re"], 0.0, {"re": RE.reentry_sig(D, df, base, "stop", 2)})
    finally:
        W.g["simulate"] = orig


HEAD = ("| Вариант | Сделок | Итог | Просадка | Итог/просадка | до 07.2025 | после 07.2025 | Стресс +0.30 $ | Зеркало |\n"
        "|---|---|---|---|---|---|---|---|---|")


def main():
    real, mir = W.E.load_all()
    tr, tm = taken(real), taken(mir)
    V = [("**как сейчас**", {}),
         ("безубыток +0.1R после фиксации", dict(P=dict(beb=0.1))),
         ("безубыток +0.2R", dict(P=dict(beb=0.2))),
         ("безубыток +0.3R", dict(P=dict(beb=0.3))),
         ("закрыть всё в пятницу в 20:00 UTC (за 1–2 часа до закрытия рынка)", dict(fri=20)),
         ("закрыть всё в пятницу в 21:00 UTC (последний час, зимой)", dict(fri=21))]
    for mo in (6, 12):
        V.append((f"плавающий вес: лучшие 6 ×1.5 / худшие 3 ×0.6 по последним {mo} мес", dict(wts=mo, wmode="rank")))
        V.append((f"плавающий вес: текущий × 0.75…1.25 по последним {mo} мес", dict(wts=mo, wmode="soft")))
    for m, rr in ((1.25, 1.0), (1.5, 1.0), (2.0, 1.0), (1.25, 0.5), (1.5, 0.75), (1.5, 1.5), (1.5, 2.0)):
        nm = "**внедрено**: " if (m, rr) == (1.5, 1.0) else ""
        V.append((f"{nm}лот ×{m}, если в ту же сторону открыта сделка в прибыли ≥ {rr}R", dict(mom=m, mom_r=rr)))
    for m, rr in ((0.5, 0.5), (0.75, 0.5)):
        V.append((f"лот ×{m}, если в ту же сторону открыта сделка в минусе ≥ {rr}R", dict(neg=m, neg_r=rr)))
    L = [HEAD]; print(HEAD, flush=True)
    for name, kw in V:
        kw = dict(kw)
        mo, wm = kw.pop("wts", None), kw.pop("wmode", "rank")
        kr = dict(kw); km = dict(kw)
        if mo:
            kr["wts"] = rolling_weights(tr, real[1].index, mo, mode=wm)
            km["wts"] = rolling_weights(tm, mir[1].index, mo, mode=wm)
        s, ss, sm = run(real, **kr), run(real, slip=R.SLIP, **kr), run(mir, **km)
        L.append(f"| {name} | {s['n']} | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['tot'] / s['dd']:.1f} | {s['a']:+.0f} % "
                 f"| {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "profit6_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
