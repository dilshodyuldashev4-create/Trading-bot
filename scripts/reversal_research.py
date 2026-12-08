"""Вход на развороте «как профессионал» (08.12.2026).

Идея пользователя: цена долго растёт, и от конкретного уровня начинается разворот вниз (и наоборот).
Плюс вопрос: сделки с маленьким стопом и большим тейком (стоп 30 пипсов, тейк 300 = 1:10).

Уже проверено раньше и здесь не повторяется: свечные паттерны (candle_research), RSI-дивергенция H1
(indicator_research), Turtle Soup, Боллинджер, RSI(2), снятие + слом структуры по тренду (liquidity_research),
снятие + FVG (liq_fvg), отбой от уровней прошлого дня (pdl, уже в боте), два FVG (fvg2_h1, уже в боте).

Новые сетапы (продажа; покупка — зеркально):
  S. «Снятие уровня + слом структуры»: цена прокалывает крупный уровень (максимум прошлой недели, максимум
     N дней), затем на младшем ТФ закрывается ниже последнего локального минимума (слом структуры) и ниже
     уровня. Вход по закрытию свечи слома, стоп за пиком прокола.
     Фильтры: «перегрев» — перед проколом цена прошла ≥ X дневных ATR от минимума; дивергенция RSI на пике.
  D. «Двойная вершина»: второй подход к свинг-хаю H1 (в пределах 0.3 ATR), закрытие ниже, затем слом
     структуры на M15.
  M. «Дивергенция MACD на H4»: новый максимум H4, гистограмма MACD ниже, чем на прошлом максимуме, и
     свеча H4 закрылась ниже предыдущей.
  V. «Отбой от VWAP дня ±2.5σ»: свеча вышла за верхнюю полосу и закрылась обратно внутри.
  K. «Круглый уровень»: прокол уровня, кратного 50 $, после хода ≥ 2 дневных ATR, закрытие обратно.

Выходы: «как в боте» (50 % на +1R, безубыток, 3R), тейк 3R / 5R / 10R со стопом за пиком;
фиксированный стоп 30 пипсов (3 $) и тейк 300 пипсов (30 $).

    python scripts/reversal_research.py           # отдельно: reports/reversal_table.md
    python scripts/reversal_research.py bot       # 13-й стратегией в боте: reports/reversal_bot_table.md
"""
from __future__ import annotations
import sys, warnings, bisect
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
PIP = 0.10


def flip(df):
    return df.assign(open=-df.open, high=-df.low, low=-df.high, close=-df.close)


