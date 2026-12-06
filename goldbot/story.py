"""Картинка для Telegram Stories (1080×1920): результат сигналов бота за 30 дней и призыв подписаться.

Подписчик публикует её из мини-приложения кнопкой «Поделиться в сторис» (Telegram WebApp.shareToStory) со своей
реферальной ссылкой — бесплатная реклама бота. Данные — общие итоги сигналов (без личных данных), поэтому картинка
одна на язык и отдаётся без авторизации: Telegram скачивает её по ссылке.
"""
from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from .i18n import base  # noqa: E402
from .results import WIN, signal_pips  # noqa: E402

LOGO = Path(__file__).resolve().parent / "webapp" / "logo.png"
BG, CARD, GOLD, GOLD2, TXT, MUTED, GREEN, RED = "#070a12", "#121826", "#f7d46b", "#e2a930", "#f4f1e8", "#8f97a8", "#3ee09a", "#ff5d73"

LABELS = {
    "ru": {"head": "Сигналы по золоту", "period": "Результат за 30 дней", "wr": "прибыльных", "pips": "пипсов",
           "n": "сигналов", "cta": "Бесплатные сигналы в Telegram", "auto": "+ автоторговля на вашем счёте MT5"},
    "en": {"head": "Gold signals", "period": "Last 30 days", "wr": "winning", "pips": "pips",
           "n": "signals", "cta": "Free signals in Telegram", "auto": "+ auto trading on your MT5 account"},
    "uz": {"head": "Oltin signallari", "period": "30 kunlik natija", "wr": "foydali", "pips": "pips",
           "n": "signal", "cta": "Telegramda bepul signallar", "auto": "+ MT5 hisobingizda avtosavdo"},
}


def summary(rows: list[dict], days: int = 30, now: datetime | None = None) -> dict:
    """Итоги закрытых сигналов за days дней: число, % прибыльных, сумма пипсов, кривая (по времени закрытия)."""
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    closed = []
    for r in rows:
        if r.get("status") in (None, "open"):
            continue
        ts = datetime.fromisoformat(r.get("closed_at") or r["created_at"])
        if ts >= since:
            closed.append((ts, r))
    closed.sort(key=lambda x: x[0])
    w = sum(1 for _, r in closed if r["status"] in WIN)
    lo = sum(1 for _, r in closed if r["status"] == "sl")
    cum, pts = 0.0, [0.0]
    for _, r in closed:
        v = signal_pips(r)
        if v is not None:
            cum += v
            pts.append(cum)
    return {"n": len(closed), "wr": 100 * w / (w + lo) if w + lo else None, "pips": cum, "pts": pts}


def render(rows: list[dict], lang: str = "ru", bot: str = "", now: datetime | None = None) -> bytes:
    L = LABELS.get(lang) or LABELS.get(base(lang)) or LABELS["en"]
    s = summary(rows, now=now)
    fig = plt.figure(figsize=(5.4, 9.6), dpi=200, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    for y, a in ((0.95, 0.10), (0.05, 0.07)):   # мягкое золотое свечение
        ax.add_patch(plt.Circle((0.85 if y > 0.5 else 0.1, y), 0.35, color=GOLD2, alpha=a, lw=0))
    if LOGO.exists():
        img = plt.imread(str(LOGO))
        fig.add_axes([0.38, 0.80, 0.24, 0.135]).imshow(img); fig.axes[-1].axis("off")
    ax.text(0.5, 0.765, "XAUUSD GOLD", ha="center", fontsize=26, fontweight="bold", color=GOLD)
    ax.text(0.5, 0.728, L["head"], ha="center", fontsize=15, color=TXT)

    card = FancyBboxPatch((0.07, 0.36), 0.86, 0.335, boxstyle="round,pad=0,rounding_size=0.035",
                          fc=CARD, ec="#2a3142", lw=1.2)
    ax.add_patch(card)
    ax.text(0.5, 0.655, L["period"].upper(), ha="center", fontsize=10, color=MUTED, fontweight="bold")
    pips = s["pips"]
    ax.text(0.5, 0.585, f"{'+' if pips >= 0 else '−'}{abs(pips):,.0f}".replace(",", " "), ha="center",
            fontsize=40, fontweight="bold", color=GREEN if pips >= 0 else RED)
    ax.text(0.5, 0.555, L["pips"], ha="center", fontsize=12, color=MUTED)
    for x, val, lab in ((0.3, f"{s['wr']:.0f}%" if s["wr"] is not None else "—", L["wr"]), (0.7, str(s["n"]), L["n"])):
        ax.text(x, 0.497, val, ha="center", fontsize=20, fontweight="bold", color=TXT)
        ax.text(x, 0.472, lab, ha="center", fontsize=10, color=MUTED)
    if len(s["pts"]) > 2:   # кривая результата
        cx = fig.add_axes([0.12, 0.375, 0.76, 0.08]); cx.axis("off"); cx.set_facecolor("none")
        xs = range(len(s["pts"]))
        cx.plot(xs, s["pts"], color=GOLD, lw=2)
        cx.fill_between(xs, s["pts"], min(s["pts"]), color=GOLD, alpha=0.12)

    ax.text(0.5, 0.28, L["cta"], ha="center", fontsize=16, fontweight="bold", color=TXT)
    ax.text(0.5, 0.25, L["auto"], ha="center", fontsize=11, color=MUTED)
    if bot:
        btn = FancyBboxPatch((0.18, 0.15), 0.64, 0.065, boxstyle="round,pad=0,rounding_size=0.032", fc=GOLD, lw=0)
        ax.add_patch(btn)
        ax.text(0.5, 0.183, f"@{bot}", ha="center", va="center", fontsize=17, fontweight="bold", color="#1b1404")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=BG)
    plt.close(fig)
    return buf.getvalue()
