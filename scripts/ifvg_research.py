"""Стратегия из видео (06.12.2026, узбекский трейдер, OANDA XAUUSD): FVG после обновления минимума / максимума.

Три сетапа (покупка; продажа — зеркально):
  A. «FVG по тренду»: цена пробила последний свинг-хай (обновила максимум), в этом движении остался бычий FVG
     (low 3-й свечи > high 1-й). Цена вернулась в FVG → покупка от верхней границы FVG (лимит).
  B. «IFVG»: цена пробила свинг-лой (снятие минимума), в этом падении остался медвежий FVG. Потом свеча
     закрылась ВЫШЕ FVG (FVG «пробит» и стал IFVG) → покупка по закрытию этой свечи.
     Цель — ближайший максимум сверху (свинг-хай перед падением).
  C. «Два FVG пересекаются» (главный у автора): как B, но в рывке вверх, пробившем медвежий FVG, остался
     бычий FVG, и он пересекается с медвежьим. Цена вернулась в зону пересечения → покупка (лимит).

Стоп: A — за FVG + 0.1 ATR (или за свинг); B, C — за минимум снятия + 0.1 ATR. Тейк — N·R, ближайший свинг
или «как в боте» (50 % на +1R, безубыток, 3R). Спред из свечей MT5, стоп и тейк в одной свече — стоп.

Часть 2: лучшие варианты добавляются 12-й стратегией к боту как сейчас (11 стратегий с pdl, +863 %):
стоп 2 ATR, 50 % на +1R, тейк 3R, вес 1 — как у остальных.

    python scripts/ifvg_research.py            # отдельно: reports/ifvg_table.md
    python scripts/ifvg_research.py bot        # в портфеле бота: reports/ifvg_bot_table.md
"""
from __future__ import annotations
import sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
warnings.filterwarnings("ignore")
from goldbot.data import load_mt5_csv, resample
from goldbot.indicators import atr

SPLIT = pd.Timestamp("2025-07-01")
STRESS = 0.30
ROOT = Path(__file__).resolve().parent.parent


def flip(df):
    """Зеркало цены через ноль: продажи ищем как покупки на перевёрнутом графике."""
    return df.assign(open=-df.open, high=-df.low, low=-df.high, close=-df.close)


def _setups_buy(df, kind, p=3, W=3, K=24, min_fvg=0.1, buf=0.1, min_sl=0.3, max_sl=8.0, stop_mode="fvg"):
    """Покупки. Возвращает (бар появления, бар-лимит ожидания, цена входа или None = рынок след. свечи,
    стоп, цель-свинг или nan)."""
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = atr(df, 14).to_numpy()
    n = len(df); out = []
    SH, SL = [], []
    used_h = used_l = -1
    pend = []  # [бар пробоя, уровень, свинг-индекс]
    for i in range(n):
        k = i - p
        if k >= p:
            if h[k] == h[k - p:k + p + 1].max():
                SH.append((h[k], k))
            if l[k] == l[k - p:k + p + 1].min():
                SL.append((l[k], k))
        if np.isnan(a[i]) or not SH or not SL:
            continue
        if kind == "A":
            hv, hi_ = SH[-1]
            if hi_ != used_h and h[i] > hv:          # обновили максимум
                used_h = hi_
                # бычий FVG в движении пробоя: свечи [i-W, i+2]
                for j in range(max(2, i - W), min(n, i + 3)):
                    if l[j] > h[j - 2] and l[j] - h[j - 2] >= min_fvg * a[i]:
                        top, bot = l[j], h[j - 2]
                        stop = (bot - buf * a[i]) if stop_mode == "fvg" else (SL[-1][0] - buf * a[i])
                        if min_sl * a[i] <= top - stop <= max_sl * a[i]:
                            out.append((max(i, j), max(i, j) + K, top, stop, np.nan, bot))  # сетап известен с бара max(i, j)
                        break
        else:
            lv, li_ = SL[-1]
            if li_ != used_l and l[i] < lv:          # сняли минимум
                used_l = li_
                target = SH[-1][0] if SH[-1][1] < i else np.nan
                pend.append([i, lv, target])
            keep = []
            for s, lv_, target in pend:
                if i - s > K:
                    continue
                # медвежий FVG в падении, обновившем минимум: свечи [s-W, s+2]
                fv = None
                for j in range(max(2, s - W), min(i + 1, s + 3)):
                    if h[j] < l[j - 2] and l[j - 2] - h[j] >= min_fvg * a[s]:
                        fv = (j, l[j - 2], h[j])   # верх, низ
                if fv is None:
                    if i < s + 3:
                        keep.append([s, lv_, target])
                    continue
                j, top, bot = fv
                if i <= j:
                    keep.append([s, lv_, target]); continue
                if c[i] > top:                       # FVG пробит вверх → IFVG
                    low = l[s:i + 1].min()
                    stop = low - buf * a[i]
                    if kind == "B":
                        if min_sl * a[i] <= c[i] - stop <= max_sl * a[i]:
                            out.append((i, i, None, stop, target, top))
                    else:  # C: бычий FVG рывка вверх пересекается с медвежьим
                        for m in range(j + 1, min(n, i + 3)):
                            if m >= 2 and l[m] > h[m - 2] and l[m] - h[m - 2] >= min_fvg * a[i]:
                                ot, ob = min(top, l[m]), max(bot, h[m - 2])
                                if ot > ob:
                                    low2 = l[min(s, m):max(i, m) + 1].min(); stop = low2 - buf * a[i]
                                    if min_sl * a[i] <= ot - stop <= max_sl * a[i]:
                                        out.append((max(i, m), max(i, m) + K, ot, stop, target, ob))
                                    break
                    continue
                keep.append([s, lv_, target])
            pend = keep
    return out