def mirror(m5):
    k = 2 * m5.close.mean()
    return m5.assign(open=k - m5.open, high=k - m5.low, low=k - m5.high, close=k - m5.close)


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.maximum(d, 0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.maximum(-d, 0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).to_numpy()


def day_atr(df):
    """ATR(14) дневных свечей, известный на начало каждого бара (вчерашний)."""
    d = df.resample("1D").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    tr = np.maximum(d.high - d.low, np.maximum(abs(d.high - d.close.shift()), abs(d.low - d.close.shift())))
    return tr.rolling(14).mean().shift().reindex(df.index.normalize()).to_numpy()


def level_hi(df, kind):
    """Уровень сопротивления на каждом баре (известный заранее). Для продаж; покупки — на зеркале."""
    if kind == "week":
        w = df.resample("W-SUN", label="left", closed="left").high.max()   # неделя с понедельника
        key = (df.index - pd.to_timedelta(df.index.dayofweek, unit="D")).normalize() - pd.Timedelta(days=1)
        return w.shift().reindex(key).to_numpy()
    if kind.startswith("d"):       # максимум N прошлых дней без сегодняшнего
        n = int(kind[1:])
        d = df.resample("1D").high.max().dropna()
        return d.rolling(n).max().shift().reindex(df.index.normalize()).to_numpy()
    raise ValueError(kind)


# ------------------------------------------------------------------ сетапы (продажа на df; покупка на flip)
def _sell_sweep(df, level="week", p=2, K=24, buf=0.1, ext=0.0, div=False, look=96, max_sl=4.0):
    """S: прокол уровня + закрытие ниже последнего фрактального минимума и ниже уровня.
    Возвращает [(бар сигнала, стоп, пик)]."""
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = atr(df, 14).to_numpy(); da = day_atr(df)
    L = level_hi(df, level); r = rsi(c)
    n = len(df); out = []
    used = np.nan
    lk = []
    lows = []           # подтверждённые фрактальные минимумы (цена, бар)
    highs = []          # фрактальные максимумы (цена, бар, rsi)
    arm = None          # [бар прокола, пик, бар пика, уровень]
    for i in range(n):
        k = i - p
        if k >= p:
            if l[k] == l[k - p:k + p + 1].min():
                lows.append((l[k], k)); lk.append(k)
            if h[k] == h[k - p:k + p + 1].max():
                highs.append((h[k], k, r[k]))
        if np.isnan(a[i]) or np.isnan(L[i]):
            continue
        if arm is None:
            if h[i] > L[i] and L[i] != used:
                used = L[i]
                ok = True
                if ext > 0:
                    lo = l[max(0, i - look):i + 1].min()
                    ok = not np.isnan(da[i]) and (h[i] - lo) >= ext * da[i]
                if ok and div:
                    prev = next((x for x in reversed(highs[-50:]) if x[1] < i - p and x[0] < h[i]), None)
                    ok = prev is not None and r[i] < prev[2]
                if ok:
                    arm = [i, h[i], i, L[i]]
            if arm is None:
                continue
        s, pk, pki, lv = arm
        if h[i] > pk:
            pk, pki = h[i], i
            arm[1], arm[2] = pk, pki
        if i - pki > K:
            arm = None; continue
        q = bisect.bisect_left(lk, pki)
        if q == 0:
            continue
        ch = lows[q - 1][0]
        if c[i] < ch and c[i] < lv and i > s:
            stop = pk + buf * a[i]
            if 0.2 * a[i] <= stop - c[i] <= max_sl * a[i]:
                out.append((i, stop, pk))
            arm = None
    return out


def _sell_double(df, p=3, tol=0.3, K=48, buf=0.1, max_sl=4.0):
    """D: свинг-хай H (подтверждён), позже цена снова доходит до H ± tol·ATR, не закрывается выше H + tol·ATR,
    затем закрытие ниже минимума между вершинами... упрощённо — ниже последнего фрактального минимума (p=2)."""
    h, l, c = (df[k].to_numpy() for k in ("high", "low", "close"))
    a = atr(df, 14).to_numpy(); n = len(df); out = []
    SH = []; lows = []; lk = []; arm = None; used = -1
    for i in range(n):
        k = i - p
        if k >= p and h[k] == h[k - p:k + p + 1].max():
            SH.append((h[k], k))
        k2 = i - 2
        if k2 >= 2 and l[k2] == l[k2 - 2:k2 + 3].min():
            lows.append((l[k2], k2)); lk.append(k2)
        if np.isnan(a[i]) or not SH:
            continue
        if arm is None:
            hv, hk = SH[-1]
            if hk != used and i - hk >= 2 * p + 2 and abs(h[i] - hv) <= tol * a[i] and \
                    h[hk + 1:i].max() < hv and c[i] < hv + tol * a[i]:
                used = hk
                arm = [i, max(h[i], hv), i]
            continue
        s, pk, pki = arm
        if h[i] > pk:
            if h[i] > SH[-1][0] + tol * a[i]:
                arm = None; continue
            pk, pki = h[i], i; arm[1], arm[2] = pk, pki
        if i - s > K:
            arm = None; continue
        q = bisect.bisect_left(lk, pki)
        if q and c[i] < lows[q - 1][0]:
            stop = pk + buf * a[i]
            if 0.2 * a[i] <= stop - c[i] <= max_sl * a[i]:
                out.append((i, stop, pk))
            arm = None
    return out


def _sell_macd_div(df, p=3, buf=0.1, max_sl=4.0):
    """M: максимум выше прошлого свинг-хая, гистограмма MACD(12,26,9) ниже, свеча закрылась ниже прошлой."""
    h, l, c = (df[k].to_numpy() for k in ("high", "low", "close"))
    cs = pd.Series(c); m = cs.ewm(span=12, adjust=False).mean() - cs.ewm(span=26, adjust=False).mean()
    hist = (m - m.ewm(span=9, adjust=False).mean()).to_numpy()
    a = atr(df, 14).to_numpy(); n = len(df); out = []
    SH = []
    for i in range(1, n):
        k = i - p
        if k >= p and h[k] == h[k - p:k + p + 1].max():
            SH.append((h[k], k, hist[k]))
        if np.isnan(a[i]) or len(SH) < 1:
            continue
        hv, hk, hh = SH[-1]
        # новый пик в последних 3 барах выше прошлого свинга, гистограмма ниже, медвежье закрытие
        j = i - 1
        if j - hk > p and h[j] > hv and h[j] >= h[max(0, j - 3):i + 1].max() and hist[j] < hh and hist[j] > 0 \
                and c[i] < l[j] and c[i] < c[i - 1]:
            stop = max(h[j], h[i]) + buf * a[i]
            if 0.2 * a[i] <= stop - c[i] <= max_sl * a[i]:
                out.append((i, stop, h[j]))
                SH[-1] = (np.inf, hk, hh)    # один сигнал на свинг
    return out


def _sell_vwap(df, k=2.5, buf=0.1, max_sl=4.0, first=True):
    """V: VWAP дня (по тиковому объёму) и полосы σ; high выше VWAP + kσ, закрытие обратно ниже полосы, медвежья свеча."""
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    v = df["volume"].to_numpy() if "volume" in df else np.ones(len(df))
    tp = (h + l + c) / 3
    day = np.asarray(df.index.normalize())
    g = pd.Series(v).groupby(day)
    cv = g.cumsum().to_numpy(); cpv = pd.Series(tp * v).groupby(day).cumsum().to_numpy()
    cp2 = pd.Series(tp * tp * v).groupby(day).cumsum().to_numpy()
    vw = cpv / cv; sd = np.sqrt(np.maximum(cp2 / cv - vw * vw, 0))
    a = atr(df, 14).to_numpy(); out = []; last_day = None
    cnt = pd.Series(np.ones(len(df))).groupby(day).cumsum().to_numpy()
    for i in range(1, len(df)):
        if np.isnan(a[i]) or cnt[i] < 12:
            continue
        up = vw[i - 1] + k * sd[i - 1]
        if h[i] > up and c[i] < up and c[i] < o[i]:
            if first and last_day == day[i]:
                continue
            stop = h[i] + buf * a[i]
            if 0.2 * a[i] <= stop - c[i] <= max_sl * a[i]:
                out.append((i, stop, h[i])); last_day = day[i]
    return out


def _sell_round(df, step=50.0, ext=2.0, look=96, buf=0.1, max_sl=4.0):
    """K: прокол круглого уровня (кратного step) после хода ≥ ext дневных ATR, закрытие обратно ниже и медвежья свеча."""
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    a = atr(df, 14).to_numpy(); da = day_atr(df); out = []; used = None
    for i in range(1, len(df)):
        if np.isnan(a[i]) or np.isnan(da[i]):
            continue
        lv = np.floor(h[i] / step) * step
        if lv <= 0 and h[i] > 0:
            continue
        # в зеркале цены отрицательные — floor работает так же
        if lv > c[i] and lv < h[i] and c[i] < o[i] and lv != used:
            lo = l[max(0, i - look):i + 1].min()
            if h[i] - lo >= ext * da[i]:
                stop = h[i] + buf * a[i]
                if 0.2 * a[i] <= stop - c[i] <= max_sl * a[i]:
                    out.append((i, stop, h[i])); used = lv
    return out


FUN = {"S": _sell_sweep, "D": _sell_double, "M": _sell_macd_div, "V": _sell_vwap, "K": _sell_round}


def setups(df, kind, **kw):
    f = FUN[kind]
    S = [(i, -1, st) for i, st, _ in f(df, **kw)]
    S += [(i, 1, -st) for i, st, _ in f(flip(df), **kw)]
    return sorted(S)


# ------------------------------------------------------------------ исполнение
def trade(df, S, tp_r=3.0, bot=False, fixed=None, one=True):
    """Вход по открытию следующей свечи. bid-свечи, ask = bid + спред. Стоп и тейк в одной свече — стоп.
    fixed=(стоп $, тейк $) — фиксированные расстояния вместо стопа за пиком."""
    o, h, l = (df[k].to_numpy() for k in ("open", "high", "low"))
    spr = df.spread.to_numpy()
    n = len(o); res = []; busy = -1
    for (s, d, stop) in S:
        if s < busy or s + 1 >= n:
            continue
        f = s + 1
        px = o[f] + (spr[f] if d == 1 else 0.0)
        if fixed:
            stop = px - d * fixed[0]; tp = px + d * fixed[1]
        elif (px - stop) * d <= 0:
            continue
        dist = abs(px - stop)
        if not fixed:
            tp = px + d * (3.0 if bot else tp_r) * dist
        part = px + d * dist
        rest, r, part_done, cur = 1.0, 0.0, False, stop
        j = f; new = None; done = False
        while j < n:
            if new is not None:
                cur, new = new, None
            bad = l[j] if d == 1 else h[j] + spr[j]
            good = h[j] if d == 1 else l[j] + spr[j]
            if (bad - cur) * d <= 0:
                r += rest * (cur - px) * d / dist; done = True; break
            if bot and not part_done and (good - part) * d >= 0:
                r += 0.5; rest -= 0.5; part_done = True; new = px + d * spr[j]
            if (good - tp) * d >= 0:
                r += rest * (tp - px) * d / dist; done = True; break
            j += 1
        if not done:
            break
        res.append(dict(i=f, j=j, d=d, r=r, dist=dist, t=df.index[f]))
        busy = j if one else -1
    return res


def stats(tr):
    if not tr:
        return dict(n=0, wr=0, tot=0, avg=0, dd=0, a=0, b=0, st=0, y={}, pct=0)
    r = np.array([x["r"] for x in tr]); t = pd.DatetimeIndex([x["t"] for x in tr])
    eq = np.cumsum(r); dd = (np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max()
    rs = r - np.array([STRESS / x["dist"] for x in tr])
    y = {yr: r[t.year == yr].sum() for yr in (2024, 2025, 2026)}
    return dict(n=len(r), wr=(r > 0).mean(), tot=r.sum(), avg=r.mean(), dd=dd,
                a=r[t < SPLIT].sum(), b=r[t >= SPLIT].sum(), st=rs.sum(), y=y)


HEAD = ("| Вариант | Сделок | В плюсе | Итог | На сделку | Просадка | 2024 | 2025 | 2026 | до 07.2025 | после 07.2025 "
        "| Стресс +0.30 $ | Зеркало |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")


def row(name, s, m):
    return (f"| {name} | {s['n']} | {s['wr']:.0%} | {s['tot']:+.0f}R | {s['avg']:+.3f}R | {s['dd']:.0f}R "
            f"| {s['y'].get(2024, 0):+.0f}R | {s['y'].get(2025, 0):+.0f}R | {s['y'].get(2026, 0):+.0f}R "
            f"| {s['a']:+.0f}R | {s['b']:+.0f}R | {s['st']:+.0f}R | {m['tot']:+.0f}R |")


EXITS = ((dict(bot=True), "как в боте"), (dict(tp_r=3.0), "тейк 3R"), (dict(tp_r=5.0), "тейк 5R"),
         (dict(tp_r=10.0), "тейк 10R"), (dict(fixed=(3.0, 30.0)), "стоп 30 п / тейк 300 п"))


def variants():
    V = []
    for tf in ("5min", "15min"):
        for lv in ("week", "d5", "d1"):
            V.append((f"S: снятие {lv} + слом, {tf}", "S", tf, dict(level=lv, K=24 if tf == "15min" else 72)))
        V.append((f"S: снятие week + слом + перегрев 2 ATR за 3 дня, {tf}", "S", tf,
                  dict(level="week", ext=2.0, look=288 if tf == "15min" else 864, K=24 if tf == "15min" else 72)))
        V.append((f"S: снятие d5 + слом + перегрев 1.5 ATR за 2 дня, {tf}", "S", tf,
                  dict(level="d5", ext=1.5, look=192 if tf == "15min" else 576, K=24 if tf == "15min" else 72)))
        V.append((f"S: снятие d5 + слом + RSI-дивергенция, {tf}", "S", tf,
                  dict(level="d5", div=True, K=24 if tf == "15min" else 72)))
    V.append(("S: снятие d5 + слом, 1h", "S", "1h", dict(level="d5", K=12)))
    V.append(("S: снятие week + слом, 1h", "S", "1h", dict(level="week", K=12)))
    for tf in ("15min", "1h"):
        V.append((f"D: двойная вершина/дно, {tf}", "D", tf, {}))
    for tf in ("1h", "4h"):
        V.append((f"M: дивергенция MACD, {tf}", "M", tf, {}))
    for tf, k in (("5min", 2.5), ("15min", 2.5), ("15min", 3.0)):
        V.append((f"V: VWAP дня ±{k}σ, {tf}", "V", tf, dict(k=k)))
    for tf in ("5min", "15min"):
        V.append((f"K: круглый уровень 50 $ после хода 2 ATR, {tf}", "K", tf, {}))
    return V


def load():
    m5 = load_mt5_csv()
    return m5, mirror(m5)


def main(only=None):
    m5, mm5 = load()
    cache = {}
    L = [HEAD]; print(HEAD, flush=True)
    for name, kind, tf, kw in variants():
        if only and only not in name:
            continue
        if tf not in cache:
            cache[tf] = (m5 if tf == "5min" else resample(m5, tf), mm5 if tf == "5min" else resample(mm5, tf))
        df, dm = cache[tf]
        S, Sm = setups(df, kind, **kw), setups(dm, kind, **kw)
        for ex, en in EXITS:
            s, m = stats(trade(df, S, **ex)), stats(trade(dm, Sm, **ex))
            L.append(row(f"{name}, {en}", s, m)); print(L[-1], flush=True)
    if not only:
        (ROOT / "reports" / "reversal_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:2] == ["bot"]:
        import reversal_bot
        reversal_bot.main()
    else:
        main(sys.argv[1] if sys.argv[1:] else None)
