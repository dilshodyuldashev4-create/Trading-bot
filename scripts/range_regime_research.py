"""Стратегии для флэта (31.12.2026): бот сам определяет боковик и торгует от границ диапазона только в нём.

База — бот как сейчас (после PR 141): 12 стратегий + повторный вход, потолок риска сделки 2 %.
Каждая идея — 13-я стратегия (стоп 2 ATR, 50 % на +1R; тейк 3R или ближе — флэт редко даёт 3R).

Как бот понимает, что рынок во флэте (по закрытым свечам H1 / H4, без заглядывания вперёд):
  chop   индекс «хаотичности» (Choppiness) 14 на H1 > 61.8
  adx    ADX 14 на H1 < 20
  adx4   ADX 14 на H4 < 20
  er     эффективность движения Кауфмана за 10 свечей H4 < 0.25
  box    диапазон последних 24 свечей H1 уже 1.5 дневного ATR

Входы (только когда флэт):
  bb     H1 закрылась обратно внутрь полос Боллинджера 20/2 после выхода за них
  bbm    то же на M15
  rsi2   RSI(2) H1 < 10 — покупка, > 90 — продажа (первая свеча)
  st     стохастик 14/3 H1 выходит из зоны < 20 / > 80
  kc     отбой от канала Кельтнера 20 / 2 ATR на H1
  edge   свеча M15 коснулась верха / низа последних 24 часов (допуск 0.25 ATR), закрылась обратно и против уровня

И отдельно «режим»: во флэте не открывать трендовые стратегии бота (только флэтовые).

    python scripts/range_regime_research.py        # reports/range_regime_table.md
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import profit8_research as P8
import indicator_research as R
from goldbot.indicators import atr, adx, rsi

P7, W, PL = P8.P7, P8.W, P8.PL
ROOT = P8.ROOT
htf, at_close, first_per = P8.htf, P8.at_close, P8.first_per
TP_NEW = {}          # тейк новой стратегии в R (по умолчанию 3R)
CAP = 2.0            # потолок риска сделки, как в боте после PR 141

_sim = W.g["simulate"]


def _sim2(*a, **k):
    W.g["TP"].update(TP_NEW)
    return _sim(*a, **k)


W.g["simulate"] = _sim2


def ffill(x, idx_htf, rule, df):
    """Значение закрытой свечи старшего ТФ — на всех M15 до закрытия следующей."""
    s = pd.Series(np.asarray(x, dtype=float), index=idx_htf + pd.Timedelta(rule))
    return s.reindex(df.index, method="ffill").to_numpy()


# ---------- флэт ----------
def chop(b, n=14):
    tr = pd.concat([b.high - b.low, (b.high - b.close.shift()).abs(), (b.low - b.close.shift()).abs()], axis=1).max(axis=1)
    rng = b.high.rolling(n).max() - b.low.rolling(n).min()
    return 100 * np.log10(tr.rolling(n).sum() / rng) / np.log10(n)


def er(b, n=10):
    ch = (b.close - b.close.shift(n)).abs()
    vol = b.close.diff().abs().rolling(n).sum()
    return ch / vol


CACHE = {}


def regime(df, kind):
    key = (id(df), kind)
    if key in CACHE:
        return CACHE[key]
    if kind == "chop":
        b = htf(df, "1h"); m = ffill(chop(b) > 61.8, b.index, "1h", df)
    elif kind == "chop55":
        b = htf(df, "1h"); m = ffill(chop(b) > 55, b.index, "1h", df)
    elif kind == "adx":
        b = htf(df, "1h"); m = ffill(adx(b, 14) < 20, b.index, "1h", df)
    elif kind == "adx4":
        b = htf(df, "4h"); m = ffill(adx(b, 14) < 20, b.index, "4h", df)
    elif kind == "er":
        b = htf(df, "4h"); m = ffill(er(b) < 0.25, b.index, "4h", df)
    elif kind == "box":
        b = htf(df, "1h"); d = htf(df, "1D")
        ad = atr(d, 14).reindex(b.index, method="ffill").shift(24)
        w = b.high.rolling(24).max() - b.low.rolling(24).min()
        m = ffill(w < 1.5 * ad, b.index, "1h", df)
    elif kind == "any":
        m = np.ones(len(df))
    else:
        raise ValueError(kind)
    m = np.nan_to_num(m) > 0
    CACHE[key] = m
    return m


def gate(sig, df, kind):
    return np.where(regime(df, kind), sig, 0).astype(np.int8)


# ---------- входы ----------
def bb(df, kind, rule="1h", n=20, k=2.0):
    b = htf(df, rule) if rule != "15min" else df
    m = b.close.rolling(n).mean(); sd = b.close.rolling(n).std()
    up, lo = m + k * sd, m - k * sd
    c = b.close
    x = np.where((c.shift() < lo.shift()) & (c > lo), 1, np.where((c.shift() > up.shift()) & (c < up), -1, 0))
    x = at_close(x, b.index, rule, df) if rule != "15min" else x.astype(np.int8)
    return gate(x, df, kind)


def rsi2(df, kind, lo=10, hi=90):
    b = htf(df, "1h"); r = rsi(b.close, 2)
    x = np.where((r < lo) & (r.shift() >= lo), 1, np.where((r > hi) & (r.shift() <= hi), -1, 0))
    return gate(at_close(x, b.index, "1h", df), df, kind)


def st(df, kind, n=14, s=3):
    b = htf(df, "1h")
    k = 100 * (b.close - b.low.rolling(n).min()) / (b.high.rolling(n).max() - b.low.rolling(n).min())
    k = k.rolling(s).mean()
    x = np.where((k.shift() < 20) & (k >= 20), 1, np.where((k.shift() > 80) & (k <= 80), -1, 0))
    return gate(at_close(x, b.index, "1h", df), df, kind)


def kc(df, kind, n=20, k=2.0):
    b = htf(df, "1h"); m = b.close.ewm(span=n, adjust=False).mean(); a = atr(b, n)
    up, lo = m + k * a, m - k * a
    x = np.where((b.low <= lo) & (b.close > lo) & (b.close > b.open), 1,
                 np.where((b.high >= up) & (b.close < up) & (b.close < b.open), -1, 0))
    return gate(at_close(x, b.index, "1h", df), df, kind)


def edge(df, kind, hours=24, tol=0.25):
    b = htf(df, "1h")
    hi = ffill(b.high.rolling(hours).max(), b.index, "1h", df)
    lo = ffill(b.low.rolling(hours).min(), b.index, "1h", df)
    h, l, c, o = (df[k].to_numpy() for k in ("high", "low", "close", "open"))
    a = atr(df, 14).to_numpy()
    sig = np.where((h >= hi - tol * a) & (c < hi) & (c < o), -1, np.where((l <= lo + tol * a) & (c > lo) & (c > o), 1, 0))
    sig = first_per(np.nan_to_num(sig).astype(np.int8), df.index.floor("4h"))
    return gate(sig, df, kind)


ENTRIES = dict(bb=bb, bbm=lambda d, k: bb(d, k, "15min"), rsi2=rsi2, st=st, kc=kc, edge=edge)


TRENDY = P8.TREND0 + ("donchian",)


def _P8run(real, filt, new, slip=0.0, block=None, **kw):
    """Как profit8.run, но потолок CAP; block — маска флэта, где трендовые стратегии бота не открываются."""
    D, df, pin, Ex, F = real
    new = new or {}
    S = P8.V.all_sigs(real)
    bok, sok = filt
    over = {}
    for k in P8.BASE:
        s = S[k] if block is None or k not in TRENDY else np.where(block, 0, S[k])
        over[k] = np.where(((s == 1) & bok) | ((s == -1) & sok), s, 0).astype(np.int8)
    p = {**P8.NOW, **kw}
    NC, RE, P6 = P8.NC, P8.RE, P8.P6
    NC.KEYS10 = list(P8.BASE) + list(new)
    W.W.clear(); W.W.update({**P8.W0, "pdl": 1.0, "fvg2_h1": 1.0, **p["w"], **{k: 1.0 for k in new}})
    W.TREND5 = P8.TREND0 + tuple(p["tp"])
    RE.DAY_SL, RE.RE_SIZE, RE.CAP, P6.G.CAPM = 4, p["re_size"], CAP, CAP
    got = []; orig = P6.G.report

    def rep_(t, idx):
        got.extend(t); return orig(t, idx)
    P6.G.report = rep_
    try:
        rep = P6.run((D, df, pin, {**Ex, **over, **new}, F), slip=slip, mom=p["mom"], mom_r=1.0)
    finally:
        P6.G.report = orig; NC.KEYS10 = PL.KEYS10
        W.W.clear(); W.W.update(P8.W0); W.TREND5 = P8.TREND0
        RE.DAY_SL, RE.RE_SIZE, RE.CAP, P6.G.CAPM = 4, 1.0, 1.5, 1.5
    mine = [x for x in got if x["key"] in new]
    rep["np"] = len(mine)
    rep["rp"] = float(np.sum([x["r"] for x in mine])) if mine else 0.0
    rep["wp"] = 100 * float(np.mean([x["r"] > 0.02 for x in mine])) if mine else 0.0
    return rep


HEAD = ("| Вариант | Сделок новой | R новой | Побед новой | Итог | Просадка | до 07.2025 | после 07.2025 | Стресс +0.30 $ "
        "| Зеркало |\n|---|---|---|---|---|---|---|---|---|---|")


def row(name, s, ss, sm):
    return (f"| {name} | {s['np']} | {s['rp']:+.0f}R | {s['wp']:.0f} % | {s['tot']:+.0f} % | {s['dd']:.1f} % "
            f"| {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")


def main():
    real, mir = W.E.load_all()
    fr, fm = P7.wall(real[1]), P7.wall(mir[1])
    out = ROOT / "reports" / "range_regime_table.md"
    L = [HEAD]; print(HEAD, flush=True)
    only = sys.argv[1:]

    def add(name, fn=None, tp=3.0, block=None):
        if only and not any(o in name for o in only) and fn is not None:
            return
        nr = {"x": fn(real[1])} if fn else None; nm = {"x": fn(mir[1])} if fn else None
        br = regime(real[1], block) if block else None; bm = regime(mir[1], block) if block else None
        TP_NEW.clear(); TP_NEW.update({"x": tp} if fn else {})
        s = _P8run(real, fr, nr, block=br); ss = _P8run(real, fr, nr, slip=R.SLIP, block=br)
        sm = _P8run(mir, fm, nm, block=bm)
        L.append(row(name, s, ss, sm)); print(L[-1], flush=True)
        out.write_text("\n".join(L) + "\n", encoding="utf-8")

    add("**как сейчас** (потолок 2 %)")
    for kind in ("chop", "adx", "box"):
        add(f"режим: во флэте ({kind}) трендовые стратегии не открываются", block=kind)
    for e in ENTRIES:
        for kind in ("any", "chop", "adx", "adx4", "er", "box"):
            for tp in (3.0, 1.5):
                fn = (lambda e_, k_: (lambda d: ENTRIES[e_](d, k_)))(e, kind)
                add(f"{e}, флэт={kind}, тейк {tp:g}R", fn, tp)



# ---------- соседи лучших ----------
def er_th(df, th, rule="4h", n=10):
    b = htf(df, rule); return np.nan_to_num(ffill(er(b, n) < th, b.index, rule, df)) > 0


def adx_th(df, th, rule="4h"):
    b = htf(df, rule); return np.nan_to_num(ffill(adx(b, 14) < th, b.index, rule, df)) > 0


def kc_g(df, mask, n=20, k=2.0):
    return np.where(mask, kc(df, "any", n, k), 0).astype(np.int8)


def st_g(df, mask, n=14, s=3):
    return np.where(mask, st(df, "any", n, s), 0).astype(np.int8)


def main2():
    real, mir = W.E.load_all()
    fr, fm = P7.wall(real[1]), P7.wall(mir[1])
    out = ROOT / "reports" / "range_regime_table2.md"
    L = [HEAD]; print(HEAD, flush=True)

    def add(name, fn=None, tp=3.0):
        nr = {"x": fn(real[1])} if fn else None; nm = {"x": fn(mir[1])} if fn else None
        TP_NEW.clear(); TP_NEW.update({"x": tp} if fn else {})
        s = _P8run(real, fr, nr); ss = _P8run(real, fr, nr, slip=R.SLIP); sm = _P8run(mir, fm, nm)
        L.append(row(name, s, ss, sm)); print(L[-1], flush=True)
        out.write_text("\n".join(L) + "\n", encoding="utf-8")

    add("**как сейчас** (потолок 2 %)")
    for th in (0.2, 0.25, 0.3, 0.35):
        add(f"kc, ER H4 < {th}", lambda d, th=th: kc_g(d, er_th(d, th)))
    add("kc, ER H1 < 0.25", lambda d: kc_g(d, er_th(d, 0.25, "1h")))
    add("kc, ER H4(20) < 0.25", lambda d: kc_g(d, er_th(d, 0.25, n=20)))
    for th in (15, 18, 22, 25):
        add(f"kc, ADX H4 < {th}", lambda d, th=th: kc_g(d, adx_th(d, th)))
    for n, k in ((14, 2.0), (30, 2.0), (20, 1.5), (20, 2.5)):
        add(f"kc {n}/{k}, ER H4 < 0.25", lambda d, n=n, k=k: kc_g(d, er_th(d, 0.25), n, k))
        add(f"kc {n}/{k}, ADX H4 < 20", lambda d, n=n, k=k: kc_g(d, adx_th(d, 20), n, k))
    add("kc, ER H4 < 0.25 и ADX H4 < 20", lambda d: kc_g(d, er_th(d, 0.25) & adx_th(d, 20)))
    for th in (15, 18, 22, 25):
        add(f"st, ADX H4 < {th}, тейк 1.5R", lambda d, th=th: st_g(d, adx_th(d, th)), 1.5)
    for n in (9, 21):
        add(f"st {n}/3, ADX H4 < 20, тейк 1.5R", lambda d, n=n: st_g(d, adx_th(d, 20), n), 1.5)
    add("st, ADX H4 < 20, тейк 2R", lambda d: st_g(d, adx_th(d, 20)), 2.0)
    add("kc, ER H4 < 0.25, тейк 2R", lambda d: kc_g(d, er_th(d, 0.25)), 2.0)


if __name__ == "__main__":
    main2() if sys.argv[1:] == ["2"] else main()