def setups(df, kind, **kw):
    """(бар, направление, ...) для покупок и продаж."""
    S = [(s, 1, last, px, st, tg) for s, last, px, st, tg, _ in _setups_buy(df, kind, **kw)]
    for s, last, px, st, tg, _ in _setups_buy(flip(df), kind, **kw):
        S.append((s, -1, last, None if px is None else -px, -st, -tg))
    return sorted(S)


def trade(df, S, tp_r=3.0, bot=False, struct=False, min_rr=1.0, one=True):
    """Исполнение: px=None — рынок по открытию следующей свечи, иначе лимит до бара last.
    bid-свечи, ask = bid + спред."""
    o, h, l = (df[k].to_numpy() for k in ("open", "high", "low"))
    spr = df.spread.to_numpy()
    n = len(o); res = []; busy = -1
    for (s, d, last, px, stop, tgt) in S:
        if s < busy or s + 1 >= n:
            continue
        fill = None
        if px is None:
            fill = s + 1
            px = o[fill] + (spr[fill] if d == 1 else 0.0)
            if (px - stop) * d <= 0:
                continue
        else:
            for j in range(s + 1, min(last, n - 1) + 1):
                ask_l, bid_h = l[j] + spr[j], h[j]
                if d == 1:
                    if l[j] <= stop:
                        if ask_l <= px:
                            fill = j
                        break
                    if ask_l <= px:
                        fill = j; break
                else:
                    if bid_h + spr[j] >= stop:
                        if bid_h >= px:
                            fill = j
                        break
                    if bid_h >= px:
                        fill = j; break
        if fill is None:
            continue
        dist = abs(px - stop)
        if struct:
            if np.isnan(tgt) or (tgt - px) * d < min_rr * dist:
                continue
            tp = tgt
        else:
            tp = px + d * (3.0 if bot else tp_r) * dist
        part = px + d * dist
        rest, r, part_done, cur = 1.0, 0.0, False, stop
        j = fill; new = None; done = False
        while j < n:
            if new is not None:
                cur, new = new, None
            bad = l[j] if d == 1 else h[j] + spr[j]
            good = h[j] if d == 1 else l[j] + spr[j]
            if (bad - cur) * d <= 0:
                r += rest * (cur - px) * d / dist; done = True; break
            if j > fill:
                if bot and not part_done and (good - part) * d >= 0:
                    r += 0.5; rest -= 0.5; part_done = True; new = px + d * spr[j]
                if (good - tp) * d >= 0:
                    r += rest * (tp - px) * d / dist; done = True; break
            j += 1
        if not done:
            break
        res.append(dict(i=fill, j=j, d=d, r=r, dist=dist, t=df.index[fill]))
        busy = j if one else -1
    return res


