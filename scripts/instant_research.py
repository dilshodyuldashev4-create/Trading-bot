"""FundedNext Stellar Instant на проп-правилах бота: как часто счёт теряется и сколько он даёт.

Правила Instant (сайт FundedNext и скриншоты пользователя, 10.12.2026): цели нет, дневного лимита нет, общий лимит 6 %
плавающий — граница поднимается за максимумом и останавливается на начальном балансе; суммарный риск открытых
сделок ≤ 3 %. Бот сам держит дневной стоп 3 %, открытые ≤ 2.5 %, подушку 0.5 % до границы.

Симуляция как в боте (PR 99–127: стоп и тейк по 4 ATR, вес риска по стратегиям, стоп дня только в минусе,
риск ×0.25 с −2 % у всех, кроме 2-Step). Старт каждый торговый день 02.2024–08.2026, счёт живёт 30 / 90 / 180 дней.
Граница считается по максимуму баланса (FundedNext) или, строже, по максимуму средств внутри свечи.

    python scripts/instant_research.py
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import prop_speed2_research as S2  # noqa: E402
from prop_speed_research import B, C, D, DM  # noqa: E402
import prop_speed_research as S  # noqa: E402

_src = S2._src
for a, b in (
        ("    reached = False\n", "    reached = False\n    pk, tfl = bal, 100 - plan.total\n"),
        ("            float_r += (px_bad - t[\"e\"]) * d / t[\"dist\"] * t[\"risk\"]\n",
         "            float_r += (px_bad - t[\"e\"]) * d / t[\"dist\"] * t[\"risk\"]\n"
         "            float_hi += (px_good - t[\"e\"]) * d / t[\"dist\"] * t[\"risk\"]\n"),
        ("        float_r = 0.0\n", "        float_r = float_hi = 0.0\n"),
        ("        if target is not None and bal >= target:\n            reached = True\n",
         "        if target is not None and bal >= target:\n            reached = True\n"
         "        if TRAIL:\n            pk = max(pk, bal + (max(float_hi, 0.0) if TRAIL_EQ and open_tr else 0.0))\n"
         "            tfl = min(pk - plan.total, 100.0)\n")):
    assert a in _src, a
    _src = _src.replace(a, b, 1)
_src = _src.replace("if cfg.dd_cut and bal <= 100 - cfg.dd_cut:",
                    "if cfg.dd_cut and (bal - tfl <= plan.total - cfg.dd_cut if FLOOR_DD else bal <= 100 - cfg.dd_cut):")
assert "FLOOR_DD" in _src
_src = _src.replace("100 - plan.total", "tfl").replace("    pk, tfl = bal, tfl\n", "    pk, tfl = bal, 100 - plan.total\n")
_src = _src.replace(", trade_days, n_tr\n", ", trade_days, n_tr, pk\n")
exec(_src, C.__dict__)
C.OPEN_CAP, C.RW, C.MAXPER, C.DAYNEG = 2.5, S2.W_H1, 1, True
C.TRAIL, C.TRAIL_EQ, C.FLOOR_DD = True, False, False

INSTANT = C.Plan("Instant", 0, 1e9, 6, 0)
BOT = dataclasses.replace(S.BASE, dd_cut=2, dd_mult=0.25)

# (название, поля Cfg, граница по средствам, данные[, защита от границы])
V = [("**как в боте (риск 0.5 %, ×0.25 с −2 %)**", {}, False, "D"),
     ("как в боте, граница по максимуму средств", {}, True, "D"),
     ("как в боте, стресс +0.05R", dict(cost_r=0.05), False, "D"),
     ("как в боте, зеркальный график", {}, False, "DM"),
     ("риск 0.35 %", dict(risk=0.35), False, "D"),
     ("риск 0.75 %", dict(risk=0.75), False, "D"),
     ("риск 1 %", dict(risk=1.0), False, "D"),
     ("×0.25 с −1 %", dict(dd_cut=1), False, "D"),
     ("×0.25 с −3 %", dict(dd_cut=3), False, "D"),
     ("без защиты по просадке", dict(dd_cut=0), False, "D"),
     ("от границы: до неё ≤ 4 % → ×0.25", {}, False, "D", True),
     ("от границы: до неё ≤ 4 % → ×0.5", dict(dd_mult=0.5), False, "D", True),
     ("от границы: до неё ≤ 3 % → ×0.25", dict(dd_cut=3), False, "D", True),
     ("от границы: до неё ≤ 5 % → ×0.25", dict(dd_cut=1), False, "D", True),
     ("от границы ≤ 4 % → ×0.25, риск 0.35 %", dict(risk=0.35), False, "D", True),
     ("от границы ≤ 4 % → ×0.25, стресс +0.05R", dict(cost_r=0.05), False, "D", True),
     ("от границы ≤ 4 % → ×0.25, зеркало", {}, False, "DM", True)]


def run(data, cfg, days):
    res = [C.attempt(data, s, INSTANT, cfg, funded_days=days) for s in C.starts(data)]
    res = [r for r in res if r[0] != "open"]
    lost = [r for r in res if r[0].startswith("fail")]
    keep = [r for r in res if not r[0].startswith("fail")]
    lock = 100 * sum(r[5] >= 100 + INSTANT.total for r in res) / len(res)
    res_pct = np.array([r[1] - 100 for r in keep])
    return {"n": len(res), "lost": 100 * len(lost) / len(res), "lock": lock,
            "med": float(np.median(res_pct)) if len(keep) else float("nan"),
            "mean": float(np.mean(res_pct)) if len(keep) else float("nan"),
            # прибыль к выплате на всех попытках: потерянный счёт = 0, иначе плюс (минус не платится)
            "ev": float(np.sum(np.clip(res_pct, 0, None))) / len(res)}


def _row(v):
    name, kw, eq, dk = v[:4]
    C.TRAIL_EQ, C.FLOOR_DD = eq, len(v) > 4 and v[4]
    data = D if dk == "D" else DM
    cfg = dataclasses.replace(BOT, **kw)
    cells = []
    for days in (30, 90, 180):
        s = run(data, cfg, days)
        cells.append(f"{s['lost']:.1f}% / {s['med']:+.1f}% / {s['ev']:+.1f}%" + (f" / {s['lock']:.0f}%" if days == 180 else ""))
    return f"| {name} | " + " | ".join(cells) + " |"


if __name__ == "__main__":
    from multiprocessing import Pool
    print("Ячейка: счёт потерян / медиана итога у живых / в среднем к выплате на попытку (до доли трейдера)"
          " [/ граница дошла до старта за 180 дн.]")
    print("| Вариант | 30 дней | 90 дней | 180 дней |")
    print("|---|---|---|---|")
    with Pool() as p:
        for row in p.imap(_row, V):
            print(row, flush=True)
