"""Потолок риска одной сделки: множители лота (согласие стратегий × объём × вес стратегии) дают до ×2.8,
то есть до 2.8 % риска при базовом 1 %. Проверяем потолок множителя.

    python scripts/risk_cap_research.py
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import winrate_research as W
import indicator_research as R

G = W.G
_portfolio = G.portfolio
CAP = [None]
SEEN = []


def portfolio(trades, idx, g, sizes):
    if CAP[0]:
        sizes = {k: min(v, CAP[0]) for k, v in sizes.items()}
    t, b = _portfolio(trades, idx, g, sizes)
    SEEN[:] = [sizes[id(x)] if id(x) in sizes else None for x in []]
    return t, b


G.portfolio = portfolio


def main():
    real, mir = W.E.load_all()
    head = ("| Потолок множителя лота | Макс. риск сделки | Итог | Просадка | Худший день | до 07.2025 | после 07.2025 | Стресс +0.30 $ | Зеркало |\n"
            "|---|---|---|---|---|---|---|---|---|")
    L = [head]; print(head, flush=True)
    for cap in (None, 2.0, 1.5, 1.25):
        CAP[0] = cap
        s = W.run(*real, {}, 4.0); ss = W.run(*real, {}, 4.0, slip=R.SLIP); sm = W.run(*mir, {}, 4.0)
        name = "нет (как сейчас)" if cap is None else f"×{cap}"
        mx = "2.8 %" if cap is None else f"{cap:.2f} %".replace(".00", "").replace("0 %", " %")
        L.append(f"| {name} | {mx} | {s['tot']:+.0f} % | {s['dd']:.1f} % | {s['worst']:+.1f} % | {s['a']:+.0f} % | {s['b']:+.0f} % "
                 f"| {ss['tot']:+.0f} % | {sm['tot']:+.0f} % |")
        print(L[-1], flush=True)
    (Path(__file__).resolve().parent.parent / "reports" / "risk_cap_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