def stats(tr):
    if not tr:
        return dict(n=0, wr=0, tot=0, avg=0, dd=0, a=0, b=0, st=0, y={})
    r = np.array([x["r"] for x in tr]); t = pd.DatetimeIndex([x["t"] for x in tr])
    eq = np.cumsum(r); dd = (np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max()
    rs = r - np.array([STRESS / x["dist"] for x in tr])
    y = {yr: r[t.year == yr].sum() for yr in (2024, 2025, 2026)}
    return dict(n=len(r), wr=(r > 0).mean(), tot=r.sum(), avg=r.mean(), dd=dd,
                a=r[t < SPLIT].sum(), b=r[t >= SPLIT].sum(), st=rs.sum(), y=y)


def mirror(m5):
    k = 2 * m5.close.mean()
    return m5.assign(open=k - m5.open, high=k - m5.low, low=k - m5.high, close=k - m5.close)


HEAD = ("| Вариант | Сделок | В плюсе | Итог | На сделку | Просадка | 2024 | 2025 | 2026 | до 07.2025 | после 07.2025 "
        "| Стресс +0.30 $ | Зеркало |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")


def row(name, s, m):
    return (f"| {name} | {s['n']} | {s['wr']:.0%} | {s['tot']:+.0f}R | {s['avg']:+.3f}R | {s['dd']:.0f}R "
            f"| {s['y'].get(2024, 0):+.0f}R | {s['y'].get(2025, 0):+.0f}R | {s['y'].get(2026, 0):+.0f}R "
            f"| {s['a']:+.0f}R | {s['b']:+.0f}R | {s['st']:+.0f}R | {m['tot']:+.0f}R |")


TFS = ("15min", "30min", "1h", "2h", "4h")


def variants():
    V = []
    for kind, nm in (("A", "A: FVG по тренду"), ("B", "B: IFVG"), ("C", "C: два FVG")):
        for tf in TFS:
            for ex, en in ((dict(tp_r=2.0), "тейк 2R"), (dict(tp_r=3.0), "тейк 3R"), (dict(bot=True), "как в боте"),
                           (dict(struct=True), "цель — ближайший свинг")):
                if kind == "A" and ex.get("struct"):
                    continue
                V.append((f"{nm}, {tf}, {en}", kind, tf, {}, ex))
    # соседние настройки на H1
    for kind in ("A", "B", "C"):
        for p in (2, 5):
            V.append((f"{kind}, 1h, свинги {p}/{p}, как в боте", kind, "1h", dict(p=p), dict(bot=True)))
        V.append((f"{kind}, 1h, FVG ≥ 0.3 ATR, как в боте", kind, "1h", dict(min_fvg=0.3), dict(bot=True)))
    V.append(("A, 1h, стоп за свинг, как в боте", "A", "1h", dict(stop_mode="swing"), dict(bot=True)))
    V.append(("A, 15min, стоп за свинг, как в боте", "A", "15min", dict(stop_mode="swing"), dict(bot=True)))
    return V


def main():
    m5 = load_mt5_csv(); mm5 = mirror(m5)
    cache = {}
    L = [HEAD]; print(HEAD, flush=True)
    for name, kind, tf, kw, ex in variants():
        if tf not in cache:
            cache[tf] = (resample(m5, tf), resample(mm5, tf))
        df, dm = cache[tf]
        s = stats(trade(df, setups(df, kind, **kw), **ex))
        m = stats(trade(dm, setups(dm, kind, **kw), **ex))
        L.append(row(name, s, m)); print(L[-1], flush=True)
    (ROOT / "reports" / "ifvg_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- часть 2: в портфеле бота
def signals(df15, tf="1h", kind="C", **kw):
    """Сигнал на свече M15, на которой исполнился бы лимит (C, A) или закрылась свеча пробоя FVG (B).
    Каждое исполнение — отдельный сигнал (одновременные сделки разруливает портфель бота)."""
    nat = df15 if tf == "15min" else df15.resample(tf, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "spread": "max"}).dropna()
    h15, l15 = df15.high.to_numpy(), df15.low.to_numpy()
    spr15 = df15.spread.to_numpy() if "spread" in df15 else np.full(len(df15), 0.25)
    pos = df15.index.get_indexer
    step = pd.Timedelta(tf) - pd.Timedelta("15min")
    sig = np.zeros(len(df15), dtype=np.int8)
    h, l = nat.high.to_numpy(), nat.low.to_numpy(); n = len(nat)
    for (s, d, last, px, stop, tgt) in setups(nat, kind, **kw):
        if px is None:                                   # B — по закрытию свечи пробоя
            k = pos([nat.index[s] + step])[0]
            if k >= 0:
                sig[k] = d
            continue
        for j in range(s + 1, min(last, n - 1) + 1):
            if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):
                break
            if (d == 1 and l[j] <= px) or (d == -1 and h[j] >= px):
                a0 = pos([nat.index[j]])[0]
                if a0 < 0:
                    break
                b0 = min(len(df15), a0 + int(pd.Timedelta(tf) / pd.Timedelta("15min")))
                for k in range(a0, b0):                 # первая M15 внутри свечи, дошедшая до цены входа
                    if (d == 1 and l15[k] + spr15[k] <= px) or (d == -1 and h15[k] >= px):
                        sig[k] = d; break
                break
    return sig


