"""Как быстрее проходить челленджи FundedNext на проп-правилах бота (стоп и тейк по 4 ATR, PR 99).

Симуляция challenge_research.attempt на 10 стратегиях (XAUUSD 02.2024–08.2026), старт каждый торговый день.
Меняем риск на сделку, лимит на все открытые сделки (в боте 1.5 %, в старой симуляции 2.8 %), стоп дня,
риск после прибыли. Скорость (медиана дней, доля за 30 дней) против провалов.

    python scripts/prop_speed_research.py
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import prop_tp_buffer_research as B  # noqa: E402
from prop_tp_buffer_research import C, PROP  # noqa: E402
import prop_winrate_research as W  # noqa: E402

# лимит на все открытые сделки вместе (в attempt было зашито 2.8 %)
_txt = (Path(__file__).resolve().parent / "challenge_research.py").read_text()
_src = _txt[_txt.index("def attempt("):_txt.index("\ndef starts(")]
_src = _src.replace("r = min(r, 2.8, 2.8 - open_risk,", "r = min(r, cfg.max_trade, OPEN_CAP - open_risk,")
_src = _src.replace("tp_d = cfg.tp_r * dist if cfg.tp_r else tp_a[i] * PIP", "tp_d = TPB[0] * dist - TPB[1]")
_src = _src.replace("if d == 0 or k in open_keys or -d in open_dirs or d in fresh:",
                    "if d == 0 or k in open_keys or (NO_OPP and -d in open_dirs) or d in fresh:")
assert "OPEN_CAP" in _src and "TPB" in _src and "NO_OPP" in _src
exec(_src, C.__dict__)


@dataclasses.dataclass(frozen=True)
class Cfg(C.Cfg):
    max_trade: float = 1.0       # не больше % на одну сделку (в боте PROP_MAX_TRADE_PCT=1)


C.Cfg = Cfg
C.TPB, C.NO_OPP, C.OPEN_CAP = (1.0, 0.0), True, 1.5
BASE = Cfg(**{f.name: getattr(PROP, f.name) for f in dataclasses.fields(PROP)})
D = W.with_sl(B._DS[False], 2.0)
DM = W.with_sl(B._DS[True], 2.0)

# (название, лимит открытых %, поля Cfg)
V = [("сим. до исправления: открытые ≤ 2.8 %", 2.8, {}),
     ("**как в боте: риск 0.5 %, открытые ≤ 1.5 %**", 1.5, {}),
     ("риск 0.75 %", 1.5, dict(risk=0.75)),
     ("риск 1 %", 1.5, dict(risk=1.0)),
     ("риск 0.75 %, открытые ≤ 2 %", 2.0, dict(risk=0.75)),
     ("риск 1 %, открытые ≤ 2 %", 2.0, dict(risk=1.0)),
     ("риск 0.5 %, открытые ≤ 2 %", 2.0, {}),
     ("риск 0.75 % после +2 % (до этого 0.5 %)", 1.5, dict(up_at=2.0, up_risk=0.75)),
     ("риск 1 % после +3 %", 1.5, dict(up_at=3.0, up_risk=1.0)),
     ("риск 0.75 %, стоп дня после 2 SL", 1.5, dict(risk=0.75, day_losses=2)),
     ("риск 0.5 %, стоп дня после 2 SL", 1.5, dict(day_losses=2)),
     ("риск 0.5 %, без стопа дня", 1.5, dict(day_losses=0)),
     ("риск 0.75 %, ×0.25 при −2 % → при −1.5 %", 1.5, dict(risk=0.75, dd_cut=1.5)),
     ("риск 0.75 %, до цели < 2 % — риск ×0.5", 1.5, dict(risk=0.75, near_cut=2.0, near_mult=0.5)),
     ("**открытые ≤ 2.5 % ✅**", 2.5, {}), ("открытые ≤ 2.8 %", 2.8, {}), ("открытые ≤ 3 %", 3.0, {}),
     ("открытые ≤ 2 %, стоп дня после 2 SL", 2.0, dict(day_losses=2)),
     ("открытые ≤ 2.5 %, стоп дня после 2 SL", 2.5, dict(day_losses=2)),
     ("открытые ≤ 2.8 %, стоп дня после 2 SL", 2.8, dict(day_losses=2))]


def _row(v):
    name, cap, kw = v
    C.OPEN_CAP = cap
    cfg = dataclasses.replace(BASE, **kw)
    cells = []
    for plan in ("2step1", "2step2", "1step", "lite1"):
        s = C.summary(D, C.PLANS[plan], cfg, B._ST)
        cells.append(f"{s['pass']:.0f}% / {s['fail']:.1f}% / {s['days']:.0f} дн." +
                     (f" (30 дн.: {s['p30']:.0f}%)" if plan == "2step1" else ""))
    for a, z in ((None, "2025-07-01"), ("2025-07-01", None)):
        s = C.summary(D, C.PLANS["2step1"], cfg, C.starts(D, since=a, until=z))
        cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    s = C.summary(D, C.PLANS["2step1"], dataclasses.replace(cfg, cost_r=0.05), B._ST)
    cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    s = C.summary(DM, C.PLANS["2step1"], cfg, C.starts(DM))
    cells.append(f"{s['fail']:.1f}% / {s['days']:.0f} дн.")
    lost, _, med = C.funded(D, cfg, B._ST, 90)
    cells.append(f"{lost:.1f}% / {med:+.1f}%")
    return f"| {name} | " + " | ".join(cells) + " |"


if __name__ == "__main__":
    from multiprocessing import Pool
    print("| Вариант | 2-Step этап 1 | 2-Step этап 2 | 1-Step | Lite | этап 1 до 07.25 (провал / дни) | после 07.25 "
          "| стресс 0.05R | зеркало | финансируемый 90 дн. |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    with Pool() as p:
        for row in p.imap(_row, V):
            print(row, flush=True)
