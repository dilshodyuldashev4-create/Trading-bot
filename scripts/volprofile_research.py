"""Уровни объёма «как в Bookmap» (10.12.2026). У спотового золота нет общего стакана, поэтому Bookmap для XAUUSD
с сервера бота недоступен. Проверяем ближайшую замену, которая есть в истории: профиль объёма по тиковому объёму
свечей M15 — POC (цена с наибольшим объёмом) и границы зоны стоимости VAH / VAL (70 % объёма) прошлого дня
и прошлой недели, а также «стена» — самый объёмный уровень последних 5 дней.

Два способа использовать уровни:
  1) новая стратегия: отбой от уровня объёма (как `pdl`, только уровень — объёмный);
  2) фильтр к сигналам бота как сейчас: не входить, если впереди по ходу сделки ближе 1 ATR стоит объёмный уровень
     («стена»), или наоборот — входить только если сигнал оттолкнулся от уровня объёма.

База — бот как сейчас: 10 стратегий + pdl + fvg2_h1 (+883 %).

    python scripts/volprofile_research.py      # таблица: reports/volprofile_table.md
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdlevels_research as PL
import indicator_research as R
from goldbot.strategies.popular import prev_day_rebound
from goldbot.strategies.ifvg import double_fvg_h1
from goldbot.strategies.research import htf_trend

P6, NC, W = PL.P6, PL.NC, PL.W
BASE = PL.KEYS10 + ["pdl", "fvg2_h1"]
PIP = 0.10


from goldbot.volume_profile import profile_levels, wall_ahead  # noqa: E402


def first_n(sig, df, n=1):
    return PL.first_n(sig, df.index.normalize(), n)


def rebound_at(df, levels, tol=0.25, trend=None, n=1):
    """Отбой: свеча дошла до уровня (± tol ATR) и закрылась по другую сторону своим цветом.
    Уровень над ценой открытия → продажа, под ценой → покупка."""
    h, l, c, o = (df[k].to_numpy() for k in ("high", "low", "close", "open"))
    a = (df.high - df.low).rolling(14).mean().to_numpy()
    sig = np.zeros(len(df), np.int8)
    for lv in levels:
        sell = (o < lv) & (h >= lv - tol * a) & (c < lv) & (c < o)
        buy = (o > lv) & (l <= lv + tol * a) & (c > lv) & (c > o)
        sig = np.where(sig != 0, sig, np.where(sell, -1, np.where(buy, 1, 0))).astype(np.int8)
    if trend:
        tr = htf_trend(df, "1D", 50)
        sig = np.where(sig == tr, sig, 0).astype(np.int8)
    return first_n(sig, df, n)


# ---------- фильтры к сигналам бота ----------
def bounced(df, levels, look=8, tol=0.25):
    """Маски: за последние look баров low касался уровня снизу-держался (для buy) / high касался сверху (sell)."""
    c = df.close.to_numpy(); a = (df.high - df.low).rolling(14).mean().to_numpy()
    lmin = df.low.rolling(look).min().to_numpy(); hmax = df.high.rolling(look).max().to_numpy()
    b = np.zeros(len(df), bool); s = np.zeros(len(df), bool)
    for lv in levels:
        b |= (c > lv) & (lmin <= lv + tol * a)
        s |= (c < lv) & (hmax >= lv - tol * a)
    return b, s


def all_sigs(real):
    D, df, pin, Ex, F = real
    S = {**D["sig"], **Ex}
    S["pdl"] = prev_day_rebound(df); S["fvg2_h1"] = double_fvg_h1(df)
    return S


def run(real, new=None, filt=None, slip=0.0, w=1.0, only=None):
    """new — словарь новых стратегий; filt=(buy_ok, sell_ok) маски, применяются к стратегиям only (по умолч. всем)."""
    D, df, pin, Ex, F = real
    S = all_sigs(real)
    over = {"pdl": S["pdl"], "fvg2_h1": S["fvg2_h1"]}
    if filt is not None:
        bok, sok = filt
        for k in (only or BASE):
            s = S[k]
            over[k] = np.where(((s == 1) & bok) | ((s == -1) & sok), s, 0).astype(np.int8)
    new = new or {}
    keys = ["pdl", "fvg2_h1"] + list(new)
    NC.KEYS10 = BASE + list(new)
    W.W.update({"pdl": 1.0, "fvg2_h1": 1.0, **{k: w for k in new}})
    got = []; orig = P6.G.report

    def rep_(t, idx):
        got.extend(t); return orig(t, idx)
    P6.G.report = rep_
    try:
        rep = P6.run((D, df, pin, {**Ex, **over, **new}, F), slip=slip, mom=1.5, mom_r=1.0)
    finally:
        P6.G.report = orig; NC.KEYS10 = PL.KEYS10
        for k in keys + list(new):
            W.W.pop(k, None)
    mine = [x for x in got if x["key"] in new]
    rep["np"] = len(mine)
    rep["rp"] = float(np.mean([x["r"] for x in mine])) if mine else 0.0
    return rep


def variants(df):
    pd_poc, pd_vah, pd_val = profile_levels(df, "1D", 1)
    w_poc, w_vah, w_val = profile_levels(df, "1W", 1)
    d5_poc, _, _ = profile_levels(df, "1D", 5)
    V = [("**как сейчас** (12 стратегий, +883 %)", None, None)]
    V += [("+ отбой от POC прошлого дня", {"vp": rebound_at(df, [pd_poc])}, None),
          ("+ отбой от POC прошлого дня, допуск 0.5 ATR", {"vp": rebound_at(df, [pd_poc], tol=0.5)}, None),
          ("+ отбой от POC прошлого дня, по дневному тренду", {"vp": rebound_at(df, [pd_poc], trend=True)}, None),
          ("+ отбой от VAH/VAL прошлого дня", {"vp": rebound_at(df, [pd_vah, pd_val])}, None),
          ("+ отбой от VAH/VAL прошлого дня, по тренду", {"vp": rebound_at(df, [pd_vah, pd_val], trend=True)}, None),
          ("+ отбой от POC прошлой недели", {"vp": rebound_at(df, [w_poc])}, None),
          ("+ отбой от VAH/VAL прошлой недели", {"vp": rebound_at(df, [w_vah, w_val])}, None),
          ("+ отбой от «стены» 5 дней (POC 5 дней)", {"vp": rebound_at(df, [d5_poc])}, None)]
    lv_all = [pd_poc, pd_vah, pd_val]
    up, dn = wall_ahead(df, [pd_poc]); V.append(("фильтр: не входить, если POC дня впереди ближе 1 ATR", None, (~up, ~dn)))
    up, dn = wall_ahead(df, [pd_poc], 0.5); V.append(("фильтр: … ближе 0.5 ATR", None, (~up, ~dn)))
    up, dn = wall_ahead(df, lv_all); V.append(("фильтр: POC/VAH/VAL дня впереди ближе 1 ATR", None, (~up, ~dn)))
    up, dn = wall_ahead(df, [d5_poc]); V.append(("фильтр: «стена» 5 дней впереди ближе 1 ATR", None, (~up, ~dn)))
    up, dn = wall_ahead(df, [w_poc]); V.append(("фильтр: POC недели впереди ближе 1 ATR", None, (~up, ~dn)))
    b, s = bounced(df, lv_all); V.append(("фильтр: входить только после касания POC/VAH/VAL дня", None, (b, s)))
    c = df.close.to_numpy()
    V.append(("фильтр: покупки только над POC дня, продажи под ним", None, (c > pd_poc, c < pd_poc)))
    V.append(("фильтр: покупки только над VAH, продажи под VAL (вне зоны стоимости)", None, (c > pd_vah, c < pd_val)))
    return V


HEAD = ("| Вариант | Сделок всего | Сделок по объёму | Их средний R | Итог | Просадка | Итог/просадка | до 07.2025 | после 07.2025 "
        "| Стресс +0.30 $ | Зеркало |\n|---|---|---|---|---|---|---|---|---|---|---|")


def main():
    real, mir = W.E.load_all()
    Vr, Vm = variants(real[1]), variants(mir[1])
    L = [HEAD]; print(HEAD, flush=True)
    for (name, new, filt), (_, newm, filtm) in zip(Vr, Vm):
        s, ss, sm = run(real, new, filt), run(real, new, filt, slip=R.SLIP), run(mir, newm, filtm)
        L.append(f"| {name} | {s['n']} | {s['np']} | {s['rp']:+.2f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['tot'] / s['dd']:.1f} "
                 f"| {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "volprofile_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
