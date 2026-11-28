"""Стратегия «тренд → BOS → снятие ликвидности → зона → FVG → вход на возврате» (Simple strategy, chart.logic).

Продажа (покупка — зеркально):
1. Восходящий тренд по структуре: последний свинг-хай выше предыдущего, последний свинг-лой выше предыдущего
   (свинги — пивоты p/p, известны через p свечей).
2. BOS: последний свинг-хай пробил предыдущий (следует из п. 1).
3. Снятие ликвидности: свеча выходит выше последнего свинг-хая.
4. Зона предложения: от пика снятия вниз; стоп — над пиком + буфер.
5. FVG: в течение M свечей после снятия появляется медвежий разрыв (high[i] < low[i-2]) и свеча закрывается
   ниже снятого свинг-хая (снятие не удержалось).
6. Вход: лимит на продажу при возврате цены в FVG (нижняя граница или середина), ждём до K свечей.
7. Стоп над пиком снятия + 0.1 ATR. 8. Тейк N·R (весь объём) или как в боте (50 % на +1R, безубыток, тейк 3R).

Спред учтён (bid-свечи MT5, ask = bid + спред). Стоп и тейк в одной свече — стоп. Свеча исполнения задела
стоп — стоп. Одна сделка за раз.

    python scripts/liq_fvg_research.py
"""
from __future__ import annotations
import sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.filterwarnings("ignore")
from goldbot.data import load_mt5_csv, resample
from goldbot.indicators import atr, ema

SPLIT = pd.Timestamp("2025-07-01")
STRESS = 0.30


def setups(df, p=3, M=6, K=48, entry="edge", min_fvg=0.1, buf=0.1, min_sl=0.5, max_sl=6.0,
           ema_filter=False, rej=False):
    """Список (бар выставления лимита, направление, цена входа, стоп, последний бар ожидания)."""
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = atr(df, 14).to_numpy()
    e200 = ema(df["close"], 200).to_numpy()
    n = len(df)
    out = []
    SH, SL = [], []          # подтверждённые свинги: (цена, индекс)
    swept_h = swept_l = -1   # индекс свинга, который уже сняли
    pend = []                # [d, бар снятия, уровень, свинг-индекс]
    for i in range(n):
        k = i - p
        if k >= p:
            if h[k] == h[k - p:k + p + 1].max():
                SH.append((h[k], k))
            if l[k] == l[k - p:k + p + 1].min():
                SL.append((l[k], k))
        if np.isnan(a[i]):
            continue
        # 1–3: тренд по структуре + снятие ликвидности
        if len(SH) >= 2 and len(SL) >= 2:
            (h1, hi1), (h0, _) = SH[-1], SH[-2]
            (l1, li1), (l0, _) = SL[-1], SL[-2]
            up = h1 > h0 and l1 > l0 and (not ema_filter or c[i] > e200[i])
            dn = l1 < l0 and h1 < h0 and (not ema_filter or c[i] < e200[i])
            if up and hi1 != swept_h and h[i] > h1:
                swept_h = hi1; pend.append([-1, i, h1])
            if dn and li1 != swept_l and l[i] < l1:
                swept_l = li1; pend.append([1, i, l1])
        # 4–5: FVG после снятия
        keep = []
        for d, s, lvl in pend:
            if i - s > M:
                continue
            if i >= s + 2 and i >= 2:
                if d == -1:
                    gap_top, gap_bot = l[i - 2], h[i]
                    ok = gap_bot < gap_top and gap_top - gap_bot >= min_fvg * a[i] and c[i] < lvl
                    if rej:
                        ok = ok and c[s] < lvl
                    if ok:
                        peak = h[s:i + 1].max()
                        px = gap_bot if entry == "edge" else (gap_top + gap_bot) / 2
                        stop = peak + buf * a[i]
                        if min_sl * a[i] <= stop - px <= max_sl * a[i]:
                            out.append((i, -1, px, stop, i + K))
                        continue
                else:
                    gap_bot, gap_top = h[i - 2], l[i]
                    ok = gap_bot < gap_top and gap_top - gap_bot >= min_fvg * a[i] and c[i] > lvl
                    if rej:
                        ok = ok and c[s] > lvl
                    if ok:
                        trough = l[s:i + 1].min()
                        px = gap_top if entry == "edge" else (gap_top + gap_bot) / 2
                        stop = trough - buf * a[i]
                        if min_sl * a[i] <= px - stop <= max_sl * a[i]:
                            out.append((i, 1, px, stop, i + K))
                        continue
            keep.append([d, s, lvl])
        pend = keep
    return out


