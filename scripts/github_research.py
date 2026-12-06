"""Популярные открытые индикаторы с GitHub / TradingView (06.12.2026) — проверка как 12-я стратегия
на боте как сейчас (11 стратегий с pdl, повторный вход, потолок риска 1.5 %, стоп дня, защита перед NFP/CPI/ФРС,
лот ×1.5 при подтверждённом направлении; база +863 %).

Формулы переписаны с нуля по открытым описаниям (код с GitHub не копировался):
  UT Bot (ATR trailing stop), HalfTrend, SSL Channel, QQE, WaveTrend (LazyBear), Range Filter,
  Williams %R, ордер-блоки Smart Money Concepts (по описанию пакета smart-money-concepts, MIT).
Только короткие настройки: живому боту хватает ~1000 свечей M15 (≈250 H1 / 62 H4).

    python scripts/github_research.py      # таблица: reports/github_table.md
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdlevels_research as PL
import indicator_research as R
from goldbot.strategies.research import htf_trend
from goldbot.strategies.popular import prev_day_rebound

OFF = {"1h": pd.Timedelta(minutes=45), "4h": pd.Timedelta(hours=3, minutes=45)}


def tf(df, rule):
    return df.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def back(x, h, df, rule):
    s = pd.Series(np.asarray(x), index=h.index + OFF[rule])
    return s.reindex(df.index).fillna(0).to_numpy().astype(np.int8)


def flips(state):
    state = np.asarray(state)
    prev = np.r_[0, state[:-1]]
    return np.where((state != prev) & (prev != 0), state, 0)


def atr(h, n):
    pc = h.close.shift()
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def rsi(c, n):
    d = pd.Series(c).diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).to_numpy()


# --- индикаторы (на свечах старшего ТФ h), возвращают состояние или сигнал ----------------------
def ut_bot(h, key=1.0, n=10):
    c = h.close.to_numpy(); a = key * atr(h, n); ts = np.zeros(len(c)); st = np.zeros(len(c), int)
    for i in range(1, len(c)):
        p = ts[i - 1]
        if c[i] > p and c[i - 1] > p:
            ts[i] = max(p, c[i] - a[i])
        elif c[i] < p and c[i - 1] < p:
            ts[i] = min(p, c[i] + a[i])
        else:
            ts[i] = c[i] - a[i] if c[i] > p else c[i] + a[i]
        st[i] = 1 if c[i] > ts[i] else -1
    return flips(st)


def halftrend(h, amp=2, dev=2.0):
    hi, lo, c = h.high.to_numpy(), h.low.to_numpy(), h.close.to_numpy()
    hma = pd.Series(hi).rolling(amp).mean().to_numpy(); lma = pd.Series(lo).rolling(amp).mean().to_numpy()
    hh = pd.Series(hi).rolling(amp).max().to_numpy(); ll = pd.Series(lo).rolling(amp).min().to_numpy()
    trend = 0; nxt = 0; maxl = lo[0]; minh = hi[0]; up = dn = c[0]; st = np.zeros(len(c), int)
    for i in range(amp, len(c)):
        if nxt == 1:
            maxl = max(ll[i], maxl)
            if hma[i] < maxl and c[i] < lo[i - 1]:
                trend, nxt, minh = 1, 0, hh[i]
        else:
            minh = min(hh[i], minh)
            if lma[i] > minh and c[i] > hi[i - 1]:
                trend, nxt, maxl = 0, 1, ll[i]
        st[i] = 1 if trend == 0 else -1
    return flips(st)


def ssl(h, n=10):
    sh = h.high.rolling(n).mean().to_numpy(); sl = h.low.rolling(n).mean().to_numpy(); c = h.close.to_numpy()
    hlv = np.zeros(len(c), int)
    for i in range(1, len(c)):
        hlv[i] = 1 if c[i] > sh[i] else (-1 if c[i] < sl[i] else hlv[i - 1])
    return flips(hlv)


def qqe(h, n=14, sf=5, k=4.236):
    r = pd.Series(rsi(h.close.to_numpy(), n)).ewm(span=sf, adjust=False).mean()
    d = r.diff().abs().ewm(alpha=1 / (2 * n - 1), adjust=False).mean().ewm(alpha=1 / (2 * n - 1), adjust=False).mean() * k
    r = r.to_numpy(); d = d.to_numpy(); lb = np.zeros(len(r)); sb = np.zeros(len(r)); tr = np.ones(len(r), int); line = np.zeros(len(r))
    for i in range(1, len(r)):
        nl, ns = r[i] - d[i], r[i] + d[i]
        lb[i] = max(lb[i - 1], nl) if r[i - 1] > lb[i - 1] and r[i] > lb[i - 1] else nl
        sb[i] = min(sb[i - 1], ns) if r[i - 1] < sb[i - 1] and r[i] < sb[i - 1] else ns
        if r[i] > sb[i - 1] and r[i - 1] <= sb[i - 1]:
            tr[i] = 1
        elif r[i] < lb[i - 1] and r[i - 1] >= lb[i - 1]:
            tr[i] = -1
        else:
            tr[i] = tr[i - 1]
    return flips(tr)


def wavetrend(h, n1=10, n2=21, ob=53, os_=-53, zone=True):
    ap = (h.high + h.low + h.close) / 3
    esa = ap.ewm(span=n1, adjust=False).mean(); d = (ap - esa).abs().ewm(span=n1, adjust=False).mean()
    ci = (ap - esa) / (0.015 * d)
    w1 = ci.ewm(span=n2, adjust=False).mean(); w2 = w1.rolling(4).mean()
    w1, w2 = w1.to_numpy(), w2.to_numpy()
    up = (w1 > w2) & (np.r_[np.nan, w1[:-1]] <= np.r_[np.nan, w2[:-1]])
    dn = (w1 < w2) & (np.r_[np.nan, w1[:-1]] >= np.r_[np.nan, w2[:-1]])
    if zone:
        up &= w1 < os_; dn &= w1 > ob
    return np.where(up, 1, np.where(dn, -1, 0))


def range_filter(h, n=50, mult=3.0):
    c = h.close.to_numpy()
    ar = pd.Series(np.abs(np.diff(c, prepend=c[0]))).ewm(span=n, adjust=False).mean()
    sr = (ar.ewm(span=2 * n - 1, adjust=False).mean() * mult).to_numpy()
    f = np.zeros(len(c)); f[0] = c[0]; st = np.zeros(len(c), int)
    for i in range(1, len(c)):
        p = f[i - 1]
        f[i] = max(p, c[i] - sr[i]) if c[i] > p else min(p, c[i] + sr[i])
        st[i] = 1 if f[i] > p else (-1 if f[i] < p else st[i - 1])
    return flips(st)


def williams(h, n=14, lo=-80, hi=-20):
    hh = h.high.rolling(n).max(); ll = h.low.rolling(n).min()
    w = (-100 * (hh - h.close) / (hh - ll)).to_numpy(); p = np.r_[np.nan, w[:-1]]
    return np.where((p < lo) & (w >= lo), 1, np.where((p > hi) & (w <= hi), -1, 0))


def order_blocks(h, swing=5, life=30):
    """SMC: пробой последнего свинга (BOS) закрытием → ордер-блок = последняя противоположная свеча перед импульсом;
    первый возврат цены в зону блока (в пределах life свечей) → вход по направлению пробоя."""
    o, hi, lo, c = (h[k].to_numpy() for k in ("open", "high", "low", "close"))
    n = len(c); sig = np.zeros(n, int)
    sh = pd.Series(hi).rolling(2 * swing + 1, center=True).max().to_numpy() == hi
    sl = pd.Series(lo).rolling(2 * swing + 1, center=True).min().to_numpy() == lo
    last_h = last_l = None; obs = []
    for i in range(n):
        j = i - swing
        if j >= 0 and sh[j]:
            last_h = (j, hi[j])
        if j >= 0 and sl[j]:
            last_l = (j, lo[j])
        if last_h and c[i] > last_h[1] and (i == 0 or c[i - 1] <= last_h[1]):
            k = next((t for t in range(i, last_h[0] - 1, -1) if c[t] < o[t]), None)
            if k is not None:
                obs.append([1, lo[k], hi[k], i]); last_h = None
        if last_l and c[i] < last_l[1] and (i == 0 or c[i - 1] >= last_l[1]):
            k = next((t for t in range(i, last_l[0] - 1, -1) if c[t] > o[t]), None)
            if k is not None:
                obs.append([-1, lo[k], hi[k], i]); last_l = None
        keep = []
        for ob in obs:
            d, b, t, born = ob
            if i - born > life or i == born:
                if i - born <= life:
                    keep.append(ob)
                continue
            if (d == 1 and c[i] < b) or (d == -1 and c[i] > t):
                continue  # блок пробит — удалить
            if d == 1 and lo[i] <= t and c[i] > b:
                sig[i] = 1; continue
            if d == -1 and hi[i] >= b and c[i] < t:
                sig[i] = -1; continue
            keep.append(ob)
        obs = keep
    return sig


def run(real, fn, slip=0.0):
    D, df, pin, Ex, F = real
    extra = fn(df, D)
    if not isinstance(extra, dict):
        extra = {"pdl": extra}
    keys = list(extra)
    PL.NC.KEYS10 = PL.KEYS10 + keys
    PL.W.W.update({k: 1.0 for k in keys})
    got = []; orig = PL.P6.G.report

    def rep_(t, idx):
        got.extend(t)
        return orig(t, idx)
    PL.P6.G.report = rep_
    try:
        rep = PL.P6.run((D, df, pin, {**Ex, **extra}, F), slip=slip, mom=1.5, mom_r=1.0)
    finally:
        PL.P6.G.report = orig; PL.NC.KEYS10 = PL.KEYS10
        for k in keys:
            PL.W.W.pop(k, None)
    mine = [x for x in got if x["key"] == "gh"]
    rep["np"] = len(mine); rep["rp"] = float(np.mean([x["r"] for x in mine])) if mine else 0.0
    return rep


def mk(ind, rule, trend=False, **kw):
    def f(df, D):
        h = tf(df, rule)
        s = back(ind(h, **kw), h, df, rule)
        if trend:
            s = np.where(s == htf_trend(df, "1D", 50), s, 0).astype(np.int8)
        return {"pdl": prev_day_rebound(df), "gh": s}
    return f


def variants():
    V = [("**как сейчас** (11 стратегий, +863 %)", lambda df, D: prev_day_rebound(df))]
    for rule in ("1h", "4h"):
        T = rule.upper()
        V += [(f"UT Bot {T} (ATR10 ×1)", mk(ut_bot, rule)),
              (f"UT Bot {T} (ATR10 ×2)", mk(ut_bot, rule, key=2.0)),
              (f"UT Bot {T} ×2, по дневному тренду", mk(ut_bot, rule, trend=True, key=2.0)),
              (f"HalfTrend {T} (2)", mk(halftrend, rule)),
              (f"HalfTrend {T} (3), по тренду", mk(halftrend, rule, trend=True, amp=3)),
              (f"SSL Channel {T} (10)", mk(ssl, rule)),
              (f"SSL Channel {T} (10), по тренду", mk(ssl, rule, trend=True)),
              (f"QQE {T} (14/5/4.236)", mk(qqe, rule)),
              (f"QQE {T}, по тренду", mk(qqe, rule, trend=True)),
              (f"WaveTrend {T} (10/21), крест в зонах ±53", mk(wavetrend, rule)),
              (f"WaveTrend {T}, любой крест, по тренду", mk(wavetrend, rule, trend=True, zone=False)),
              (f"Range Filter {T} (50, ×3)", mk(range_filter, rule)),
              (f"Range Filter {T}, по тренду", mk(range_filter, rule, trend=True)),
              (f"Williams %R {T} (14), выход из зон, по тренду", mk(williams, rule, trend=True)),
              (f"Ордер-блоки SMC {T} (свинг 5)", mk(order_blocks, rule)),
              (f"Ордер-блоки SMC {T}, по тренду", mk(order_blocks, rule, trend=True)),
              (f"Ордер-блоки SMC {T} (свинг 3), по тренду", mk(order_blocks, rule, trend=True, swing=3))]
    return V


HEAD = ("| Вариант | Сделок всего | Сделок новой | Её средний R | Итог | Просадка | Итог/просадка | до 07.2025 | после 07.2025 "
        "| Стресс +0.30 $ | Зеркало |\n|---|---|---|---|---|---|---|---|---|---|---|")


def main(only=None):
    real, mir = PL.W.E.load_all()
    L = [HEAD]; print(HEAD, flush=True)
    for name, fn in variants():
        if only and not any(o in name for o in only):
            continue
        s, ss, sm = run(real, fn), run(real, fn, slip=R.SLIP), run(mir, fn)
        L.append(f"| {name} | {s['n']} | {s['np']} | {s['rp']:+.2f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % "
                 f"| {s['tot'] / s['dd']:.1f} | {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "github_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