def bot_variants():
    from goldbot.strategies.popular import prev_day_rebound
    V = [("**как сейчас** (11 стратегий с pdl, +863 %)", None)]
    for tf in ("30min", "1h", "2h"):
        V.append((f"+ C «два FVG», {tf}", dict(kind="C", tf=tf)))
    V += [("+ C «два FVG», 1h, свинги 2/2", dict(kind="C", tf="1h", p=2)),
          ("+ C «два FVG», 1h, свинги 5/5", dict(kind="C", tf="1h", p=5)),
          ("+ C «два FVG», 1h, FVG ≥ 0.3 ATR", dict(kind="C", tf="1h", min_fvg=0.3)),
          ("+ C «два FVG», 1h, ждём вход до 12 ч", dict(kind="C", tf="1h", K=12)),
          ("+ B «IFVG», 1h", dict(kind="B", tf="1h")),
          ("+ A «FVG по тренду», 2h", dict(kind="A", tf="2h"))]
    out = []
    for name, kw in V:
        if kw is None:
            out.append((name, lambda df, D: {"pdl": prev_day_rebound(df)}, 1.0))
        else:
            out.append((name, lambda df, D, kw=kw: {"pdl": prev_day_rebound(df), "ifvg": signals(df, **kw)}, 1.0))
    out.append(("+ C «два FVG», 1h, вес 0.6", out[2][1], 0.6))
    return out


def brun(PL, real, fn, wts, slip=0.0):
    """pdlevels_research.run с весом по каждой стратегии; Сделок/средний R — только по ifvg."""
    P6, NC, W = PL.P6, PL.NC, PL.W
    D, df, pin, Ex, F = real
    extra = fn(df, D); keys = list(extra)
    NC.KEYS10 = PL.KEYS10 + keys
    W.W.update({k: wts.get(k, 1.0) for k in keys})
    got = []; orig = P6.G.report

    def rep_(t, idx):
        got.extend(t); return orig(t, idx)
    P6.G.report = rep_
    try:
        rep = P6.run((D, df, pin, {**Ex, **extra}, F), slip=slip, mom=1.5, mom_r=1.0)
    finally:
        P6.G.report = orig; NC.KEYS10 = PL.KEYS10
        for k in keys:
            W.W.pop(k, None)
    mine = [x for x in got if x["key"] == "ifvg"]
    rep["np"] = len(mine)
    rep["rp"] = float(np.mean([x["r"] for x in mine])) if mine else 0.0
    return rep


def bot_main():
    import pdlevels_research as PL
    import indicator_research as R
    real, mir = PL.W.E.load_all()
    H = ("| Вариант | Сделок всего | Сделок FVG | Их средний R | Итог | Просадка | Итог/просадка | до 07.2025 | после 07.2025 "
         "| Стресс +0.30 $ | Зеркало |\n|---|---|---|---|---|---|---|---|---|---|---|")
    L = [H]; print(H, flush=True)
    for name, fn, w in bot_variants():
        wts = {"pdl": 1.0, "ifvg": w}
        s, ss, sm = brun(PL, real, fn, wts), brun(PL, real, fn, wts, slip=R.SLIP), brun(PL, mir, fn, wts)
        # средний R только по новой стратегии
        L.append(f"| {name} | {s['n']} | {s['np']} | {s['rp']:+.2f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['tot'] / s['dd']:.1f} "
                 f"| {s['a']:+.0f} % | {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (ROOT / "reports" / "ifvg_bot_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    bot_main() if sys.argv[1:] == ["bot"] else main()