def trade(df, setups_, tp_r=4.0, bot=False):
    """Исполнение лимитов и сопровождение. Возвращает список сделок."""
    o, h, l = (df[k].to_numpy() for k in ("open", "high", "low"))
    spr = df.spread.to_numpy()
    n = len(o); res = []; busy = -1
    for (s, d, px, stop, last) in setups_:
        if s < busy:
            continue
        # ждём исполнения
        fill = None
        for j in range(s + 1, min(last, n - 1) + 1):
            if d == -1:
                if h[j] + spr[j] >= stop:      # цена ушла за стоп, не дав входа по нашей цене? — отмена
                    if h[j] >= px:             # bid дошёл до входа в этой же свече — вход и стоп
                        fill = j
                    break
                if h[j] >= px:
                    fill = j; break
            else:
                if l[j] <= stop:
                    if l[j] + spr[j] <= px:
                        fill = j
                    break
                if l[j] + spr[j] <= px:
                    fill = j; break
        if fill is None:
            continue
        dist = abs(px - stop)
        tp = px + d * (3.0 if bot else tp_r) * dist
        part = px + d * dist
        rest, r, part_done, cur = 1.0, 0.0, False, stop
        j = fill; new = None; done = False
        while j < n:
            if new is not None:
                cur, new = new, None
            bad = (l[j] if d == 1 else h[j] + spr[j])
            good = (h[j] if d == 1 else l[j] + spr[j])
            if (bad - cur) * d <= 0:
                r += rest * (cur - px) * d / dist; done = True; break
            if j > fill or True:
                if bot and not part_done and (good - part) * d >= 0 and j > fill:
                    r += 0.5; rest -= 0.5; part_done = True; new = px + d * spr[j]
                if j > fill and (good - tp) * d >= 0:
                    r += rest * (tp - px) * d / dist; done = True; break
            j += 1
        if not done:
            break
        res.append(dict(i=fill, j=j, d=d, r=r, dist=dist, t=df.index[fill]))
        busy = j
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


def variants():
    V = []
    for tf in ("15min", "5min", "1h"):
        for tp in (2.0, 3.0, 4.0, 5.0):
            V.append((f"{tf}, тейк {tp:g}R", tf, dict(), dict(tp_r=tp)))
        V.append((f"{tf}, как в боте (50 % на 1R, безубыток, 3R)", tf, dict(), dict(bot=True)))
    V += [
        ("15min, тейк 4R, вход в середине FVG", "15min", dict(entry="mid"), dict(tp_r=4.0)),
        ("15min, тейк 4R, свеча снятия закрылась обратно", "15min", dict(rej=True), dict(tp_r=4.0)),
        ("15min, тейк 4R, тренд ещё и по EMA200", "15min", dict(ema_filter=True), dict(tp_r=4.0)),
        ("15min, тейк 4R, свинги 5/5", "15min", dict(p=5), dict(tp_r=4.0)),
        ("15min, тейк 4R, FVG ≥ 0.3 ATR", "15min", dict(min_fvg=0.3), dict(tp_r=4.0)),
        ("15min, тейк 4R, ждём вход до 4 ч", "15min", dict(K=16), dict(tp_r=4.0)),
        ("15min, тейк 4R, стоп не ближе 1 ATR", "15min", dict(min_sl=1.0), dict(tp_r=4.0)),
        ("1h, тейк 4R, свинги 5/5", "1h", dict(p=5), dict(tp_r=4.0)),
        ("1h, тейк 4R, свеча снятия закрылась обратно", "1h", dict(rej=True), dict(tp_r=4.0)),
        ("15min, тейк 4R, свинги 8/8", "15min", dict(p=8), dict(tp_r=4.0)),
        ("15min, тейк 4R, свинги 5/5, FVG ≥ 0.3 ATR", "15min", dict(p=5, min_fvg=0.3), dict(tp_r=4.0)),
        ("30min, тейк 4R, свинги 5/5", "30min", dict(p=5), dict(tp_r=4.0)),
    ]
    for p in (4, 5, 6, 7):
        for tp in (3.0, 4.0, 5.0):
            V.append((f"1h, свинги {p}/{p}, тейк {tp:g}R", "1h", dict(p=p), dict(tp_r=tp)))
    V += [
        ("1h, свинги 5/5, как в боте", "1h", dict(p=5), dict(bot=True)),
        ("1h, свинги 5/5, тейк 4R, ждём вход до 12 ч", "1h", dict(p=5, K=12), dict(tp_r=4.0)),
        ("1h, свинги 5/5, тейк 4R, FVG до 10 свечей после снятия", "1h", dict(p=5, M=10), dict(tp_r=4.0)),
        ("4h, свинги 3/3, тейк 4R", "4h", dict(p=3), dict(tp_r=4.0)),
    ]
    return V


def main():
    m5 = load_mt5_csv(); mm5 = mirror(m5)
    cache = {}
    L = [HEAD]; print(HEAD, flush=True)
    for name, tf, sk, tk in variants():
        if tf not in cache:
            cache[tf] = (resample(m5, tf), resample(mm5, tf))
        df, dm = cache[tf]
        s = stats(trade(df, setups(df, **sk), **tk))
        m = stats(trade(dm, setups(dm, **sk), **tk))
        L.append(row(name, s, m)); print(L[-1], flush=True)
    out = Path(__file__).resolve().parent.parent / "reports" / "liq_fvg_table.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
