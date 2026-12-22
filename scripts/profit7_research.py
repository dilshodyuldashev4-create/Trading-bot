"""Ещё идеи для прибыли (22.12.2026), проверка на боте как сейчас (после PR 131):
12 стратегий + повторный вход, вес стратегий, тейк 4R у трендовых, лот по объёму, лот ×1.5 при подтверждении,
потолок 1.5 %, стоп дня после 4-го SL, защита перед NFP/CPI/ФРС, фильтр «стена объёма» (+917 %).

Что проверяем:
  A. Вес новых стратегий (pdl, fvg2_h1, повторный вход) и пересмотр весов — подбор на 1-й половине истории.
  B. Тейк 4R у остальных стратегий.
  C. Лот ×0.5 в праздники (24.12–02.01).
  D. Стоп дня после 3/5 стопов, лот повторного входа, порог «подтверждения».

    python scripts/profit7_research.py      # таблица: reports/profit7_table.md
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import volprofile_research as V
import indicator_research as R
from goldbot.volume_profile import profile_levels, wall_ahead

P6, NC, W, PL = V.P6, V.NC, V.W, V.PL
RE = NC.RE
BASE = V.BASE                    # 12 стратегий бота
TREND0 = tuple(W.TREND5)
W0 = dict(W.W)
SIZE0 = W.size


def wall(df):
    d5, _, _ = profile_levels(df, "1D", 5)
    up, dn = wall_ahead(df, [d5])
    return ~up, ~dn


def holiday_mask(idx, d0=(12, 24), d1=(1, 2)):
    md = idx.month * 100 + idx.day
    a, b = d0[0] * 100 + d0[1], d1[0] * 100 + d1[1]
    return np.asarray((md >= a) | (md <= b))


def run(real, filt, slip=0.0, w=None, tp=(), mult=None, day_sl=4, re_size=1.0, mom=1.5, mom_r=1.0, cap=1.5,
        P=None, trades=False):
    """Бот как сейчас + правки. w — веса {ключ: множитель}, tp — ещё ключи с тейком 4R, mult — массив множителя лота
    по бару сигнала."""
    D, df, pin, Ex, F = real
    S = V.all_sigs(real)
    bok, sok = filt
    over = {}
    for k in BASE:
        s = S[k]
        over[k] = np.where(((s == 1) & bok) | ((s == -1) & sok), s, 0).astype(np.int8)
    NC.KEYS10 = list(BASE)
    W.W.clear(); W.W.update({**W0, "pdl": 1.0, "fvg2_h1": 1.0, **(w or {})})
    W.TREND5 = TREND0 + tuple(tp)
    if mult is not None:
        W.size = lambda x, F_: SIZE0(x, F_) * mult[x["sig"]]
    RE.DAY_SL, RE.RE_SIZE, RE.CAP, P6.G.CAPM = day_sl, re_size, cap, cap
    got = []; orig = P6.G.report

    def rep_(t, idx):
        got.extend(t); return orig(t, idx)
    P6.G.report = rep_
    try:
        rep = P6.run((D, df, pin, {**Ex, **over}, F), slip=slip, mom=mom, mom_r=mom_r, P=P)
    finally:
        P6.G.report = orig; NC.KEYS10 = PL.KEYS10
        W.W.clear(); W.W.update(W0); W.TREND5 = TREND0; W.size = SIZE0
        RE.DAY_SL, RE.RE_SIZE, RE.CAP, P6.G.CAPM = 4, 1.0, 1.5, 1.5
    if trades:
        rep["t"] = got
    return rep


def full(real, mir, fr, fm, hm_r=None, hm_m=None, **kw):
    s = run(real, fr, mult=hm_r, **kw)
    ss = run(real, fr, slip=R.SLIP, mult=hm_r, **kw)
    sm = run(mir, fm, mult=hm_m, **kw)
    return s, ss, sm


HEAD = ("| Вариант | Сделок | Итог | Просадка | Итог/просадка | до 07.2025 | после 07.2025 | Стресс +0.30 $ "
        "| Зеркало |\n|---|---|---|---|---|---|---|---|---|")


def row(name, s, ss, sm):
    return (f"| {name} | {s['n']} | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['tot'] / s['dd']:.1f} "
            f"| {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")


def main():
    real, mir = W.E.load_all()
    fr, fm = wall(real[1]), wall(mir[1])
    L = [HEAD]; print(HEAD, flush=True)

    def add(name, **kw):
        L.append(row(name, *full(real, mir, fr, fm, **kw))); print(L[-1], flush=True)

    add("**как сейчас** (+917 %)")
    # A. веса
    add("pdl ×1.5", w={"pdl": 1.5})
    add("fvg2_h1 ×1.5", w={"fvg2_h1": 1.5})
    add("повторный вход ×1.5", re_size=1.5)
    add("asia ×0.3", w={"asia": 0.3})
    add("asia выключить", w={"asia": 0.0})
    # B. тейк 4R у остальных
    for k in ("pdl", "fvg2_h1", "amd", "fvg_m15", "liq_m15", "asia", "donchian", "re"):
        add(f"тейк 4R ещё у {k}", tp=(k,))
    # C. праздники
    hr, hm = holiday_mask(real[1].index), holiday_mask(mir[1].index)
    add("лот ×0.5 с 24.12 по 02.01", hm_r=np.where(hr, 0.5, 1.0), hm_m=np.where(hm, 0.5, 1.0))
    add("без сделок с 24.12 по 02.01", hm_r=np.where(hr, 0.0, 1.0), hm_m=np.where(hm, 0.0, 1.0))
    # D. прочее
    add("стоп дня после 3-го SL", day_sl=3)
    add("стоп дня после 5-го SL", day_sl=5)
    add("подтверждение ×2.0", mom=2.0)
    add("подтверждение от +0.5R", mom_r=0.5)
    # E. вместе
    C = dict(w={"pdl": 1.5}, re_size=1.5, tp=("amd",))
    for m in (1.75, 2.0, 2.5):
        for r in (0.5, 1.0):
            add(f"вместе: pdl ×1.5, повторный ×1.5, тейк 4R у amd, подтверждение ×{m} от +{r}R", mom=m, mom_r=r, **C)
    add("**внедрено**: pdl ×1.5, повторный ×1.5, тейк 4R у amd, подтверждение ×2", mom=2.0, **C)
    add("справка: только потолок риска сделки 2 % вместо 1.5 %", cap=2.0)
    add("справка: внедрённое + потолок 2 %", mom=2.0, cap=2.0, **C)
    (Path(__file__).resolve().parent.parent / "reports" / "profit7_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
