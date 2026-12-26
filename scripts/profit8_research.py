"""Новые стратегии, которых ещё не проверяли (26.12.2026). Каждая — 13-я стратегия на боте как сейчас
(после PR 132: 12 стратегий + повторный вход, веса, тейк 4R у трендовых, лот по объёму, лот ×2 при подтверждении,
потолок 1.5 %, стоп дня после 4-го SL, защита перед NFP/CPI/ФРС, фильтр «стена объёма»; +983 %).
Стоп 2 ATR, 50 % на +1R, тейк 3R — как у остальных стратегий.

Идеи:
  pwl  отбой от максимума / минимума прошлой недели (как pdl, только неделя)
  pml  отбой от максимума / минимума прошлого месяца
  asl  отбой от максимума / минимума азиатской сессии (00–07 UTC) днём
  lw   пробой волатильности Ларри Вильямса: open дня ± k·размах вчера
  dt   Dual Thrust: open дня ± k·max(HH−LC, HC−LL) за n дней
  gap  гэп выходных: торговля в сторону закрытия пятницы / по гэпу
  mon  пробой диапазона понедельника (вт–пт), по тренду
  ny   продолжение лондонского движения на открытии Нью-Йорка
  tsm  дневной моментум 20 и 60 дней + пробой 20 часов
  dxy  индекс доллара вчера упал / вырос сильнее порога — по тренду золота
  hik  ложный пробой внутреннего бара (Hikkake) H1 / H4
  wrb  широкая свеча H1 (> k·ATR), закрытие у края — продолжение

    python scripts/profit8_research.py      # таблица: reports/profit8_table.md
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import profit7_research as P7
import indicator_research as R
from goldbot.indicators import atr
from goldbot.strategies.research import htf_trend

V, P6, NC, W, PL = P7.V, P7.P6, P7.NC, P7.W, P7.PL
RE = NC.RE
BASE, TREND0, W0, SIZE0 = P7.BASE, P7.TREND0, P7.W0, P7.SIZE0
ROOT = Path(__file__).resolve().parent.parent
NOW = dict(w={"pdl": 1.5}, re_size=1.5, tp=("amd",), mom=2.0)   # бот как сейчас (PR 132)


# ---------- общие ----------
def first_per(sig, key, n=1):
    s = pd.Series(sig != 0)
    cnt = s.groupby(np.asarray(key)).cumsum().to_numpy()
    return np.where((sig != 0) & (cnt <= n), sig, 0).astype(np.int8)


def week_key(idx):
    # вечер воскресенья — уже новая неделя
    return (idx + pd.Timedelta(days=1)).to_period("W-SUN").start_time


def htf(df, rule):
    return df.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def at_close(x, idx_htf, rule, df):
    off = pd.Timedelta(rule) - pd.Timedelta(minutes=15)
    s = pd.Series(x, index=idx_htf + off)
    return s.reindex(df.index).fillna(0).to_numpy().astype(np.int8)


def trend_ok(sig, df, trend):
    if not trend:
        return sig.astype(np.int8)
    tr = htf_trend(df, "1D", 50)
    return np.where(sig == tr, sig, 0).astype(np.int8)


def rebound(df, hi, lo, key, tol=0.25, trend=False, ok=None):
    h, l, c, o = (df[k].to_numpy() for k in ("high", "low", "close", "open"))
    a = atr(df, 14).to_numpy()
    sell = (h >= hi - tol * a) & (c < hi) & (c < o)
    buy = (l <= lo + tol * a) & (c > lo) & (c > o)
    sig = np.where(sell, -1, np.where(buy, 1, 0))
    if ok is not None:
        sig = np.where(ok, sig, 0)
    return first_per(trend_ok(sig, df, trend), key)


# ---------- стратегии ----------
def pwl(df, tol=0.25, trend=False):
    wk = week_key(df.index)
    g = df.groupby(wk).agg(high=("high", "max"), low=("low", "min"))
    hi = g.high.shift().reindex(wk).to_numpy(); lo = g.low.shift().reindex(wk).to_numpy()
    return rebound(df, hi, lo, df.index.normalize(), tol, trend)


def pml(df, tol=0.25, trend=False):
    mk = df.index.to_period("M").start_time
    g = df.groupby(mk).agg(high=("high", "max"), low=("low", "min"))
    hi = g.high.shift().reindex(mk).to_numpy(); lo = g.low.shift().reindex(mk).to_numpy()
    return rebound(df, hi, lo, df.index.normalize(), tol, trend)


def asl(df, tol=0.25, trend=False, h1=20):
    day = df.index.normalize(); hr = df.index.hour
    asia = pd.DataFrame({"h": df.high.where(hr < 7), "l": df.low.where(hr < 7)}).groupby(day).agg({"h": "max", "l": "min"})
    hi = asia.h.reindex(day).to_numpy(); lo = asia.l.reindex(day).to_numpy()
    return rebound(df, hi, lo, day, tol, trend, ok=np.asarray((hr >= 7) & (hr < h1)))


def _day_open_break(df, up, dn, trend):
    day = df.index.normalize(); c = df.close.to_numpy()
    sig = np.where(c > up, 1, np.where(c < dn, -1, 0))
    return first_per(trend_ok(sig, df, trend), day)


def lw(df, k=0.6, trend=False):
    day = df.index.normalize()
    d = htf(df, "1D")
    o = d.open.reindex(day).to_numpy(); rg = (d.high - d.low).shift().reindex(day).to_numpy()
    return _day_open_break(df, o + k * rg, o - k * rg, trend)


def dt(df, n=4, k=0.5, trend=False):
    day = df.index.normalize()
    d = htf(df, "1D")
    hh = d.high.rolling(n).max(); ll = d.low.rolling(n).min(); hc = d.close.rolling(n).max(); lc = d.close.rolling(n).min()
    rg = np.maximum(hh - lc, hc - ll).shift().reindex(day).to_numpy()
    o = d.open.reindex(day).to_numpy()
    return _day_open_break(df, o + k * rg, o - k * rg, trend)


def gap(df, k=0.5, fade=True):
    """Первая свеча недели: гэп от закрытия пятницы > k·ATR14 (M15) → в сторону закрытия (fade) или по гэпу."""
    wk = week_key(df.index)
    new = np.r_[True, np.asarray(wk[1:] != wk[:-1])]
    c = df.close.to_numpy(); o = df.open.to_numpy(); a = atr(df, 14).to_numpy()
    prev = np.r_[np.nan, c[:-1]]
    g = o - prev
    sig = np.where(new & (np.abs(g) > k * np.r_[np.nan, a[:-1]]), -np.sign(g) if fade else np.sign(g), 0)
    return np.nan_to_num(sig).astype(np.int8)


def mon(df, trend=True):
    wk = week_key(df.index); wd = df.index.weekday
    m = pd.DataFrame({"h": df.high.where(wd == 0), "l": df.low.where(wd == 0)}).groupby(wk).agg({"h": "max", "l": "min"})
    hi = m.h.reindex(wk).to_numpy(); lo = m.l.reindex(wk).to_numpy()
    c = df.close.to_numpy()
    sig = np.where(np.asarray(wd >= 1) & np.asarray(wd <= 4), np.where(c > hi, 1, np.where(c < lo, -1, 0)), 0)
    return first_per(trend_ok(np.nan_to_num(sig), df, trend), wk)


def ny(df, k=1.0, hour=13, trend=False):
    """В hour:45 UTC: движение с 07:00 больше k·ATR14 (H1) → вход в ту же сторону."""
    day = df.index.normalize(); hr = df.index.hour; mi = df.index.minute
    o7 = pd.Series(df.open.where((hr == 7) & (mi == 0))).groupby(day).transform("max").to_numpy()
    a = atr(htf(df, "1h"), 14).shift().reindex(df.index.floor("h")).to_numpy()
    mv = df.close.to_numpy() - o7
    at = np.asarray((hr == hour) & (mi == 45))
    sig = np.where(at & (np.abs(mv) > k * a), np.sign(mv), 0)
    return trend_ok(np.nan_to_num(sig), df, trend)


def tsm(df, n=20):
    d = htf(df, "1D")
    m = np.sign(d.close / d.close.shift(20) - 1) + np.sign(d.close / d.close.shift(60) - 1)
    side = (np.sign(m) * (np.abs(m) == 2))
    side.index = side.index + pd.Timedelta("1D")
    side = side.reindex(df.index, method="ffill").fillna(0).to_numpy()
    h1 = htf(df, "1h")
    x = np.where(h1.close > h1.high.rolling(n).max().shift(), 1, np.where(h1.close < h1.low.rolling(n).min().shift(), -1, 0))
    x = at_close(x, h1.index, "1h", df)
    sig = np.where(x == side, x, 0)
    return first_per(sig, df.index.normalize())


def dxy_raw(df, thr=0.3, hour=7, trend=True):
    u = pd.read_csv(ROOT / "data" / "USD_index_daily.csv", parse_dates=["Date"]).set_index("Date").USD_index
    ch = (u.pct_change() * 100)
    ch.index = ch.index + pd.Timedelta(days=1)          # доступно на следующий день
    day = df.index.normalize()
    c = ch.reindex(day.unique()).reindex(day).to_numpy()  # только если вчера была торговля долларом
    at = np.asarray((df.index.hour == hour) & (df.index.minute == 0))
    sig = np.where(at & (c < -thr), 1, np.where(at & (c > thr), -1, 0))
    return trend_ok(np.nan_to_num(sig), df, trend)


def hik(df, rule="1h", trend=False):
    """Внутренний бар, следующий бар пробил его край, но закрылся обратно внутри → вход против пробоя."""
    b = htf(df, rule)
    h, l, c = b.high.to_numpy(), b.low.to_numpy(), b.close.to_numpy()
    ins = np.r_[False, (h[1:] < h[:-1]) & (l[1:] > l[:-1])]
    ih, il = np.r_[np.nan, h[:-1]], np.r_[np.nan, l[:-1]]
    prev_in = np.r_[False, ins[:-1]]
    up_fail = prev_in & (h > ih) & (c < ih) & (c > il)
    dn_fail = prev_in & (l < il) & (c > il) & (c < ih)
    x = np.where(up_fail & ~dn_fail, -1, np.where(dn_fail & ~up_fail, 1, 0))
    return trend_ok(at_close(x, b.index, rule, df), df, trend)


def wrb(df, k=2.0, rule="1h", trend=False):
    b = htf(df, rule)
    a = atr(b, 14).shift()
    rg = b.high - b.low
    pos = (b.close - b.low) / rg.replace(0, np.nan)
    x = np.where((rg > k * a) & (pos > 0.8), 1, np.where((rg > k * a) & (pos < 0.2), -1, 0))
    return trend_ok(at_close(x, b.index, rule, df), df, trend)


IDEAS = [
    ("pwl отбой от уровней прошлой недели", lambda d: pwl(d)),
    ("pwl, допуск 0.5 ATR", lambda d: pwl(d, 0.5)),
    ("pwl, по дневному тренду", lambda d: pwl(d, trend=True)),
    ("pml отбой от уровней прошлого месяца", lambda d: pml(d)),
    ("pml, допуск 0.5 ATR", lambda d: pml(d, 0.5)),
    ("asl отбой от уровней Азии (07–20 UTC)", lambda d: asl(d)),
    ("asl, по дневному тренду", lambda d: asl(d, trend=True)),
    ("asl, только 07–13 UTC", lambda d: asl(d, h1=13)),
    ("lw пробой Вильямса k=0.5", lambda d: lw(d, 0.5)),
    ("lw k=0.7", lambda d: lw(d, 0.7)),
    ("lw k=0.6 по тренду", lambda d: lw(d, 0.6, True)),
    ("dt Dual Thrust n=4 k=0.5", lambda d: dt(d)),
    ("dt n=4 k=0.7", lambda d: dt(d, 4, 0.7)),
    ("dt n=2 k=0.5 по тренду", lambda d: dt(d, 2, 0.5, True)),
    ("gap: против гэпа > 0.5 ATR", lambda d: gap(d, 0.5, True)),
    ("gap: по гэпу > 0.5 ATR", lambda d: gap(d, 0.5, False)),
    ("mon пробой понедельника по тренду", lambda d: mon(d)),
    ("mon пробой понедельника без тренда", lambda d: mon(d, False)),
    ("ny продолжение Лондона > 1 ATR H1, 13:45", lambda d: ny(d)),
    ("ny > 2 ATR H1", lambda d: ny(d, 2.0)),
    ("ny > 1 ATR H1 по тренду", lambda d: ny(d, 1.0, trend=True)),
    ("tsm моментум 20/60 дн + пробой 20 ч", lambda d: tsm(d)),
    ("tsm + пробой 50 ч", lambda d: tsm(d, 50)),
    ("hik Hikkake H1", lambda d: hik(d)),
    ("hik Hikkake H4", lambda d: hik(d, "4h")),
    ("hik H1 по тренду", lambda d: hik(d, trend=True)),
    ("wrb широкая свеча H1 > 2 ATR", lambda d: wrb(d)),
    ("wrb H1 > 2.5 ATR", lambda d: wrb(d, 2.5)),
    ("wrb H4 > 2 ATR", lambda d: wrb(d, 2.0, "4h")),
]
DXY = [
    ("dxy доллар ±0.3 % вчера, по тренду, 07:00", dict(thr=0.3)),
    ("dxy ±0.5 %, по тренду", dict(thr=0.5)),
    ("dxy ±0.3 %, без тренда", dict(thr=0.3, trend=False)),
    ("dxy ±0.3 %, вход 13:00", dict(thr=0.3, hour=13)),
]


# ---------- прогон ----------
def run(real, filt, new=None, slip=0.0, w=1.0, tp_new=False, **kw):
    """Бот как сейчас + стратегии new {ключ: сигналы} с весом w."""
    D, df, pin, Ex, F = real
    new = new or {}
    S = V.all_sigs(real)
    bok, sok = filt
    over = {}
    for k in BASE:
        s = S[k]
        over[k] = np.where(((s == 1) & bok) | ((s == -1) & sok), s, 0).astype(np.int8)
    p = {**NOW, **kw}
    NC.KEYS10 = list(BASE) + list(new)
    W.W.clear(); W.W.update({**W0, "pdl": 1.0, "fvg2_h1": 1.0, **p["w"], **{k: w for k in new}})
    W.TREND5 = TREND0 + tuple(p["tp"]) + (tuple(new) if tp_new else ())
    RE.DAY_SL, RE.RE_SIZE, RE.CAP, P6.G.CAPM = 4, p["re_size"], 1.5, 1.5
    got = []; orig = P6.G.report

    def rep_(t, idx):
        got.extend(t); return orig(t, idx)
    P6.G.report = rep_
    try:
        rep = P6.run((D, df, pin, {**Ex, **over, **new}, F), slip=slip, mom=p["mom"], mom_r=1.0)
    finally:
        P6.G.report = orig; NC.KEYS10 = PL.KEYS10
        W.W.clear(); W.W.update(W0); W.TREND5 = TREND0
        RE.DAY_SL, RE.RE_SIZE, RE.CAP, P6.G.CAPM = 4, 1.0, 1.5, 1.5
    mine = [x for x in got if x["key"] in new]
    rep["np"] = len(mine)
    rep["rp"] = float(np.sum([x["r"] for x in mine])) if mine else 0.0
    return rep


HEAD = ("| Вариант | Сделок новой | R новой | Итог | Просадка | до 07.2025 | после 07.2025 | Стресс +0.30 $ "
        "| Зеркало |\n|---|---|---|---|---|---|---|---|---|")


def row(name, s, ss, sm):
    return (f"| {name} | {s['np']} | {s['rp']:+.0f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % "
            f"| {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")


def main():
    real, mir = W.E.load_all()
    fr, fm = P7.wall(real[1]), P7.wall(mir[1])
    L = [HEAD]; print(HEAD, flush=True)

    def add(name, nr=None, nm=None, **kw):
        s = run(real, fr, nr, **kw); ss = run(real, fr, nr, slip=R.SLIP, **kw); sm = run(mir, fm, nm, **kw)
        L.append(row(name, s, ss, sm)); print(L[-1], flush=True)
        (ROOT / "reports" / "profit8_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    add("**как сейчас** (+983 %)")
    only = sys.argv[1:]
    for name, fn in IDEAS:
        if only and not any(name.startswith(o) for o in only):
            continue
        add(name, {"x": fn(real[1])}, {"x": fn(mir[1])})
    for name, kw in DXY:
        if only and "dxy" not in only:
            continue
        sr = dxy_raw(real[1], **kw)
        # на зеркале доллар тоже «зеркальный»: сигнал противоположный
        add(name, {"x": sr}, {"x": (-sr).astype(np.int8)})



# ---------- вторая волна: соседи лучших и ещё две идеи ----------
def pb2(df, trend=True):
    """После двух дней вниз (по тренду вверх) — покупка, когда цена пробивает максимум вчера; зеркально для продаж."""
    day = df.index.normalize()
    d = htf(df, "1D")
    dn2 = (d.close < d.close.shift()) & (d.close.shift() < d.close.shift(2))
    up2 = (d.close > d.close.shift()) & (d.close.shift() > d.close.shift(2))
    hi = d.high.reindex(day.unique()).shift().reindex(day).to_numpy()
    lo = d.low.reindex(day.unique()).shift().reindex(day).to_numpy()
    a = dn2.reindex(day.unique()).shift().reindex(day).fillna(False).to_numpy().astype(bool)
    b = up2.reindex(day.unique()).shift().reindex(day).fillna(False).to_numpy().astype(bool)
    c = df.close.to_numpy()
    sig = np.where(a & (c > hi), 1, np.where(b & (c < lo), -1, 0))
    return first_per(trend_ok(sig, df, trend), day)


def outside(df, trend=False):
    """Внешний день: вчера максимум выше и минимум ниже позавчерашних, закрытие у края → вход на открытии дня."""
    day = df.index.normalize()
    d = htf(df, "1D")
    ou = (d.high > d.high.shift()) & (d.low < d.low.shift())
    pos = (d.close - d.low) / (d.high - d.low)
    x = np.where(ou & (pos > 0.75), 1, np.where(ou & (pos < 0.25), -1, 0))
    x = pd.Series(x, index=d.index).reindex(day.unique()).shift().reindex(day).fillna(0).to_numpy()
    first = np.r_[True, np.asarray(day[1:] != day[:-1])]
    return trend_ok(np.where(first, x, 0), df, trend)


WAVE2 = [
    ("hik Hikkake 30 мин", lambda d: hik(d, "30min"), {}),
    ("hik Hikkake 2 ч", lambda d: hik(d, "2h"), {}),
    ("hik Hikkake H1, вес ×0.5", lambda d: hik(d), {"w": 0.5}),
    ("hik Hikkake H1, тейк 4R", lambda d: hik(d), {"tp_new": True}),
    ("ny по тренду > 0.75 ATR", lambda d: ny(d, 0.75, trend=True), {}),
    ("ny по тренду > 1.5 ATR", lambda d: ny(d, 1.5, trend=True), {}),
    ("ny по тренду > 1 ATR, 12:45", lambda d: ny(d, 1.0, 12, True), {}),
    ("ny по тренду > 1 ATR, 14:45", lambda d: ny(d, 1.0, 14, True), {}),
    ("tsm + пробой 10 ч", lambda d: tsm(d, 10), {}),
    ("tsm + пробой 30 ч", lambda d: tsm(d, 30), {}),
    ("pb2 два дня отката + пробой вчера, по тренду", lambda d: pb2(d), {}),
    ("pb2 без тренда", lambda d: pb2(d, False), {}),
    ("outside внешний день", lambda d: outside(d), {}),
    ("outside по тренду", lambda d: outside(d, True), {}),
]


def main2():
    real, mir = W.E.load_all()
    fr, fm = P7.wall(real[1]), P7.wall(mir[1])
    L = [HEAD]; print(HEAD, flush=True)
    for name, fn, kw in [("**как сейчас** (+983 %)", None, {})] + WAVE2:
        nr = {"x": fn(real[1])} if fn else None; nm = {"x": fn(mir[1])} if fn else None
        s = run(real, fr, nr, **kw); ss = run(real, fr, nr, slip=R.SLIP, **kw); sm = run(mir, fm, nm, **kw)
        L.append(row(name, s, ss, sm)); print(L[-1], flush=True)
        (ROOT / "reports" / "profit8_table2.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main2() if sys.argv[1:] == ["2"] else main()
