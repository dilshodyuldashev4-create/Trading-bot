"""Повторный вход после выноса стопа: сделку выбило резким скачком (тенью), а цена вернулась — входим снова
в ту же сторону. Проверка на боте как сейчас.

    python scripts/reentry_research.py
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import winrate_research as W
import indicator_research as R

G, E = W.G, W.E
KEYS10 = W.KEYS10
CAP = 1.5


def trades_of(D, df, pin, Ex, F, keys, slip=0.0, extra=None):
    """Как W.run, но возвращает сделки портфеля; extra — доп. сигналы {ключ: массив}."""
    D2 = dict(D); D2["sig"] = {**D["sig"], **Ex, **(extra or {})}
    opp = np.zeros(len(df), dtype=int)
    for k in KEYS10:
        opp = np.where(opp == 0, D2["sig"][k], opp)
    W.g["P"] = dict(tp=3.0, pr=1.0, pf=0.5, slm=1.0, revpart=True, revmin=0.0)
    W.g["TP"] = {k: 4.0 for k in W.TREND5}
    trades = W.g["simulate"](D2, dict(c=df.close.to_numpy(), opp=opp), keys)
    for x in trades:
        x["r"] -= slip / x["dist"]
    sigs = np.stack([D2["sig"][k] for k in keys])
    trades = [x for x in trades if pin[x["sig"]] != -x["d"] and not F["hot"][x["i"]]]
    sizes = {}
    for x in trades:
        ki = keys.index(x["key"]); lo = max(0, x["sig"] - 3)
        k = int((np.delete(sigs[:, lo:x["sig"] + 1], ki, axis=0) == x["d"]).any(axis=1).sum())
        sizes[id(x)] = min(CAP, (0.75 if k == 0 else 1.5) * W.size(x, F) * (RE_SIZE if x["key"] == "re" else 1.0))
    G.KEYS = keys
    t, _ = G.portfolio(trades, df.index, G.Guard(day_sl=DAY_SL), sizes)
    return t


RE_SIZE = 1.0
DAY_SL = 4


def reentry_sig(D, df, taken, mode, wait):
    """Сигналы повторного входа после стопов из taken."""
    o, h, l, c, spr = D["o"], D["h"], D["l"], df.close.to_numpy(), D["spr"]
    n = len(o)
    sig = np.zeros(n, dtype=np.int8)
    for x in taken:
        if x["r"] > -0.9 or x["key"] == "re":
            continue
        d, i, j = x["d"], x["i"], x["j"]
        e = o[i] + (spr[i] if d == 1 else 0.0)
        stop = e - d * x["dist"]
        for k in range(j, min(n - 1, j + wait + 1)):
            back = (c[k] - stop) * d > 0                       # закрытие вернулось за уровень стопа
            if mode == "wick" and k != j:
                break
            if mode == "entry":
                back = (c[k] - e) * d > 0                      # вернулось за цену входа
            if back:
                sig[k] = d
                break
    return sig


def run(real, mode, wait, slip=0.0):
    D, df, pin, Ex, F = real
    keys = list(KEYS10) + ["re"]
    base = trades_of(D, df, pin, Ex, F, list(KEYS10), slip)
    if mode is None:
        t = base
    else:
        extra = {"re": reentry_sig(D, df, base, mode, wait)}
        t = trades_of(D, df, pin, Ex, F, keys, slip, extra)
    G.KEYS = keys
    rep = G.report(t, df.index)
    re = [x for x in t if x["key"] == "re"]
    rep["nre"] = len(re); rep["rre"] = float(np.mean([x["r"] for x in re])) if re else 0.0
    rep["wre"] = 100 * np.mean([x["r"] > 0.02 for x in re]) if re else 0.0
    return rep


def variants():
    return [("**как сейчас** (потолок риска 1.5 %)", None, 0),
            ("стоп выбит тенью: свеча стопа закрылась обратно за уровнем стопа", "wick", 0),
            ("закрытие обратно за уровнем стопа в течение 30 мин после стопа", "stop", 2),
            ("закрытие обратно за уровнем стопа в течение 1 часа", "stop", 4),
            ("закрытие обратно за ценой входа в течение 1 часа", "entry", 4),
            ("закрытие обратно за ценой входа в течение 2 часов", "entry", 8)]


HEAD = ("| Вариант | Повторных входов | Их побед | Их средний R | Итог | Просадка | до 07.2025 | после 07.2025 | Стресс +0.30 $ | Зеркало |\n"
        "|---|---|---|---|---|---|---|---|---|---|")


def main():
    real, mir = E.load_all()
    L = [HEAD]; print(HEAD, flush=True)
    for name, mode, wait in variants():
        s = run(real, mode, wait); ss = run(real, mode, wait, slip=R.SLIP); sm = run(mir, mode, wait)
        L.append(f"| {name} | {s['nre']} | {s['wre']:.0f} % | {s['rre']:+.2f}R | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['a']:+.0f} % "
                 f"| {s['b']:+.0f} % | {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "reentry_research.md").write_text(
        "# Повторный вход после выноса стопа\n\nСвечи XAUUSD M15 01.12.2023 – 21.08.2026, бот как сейчас (10 стратегий, "
        "потолок риска 1.5 %, стоп дня после 4-го SL). Повторный вход — в ту же сторону по open следующей свечи, "
        "стоп 2 ATR, 50 % на +1R, тейк 3R. Повторить: `python scripts/reentry_research.py`.\n\n" + "\n".join(L) + "\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
