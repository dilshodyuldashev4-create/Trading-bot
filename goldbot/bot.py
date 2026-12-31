"""Telegram-бот: меню, бесплатные сигналы, платная автоторговля (Telegram Stars), админ-панель, рассылка."""
from __future__ import annotations

import asyncio
import csv
import html
import io
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (BufferedInputFile, CallbackQuery, ChatMemberUpdated, InlineKeyboardButton,
                           InlineKeyboardMarkup, KeyboardButton, LabeledPrice, Message,
                           PreCheckoutQuery, ReplyKeyboardMarkup, ReplyParameters, WebAppInfo)

import json
from urllib.parse import urlencode

from . import ai_status, changelog, chart_vision, econ_calendar, news_alerts
from . import price_alerts as pa
from . import site
from . import funnel
from . import usdt
from . import cryptobot as cb
from . import xrocket as xr
from . import video_course as vc
from . import daily_report as dr
from . import prop as pr
from . import prop_signals as ps
from .tg_safe import StaleCallbackMiddleware
from .autotrade import fmt_pnl, summarize_results, split_volume, BROKERS, AutoTrader, BrokerMarket, MetaApi, MetaApiError, demo_servers, sl_tp_dist, CENT_CURRENCIES
from .config import config
from .db import DB, now
from .chart import render_signal, render_stats
from .engine import NewSignal, SignalEngine, market_open, next_open, parse_hhmm
from .i18n import CHOOSE, LANG_BUTTONS, LANGS, norm, t, variants
from .data import PIP
from .lots import fmt_usd, lot_for, money, parse_capital
from .market import Failover, make_provider
from .ai_brain import AIBrain, report as ai_brain_report
from .ai_trader import AITrader, load_ideas as ai_trader_ideas, report as ai_trader_report
from .news import NewsService
from .results import WIN, move_pips, part_pips, signal_pips, signal_r, tp1_move_pips
from .health import TG_FILE_LIMIT, AlertHandler, Watch, backup_db, export_db, market_stalled, stall_reason
from . import health

log = logging.getLogger(__name__)

ACCESS_AID = -1   # account_id заявки USDT на доступ ко всему боту (BOT_PRICE_USD), а не на счёт автоторговли
# что работает без оплаты доступа: выбор языка и капитала при первом входе и сама оплата
ACCESS_FREE_CB = ("lang", "cap", "usdt")
ACCESS_FREE_CMD = ("/start", "/language", "/lang")
TXID_RE = re.compile(r"^\s*(0x)?[0-9a-fA-F]{64}\s*$")


class AccessMiddleware:
    """Бот платный (BOT_PRICE_USD): без оплаченного доступа любое действие показывает экран оплаты.
    Админам и тем, кому доступ дан командой /grant, всё работает."""

    def __init__(self, app: "App") -> None:
        self.app = app

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if not user or self.app.has_access(user.id):
            return await handler(event, data)
        if isinstance(event, CallbackQuery):
            if (event.data or "").split(":", 1)[0] in ACCESS_FREE_CB:
                return await handler(event, data)
            lang = await self.app.lang_of(user.id)
            try:
                await event.answer()
            except Exception:  # noqa: BLE001
                pass
            if event.message:
                await self.app.paywall(event.message.chat.id, lang)
            return None
        if isinstance(event, Message):
            if event.chat.type != "private" or event.successful_payment:
                return await handler(event, data)
            text = (event.text or "").strip()
            if text.split(" ", 1)[0].split("@", 1)[0] in ACCESS_FREE_CMD or TXID_RE.match(text):
                return await handler(event, data)
            u = await self.app.db.get_user(user.id)
            if not u or not u.get("lang") or u.get("capital") is None:   # ещё не прошёл первый вход
                return await handler(event, data)
            await self.app.paywall(event.chat.id, norm(u.get("lang")))
            return None
        return await handler(event, data)


def fmt_cents(cents: int) -> str:
    """1234 → «12.34», 1200 → «12»."""
    return f"{cents / 100:.2f}".rstrip("0").rstrip(".")


def chart_on() -> bool:
    """Показывать «Разбор графика»: включён в настройках и ИИ не выключен из-за пустого баланса Anthropic."""
    return bool(config.chart_ai_daily) and ai_status.enabled()


# кнопка агента новых токенов (/meme) — только у админа, подпись одна на всех языках
MEME_BTN = "🪙 Меме"


def menu(lang: str, uid: int | None = None) -> ReplyKeyboardMarkup:
    b = lambda key: KeyboardButton(text=t(lang, key))  # noqa: E731
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [*([b("btn_app_menu")] if config.webapp_on else []), b("btn_lessons"), b("btn_invite")],   # Mini App, видеокурс, друзья
        [b("btn_signal"), b("btn_stats")],                                         # главное: сигнал и результаты
        [b("btn_fund"), b("btn_cal"), *([b("btn_chart")] if chart_on() else [])],   # + разбор скриншота
        [b("btn_propsig"), b("btn_profile")],
        *([[b("btn_auto"), b("btn_fundednext")]] if config.metaapi_token else []),
        *([[KeyboardButton(text=MEME_BTN)]] if uid is not None and uid in config.admin_ids else []),   # админу: агент токенов
    ])


# проверка счетов — что пишем админу
ACW_ADMIN = {"gone": "❌ счёта нет в MetaApi (удалён)", "undeployed": "❌ выключен в MetaApi",
             "broker": "❌ нет связи с брокером (сменили пароль или демо истёк)", "trade_off": "⛔️ торговля запрещена",
             "margin": "⚠️ свободной маржи меньше 10 % средств"}

# прежние подписи кнопки приложения: могли остаться в клавиатуре у подписчиков — нажатие тоже открывает приложение
APP_OLD_TEXTS = frozenset({"🟡 Приложение", "🟡 App", "🟡 Ilova"})

# все подписи кнопок главного меню на всех языках
MENU_TEXTS = APP_OLD_TEXTS | {MEME_BTN} | frozenset().union(*(variants(k) for k in (
    "btn_signal", "btn_fund", "btn_cal", "btn_stats", "btn_propsig", "btn_sub", "btn_profile", "btn_auto",
    "btn_fundednext", "btn_app_menu", "btn_lessons", "btn_invite", "btn_chart")))


_LANG_BTNS = [InlineKeyboardButton(text=label, callback_data=f"lang:{code}") for code, label in LANG_BUTTONS]
LANG_KB = InlineKeyboardMarkup(inline_keyboard=[_LANG_BTNS[i:i + 2] for i in range(0, len(_LANG_BTNS), 2)])

ADMIN_KB = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="📈 Статистика", callback_data="adm:stats"),
     InlineKeyboardButton(text="📣 Рассылка", callback_data="adm:broadcast")],
    [InlineKeyboardButton(text="👥 Подписчики (CSV)", callback_data="adm:export"),
     InlineKeyboardButton(text="🧾 Последние сигналы", callback_data="adm:signals")],
    [InlineKeyboardButton(text="📢 Telegram-канал", callback_data="adm:channel"),
     InlineKeyboardButton(text="🏷 Реклама и воронка", callback_data="adm:ads")],
    [InlineKeyboardButton(text="🧰 Команды админа", callback_data="adm:granthelp")],
    [InlineKeyboardButton(text="🆕 Обновление: отправить всем", callback_data="adm:release")],
])


def release_kb(version: str, sent: bool = False) -> InlineKeyboardMarkup:
    send = ("🔁 Отправить ещё раз", f"rel:force:{version}") if sent else ("📣 Отправить всем", f"rel:send:{version}")
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=send[0], callback_data=send[1]),
        InlineKeyboardButton(text="❌ Не отправлять", callback_data=f"rel:skip:{version}")]])


class AdminStates(StatesGroup):
    broadcast = State()


class CapitalStates(StatesGroup):
    waiting = State()


class ReviewStates(StatesGroup):
    text = State()   # ждём пару слов к оценке


class AlertStates(StatesGroup):
    waiting = State()   # ждём цену для оповещения


class PropSigStates(StatesGroup):
    size = State()      # анкета проп-сигналов: ждём размер счёта
    balance = State()   # ждём текущий баланс проп-счёта


class AutoStates(StatesGroup):
    broker_name = State()   # «Другой брокер»: ждём название
    server = State()        # ждём имя сервера вручную
    login = State()
    password = State()


# отчёт админам об оплате автоторговли (админ-панель только на русском)
ADM_PAID = "💰 <b>Новая оплата автоторговли</b>\n\n👤 {who}\n🆔 <code>{id}</code>\n💵 {pay}\n📦 {what}"
ADM_PAID_TX = "\n🔗 <a href=\"{url}\">Перевод в блокчейне</a>"
ADM_PAID_ACC = "Продление счёта {login} до {until}"
ADM_PAID_NEW = "Подключение нового счёта: {days} дней с момента подключения"


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def broker_kb(lang: str) -> InlineKeyboardMarkup:
    rows = [[_btn(name, f"at:br:{i}") for i, (name, _) in enumerate(BROKERS)][j:j + 3]
            for j in range(0, len(BROKERS), 3)]
    rows.append([_btn(t(lang, "btn_other_broker"), "at:br:other")])
    rows.append([_btn(t(lang, "btn_cancel"), "at:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def servers_kb(lang: str, servers: list[str]) -> InlineKeyboardMarkup:
    rows = [[_btn(sv, f"at:sv:{i}")] for i, sv in enumerate(servers)]
    rows.append([_btn(t(lang, "btn_server_manual"), "at:sv:manual")])
    rows.append([_btn(t(lang, "btn_cancel"), "at:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def connect_error_text(lang: str, e: Exception, server: str) -> str:
    code = getattr(e, "code", "")
    if code == "NOT_PAID":
        return t(lang, "at_pay") + t(lang, "at_pay_each")
    key = {"E_AUTH": "at_err_auth", "E_SRV_NOT_FOUND": "at_err_server", "REAL_NOT_ALLOWED": "at_err_real",
           "DEMO_NOT_ALLOWED": "at_err_demo", "READ_ONLY": "at_err_readonly", "BROKER_SETUP": "at_err_setup",
           "BILLING": "at_err_billing",
           "NO_GOLD": "at_err_gold", "TIMEOUT": "at_err_timeout"}.get(code)
    if not key and isinstance(e, asyncio.TimeoutError):
        key = "at_err_timeout"
    if key == "at_err_timeout":   # на чём застряло — состояние счёта в MetaApi из текста ошибки
        m = re.search(r"\((.*)\)", str(e))
        detail = m.group(1) if m else "—"
        # DISCONNECTED (не DISCONNECTED_FROM_BROKER) — терминал MetaApi так и не запустился: дело не в пароле,
        # а в MetaApi (оплата, сбой у них)
        if re.search(r"DISCONNECTED(?!_FROM_BROKER)", detail):
            key = "at_err_noterm"
        return t(lang, key, detail=html.escape(detail)[:200])
    if key:
        return (t(lang, key, server=html.escape(server)) if key in ("at_err_server", "at_err_setup")
                else t(lang, key))
    return t(lang, "at_err_other", error=html.escape(code or str(e) or type(e).__name__)[:150])


def usd(x: float) -> str:
    return f"${x:,.2f}".replace(",", " ")


def reply_to(msg_id: int | None) -> dict:
    """Аргументы «ответом на сообщение» (на карточку сигнала); карточки нет — обычное сообщение."""
    if not msg_id:
        return {}
    return {"reply_parameters": ReplyParameters(message_id=msg_id, allow_sending_without_reply=True)}


def card_status(lang: str, s: dict, status: str | None, price: float | None, tz: str) -> str:
    """Блок состояния живой карточки сигнала: ход сделки, фиксация части, итог."""
    d, entry = s["direction"], s["entry"]
    lines = []
    if s.get("part_at"):
        lines.append(t(lang, "card_partial", pct=f"{100 * (s.get('part') or 0):.0f}", tp1=f"{s['tp1']:.2f}",
                       entry=f"{entry:.2f}"))
    if status in ("tp", "sl", "be", "rev", "news"):
        if status == "news":
            pips = d * ((price or entry) - entry) / PIP
        else:
            pips = signal_pips({**s, "exit_price": price} if status == "rev" else s, status) or 0
        lines.append(t(lang, f"card_{status}", pips=f"{pips:+.0f}"))
    elif price is not None:
        dist = abs(entry - s["sl"]) or 1e-9
        r = d * (price - entry) / dist
        when = datetime.now(ZoneInfo(tz)).strftime("%H:%M")
        lines.append(t(lang, "card_live", r=f"{r:+.1f}", pips=f"{d * (price - entry) / PIP:+.0f}",
                       price=f"{price:.2f}", time=when))
    return "\n".join(lines)


def trade_error_text(lang: str, error: str) -> str:
    if error == "SPREAD":
        return t(lang, "at_e_spread")
    if error == "PROP_LIMIT":
        return t(lang, "at_e_prop")
    if error == "PROP_DAY_LOSS":
        return t(lang, "at_e_prop_loss")
    if error == "DAY_LOSS":
        return t(lang, "at_e_day_loss", n=config.autotrade_day_losses)
    if error == "DAY_SIDE":
        return t(lang, "at_e_day_side")
    if error == "BOOST_MAX":
        return t(lang, "at_e_boost_max", n=config.boost_max_open)
    if error == "PROP_SIDE":
        return t(lang, "at_e_prop_side")
    if error in ("NO_MONEY", "TRADE_RETCODE_NO_MONEY"):
        return t(lang, "at_e_money")
    if error in ("TRADE_RETCODE_MARKET_CLOSED", "TRADE_RETCODE_TRADE_DISABLED"):
        return t(lang, "at_e_market")
    if error in ("TRADE_RETCODE_CONNECTION", "TRADE_RETCODE_NO_CONNECTION") or "connect" in error.lower():
        return t(lang, "at_e_conn")
    return html.escape(error)[:150]


BOOST_TYPICAL_STOP = 9.0   # обычный стоп сигнала, $ (медиана бэктеста): 0.01 лота золота рискует ≈ $9
USDT_LATE_MS = 6 * 3600_000   # перевод после срока заявки ещё засчитываем 6 ч (сумма всё это время занята)
STARS_SAFE_MAX = 2500   # столько ⭐ в одном счёте Telegram принимает точно; больше — если позволяет лимит Telegram


def autotrade_plan(month_usd: float, stars_per_usd: float, cap: int, max_days: int) -> tuple[int, int, int]:
    """Цена автоторговли: (дней за одну оплату, ⭐ за эти дни, ⭐ за 30 дней). Месяц стоит month_usd долларов;
    один счёт Telegram — не больше cap ⭐, поэтому за раз продаём столько дней, сколько в него помещается."""
    month_stars = max(1, round(month_usd * stars_per_usd))
    days = max(1, min(max_days, 30 * cap // month_stars))
    return days, max(1, round(month_stars * days / 30)), month_stars


def fmt_money(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ") if abs(x - round(x)) < 0.005 else f"{x:,.2f}".replace(",", " ")


CAPITAL_PRESETS = (50, 100, 200, 300, 500, 1000, 2000, 5000)


def capital_kb(lang: str) -> InlineKeyboardMarkup:
    btn = lambda v: InlineKeyboardButton(text=f"${v:,}".replace(",", " "), callback_data=f"cap:{v}")  # noqa: E731
    rows = [[btn(v) for v in CAPITAL_PRESETS[i:i + 4]] for i in range(0, len(CAPITAL_PRESETS), 4)]
    rows.append([InlineKeyboardButton(text=t(lang, "btn_skip"), callback_data="cap:skip")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def lot_plan(capital: float, sl_pips: float = 0, tp_pips: float = 0, tp1_pips: float = 0, part: float = 0,
             size: float = 1.0) -> dict:
    """Лот подписчика и что он теряет/зарабатывает по стопу/тейку (пипсы сигнала; 0 — из настроек).
    С фиксацией части (tp1_pips, part) прибыль до тейка — часть на tp1 и остаток на тейке.
    size — множитель лота сигнала (две стратегии согласны — больше, одиночный сигнал — меньше)."""
    sl_pips, tp_pips = sl_pips or config.sl_pips, tp_pips or config.tp_pips
    if config.lot_mode == "risk":
        lot = lot_for(capital, config.lot_mode, config.lot_risk_pct * size, sl_pips)
    else:
        lot = max(0.01, round(lot_for(capital, config.lot_mode, config.lot_risk_pct, sl_pips) * size, 2))
    loss, profit = money(lot, sl_pips), money(lot, tp_pips)
    if tp1_pips and part:
        profit = money(lot, tp1_pips) * part + money(lot, tp_pips) * (1 - part)
    return {"lot": lot, "loss": loss, "profit": profit, "loss_pct": 100 * loss / capital}


def lot_text(lang: str, capital: float | None, sl_pips: float = 0, tp_pips: float = 0,
             tp1_pips: float = 0, part: float = 0, size: float = 1.0) -> str:
    """Блок «Ваш лот» для подписи сигнала."""
    strong = t(lang, "sig_strong", x=f"{round(size, 2):g}") if size > 1 + 1e-9 else ""
    if not capital:
        return strong + t(lang, "sig_nocap")
    p = lot_plan(capital, sl_pips, tp_pips, tp1_pips, part, size)
    pct = f"{p['loss_pct']:.1f}".rstrip("0").rstrip(".")
    text = t(lang, "sig_lot", lot=f"{p['lot']:.2f}", cap=fmt_usd(capital), loss=fmt_usd(p["loss"]),
             loss_pct=pct, profit=fmt_usd(p["profit"]))
    limit = config.lot_risk_pct * max(size, 1.0) if config.lot_mode == "risk" else None
    if limit and p["loss_pct"] > limit + 1e-9:
        text += t(lang, "sig_lot_warn", loss_pct=pct, pct=f"{limit:g}")
    return strong + text


def late_hint(lang: str, direction: int, entry: float) -> str:
    """«Входить, только пока цена не выше/ниже X» — для тех, кто увидит сигнал позже."""
    if config.late_pips <= 0:
        return ""
    limit = entry + direction * config.late_pips * PIP
    return t(lang, "late_hint_buy" if direction == 1 else "late_hint_sell", limit=f"{limit:.2f}")


def decision_kb(lang: str, sid: int, choice: str | None = None) -> InlineKeyboardMarkup:
    """Кнопки под сигналом; выбранная помечена «•»."""
    mark = lambda key, c: ("• " if choice == c else "") + t(lang, key)  # noqa: E731
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=mark("btn_accept", "acc"), callback_data=f"sig:acc:{sid}"),
        InlineKeyboardButton(text=mark("btn_decline", "dec"), callback_data=f"sig:dec:{sid}")]])


def excursion_text(lang: str, s: dict, status: str) -> str:
    """Сколько сделка была в плюсе и какая была просадка (пипсы и цена) — для отчёта о закрытии."""
    d, out = s["direction"], []
    v = s.get("mfe") or 0
    out.append(t(lang, "close_mfe", pips=f"{v:.0f}", price=f"{s['entry'] + d * v * PIP:.2f}") if v >= 1
               else t(lang, "close_mfe_none"))
    v = s.get("mae") or 0
    out.append(t(lang, "close_mae", pips=f"{v:.0f}", price=f"{s['entry'] - d * v * PIP:.2f}") if v >= 1
               else t(lang, "close_mae_none"))
    return "\n".join(out) + "\n\n"


def part_split(lang: str, s: dict, status: str | None = None) -> str:
    """Строка «часть закрыта на tp1 (+X), остаток на выходе (+Y), итог на весь лот» для сигнала с фиксацией."""
    status = status or s["status"]
    part = s.get("part") or 0
    level = s["tp"] if status == "tp" else s.get("exit_price")
    return t(lang, "part_split", pct=f"{100 * part:.0f}", tp1=f"{s['tp1']:.2f}", p1=f"{tp1_move_pips(s):+.0f}",
             rest=f"{100 * (1 - part):.0f}", exit=f"{level:.2f}", p2=f"{move_pips(s, status):+.0f}",
             total=f"{signal_pips(s, status):+.0f}")


def real_result_line(lang: str, rows: list[dict], at: datetime | None = None) -> str:
    """Строка меню автоторговли: итог счёта у брокера за 7 дней, 30 дней и всё время ("" — сделок ещё нет)."""
    if not rows:
        return ""
    at = at or now()

    def since(days: int) -> list[dict]:
        return [r for r in rows if r.get("closed_at") and datetime.fromisoformat(r["closed_at"]) >= at - timedelta(days=days)]
    s = summarize_results(rows)
    return t(lang, "at_acc_real", week=fmt_pnl(summarize_results(since(7))["pnl"]),
             month=fmt_pnl(summarize_results(since(30))["pnl"]), all=fmt_pnl(s["pnl"]), n=s["n"], win=s["win"])


def real_report(rows: list[dict], title: str) -> str:
    """Отчёт админу /real: итог автоторговли у брокера по всем счетам и проскальзывание входа."""
    if not rows:
        return f"💵 <b>{title}</b>\n\nЗакрытых у брокера сделок пока нет."
    s = summarize_results(rows)
    out = [f"💵 <b>{title}</b>", "",
           f"Итог у брокера: <b>{fmt_pnl(s['pnl'])}</b>",
           f"Сделок: {s['n']}, в плюсе: {s['win']} ({100 * s['win'] / s['n']:.0f}%)"]
    if s["slip_avg"] is not None:
        out.append(f"Проскальзывание входа против цены сигнала: в среднем <b>{s['slip_avg']:+.1f} п</b>, "
                   f"худшее {s['slip_max']:+.1f} п (+ — хуже сигнала, − — лучше; сюда входит и разница котировок)")
    by_acc: dict[str, list[dict]] = {}
    for r in rows:
        by_acc.setdefault(str(r.get("login") or r["account_id"]), []).append(r)
    out += ["", "<b>По счетам:</b>"]
    for login, rs in sorted(by_acc.items(), key=lambda kv: -sum(float(r.get("profit") or 0) for r in kv[1])):
        a = summarize_results(rs)
        kind = "проп" if rs[0].get("prop_plan") else ("демо" if rs[0].get("demo") else "реальный")
        slip = f", проскальзывание {a['slip_avg']:+.1f} п" if a["slip_avg"] is not None else ""
        out.append(f"{html.escape(login)} ({kind}, user {rs[0]['user_id']}): {fmt_pnl(a['pnl'])}, "
                   f"сделок {a['n']}, в плюсе {a['win']}{slip}")
    return "\n".join(out)


STATS_PERIODS = {"week": 7, "month": 30, "all": None}   # кнопки под «Статистикой»: дней назад (None — всё время)


def stats_period_rows(rows: list[dict], period: str, at: datetime | None = None) -> list[dict]:
    """Сигналы за выбранный период: неделя — последние 7 дней, месяц — 30 дней, «all» — все."""
    days = STATS_PERIODS.get(period)
    if not days:
        return rows
    since = (at or now()) - timedelta(days=days)
    return [r for r in rows if datetime.fromisoformat(r["created_at"]) >= since]


def stats_period_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, f"btn_stats_{p}"), callback_data=f"stp:{p}") for p in STATS_PERIODS]])


def stats_text(lang: str, rows: list[dict], tz: str, period: str | None = None) -> str:
    """Статистика для подписчиков: итоги и последние сигналы со входом, выходом и результатом.
    period — выбранный период (week/month/all): его название ставим первой строкой."""
    from datetime import datetime
    if not rows:
        if period:
            return t(lang, "stats_period_empty", title=t(lang, f"stats_title_{period}"))
        return t(lang, "stats_empty")
    win = [r for r in rows if r["status"] in WIN]   # тейк, безубыток после фиксации, разворот
    sl = [r for r in rows if r["status"] == "sl"]
    total = sum(v for v in (signal_pips(r) for r in rows) if v is not None)
    closed = len(win) + len(sl)
    n_open = sum(1 for r in rows if r["status"] == "open")
    out = t(lang, "stats_head", total=len(rows), tp=len(win), sl=len(sl), open=n_open,
            wr=f"{100 * len(win) / closed:.0f}%" if closed else "—", pips=f"{total:+.0f}")
    if period:
        out = f"🗓 <b>{t(lang, f'stats_title_{period}')}</b>\n" + out
    for r in rows[:15]:
        v = signal_pips(r)
        if r["status"] == "tp":   # пипсы хода цены до тейка; при фиксации части ниже — итог на весь лот
            res = t(lang, "stats_tp", exit=f"{r['tp']:.2f}", pips=f"{move_pips(r):.0f}")
        elif r["status"] == "sl":
            res = t(lang, "stats_sl", exit=f"{r['sl']:.2f}", pips=f"{-v:.0f}")
        elif r["status"] == "be":
            res = t(lang, "stats_be", tp1=f"{r['tp1']:.2f}", pips=f"{v:+.0f}")
        elif r["status"] == "rev" and v is not None:
            res = t(lang, "stats_rev", exit=f"{r['exit_price']:.2f}", pips=f"{v:+.0f}")
        elif r["status"] == "news" and v is not None:
            res = t(lang, "stats_news", exit=f"{r['exit_price']:.2f}", pips=f"{v:+.0f}")
        elif r["status"] == "open" and r.get("part_at"):
            res = t(lang, "stats_open_part", tp1=f"{r['tp1']:.2f}")
        else:
            res = t(lang, "stats_open")
        if r.get("part_at") and r["status"] in ("tp", "rev") and v is not None:
            res += part_split(lang, r)
        when = datetime.fromisoformat(r["created_at"]).astimezone(ZoneInfo(tz)).strftime("%d.%m %H:%M")
        out += t(lang, "stats_row", id=r["id"], when=when, side="🟢 BUY" if r["direction"] == 1 else "🔴 SELL",
                 entry=f"{r['entry']:.2f}", sl=f"{r['sl']:.2f}", tp=f"{r['tp']:.2f}", result=res)
    return out


def signal_caption(lang: str, text: str, capital: float | None, direction: int, entry: float,
                   sl_pips: float = 0, tp_pips: float = 0, tp1_pips: float = 0, part: float = 0,
                   size: float = 1.0) -> str:
    """Подпись к фото сигнала для конкретного подписчика: его лот, до какой цены входить, правила."""
    rules = t(lang, "sig_rules", n=config.max_sl_streak) if config.max_sl_streak > 0 else ""
    return with_lot(text, lot_text(lang, capital, sl_pips, tp_pips, tp1_pips, part, size)
                    + late_hint(lang, direction, entry)) + rules


def with_lot(caption: str, block: str) -> str:
    """Вставляет блок лота (и подсказку «до какой цены входить») перед курсивной припиской внизу сигнала."""
    mark = "\n\n<i>"
    return caption.replace(mark, block + mark, 1) if mark in caption else caption + block


class App:
    autotrader: AutoTrader | None = None
    alerts: AlertHandler | None = None

    def __init__(self) -> None:
        session = AiohttpSession(proxy=config.telegram_proxy) if config.telegram_proxy else None
        self.bot = Bot(config.bot_token, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        self.bot.session.middleware(StaleCallbackMiddleware())  # опоздавший ответ на кнопку — не ошибка
        self.dp = Dispatcher()
        self.db = DB(config.db_path)
        self._release_lock = asyncio.Lock()  # одна рассылка об обновлении за раз
        self._chart_busy: set[int] = set()     # у кого сейчас готовится разбор скриншота
        self.news = NewsService(config.news_feeds, config.anthropic_model, breaking_feeds=config.news_breaking_feeds)
        self.news.bias_ttl = max(60, config.news_bias_min * 60)
        self.provider = make_provider(config)
        self.engine = SignalEngine(self.db, self.provider, config.strategy, config.sl_pips, config.tp_pips,
                                   config.display_tz, self.broadcast_signal, self.broadcast_close,
                                   self.broadcast_late, config.late_pips,
                                   self.broadcast_day_closed, config.max_sl_streak)
        self.engine.sl_atr, self.engine.tp_atr = config.sl_atr, config.tp_atr
        self.engine.sl_min_pips = config.sl_min_pips
        self.engine.partial_r, self.engine.final_r = config.partial_r, config.final_tp_r
        self.engine.trend_r, self.engine.trend_keys = config.trend_tp_r, config.trend_tp_keys
        self.engine.partial_pct = max(0.0, min(config.partial_pct, 90.0)) / 100
        self.engine.on_partial = self.broadcast_partial
        self.engine.reversal_close = config.reversal_close
        self.engine.reversal_min_pips = config.reversal_min_pips
        self.engine.adx_max, self.engine.adx_keys = config.adx_max, config.adx_keys
        self.engine.has_prop = self.has_prop
        self.engine.on_price = self.prop_check      # стоп и тейк проп-сделок подписчиков проп-сигналов
        self.engine.pin_hours = config.candle_pin_hours
        self.engine.confluence_min = config.confluence_min
        self.engine.confluence_single = config.confluence_single
        self.engine.confluence_strong = config.confluence_strong
        self.engine.volume_bars = config.volume_bars
        self.engine.wall_days, self.engine.wall_atr = config.volume_wall_days, config.volume_wall_atr
        self.engine.strategy_risk = dict(config.strategy_risk)
        self.engine.size_cap = config.size_cap
        self.engine.confirm_size, self.engine.confirm_r = config.confirm_size, config.confirm_r
        self.engine.enable_reentry(config.reentry_bars)
        self.engine.news_breaking = self.news.breaking
        self.engine.news_signal_every = config.news_breaking_sec
        self.engine.news_signals = config.news_signals
        self.engine.news_signal_size = config.news_signal_size
        self.engine.breaking_block_min = config.news_breaking_block_min
        self.engine.volume_low, self.engine.volume_high = config.volume_low, config.volume_high
        self.engine.volume_cut, self.engine.volume_boost = config.volume_cut, config.volume_boost
        self.engine.news_pause_min = config.news_pause_min
        self.engine.news_pause_impact = config.news_pause_impact
        self.engine.news_bias = self.news.bias       # строка о фоне новостей в сигнале
        if config.ai_brain:   # ИИ-мозг в теневом режиме: только оценивает сигналы, торговлю не меняет
            self.engine.ai_brain = AIBrain(config.ai_brain_model)
        # ИИ-трейдер: Claude сам даёт виртуальные сделки только админу (подписчиков и счета не трогает)
        self.ai_trader = (AITrader(self.engine, self.db, config.ai_trader_model, self.tell_admins,
                                   config.ai_trader_min, trial_days=config.ai_trader_trial_days)
                          if config.ai_trader else None)
        self.engine.news_close_min = config.news_close_min
        self.engine.on_news_close = self.broadcast_news_close
        self.engine.news_block = config.news_filter  # блокировать сигнал против сильного фона
        self.engine.news_trade = self.news_trade_on  # торговля во время новостей (/newstrade)
        self.engine.news_event_bias = self.news.event_bias
        self.engine.news_hot_before, self.engine.news_hot_after = config.news_hot_before, config.news_hot_after
        self.engine.prop_news_min = config.prop_news_close_min
        self.engine.news_guard_min = config.news_guard_min
        self.engine.news_guard_close_r = config.news_guard_close_r
        self.engine.on_news_lock = self.broadcast_news_lock
        self.engine.prop_news_re = re.compile(config.prop_news_titles, re.I) if config.prop_news_titles else None
        self.engine.on_prop_news_close = self.prop_news_close
        self.autotrader: AutoTrader | None = None
        self.stars_cap = config.stars_invoice_max   # лимит ⭐ на один счёт; уменьшается, если Telegram отказал
        if config.metaapi_token:
            self.autotrader = AutoTrader(self.db, MetaApi(config.metaapi_token), config.autotrade_demo_only,
                                         real_only=config.autotrade_real_only, risk_pct=config.autotrade_risk_pct,
                                         max_lot=config.autotrade_max_lot, symbol_override=config.autotrade_symbol,
                                         region=config.metaapi_region,
                                         exempt=frozenset(config.admin_ids), free=self.free_ids(),
                                         paid_days=self.at_days,
                                         prop_risk_pct=config.prop_risk_pct,
                                         prop_strong_risk_pct=config.prop_strong_risk_pct, prop_guard_pct=config.prop_guard_pct,
                                         prop_max_lot=config.prop_max_lot, prop_risk_cap=config.prop_risk_cap,
                                         prop_max_trade=config.prop_max_trade_pct,
                                         prop_day_tz=config.prop_day_tz,
                                         prop_close=config.prop_close,
                                         prop_day_losses=config.prop_day_losses,
                                         prop_day_neg_only=config.prop_day_neg_only,
                                         prop_strategy_risk=dict(config.prop_strategy_risk),
                                         prop_dd_pct=config.prop_dd_pct, prop_dd_mult=config.prop_dd_mult,
                                         prop_tp_r=config.prop_tp_r if config.partial_r > 0 else 0.0,
                                         prop_partial=config.prop_partial,
                                         prop_sl_mult=config.prop_sl_mult if config.partial_r > 0 else 1.0,
                                         max_spread_pct=config.autotrade_max_spread_pct,
                                         spread_wait=config.autotrade_spread_wait,
                                         prop_milestones=config.prop_milestones,
                                         day_losses=config.autotrade_day_losses, day_side=config.autotrade_day_side,
                                         dd_pct=config.autotrade_dd_pct, dd_mult=config.autotrade_dd_mult,
                                         boost_risk_pct=config.boost_risk_pct, boost_max_open=config.boost_max_open,
                                         boost_goal_x=config.boost_goal_x, boost_stop_pct=config.boost_stop_pct)
        if self.autotrader and config.market_from_broker:
            # анализ по графику брокера с подключённого счёта админа; запасной — прежний источник
            self.provider = Failover(BrokerMarket(self.autotrader.api, self.market_account), self.provider,
                                     price_timeout=15, candle_timeout=40, price_cooldown=15)
            self.engine.provider = self.provider
        self._market_src: tuple[float, dict | None] = (0.0, None)
        self._connecting: set[int] = set()   # чьи счета сейчас подключаются
        self._tasks: set[asyncio.Task] = set()
        self._card_r: dict[int, float] = {}   # сигнал → ход сделки (R) в последнем обновлении живой карточки
        self._bot_name: str | None = None     # @имя бота — для ссылки в постах канала
        from .webapp import WebApp   # noqa: PLC0415 — webapp импортирует bot
        self.webapp = WebApp(self) if config.webapp_on else None
        self._access: dict[int, datetime] = {}   # бот платный: id → до какого времени оплачен доступ
        self.router = Router()
        self.router.message.outer_middleware(AccessMiddleware(self))
        self.router.callback_query.outer_middleware(AccessMiddleware(self))
        self._register()
        self.dp.include_router(self.router)

    # ── helpers ──────────────────────────────────────────────────────────────
    def fmt_dt(self, iso_or_dt) -> str:
        from datetime import datetime
        d = datetime.fromisoformat(iso_or_dt) if isinstance(iso_or_dt, str) else iso_or_dt
        return d.astimezone(ZoneInfo(config.display_tz)).strftime("%d.%m.%Y %H:%M")

    async def send_long(self, chat_id: int, text: str, **kw) -> None:
        chunk = ""
        for line in text.split("\n"):
            if len(chunk) + len(line) + 1 > 3900:
                await self.bot.send_message(chat_id, chunk, **kw)
                chunk = ""
            chunk += line + "\n"
        if chunk.strip():
            await self.bot.send_message(chat_id, chunk, **kw)

    async def _send(self, uid: int, coro_factory, always: bool = False) -> bool:
        """Сообщение подписчику. Бот платный — без оплаченного доступа не шлём (always — всё равно шлём:
        оплата, выплаты партнёрам, конец доступа)."""
        if not always and not self.has_access(uid):
            return False
        try:
            await coro_factory()
            return True
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
            return await self._send(uid, coro_factory, always)
        except TelegramForbiddenError:
            await self.db.set_blocked(uid)
        except Exception as e:  # noqa: BLE001
            log.warning("send to %s failed: %s", uid, e)
        return False

    async def send_photo_cached(self, file_ids: dict, uid: int, img: bytes, filename: str, **kw):
        """Картинка рассылки: первому получателю загружаем файл, остальным шлём по file_id —
        без повторной загрузки рассылка сотням подписчиков идёт в разы быстрее."""
        fid = file_ids.get(id(img))
        msg = await self.bot.send_photo(uid, fid or BufferedInputFile(img, filename=filename), **kw)
        if not fid and getattr(msg, "photo", None):
            file_ids[id(img)] = msg.photo[-1].file_id
        return msg

    async def broadcast(self, uids: list[int], make, paid_only: bool = True) -> int:
        """Рассылка; бот платный — только тем, у кого оплачен доступ (paid_only=False — всем, рассылка админа)."""
        ok = 0
        for uid in uids:
            if paid_only and not self.has_access(uid):
                continue
            ok += await self._send(uid, lambda u=uid: make(u), always=True)
            await asyncio.sleep(0.04)  # не больше ~25 сообщений в секунду
        return ok

    # ── Telegram-канал: туда же всё, что получают подписчики ──────────────
    async def chan_target(self) -> int | str | None:
        """Куда постить: канал из /channel (база) или CHANNEL_ID из .env; None — канал не подключён."""
        v = await self.db.get_kv("channel_id")
        v = (config.channel_id if v is None else v).strip()
        if not v or v == "off":
            return None
        if v.lstrip("-").isdigit():
            return int(v)
        return v if v.startswith("@") else "@" + v.split("/")[-1]

    async def chan_lang(self) -> str:
        return norm(await self.db.get_kv("channel_lang") or config.channel_lang)

    async def bot_username(self) -> str:
        if getattr(self, "_bot_name", None) is None:
            try:
                self._bot_name = (await self.bot.get_me()).username or ""
            except Exception:  # noqa: BLE001
                return ""
        return self._bot_name

    async def chan_cta(self, lang: str) -> str:
        """Ссылка на бота под постом канала."""
        name = await self.bot_username()
        return t(lang, "chan_cta", bot=name) if name else ""

    # ── приглашение друзей ───────────────────────────────────────────────────
    async def ref_link(self, uid: int) -> str:
        """Личная ссылка-приглашение: t.me/<бот>?start=ref_<id>."""
        name = await self.bot_username()
        return f"https://t.me/{name}?start=ref_{uid}" if name else ""

    async def share_button(self, uid: int, lang: str, text: str, label_key: str = "btn_share") -> InlineKeyboardButton | None:
        """Кнопка «Поделиться»: открывает выбор чата в Telegram с готовым текстом и ссылкой-приглашением."""
        link = await self.ref_link(uid)
        if not link:
            return None
        url = "https://t.me/share/url?" + urlencode({"url": link, "text": text})
        return InlineKeyboardButton(text=t(lang, label_key), url=url)

    async def invite_screen(self, chat_id: int, uid: int, lang: str) -> None:
        link = await self.ref_link(uid)
        if not link:
            await self.bot.send_message(chat_id, t(lang, "ref_unavailable"))
            return
        n = await self.db.ref_count(uid)
        text = t(lang, "ref_head", link=link, n=n)
        if config.ref_friends > 0 and config.ref_days > 0:
            left = config.ref_friends - n % config.ref_friends
            text += t(lang, "ref_reward", friends=config.ref_friends, days=config.ref_days, left=left)
        if config.ref_paid_days > 0:
            text += t(lang, "ref_paid_reward", days=config.ref_paid_days)
        if config.ref_discount_pct > 0 and config.ref_discount_friends > 0:
            if n >= config.ref_discount_friends:
                text += t(lang, "ref_discount_on", pct=f"{config.ref_discount_pct:g}")
            else:
                text += t(lang, "ref_discount", friends=config.ref_discount_friends,
                          pct=f"{config.ref_discount_pct:g}", left=config.ref_discount_friends - n)
        bonus = await self.db.bonus_days(uid)
        if bonus:
            text += t(lang, "ref_bonus", days=bonus)
        text += await self.refm_text(uid, lang)
        text += await self.contest_text(uid, lang)
        btn = await self.share_button(uid, lang, t(lang, "ref_share_text"), "btn_invite_share")
        rows = [[btn]] if btn else []
        pay = self.refm_kb(lang, await self.db.ref_balance(uid))
        if pay:
            rows += pay.inline_keyboard
        await self.bot.send_message(chat_id, text, disable_web_page_preview=True,
                                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows) if rows else None)

    # ── конкурс приглашений месяца ───────────────────────────────────────────
    @staticmethod
    def month_bounds(now: datetime | None = None, back: int = 0) -> tuple[datetime, datetime]:
        """Начало и конец календарного месяца UTC (back=1 — прошлый месяц)."""
        now = now or datetime.now(timezone.utc)
        y, m = now.year, now.month - back
        while m < 1:
            y, m = y - 1, m + 12
        start = datetime(y, m, 1, tzinfo=timezone.utc)
        end = datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=timezone.utc)
        return start, end

    async def contest_text(self, uid: int, lang: str, now: datetime | None = None) -> str:
        """Блок «🏆 Конкурс месяца»: призы, топ-5 и место подписчика. Пусто, если конкурс выключен."""
        prizes = config.contest_prizes
        if not prizes:
            return ""
        start, end = self.month_bounds(now)
        top = await self.db.top_referrers_between(start.isoformat(), end.isoformat(), 500)
        medals = ("🥇", "🥈", "🥉")
        prize_line = ", ".join(f"{medals[i] if i < 3 else f'{i + 1}.'} {d}" for i, d in enumerate(prizes))
        text = t(lang, "contest_head", prizes=prize_line, min=config.contest_min,
                 date=self.fmt_dt(end).split(" ")[0] if hasattr(self, "fmt_dt") else end.date().isoformat())
        rows = [t(lang, "contest_row", place=medals[i] if i < 3 else f"{i + 1}.",
                  name=html.escape((r.get("first_name") or t(lang, "trader"))[:16]), n=r["friends"])
                for i, r in enumerate(top[:5])]
        text += "\n" + ("\n".join(rows) if rows else t(lang, "contest_none"))
        mine = next(((i, r) for i, r in enumerate(top) if r["id"] == uid), None)
        if mine:
            text += t(lang, "contest_you", place=mine[0] + 1, n=mine[1]["friends"])
        return text

    async def contest_award(self, now: datetime | None = None) -> int:
        """В начале месяца — награды победителям прошлого месяца (один раз). Возвращает число награждённых."""
        prizes = config.contest_prizes
        if not prizes:
            return 0
        start, end = self.month_bounds(now, back=1)
        key = f"contest_done:{start:%Y-%m}"
        if await self.db.get_kv(key):
            return 0
        await self.db.set_kv(key, "1")
        if not await self.db.get_kv("contest_since"):   # первый запуск: прошлый месяц конкурс не объявлялся
            await self.db.set_kv("contest_since", f"{end:%Y-%m}")
            return 0
        top = await self.db.top_referrers_between(start.isoformat(), end.isoformat(), len(prizes))
        won = 0
        lines = []
        for i, r in enumerate(top):
            if r["friends"] < config.contest_min:
                break
            lang = await self.lang_of(r["id"])
            line = await self.ref_grant(r["id"], prizes[i])
            text = t(lang, "contest_won", place=i + 1, n=r["friends"]) + "\n\n" + line
            await self._send(r["id"], lambda uid=r["id"], text=text: self.bot.send_message(uid, text))
            lines.append(f"{i + 1}. {html.escape(r.get('first_name') or '—')} (id {r['id']}) — {r['friends']} друзей, +{prizes[i]} дн.")
            won += 1
        log.info("contest %s: %s winners", f"{start:%Y-%m}", won)
        if lines:
            for a in config.admin_ids:
                await self._send(a, lambda a=a: self.bot.send_message(
                    a, f"🏆 <b>Конкурс приглашений {start:%m.%Y}</b> — награды выданы:\n" + "\n".join(lines)))
        return won

    # ── страницы с результатами на telegra.ph (goldbot/site.py) ───────────────
    async def site_update(self) -> dict[str, str]:
        """Создаёт или обновляет страницы ru/en/uz. Возвращает язык → адрес. Новые адреса — админам."""
        bot = await self.bot_username()
        if not bot:
            return {}
        link = f"https://t.me/{bot}?start=site"
        tg = site.Telegraph(await self.db.get_kv("site_token") or "")
        if not tg.token:
            await self.db.set_kv("site_token", await tg.create_account("XAUUSD Gold", link))
        rows = await self.db.last_signals(5000)
        reviews = await self.db.published_reviews(8)
        urls, new = {}, []
        for lang in site.LANGS:
            path = await self.db.get_kv(f"site_path:{lang}") or None
            res = await tg.save(path, site.L[lang]["title"], site.content(rows, lang, bot, reviews=reviews),
                                "XAUUSD Gold", link)
            if not path:
                await self.db.set_kv(f"site_path:{lang}", res["path"])
                new.append(f"{lang}: {res['url']}")
            urls[lang] = res["url"]
        if new:
            log.info("site pages created: %s", new)
            for a in config.admin_ids:
                await self._send(a, lambda a=a: self.bot.send_message(
                    a, "🌐 <b>Страницы с результатами созданы</b> (обновляются сами):\n" + "\n".join(new),
                    disable_web_page_preview=True))
        return urls

    async def site_loop(self) -> None:
        await asyncio.sleep(120)
        while config.site_every_h > 0:
            try:
                await self.site_update()
            except Exception as e:  # noqa: BLE001
                log.warning("site update: %s", e)
            await asyncio.sleep(config.site_every_h * 3600)

    async def contest_loop(self) -> None:
        while True:
            try:
                await self.contest_award()
            except Exception:  # noqa: BLE001
                log.exception("contest award")
            await asyncio.sleep(3600)

    # ── реклама: метки в ссылках, воронка и напоминания застрявшим (goldbot/funnel.py) ─────────
    async def ad_sources(self) -> list[str]:
        raw = await self.db.get_kv("ad_sources")
        return json.loads(raw) if raw else []

    async def ad_link(self, src: str) -> str:
        name = await self.bot_username()
        return f"https://t.me/{name}?start={src}" if name else f"?start={src}"

    async def ads_new(self, src: str) -> str:
        """Админ создаёт рекламную ссылку с меткой (её можно и просто придумать — /start всё равно запомнит)."""
        src = funnel.parse_source(src) or ""
        if not src:
            return ("Формат: <code>/ads new tgads1</code>\nМетка — латинские буквы, цифры, _ и -, до 64 символов, "
                    "не начинается с ref_. Для каждого объявления своя метка.")
        srcs = await self.ad_sources()
        if src not in srcs:
            srcs.append(src)
            await self.db.set_kv("ad_sources", json.dumps(srcs))
        link = await self.ad_link(src)
        return (f"🏷 Ссылка для рекламы с меткой <b>{html.escape(src)}</b>:\n<code>{html.escape(link)}</code>\n\n"
                "Вставьте её в объявление Telegram Ads. Кто пришёл, подключил счёт и оплатил — смотрите в /ads")

    async def ads_report(self, days: int | None) -> str:
        since = now() - timedelta(days=days) if days else None
        rows = await self.db.funnel_report(since, exclude=frozenset(config.admin_ids))
        links = {s: await self.ad_link(s) for s in await self.ad_sources()}
        return funnel.report(rows, links, f"за {days} дн." if days else "за всё время")

    async def funnel_remind(self, at: datetime | None = None) -> int:
        """Напоминания тем, кто застрял: не подключил счёт (через 1 и 3 дня) или бросил оплату (через 2 ч и сутки).
        Только тем, кто пришёл / открыл оплату после включения напоминаний; каждое — один раз."""
        if not self.autotrader or await self.db.get_kv("funnel_remind_off") == "1":
            return 0
        at = at or now()
        since_raw = await self.db.get_kv("funnel_since")
        if not since_raw:   # первый запуск: старых подписчиков не трогаем
            await self.db.set_kv("funnel_since", at.isoformat())
            return 0
        since = datetime.fromisoformat(since_raw)
        sent = 0
        for kind, plan, find in (("connect", funnel.REMIND_CONNECT, self.db.remind_connect_candidates),
                                 ("pay", funnel.REMIND_PAY, self.db.remind_pay_candidates)):
            for i, (step, after_h, max_h) in enumerate(plan):
                for u in await find(max(since, at - timedelta(hours=max_h)), at - timedelta(hours=after_h), step):
                    uid = u["id"]
                    if self.is_admin(uid):
                        continue
                    steps = await self.db.funnel_steps(uid)
                    if i and (plan[0][0] not in steps or datetime.fromisoformat(steps[plan[0][0]])
                              > at - timedelta(hours=funnel.REMIND_GAP_H)):
                        continue   # второе — только после первого и не сразу за ним
                    if not await self.db.funnel_mark(uid, step):
                        continue
                    lang = norm(u.get("lang"))
                    key = "fn_pay" if kind == "pay" else f"fn_connect{i + 1}"
                    kb = InlineKeyboardMarkup(inline_keyboard=[[_btn(t(lang, "btn_connect"), "at:yes")]])
                    if await self._send(uid, lambda uid=uid, lang=lang, key=key, kb=kb:
                                        self.bot.send_message(uid, t(lang, key), reply_markup=kb)):
                        sent += 1
        if sent:
            log.info("funnel reminders sent: %s", sent)
        return sent

    async def funnel_remind_loop(self, every: float = 600) -> None:
        while True:
            try:
                await self.funnel_remind()
            except Exception:  # noqa: BLE001
                log.exception("funnel reminders failed")
            await asyncio.sleep(every)

    async def ref_grant(self, uid: int, days: int) -> str:
        """Бесплатные дни автоторговли пригласившему: есть подключённые счета — продлеваем их,
        нет — копим дни до подключения счёта. Возвращает текст строки о награде."""
        lang = await self.lang_of(uid)
        accs = await self.db.user_accounts(uid)
        if accs:
            until = max([await self.db.extend_account(a["id"], days) for a in accs])
            return t(lang, "ref_got_ext", days=days, until=self.fmt_dt(until))
        total = await self.db.add_bonus_days(uid, days)
        return t(lang, "ref_got_bonus", days=days, total=total)

    async def ref_joined(self, friend: int) -> None:
        """Приглашённый друг начал пользоваться ботом (выбрал язык): сообщаем пригласившему и даём награду."""
        u = await self.db.get_user(friend) or {}
        ref = u.get("referred_by")
        if not ref:
            return
        n = await self.db.ref_count(ref)
        lang = await self.lang_of(ref)
        name = html.escape(u.get("first_name") or t(lang, "trader"))
        text = t(lang, "ref_joined", name=name, n=n)
        if config.ref_friends > 0 and config.ref_days > 0:
            if n % config.ref_friends == 0:
                text += "\n\n" + await self.ref_grant(ref, config.ref_days)
            else:
                text += t(lang, "ref_left", left=config.ref_friends - n % config.ref_friends, days=config.ref_days)
        log.info("referral: %s joined by invite of %s (friends: %s)", friend, ref, n)
        await self._send(ref, lambda: self.bot.send_message(ref, text))

    async def ref_friend_paid(self, friend: int) -> None:
        """Приглашённый друг впервые оплатил автоторговлю — пригласившему REF_PAID_DAYS дней бесплатно."""
        if config.ref_paid_days <= 0 or await self.db.get_kv(f"ref_paid:{friend}"):
            return
        ref = (await self.db.get_user(friend) or {}).get("referred_by")
        if not ref:
            return
        await self.db.set_kv(f"ref_paid:{friend}", "1")
        lang = await self.lang_of(ref)
        text = t(lang, "ref_friend_paid") + "\n\n" + await self.ref_grant(ref, config.ref_paid_days)
        log.info("referral: %s paid auto trading, %s gets %s days", friend, ref, config.ref_paid_days)
        await self._send(ref, lambda: self.bot.send_message(ref, text))

    # ── отзывы подписчиков ───────────────────────────────────────────────────
    @staticmethod
    def stars(n: int) -> str:
        return "⭐" * max(0, min(5, int(n)))

    async def reviews_text(self, lang: str, n: int = 10) -> str:
        rows = await self.db.published_reviews(n)
        if not rows:
            return t(lang, "rv_none")
        total, avg = await self.db.review_stats()
        lines = [t(lang, "rv_head", avg=f"{avg:.1f}", n=total)]
        for r in rows:
            lines.append(f"\n{self.stars(r['stars'])} «{html.escape(r['text'] or '')}»\n— "
                         f"{html.escape((r.get('first_name') or t(lang, 'trader'))[:20])}")
        return "\n".join(lines)

    async def review_done(self, uid: int, rid: int, text: str) -> None:
        """Подписчик оценил (и, может быть, написал пару слов): админу — на одобрение или как замечание."""
        rv = await self.db.get_review(rid)
        if not rv or rv["user_id"] != uid or rv["status"] != "new":
            return
        u = await self.db.get_user(uid) or {}
        who = html.escape(u.get("first_name") or "—") + (f" (@{html.escape(u['username'])})" if u.get("username") else "")
        stars = self.stars(rv["stars"])
        if rv["stars"] >= 4 and text:
            await self.db.update_review(rid, text=text, status="wait")
            kb = InlineKeyboardMarkup(inline_keyboard=[[_btn("✅ Опубликовать", f"rv:pub:{rid}"),
                                                        _btn("❌ Не публиковать", f"rv:hide:{rid}")]])
            await self.notify_admins(f"💬 <b>Новый отзыв #{rid}</b> от {who} (id {uid})\n{stars}\n«{html.escape(text)}»\n\n"
                                     "Опубликовать? Его увидят в /reviews, на сайте с результатами и в канале "
                                     "(только имя).", reply_markup=kb)
        else:
            await self.db.update_review(rid, text=text, status="private")
            if text or rv["stars"] <= 3:
                await self.notify_admins(f"💬 Оценка {stars} от {who} (id {uid})"
                                         + (f"\n«{html.escape(text)}»" if text else "") + "\n(не для публикации)")

    async def review_decide(self, rid: int, publish: bool) -> str:
        rv = await self.db.get_review(rid)
        if not rv or rv["status"] != "wait":
            return f"Отзыв #{rid} уже обработан"
        await self.db.update_review(rid, status="published" if publish else "hidden")
        if not publish:
            return f"❌ Отзыв #{rid} не публикуем"
        uid = rv["user_id"]
        lang = await self.lang_of(uid)
        await self._send(uid, lambda: self.bot.send_message(uid, t(lang, "rv_published")))
        name = html.escape(((await self.db.get_user(uid) or {}).get("first_name") or "")[:20])
        await self.to_channel(lambda cid, lg: self.bot.send_message(
            cid, f"💬 {self.stars(rv['stars'])}\n«{html.escape(rv['text'] or '')}»" + (f"\n— {name}" if name else "")))
        return f"✅ Отзыв #{rid} опубликован"

    async def review_ask(self, now: pd.Timestamp | None = None) -> int:
        """Раз в день в REVIEW_TIME, если сигналы за 7 дней в плюсе, — просим оценку. Возвращает, скольких спросили."""
        at = parse_hhmm(config.review_time)
        now = now or pd.Timestamp.now(tz="UTC")
        local = now.tz_convert(config.display_tz)
        if at is None or config.review_batch <= 0 or local < local.normalize() + at:
            return 0
        key = f"rv_day:{local:%Y-%m-%d}"
        if await self.db.get_kv(key):
            return 0
        await self.db.set_kv(key, "1")
        week = await self.db.signals_between((now - pd.Timedelta(days=7)).to_pydatetime(), now.to_pydatetime())
        pips = sum(p for p in (signal_pips(x) for x in week if not x.get("prop_only")) if p is not None)
        if pips <= 0:
            return 0
        users = [u for u in await self.db.all_users() if not u.get("blocked")]
        paying = {a["user_id"] for a in await self.db.trade_accounts()}
        users.sort(key=lambda u: u["id"] not in paying)   # сначала те, у кого автоторговля
        asked = 0
        for u in users:
            if asked >= config.review_batch:
                break
            joined = pd.Timestamp(u["joined_at"])
            joined = joined.tz_localize("UTC") if joined.tzinfo is None else joined
            if now - joined < pd.Timedelta(days=config.review_min_days):
                continue
            last = await self.db.get_kv(f"rv_asked:{u['id']}")
            if last and now - pd.Timestamp(last) < pd.Timedelta(days=config.review_every_days):
                continue
            await self.db.set_kv(f"rv_asked:{u['id']}", now.isoformat())
            lang = norm(u.get("lang"))
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [_btn("⭐" * i, f"rv:s:{i}") for i in (5, 4)], [_btn("⭐" * i, f"rv:s:{i}") for i in (3, 2, 1)],
                [_btn(t(lang, "rv_btn_later"), "rv:later")]])
            if await self._send(u["id"], lambda uid=u["id"], lg=lang, kb=kb: self.bot.send_message(
                    uid, t(lg, "rv_ask"), reply_markup=kb)):
                asked += 1
        log.info("review ask: %s users (week %+.0f pips)", asked, pips)
        return asked

    async def review_loop(self) -> None:
        while config.review_time:
            try:
                await self.review_ask()
            except Exception:  # noqa: BLE001
                log.exception("review ask")
            await asyncio.sleep(300)

    # ── деньги партнёрам: REF_COMMISSION_PCT % от каждой оплаты друга ──────────
    async def ref_commission(self, friend: int, paid_cents: int, tx: str) -> int:
        """Приглашённый друг оплатил автоторговлю в USDT — пригласившему процент на баланс. Возвращает центы."""
        if config.ref_commission_pct <= 0 or paid_cents <= 0:
            return 0
        ref = (await self.db.get_user(friend) or {}).get("referred_by")
        if not ref or ref == friend:
            return 0
        cents = int(paid_cents * config.ref_commission_pct / 100)
        if cents <= 0 or not await self.db.add_ref_earning(ref, friend, tx, cents):
            return 0
        bal = await self.db.ref_balance(ref)
        lang = await self.lang_of(ref)
        text = t(lang, "refm_got", amount=fmt_cents(cents), pct=f"{config.ref_commission_pct:g}", balance=fmt_cents(bal))
        text += (t(lang, "refm_can_withdraw") if bal >= config.ref_payout_min * 100
                 else t(lang, "refm_min", min=f"{config.ref_payout_min:g}"))
        log.info("referral commission: %s paid, %s gets %s cents (balance %s)", friend, ref, cents, bal)
        await self._send(ref, lambda: self.bot.send_message(ref, text, reply_markup=self.refm_kb(lang, bal)))
        return cents

    def refm_kb(self, lang: str, bal: int) -> InlineKeyboardMarkup | None:
        if config.ref_commission_pct <= 0 or bal < config.ref_payout_min * 100:
            return None
        return InlineKeyboardMarkup(inline_keyboard=[[_btn(t(lang, "refm_btn", amount=fmt_cents(bal)), "refm:req")]])

    async def refm_text(self, uid: int, lang: str) -> str:
        """Блок «💸 Деньги за друзей» для экрана «Пригласить друга»."""
        if config.ref_commission_pct <= 0:
            return ""
        earned, paid = await self.db.ref_earned(uid)
        return t(lang, "refm_info", pct=f"{config.ref_commission_pct:g}", earned=fmt_cents(earned),
                 paid=fmt_cents(paid), balance=fmt_cents(await self.db.ref_balance(uid)),
                 min=f"{config.ref_payout_min:g}")

    async def refm_request(self, uid: int, lang: str) -> str:
        """Партнёр просит вывести баланс: заявка админам. Возвращает текст ответа партнёру."""
        if any(p["ref_id"] == uid for p in await self.db.ref_payouts("pending", 500)):
            return t(lang, "refm_pending")
        bal = await self.db.ref_balance(uid)
        if config.ref_commission_pct <= 0 or bal < config.ref_payout_min * 100:
            return t(lang, "refm_min", min=f"{config.ref_payout_min:g}").strip()
        pid = await self.db.add_ref_payout(uid, bal)
        if pid is None:
            return t(lang, "refm_pending")
        u = await self.db.get_user(uid) or {}
        who = html.escape(u.get("first_name") or "—") + (f" (@{html.escape(u['username'])})" if u.get("username") else "")
        earned, paid = await self.db.ref_earned(uid)
        text = (f"💸 <b>Заявка на выплату партнёру #{pid}</b>\n{who}, id <code>{uid}</code>\n"
                f"Сумма: <b>{fmt_cents(bal)} USDT</b> (всего начислено {fmt_cents(earned)}, выплачено {fmt_cents(paid)})\n"
                f"Друзей пригласил: {await self.db.ref_count(uid)}")
        rows = []
        if config.xrocket_token:
            rows.append([_btn("🚀 Отправить через xRocket", f"refm:send:{pid}")])
        rows.append([_btn("✅ Уже выплатил сам", f"refm:done:{pid}"), _btn("❌ Отклонить", f"refm:no:{pid}")])
        kb = InlineKeyboardMarkup(inline_keyboard=rows)
        for a in config.admin_ids:
            await self._send(a, lambda a=a: self.bot.send_message(a, text, reply_markup=kb))
        log.info("referral payout request #%s: %s, %s cents", pid, uid, bal)
        return t(lang, "refm_requested", amount=fmt_cents(bal))

    async def refm_finish(self, pid: int, action: str) -> str:
        """Админ решил по заявке: send — платим через xRocket, done — уже заплатил сам, no — отклонить.
        Возвращает текст для админа."""
        p = await self.db.get_ref_payout(pid)
        if not p or p["status"] != "pending":
            return f"Заявка #{pid} уже закрыта" if p else f"Заявки #{pid} нет"
        uid, lang = p["ref_id"], await self.lang_of(p["ref_id"])
        amount = fmt_cents(p["cents"])
        if action == "send":
            if not config.xrocket_token:
                return "XROCKET_TOKEN не задан — заплатите сами и нажмите «Уже выплатил сам»"
            try:
                res = await xr.XRocketPay(config.xrocket_token, config.xrocket_api_url).payout(
                    uid, p["cents"] / 100, f"refpay-{pid}", "XAUUSD Gold: partner reward")
            except Exception as e:  # noqa: BLE001
                log.warning("xrocket payout #%s: %s", pid, e)
                return (f"⚠️ xRocket не выплатил #{pid}: {html.escape(str(e))[:300]}\n\nПроверьте баланс USDT "
                        f"в приложении xRocket или заплатите сами и нажмите «Уже выплатил сам».")
            note = f"xrocket:{res.get('payoutId') or res.get('id') or ''}"
            if not await self.db.finish_ref_payout(pid, "paid", note):
                return f"Заявка #{pid} уже закрыта"
            await self._send(uid, lambda: self.bot.send_message(uid, t(lang, "refm_paid_xr", amount=amount)), always=True)
            return f"✅ #{pid}: {amount} USDT отправлено через xRocket"
        if action == "done":
            if not await self.db.finish_ref_payout(pid, "paid", "manual"):
                return f"Заявка #{pid} уже закрыта"
            await self._send(uid, lambda: self.bot.send_message(uid, t(lang, "refm_paid", amount=amount)), always=True)
            return f"✅ #{pid}: отмечено выплаченным ({amount} USDT)"
        if not await self.db.finish_ref_payout(pid, "rejected", "admin"):
            return f"Заявка #{pid} уже закрыта"
        await self._send(uid, lambda: self.bot.send_message(uid, t(lang, "refm_rejected", amount=amount)), always=True)
        return f"❌ #{pid}: отклонено, {amount} USDT вернулись на баланс партнёра"

    async def to_channel(self, make, raise_errors: bool = False):
        """make(chat_id, lang) → корутина отправки. Ошибка канала не мешает рассылке подписчикам."""
        cid = await self.chan_target()
        if cid is None:
            return None
        lang = await self.chan_lang()
        for _ in range(3):
            try:
                return await make(cid, lang)
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
            except Exception as e:  # noqa: BLE001
                if raise_errors:
                    raise
                log.error("Telegram-канал: не удалось отправить пост (%s). Бот админ в канале? /channel", e)
                return None
        return None

    async def chan_card(self, sid: int) -> dict | None:
        v = await self.db.get_kv(f"chan_card:{sid}")
        return json.loads(v) if v else None

    async def chan_reply(self, sid: int) -> dict:
        """Ответом на пост сигнала в канале (если он есть)."""
        c = await self.chan_card(sid)
        return reply_to(c and c.get("m"))

    async def chan_post_signal(self, s: NewSignal) -> None:
        async def send(cid, lang):
            strong = t(lang, "sig_strong", x=f"{round(s.size, 2):g}") if s.size > 1 + 1e-9 else ""
            rules = t(lang, "sig_rules", n=config.max_sl_streak) if config.max_sl_streak > 0 else ""
            caption = (with_lot(s.texts[lang], strong + late_hint(lang, s.direction, s.entry)) + rules
                       + await self.chan_cta(lang))
            m = await self.bot.send_photo(cid, BufferedInputFile(s.image, filename=f"signal_{s.id}.png"),
                                          caption=caption)
            await self.db.set_kv(f"chan_card:{s.id}", json.dumps({"m": m.message_id, "c": caption}))
            return m
        await self.to_channel(send)

    async def chan_text(self, make_text, reply: dict | None = None, **kw) -> None:
        """Текстовый пост в канал: make_text(lang) → текст."""
        await self.to_channel(lambda cid, lang: self.bot.send_message(cid, make_text(lang), **(reply or {}), **kw))

    async def channel_panel(self) -> tuple[str, InlineKeyboardMarkup]:
        """/channel для админа: какой канал подключён, язык постов, кнопки."""
        cid = await self.chan_target()
        lang = await self.chan_lang()
        langs = [InlineKeyboardButton(text=("• " if code == lang else "") + label, callback_data=f"chan:lang:{code}")
                 for code, label in LANG_BUTTONS]
        lang_rows = [langs[i:i + 3] for i in range(0, len(langs), 3)]
        if cid is None:
            text = ("📢 <b>Telegram-канал не подключён</b>\n\n"
                    "1. Создайте канал в Telegram (открытый или закрытый).\n"
                    "2. Канал → Управление каналом → Администраторы → Добавить администратора → "
                    "найдите этого бота → разрешите «Публикация сообщений» → Сохранить.\n"
                    "3. Бот сам напишет вам сюда, что канал подключён.\n\n"
                    "После этого в канал будет уходить всё, что получают подписчики: сигналы, фиксация и безубыток, "
                    "итоги сделок, отчёты, утренние разборы и новости.")
            return text, InlineKeyboardMarkup(inline_keyboard=lang_rows)
        try:
            chat = await self.bot.get_chat(cid)
            name = html.escape(chat.title or str(cid))
        except Exception as e:  # noqa: BLE001
            name = f"{html.escape(str(cid))}\n⚠️ Бот не видит канал: {html.escape(str(e))[:150]}"
        text = (f"📢 <b>Telegram-канал подключён</b>: {name}\n\n"
                "Туда уходит всё, что получают подписчики: сигналы, фиксация и безубыток, итоги сделок, отчёты, "
                "утренние разборы и новости. Язык постов — ниже.")
        return text, InlineKeyboardMarkup(inline_keyboard=[
            *lang_rows,
            [InlineKeyboardButton(text="📨 Тестовый пост", callback_data="chan:test")],
            [InlineKeyboardButton(text="⛔️ Отключить канал", callback_data="chan:off")]])

    async def broadcast_signal(self, s: NewSignal) -> None:
        """Каждому подписчику — картинка и текст с его лотом (по его капиталу)."""
        self.spawn(self.autotrade_open(s))   # на подключённых счетах сделка открывается сразу
        try:   # отдельный проп-сигнал тем, кто заполнил анкету проп-фирмы
            await self.broadcast_prop_signal(s)
        except Exception:  # noqa: BLE001
            log.exception("prop signal #%s", s.id)
        if s.prop_only:   # пробой при сильном разгоне (ADX): только проп-счета и проп-сигналы
            return
        await self.chan_post_signal(s)
        only_prop = await self.ps_only_uids()   # отключили обычные сигналы ради проп-сигналов
        uids = [u for u in await self.db.active_user_ids() if u not in only_prop]
        langs = await self.db.user_langs()
        caps = await self.db.user_capitals()
        images: dict[float, bytes] = {}  # лот → картинка (рисуем один раз на каждый разный лот)

        async def image_for(capital: float | None) -> bytes:
            if not capital or s.render is None:
                return s.image
            p = lot_plan(capital, s.sl_pips, s.tp_pips, s.tp1_pips, s.part, s.size)
            if p["lot"] not in images:
                extra = {}
                if s.tp1 and s.part:   # у линии TP1 — сколько даст фиксация части, у TP — остаток
                    extra = {"tp1_note": f"{100 * s.part:.0f}% +${fmt_usd(money(p['lot'], s.tp1_pips) * s.part)}",
                             "tp_note": f"+${fmt_usd(money(p['lot'], s.tp_pips) * (1 - s.part))}"}
                try:
                    images[p["lot"]] = await asyncio.to_thread(
                        s.render, lot=f"LOT {p['lot']:.2f}",
                        sl_note=f"−${fmt_usd(p['loss'])}", **{"tp_note": f"+${fmt_usd(p['profit'])}", **extra})
                except Exception:  # noqa: BLE001
                    log.exception("lot chart")
                    images[p["lot"]] = s.image
            return images[p["lot"]]

        ok = 0
        file_ids: dict[int, str] = {}   # картинка → file_id в Telegram: загружаем один раз, дальше по ссылке
        for u in uids:
            lang, capital = norm(langs.get(u)), caps.get(u)
            img = await image_for(capital)
            caption = signal_caption(lang, s.texts[lang], capital, s.direction, s.entry, s.sl_pips, s.tp_pips,
                                     s.tp1_pips, s.part, s.size)
            box: dict = {}

            async def send_card(u=u, img=img, caption=caption, lang=lang, box=box):
                box["m"] = await self.send_photo_cached(
                    file_ids, u, img, f"signal_{s.id}.png", caption=caption, reply_markup=decision_kb(lang, s.id))
            sent = await self._send(u, send_card)
            if sent:  # запоминаем, кто получил сигнал, с каким лотом (0 — капитал не указан) и его карточку
                msg = box.get("m")
                await self.db.add_signal_lot(
                    s.id, u, lot_plan(capital, s.sl_pips, s.tp_pips, size=s.size)["lot"] if capital else 0,
                    getattr(msg, "message_id", None), caption if config.live_card else None)
            ok += sent
            await asyncio.sleep(0.04)
        log.info("signal #%s sent to %s users", s.id, ok)

    async def broadcast_news_close(self, s: dict, price: float, ev: dict, mins: int) -> None:
        """Перед важной новостью: всем — закрыть сделку по рынку."""
        self.spawn(self.autotrade_close(s["id"]))
        await self.prop_signal_closed(s, "news", price)
        if s.get("prop_only"):
            return
        self.spawn(self.update_cards(s, "news", price))
        side = "BUY" if s["direction"] == 1 else "SELL"
        res = s["direction"] * (price - s["entry"]) / PIP
        langs = await self.db.user_langs()

        def text(lang: str) -> str:
            return t(lang, "news_close", id=s["id"], side=side, entry=f"{s['entry']:.2f}", mins=mins,
                     title=html.escape(ev.get("title", "")), price=f"{price:.2f}", pips=f"{res:+.0f}")

        await self.chan_text(text, await self.chan_reply(s["id"]))
        skip = await self.ps_only_uids() - set(await self.db.signal_lots(s["id"]))
        n = await self.broadcast([u for u in await self.db.all_user_ids() if u not in skip],
                                 lambda u: self.bot.send_message(u, text(norm(langs.get(u)))))
        log.info("news close #%s sent to %s users", s["id"], n)

    async def prop_news_close(self, s: dict, price: float, ev: dict, mins: int) -> None:
        """За PROP_NEWS_CLOSE_MIN минут до NFP / CPI / ФРС: проп-счета и проп-сигналы закрывают сделку по рынку,
        обычные счета и сигнал остаются (reports/news_research.md)."""
        self.spawn(self.autotrade_close(s["id"], only_prop=True))
        await self.prop_signal_closed(s, "news", price)

    async def broadcast_close(self, s: dict, status: str, price: float) -> None:
        """Итог сигнала — всем участникам бота (подписчикам и тем, у кого доступ закончился)."""
        # что не закрыл брокер по своим SL/TP — закрываем (проп-счета ведут свои SL/TP, кроме стопа и тейка сигнала)
        # проп-счета ведут свои SL/TP у брокера: безубыток, разворот и (при стопе шире, PROP_SL_MULT) стоп сигнала
        # их не закрывают
        skip = status in ("be", "rev") or (status == "sl" and config.prop_sl_mult > 1)
        self.spawn(self.autotrade_close(s["id"], skip_prop=skip))
        await self.prop_signal_closed(s, status, price)
        if s.get("prop_only"):   # сигнал только для проп-счетов: подписчикам о нём не писали
            return
        side = "BUY" if s["direction"] == 1 else "SELL"
        if status == "rev":
            s = {**s, "exit_price": price}
        level = {"tp": s["tp"], "sl": s["sl"], "be": s["entry"]}.get(status, price)
        res = signal_pips(s, status)   # весь лот: зафиксированная часть + остаток
        pips = abs(res)
        st = await self.db.stats()
        wins = st["tp"] + st["be"]
        closed = wins + st["sl"]
        key = {"tp": "close_tp", "sl": "close_sl", "be": "close_be", "rev": "close_rev"}[status]

        def text(lang: str) -> str:
            head = t(lang, key, id=s["id"], side=side, pips=f"{pips:.0f}", price=f"{price:.2f}")
            if s.get("part_at") and status in ("tp", "rev"):
                head += part_split(lang, s, status)
            elif s.get("part_at") and status == "be":
                head += t(lang, "close_part_note", pct=f"{100 * (s.get('part') or 0):.0f}", tp1=f"{s['tp1']:.2f}",
                          pips=f"{part_pips(s):+.0f}")
            return (head + "\n\n" + excursion_text(lang, s, status)
                    + t(lang, "close_body", entry=f"{s['entry']:.2f}", exit=f"{level:.2f}",
                                  sl=f"{s['sl']:.2f}", tp=f"{s['tp']:.2f}", tp_n=wins, sl_n=st["sl"])
                    + (t(lang, "winrate", wr=f"{100 * wins / closed:.0f}") if closed else ""))

        image = None
        df = self.engine.df_for(s.get("strategy"))
        if df is not None:
            try:
                label = {"tp": "TAKE PROFIT", "sl": "STOP LOSS", "be": "BREAKEVEN", "rev": "REVERSAL"}[status]
                image = render_signal(df, s["direction"], s["entry"], s["sl"], s["tp"],
                                      f"XAUUSD · #{s['id']} · {label}",
                                      tz=config.display_tz, mfe=s.get("mfe"), mae=s.get("mae"), pip=PIP,
                                      tp1=s.get("tp1"))
            except Exception:  # noqa: BLE001
                log.exception("close chart")
        langs = await self.db.user_langs()

        # у кого был лот в этом сигнале — пересчитываем баланс и пишем результат в $
        results: dict[int, str] = {}
        for u, lot in (await self.db.signal_lots(s["id"])).items():
            if not lot:
                continue
            pnl = money(lot, pips) * (1 if res >= 0 else -1)
            bal = await self.db.add_capital(u, pnl)
            results[u] = (lot, pnl, bal)

        def balance_text(lang: str, u: int) -> str:
            if u not in results:
                return ""
            lot, pnl, bal = results[u]
            sign = "+" if pnl >= 0 else "−"
            return t(lang, "close_balance", lot=f"{lot:.2f}", pnl=f"{sign}${fmt_usd(abs(pnl))}", bal=fmt_usd(bal))

        declined = await self.db.declined_users(s["id"])
        cards = {c["user_id"]: c["msg_id"] for c in await self.db.signal_cards(s["id"])}
        await self.update_cards(s, status, price)

        # прибыльный итог — с кнопкой «Поделиться»: друг получает текст результата и личную ссылку-приглашение
        share_ok = res > 0 and bool(await self.bot_username())

        async def make(u: int):
            lang = norm(langs.get(u))
            body = text(lang) + balance_text(lang, u)
            reply = reply_to(cards.get(u))   # итог — ответом на карточку сигнала
            if share_ok:
                btn = await self.share_button(u, lang, t(lang, "share_win", id=s["id"], side=side, pips=f"{pips:.0f}"))
                if btn:
                    reply["reply_markup"] = InlineKeyboardMarkup(inline_keyboard=[[btn]])
            if image:
                return await self.bot.send_photo(u, BufferedInputFile(image, f"result_{s['id']}.png"), caption=body,
                                                 **reply)
            return await self.bot.send_message(u, body, **reply)

        chan_reply = await self.chan_reply(s["id"])

        async def chan_close(cid, lang):
            body = text(lang) + await self.chan_cta(lang)
            if image:
                return await self.bot.send_photo(cid, BufferedInputFile(image, f"result_{s['id']}.png"),
                                                 caption=body, **chan_reply)
            return await self.bot.send_message(cid, body, **chan_reply)
        await self.to_channel(chan_close)

        # кто нажал «Отклонить» под этим сигналом — результат по нему не присылаем; кто получает только
        # проп-сигналы и этот сигнал не получал — тоже (у него свой итог проп-сделки)
        declined |= await self.ps_only_uids() - set(results) - set(cards)
        await self.broadcast([u for u in await self.db.all_user_ids() if u not in declined], make)

    async def broadcast_news_lock(self, s: dict, price: float, ev: dict, mins: int) -> None:
        """За NEWS_GUARD_MIN минут до NFP / CPI / ФРС: часть прибыли — по текущей цене, остаток в безубыток."""
        await self.broadcast_partial(s, price, news=(ev, mins))

    async def broadcast_partial(self, s: dict, price: float, news: tuple[dict, int] | None = None) -> None:
        """Цена дошла до TP1: тем, кто получил сигнал — закрыть часть и перенести стоп в безубыток;
        на счетах автоторговли бот делает это сам. news — (событие, минут до него): фиксация перед новостью."""
        self.spawn(self.autotrade_partial(s["id"], s.get("part") or 0))
        if s.get("prop_only"):
            return
        self.spawn(self.update_cards(s, "partial", price))
        cards = {c["user_id"]: c["msg_id"] for c in await self.db.signal_cards(s["id"])}
        langs = await self.db.user_langs()
        side = "BUY" if s["direction"] == 1 else "SELL"
        pct = f"{100 * (s.get('part') or 0):.0f}"
        tp1_pips = abs(s["tp1"] - s["entry"]) / PIP
        lots = await self.db.signal_lots(s["id"])

        def head(lang: str) -> str:
            if news is None:
                return ""
            return t(lang, "news_lock_head", mins=news[1], title=html.escape(news[0].get("title", "")))

        def make(u: int):
            lang = norm(langs.get(u))
            text = head(lang) + t(lang, "partial", id=s["id"], side=side, tp1=f"{s['tp1']:.2f}", price=f"{price:.2f}",
                                  pct=pct, entry=f"{s['entry']:.2f}", tp=f"{s['tp']:.2f}", pips=f"{tp1_pips:.0f}")
            lot = lots.get(u) or 0
            if lot:
                close = split_volume(lot, s.get("part") or 0)   # как на автоторговле: 0.03 → закрыть 0.02
                if close > 0:
                    text += t(lang, "partial_lot", lot=f"{lot:.2f}", close=f"{close:.2f}", left=f"{lot - close:.2f}",
                              pnl=fmt_usd(money(close, tp1_pips)))
                else:
                    text += t(lang, "partial_min", lot=f"{lot:.2f}")
            return self.bot.send_message(u, text, **reply_to(cards.get(u)))

        await self.chan_text(lambda lang: head(lang) + t(lang, "partial", id=s["id"], side=side, tp1=f"{s['tp1']:.2f}",
                                            price=f"{price:.2f}", pct=pct, entry=f"{s['entry']:.2f}",
                                            tp=f"{s['tp']:.2f}", pips=f"{tp1_pips:.0f}"),
                             await self.chan_reply(s["id"]))
        n = await self.broadcast(list(lots), make)
        log.info("partial for signal #%s sent to %s users", s["id"], n)

    async def autotrade_partial(self, sid: int, fraction: float) -> None:
        if not self.autotrader:
            return
        lock = self.__dict__.setdefault("_partial_lock", asyncio.Lock())   # не делать фиксацию дважды одновременно
        try:
            async with lock:
                results = await self.autotrader.partial_signal(sid, fraction)
        except Exception:  # noqa: BLE001
            log.exception("autotrade partial #%s", sid)
            return
        langs = await self.db.user_langs()
        multi = await self.multi_users()
        for r in results:
            if not r.ok:
                if r.error == "CLOSED":
                    log.warning("autotrade partial #%s for %s (%s): position already closed", sid, r.uid, r.login)
                else:   # админу придёт сообщение; через минуту бот попробует снова (partial_loop)
                    log.error("autotrade partial #%s for %s (%s): %s", sid, r.uid, r.login, r.error)
                continue
            lang = norm(langs.get(r.uid))
            text = (t(lang, "at_partial", id=sid, closed=f"{r.closed:.2f}", left=f"{r.left:.2f}", stop=f"{r.stop:.2f}")
                    if r.closed else t(lang, "at_partial_be", id=sid, stop=f"{r.stop:.2f}"))
            if r.uid in multi:
                text = t(lang, "at_acc_prefix", login=html.escape(r.login)) + text
            await self._send(r.uid, lambda u=r.uid, x=text: self.bot.send_message(u, x))

    async def partial_loop(self, every: float = 60) -> None:
        """Раз в минуту: по сигналам, где часть прибыли уже зафиксирована, доделать фиксацию и безубыток на счетах
        автоторговли, где не получилось с первого раза (нет связи с MetaApi и т. п.)."""
        while True:
            await asyncio.sleep(every)
            if not self.autotrader:
                continue
            try:
                for s in await self.db.open_signals():
                    if s.get("part_at") and s.get("part"):
                        await self.autotrade_partial(s["id"], s["part"])
            except Exception:  # noqa: BLE001
                log.warning("partial loop", exc_info=True)

    async def broadcast_late(self, s: dict, price: float, moved: float) -> None:
        """Цена уже ушла от входа к тейку — тем, кто получил сигнал: не входите, вы опоздали."""
        if s.get("prop_only"):
            return
        langs = await self.db.user_langs()
        side = "BUY" if s["direction"] == 1 else "SELL"
        uids = list(await self.db.signal_lots(s["id"]))

        def make(u: int):
            lang = norm(langs.get(u))
            return self.bot.send_message(u, t(lang, "late", id=s["id"], side=side, entry=f"{s['entry']:.2f}",
                                              price=f"{price:.2f}", pips=f"{moved:.0f}"))

        await self.chan_text(lambda lang: t(lang, "late", id=s["id"], side=side, entry=f"{s['entry']:.2f}",
                                            price=f"{price:.2f}", pips=f"{moved:.0f}"),
                             await self.chan_reply(s["id"]))
        n = await self.broadcast(uids, make)
        log.info("late warning for signal #%s sent to %s users", s["id"], n)

    async def broadcast_day_closed(self, streak: int) -> None:
        """Серия стопов: всем подписчикам — торговый день закрыт, у кого указан капитал — сколько осталось."""
        langs = await self.db.user_langs()
        caps = await self.db.user_capitals()

        def make(u: int):
            lang = norm(langs.get(u))
            text = t(lang, "day_closed", n=streak)
            if caps.get(u):
                text += t(lang, "day_closed_cap", cap=fmt_usd(caps[u]))
            return self.bot.send_message(u, text)

        await self.chan_text(lambda lang: t(lang, "day_closed", n=streak))
        only_prop = await self.ps_only_uids()   # у них свой проп-поток со своим стопом дня
        n = await self.broadcast([u for u in await self.db.active_user_ids() if u not in only_prop], make)
        log.info("day closed after %s SL, sent to %s users", streak, n)

    async def broadcast_all(self, make_text) -> None:
        """Всем пользователям, каждому на его языке: make_text(lang) → текст."""
        langs = await self.db.user_langs()
        texts: dict[str, str] = {}

        def make(u: int):
            lang = norm(langs.get(u))
            if lang not in texts:
                texts[lang] = make_text(lang)
            return self.bot.send_message(u, texts[lang])

        await self.chan_text(make_text)
        await self.broadcast(await self.db.all_user_ids(), make)

    def app_button(self, lang: str) -> InlineKeyboardButton | None:
        """Кнопка «Открыть приложение» (Mini App), если адрес приложения уже известен."""
        wa = getattr(self, "webapp", None)
        url = wa.url if wa else None
        return InlineKeyboardButton(text=t(lang, "btn_app"), web_app=WebAppInfo(url=url)) if url else None

    # ── разбор графика по скриншоту ────────────────────────────────────────────
    def _chart_key(self, uid: int) -> str:
        return f"chart:{uid}:{datetime.now(ZoneInfo(config.display_tz)).date().isoformat()}"

    async def chart_left(self, uid: int) -> int | None:
        """Сколько разборов осталось сегодня; None — без лимита (админ)."""
        if self.is_admin(uid):
            return None
        used = int(await self.db.get_kv(self._chart_key(uid), "0") or 0)
        return max(0, config.chart_ai_daily - used)

    async def chart_context(self, uid: int) -> str:
        """Живые данные бота для разбора: цена, дневной тренд, открытый сигнал, фон новостей."""
        lines = []
        try:
            price = await self.engine.fresh_price()
            if price:
                lines.append(f"Current XAUUSD price: {price:.2f}")
            trend = await self.engine.daily_trend(pd.Timestamp.now(tz="UTC"))
            lines.append("Bot's daily trend (D1 close vs EMA50): " + ("up" if trend > 0 else "down" if trend < 0 else "flat"))
        except Exception:  # noqa: BLE001 — без данных бота разбираем только картинку
            log.warning("chart context: no market data", exc_info=True)
        try:
            opened = [x for x in await self.db.open_signals() if not x.get("prop_only")]
            if opened:
                s = opened[-1]
                lines.append(f"Bot's open signal #{s['id']}: {'BUY' if s['direction'] == 1 else 'SELL'} "
                             f"entry {s['entry']:.2f}, SL {s['sl']:.2f}, TP {s['tp']:.2f}")
            else:
                lines.append("Bot has no open signal now.")
        except Exception:  # noqa: BLE001
            log.warning("chart context: open signals", exc_info=True)
        cached = getattr(self.news, "_bias", None)   # оценка новостей из кэша, без нового запроса
        if cached and cached[1]:
            b = cached[1]
            lines.append(f"News background for gold: {b.get('bias')} ({b.get('strength')})")
        return "\n".join(lines)

    async def chart_off(self, m: Message, lang: str) -> None:
        """Разбор недоступен: вежливый ответ и меню без кнопки разбора (старая клавиатура заменится)."""
        text = t(lang, "chart_off")
        if self.is_admin(m.from_user.id) and not ai_status.enabled():
            text += ("\n\n🛠 Видно только админу: ИИ выключен — на счёте Anthropic закончились деньги. "
                     "Пополните баланс на console.anthropic.com, бот сам проверит и включит разбор.")
        await m.answer(text, reply_markup=menu(lang, m.from_user.id))

    async def chart_review(self, m: Message) -> None:
        uid = m.from_user.id
        if not await self.db.get_user(uid):
            await self.db.add_user(uid, m.from_user.username, m.from_user.first_name)
        lang = await self.lang_of(uid)
        if not config.chart_ai_daily or not chart_vision.available():
            await self.chart_off(m, lang)
            return
        if uid in self._chart_busy:
            await m.answer(t(lang, "chart_busy"))
            return
        left = await self.chart_left(uid)
        if left == 0:
            await m.answer(t(lang, "chart_limit", limit=config.chart_ai_daily))
            return
        file_id = m.photo[-1].file_id if m.photo else m.document.file_id
        if m.document and (m.document.file_size or 0) > 10 * 1024 * 1024:
            await m.answer(t(lang, "chart_fail"))
            return
        self._chart_busy.add(uid)
        wait = None
        try:
            wait = await m.answer(t(lang, "chart_wait"))
            try:
                buf = await self.bot.download(file_id)
                image = buf.read()
            except Exception as e:  # noqa: BLE001
                raise chart_vision.ChartVisionError(f"не удалось скачать картинку из Telegram: {type(e).__name__}: {e}")
            log.info("chart review: uid=%s, %d bytes, %s", uid, len(image), chart_vision.media_type(image))
            text = await chart_vision.analyze(image, t(lang, "news_lang"), await self.chart_context(uid),
                                              config.anthropic_model, m.caption or "")
            if left is not None:   # списываем только удачный разбор
                key = self._chart_key(uid)
                used = int(await self.db.get_kv(key, "0") or 0) + 1
                await self.db.set_kv(key, str(used))
                left -= 1
            tail = "" if left is None else "\n\n" + t(lang, "chart_left", left=left, limit=config.chart_ai_daily)
            await self.send_long(m.chat.id, f"{t(lang, 'chart_head')}\n\n{text}\n\n{t(lang, 'chart_disclaimer')}{tail}",
                                 reply_parameters=ReplyParameters(message_id=m.message_id))
        except Exception as e:  # noqa: BLE001
            reason = str(e) if isinstance(e, chart_vision.ChartVisionError) else f"{type(e).__name__}: {e}"
            log.warning("chart review failed for %s: %s", uid, reason,
                        exc_info=not isinstance(e, chart_vision.ChartVisionError))
            msg = t(lang, "chart_fail")
            if self.is_admin(uid):   # админу — настоящая причина, чтобы не искать в логах
                msg += "\n\n🛠 Причина (видно только админу):\n<code>" + html.escape(reason[:700]) + "</code>"
            await m.answer(msg)
        finally:
            if wait is not None:
                try:
                    await wait.delete()
                except Exception:  # noqa: BLE001
                    pass
            self._chart_busy.discard(uid)

    async def lang_of(self, uid: int) -> str:
        u = await self.db.get_user(uid)
        return norm(u.get("lang") if u else None)

    async def news_trade_on(self) -> bool:
        """Торговля во время новостей: переключатель админа (/newstrade), по умолчанию NEWS_TRADE из .env."""
        v = await self.db.get_kv("news_trade")
        return config.news_trade if v is None else v == "1"

    def is_admin(self, uid: int) -> bool:
        return uid in config.admin_ids

    def at_free(self, uid: int) -> bool:
        """Автоторговля без отдельной оплаты: админы, пока AUTOTRADE_ADMIN_FREE=1, и (бот платный) все,
        у кого оплачен доступ к боту — автоторговля входит в цену."""
        return (config.autotrade_admin_free and self.is_admin(uid)) or (self.bot_paid() and self.has_access(uid))

    # ── бот платный целиком: BOT_PRICE_USD за BOT_ACCESS_DAYS дней ─────────
    @staticmethod
    def bot_paid() -> bool:
        return config.bot_price_usd > 0

    def has_access(self, uid: int) -> bool:
        """Можно пользоваться ботом: бот бесплатный, админ или доступ оплачен (дан /grant)."""
        if not self.bot_paid() or self.is_admin(uid):
            return True
        until = getattr(self, "_access", {}).get(uid)
        return bool(until and until > now())

    def access_until(self, uid: int) -> datetime | None:
        until = getattr(self, "_access", {}).get(uid)
        return until if until and until > now() else None

    async def load_access(self) -> None:
        """При запуске: кто уже оплатил автоторговлю, получает доступ до конца оплаченного срока (один раз)."""
        if self.bot_paid() and not await self.db.get_kv("access_migrated"):
            n = await self.db.access_from_autotrade()
            await self.db.set_kv("access_migrated", "1")
            log.info("paid bot: %s users with paid auto trading got access until their paid date", n)
        self._access = await self.db.access_map()

    def access_price(self, days: int | None = None) -> float:
        """Цена доступа в USDT: BOT_PRICE_USD за каждые BOT_ACCESS_DAYS дней (скидки за друзей нет)."""
        n = max(1, round((days or config.bot_access_days) / max(1, config.bot_access_days)))
        return round(config.bot_price_usd * n, 2)

    async def paywall(self, chat_id: int, lang: str) -> None:
        """Экран оплаты доступа к боту."""
        if not config.usdt_wallet:
            await self.bot.send_message(chat_id, t(lang, "pw_off"))
            return
        price = f"{self.access_price():g}"
        await self.bot.send_message(chat_id, t(lang, "pw_text", price=price, days=config.bot_access_days),
                                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                                        [_btn(t(lang, "pw_btn", price=price), "usdt:bot")]]))

    async def grant_access(self, chat_id: int, uid: int, days: int, pay_text: str | None = None,
                           tx: str | None = None) -> datetime:
        """Доступ к боту на days дней (оплата или подарок админа); счета автоторговли — до того же числа."""
        until = await self.db.extend_access(uid, days)
        self._access[uid] = until
        await self.db.sync_accounts_paid(uid, until)
        lang = await self.lang_of(uid)
        key = "pw_paid" if pay_text else "pw_granted"
        await self._send(uid, lambda: self.bot.send_message(chat_id, t(lang, key, until=self.access_until_text(lang, until)),
                                                            reply_markup=menu(lang, uid)), always=True)
        if pay_text:
            await self.notify_admins_paid(uid, pay_text, f"🔓 Доступ к боту до {self.fmt_dt(until)}", tx)
        return until

    def access_until_text(self, lang: str, until: datetime) -> str:
        return t(lang, "pw_forever") if until.year >= 2090 else self.fmt_dt(until)

    async def access_billing(self) -> None:
        """Бот платный: напоминание за сутки до конца доступа и сообщение, когда доступ закончился."""
        if not self.bot_paid():
            return
        t0 = now()
        for uid, until in list(self._access.items()):
            if self.is_admin(uid) or until.year >= 2090:
                continue
            if t0 < until <= t0 + timedelta(days=1):
                kind = "pw_expiring"
            elif until <= t0 and t0 - until < timedelta(days=3):
                kind = "pw_expired"
            else:
                continue
            key = f"{kind}:{uid}:{until.isoformat()}"
            if await self.db.get_kv(key):
                continue
            await self.db.set_kv(key, "1")
            lang = await self.lang_of(uid)
            price = f"{self.access_price():g}"
            kb = InlineKeyboardMarkup(inline_keyboard=[[_btn(t(lang, "pw_btn", price=price), "usdt:bot")]]) \
                if config.usdt_wallet else None
            await self._send(uid, lambda u=uid, x=t(lang, kind, until=self.fmt_dt(until)), k=kb: self.bot.send_message(
                u, x, reply_markup=k), always=True)

    def free_ids(self) -> frozenset:
        return frozenset(config.admin_ids) if config.autotrade_admin_free else frozenset()

    async def sub_status(self, uid: int, lang: str) -> str:
        """Бот бесплатный — сигналы для всех; платный — до какого числа оплачен доступ."""
        if self.bot_paid() and (until := self.access_until(uid)) and not self.is_admin(uid):
            return t(lang, "pw_status", until=self.access_until_text(lang, until))
        return t(lang, "st_free") if await self.db.get_user(uid) else t(lang, "st_start")

    def at_plan(self) -> tuple[int, int, int]:
        """(дней за одну оплату, ⭐ за них, ⭐ за 30 дней) — по цене AUTOTRADE_MONTH_USD в месяц."""
        return autotrade_plan(config.autotrade_month_usd, config.stars_per_usd, self.stars_cap, config.autotrade_days)

    @property
    def at_days(self) -> int:
        return self.at_plan()[0]

    async def set_stars_cap(self, cap: int) -> None:
        self.stars_cap = cap
        if self.autotrader:
            self.autotrader.paid_days = self.at_days
        await self.db.set_kv("stars_cap", str(cap))

    async def send_auto_invoice(self, chat_id: int, lang: str, acc: dict | None = None) -> None:
        """Счёт на оплату автоторговли (отдельно от подписки на сигналы): без acc — подключение нового
        счёта, с acc — продление этого счёта. Задан кошелёк USDT_TRC20_WALLET — оплата только в USDT, иначе Stars."""
        if not config.usdt_wallet:   # кошелёк USDT не задан — по-старому, Telegram Stars
            await self._stars_invoice(chat_id, lang, acc)
        else:   # оплата только в USDT TRC20, Stars больше не продаём
            disc = await self.ref_discount(chat_id)
            onetap = self.onetap_on()
            offer = t(lang, "usdt_offer_onetap" if onetap else "usdt_offer",
                      price=usdt.fmt_usdt(usdt.to_units(await self.usdt_price_for(chat_id))), days=config.usdt_days)
            if disc:
                offer += t(lang, "usdt_ref_discount", pct=f"{disc:g}", friends=config.ref_discount_friends,
                           full=usdt.fmt_usdt(usdt.to_units(self.usdt_price())))
            cb_base = f"usdt:acc:{acc['id']}" if acc else "usdt:new"
            plans = usdt.parse_plans(config.usdt_plans)
            if len(plans) < 2:   # один тариф — как раньше, одна кнопка
                rows = [[_btn(t(lang, "usdt_btn_onetap" if onetap else "btn_usdt"), cb_base)]]
            else:   # несколько тарифов: 1 / 3 / 6 / 12 месяцев, чем дольше — тем дешевле месяц
                month = await self.usdt_price_for(chat_id)
                offer += t(lang, "usdt_plans_head")
                rows = []
                for months, disc_pct in plans:
                    price = usdt.plan_price(month, months, disc_pct)
                    per = f"{price / months:g}"
                    offer += t(lang, "usdt_plan_line" if disc_pct else "usdt_plan_line1", months=months, price=f"{price:g}",
                               pct=f"{disc_pct:g}", per=per)
                    rows.append([_btn(t(lang, "usdt_plan_btn" if disc_pct else "usdt_plan_btn1", months=months,
                                        price=f"{price:g}", pct=f"{disc_pct:g}"), f"{cb_base}:{months}")])
            await self.bot.send_message(chat_id, offer, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

    @staticmethod
    def onetap_on() -> bool:
        """Включена оплата в одно касание (xRocket или CryptoBot) — в текстах не говорим про TRC20 и адрес."""
        return bool(config.xrocket_token or config.cryptobot_token)

    async def _stars_invoice(self, chat_id: int, lang: str, acc: dict | None = None) -> None:
        days, stars, _ = self.at_plan()
        title = (t(lang, "inv_auto_acc_title", login=acc["login"], days=days) if acc
                 else t(lang, "inv_auto_title", days=days))
        try:
            await self.bot.send_invoice(
                chat_id, title=title, description=t(lang, "inv_auto_desc"),
                payload=f"auto:{acc['id']}" if acc else "auto", currency="XTR", provider_token="",
                prices=[LabeledPrice(label=t(lang, "inv_label", days=days), amount=stars)])
        except TelegramBadRequest as e:
            if stars <= STARS_SAFE_MAX or self.stars_cap <= STARS_SAFE_MAX:
                raise
            # Telegram не принял такую сумму ⭐ в одном счёте — дальше продаём меньше дней за раз (та же цена в месяц)
            log.warning("invoice of %s XTR rejected (%s), stars cap -> %s", stars, e, STARS_SAFE_MAX)
            await self.set_stars_cap(STARS_SAFE_MAX)
            await self._stars_invoice(chat_id, lang, acc)

    def usdt_price(self) -> float:
        return config.usdt_price or config.autotrade_month_usd

    async def ref_discount(self, uid: int) -> float:
        """Скидка на автоторговлю в % за приглашённых друзей (0 — нет)."""
        if config.ref_discount_pct <= 0 or config.ref_discount_friends <= 0:
            return 0.0
        return config.ref_discount_pct if await self.db.ref_count(uid) >= config.ref_discount_friends else 0.0

    async def usdt_price_for(self, uid: int) -> float:
        """Цена в USDT для подписчика — со скидкой за друзей."""
        return round(self.usdt_price() * (1 - await self.ref_discount(uid) / 100), 2)

    @staticmethod
    def plan_months(days: int) -> int:
        """Сколько месяцев (по USDT_DAYS дней) в заявке."""
        return max(1, round(days / max(1, config.usdt_days)))

    async def plan_price_for(self, uid: int, months: int = 1) -> float:
        """Цена в USDT за months месяцев: скидка за друзей и скидка тарифа (USDT_PLANS). Неизвестный тариф — 1 месяц."""
        plans = dict(usdt.parse_plans(config.usdt_plans))
        month = await self.usdt_price_for(uid)
        if months not in plans:
            return month
        return usdt.plan_price(month, months, plans[months])

    async def grant_paid(self, chat_id: int, uid: int, aid: int | None, days: int, pay_text: str,
                         usdt_conn: bool = False, tx: str | None = None) -> None:
        """Оплата автоторговли прошла (Stars или USDT): продлить счёт aid или дать подключение нового
        счёта, сообщить подписчику и админам. usdt_conn — подключение, оплаченное в USDT (на days дней)."""
        lang = await self.lang_of(uid)
        acc = await self.db.get_account(aid) if aid else None
        if acc and acc["user_id"] == uid:   # продление конкретного счёта
            until = await self.db.extend_account(acc["id"], days)
            await self.bot.send_message(chat_id, t(lang, "at_paid_acc", login=acc["login"], until=self.fmt_dt(until)),
                                        reply_markup=menu(lang, uid))
            await self.notify_admins_paid(uid, pay_text, ADM_PAID_ACC.format(login=acc["login"], until=self.fmt_dt(until)), tx)
            return
        # подключение нового счёта (или счёт уже отключён — оплата пойдёт на новый)
        if usdt_conn:
            await self.db.add_usdt_conn(uid, days)
        else:
            await self.db.add_credit(uid)
        await self.bot.send_message(chat_id, t(lang, "at_paid_credit", days=days), reply_markup=menu(lang, uid))
        await self.notify_admins_paid(uid, pay_text, ADM_PAID_NEW.format(days=days), tx)
        if aid:   # продлевали счёт, которого уже нет — подключение не продолжаем
            return
        intent = await self.db.get_kv(f"pay_intent:{uid}") or "real"
        await self.db.set_kv(f"pay_intent:{uid}", "")
        if self.autotrader and uid not in self._connecting:   # сразу продолжаем подключение
            if intent == "prop":
                await self.prop_plan_ask(chat_id, lang)
            elif intent == "pnext":   # счёт следующего этапа FundedNext
                raw = await self.db.get_kv(f"prop_next:{uid}")
                nxt = self.stage_name(lang, (json.loads(raw) if raw else {}).get("stage"))
                label = t(lang, "btn_prop_next", next=nxt)
                await self.bot.send_message(chat_id, label, reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[_btn(label, "at:pnext")]]))
            else:
                await self.show_risks(chat_id, lang, uid)

    async def notify_admins_paid(self, uid: int, pay_text: str, what: str, tx: str | None = None) -> None:
        """Отчёт админам: кто оплатил автоторговлю, сколько, чем и до какого числа."""
        u = await self.db.get_user(uid) or {}
        who = html.escape(u.get("first_name") or "—")
        if u.get("username"):
            who += f" (@{html.escape(u['username'])})"
        text = ADM_PAID.format(who=who, id=uid, pay=html.escape(pay_text), what=what)
        if tx and tx.startswith("cryptobot:"):
            text += f"\n💎 Оплачено через @CryptoBot, счёт #{html.escape(tx.split(':', 1)[1])}"
        elif tx and tx.startswith("xrocket:"):
            text += f"\n🚀 Оплачено через @xRocket, счёт #{html.escape(tx.split(':', 1)[1])}"
        elif tx and not tx.startswith("manual"):
            text += ADM_PAID_TX.format(url=f"https://tronscan.org/#/transaction/{html.escape(tx)}")
        elif tx:
            text += "\n✋ Подтверждено админом вручную"
        for a in config.admin_ids:
            await self._send(a, lambda a=a: self.bot.send_message(a, text, disable_web_page_preview=True))

    # ── оплата USDT TRC20 (goldbot/usdt.py) ───────────────────────────────────
    def usdt_order_kb(self, lang: str, oid: int, cb_url: str | None = None,
                      xr_url: str | None = None) -> InlineKeyboardMarkup:
        top = [[InlineKeyboardButton(text=t(lang, key), url=url)]
               for key, url in (("usdt_cb_btn", cb_url), ("usdt_xr_btn", xr_url)) if url]
        rows = []
        if not top:   # счёта в одно касание нет — оплата переводом USDT TRC20: кнопки бирж с комиссией
            fees = usdt.parse_fees(config.usdt_fees)
            ex = [_btn(name, f"usdt:fee:{oid}:{i}") for i, (name, _) in enumerate(fees)]
            rows = [ex[i:i + 3] for i in range(0, len(ex), 3)]
        return InlineKeyboardMarkup(inline_keyboard=top + rows + [
            [_btn(t(lang, "btn_usdt_check"), f"usdt:chk:{oid}")],
            [_btn(t(lang, "btn_usdt_cancel"), f"usdt:cancel:{oid}")]])

    def usdt_order_text(self, lang: str, o: dict, price: float | None = None) -> str:
        """Текст заявки. Есть счёт в одно касание (xRocket/CryptoBot) — только он, без адреса TRC20 и бирж
        (перевод на адрес по этой заявке бот всё равно засчитает); нет — оплата переводом USDT TRC20."""
        until = self.fmt_dt(datetime.fromtimestamp(o["expires_ms"] / 1000, timezone.utc))
        access = o.get("account_id") == ACCESS_AID
        if o.get("cb_url") or o.get("xr_url"):
            amount = f"{price:g}" if price else usdt.fmt_usdt(o["amount"])
            return t(lang, "pw_order_onetap" if access else "usdt_onetap_order", days=o["days"], amount=amount, until=until)
        text = t(lang, "usdt_order", amount=usdt.fmt_usdt(o["amount"]), wallet=html.escape(config.usdt_wallet),
                 until=until, days=o["days"], tol=f"{config.usdt_tolerance:g}")
        if access and "\n\n" in text:   # заголовок «Доступ к боту» вместо «Оплата автоторговли»
            text = t(lang, "pw_order_head", days=o["days"]) + text[text.index("\n\n"):]
        return text

    async def order_price(self, uid: int, o: dict) -> float:
        """Цена заявки в USDT: доступ к боту или автоторговля (с тарифами и скидкой за друзей)."""
        if o.get("account_id") == ACCESS_AID:
            return self.access_price(o["days"])
        return await self.plan_price_for(uid, self.plan_months(o["days"]))

    @staticmethod
    def order_title(o: dict) -> str:
        what = "Bot access" if o.get("account_id") == ACCESS_AID else "Auto trading"
        return f"{what} · {o['days']} days · XAUUSD Gold"

    async def pay_invoices(self, o: dict, uid: int) -> dict:
        """Счета в одно касание (CryptoBot, xRocket — какие настроены) к заявке USDT."""
        return await self.xrocket_invoice(await self.cryptobot_invoice(o, uid), uid)

    async def xrocket_invoice(self, o: dict, uid: int) -> dict:
        """Счёт xRocket к заявке USDT (если задан XROCKET_TOKEN). Не создался — заявка остаётся без кнопки."""
        if not config.xrocket_token or o.get("xr_url"):
            return o
        try:
            inv = await xr.XRocketPay(config.xrocket_token, config.xrocket_api_url).create_invoice(
                await self.order_price(uid, o), self.order_title(o),
                f"usdt:{o['id']}", (o["expires_ms"] - int(time.time() * 1000)) // 1000)
            if not inv.get("id") or not inv.get("link"):
                raise xr.XRocketError(f"no id/link in {inv}")
            await self.db.usdt_set_xrocket(o["id"], inv["id"], inv["link"])
        except Exception as e:  # noqa: BLE001
            log.warning("xrocket invoice for order %s: %s", o["id"], e)
            return o
        return await self.db.usdt_get(o["id"])

    async def cryptobot_invoice(self, o: dict, uid: int) -> dict:
        """Счёт CryptoBot к заявке USDT (если задан CRYPTOBOT_TOKEN). Не создался — заявка остаётся без кнопки."""
        if not config.cryptobot_token or o.get("cb_url"):
            return o
        try:
            inv = await cb.CryptoPay(config.cryptobot_token, config.cryptobot_testnet).create_invoice(
                await self.order_price(uid, o), self.order_title(o),
                f"usdt:{o['id']}", (o["expires_ms"] - int(time.time() * 1000)) // 1000)
            await self.db.usdt_set_cryptobot(o["id"], int(inv["invoice_id"]), inv["bot_invoice_url"])
        except Exception as e:  # noqa: BLE001
            log.warning("cryptobot invoice for order %s: %s", o["id"], e)
            return o
        return await self.db.usdt_get(o["id"])

    async def usdt_new_order(self, chat_id: int, uid: int, lang: str, aid: int | None, months: int = 1) -> None:
        """Заявка на оплату USDT: уникальная сумма на USDT_ORDER_MIN минут (та же заявка, если уже открыта)."""
        if aid is None or aid == ACCESS_AID:   # оплата подключения / доступа — шаг воронки «открыл оплату»
            await self.db.funnel_mark(uid, "pay_open")
        pending = await self.db.usdt_pending()
        if aid == ACCESS_AID:   # доступ ко всему боту: BOT_PRICE_USD за BOT_ACCESS_DAYS дней
            days = config.bot_access_days
            price = self.access_price(days)
        else:
            # срок: months месяцев по тарифу USDT_PLANS (неизвестный — 1 месяц); та же заявка — на тот же счёт и срок
            months = months if months in dict(usdt.parse_plans(config.usdt_plans)) else 1
            days = config.usdt_days * months
            price = await self.plan_price_for(uid, months)
        for o in pending:
            if o["user_id"] == uid and o["account_id"] == aid and o["days"] == days:
                o = await self.pay_invoices(o, uid)
                await self.bot.send_message(chat_id, self.usdt_order_text(lang, o, price), reply_markup=self.usdt_order_kb(
                    lang, o["id"], o.get("cb_url"), o.get("xr_url")))
                return
        busy = await self.db.usdt_busy_amounts(int(time.time() * 1000) - USDT_LATE_MS)   # +6 ч после срока
        amount = usdt.pick_amount(price, busy)
        if amount is None:
            await self.bot.send_message(chat_id, t(lang, "usdt_busy"))
            return
        now_ms = int(time.time() * 1000)
        oid = await self.db.usdt_create(uid, chat_id, aid, amount, days, now_ms,
                                        now_ms + config.usdt_order_min * 60_000)
        o = await self.pay_invoices(await self.db.usdt_get(oid), uid)
        log.info("usdt order %s: user %s, %s USDT, %s days, account %s", oid, uid, usdt.fmt_usdt(amount), days, aid)
        await self.bot.send_message(chat_id, self.usdt_order_text(lang, o, price),
                                    reply_markup=self.usdt_order_kb(lang, oid, o.get("cb_url"), o.get("xr_url")))

    async def usdt_check(self) -> int:
        """Ищет переводы по открытым заявкам; засчитывает найденные. Возвращает, сколько засчитано."""
        if not config.usdt_wallet:
            return 0
        now_ms = int(time.time() * 1000)
        for o in await self.db.usdt_expire(now_ms):   # срок вышел — говорим подписчику
            lang = await self.lang_of(o["user_id"])
            await self._send(o["user_id"], lambda o=o, lang=lang: self.bot.send_message(
                o["chat_id"], t(lang, "usdt_expired", amount=usdt.fmt_usdt(o["amount"]))), always=True)
        # и просроченные: перевод, сделанный в последние минуты, подтверждается уже после срока заявки
        orders = await self.db.usdt_open(now_ms - USDT_LATE_MS)
        if not orders:
            return 0
        done = await self.cryptobot_check(orders) + await self.xrocket_check(orders)
        orders = [o for o in orders if (await self.db.usdt_get(o["id"]) or {}).get("status") != "paid"]
        if not orders:
            return done
        since = min(o["created_ms"] for o in orders) - 120_000
        transfers = await usdt.TronGrid(config.usdt_wallet, config.trongrid_api_key).incoming(since)
        for o, tr in usdt.match(orders, transfers, await self.db.usdt_used_tx(), config.usdt_tolerance):
            if await self.usdt_grant(o, tr.tx_id, tr.ts, tr.amount):
                done += 1
        return done

    async def cryptobot_check(self, orders: list[dict]) -> int:
        """Засчитывает заявки, счёт CryptoBot которых оплачен."""
        withcb = {int(o["cb_invoice"]): o for o in orders if o.get("cb_invoice")}
        if not config.cryptobot_token or not withcb:
            return 0
        try:
            invs = await cb.CryptoPay(config.cryptobot_token, config.cryptobot_testnet).invoices(list(withcb))
        except Exception as e:  # noqa: BLE001
            log.warning("cryptobot check: %s", e)
            return 0
        done = 0
        for iid, inv in cb.paid(invs).items():
            o = withcb.get(iid)
            if o and await self.usdt_grant(o, f"cryptobot:{iid}", cb.paid_ms(inv) or int(time.time() * 1000),
                                           usdt.to_units(float(inv.get("amount") or 0)), via="CryptoBot"):
                done += 1
        return done

    async def xrocket_check(self, orders: list[dict]) -> int:
        """Засчитывает заявки, счёт xRocket которых оплачен."""
        withxr = {str(o["xr_invoice"]): o for o in orders if o.get("xr_invoice") and o.get("status") != "paid"}
        if not config.xrocket_token or not withxr:
            return 0
        try:
            invs = await xr.XRocketPay(config.xrocket_token, config.xrocket_api_url).invoices(list(withxr))
        except Exception as e:  # noqa: BLE001
            log.warning("xrocket check: %s", e)
            return 0
        done = 0
        for iid, inv in xr.paid(invs).items():
            o = withxr.get(iid)
            if o and await self.usdt_grant(o, f"xrocket:{iid}", xr.paid_ms(inv),
                                           usdt.to_units(xr.received(inv)), via="xRocket"):
                done += 1
        return done

    async def usdt_grant(self, o: dict, tx: str, paid_ms: int, received: int | None = None, via: str = "TRC20") -> bool:
        if not await self.db.usdt_mark_paid(o["id"], tx, paid_ms):
            return False
        uid = o["user_id"]
        got = received if received is not None else o["amount"]
        log.info("usdt order %s paid: user %s, %s USDT (order %s), tx %s", o["id"], uid, usdt.fmt_usdt(got),
                 usdt.fmt_usdt(o["amount"]), tx)
        await self.db.add_payment(uid, round(got / 10 ** (usdt.DECIMALS - 2)), "USDT", tx)
        self.spawn(self.ref_friend_paid(uid))
        self.spawn(self.ref_commission(uid, round(got / 10 ** (usdt.DECIMALS - 2)), tx))
        if o["account_id"] == ACCESS_AID:   # оплачен доступ ко всему боту
            await self.grant_access(o["chat_id"], uid, o["days"], pay_text=f"{usdt.fmt_usdt(got)} USDT ({via})", tx=tx)
            return True
        try:
            await self.grant_paid(o["chat_id"], uid, o["account_id"], o["days"],
                                  pay_text=f"{usdt.fmt_usdt(got)} USDT ({via})", usdt_conn=True, tx=tx)
        except TelegramForbiddenError:
            await self.db.set_blocked(uid)
        return True

    async def usdt_by_txid(self, uid: int, txid: str) -> str:
        """Подписчик прислал TxID своего перевода: ищем его среди входящих на кошелёк и засчитываем на его
        заявку (открытую или закрытую за последние сутки). Возвращает ключ текста ответа."""
        now_ms = int(time.time() * 1000)
        orders = [o for o in await self.db.usdt_recent(50) if o["user_id"] == uid
                  and (o["status"] == "pending" or (o["status"] == "expired" and o["expires_ms"] > now_ms - 86_400_000))]
        if txid.lower() in {x.lower() for x in await self.db.usdt_used_tx()}:
            return "usdt_tx_used"
        if not orders:
            return "usdt_tx_noorder"
        await self.usdt_check()   # сначала точные совпадения — каждому его перевод
        if txid.lower() in {x.lower() for x in await self.db.usdt_used_tx()}:
            return "usdt_tx_used"
        orders = [o for o in orders if (await self.db.usdt_get(o["id"]) or {}).get("status") != "paid"]
        if not orders:   # проверка только что нашла его перевод и уже написала об оплате
            return "usdt_found"
        since = min(o["created_ms"] for o in orders) - 120_000
        trs = [tr for tr in await usdt.TronGrid(config.usdt_wallet, config.trongrid_api_key).incoming(since)
               if tr.tx_id.lower() == txid.lower()]
        if not trs:
            return "usdt_tx_notfound"
        tr = trs[0]
        # кошелёк виден всем в блокчейне: чужой перевод на точную сумму чужой заявки по TxID не засчитываем
        others = await self.db.usdt_open(now_ms - USDT_LATE_MS)
        if any(o["user_id"] != uid and o["amount"] == tr.amount for o in others) and \
                not any(o["amount"] == tr.amount for o in orders):
            return "usdt_tx_other"
        for o in sorted(orders, key=lambda o: -o["created_ms"]):
            if usdt.fits_txid(o, tr, config.usdt_tolerance):
                return "usdt_found" if await self.usdt_grant(o, tr.tx_id, tr.ts, tr.amount) else "usdt_tx_used"
        return "usdt_tx_small"

    async def usdt_loop(self) -> None:
        while config.usdt_wallet:
            try:
                await self.usdt_check()
            except Exception as e:  # noqa: BLE001
                log.warning("usdt check: %s", e)
            await asyncio.sleep(max(10, config.usdt_check_sec))

    async def can_connect(self, uid: int) -> bool:
        """Можно ли подключить новый счёт: каждый счёт оплачивается отдельно (админам — бесплатно)."""
        return (self.at_free(uid) or await self.db.credits(uid) > 0
                or await self.db.usdt_conns(uid) > 0     # подключение, оплаченное в USDT
                or await self.db.bonus_days(uid) > 0)   # бесплатные дни за приглашённых друзей

    async def ask_payment(self, chat_id: int, uid: int, lang: str, intent: str) -> None:
        """Счёт на оплату нового счёта; после оплаты продолжим intent: real — обычный счёт, prop — FundedNext."""
        await self.db.set_kv(f"pay_intent:{uid}", intent)
        await self.db.funnel_mark(uid, "pay_open")
        await self.bot.send_message(chat_id, t(lang, "at_pay") + t(lang, "at_pay_each") + "\n\n" + self.price_line(lang))
        await self.send_auto_invoice(chat_id, lang)

    def price_line(self, lang: str) -> str:
        if config.usdt_wallet:
            return t(lang, "usdt_price_onetap" if self.onetap_on() else "at_price_usdt", price=usdt.fmt_usdt(usdt.to_units(self.usdt_price())), days=config.usdt_days)
        days, stars, month_stars = self.at_plan()
        text = t(lang, "at_price", usd=fmt_money(config.autotrade_month_usd), month_stars=fmt_money(month_stars))
        if days < 30:   # в один счёт Telegram месяц не помещается — платят частями
            text += t(lang, "at_price_part", stars=fmt_money(stars), days=days,
                      usd=fmt_money(config.autotrade_month_usd * days / 30))
        return text

    async def show_risks(self, chat_id: int, lang: str, uid: int = 0) -> None:
        # админу можно подключить любой счёт (и демо) — ограничение по типу счёта ему не показываем
        demo = ("" if self.is_admin(uid) else t(lang, "at_demo_note") if config.autotrade_demo_only else
                t(lang, "at_real_note") if config.autotrade_real_only else "")
        await self.bot.send_message(
            chat_id, t(lang, "at_risks", risk=f"{config.autotrade_risk_pct:g}",
                       max_lot=f"{config.autotrade_max_lot:g}", demo=demo),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [_btn(t(lang, "btn_agree"), "at:agree")], [_btn(t(lang, "btn_cancel"), "at:cancel")]]))

    async def send_hello(self, chat_id: int, uid: int, first_name: str | None, lang: str, new: bool) -> None:
        hello = t(lang, "hello", name=html.escape(first_name or t(lang, "trader")))
        if new:
            hello += t(lang, "free_new")
        else:
            hello += await self.sub_status(uid, lang)
        if not self.has_access(uid):   # бот платный, доступа нет — вместо меню экран оплаты
            await self.paywall(chat_id, lang)
            return
        await self.bot.send_message(chat_id, hello, reply_markup=menu(lang, uid))

    # ── оповещения о цене ────────────────────────────────────────────────────
    @staticmethod
    def alert_line(lang: str, a: dict) -> str:
        return t(lang, "alert_item_up" if a["above"] else "alert_item_down", price=f"{a['price']:.2f}")

    async def ask_alert(self, chat_id: int, uid: int, lang: str, state: FSMContext) -> None:
        """Текущая цена, список оповещений с кнопками удаления и просьба написать цену."""
        price = await self.engine.fresh_price()
        if not price:
            await self.bot.send_message(chat_id, t(lang, "alert_no_price"))
            return
        mine = await self.db.price_alerts(uid)
        listing = t(lang, "alert_list", items="\n".join(self.alert_line(lang, a) for a in mine)) if mine else ""
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"🗑 {a['price']:.2f}", callback_data=f"alr:del:{a['id']}")] for a in mine]) if mine else None
        await state.set_state(AlertStates.waiting)
        await self.bot.send_message(chat_id, t(lang, "alert_ask", price=f"{price:.2f}",
                                               example=f"{round(price / 10) * 10 + 20:.0f}", list=listing), reply_markup=kb)

    async def set_alert(self, uid: int, lang: str, text: str | None) -> tuple[bool, str]:
        """Создаёт оповещение из текста подписчика. Возвращает (создано, ответ)."""
        price = await self.engine.fresh_price()
        if not price:
            return False, t(lang, "alert_no_price")
        target = pa.parse_target(text, price)
        if target is None:
            return False, t(lang, "alert_bad", example=f"{round(price / 10) * 10 + 20:.0f}")
        mine = await self.db.price_alerts(uid)
        if len(mine) >= pa.MAX_ALERTS:
            return False, t(lang, "alert_max", n=len(mine))
        above = pa.is_above(target, price)
        await self.db.add_price_alert(uid, target, above)
        return True, t(lang, "alert_set_up" if above else "alert_set_down", price=f"{target:.2f}", now=f"{price:.2f}")

    async def price_alert_tick(self) -> int:
        """Проверяет оповещения по текущей цене, сообщает подписчикам и удаляет сработавшие."""
        alerts = await self.db.price_alerts()
        if not alerts:
            return 0
        price = await self.engine.fresh_price(max_age=10)
        sent = 0
        for a in pa.due(alerts, price):
            if not await self.db.del_price_alert(a["id"]):
                continue
            lang = await self.lang_of(a["user_id"])
            try:
                await self.bot.send_message(a["user_id"], t(lang, "alert_hit", price=f"{a['price']:.2f}", now=f"{price:.2f}"))
                sent += 1
            except TelegramForbiddenError:
                pass
            except Exception:  # noqa: BLE001
                log.exception("price alert %s", a["id"])
        return sent

    async def price_alert_loop(self, every: float = 15) -> None:
        while True:
            await asyncio.sleep(every)
            try:
                await self.price_alert_tick()
            except Exception:  # noqa: BLE001
                log.exception("price alerts")

    async def ask_capital(self, chat_id: int, lang: str, state: FSMContext, onboard: bool = False,
                          new_user: bool = False) -> None:
        await state.set_state(CapitalStates.waiting)
        await state.update_data(onboard=onboard, new_user=new_user)
        await self.bot.send_message(chat_id, t(lang, "ask_capital"), reply_markup=capital_kb(lang))

    async def capital_done(self, chat_id: int, user, state: FSMContext, capital: float) -> None:
        """Сохраняет капитал (0 — пропустил) и продолжает: приветствие для новых или подтверждение."""
        data = await state.get_data()
        await state.clear()
        await self.db.set_capital(user.id, capital)
        lang = await self.lang_of(user.id)
        text = (t(lang, "cap_set", cap=fmt_usd(capital), lot=f"{lot_plan(capital)['lot']:.2f}") if capital
                else t(lang, "cap_skipped"))
        if data.get("onboard"):  # новый пользователь: дальше приветствие с меню и вопрос про автоторговлю
            await self.bot.send_message(chat_id, text)
            await self.send_hello(chat_id, user.id, user.first_name, lang, bool(data.get("new_user")))
            await self.ask_autotrade(chat_id, user.id, lang)
        else:
            await self.bot.send_message(chat_id, text, reply_markup=menu(lang, user.id))

    # ── автоторговля ─────────────────────────────────────────────────────────
    async def market_account(self) -> dict | None:
        """Счёт админа, с которого берём свечи и цену (кэш на минуту)."""
        import time
        at, src = self._market_src
        if time.monotonic() - at < 60:
            return src
        accs = [a for a in await self.db.trade_accounts() if a["user_id"] in config.admin_ids]
        # счёт админа только для цен (инвесторский пароль) или реальный надёжнее демо: не истекает; иначе — первый
        real = [a for a in accs if a.get("read_only") or (not a.get("demo", 1) and not a.get("prop_plan"))]
        src = (real or accs or [None])[0]
        self._market_src = (time.monotonic(), src)
        return src

    def spawn(self, coro) -> None:
        """Автоторговля в фоне, чтобы не задерживать рассылку сигналов."""
        if not self.autotrader:
            coro.close()
            return
        tasks = self.__dict__.setdefault("_tasks", set())
        task = asyncio.create_task(coro)
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    async def autotrade_open(self, s: NewSignal) -> None:
        if not self.autotrader:
            return
        sl_d, tp_d = sl_tp_dist(s.entry, s.sl, s.tp, s.sl_pips, s.tp_pips)
        try:
            results = await self.autotrader.open_signal(s.id, s.direction, sl_d, tp_d,
                                                        strong=getattr(s, "strong", False),
                                                        prop_only=getattr(s, "prop_only", False),
                                                        size=getattr(s, "size", 1.0),
                                                        skip_prop=getattr(s, "prop_skip", False),
                                                        key=getattr(s, "key", ""))
        except Exception:  # noqa: BLE001
            log.exception("autotrade open #%s", s.id)
            return
        langs = await self.db.user_langs()
        multi = await self.multi_users()
        side = "🟢 BUY" if s.direction == 1 else "🔴 SELL"
        for r in results:
            lang = norm(langs.get(r.uid))
            if r.ok:
                text = t(lang, "at_opened", id=s.id, side=side, symbol=html.escape(r.symbol), lot=f"{r.volume:.2f}",
                         price=f"{r.price:.2f}", sl=f"{r.sl:.2f}", tp=f"{r.tp:.2f}")
            elif r.error in ("DUPLICATE", "EMPTY", "SENT"):   # пустой счёт — без сообщений, пополнят — сделки пойдут
                continue
            else:
                text = t(lang, "at_open_fail", id=s.id, error=trade_error_text(lang, r.error))
            if r.uid in multi:
                text = t(lang, "at_acc_prefix", login=html.escape(r.login)) + text
            await self._send(r.uid, lambda u=r.uid, x=text: self.bot.send_message(u, x))
        await self.boost_notify()
        log.info("autotrade #%s: %s opened, %s failed", s.id, sum(r.ok for r in results),
                 sum(not r.ok for r in results))
        failed = [r for r in results if not r.ok and r.error not in ("DUPLICATE", "SENT", "EMPTY", "NO_MONEY", "SPREAD", "DAY_LOSS", "DAY_SIDE",
                                                                     "PROP_SIDE", "BOOST_MAX")]
        if failed:   # админу — на каких счетах сделка не открылась и почему
            lines = [f"• {html.escape(r.login or str(r.uid))} (id {r.uid}): {html.escape(r.error)}" for r in failed[:20]]
            await self.notify_admins(f"⚠️ <b>Сигнал #{s.id}: сделка не открылась на {len(failed)} счетах</b>\n"
                                     + "\n".join(lines))

    async def boost_notify(self) -> None:
        """«Разгон» выключился сам (цель достигнута или сработала защита) — сообщаем подписчику."""
        if not self.autotrader:
            return
        events, self.autotrader.boost_events[:] = list(self.autotrader.boost_events), []
        langs = await self.db.user_langs()
        for e in events:
            lang = norm(langs.get(e["uid"]))
            cur = html.escape(e.get("currency") or "")
            text = t(lang, f"at_boost_{e['kind']}", login=html.escape(e["login"]),
                     start=f"{e['start']:,.2f}".replace(",", " "), balance=f"{e['balance']:,.2f}".replace(",", " "),
                     cur=cur, x=f"{e['balance'] / e['start']:.1f}" if e["start"] else "—")
            await self._send(e["uid"], lambda u=e["uid"], x=text: self.bot.send_message(u, x))

    async def boost_toggle(self, chat_id: int, lang: str, acc: dict) -> None:
        """Кнопка «🚀 Разгон»: включает режим от текущего баланса или выключает его."""
        at = self.autotrader
        login = html.escape(acc["login"])
        if at.boosting(acc):
            await self.db.set_boost(acc["id"], None)
            await self.bot.send_message(chat_id, t(lang, "at_boost_off", login=login,
                                                   risk=f"{at.account_risk({**acc, 'boost_start': None}):g}"))
            return
        st = await at.status(acc["id"]) or {}
        bal = st.get("balance")
        if bal is None or float(bal) <= 0:
            await self.bot.send_message(chat_id, t(lang, "at_boost_nobal", login=login))
            return
        bal = float(bal)
        goal = await at.boost_on(acc, bal)
        cur = st.get("currency") or ""
        f = lambda x: f"{x:,.2f}".replace(",", " ")  # noqa: E731
        text = t(lang, "at_boost_on", login=login, risk=f"{config.boost_risk_pct:g}", n=config.boost_max_open,
                 start=f(bal), goal=f(goal), stop=f(bal * (1 - config.boost_stop_pct / 100)), cur=html.escape(cur),
                 x=f"{config.boost_goal_x:g}", pct=f"{config.boost_stop_pct:g}")
        usd = bal / 100 if cur in CENT_CURRENCIES else bal
        min_risk = BOOST_TYPICAL_STOP / usd * 100 if usd > 0 else 100   # 0.01 лота при обычном стопе ≈ $9
        if cur not in CENT_CURRENCIES and min_risk > config.boost_risk_pct * 2:
            text += t(lang, "at_boost_small", risk=f"{min_risk:.0f}")
        await self.bot.send_message(chat_id, text)

    async def multi_users(self) -> set[int]:
        """Подписчики с несколькими счетами — в их сообщениях указываем номер счёта."""
        counts: dict[int, int] = {}
        for a in await self.db.trade_accounts():
            counts[a["user_id"]] = counts.get(a["user_id"], 0) + 1
        return {u for u, n in counts.items() if n > 1}

    async def autotrade_close(self, sid: int, uids: set[int] | None = None, skip_prop: bool = False,
                              only_prop: bool = False) -> None:
        if not self.autotrader:
            return
        try:
            results = await self.autotrader.close_signal(sid, uids, skip_prop=skip_prop, only_prop=only_prop)
        except Exception:  # noqa: BLE001
            log.exception("autotrade close #%s", sid)
            return
        langs = await self.db.user_langs()
        multi = await self.multi_users()
        for r in results:
            if not r.ok:
                log.warning("autotrade close #%s for %s: %s", sid, r.uid, r.error)
                continue
            lang = norm(langs.get(r.uid))
            profit = ""
            if r.profit is not None:
                sign = "+" if r.profit >= 0 else "−"
                profit = t(lang, "at_closed_profit", pnl=f"{sign}{abs(r.profit):,.2f}".replace(",", " "),
                           currency=html.escape(r.currency))
            text = t(lang, "at_closed", id=sid, profit=profit)
            if r.uid in multi:
                text = t(lang, "at_acc_prefix", login=html.escape(r.login)) + text
            await self._send(r.uid, lambda u=r.uid, x=text: self.bot.send_message(u, x))

    async def ask_autotrade(self, chat_id: int, uid: int, lang: str) -> None:
        """Один раз спрашиваем подписчика, подключить ли бота к его счёту."""
        if not self.autotrader or not self.has_access(uid):
            return
        u = await self.db.get_user(uid)
        if not u or u.get("autotrade_asked") or await self.db.get_trade_account(uid):
            return
        await self.db.set_autotrade_asked(uid)
        text = t(lang, "at_ask") + ("" if await self.can_connect(uid) else "\n\n" + self.price_line(lang))
        await self.bot.send_message(chat_id, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [_btn(t(lang, "btn_yes_connect"), "at:yes"), _btn(t(lang, "btn_no_thanks"), "at:no")],
            [_btn(t(lang, "btn_prop"), "at:prop")]]))

    async def autotrade_menu(self, chat_id: int, uid: int, lang: str) -> None:
        if not self.autotrader:
            await self.bot.send_message(chat_id, t(lang, "at_unavailable"))
            return
        accs = [a for a in await self.autotrader.statuses(uid) if a]
        connect_rows = [[_btn(t(lang, "btn_connect"), "at:yes")], [_btn(t(lang, "btn_prop"), "at:prop")]]
        if not accs:
            price = "" if self.at_free(uid) else "\n\n" + self.price_line(lang) + t(lang, "at_pay_each")
            await self.bot.send_message(chat_id, t(lang, "at_none") + price,
                                        reply_markup=InlineKeyboardMarkup(inline_keyboard=connect_rows))
            return
        off = await self.db.get_kv("autotrade_off") == "1"
        results = await self.db.auto_results(uid=uid)   # закрытые у брокера сделки подписчика
        blocks, rows = [], []
        for acc in accs:
            state = t(lang, "at_global_off") if off else t(lang, "at_on" if acc["enabled"] else "at_paused")
            bal = acc.get("balance")
            balance = f"{bal:,.2f} {acc.get('currency') or ''}".replace(",", " ") if bal is not None else "—"
            block = t(lang, "at_acc", broker=html.escape(acc.get("broker") or "—"), login=acc["login"],
                      server=html.escape(acc["server"]),
                      kind=t(lang, "at_kind_demo" if acc["demo"] else "at_kind_real"), balance=balance, state=state)
            if acc.get("prop_plan") in pr.PLANS:
                block += self.prop_status(acc, lang)
            else:
                block += t(lang, "at_acc_risk", risk=f"{self.autotrader.account_risk(acc):g}",
                           max_lot=f"{config.autotrade_max_lot:g}")
                if self.autotrader.boosting(acc):
                    block += t(lang, "at_boost_line", start=f"{float(acc['boost_start']):,.2f}".replace(",", " "),
                               goal=f"{float(acc.get('boost_goal') or 0):,.2f}".replace(",", " "),
                               cur=html.escape(acc.get("currency") or ""))
            block += real_result_line(lang, [r for r in results if r["account_id"] == acc["id"]])
            blocks.append(block + self.paid_line(uid, acc, lang))
            login, aid = acc["login"], acc["id"]
            row = [_btn(t(lang, "btn_pause_acc", login=login), f"at:pause:{aid}") if acc["enabled"]
                   else _btn(t(lang, "btn_resume_acc", login=login), f"at:resume:{aid}")]
            if not self.at_free(uid):
                row.append(_btn(t(lang, "btn_extend_acc", login=login), f"at:pay:{aid}"))
            rows.append(row)
            if acc.get("prop_plan") not in pr.PLANS and config.autotrade_risk_choices:
                rows.append([_btn(t(lang, "btn_risk_acc", login=login,
                                    risk=f"{self.autotrader.account_risk(acc):g}"), f"at:risk:{aid}")])
            if acc.get("prop_plan") not in pr.PLANS and config.boost_risk_pct > 0:
                on = self.autotrader.boosting(acc)
                rows.append([_btn(t(lang, "at_boost_btn_on" if on else "at_boost_btn_off", login=login),
                                  f"at:boost:{aid}")])
            rows.append([_btn(t(lang, "btn_disc_acc", login=login), f"at:disc:{aid}")])
        text = t(lang, "at_header", n=len(accs)) + "\n\n" + "\n\n".join(blocks)
        if not self.at_free(uid):
            text += "\n\n" + self.price_line(lang) + t(lang, "at_pay_each")
        more = [[_btn(t(lang, "btn_connect_more"), "at:yes")], [_btn(t(lang, "btn_prop"), "at:prop")]]
        await self.bot.send_message(chat_id, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows + more))

    def risk_name(self, lang: str, pct: float) -> str:
        """Подпись уровня риска: первый из AUTOTRADE_RISK_CHOICES — спокойный, последний — смелый."""
        ch = sorted(config.autotrade_risk_choices)
        if len(ch) >= 2 and pct <= ch[0]:
            return t(lang, "risk_low")
        if len(ch) >= 2 and pct >= ch[-1]:
            return t(lang, "risk_high")
        return t(lang, "risk_mid")

    async def risk_menu(self, chat_id: int, lang: str, acc: dict) -> None:
        """Выбор риска на сделку для обычного счёта: кнопки AUTOTRADE_RISK_CHOICES."""
        cur = self.autotrader.account_risk(acc)
        cap = 10000
        examples = "\n".join(t(lang, "at_risk_line", name=self.risk_name(lang, p), risk=f"{p:g}",
                                usd=f"{cap * p / 100:,.0f}".replace(",", " "))
                             for p in sorted(config.autotrade_risk_choices))
        text = t(lang, "at_risk_ask", login=html.escape(acc["login"]), risk=f"{cur:g}", examples=examples)
        kb = [[_btn(("✅ " if abs(p - cur) < 1e-9 else "") + f"{self.risk_name(lang, p)} {p:g}%",
                    f"at:setrisk:{acc['id']}:{p:g}")] for p in sorted(config.autotrade_risk_choices)]
        kb.append([_btn(t(lang, "btn_back"), "at:menu")])
        await self.bot.send_message(chat_id, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

    def paid_line(self, uid: int, acc: dict, lang: str) -> str:
        """Строка «Оплачено до …» для счёта в меню автоторговли."""
        if config.autotrade_admin_free and self.is_admin(uid):
            return t(lang, "at_until_admin")
        until = self.db.paid_until(acc)
        return t(lang, "at_until", until=self.fmt_dt(until)) if until and until > now() else ""

    # ── проп-счета FundedNext ──────────────────────────────────────────────
    @staticmethod
    def stage_name(lang: str, stage: str | None) -> str:
        return t(lang, f"prop_stage_{stage}") if stage in ("phase1", "phase2", "funded") else "—"

    def prop_status(self, acc: dict, lang: str) -> str:
        """Строки о лимитах FundedNext в меню автоторговли (пусто для обычного счёта)."""
        if acc.get("prop_plan") not in pr.PLANS:
            return ""
        plan = pr.PLANS[acc["prop_plan"]]
        size = float(acc["prop_size"])
        equity = acc.get("equity")
        lim = pr.limits(acc, float(equity if equity is not None else size), config.prop_risk_cap)
        goal = pr.target_balance(acc)
        halt = acc.get("prop_halt") or ""
        return t(lang, "prop_status", plan=plan.name, stage=self.stage_name(lang, acc.get("prop_stage")),
                 size=f"{size:,.0f}".replace(",", " "), day_loss=usd(lim.day_loss),
                 day_limit=usd(lim.day_limit), day_left=usd(max(0.0, lim.day_limit - lim.day_loss)),
                 floor=usd(lim.total_floor), days=f"{int(acc.get('prop_days') or 0)}/{plan.min_days}"
                 if plan.min_days and goal else str(int(acc.get("prop_days") or 0)),
                 target=t(lang, "prop_status_target", goal=usd(goal)) if goal else "",
                 halt=t(lang, f"prop_status_halt_{halt}") if halt in ("daily", "total", "loss") else "") \
            + self.prop_forecast(acc, lang)

    def prop_forecast(self, acc: dict, lang: str) -> str:
        """Полоска «сколько цели этапа набрано» и сколько дней обычно занимает этап (по симуляции на истории)."""
        bal = acc.get("balance")
        goal = pr.target_balance(acc)
        if goal is None or bal is None:
            return ""
        frac = pr.progress(acc, float(bal)) or 0.0
        size = float(acc["prop_size"])
        text = t(lang, "prop_progress", bar=pr.progress_bar(max(frac, 0.0)), done=f"{max(frac, 0.0) * 100:.0f}",
                 profit=f"{(float(bal) / size - 1) * 100:+.2f}",
                 target=f"{pr.PLANS[acc['prop_plan']].targets.get(acc.get('prop_stage'), 0):g}",
                 left=usd(max(0.0, goal - float(bal))))
        days = pr.TYPICAL_DAYS.get((acc["prop_plan"], acc.get("prop_stage")))
        if days:
            text += t(lang, "prop_typical", days=days)
        return text

    async def prop_intro(self, chat_id: int, lang: str) -> None:
        discount = (t(lang, "prop_discount", code=html.escape(config.fundednext_code),
                      pct=html.escape(config.fundednext_discount)) if config.fundednext_code else "")
        rows = []
        if config.fundednext_url:
            rows.append([InlineKeyboardButton(text=t(lang, "btn_prop_register"), url=config.fundednext_url)])
        rows += [[_btn(t(lang, "btn_prop_have"), "at:pplan")], [_btn(t(lang, "btn_cancel"), "at:cancel")]]
        await self.bot.send_message(chat_id, t(lang, "prop_intro", discount=discount),
                                    reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
                                    disable_web_page_preview=True)

    async def prop_plan_ask(self, chat_id: int, lang: str) -> None:
        await self.bot.send_message(chat_id, t(lang, "prop_plan_ask"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            *[[_btn(p.name, f"at:pp:{k}")] for k, p in pr.PLANS.items()],
            [_btn(t(lang, "btn_cancel"), "at:cancel")]]))

    async def prop_ask_size(self, message, lang: str, plan_key: str) -> None:
        sizes = pr.PLANS[plan_key].sizes
        btns = [_btn(f"${x // 1000}K", f"at:pz:{x}") for x in sizes]
        await message.answer(t(lang, "prop_size_ask"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            btns[i:i + 3] for i in range(0, len(btns), 3)] + [[_btn(t(lang, "btn_cancel"), "at:cancel")]]))

    async def prop_rules(self, chat_id: int, lang: str, plan_key: str, stage: str, size: float) -> None:
        plan = pr.PLANS[plan_key]
        cap = config.prop_risk_cap
        k = pr.INSTANT_RISK_MULT if plan.trailing else 1.0   # Instant: риск меньше (pr.account_risk)
        risk = round(min(config.prop_risk_pct * k, config.prop_max_trade_pct), 3)
        strong = round(min(config.prop_strong_risk_pct * k, config.prop_max_trade_pct), 3)
        n = lambda x: f"{x:,.0f}".replace(",", " ")  # noqa: E731
        acc = {"prop_plan": plan_key, "prop_size": size, "prop_day_balance": size, "prop_peak": size}
        lim = pr.limits(acc, size, cap)
        if plan.trailing:
            total = t(lang, "prop_total_trailing", pct=f"{plan.total_pct:g}")
        else:
            total = t(lang, "prop_total_static", pct=f"{plan.total_pct:g}", floor=n(size * (1 - plan.total_pct / 100)))
        pct = plan.targets.get(stage)
        target = (t(lang, "prop_target", pct=f"{pct:g}", goal=n(size * (1 + pct / 100))) if pct
                  else t(lang, "prop_target_none"))
        text = t(lang, "prop_rules", plan=plan.name, stage=self.stage_name(lang, stage), size=n(size),
                 daily=f"{plan.daily_pct:g}%" if plan.daily_pct else t(lang, "prop_none"), total=total,
                 target=target, days=str(plan.min_days) if pct and plan.min_days else t(lang, "prop_none"),
                 risk=f"{risk:g}", risk_usd=n(size * risk / 100),
                 strong=f"{strong:g}", strong_usd=n(size * strong / 100), max_trade=f"{config.prop_max_trade_pct:g}",
                 max_trade_usd=n(size * config.prop_max_trade_pct / 100),
                 max_open=f"{pr.MAX_OPEN_PCT:g}", max_open_usd=n(size * pr.MAX_OPEN_PCT / 100),
                 two=f"{2 * risk:g}", two_usd=n(size * 2 * risk / 100),
                 day_cap=f"{lim.day_limit / size * 100:g}", day_cap_usd=n(lim.day_limit),
                 guard_usd=n(size * config.prop_guard_pct / 100),
                 reset=f"{pr.reset_time(config.display_tz, now(), config.prop_day_tz)} ({config.display_tz})")
        if config.prop_day_losses > 0:
            text += "\n\n" + t(lang, "prop_rules_loss", n=config.prop_day_losses)
        dd = pr.dd_pct_for(plan_key, config.prop_dd_pct)
        if plan.trailing and dd > 0 and pr.INSTANT_DD_ROOM > 0:
            text += "\n" + t(lang, "prop_rules_dd_trail", room=f"{pr.INSTANT_DD_ROOM:g}",
                              room_usd=n(size * pr.INSTANT_DD_ROOM / 100), risk=f"{risk:g}",
                              low=f"{round(risk * config.prop_dd_mult, 3):g}")
        elif dd > 0:
            low = min(config.prop_risk_pct, config.prop_max_trade_pct) * config.prop_dd_mult
            text += "\n" + t(lang, "prop_rules_dd", dd=f"{dd:g}", dd_usd=n(size * dd / 100),
                              risk=f"{risk:g}", low=f"{low:g}")
        await self.bot.send_message(chat_id, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [_btn(t(lang, "btn_agree"), "at:pagree")], [_btn(t(lang, "btn_cancel"), "at:cancel")]]))

    async def prop_events(self, events: list[dict]) -> None:
        multi = await self.multi_users() if events else set()
        for e in events:
            uid = e["uid"]
            lang = await self.lang_of(uid)
            markup = None
            if e["kind"] == "new_day":
                text = t(lang, "prop_new_day")
            elif e["kind"] == "loss_stop":
                text = t(lang, "prop_loss_stop")
            elif e["kind"] == "halt":
                text = t(lang, "prop_halt_daily" if e["limit"] == "daily" else "prop_halt_total",
                         equity=usd(e["equity"]), floor=usd(e["floor"]), closed=e["closed"])
            elif e["kind"] == "milestone":
                a = e["acc"]
                size = float(a["prop_size"])
                goal = pr.target_balance(a) or size
                text = t(lang, "prop_milestone", pct=e["pct"], bar=pr.progress_bar(min(e["frac"], 1.0)),
                         profit=f"{(e['balance'] / size - 1) * 100:+.2f}",
                         target=f"{pr.PLANS[a['prop_plan']].targets.get(a.get('prop_stage'), 0):g}",
                         left=usd(max(0.0, goal - e["balance"])))
            elif e["kind"] == "passed":
                a = e["acc"]
                size = float(a["prop_size"])
                bal = float(a["balance"])
                nxt = self.stage_name(lang, e.get("next"))
                text = t(lang, "prop_passed", stage=self.stage_name(lang, a.get("prop_stage")),
                         plan=pr.PLANS[a["prop_plan"]].name, size=f"{size:,.0f}".replace(",", " "),
                         balance=usd(bal), profit=f"{(bal / size - 1) * 100:.2f}",
                         target=f"{pr.PLANS[a['prop_plan']].targets.get(a.get('prop_stage'), 0):g}",
                         days=int(a.get("prop_days") or 0),
                         worst=f"{float(a.get('prop_worst_day') or 0) / size * 100:.2f}",
                         dd=f"{max(0.0, size - float(a.get('prop_min_equity') or size)) / size * 100:.2f}",
                         next=nxt)
                if e.get("next"):
                    markup = InlineKeyboardMarkup(inline_keyboard=[[_btn(t(lang, "btn_prop_next", next=nxt),
                                                                         "at:pnext")]])
                log.info("prop: user %s passed %s %s", uid, a["prop_plan"], a.get("prop_stage"))
            else:
                continue
            if uid in multi or e.get("kind") == "passed":
                text = t(lang, "at_acc_prefix", login=html.escape(e.get("login") or "")) + text
            await self._send(uid, lambda u=uid, x=text, mk=markup: self.bot.send_message(u, x, reply_markup=mk))

    async def has_prop(self) -> bool:
        """Есть ли включённые проп-счета или подписчики проп-сигналов (для сигналов только для проп-счетов)."""
        if await self.ps_active_subs():
            return True
        if not self.autotrader:
            return False
        accs = await self.db.trade_accounts(enabled_only=True, exempt=self.free_ids())
        return any(a.get("prop_plan") in pr.PLANS and not a.get("prop_halt") for a in accs)

    # ── сигналы для проп-фирм (ручная торговля, goldbot/prop_signals.py) ─────
    def ps_cfg(self) -> dict:
        return {"risk_pct": config.prop_risk_pct, "cap": config.prop_risk_cap,
                "max_trade": config.prop_max_trade_pct, "dd_pct": config.prop_dd_pct, "dd_mult": config.prop_dd_mult}

    async def ps_active_subs(self) -> list[dict]:
        """Подписчики проп-сигналов с включённым потоком (кто не заблокировал бота)."""
        subs = await self.db.prop_subs()
        if not subs:
            return []
        active = {u for u in await self.db.active_user_ids() if self.has_access(u)}
        return [x for x in subs if x["user_id"] in active]

    async def ps_only_uids(self) -> set[int]:
        """Кто отключил обычные сигналы и получает только проп-сигналы."""
        return {x["user_id"] for x in await self.db.prop_subs() if x.get("only_prop")}

    async def ps_day_stopped(self) -> bool:
        return await self.db.get_kv("ps_day_stop") == pr.day_key(now(), config.prop_day_tz)

    def ps_reset(self) -> str:
        return pr.reset_time(config.display_tz, now(), config.prop_day_tz)

    async def ps_status(self, sub: dict, lang: str) -> str:
        """Напоминание проп-подписчику: баланс, до цели, до дневного и общего лимита, риск на следующую сделку."""
        st = ps.state(sub, **self.ps_cfg())
        if st["goal"] is None:
            goal = t(lang, "ps_rem_funded")
        elif st["passed"]:
            goal = t(lang, "ps_rem_passed", days=st["days"], min_days=st["min_days"])
        else:
            frac = max(st["progress"] or 0.0, 0.0)
            goal = t(lang, "ps_rem_goal", left=ps.usd(st["to_goal"]), bar=pr.progress_bar(frac),
                     done=f"{frac * 100:.0f}", days=st["days"], min_days=st["min_days"])
        return t(lang, "ps_rem", plan=st["plan"].name, stage=self.stage_name(lang, sub.get("stage")),
                 size=fmt_money(st["size"]), balance=ps.usd(st["balance"]),
                 profit=f"{(st['balance'] / st['size'] - 1) * 100:+.2f}", goal=goal,
                 day_left=ps.usd(st["day_left"]), day_floor=ps.usd(st["day_floor"]),
                 total_left=ps.usd(st["total_left"]), floor=ps.usd(st["total_floor"]),
                 risk=f"{st['risk_pct']:g}", risk_usd=ps.usd(st["risk_usd"]),
                 low=t(lang, "ps_rem_low") if st["low_risk"] else "",
                 stop=t(lang, "ps_rem_stop", reset=self.ps_reset()) if await self.ps_day_stopped() else "")

    async def ps_roll(self, sub: dict) -> dict:
        """Новый торговый день фирмы — запоминаем баланс на начало дня."""
        upd = ps.roll_day(sub, now(), config.prop_day_tz)
        if upd:
            await self.db.update_prop_sub(sub["user_id"], **upd)
            sub = {**sub, **upd}
        return sub

    def ps_menu_kb(self, lang: str, sub: dict) -> InlineKeyboardMarkup:
        only = (_btn(t(lang, "btn_ps_only_off"), "ps:o0") if sub.get("only_prop")
                else _btn(t(lang, "btn_ps_only_on"), "ps:o1"))
        return InlineKeyboardMarkup(inline_keyboard=[
            [_btn(t(lang, "btn_ps_balance"), "ps:bal")], [_btn(t(lang, "btn_ps_edit"), "ps:start")],
            [only], [_btn(t(lang, "btn_ps_off"), "ps:off")]])

    async def propsig_menu(self, chat_id: int, uid: int, lang: str, head: str = "") -> None:
        """Кнопка «Сигналы для проп-фирм»: анкета заполнена — состояние счёта, иначе — что это и анкета."""
        sub = await self.db.get_prop_sub(uid)
        if not sub or not sub.get("enabled"):
            await self.bot.send_message(chat_id, head + t(lang, "ps_intro"), reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[_btn(t(lang, "btn_ps_start"), "ps:start")]]))
            return
        sub = await self.ps_roll(sub)
        text = (head + await self.ps_status(sub, lang) + "\n\n"
                + t(lang, "ps_mode_only" if sub.get("only_prop") else "ps_mode_both"))
        await self.bot.send_message(chat_id, text, reply_markup=self.ps_menu_kb(lang, sub))

    async def broadcast_prop_signal(self, s: NewSignal) -> int:
        """Каждому подписчику проп-сигналов — свой сигнал: лот по его счёту и правилам проп-режима, тейк проп-счёта.
        После первого стопа проп-сигнала за день (по времени FundedNext) — до полуночи проп-сигналов нет."""
        subs = await self.ps_active_subs()
        if not subs:
            return 0
        if getattr(s, "prop_skip", False):
            log.info("prop signal #%s skipped: strong US news soon", s.id)
            return 0
        if await self.ps_day_stopped():
            log.info("prop signal #%s skipped: prop day stopped after a stop loss", s.id)
            return 0
        if abs(s.entry - s.sl) <= 0:
            return 0
        psl, tp = ps.prop_levels(s.entry, s.sl, s.tp, s.direction, config.partial_r, config.prop_tp_r,
                                 config.prop_sl_mult)
        sl_dist = abs(s.entry - psl)
        sl_pips, tp_pips = sl_dist / PIP, abs(tp - s.entry) / PIP
        langs = await self.db.user_langs()
        side = "🟢 BUY" if s.direction == 1 else "🔴 SELL"
        reset = self.ps_reset()
        images: dict[float, bytes] = {}
        file_ids: dict[int, str] = {}   # картинка → file_id в Telegram (загружаем один раз)
        sent = 0
        for sub in subs:
            uid = sub["user_id"]
            lang = norm(langs.get(uid))
            sub = await self.ps_roll(sub)
            trades = [x for x in await self.db.open_prop_trades(uid) if not x.get("declined")]
            against = ps.opposite_trade(trades, s.direction)
            if against:   # встречная проп-сделка ещё открыта (обычный сигнал мог уйти в безубыток) — не даём
                await self._send(uid, lambda u=uid, x=t(lang, "ps_skipped_opposite", id=s.id, side=side,
                                                         open_id=against["signal_id"]): self.bot.send_message(u, x))
                continue
            w = config.prop_strategy_risk.get(getattr(s, "key", ""), 1.0)   # вес риска стратегии
            plan = ps.plan_trade(sub, trades, sl_dist, risk_pct=config.prop_risk_pct * w,
                                 strong_pct=config.prop_strong_risk_pct * w, strong=s.strong,
                                 guard_pct=config.prop_guard_pct, cap=config.prop_risk_cap,
                                 max_trade=config.prop_max_trade_pct, dd_pct=config.prop_dd_pct,
                                 dd_mult=config.prop_dd_mult)
            lot = plan["lot"]
            if lot <= 0:
                await self._send(uid, lambda u=uid, x=t(lang, "ps_skipped_limit", id=s.id): self.bot.send_message(u, x))
                continue
            loss, profit = money(lot, sl_pips), money(lot, tp_pips)
            if lot not in images:
                images[lot] = s.image
                if s.render is not None:
                    try:
                        images[lot] = await asyncio.to_thread(
                            s.render, sl=psl, tp=tp, tp1=None, lot=f"LOT {lot:.2f}", sl_note=f"−${fmt_usd(loss)}",
                            tp_note=f"+${fmt_usd(profit)}")
                    except Exception:  # noqa: BLE001
                        log.exception("prop chart")
            note = (t(lang, "ps_note_goal") if plan["reason"] == "goal" else
                    t(lang, "ps_note_low") if ps.state(sub, **self.ps_cfg())["low_risk"] else "")
            caption = t(lang, "ps_signal", id=s.id, side=side, entry=f"{s.entry:.2f}", sl=f"{psl:.2f}",
                        tp=f"{tp:.2f}", sl_pips=f"{sl_pips:.0f}", tp_pips=f"{tp_pips:.0f}", lot=f"{lot:.2f}",
                        size=fmt_money(float(sub["size"])), risk_usd=f"${fmt_usd(loss)}",
                        risk_pct=f"{loss / float(sub['size']) * 100:.2f}".rstrip("0").rstrip("."),
                        profit_usd=f"${fmt_usd(profit)}", note=note, reset=reset) + late_hint(lang, s.direction, s.entry)
            box: dict = {}

            async def send_card(u=uid, img=images[lot], caption=caption, lang=lang, box=box):
                box["m"] = await self.send_photo_cached(
                    file_ids, u, img, f"prop_{s.id}.png", caption=caption,
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                        _btn(t(lang, "btn_accept"), f"psig:acc:{s.id}"),
                        _btn(t(lang, "btn_decline"), f"psig:dec:{s.id}")]]))
            if await self._send(uid, send_card):
                await self.db.add_prop_trade(s.id, uid, s.direction, s.entry, psl, tp, lot,
                                             getattr(box.get("m"), "message_id", None))
                sent += 1
            await asyncio.sleep(0.04)
        log.info("prop signal #%s sent to %s users", s.id, sent)
        return sent

    async def prop_check(self, price: float, bars=None) -> None:
        """Каждая проверка цены: проп-сделки, которые дошли до своего стопа или тейка, закрываем.
        bars — свежие свечи: стоп и тейк ловим и по тени между опросами цены (как обычные сигналы и бэктест;
        раньше тейк проп-сделки на тени терялся, а стоп ловился через стоп обычного сигнала)."""
        for tr in await self.db.open_prop_trades():
            rng = SignalEngine._range_since(tr, bars) if bars is not None else None
            status = ps.hit_range(tr, price, *(rng or (price, price)))
            if status:
                await self.close_prop_trade(tr, status, price)

    async def prop_signal_closed(self, s: dict, status: str, price: float) -> None:
        """Обычный сигнал закрылся: по стопу — проп-сделка тоже по стопу (стоп общий); по тейку — тейк проп-сделки
        ближе, значит он уже был; перед новостью — по рынку. Безубыток и разворот проп-сделку не закрывают."""
        mapped = {"sl": "sl" if config.prop_sl_mult <= 1 else None, "tp": "tp", "news": "news"}.get(status)
        if not mapped:
            return
        try:
            for tr in await self.db.open_prop_trades(sid=s["id"]):
                await self.close_prop_trade(tr, mapped, price)
        except Exception:  # noqa: BLE001
            log.exception("prop close #%s", s["id"])

    async def close_prop_trade(self, tr: dict, status: str, price: float) -> None:
        """Итог проп-сделки: новый баланс подписчика и напоминание; стоп — проп-сигналов до полуночи FundedNext нет."""
        sid, uid = tr["signal_id"], tr["user_id"]
        pnl = money(tr["lot"], ps.trade_pips(tr, status, price))
        if not await self.db.close_prop_trade(sid, uid, status, None if tr.get("declined") else pnl):
            return
        if status == "sl" and not await self.ps_day_stopped():
            # стоп дня; с PROP_DAY_NEG_ONLY — только если день проп-потока после этого стопа в минусе
            if not config.prop_day_neg_only or await self.db.prop_day_r(
                    pr.day_start(now(), config.prop_day_tz), config.prop_strategy_risk) < 0:
                await self.db.set_kv("ps_day_stop", pr.day_key(now(), config.prop_day_tz))
                log.info("prop signals: day stopped after SL of #%s", sid)
        sub = await self.db.get_prop_sub(uid)
        if tr.get("declined") or not sub or not sub.get("enabled"):
            return
        lang = await self.lang_of(uid)
        before = ps.state(sub, **self.ps_cfg())
        upd = ps.apply_result(sub, pnl, now(), config.prop_day_tz)
        sub = {**sub, **upd}
        st = ps.state(sub, **self.ps_cfg())
        markup = None
        extra = ""
        if status == "sl" and await self.ps_day_stopped():
            extra += t(lang, "ps_day_stop", reset=self.ps_reset())
        if st["passed"] and st["days"] >= st["min_days"] and not (before["passed"] and before["days"] >= before["min_days"]):
            extra += t(lang, "ps_passed")
            nxt = pr.next_stage(ps.acc_view(sub))
            if nxt:
                markup = InlineKeyboardMarkup(inline_keyboard=[[_btn(
                    t(lang, "btn_ps_next", next=self.stage_name(lang, nxt)), "ps:next")]])
        elif st["passed"] and not before["passed"]:
            extra += t(lang, "ps_passed_days", days=st["days"], min_days=st["min_days"])
        if st["failed"]:
            upd["enabled"] = 0
            extra += t(lang, "ps_failed")
        await self.db.update_prop_sub(uid, **upd)
        side = "BUY" if tr["direction"] == 1 else "SELL"
        exit_ = {"sl": tr["sl"], "tp": tr["tp"]}.get(status, price)
        text = (t(lang, f"ps_close_{status}", id=sid, side=side, exit=f"{exit_:.2f}", lot=f"{tr['lot']:.2f}",
                  pnl=("+" if pnl >= 0 else "") + ps.usd(pnl))
                + await self.ps_status(sub, lang) + extra)
        await self._send(uid, lambda u=uid, x=text, mk=markup, r=reply_to(tr.get("msg_id")):
                         self.bot.send_message(u, x, reply_markup=mk, **r))

    async def prop_morning(self) -> int:
        """Утром вместе с разбором рынка — каждому проп-подписчику состояние его счёта."""
        langs = await self.db.user_langs()
        n = 0
        for sub in await self.ps_active_subs():
            sub = await self.ps_roll(sub)
            lang = norm(langs.get(sub["user_id"]))
            text = t(lang, "ps_morning") + await self.ps_status(sub, lang)
            n += await self._send(sub["user_id"], lambda u=sub["user_id"], x=text: self.bot.send_message(u, x))
        return n

    # ── живая карточка сигнала ────────────────────────────────────────────
    async def update_cards(self, s: dict, status: str | None = None, price: float | None = None) -> int:
        """Обновляет подпись сигнала у каждого, кто его получил: ход сделки, фиксация части, итог.
        Кнопки «Принять / Отклонить» остаются, пока подписчик их не нажал и сделка открыта."""
        if not config.live_card or s.get("prop_only"):
            return 0
        closed = status in ("tp", "sl", "be", "rev", "news")
        langs = await self.db.user_langs()
        n = 0
        for c in await self.db.signal_cards(s["id"]):
            if not c.get("caption"):
                continue
            lang = norm(langs.get(c["user_id"]))
            block = card_status(lang, s, status, price, config.display_tz)
            caption = c["caption"] + ("\n\n" + block if block else "")
            kb = None if closed or c.get("decided") else decision_kb(lang, s["id"])
            try:
                await self.bot.edit_message_caption(chat_id=c["user_id"], message_id=c["msg_id"], caption=caption,
                                                    reply_markup=kb)
                n += 1
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
            except Exception as e:  # noqa: BLE001 — сообщение удалено, подпись не изменилась и т.п.
                log.debug("card #%s for %s: %s", s["id"], c["user_id"], e)
            await asyncio.sleep(0.04)
        await self.chan_update_card(s, status, price)
        return n

    async def chan_update_card(self, s: dict, status: str | None, price: float | None) -> None:
        """Тот же ход сделки — в посте сигнала в канале."""
        card = await self.chan_card(s["id"])
        cid = await self.chan_target()
        if not card or cid is None:
            return
        block = card_status(await self.chan_lang(), s, status, price, config.display_tz)
        try:
            await self.bot.edit_message_caption(chat_id=cid, message_id=card["m"],
                                                caption=card["c"] + ("\n\n" + block if block else ""))
        except Exception as e:  # noqa: BLE001
            log.debug("channel card #%s: %s", s["id"], e)

    async def live_card_tick(self) -> None:
        """Ход открытых сделок в карточках: обновляем, когда он изменился хотя бы на 0.2R."""
        if not config.live_card or not market_open(pd.Timestamp.now(tz="UTC")):
            return
        opened = [x for x in await self.db.open_signals() if not x.get("prop_only")]
        if not opened:
            return
        price = await self.engine.fresh_price()
        if not price:
            return
        for s in opened:
            dist = abs(s["entry"] - s["sl"]) or 1e-9
            r = s["direction"] * (price - s["entry"]) / dist
            if abs(r - self._card_r.get(s["id"], 0.0)) < 0.2:
                continue
            self._card_r[s["id"]] = r
            await self.update_cards(s, None, price)

    async def live_card_loop(self) -> None:
        while True:
            await asyncio.sleep(max(1, config.live_card_min) * 60)
            try:
                await self.live_card_tick()
            except Exception:  # noqa: BLE001
                log.exception("live card")

    # ── сверка счетов ─────────────────────────────────────────────────────
    async def reconcile_events(self, events: list[dict]) -> None:
        """Сообщения подписчикам и админу о том, что исправила сверка счетов."""
        if not events:
            return
        multi = await self.multi_users()
        admin_lines = []
        for e in events:
            uid = e["uid"]
            lang = await self.lang_of(uid)
            kind = e["kind"]
            if kind == "sl_fixed":
                text = t(lang, "rc_sl_fixed", id=e["sid"], stop=f"{e['stop']:.2f}")
            elif kind == "zombie":
                profit = ""
                if e.get("profit") is not None:
                    sign = "+" if e["profit"] >= 0 else "−"
                    profit = t(lang, "at_closed_profit", pnl=f"{sign}{abs(e['profit']):,.2f}".replace(",", " "),
                               currency=html.escape(e.get("currency") or "USD"))
                text = t(lang, "rc_zombie", id=e["sid"], profit=profit)
            elif kind == "duplicate":
                sign = "+" if e["profit"] >= 0 else "−"
                profit = t(lang, "at_closed_profit", pnl=f"{sign}{abs(e['profit']):,.2f}".replace(",", " "),
                           currency=html.escape(e.get("currency") or "USD"))
                text = t(lang, "rc_duplicate", id=e["sid"], lot=f"{e['volume']:.2f}", profit=profit)
            elif kind == "reopened":
                r = e["result"]
                text = t(lang, "rc_reopened", id=e["sid"], lot=f"{r.volume:.2f}", price=f"{r.price:.2f}",
                         sl=f"{r.sl:.2f}", tp=f"{r.tp:.2f}")
            else:   # reopen_failed — подписчику уже писали, что сделка не открылась; только админу
                admin_lines.append(f"• #{e['sid']} {html.escape(e.get('login') or '')} (id {uid}): "
                                   f"{html.escape(e.get('error') or '')}")
                continue
            admin_lines.append(f"• #{e['sid']} {html.escape(e.get('login') or '')} (id {uid}): {kind}")
            if uid in multi:
                text = t(lang, "at_acc_prefix", login=html.escape(e.get("login") or "")) + text
            await self._send(uid, lambda u=uid, x=text: self.bot.send_message(u, x))
        if admin_lines:
            await self.notify_admins("🔎 <b>Сверка счетов</b>\n" + "\n".join(admin_lines[:30]),
                                     disable_notification=True)

    async def reconcile_loop(self) -> None:
        """Раз в RECONCILE_SEC секунд: стоп на месте, нет сделок по закрытым сигналам, неоткрывшиеся — повтор."""
        if not self.autotrader or config.reconcile_sec <= 0:
            return
        while True:
            await asyncio.sleep(config.reconcile_sec)
            try:
                if market_open(pd.Timestamp.now(tz="UTC")):
                    price = await self.engine.fresh_price()
                    await self.reconcile_events(await self.autotrader.reconcile(price))
            except Exception:  # noqa: BLE001
                log.exception("reconcile")

    # ── проверка подключённых счетов и пауза при просадке ─────────────────────
    async def account_problem(self, acc: dict) -> tuple[str, dict]:
        """Проблема счёта (код или "") и данные счёта из MetaApi (balance, equity, …), если связь есть."""
        api = self.autotrader.api
        try:
            meta = await api.get_account(acc["meta_id"], timeout=60)
        except MetaApiError as e:
            if e.status == 404 or e.code == "NotFoundError":
                return "gone", {}
            raise
        state, conn = meta.get("state"), meta.get("connectionStatus")
        if state in ("UNDEPLOYED", "UNDEPLOYING"):
            return "undeployed", {}
        if state != "DEPLOYED":
            return "", {}   # разворачивается — посмотрим в следующий раз
        if conn != "CONNECTED":
            return "broker", {}
        info = await api.account_info(acc["meta_id"], acc["region"], timeout=60)
        if self.autotrader.price_only(acc):
            return "", info
        equity = float(info.get("equity") or 0)
        if info.get("tradeAllowed") is False:
            return "trade_off", info
        free = info.get("freeMargin")
        if equity > 0 and free is not None and float(free) < equity * 0.1:
            return "margin", info
        return "", info

    async def account_watch(self) -> int:
        """Раз в ACCOUNT_CHECK_MIN минут: проблемы счетов и просадка. Сообщение — когда та же проблема видна вторую
        проверку подряд (короткий сбой MetaApi не тревожит). Возвращает, сколько сообщений отправлено."""
        if not self.autotrader:
            return 0
        sent = 0
        for acc in await self.db.trade_accounts(enabled_only=True, exempt=self.autotrader.free_ids):
            if acc["user_id"] in self._connecting:
                continue
            try:
                code, info = await self.account_problem(acc)
            except Exception as e:  # noqa: BLE001
                log.warning("account watch %s: %s", acc["login"], e)
                continue
            sent += await self._watch_problem(acc, code)
            if info and not code:
                sent += await self._watch_drawdown(acc, info)
        return sent

    async def _watch_problem(self, acc: dict, code: str) -> int:
        aid, uid = acc["id"], acc["user_id"]
        seen = await self.db.get_kv(f"acw_seen:{aid}") or ""
        told = await self.db.get_kv(f"acw:{aid}") or ""
        await self.db.set_kv(f"acw_seen:{aid}", code)
        lang = await self.lang_of(uid)
        if code and code == seen and code != told:   # вторая проверка подряд — сообщаем один раз
            await self.db.set_kv(f"acw:{aid}", code)
            text = t(lang, "at_acc_prefix", login=acc["login"]) + t(lang, f"at_w_{code}")
            await self._send(uid, lambda: self.bot.send_message(uid, text))
            u = await self.db.get_user(uid) or {}
            await self.notify_admins(f"🩺 Счёт {html.escape(str(acc['login']))} (id {uid}, "
                                     f"{html.escape(u.get('first_name') or '—')}): {ACW_ADMIN.get(code, code)}")
            log.info("account watch: %s %s", acc["login"], code)
            return 1
        if not code and told:   # проблема ушла
            await self.db.set_kv(f"acw:{aid}", "")
            text = t(lang, "at_acc_prefix", login=acc["login"]) + t(lang, "at_w_ok")
            await self._send(uid, lambda: self.bot.send_message(uid, text))
            return 1
        return 0

    async def _watch_drawdown(self, acc: dict, info: dict) -> int:
        """Средства обычного счёта ниже максимума на AUTOTRADE_PAUSE_DD % — пауза автоторговли и вопрос подписчику."""
        if config.autotrade_pause_dd <= 0 or acc.get("prop_plan") or self.autotrader.price_only(acc):
            return 0
        equity = float(info.get("equity") or 0)
        if equity <= 0:
            return 0
        aid, uid = acc["id"], acc["user_id"]
        key = f"acw_peak:{aid}"
        if await self.db.get_kv(f"acw_dd:{aid}"):   # счёт снова включён после паузы — считаем от нынешних средств
            await self.db.set_kv(f"acw_dd:{aid}", "")
            await self.db.set_kv(key, f"{equity:.2f}")
            return 0
        peak = max(float(await self.db.get_kv(key) or 0), equity)
        await self.db.set_kv(key, f"{peak:.2f}")
        dd = (1 - equity / peak) * 100
        if dd < config.autotrade_pause_dd:
            return 0
        await self.db.set_trade_enabled(aid, False)
        await self.db.set_kv(f"acw_dd:{aid}", "1")
        lang = await self.lang_of(uid)
        cur = info.get("currency") or ""
        text = t(lang, "at_acc_prefix", login=acc["login"]) + t(
            lang, "at_dd_pause", dd=f"{dd:.1f}", peak=f"{peak:,.2f} {cur}".strip(), equity=f"{equity:,.2f} {cur}".strip())
        kb = InlineKeyboardMarkup(inline_keyboard=[[_btn(t(lang, "at_btn_dd_resume"), f"acw:go:{aid}")],
                                                   [_btn(t(lang, "at_btn_dd_keep"), f"acw:keep:{aid}")]])
        await self._send(uid, lambda: self.bot.send_message(uid, text, reply_markup=kb))
        await self.notify_admins(f"⏸ Пауза автоторговли: счёт {html.escape(str(acc['login']))} (id {uid}) "
                                 f"просел на {dd:.1f} % от максимума ({peak:.2f} → {equity:.2f}).")
        log.info("drawdown pause: %s dd %.1f%%", acc["login"], dd)
        return 1

    async def dd_resume(self, uid: int, aid: int) -> bool:
        """Подписчик решил продолжить после паузы: включаем счёт, максимум — от нынешних средств."""
        acc = await self.db.get_account(aid)
        if not acc or acc["user_id"] != uid:
            return False
        await self.db.set_trade_enabled(aid, True)
        await self.db.set_kv(f"acw_dd:{aid}", "1")   # следующая проверка возьмёт нынешние средства за максимум
        return True

    async def account_watch_loop(self) -> None:
        if not self.autotrader or config.account_check_min <= 0:
            return
        await asyncio.sleep(300)
        while True:
            try:
                await self.account_watch()
            except Exception:  # noqa: BLE001
                log.exception("account watch")
            await asyncio.sleep(config.account_check_min * 60)

    async def results_loop(self, every: float = 600) -> None:
        """Раз в 10 минут: итог закрытых сделок автоторговли из истории брокера (MetaApi) — в базу."""
        if not self.autotrader:
            return
        await asyncio.sleep(60)
        while True:
            try:
                n = await self.autotrader.sync_results()
                if n:
                    log.info("broker results saved: %s", n)
            except Exception:  # noqa: BLE001
                log.exception("sync results")
            await asyncio.sleep(every)

    async def prop_loop(self) -> None:
        """Каждые 20 с: средства проп-счетов против лимитов FundedNext, торговые дни, прохождение этапа."""
        if not self.autotrader:
            return
        while True:
            try:
                await self.prop_events(await self.autotrader.prop_check())
            except Exception:  # noqa: BLE001
                log.exception("prop check")
            await asyncio.sleep(20)

    async def show_servers(self, chat_id: int, lang: str, state: FSMContext, query: str) -> None:
        data = await state.get_data()
        version = 4 if data.get("platform") == "mt4" else 5
        await self.bot.send_message(chat_id, t(lang, "at_searching", q=html.escape(query)))
        try:
            servers = demo_servers(await self.autotrader.api.search_servers(version, query),
                                   config.autotrade_demo_only, limit=24)
        except Exception as e:  # noqa: BLE001
            log.warning("server search %r: %s", query, e)
            servers = []
        if not servers:
            await state.set_state(AutoStates.broker_name)
            await self.bot.send_message(chat_id, t(lang, "at_no_servers", q=html.escape(query)))
            return
        await state.set_state(None)
        await state.update_data(servers=servers)
        hint = "prop_servers" if data.get("prop_plan") else "at_servers"
        await self.bot.send_message(chat_id, t(lang, hint), reply_markup=servers_kb(lang, servers))

    async def ask_login(self, chat_id: int, lang: str, state: FSMContext, server: str) -> None:
        await state.update_data(server=server)
        await state.set_state(AutoStates.login)
        await self.bot.send_message(chat_id, t(lang, "at_login", server=html.escape(server)))

    async def run_connect(self, chat_id: int, uid: int, lang: str, platform: str, server: str, login: str,
                          password: str, prop: dict | None = None, paid_until: str | None = None) -> None:
        """Подключает ещё один счёт. Новый счёт забирает одно оплаченное подключение и оплачен на
        AUTOTRADE_DAYS дней; тот же счёт заново — сохраняет свою оплату; счёт следующего этапа FundedNext —
        дни прошлого этапа (paid_until)."""
        try:
            same = any(a["login"] == login and a["server"] == server for a in await self.db.user_accounts(uid))
            charge = not (paid_until or same or self.at_free(uid))   # новый счёт — одно оплаченное подключение
            if not (paid_until or same) and self.bot_paid() and (acc_until := self.access_until(uid)):
                paid_until = acc_until.isoformat()   # автоторговля входит в доступ — счёт оплачен до его конца
            bonus = usdt_days = 0
            if charge:   # сначала подключение, оплаченное в USDT (на USDT_DAYS дней)
                usdt_days = await self.db.take_usdt_conn(uid)
                if usdt_days:
                    charge, paid_until = False, (now() + timedelta(days=usdt_days)).isoformat()
            if charge and not await self.db.use_credit(uid):
                bonus = await self.db.take_bonus_days(uid)   # нет оплаты — бесплатные дни за друзей
                if not bonus:
                    raise MetaApiError("not paid", "NOT_PAID")
                charge, paid_until = False, (now() + timedelta(days=bonus)).isoformat()
            async def progress(key: str) -> None:   # подключение идёт дольше обычного — говорим, на каком шаге
                await self.bot.send_message(chat_id, t(lang, f"at_progress_{key}", server=html.escape(server)))

            try:
                info = await self.autotrader.connect(uid, platform, server, login, password, prop=prop,
                                                     paid_until=self.db.paid_until({"paid_until": paid_until}),
                                                     progress=progress)
            except Exception:
                if charge:
                    await self.db.add_credit(uid)   # не подключился — оплаченное подключение возвращаем
                if bonus:
                    await self.db.add_bonus_days(uid, bonus)
                if usdt_days:
                    await self.db.add_usdt_conn(uid, usdt_days)
                raise
            bal = info.get("balance")
            balance = f"{bal:,.2f} {info.get('currency') or ''}".replace(",", " ") if bal is not None else "—"
            if prop:
                await self.db.set_kv(f"prop_next:{uid}", "")
                text = t(lang, "prop_connected", plan=pr.PLANS[prop["plan"]].name,
                         stage=self.stage_name(lang, prop["stage"]),
                         size=f"{float(prop['size']):,.0f}".replace(",", " "), login=login,
                         server=html.escape(server), balance=balance)
            else:
                text = t(lang, "at_connected", broker=html.escape(info.get("broker") or "—"), login=login,
                         server=html.escape(server), balance=balance, symbol=html.escape(info["symbol"]),
                         risk=f"{config.autotrade_risk_pct:g}")
                if info.get("price_only"):
                    text = t(lang, "at_price_only", broker=html.escape(info.get("broker") or "—"), login=login,
                             server=html.escape(server), balance=balance, symbol=html.escape(info["symbol"]))
            log.info("autotrade: user %s connected %s@%s", uid, login, server)
        except Exception as e:  # noqa: BLE001
            log.warning("autotrade connect for %s (%s@%s) failed: %s %s %s", uid, login, server,
                        type(e).__name__, getattr(e, "code", ""), e)
            text = connect_error_text(lang, e, server)
        finally:
            self._connecting.discard(uid)
        await self._send(uid, lambda: self.bot.send_message(chat_id, text, reply_markup=menu(lang, uid)))

    # ── handlers ─────────────────────────────────────────────────────────────
    def _register(self) -> None:
        r = self.router

        @r.message(CommandStart())
        async def start(m: Message, state: FSMContext, command: CommandObject | None = None):
            new = await self.db.add_user(m.from_user.id, m.from_user.username, m.from_user.first_name)
            arg = (command.args if command else "") or ""
            if new and arg.startswith("ref_") and arg[4:].isdigit():   # пришёл по приглашению друга
                await self.db.set_referrer(m.from_user.id, int(arg[4:]))
            src = funnel.parse_source(arg)
            if new and src:   # пришёл по рекламной ссылке ?start=<метка> — для отчёта /ads
                await self.db.set_source(m.from_user.id, src)
            u = await self.db.get_user(m.from_user.id)
            if not u.get("lang"):  # сначала просим выбрать язык
                await state.update_data(new_user=new)
                await m.answer(CHOOSE, reply_markup=LANG_KB)
                return
            if u.get("capital") is None:  # потом капитал (один раз; 0 — пропустил)
                await self.ask_capital(m.chat.id, norm(u["lang"]), state, onboard=True, new_user=new)
                return
            await self.send_hello(m.chat.id, m.from_user.id, m.from_user.first_name, norm(u["lang"]), new)
            await self.ask_autotrade(m.chat.id, m.from_user.id, norm(u["lang"]))

        @r.message(Command("language", "lang"))
        async def language(m: Message):
            await m.answer(CHOOSE, reply_markup=LANG_KB)

        @r.callback_query(F.data.startswith("lang:"))
        async def choose_lang(c: CallbackQuery, state: FSMContext):
            code = c.data.split(":", 1)[1]
            if code == "menu":
                await c.message.answer(CHOOSE, reply_markup=LANG_KB)
                await c.answer()
                return
            lang = norm(code)
            uid = c.from_user.id
            new = await self.db.add_user(uid, c.from_user.username, c.from_user.first_name)
            first = new or not (await self.db.get_user(uid)).get("lang")
            await self.db.set_lang(uid, lang)
            await c.answer(t(lang, "lang_set"))
            try:
                await c.message.delete()
            except Exception:  # noqa: BLE001 — старое сообщение могло уже не удаляться
                pass
            if first:
                self.spawn(self.ref_joined(uid))
                data = await state.get_data()
                new_user = new or bool(data.get("new_user"))
                if (await self.db.get_user(uid)).get("capital") is None:
                    await self.ask_capital(c.message.chat.id, lang, state, onboard=True, new_user=new_user)
                else:
                    await state.update_data(new_user=False)
                    await self.send_hello(c.message.chat.id, uid, c.from_user.first_name, lang, new_user)
            else:
                await c.message.answer(t(lang, "lang_set"), reply_markup=menu(lang, uid))

        @r.message(Command("capital"))
        async def capital_cmd(m: Message, state: FSMContext):
            await self.ask_capital(m.chat.id, await self.lang_of(m.from_user.id), state)

        @r.callback_query(F.data.startswith("cap:"))
        async def capital_cb(c: CallbackQuery, state: FSMContext):
            v = c.data.split(":", 1)[1]
            await c.answer()
            if v == "menu":
                await self.ask_capital(c.message.chat.id, await self.lang_of(c.from_user.id), state)
                return
            try:
                await c.message.edit_reply_markup(reply_markup=None)
            except Exception:  # noqa: BLE001
                pass
            await self.capital_done(c.message.chat.id, c.from_user, state, 0 if v == "skip" else float(v))

        @r.message(CapitalStates.waiting, F.text.func(lambda s: parse_capital(s) is not None))
        async def capital_typed(m: Message, state: FSMContext):
            await self.capital_done(m.chat.id, m.from_user, state, parse_capital(m.text))

        @r.message(Command("alert"))
        async def alert_cmd(m: Message, state: FSMContext, command: CommandObject | None = None):
            lang = await self.lang_of(m.from_user.id)
            if command and command.args:   # /alert 4300 — сразу создать
                ok, text = await self.set_alert(m.from_user.id, lang, command.args)
                await m.answer(text)
                return
            await self.ask_alert(m.chat.id, m.from_user.id, lang, state)

        @r.callback_query(F.data.startswith("alr:"))
        async def alert_cb(c: CallbackQuery, state: FSMContext):
            lang = await self.lang_of(c.from_user.id)
            parts = c.data.split(":")
            if parts[1] == "new":
                await c.answer()
                await self.ask_alert(c.message.chat.id, c.from_user.id, lang, state)
                return
            if parts[1] == "del" and len(parts) == 3 and parts[2].isdigit():
                mine = {a["id"]: a for a in await self.db.price_alerts(c.from_user.id)}
                a = mine.get(int(parts[2]))
                if a and await self.db.del_price_alert(a["id"], c.from_user.id):
                    await c.answer(t(lang, "alert_deleted", price=f"{a['price']:.2f}"))
                    left = [x for x in mine.values() if x["id"] != a["id"]]
                    kb = InlineKeyboardMarkup(inline_keyboard=[
                        [InlineKeyboardButton(text=f"🗑 {x['price']:.2f}", callback_data=f"alr:del:{x['id']}")] for x in left])
                    try:
                        await c.message.edit_reply_markup(reply_markup=kb if left else None)
                    except Exception:  # noqa: BLE001
                        pass
                    return
            await c.answer()

        @r.message(AlertStates.waiting, F.text.func(lambda s: s not in MENU_TEXTS and not s.startswith("/")))
        async def alert_typed(m: Message, state: FSMContext):
            lang = await self.lang_of(m.from_user.id)
            ok, text = await self.set_alert(m.from_user.id, lang, m.text)
            if ok:
                await state.clear()
            await m.answer(text)

        @r.message(F.text.in_(variants("btn_signal")))
        @r.message(Command("signal"))
        async def signal(m: Message):
            u = await self.db.get_user(m.from_user.id)
            if not u:
                await self.db.add_user(m.from_user.id, m.from_user.username, m.from_user.first_name)
                u = await self.db.get_user(m.from_user.id)
            lang = norm(u.get("lang"))
            await m.answer(t(lang, "analyzing"))
            try:
                text = await self.engine.expected(lang)
            except Exception:  # noqa: BLE001
                log.exception("expected setup")
                text = t(lang, "quotes_fail")
            now_price = await self.engine.fresh_price()   # цена на момент ответа, а не прошлой проверки
            price = t(lang, "price_now", price=f"{now_price:.2f}") if now_price else ""
            opened = [x for x in await self.db.open_signals() if not x.get("prop_only")]
            if m.from_user.id in await self.ps_only_uids():   # только проп-сигналы: показываем его проп-сделку
                opened = [{"id": x["signal_id"], **x} for x in await self.db.open_prop_trades(m.from_user.id)
                          if not x.get("declined")]
            active = ""
            if opened:
                s = opened[-1]
                active = t(lang, "open_signal", id=s["id"], side="BUY" if s["direction"] == 1 else "SELL",
                           entry=f"{s['entry']:.2f}", sl=f"{s['sl']:.2f}", tp=f"{s['tp']:.2f}")
            await m.answer(f"{t(lang, 'analysis_head')}\n\n{text}{price}{active}", reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text=t(lang, "btn_alert"), callback_data="alr:new")]]))

        @r.callback_query(F.data.startswith("sig:"))
        async def signal_decision(c: CallbackQuery):
            _, choice, sid = c.data.split(":")
            sid, uid = int(sid), c.from_user.id
            lang = await self.lang_of(uid)
            sig = await self.db.get_signal(sid)
            if not sig or sig["status"] != "open":
                await c.answer(t(lang, "sig_already_closed"), show_alert=True)
                return
            u = await self.db.get_user(uid) or {}
            lot = lot_plan(u["capital"])["lot"] if u.get("capital") else 0
            await self.db.set_decision(sid, uid, choice == "dec", lot)
            if choice == "dec":  # отклонил — закрываем сделку на его счёте, если бот её открыл
                self.spawn(self.autotrade_close(sid, {uid}))
            await c.answer()
            await c.message.answer(t(lang, "declined" if choice == "dec" else "accepted", id=sid))
            try:
                await c.message.edit_reply_markup(reply_markup=None)  # кнопки исчезают после выбора
            except Exception:  # noqa: BLE001 — кнопки уже убраны
                pass

        @r.message(F.text.in_(variants("btn_stats")))
        @r.message(Command("stats"))
        async def statistics(m: Message):
            """Сначала спрашиваем период: недельная, месячная или общая статистика."""
            lang = await self.lang_of(m.from_user.id)
            await m.answer(t(lang, "stats_choose"), reply_markup=stats_period_kb(lang))

        @r.callback_query(F.data.startswith("stp:"))
        async def statistics_period(c: CallbackQuery):
            period = c.data.split(":", 1)[1]
            if period not in STATS_PERIODS:
                await c.answer()
                return
            await c.answer()
            lang = await self.lang_of(c.from_user.id)
            m = c.message
            rows = stats_period_rows(await self.db.last_signals(5000), period)
            if rows:  # сначала картинка-отчёт, потом подробности текстом
                try:
                    png = await asyncio.to_thread(render_stats, rows, lang, config.display_tz, PIP,
                                                  title=t(lang, f"stats_title_{period}"))
                    await m.answer_photo(BufferedInputFile(png, "stats.png"))
                except Exception:  # noqa: BLE001
                    log.exception("stats chart")
            await self.send_long(m.chat.id, stats_text(lang, rows, config.display_tz, period))
            if config.myfxbook_url:   # независимая проверенная статистика реального счёта
                await m.answer(t(lang, "myfxbook_text"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text=t(lang, "btn_myfxbook"), url=config.myfxbook_url)]]),
                    disable_web_page_preview=True)

        @r.message(F.text.in_(variants("btn_fund")))
        @r.message(Command("news"))
        async def fundamental(m: Message):
            lang = await self.lang_of(m.from_user.id)
            await m.answer(t(lang, "news_wait"))
            try:
                await self.send_long(m.chat.id, await self.news.digest(lang, await self.engine.market_text()))
            except Exception:  # noqa: BLE001
                log.exception("news")
                await m.answer(t(lang, "news_fail"))

        @r.message(F.text.in_(variants("btn_cal")))
        @r.message(Command("calendar"))
        async def calendar(m: Message):
            lang = await self.lang_of(m.from_user.id)
            await self.send_long(m.chat.id, await econ_calendar.render(self.db, config.display_tz, lang=lang))

        @r.message(F.text.in_(variants("btn_sub")))
        @r.message(Command("subscribe"))
        async def subscribe(m: Message):
            """Кнопка «Подписка» осталась у кого-то на старой клавиатуре: сигналы теперь бесплатные,
            отвечаем об этом и присылаем новое меню без этой кнопки."""
            lang = await self.lang_of(m.from_user.id)
            await m.answer(t(lang, "sub_free"), reply_markup=menu(lang, m.from_user.id))

        @r.message(F.text.in_(variants("btn_app_menu") | APP_OLD_TEXTS))
        @r.message(Command("app"))
        async def app_cmd(m: Message):
            lang = await self.lang_of(m.from_user.id)
            btn = self.app_button(lang)
            if not btn:
                await m.answer(t(lang, "app_off"))
                return
            await m.answer(t(lang, "app_text"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn]]))

        # ── видеокурс: кнопка «🎓 Уроки» → список по номерам → урок → следующий ──
        def vc_list_kb(lang: str) -> InlineKeyboardMarkup:
            rows = [[_btn(a, d) for a, d in row] for row in vc.list_buttons(lang)]
            app_btn = self.app_button(lang)
            return InlineKeyboardMarkup(inline_keyboard=rows + ([[app_btn]] if app_btn else []))

        def vc_lesson_kb(lang: str, n: int) -> InlineKeyboardMarkup:
            rows = [[_btn(a, d) for a, d in row] for row in vc.lesson_buttons(lang, n)]
            rows.append([InlineKeyboardButton(text=vc.TEXTS[vc._lang(lang)]["btn_watch"], url=vc.watch_url(vc.active()[n - 1]["yt"]))])
            return InlineKeyboardMarkup(inline_keyboard=rows)

        @r.message(F.text.in_(variants("btn_lessons")))
        @r.message(Command("lessons"))
        async def lessons_cmd(m: Message):
            lang = await self.lang_of(m.from_user.id)
            await m.answer(vc.list_text(lang), reply_markup=vc_list_kb(lang), disable_web_page_preview=True)

        @r.callback_query(F.data.startswith("vc:"))
        async def lessons_cb(q: CallbackQuery):
            lang = await self.lang_of(q.from_user.id)
            arg = q.data.split(":", 1)[1]
            await q.answer()
            if arg == "list":
                text, kb, preview = vc.list_text(lang), vc_list_kb(lang), False
            elif arg.isdigit() and 1 <= int(arg) <= len(vc.active()):
                n = int(arg)
                text, kb, preview = vc.lesson_text(lang, n), vc_lesson_kb(lang, n), True
            else:
                return
            try:   # листаем в том же сообщении, чтобы чат не засорялся
                await q.message.edit_text(text, reply_markup=kb, disable_web_page_preview=not preview)
            except Exception:  # noqa: BLE001 — сообщение старое или не изменилось: шлём новое
                await q.message.answer(text, reply_markup=kb, disable_web_page_preview=not preview)

        @r.message(F.text.in_(variants("btn_invite")))
        @r.message(Command("invite", "ref"))
        async def invite(m: Message):
            await self.invite_screen(m.chat.id, m.from_user.id, await self.lang_of(m.from_user.id))

        @r.callback_query(F.data == "ref:menu")
        async def invite_cb(c: CallbackQuery):
            await c.answer()
            await self.invite_screen(c.message.chat.id, c.from_user.id, await self.lang_of(c.from_user.id))

        @r.message(F.text.in_(variants("btn_profile")))
        @r.message(Command("profile"))
        async def profile(m: Message):
            u = await self.db.get_user(m.from_user.id) or {}
            lang = norm(u.get("lang"))
            app_btn = self.app_button(lang)
            kb = InlineKeyboardMarkup(inline_keyboard=[
                *([[app_btn]] if app_btn else []),
                [InlineKeyboardButton(text=t(lang, "btn_capital"), callback_data="cap:menu")],
                [InlineKeyboardButton(text=t(lang, "btn_lang"), callback_data="lang:menu")],
                [_btn(t(lang, "btn_invite"), "ref:menu")],
                *([[_btn(t(lang, "btn_auto"), "at:menu")]] if self.autotrader else [])])
            cap = u.get("capital")
            cap_line = (t(lang, "profile_cap", cap=fmt_usd(cap), lot=f"{lot_plan(cap)['lot']:.2f}") if cap
                        else t(lang, "profile_nocap"))
            await m.answer(t(lang, "profile", id=m.from_user.id, status=await self.sub_status(m.from_user.id, lang),
                             language=t(lang, "lang_name")) + cap_line, reply_markup=kb)

        @r.pre_checkout_query()
        async def pre_checkout(q: PreCheckoutQuery):
            if q.invoice_payload == "sub":   # старый счёт за подписку на сигналы — сигналы теперь бесплатные
                await q.answer(ok=False, error_message=re.sub(r"<[^>]+>", "", t(await self.lang_of(q.from_user.id), "sub_free"))[:255])
                return
            await q.answer(ok=True)

        @r.message(F.successful_payment)
        async def paid(m: Message):
            p = m.successful_payment
            await self.db.add_payment(m.from_user.id, p.total_amount, p.currency, p.telegram_payment_charge_id)
            if p.invoice_payload.startswith("auto"):   # автоторговля: награда тому, кто пригласил
                self.spawn(self.ref_friend_paid(m.from_user.id))
            if not p.invoice_payload.startswith("auto"):
                log.warning("payment with unknown payload %r from %s", p.invoice_payload, m.from_user.id)
                return
            aid = p.invoice_payload.split(":", 1)[1] if p.invoice_payload.startswith("auto:") else None
            await self.grant_paid(m.chat.id, m.from_user.id, int(aid) if aid and aid.isdigit() else None,
                                  self.at_days, pay_text=f"{fmt_money(p.total_amount)} ⭐ (Telegram Stars)")

        # ── админ-панель ─────────────────────────────────────────────────────
        @r.message(Command("admin"))
        async def admin(m: Message):
            if self.is_admin(m.from_user.id):
                await m.answer("🛠 <b>Админ-панель</b>", reply_markup=ADMIN_KB)

        @r.callback_query(F.data.startswith("adm:"))
        async def admin_cb(c: CallbackQuery, state: FSMContext):
            if not self.is_admin(c.from_user.id):
                await c.answer()
                return
            action = c.data.split(":", 1)[1]
            if action == "stats":
                s = await self.db.stats()
                closed = s["tp"] + s["be"] + s["sl"]
                wr = f"{100 * (s['tp'] + s['be']) / closed:.1f}%" if closed else "—"
                langs = ", ".join(f"{k}: {v}" for k, v in sorted((await self.db.lang_stats()).items()))
                accs = await self.db.trade_accounts()
                auto = (f"\n🤖 Автоторговля: {len(accs)} счетов, включено {sum(a['enabled'] for a in accs)}"
                        + (" (остановлена /autotrade off)" if await self.db.get_kv("autotrade_off") == "1" else "")
                        if self.autotrader else "")
                auto += ("\n⚡️ Торговля в новости: " + ("включена" if await self.news_trade_on() else "выключена")
                         + " (/newstrade)")
                await c.message.answer(
                    f"👥 Всего: {s['total']} (заблокировали: {s['blocked']})\n"
                    f"💰 Выручка: {s['revenue']} ⭐, {s['revenue_usdt'] / 100:.2f} USDT\n\n"
                    f"📊 Сигналов: {s['signals']}, TP: {s['tp']}, безубыток/разворот в плюсе: {s['be']}, "
                    f"SL: {s['sl']}, в плюсе: {wr}\n"
                    f"🌐 Языки: {langs or '—'}{auto}\n"
                    f"🎁 Пришли по приглашению друзей: {await self.db.referred_total()} (топ: /refs)")
            elif action == "ads":
                await c.message.answer(await self.ads_report(None), disable_web_page_preview=True)
            elif action == "release":
                rel = changelog.latest()
                if not rel:
                    await c.message.answer("В changelog.py пока нет ни одной версии")
                else:
                    await self.offer_release(c.from_user.id, rel)
            elif action == "broadcast":
                await state.set_state(AdminStates.broadcast)
                await c.message.answer("Отправьте сообщение для рассылки всем (текст или фото). /cancel — отмена.")
            elif action == "export":
                buf = io.StringIO()
                users = await self.db.all_users()
                w = csv.DictWriter(buf, fieldnames=list(users[0].keys()) if users else ["id"])
                w.writeheader()
                w.writerows(users)
                await c.message.answer_document(BufferedInputFile(buf.getvalue().encode(), "users.csv"))
            elif action == "signals":
                rows = await self.db.last_signals(10)
                text = "\n".join(f"#{s['id']} {self.fmt_dt(s['created_at'])} "
                                 f"{'BUY' if s['direction'] == 1 else 'SELL'} {s['entry']:.2f} → {s['status']}"
                                 for s in rows) or "Сигналов пока нет"
                await c.message.answer(text)
            elif action == "channel":
                text, kb = await self.channel_panel()
                await c.message.answer(text, reply_markup=kb)
            elif action == "granthelp":
                await c.message.answer("/close &lt;номер&gt; tp|sl — закрыть сигнал вручную и сообщить всем\n"
                                       "/autotrade off|on — остановить / включить автоторговлю у всех\n"
                                       "/autotrade invite — спросить про автоторговлю всех, кого ещё не спрашивали\n"
                                       "/autotrade test — тестовая сделка мин. лотом на своём счёте (откроет и закроет)\n"
                                       "/grantauto &lt;user_id&gt; &lt;дней&gt; — выдать автоторговлю без оплаты\n"
                                       "/grant &lt;user_id&gt; [дней] — доступ к платному боту бесплатно (без дней — бессрочно)\n"
                                       "/revoke &lt;user_id&gt; — забрать доступ, /access — у кого доступ\n"
                                       "/usdt — заявки на оплату USDT, /usdtok &lt;номер&gt; — подтвердить вручную\n"
                                       "/refs — кто больше всех пригласил друзей\n"
                                       "/ads — реклама и воронка, /ads 7 — за 7 дней, /ads new &lt;метка&gt; — новая ссылка\n"
                                       "/exportdb — свежая копия базы файлом\n"
                                       "/real week|month|all — настоящий итог автоторговли у брокера и проскальзывание\n"
                                       "/aibrain — ИИ-мозг: что ИИ взял бы и что пропустил бы (теневой режим)\n"
                                       "/aitrader — ИИ-трейдер: виртуальные сделки Claude и их итог (on/off)\n"
                                       "/meme — агент новых токенов: виртуальные покупки и защита от обмана\n"
                                       "/feed — откуда сейчас берутся цены (брокер или запасной источник)\n"
                                       "/channel — Telegram-канал: подключение, язык постов, тестовый пост")
            await c.answer()

        @r.message(Command("channel"))
        async def channel_cmd(m: Message):
            if self.is_admin(m.from_user.id):
                text, kb = await self.channel_panel()
                await m.answer(text, reply_markup=kb)

        @r.callback_query(F.data.startswith("chan:"))
        async def channel_cb(c: CallbackQuery):
            if not self.is_admin(c.from_user.id):
                await c.answer()
                return
            _, action, *arg = c.data.split(":")
            note = None
            if action == "set" and arg:
                await self.db.set_kv("channel_id", arg[0])
                note = "✅ Канал подключён"
            elif action == "off":
                await self.db.set_kv("channel_id", "off")
                note = "Канал отключён"
            elif action == "lang" and arg:
                await self.db.set_kv("channel_lang", norm(arg[0]))
                note = "Язык постов изменён"
            elif action == "test":
                try:
                    await self.to_channel(lambda cid, lang: self.bot.send_message(
                        cid, "✅ Бот подключён к каналу. Здесь будут сигналы и отчёты."), raise_errors=True)
                    note = "📨 Тестовый пост отправлен"
                except Exception as e:  # noqa: BLE001
                    await c.message.answer(f"⚠️ Не получилось отправить в канал: {html.escape(str(e))[:200]}\n\n"
                                           "Проверьте, что бот — администратор канала с правом «Публикация сообщений».")
            text, kb = await self.channel_panel()
            try:
                await c.message.edit_text(text, reply_markup=kb)
            except Exception:  # noqa: BLE001 — текст не изменился
                pass
            await c.answer(note or "")

        @r.my_chat_member()
        async def bot_membership(ev: ChatMemberUpdated):
            """Бота сделали админом канала — подключаем канал; убрали — предупреждаем админов."""
            if ev.chat.type != "channel":
                return
            title = html.escape(ev.chat.title or str(ev.chat.id))
            st = ev.new_chat_member.status
            current = await self.chan_target()
            if st == "administrator":
                if not getattr(ev.new_chat_member, "can_post_messages", True):
                    await self.tell_admins(f"📢 Бот стал админом канала «{title}», но без права «Публикация "
                                             "сообщений». Включите это право, иначе бот не сможет туда писать.")
                    return
                if current == ev.chat.id:
                    return
                kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                    text="✅ Отправлять сюда", callback_data=f"chan:set:{ev.chat.id}")]])
                if current is None and self.is_admin(ev.from_user.id):
                    await self.db.set_kv("channel_id", str(ev.chat.id))
                    await self.tell_admins(f"✅ <b>Канал «{title}» подключён.</b>\n\nТеперь туда уходит всё, "
                                             "что получают подписчики: сигналы, итоги, отчёты и новости. "
                                             "Язык постов и тестовый пост: /channel")
                else:
                    await self.tell_admins(f"📢 Бот стал админом канала «{title}». Отправлять сигналы и отчёты "
                                             "в этот канал?" + (" Сейчас они идут в другой канал." if current else ""),
                                             reply_markup=kb)
            elif st in ("left", "kicked", "member", "restricted") and current == ev.chat.id:
                await self.tell_admins(f"⚠️ Бот больше не админ канала «{title}», посты туда не уходят. "
                                         "Верните ему права администратора или подключите другой канал: /channel")

        @r.message(Command("cancel"))
        async def cancel(m: Message, state: FSMContext):
            await state.clear()
            lang = await self.lang_of(m.from_user.id)
            await m.answer(t(lang, "cancelled"), reply_markup=menu(lang, m.from_user.id))

        @r.callback_query(F.data.startswith("rel:"))
        async def release_cb(c: CallbackQuery):
            if not self.is_admin(c.from_user.id):
                await c.answer()
                return
            _, action, version = c.data.split(":", 2)
            await c.message.edit_reply_markup(reply_markup=None)
            if action == "skip":
                await c.answer("Не отправляем")
                await c.message.answer("❌ Рассылку об обновлении не отправляем. "
                                       "Передумаете — /admin → «🆕 Обновление».")
                return
            rel = changelog.find(version)
            if not rel:
                await c.answer("Версия не найдена", show_alert=True)
                return
            async with self._release_lock:
                ok = await changelog.claim_send(self.db, version, force=action == "force")
            if not ok:
                await c.answer("Эта версия уже разослана", show_alert=True)
                return
            await c.answer("Отправляю…")
            await c.message.answer("📣 Отправляю обновление всем подписчикам…")
            n = await self.broadcast_release(rel)
            await c.message.answer(f"✅ Обновление отправлено: {n} подписчикам")

        @r.message(AdminStates.broadcast)
        async def do_broadcast(m: Message, state: FSMContext):
            await state.clear()
            uids = await self.db.all_user_ids()
            n = await self.broadcast(uids, lambda u: m.copy_to(u), paid_only=False)
            posted = await self.to_channel(lambda cid, lang: m.copy_to(cid))
            await m.answer(f"📣 Отправлено: {n} из {len(uids)}" + (" и в канал" if posted else ""))


        @r.message(Command("close"))
        async def close_signal(m: Message, command: CommandObject):
            """Закрыть открытый сигнал вручную (например, тейк задет только у брокера) —
            всем уходит обычное сообщение о тейке или стопе."""
            if not self.is_admin(m.from_user.id):
                return
            args = (command.args or "").split()
            if len(args) != 2 or not args[0].lstrip("#").isdigit() or args[1].lower() not in ("tp", "sl"):
                await m.answer("Формат: /close &lt;номер сигнала&gt; tp|sl")
                return
            sid, status = int(args[0].lstrip("#")), args[1].lower()
            s = await self.db.get_signal(sid)
            if not s or s["status"] != "open":
                await m.answer(f"Сигнал #{sid} не найден или уже закрыт")
                return
            await self.db.close_signal(sid, status)
            await self.broadcast_close(s, status, s[status])
            if status == "sl":
                await self.engine.check_day_stop()
            await m.answer(f"✅ Сигнал #{sid} закрыт: {status.upper()}, сообщение отправлено всем")

        @r.message(Command("real"))
        async def real_cmd(m: Message, command: CommandObject | None = None):
            """/real [week|month|all] — настоящий итог автоторговли у брокера по всем счетам и проскальзывание."""
            if not self.is_admin(m.from_user.id):
                return
            arg = ((command.args or "").strip().lower() if command else "") or "week"
            names = {"week": "за 7 дней", "month": "за 30 дней", "all": "за всё время"}
            if arg not in names:
                await m.answer("/real week | month | all")
                return
            if self.autotrader:
                try:
                    await self.autotrader.sync_results()
                except Exception:  # noqa: BLE001
                    log.warning("sync results", exc_info=True)
            days = STATS_PERIODS[arg]
            rows = await self.db.auto_results(since=now() - timedelta(days=days) if days else None)
            await self.send_long(m.chat.id, real_report(rows, f"Автоторговля {names[arg]}"))

        @r.message(Command("exportdb"))
        async def exportdb_cmd(m: Message):
            """Админу: свежая копия базы файлом прямо сейчас (безопасно на ходу, через sqlite backup)."""
            if not self.is_admin(m.from_user.id):
                return
            now = pd.Timestamp.now(tz="UTC").tz_convert(config.display_tz)
            await m.answer("⏳ Готовлю копию базы…")
            try:
                files, note = await asyncio.to_thread(export_db, config.db_path, f"goldbot-{now:%Y-%m-%d_%H%M}")
                for i, (name, data) in enumerate(files):
                    await m.answer_document(BufferedInputFile(data, name), caption=(
                        f"💾 Копия базы на {now:%d.%m.%Y %H:%M} (gzip): {html.escape(note)}"[:1000] if i == 0 else None))
            except Exception as e:  # noqa: BLE001
                log.warning("exportdb", exc_info=True)
                await m.answer(f"Не получилось: {html.escape(str(e))[:300]}")

        @r.message(Command("offset"))
        async def offset_cmd(m: Message, command: CommandObject):
            """Админу: /offset 3609.58 — текущая цена из MT5 брокера; бот считает поправку к запасному источнику
            и держит её без срока, пока нет цены от MetaApi. /offset off — убрать."""
            if not self.is_admin(m.from_user.id):
                return
            p = self.provider
            if not isinstance(p, Failover):
                await m.answer("Поправка работает только при MARKET_FROM_BROKER=1 и METAAPI_TOKEN")
                return
            arg = (command.args or "").strip().replace(",", ".")
            if arg.lower() in ("off", "0", "нет"):
                p.manual_offset = None
                await self.db.set_kv("manual_offset_sq", "")
                await m.answer("Поправка убрана: запасная цена показывается как есть.")
                return
            try:
                broker = float(arg)
            except ValueError:
                cur = f"{p.manual_offset:+.2f}" if p.manual_offset is not None else "нет"
                await m.answer("Пришлите текущую цену золота из MT5 вашего брокера, например <code>/offset 3609.58</code>.\n"
                               f"Сейчас поправка: {cur}. Убрать: <code>/offset off</code>")
                return
            try:
                spot = await asyncio.wait_for(p.backup.price(), 10)
            except Exception as e:  # noqa: BLE001
                await m.answer(f"Запасной источник не ответил: {html.escape(str(e))[:150]}. Попробуйте ещё раз.")
                return
            off = round(broker - spot, 2)
            if abs(off) > 50:
                await m.answer(f"Разница {off:+.2f} слишком большая — проверьте цену (запасной источник: {spot:.2f}).")
                return
            p.manual_offset = off
            await self.db.set_kv("manual_offset_sq", f"{off}")
            await m.answer(f"✅ Поправка {off:+.2f} (брокер {broker:.2f}, запасной {spot:.2f}).\n"
                           "Пока нет цены от MetaApi, бот показывает запасную цену и свечи с этой поправкой. "
                           "Брокер подключится — бот перейдёт на его цену сам.")

        @r.message(Command("feed"))
        async def feed(m: Message):
            """Админу: откуда сейчас берутся цены, последняя ошибка MetaApi и живая проверка обоих источников."""
            if not self.is_admin(m.from_user.id):
                return
            import time
            p = self.provider
            if not isinstance(p, Failover):
                await m.answer("Источник цен: только DATA_PROVIDER / PRICE_PROVIDER "
                               "(нет METAAPI_TOKEN или MARKET_FROM_BROKER=0)")
                return
            src = await self.market_account()
            lines = ["📡 <b>Источник цен</b>",
                     f"Цена: {'⚠️ запасной источник' if 'price' in p.backup_for else '✅ брокер через MetaApi'}",
                     f"Свечи: {'⚠️ запасной источник' if 'candles' in p.backup_for else '✅ брокер через MetaApi'}",
                     f"Счёт для цен: {html.escape(src['login'] + ' · ' + src['server'] + ' · ' + src['symbol']) if src else '❌ нет подключённого счёта админа'}"]
            if p.last_ok_at:
                lines.append(f"MetaApi отвечал: {self.fmt_dt(datetime.fromtimestamp(p.last_ok_at, timezone.utc))}")
            if p.last_error:
                lines.append(f"Последняя ошибка ({self.fmt_dt(datetime.fromtimestamp(p.last_error_at, timezone.utc))}): "
                             f"<code>{html.escape(p.last_error)}</code>")
            if hasattr(p.primary, "account_state"):
                try:
                    from .autotrade import describe_account
                    from .autotrade import GONE, MetaApiError
                    state = describe_account(await asyncio.wait_for(p.primary.account_state(), 12))
                except MetaApiError as e:
                    state = (GONE if e.status == 404 else "" if e.code == "NO_ACCOUNT"
                             else f"❓ не удалось узнать: {e}"[:200])
                except Exception as e:  # noqa: BLE001
                    state = f"❓ не удалось узнать: {type(e).__name__}: {e}"[:200]
                if state:
                    lines.append(f"Счёт в MetaApi: {html.escape(state)}")
                else:
                    lines.append("Пока счёта нет, цены и свечи идут из запасного источника")
            if p.heal_note:
                lines.append(f"Автопочинка ({self.fmt_dt(datetime.fromtimestamp(p.heal_at, timezone.utc))}): "
                             f"{html.escape(p.heal_note)}")
            if p.manual_offset is not None:
                lines.append(f"Поправка админа (/offset): {p.manual_offset:+.2f} — без срока, когда нет свежей сверки")
            if p.offset is not None:
                when = self.fmt_dt(datetime.fromtimestamp(p.offset_at, timezone.utc))
                tail = ("запасная цена показывается с этой поправкой" if p.offset_fresh else
                        f"старше {p.offset_ttl / 3600:g} ч, поэтому не применяется до новой сверки")
                lines.append(f"Разница брокер − запасной: {p.offset:+.2f} (сверка {when}); {tail}")
            for name, prov in (("MetaApi", p.primary), ("Запасной", p.backup)):
                t0 = time.monotonic()
                try:
                    price = await asyncio.wait_for(prov.price(), 10)
                    extra = f" → с поправкой {p.backup_adjusted(price):.2f}" if prov is p.backup and p.current_offset() is not None else ""
                    used = getattr(getattr(prov, "p", None), "used", "")
                    if prov is p.backup and used:
                        extra += f" [{ {'SwissquotePrice': 'Swissquote', 'GoldApiPrice': 'gold-api.com'}.get(used, used)}]"
                    lines.append(f"{name}: {price:.2f}{extra} ({time.monotonic() - t0:.1f} с)")
                except Exception as e:  # noqa: BLE001
                    lines.append(f"{name}: ❌ {html.escape(type(e).__name__ + ': ' + str(e))[:200]} "
                                 f"({time.monotonic() - t0:.1f} с)")
            await m.answer("\n".join(lines))

        @r.message(Command("newstrade"))
        async def newstrade(m: Message, command: CommandObject):
            """Админу: торговать ли во время важных новостей (/newstrade on|off)."""
            if not self.is_admin(m.from_user.id):
                return
            arg = (command.args or "").strip().lower()
            if arg in ("on", "off"):
                await self.db.set_kv("news_trade", "1" if arg == "on" else "0")
            on = await self.news_trade_on()
            await m.answer(
                ("⚡️ Торговля во время новостей <b>включена</b>: бот даёт сигналы и открывает сделки и рядом "
                 "с важными новостями, сделки перед новостью не закрываются. Перед сигналом Claude заново оценивает "
                 "новость и геополитику; против сильного или умеренного фона сигнал не даётся. "
                 f"В сам момент выхода новости (за {config.news_hot_before} мин до и {config.news_hot_after} мин после) "
                 "новые сделки не открываются.\n"
                 "Выключить: /newstrade off")
                if on else
                ("⏸ Торговля во время новостей <b>выключена</b>: за {0} мин до важной новости США сигналы на паузе, "
                 "открытые сделки закрываются.\nВключить: /newstrade on").format(config.news_pause_min))

        @r.message(Command("aibrain"))
        async def aibrain_cmd(m: Message):
            """Админу: итоги ИИ-мозга в теневом режиме — сигналы, которые ИИ взял бы, против пропущенных."""
            if not self.is_admin(m.from_user.id):
                return
            rows = await self.db.ai_review_rows()
            text = ai_brain_report(rows, signal_r)
            tin = sum(r.get("tokens_in") or 0 for r in rows)
            tout = sum(r.get("tokens_out") or 0 for r in rows)
            state = "включён" if self.engine.ai_brain is not None else "выключен (AI_BRAIN=0)"
            text += (f"\n\nИИ-мозг {state}, модель {html.escape(config.ai_brain_model)}. "
                     f"Потрачено токенов: {tin:,} на входе и {tout:,} на выходе.".replace(",", " "))
            await m.answer(text[:4000])

        @r.message(Command("aitrader"))
        async def aitrader_cmd(m: Message):
            """Админу: итоги виртуальных сделок ИИ-трейдера; /aitrader on|off — включить или выключить."""
            if not self.is_admin(m.from_user.id):
                return
            if self.ai_trader is None:
                await m.answer("🤖 ИИ-трейдер выключен в настройках (AI_TRADER=0 в .env).")
                return
            arg = (m.text or "").split(maxsplit=1)[1:]
            if arg and arg[0].strip().lower() in ("on", "off"):
                await self.db.set_kv("ai_trader_off", "1" if arg[0].strip().lower() == "off" else "0")
            text = ai_trader_report(await self.db.ai_trade_rows(), await self.db.ai_call_stats(),
                                    config.ai_trader_model, await self.ai_trader.enabled(),
                                    await ai_trader_ideas(self.db))
            start = await self.db.get_kv("ai_trader_start")
            if start and config.ai_trader_trial_days > 0:
                day = (pd.Timestamp.now(tz="UTC") - pd.Timestamp(start)).days + 1
                text += (f"\n🗓 Испытательный срок: день {min(day, config.ai_trader_trial_days)} из "
                         f"{config.ai_trader_trial_days}" + (" — закончен, итог отправлен." if await self.db.get_kv(
                             "ai_trader_trial_done") else "."))
            if not ai_status.usable():
                text += "\n\n⚠️ Сейчас ИИ не работает: пустой баланс Anthropic или нет ключа. Пополните баланс — начнёт сам."
            await m.answer(text[:4000])

        @r.message(Command("meme"))
        @r.message(F.text == MEME_BTN)
        async def meme_cmd(m: Message):
            """Админу: итог агента новых токенов (отдельный контейнер memebot, база рядом с базой бота)."""
            if not self.is_admin(m.from_user.id):
                return
            path = os.getenv("MEME_DB") or str(Path(config.db_path).with_name("memebot.db"))
            try:
                from memebot.report import build_report
                text = await asyncio.to_thread(build_report, path)
            except Exception as e:  # noqa: BLE001 — агента может не быть в образе или база занята
                text = f"🪙 Агент новых токенов недоступен: {html.escape(str(e))}"
            await m.answer(text[:4000], disable_web_page_preview=True)

        @r.message(Command("site"))
        async def site_cmd(m: Message):
            if not self.is_admin(m.from_user.id):
                return
            try:
                urls = await self.site_update()
            except Exception as e:  # noqa: BLE001
                await m.answer(f"⚠️ Не удалось обновить страницы: {html.escape(str(e))}")
                return
            await m.answer("🌐 <b>Страницы с результатами</b> (обновлены сейчас):\n"
                           + "\n".join(f"{k}: {v}" for k, v in urls.items()), disable_web_page_preview=True)

        @r.message(Command("top"))
        async def contest_cmd(m: Message):
            lang = await self.lang_of(m.from_user.id)
            text = await self.contest_text(m.from_user.id, lang)
            await m.answer(text.strip() or t(lang, "contest_off"))

        @r.message(Command("ads"))
        async def ads_cmd(m: Message, command: CommandObject):
            """Админ: рекламные ссылки с метками и воронка по каждой."""
            if not self.is_admin(m.from_user.id):
                return
            args = (command.args or "").split()
            if args and args[0].lower() in ("new", "add"):
                await m.answer(await self.ads_new(args[1] if len(args) > 1 else ""), disable_web_page_preview=True)
                return
            days = int(args[0]) if args and args[0].isdigit() and int(args[0]) > 0 else None
            await m.answer(await self.ads_report(days), disable_web_page_preview=True)

        @r.message(Command("refs"))
        async def refs_cmd(m: Message):
            """Админ: кто больше всех пригласил друзей."""
            if not self.is_admin(m.from_user.id):
                return
            top = await self.db.top_referrers(15)
            if not top:
                await m.answer("🎁 По приглашениям пока никто не пришёл")
                return
            rows = [f"{i}. {html.escape(r['first_name'] or '—')}"
                    + (f" @{html.escape(r['username'])}" if r["username"] else "") + f" (id {r['id']}): {r['friends']}"
                    for i, r in enumerate(top, 1)]
            await m.answer(f"🎁 <b>Пригласили друзей</b> (всего пришло: {await self.db.referred_total()})\n\n"
                           + "\n".join(rows))

        @r.callback_query(F.data.startswith("usdt:"))
        async def usdt_cb(c: CallbackQuery):
            uid, lang = c.from_user.id, await self.lang_of(c.from_user.id)
            parts = c.data.split(":")
            if not config.usdt_wallet:
                await c.answer(t(lang, "usdt_off"), show_alert=True)
                return
            if parts[1] == "bot":   # оплата доступа ко всему боту
                await c.answer()
                await self.usdt_new_order(c.message.chat.id, uid, lang, ACCESS_AID)
            elif parts[1] in ("new", "acc") and not self.has_access(uid):   # без доступа к боту — сначала он
                await c.answer()
                await self.paywall(c.message.chat.id, lang)
            elif parts[1] == "new":
                await c.answer()
                months = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 1
                await self.usdt_new_order(c.message.chat.id, uid, lang, None, months)
            elif parts[1] == "acc" and len(parts) > 2 and parts[2].isdigit():
                acc = await self.db.get_account(int(parts[2]))
                await c.answer()
                months = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 1
                await self.usdt_new_order(c.message.chat.id, uid, lang,
                                          acc["id"] if acc and acc["user_id"] == uid else None, months)
            elif parts[1] == "chk" and len(parts) > 2 and parts[2].isdigit():
                o = await self.db.usdt_get(int(parts[2]))
                if not o or o["user_id"] != uid:
                    await c.answer()
                    return
                if o["status"] == "pending":
                    last = self.__dict__.setdefault("_usdt_chk", {})
                    if time.monotonic() - last.get(uid, 0) >= 15:   # не чаще раза в 15 секунд на человека
                        last[uid] = time.monotonic()
                        try:
                            await self.usdt_check()
                        except Exception as e:  # noqa: BLE001
                            log.warning("usdt check: %s", e)
                    o = await self.db.usdt_get(o["id"])
                if o["status"] == "paid":
                    await c.answer(t(lang, "usdt_found"), show_alert=True)
                elif o["status"] == "pending":
                    await c.answer(t(lang, "usdt_not_yet"), show_alert=True)
                else:
                    await c.answer(t(lang, "usdt_closed"), show_alert=True)
            elif parts[1] == "fee" and len(parts) > 3 and parts[2].isdigit() and parts[3].isdigit():
                o = await self.db.usdt_get(int(parts[2]))
                fees = usdt.parse_fees(config.usdt_fees)
                if not o or o["user_id"] != uid or int(parts[3]) >= len(fees):
                    await c.answer()
                    return
                name, fee = fees[int(parts[3])]
                await c.answer()
                key = "usdt_fee_wallet" if fee <= 0 else "usdt_fee"
                await c.message.answer(t(lang, key, name=html.escape(name), fee=f"{fee:g}",
                                         send=usdt.fmt_usdt(o["amount"] + usdt.to_units(fee)),
                                         amount=usdt.fmt_usdt(o["amount"]),
                                         wallet=html.escape(config.usdt_wallet)))
            elif parts[1] == "cancel" and len(parts) > 2 and parts[2].isdigit():
                ok = await self.db.usdt_cancel(int(parts[2]), uid)
                await c.answer(t(lang, "usdt_cancelled" if ok else "usdt_closed"))
                if ok:
                    try:
                        await c.message.edit_reply_markup(reply_markup=None)
                    except Exception:  # noqa: BLE001
                        pass
            else:
                await c.answer()

        @r.message(F.text.regexp(r"^\s*(0x)?[0-9a-fA-F]{64}\s*$"))
        async def usdt_txid(m: Message):
            """Подписчик прислал TxID (хеш) перевода — засчитать его оплату."""
            uid, lang = m.from_user.id, await self.lang_of(m.from_user.id)
            if not config.usdt_wallet:
                return
            txid = m.text.strip().lower().removeprefix("0x")
            try:
                key = await self.usdt_by_txid(uid, txid)
            except Exception as e:  # noqa: BLE001
                log.warning("usdt txid %s: %s", txid, e)
                key = "usdt_tx_error"
            if key != "usdt_found":   # при успехе бот уже написал об оплате
                await m.answer(t(lang, key, tol=f"{config.usdt_tolerance:g}"))

        @r.message(Command("usdt"))
        async def usdt_list(m: Message):
            if not self.is_admin(m.from_user.id):
                return
            if not config.usdt_wallet:
                await m.answer("💵 Оплата USDT выключена: впишите USDT_TRC20_WALLET в .env и перезапустите бота.")
                return
            rows = await self.db.usdt_recent(15)
            lines = [f"💵 <b>Заявки USDT</b> (кошелёк <code>{html.escape(config.usdt_wallet)}</code>)"]
            for o in rows:
                lines.append(f"#{o['id']} · {o['user_id']} · {usdt.fmt_usdt(o['amount'])} USDT · {o['status']}"
                             + (f" · {self.fmt_dt(datetime.fromtimestamp(o['created_ms'] / 1000, timezone.utc))}"))
            if not rows:
                lines.append("Заявок пока нет.")
            lines.append("\nБот сам находит перевод в блокчейне. Если подписчик заплатил после срока заявки или "
                         "не ту сумму — проверьте перевод в своём кошельке и подтвердите вручную: "
                         "/usdtok &lt;номер заявки&gt;")
            await m.answer("\n".join(lines))

        @r.message(Command("usdtok"))
        async def usdt_ok(m: Message, command: CommandObject):
            if not self.is_admin(m.from_user.id):
                return
            args = (command.args or "").split()
            o = await self.db.usdt_get(int(args[0])) if args and args[0].isdigit() else None
            if not o:
                await m.answer("Формат: /usdtok &lt;номер заявки&gt; — номер из /usdt")
                return
            if o["status"] not in ("pending", "expired"):
                await m.answer(f"Заявка #{o['id']} уже {o['status']}")
                return
            tx = args[1] if len(args) > 1 else f"manual:{o['id']}"
            if await self.usdt_grant(o, tx, int(time.time() * 1000)):
                await m.answer(f"✅ Заявка #{o['id']} подтверждена, подписчик {o['user_id']} получил автоторговлю.")
            else:
                await m.answer("Не получилось: этот перевод уже засчитан на другую заявку.")

        @r.message(Command("grantauto"))
        async def grant_auto(m: Message, command: CommandObject):
            if not self.is_admin(m.from_user.id):
                return
            try:
                uid, days = (int(x) for x in (command.args or "").split())
            except ValueError:
                await m.answer("Формат: /grantauto &lt;user_id&gt; &lt;дней&gt;")
                return
            if not await self.db.get_user(uid):
                await m.answer("Пользователь не найден (он должен нажать /start)")
                return
            until = await self.db.extend_autotrade(uid, days)
            await m.answer(f"🤖 {uid}: автоторговля до {self.fmt_dt(until)}")
            ulang = await self.lang_of(uid)
            await self._send(uid, lambda: self.bot.send_message(uid, t(ulang, "at_paid_ok", until=self.fmt_dt(until))), always=True)


        @r.message(Command("grant"))
        async def grant_cmd(m: Message, command: CommandObject):
            """Админ: доступ к платному боту без оплаты. /grant id [дней] (без дней — бессрочно)."""
            if not self.is_admin(m.from_user.id):
                return
            args = (command.args or "").split()
            if not args or not args[0].lstrip("-").isdigit() or (len(args) > 1 and not args[1].isdigit()):
                await m.answer("Формат: /grant &lt;user_id&gt; [дней]\nБез дней — бесплатно бессрочно. "
                               "Забрать доступ: /revoke &lt;user_id&gt;. Список: /access")
                return
            uid = int(args[0])
            if not await self.db.get_user(uid):
                await m.answer("Пользователь не найден (он должен нажать /start)")
                return
            days = int(args[1]) if len(args) > 1 else 36500
            until = await self.grant_access(uid, uid, days)
            await m.answer(f"🎁 {uid}: доступ к боту до {self.access_until_text('ru', until)}")

        @r.message(Command("revoke"))
        async def revoke_cmd(m: Message, command: CommandObject):
            if not self.is_admin(m.from_user.id):
                return
            arg = (command.args or "").strip()
            if not arg.lstrip("-").isdigit():
                await m.answer("Формат: /revoke &lt;user_id&gt;")
                return
            uid = int(arg)
            await self.db.set_access(uid, None)
            self._access.pop(uid, None)
            await m.answer(f"🔒 {uid}: доступ к боту закрыт (счета автоторговли отключатся, когда кончится их оплата)")

        @r.message(Command("access"))
        async def access_list(m: Message):
            if not self.is_admin(m.from_user.id):
                return
            t0 = now()
            rows = sorted(((u, d) for u, d in self._access.items() if d > t0), key=lambda x: x[1])
            head = (f"🔓 <b>Доступ к боту</b>: {self.access_price():g} USDT за {config.bot_access_days} дн."
                    if self.bot_paid() else "🔓 Бот бесплатный (BOT_PRICE_USD=0)")
            lines = []
            for uid, d in rows[:100]:
                u = await self.db.get_user(uid) or {}
                name = html.escape(u.get("first_name") or "—") + (f" @{html.escape(u['username'])}" if u.get("username") else "")
                lines.append(f"• {name} (id {uid}) — до {self.access_until_text('ru', d)}")
            await m.answer(head + f"\nС доступом: {len(rows)}\n\n" + ("\n".join(lines) or "пока никого")
                           + "\n\nДать бесплатно: /grant &lt;id&gt; [дней], забрать: /revoke &lt;id&gt;")

        @r.message(F.text.in_(variants("btn_chart")))
        @r.message(Command("chart"))
        async def chart_hint(m: Message):
            lang = await self.lang_of(m.from_user.id)
            if not config.chart_ai_daily or not chart_vision.available():
                await self.chart_off(m, lang)
                return
            extra = t(lang, "chart_hint_admin") if self.is_admin(m.from_user.id) else ""
            await m.answer(t(lang, "chart_hint", limit=config.chart_ai_daily) + extra)

        # скриншот графика: фото или картинка файлом (без сжатия)
        @r.message(F.chat.type == "private", F.photo | (F.document & F.document.mime_type.startswith("image/")))
        async def chart_photo(m: Message):
            await self.chart_review(m)

        # кнопки «Сигналы для проп-фирм», «Автоторговля», «FundedNext» — раньше обработчиков «ждём ввод»:
        # нажатие кнопки меню во время анкеты или подключения счёта открывает раздел, а не считается ответом
        self._register_propsig()
        self._register_autotrade()
        self._register_more()

        @r.message(CapitalStates.waiting, F.text, ~F.text.startswith("/"))
        async def capital_bad(m: Message):  # ждём капитал, а прислали не число и не кнопку меню
            await m.answer(t(await self.lang_of(m.from_user.id), "cap_bad"))

    def _register_more(self) -> None:
        """Деньги партнёрам, отзывы, пауза счёта при просадке."""
        r = self.router

        @r.callback_query(F.data.startswith("refm:"))
        async def refm_cb(c: CallbackQuery):
            uid, parts = c.from_user.id, c.data.split(":")
            if parts[1] == "req":
                await c.answer()
                await c.message.answer(await self.refm_request(uid, await self.lang_of(uid)))
            elif parts[1] in ("send", "done", "no") and len(parts) > 2 and parts[2].isdigit() and self.is_admin(uid):
                await c.answer()
                res = await self.refm_finish(int(parts[2]), parts[1])
                if res.startswith(("✅", "❌")):
                    try:
                        await c.message.edit_reply_markup(reply_markup=None)
                    except Exception:  # noqa: BLE001
                        pass
                await c.message.answer(res)
            else:
                await c.answer()

        @r.callback_query(F.data.startswith("acw:"))
        async def acw_cb(c: CallbackQuery):
            uid, lang, parts = c.from_user.id, await self.lang_of(c.from_user.id), c.data.split(":")
            if len(parts) < 3 or not parts[2].isdigit():
                await c.answer()
                return
            if parts[1] == "go" and await self.dd_resume(uid, int(parts[2])):
                await c.answer()
                await c.message.answer(t(lang, "at_dd_resumed"))
            elif parts[1] == "keep":
                await c.answer()
                await c.message.answer(t(lang, "at_dd_kept"))
            else:
                await c.answer()
                return
            try:
                await c.message.edit_reply_markup(reply_markup=None)
            except Exception:  # noqa: BLE001
                pass

        @r.message(Command("refpays"))
        async def refpays_cmd(m: Message):
            """Админ: последние заявки партнёров на выплату."""
            if not self.is_admin(m.from_user.id):
                return
            rows = await self.db.ref_payouts(n=20)
            lines = [f"💸 <b>Выплаты партнёрам</b> ({config.ref_commission_pct:g} % от оплат друзей)"]
            for p in rows:
                lines.append(f"#{p['id']} · id {p['ref_id']} · {fmt_cents(p['cents'])} USDT · {p['status']}"
                             + (f" · {html.escape(p['note'] or '')}" if p.get("note") else ""))
            if not rows:
                lines.append("Заявок пока нет.")
            await m.answer("\n".join(lines))

        self._register_reviews()

    @staticmethod
    async def _drop_kb(c: CallbackQuery) -> None:
        try:
            await c.message.edit_reply_markup(reply_markup=None)
        except Exception:  # noqa: BLE001
            pass

    def _register_reviews(self) -> None:
        """Отзывы подписчиков: оценка ⭐, пара слов, одобрение админа, /reviews."""
        r = self.router

        @r.callback_query(F.data.startswith("rv:"))
        async def rv_cb(c: CallbackQuery, state: FSMContext):
            uid, lang, parts = c.from_user.id, await self.lang_of(c.from_user.id), c.data.split(":")
            act = parts[1] if len(parts) > 1 else ""
            arg = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            await c.answer()
            if act == "s" and 1 <= arg <= 5:
                rid = await self.db.add_review(uid, arg)
                await state.set_state(ReviewStates.text)
                await state.update_data(rid=rid)
                await self._drop_kb(c)
                await c.message.answer(t(lang, "rv_ask_text" if arg >= 4 else "rv_ask_fix"),
                                       reply_markup=InlineKeyboardMarkup(inline_keyboard=[[_btn(t(lang, "rv_btn_skip"), f"rv:skip:{rid}")]]))
            elif act == "later":
                await self._drop_kb(c)
            elif act == "skip" and arg:
                await state.clear()
                await self._drop_kb(c)
                await self.review_done(uid, arg, "")
                await c.message.answer(t(lang, "rv_thanks"))
            elif act in ("pub", "hide") and arg and self.is_admin(uid):
                res = await self.review_decide(arg, act == "pub")
                await self._drop_kb(c)
                await c.message.answer(res)

        @r.message(ReviewStates.text, F.text, ~F.text.startswith("/"), ~F.text.in_(MENU_TEXTS))
        async def rv_text(m: Message, state: FSMContext):
            rid = (await state.get_data()).get("rid")
            await state.clear()
            if rid:
                await self.review_done(m.from_user.id, int(rid), m.text.strip()[:500])
            await m.answer(t(await self.lang_of(m.from_user.id), "rv_thanks"))

        @r.message(Command("reviews"))
        async def rv_list(m: Message):
            await m.answer(await self.reviews_text(await self.lang_of(m.from_user.id)))

    def _register_autotrade(self) -> None:
        r = self.router

        @r.message(F.text.in_(variants("btn_fundednext")))
        @r.message(Command("fundednext"))
        async def fundednext_cmd(m: Message, state: FSMContext):
            """Отдельный раздел FundedNext: подключённый проп-счёт — его состояние, иначе — как подключить."""
            await state.clear()
            uid, lang = m.from_user.id, await self.lang_of(m.from_user.id)
            if not self.autotrader:
                await m.answer(t(lang, "at_unavailable"))
                return
            if any(a.get("prop_plan") for a in await self.db.user_accounts(uid)):
                await self.autotrade_menu(m.chat.id, uid, lang)   # подключённые проп-счета и их лимиты
            await self.prop_intro(m.chat.id, lang)

        @r.message(F.text.in_(variants("btn_auto")))
        @r.message(Command("autotrade"))
        async def autotrade_cmd(m: Message, state: FSMContext, command: CommandObject | None = None):
            arg = (command.args or "").strip().lower() if command else ""
            if arg and self.is_admin(m.from_user.id):
                if arg in ("off", "on"):
                    await self.db.set_kv("autotrade_off", "1" if arg == "off" else "0")
                    await m.answer("⛔️ Автоторговля остановлена у всех: новые сделки не открываются"
                                   if arg == "off" else "✅ Автоторговля включена")
                    return
                if arg == "test":
                    if not self.autotrader:
                        await m.answer("Нет METAAPI_TOKEN в .env")
                        return
                    await m.answer("🧪 Открываю тестовую сделку BUY минимальным лотом на вашем счёте "
                                   "(SL/TP ±$10), через 5 секунд закрою…")
                    res, closed = await self.autotrader.test_trade(m.from_user.id)
                    if not res.ok:
                        await m.answer(f"❌ Сделка не открылась:\n<code>{html.escape(res.error)}</code>")
                        return
                    text = (f"✅ Открыта: {html.escape(res.symbol)} BUY {res.volume:.2f} лота по {res.price:.2f}, "
                            f"SL {res.sl:.2f}, TP {res.tp:.2f}")
                    if closed and closed.ok:
                        pnl = "" if closed.profit is None else f", результат {closed.profit:+.2f} {closed.currency}"
                        text += f"\n✅ Закрыта{pnl}"
                    else:
                        err = closed.error if closed else "нет записи о сделке"
                        text += f"\n❌ Не закрылась, закройте вручную в MT5: <code>{html.escape(err)}</code>"
                    await m.answer(text)
                    return
                if arg == "invite":
                    if not self.autotrader:
                        await m.answer("Нет METAAPI_TOKEN в .env")
                        return
                    uids = await self.db.not_asked_autotrade()
                    langs = await self.db.user_langs()
                    n = 0
                    for u in uids:
                        lang = norm(langs.get(u))
                        n += await self._send(u, lambda u=u, lang=lang: self.ask_autotrade(u, u, lang))
                        await asyncio.sleep(0.04)
                    await m.answer(f"🤖 Вопрос про автоторговлю отправлен: {n} из {len(uids)}")
                    return
            await state.clear()
            await self.autotrade_menu(m.chat.id, m.from_user.id, await self.lang_of(m.from_user.id))

        @r.callback_query(F.data.startswith("at:"))
        async def autotrade_cb(c: CallbackQuery, state: FSMContext):
            parts = c.data.split(":")
            action, arg = parts[1], (parts[2] if len(parts) > 2 else "")
            uid, chat = c.from_user.id, c.message.chat.id
            lang = await self.lang_of(uid)
            await c.answer()
            if not self.autotrader:
                await c.message.answer(t(lang, "at_unavailable"))
                return
            if action not in ("menu", "no", "cancel"):
                try:  # кнопки прошлого шага убираем, чтобы не нажимали дважды
                    await c.message.edit_reply_markup(reply_markup=None)
                except Exception:  # noqa: BLE001
                    pass
            if action == "menu":
                await state.clear()
                await self.autotrade_menu(chat, uid, lang)
            elif action == "no":
                try:
                    await c.message.edit_reply_markup(reply_markup=None)
                except Exception:  # noqa: BLE001
                    pass
                await c.message.answer(t(lang, "at_declined_ok"))
            elif action == "cancel":
                await state.clear()
                try:
                    await c.message.edit_reply_markup(reply_markup=None)
                except Exception:  # noqa: BLE001
                    pass
                await c.message.answer(t(lang, "cancelled"), reply_markup=menu(lang, uid))
            elif action == "yes":
                if not await self.can_connect(uid):   # каждый новый счёт: сначала оплата, потом подключение
                    await self.ask_payment(chat, uid, lang, "real")
                    return
                if uid in self._connecting:
                    await c.message.answer(t(lang, "at_busy"))
                    return
                await self.show_risks(chat, lang, uid)
            elif action == "risk":   # выбрать риск на сделку для счёта
                acc = await self.db.get_account(int(arg)) if arg.isdigit() else None
                if acc and acc["user_id"] == uid and acc.get("prop_plan") not in pr.PLANS:
                    await self.risk_menu(chat, lang, acc)
            elif action == "boost":   # «🚀 Разгон»: одна кнопка включает и выключает
                acc = await self.db.get_account(int(arg)) if arg.isdigit() else None
                if acc and acc["user_id"] == uid and acc.get("prop_plan") not in pr.PLANS and config.boost_risk_pct > 0:
                    await self.boost_toggle(chat, lang, acc)
                    await self.autotrade_menu(chat, uid, lang)
            elif action == "setrisk" and len(parts) > 3:
                acc = await self.db.get_account(int(arg)) if arg.isdigit() else None
                try:
                    pct = float(parts[3])
                except ValueError:
                    pct = 0.0
                ok = any(abs(pct - p) < 1e-9 for p in config.autotrade_risk_choices)
                if acc and acc["user_id"] == uid and acc.get("prop_plan") not in pr.PLANS and ok:
                    await self.db.set_account_risk(acc["id"], pct)
                    note = t(lang, "at_risk_high_note") if pct > config.autotrade_risk_pct else ""
                    await c.message.answer(t(lang, "at_risk_set", login=html.escape(acc["login"]), risk=f"{pct:g}",
                                             name=self.risk_name(lang, pct)) + note)
                    await self.autotrade_menu(chat, uid, lang)
            elif action == "pay":   # продлить конкретный счёт
                acc = await self.db.get_account(int(arg)) if arg.isdigit() else None
                if acc and acc["user_id"] == uid:
                    await self.send_auto_invoice(chat, lang, acc)
                else:
                    await self.ask_payment(chat, uid, lang, "real")
            elif action == "agree":
                await state.clear()
                await c.message.answer(t(lang, "at_platform"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [_btn("MetaTrader 5", "at:pf:mt5"), _btn("MetaTrader 4", "at:pf:mt4")],
                    [_btn(t(lang, "btn_cancel"), "at:cancel")]]))
            elif action == "pf" and arg in ("mt4", "mt5"):
                await state.update_data(platform=arg)
                if (await state.get_data()).get("prop_plan"):   # проп-счёт: сразу серверы FundedNext
                    await self.show_servers(chat, lang, state, "FundedNext")
                else:
                    await c.message.answer(t(lang, "at_broker"), reply_markup=broker_kb(lang))
            elif action == "prop":
                await state.clear()
                await self.prop_intro(chat, lang)
            elif action == "pplan":
                if not await self.can_connect(uid):   # каждый новый счёт: сначала оплата, потом подключение
                    await self.ask_payment(chat, uid, lang, "prop")
                    return
                if uid in self._connecting:
                    await c.message.answer(t(lang, "at_busy"))
                    return
                await state.clear()
                await self.prop_plan_ask(chat, lang)
            elif action == "pp" and arg in pr.PLANS:
                plan = pr.PLANS[arg]
                await state.update_data(prop_plan=arg)
                if len(plan.stages) == 1:   # Instant — сразу финансируемый
                    await state.update_data(prop_stage=plan.stages[0])
                    await self.prop_ask_size(c.message, lang, arg)
                else:
                    await c.message.answer(t(lang, "prop_stage_ask", plan=plan.name),
                                           reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                                               *[[_btn(self.stage_name(lang, st), f"at:ps:{st}")] for st in plan.stages],
                                               [_btn(t(lang, "btn_cancel"), "at:cancel")]]))
            elif action == "ps":
                plan_key = (await state.get_data()).get("prop_plan")
                if plan_key in pr.PLANS and arg in pr.PLANS[plan_key].stages:
                    await state.update_data(prop_stage=arg)
                    await self.prop_ask_size(c.message, lang, plan_key)
            elif action == "pz" and arg.isdigit():
                data = await state.get_data()
                plan_key, stage = data.get("prop_plan"), data.get("prop_stage")
                if plan_key in pr.PLANS and int(arg) in pr.PLANS[plan_key].sizes and stage:
                    await state.update_data(prop_size=int(arg))
                    await self.prop_rules(chat, lang, plan_key, stage, int(arg))
            elif action == "pagree":
                if not (await state.get_data()).get("prop_size"):
                    await c.message.answer(t(lang, "cancelled"), reply_markup=menu(lang, uid))
                    return
                await c.message.answer(t(lang, "at_platform"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [_btn("MetaTrader 5", "at:pf:mt5"), _btn("MetaTrader 4", "at:pf:mt4")],
                    [_btn(t(lang, "btn_cancel"), "at:cancel")]]))
            elif action == "pnext":   # этап пройден — подключаем счёт следующего этапа
                raw = await self.db.get_kv(f"prop_next:{uid}")
                nxt = json.loads(raw) if raw else None
                if not nxt or nxt.get("plan") not in pr.PLANS or not nxt.get("stage"):
                    await self.prop_intro(chat, lang)
                    return
                paid = nxt.get("paid_until")   # оплаченные дни прошлого этапа переходят на новый счёт
                still_paid = bool(paid) and (self.db.paid_until({"paid_until": paid}) or now()) > now()
                if not still_paid and not await self.can_connect(uid):
                    await self.ask_payment(chat, uid, lang, "pnext")
                    return
                await state.clear()
                await state.update_data(prop_plan=nxt["plan"], prop_stage=nxt["stage"],
                                        prop_size=nxt["size"], platform=nxt.get("platform") or "mt5",
                                        prop_paid_until=paid if still_paid else None)
                await c.message.answer(t(lang, "prop_next_login", stage=self.stage_name(lang, nxt["stage"]),
                                         plan=pr.PLANS[nxt["plan"]].name,
                                         size=f"{float(nxt['size']):,.0f}".replace(",", " ")))
                await self.show_servers(chat, lang, state, "FundedNext")
            elif action == "br":
                if arg == "other":
                    await state.set_state(AutoStates.broker_name)
                    await c.message.answer(t(lang, "at_broker_name"))
                elif arg.isdigit() and int(arg) < len(BROKERS):
                    await self.show_servers(chat, lang, state, BROKERS[int(arg)][1])
            elif action == "sv":
                servers = (await state.get_data()).get("servers") or []
                if arg == "manual":
                    await state.set_state(AutoStates.server)
                    await c.message.answer(t(lang, "at_server_manual"))
                elif arg.isdigit() and int(arg) < len(servers):
                    await self.ask_login(chat, lang, state, servers[int(arg)])
            elif action in ("pause", "resume", "disc"):   # кнопки конкретного счёта
                acc = await self.db.get_account(int(arg)) if arg.isdigit() else None
                if not acc or acc["user_id"] != uid:
                    await self.autotrade_menu(chat, uid, lang)
                    return
                if action == "disc":
                    await self.autotrader.disconnect(acc["id"])
                    await c.message.answer(t(lang, "at_acc_prefix", login=acc["login"]) + t(lang, "at_disconnected"),
                                           reply_markup=menu(lang, uid))
                    return
                await self.db.set_trade_enabled(acc["id"], action == "resume")
                if action == "resume":   # снять остановку проп-счёта у лимита (у лимита бот остановит снова)
                    await self.db.update_prop_state(acc["id"], prop_halt="")
                await c.message.answer(t(lang, "at_acc_prefix", login=acc["login"])
                                       + t(lang, "at_resumed_ok" if action == "resume" else "at_paused_ok"))

        not_cmd = ~F.text.startswith("/")

        @r.message(AutoStates.broker_name, F.text, not_cmd)
        async def broker_typed(m: Message, state: FSMContext):
            await self.show_servers(m.chat.id, await self.lang_of(m.from_user.id), state, m.text.strip()[:40])

        @r.message(AutoStates.server, F.text, not_cmd)
        async def server_typed(m: Message, state: FSMContext):
            await self.ask_login(m.chat.id, await self.lang_of(m.from_user.id), state, m.text.strip()[:80])

        @r.message(AutoStates.login, F.text, not_cmd)
        async def login_typed(m: Message, state: FSMContext):
            lang = await self.lang_of(m.from_user.id)
            login = m.text.strip()
            if not login.isdigit() or len(login) > 20:
                await m.answer(t(lang, "at_login_bad"))
                return
            await state.update_data(login=login)
            await state.set_state(AutoStates.password)
            # админ может подключить счёт только для цен — ему подходит и инвесторский пароль
            await m.answer(t(lang, "at_password_admin" if self.is_admin(m.from_user.id) else "at_password"))

        @r.message(AutoStates.password, F.text, not_cmd)
        async def password_typed(m: Message, state: FSMContext):
            uid, lang = m.from_user.id, await self.lang_of(m.from_user.id)
            password = m.text.strip()
            data = await state.get_data()
            await state.clear()   # в памяти бота пароль не остаётся
            try:
                await m.delete()  # и в чате тоже
            except Exception:  # noqa: BLE001
                log.warning("could not delete password message of %s", uid)
            platform, server, login = data.get("platform") or "mt5", data.get("server"), data.get("login")
            if not server or not login:
                await m.answer(t(lang, "cancelled"), reply_markup=menu(lang, uid))
                return
            if uid in self._connecting:
                await m.answer(t(lang, "at_busy"))
                return
            self._connecting.add(uid)
            await m.answer(t(lang, "at_connecting", login=login, server=html.escape(server)))
            prop = ({"plan": data["prop_plan"], "stage": data.get("prop_stage") or "funded",
                     "size": float(data["prop_size"])}
                    if data.get("prop_plan") in pr.PLANS and data.get("prop_size") else None)
            self.spawn(self.run_connect(m.chat.id, uid, lang, platform, server, login, password, prop,
                                        data.get("prop_paid_until") if prop else None))

    # ── фоновые задачи ───────────────────────────────────────────────────────
    def _register_propsig(self) -> None:
        r = self.router

        async def size_chosen(chat_id: int, uid: int, state: FSMContext, size: float) -> None:
            data = await state.get_data()
            await state.clear()
            lang = await self.lang_of(uid)
            plan, stage = data.get("ps_plan"), data.get("ps_stage")
            if plan not in pr.PLANS or stage not in pr.PLANS[plan].stages:
                await self.propsig_menu(chat_id, uid, lang)
                return
            await self.db.save_prop_sub(uid, plan, stage, size)
            log.info("prop signals: user %s %s %s $%s", uid, plan, stage, size)
            await self.bot.send_message(chat_id, t(lang, "ps_only_ask"), reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[_btn(t(lang, "btn_ps_only"), "ps:only:1")],
                                 [_btn(t(lang, "btn_ps_both"), "ps:only:0")]]))

        @r.message(F.text.in_(variants("btn_propsig")))
        @r.message(Command("propsignals"))
        async def propsig_cmd(m: Message, state: FSMContext):
            await state.clear()
            await self.propsig_menu(m.chat.id, m.from_user.id, await self.lang_of(m.from_user.id))

        @r.callback_query(F.data.startswith("ps:"))
        async def propsig_cb(c: CallbackQuery, state: FSMContext):
            uid, chat = c.from_user.id, c.message.chat.id
            lang = await self.lang_of(uid)
            parts = c.data.split(":")
            act = parts[1]
            await c.answer()
            if act == "start":
                await state.clear()
                await c.message.answer(t(lang, "ps_plan_ask"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [_btn(p.name, f"ps:pl:{k}")] for k, p in pr.PLANS.items()]))
            elif act == "pl" and len(parts) > 2 and parts[2] in pr.PLANS:
                plan = pr.PLANS[parts[2]]
                await state.update_data(ps_plan=parts[2])
                await c.message.edit_text(t(lang, "ps_stage_ask", plan=plan.name), reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[_btn(self.stage_name(lang, st), f"ps:st:{st}")] for st in plan.stages]))
            elif act == "st" and len(parts) > 2:
                await state.update_data(ps_stage=parts[2])
                await state.set_state(PropSigStates.size)
                btns = [_btn(f"${x // 1000}K", f"ps:sz:{x}") for x in ps.SIZE_PRESETS]
                await c.message.edit_text(t(lang, "ps_size_ask"), reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[btns[i:i + 3] for i in range(0, len(btns), 3)]))
            elif act == "sz" and len(parts) > 2:
                try:
                    await c.message.edit_reply_markup(reply_markup=None)
                except Exception:  # noqa: BLE001
                    pass
                await size_chosen(chat, uid, state, float(parts[2]))
            elif act == "only" and len(parts) > 2:
                only = parts[2] == "1"
                await self.db.update_prop_sub(uid, only_prop=int(only))
                try:
                    await c.message.edit_reply_markup(reply_markup=None)
                except Exception:  # noqa: BLE001
                    pass
                await self.propsig_menu(chat, uid, lang,
                                        head=t(lang, "ps_saved", mode=t(lang, "ps_mode_only" if only else "ps_mode_both")))
            elif act in ("o0", "o1"):
                await self.db.update_prop_sub(uid, only_prop=int(act == "o1"))
                await self.propsig_menu(chat, uid, lang)
            elif act == "bal":
                await state.set_state(PropSigStates.balance)
                await c.message.answer(t(lang, "ps_balance_ask"))
            elif act == "off":
                await self.db.update_prop_sub(uid, enabled=0)
                await c.message.answer(t(lang, "ps_off"))
            elif act == "next":
                sub = await self.db.get_prop_sub(uid)
                nxt = pr.next_stage(ps.acc_view(sub)) if sub else None
                if not nxt:
                    return
                await self.db.save_prop_sub(uid, sub["plan"], nxt, float(sub["size"]))
                try:
                    await c.message.edit_reply_markup(reply_markup=None)
                except Exception:  # noqa: BLE001
                    pass
                await self.propsig_menu(chat, uid, lang, head=t(lang, "ps_next_done", stage=self.stage_name(lang, nxt)))

        @r.message(PropSigStates.size, F.text, ~F.text.startswith("/"), ~F.text.in_(MENU_TEXTS))
        async def propsig_size_typed(m: Message, state: FSMContext):
            v = parse_capital(m.text)
            if v is None or not ps.MIN_SIZE <= v <= ps.MAX_SIZE:
                await m.answer(t(await self.lang_of(m.from_user.id), "ps_size_bad"))
                return
            await size_chosen(m.chat.id, m.from_user.id, state, v)

        @r.message(PropSigStates.balance, F.text, ~F.text.startswith("/"), ~F.text.in_(MENU_TEXTS))
        async def propsig_balance_typed(m: Message, state: FSMContext):
            uid = m.from_user.id
            lang = await self.lang_of(uid)
            v = parse_capital(m.text)
            if v is None:
                await m.answer(t(lang, "ps_size_bad"))
                return
            await state.clear()
            sub = await self.db.get_prop_sub(uid)
            if not sub:
                await self.propsig_menu(m.chat.id, uid, lang)
                return
            await self.db.update_prop_sub(uid, balance=round(v, 2), peak=max(float(sub.get("peak") or 0), v),
                                          enabled=1)
            await self.propsig_menu(m.chat.id, uid, lang, head=t(lang, "ps_balance_set"))

        @r.callback_query(F.data.startswith("psig:"))
        async def propsig_decision(c: CallbackQuery):
            _, choice, sid = c.data.split(":")
            sid, uid = int(sid), c.from_user.id
            lang = await self.lang_of(uid)
            tr = await self.db.get_prop_trade(sid, uid)
            if not tr or tr["status"] != "open":
                await c.answer(t(lang, "sig_already_closed"), show_alert=True)
                return
            await self.db.set_prop_declined(sid, uid, choice == "dec")
            await c.answer()
            await c.message.answer(t(lang, "ps_declined" if choice == "dec" else "ps_accepted", id=sid))
            try:
                await c.message.edit_reply_markup(reply_markup=None)
            except Exception:  # noqa: BLE001
                pass

    async def ai_status_loop(self, every: float = 60) -> None:
        """ИИ выключился из-за пустого баланса Anthropic — один раз пишем админу; раз в час пробный запрос,
        после пополнения ИИ включается сам и админу приходит сообщение. Состояние переживает перезапуск (kv)."""
        while True:
            try:
                await self.ai_status_step()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.exception("ai status loop")
            await asyncio.sleep(every)

    async def ai_status_step(self, probe_every: float = 3600) -> None:
        """Один проход ai_status_loop: пробный запрос, если пора, и сообщение админу о смене состояния."""
        last_probe = getattr(self, "_ai_probe_at", None)
        announced = await self.db.get_kv("ai_off") == "1"
        if last_probe is None:   # первый проход после запуска
            last_probe = 0.0
            if announced:
                ai_status.mark_off("до перезапуска бота")   # баланс был пуст — сначала проверим пробным запросом
        if not ai_status.enabled() and time.time() - last_probe >= probe_every:
            last_probe = time.time()
            await ai_status.probe(config.anthropic_model)
        self._ai_probe_at = last_probe
        if not ai_status.enabled() and not announced:
            await self.db.set_kv("ai_off", "1")
            await self.tell_admins(
                "⚠️ <b>ИИ выключен: на счёте Anthropic закончились деньги.</b>\n\n"
                "Пока баланс пустой, кнопка «Разбор графика» спрятана у подписчиков, ИИ-новости и ИИ-мозг "
                "пропускаются, сигналы и автоторговля работают как обычно.\n\n"
                "Пополните баланс на console.anthropic.com (Plans &amp; Billing). Бот проверяет раз в час "
                "и включит всё сам.")
        elif ai_status.enabled() and announced:
            await self.db.set_kv("ai_off", "0")
            await self.tell_admins("✅ <b>ИИ снова работает</b> — баланс Anthropic пополнен. "
                                   "«Разбор графика», ИИ-новости и ИИ-мозг включены.")

    async def tell_admins(self, text: str, **kw) -> None:
        """Сообщение всем админам (не зависит от ADMIN_ALERTS)."""
        for a in config.admin_ids:
            await self._send(a, lambda a=a: self.bot.send_message(a, text, **kw))

    async def notify_admins(self, text: str, **kw) -> None:
        if not config.admin_alerts:
            return
        for a in config.admin_ids:
            await self._send(a, lambda a=a: self.bot.send_message(a, text, **kw))

    async def health_loop(self, every: float = 10) -> None:
        """Админам: ошибки из логов, долгий сбой проверки рынка, работа на запасной цене."""
        stall = Watch(config.alert_stall_min * 60)
        backup_price = Watch(config.alert_stall_min * 60)
        tg = Watch(config.alert_tg_min * 60)
        tg_since = 0.0
        while True:
            try:
                if self.alerts:
                    for text in self.alerts.take():
                        await self.notify_admins("⚠️ <b>Ошибка в боте</b>\n<code>" + html.escape(text) + "</code>")
                if self.alerts:
                    down = self.alerts.net_down()
                    if down and tg.bad_since is None:
                        tg_since = time.monotonic()
                    if tg.update(down) == "up":   # пока связи нет, сообщение всё равно не дойдёт — пишем после
                        mins = (time.monotonic() - tg_since) / 60
                        await self.notify_admins(
                            f"⚠️ <b>Связи с Telegram не было около {mins:.0f} мин</b>, бот в это время не отвечал.\n"
                            "Сейчас связь вернулась. Если это повторяется часто, хостинг режет Telegram: "
                            "укажите прокси в TELEGRAM_PROXY в .env.\n"
                            f"Ошибка: <code>{html.escape(self.alerts.net_error[:300])}</code>")
                now = pd.Timestamp.now(tz="UTC")
                idle = time.monotonic() - self.engine.last_ok
                stage, stage_for = self.engine.stage, time.monotonic() - self.engine.stage_since
                ev = stall.update(market_open(now) and market_stalled(idle, config.check_interval, stage, stage_for))
                if ev == "down":
                    await self.notify_admins(
                        f"⛔️ <b>Бот не может проверить рынок уже {idle / 60:.0f} мин</b>\nСигналы сейчас не приходят.\n"
                        f"<code>{html.escape(stall_reason(self.engine.last_error, stage, stage_for))}</code>")
                elif ev == "up":
                    await self.notify_admins("✅ Проверка рынка снова работает, сигналы идут.")
                on_backup = bool(getattr(self.provider, "on_backup", False))
                # пока админ подключает счёт (старый уже отключён, новый ещё нет), предупреждать не о чем
                connecting = any(a in self._connecting for a in config.admin_ids)
                ev = backup_price.update(market_open(now) and on_backup and not connecting)
                if ev == "down":
                    raw = getattr(self.provider, "last_error", "") or "—"
                    if "no market data account" in raw:
                        await self.notify_admins(
                            "ℹ️ <b>Счёт для цен не подключён</b>, бот берёт запасную цену.\n"
                            "Подключите счёт в 🤖 Автоторговля (для цен подходит инвесторский пароль).")
                    else:
                        await self.notify_admins(
                            "⚠️ <b>Цена брокера (MetaApi) не приходит</b>, бот берёт запасную цену с поправкой.\n"
                            f"Ошибка: <code>{html.escape(raw)}</code>\nПроверьте счёт админа в 🤖 Автоторговля и /feed.")
                elif ev == "up":
                    await self.notify_admins("✅ Цена брокера снова приходит.")
            except Exception:  # noqa: BLE001
                log.warning("health loop", exc_info=True)
            await asyncio.sleep(every)

    def watchdog_state(self) -> tuple[bool, str]:
        """(всё ли хорошо, причина беды) — для внешнего сторожа."""
        if self.alerts and self.alerts.net_down():
            return False, "no connection to Telegram: " + (self.alerts.net_error or "")[:300]
        idle = time.monotonic() - self.engine.last_ok
        stage, stage_for = self.engine.stage, time.monotonic() - self.engine.stage_since
        if (market_open(pd.Timestamp.now(tz="UTC")) and idle > config.alert_stall_min * 60
                and market_stalled(idle, config.check_interval, stage, stage_for)):
            return False, f"market not checked for {idle / 60:.0f} min: " + stall_reason(self.engine.last_error, stage, stage_for)
        return True, ""

    async def watchdog_ping(self) -> bool:
        ok, reason = self.watchdog_state()
        done = await health.ping(config.healthcheck_url, ok, reason)
        if done and await self.db.get_kv("hc_url") != config.healthcheck_url:   # первая отметка — админу
            await self.db.set_kv("hc_url", config.healthcheck_url)
            await self.notify_admins("🐶 <b>Внешний сторож подключён.</b> Если сервер или бот перестанут отвечать, "
                                     "сервис сторожа сам пришлёт вам сообщение.")
        return done

    async def watchdog_loop(self) -> None:
        while config.healthcheck_url:
            try:
                await self.watchdog_ping()
            except Exception:  # noqa: BLE001
                log.warning("watchdog", exc_info=True)
            await asyncio.sleep(max(30, config.healthcheck_sec))

    async def backup(self, now: pd.Timestamp | None = None) -> bool:
        """Раз в день в BACKUP_TIME (местное время): копия базы в backups и файлом админам."""
        at = parse_hhmm(config.backup_time)
        now = now or pd.Timestamp.now(tz="UTC")
        local = now.tz_convert(config.display_tz)
        if at is None or local < local.normalize() + at:
            return False
        key = f"backup:{local:%Y-%m-%d}"
        if await self.db.get_kv(key):
            return False
        await self.db.set_kv(key, "1")
        path = await asyncio.to_thread(backup_db, config.db_path, config.backup_keep, local.to_pydatetime())
        log.info("database backup: %s", path)
        if config.backup_to_admin:
            data, name = path.read_bytes(), path.name
            if len(data) > TG_FILE_LIMIT:   # больше 50 МБ Telegram не примет — шлём сжатую
                import gzip
                data, name = gzip.compress(data, 6), name + ".gz"
            if len(data) > TG_FILE_LIMIT:
                await self.notify_admins(f"💾 Копия базы за {local:%d.%m.%Y} сохранена в botdata/backups, "
                                         "но не влезает в Telegram. Для сверки сделок — /exportdb.")
                return True
            for a in config.admin_ids:
                await self._send(a, lambda a=a: self.bot.send_document(
                    a, BufferedInputFile(data, name), disable_notification=True,
                    caption=f"💾 Копия базы бота за {local:%d.%m.%Y}. Восстановить: положить файл "
                            f"(распаковав .gz) вместо botdata/{Path(config.db_path).name} и перезапустить бота."))
        return True

    async def video_check_loop(self) -> None:
        """Раз в сутки проверяет видеокурс через YouTube oEmbed и прячет удалённые видео."""
        import aiohttp
        while True:
            try:
                async with aiohttp.ClientSession() as s:
                    gone = await vc.check_videos(s)
                if gone:
                    log.warning("video course: hidden missing videos %s", sorted(gone))
            except Exception:  # noqa: BLE001
                log.exception("video course check failed")
            await asyncio.sleep(86400)

    async def backup_loop(self) -> None:
        while True:
            try:
                await self.backup()
            except Exception:  # noqa: BLE001
                log.exception("database backup failed")
            await asyncio.sleep(300)

    async def weekly_report(self, now: pd.Timestamp | None = None) -> bool:
        """В воскресенье в WEEKLY_REPORT (местное время) — итоги недели всем: картинка и текст, у кого был лот —
        его результат в $."""
        at = parse_hhmm(config.weekly_report)
        now = now or pd.Timestamp.now(tz="UTC")
        local = now.tz_convert(config.display_tz)
        if at is None or local.weekday() != 6 or local < local.normalize() + at:
            return False
        key = f"weekly:{local:%Y-%m-%d}"
        if await self.db.get_kv(key):
            return False
        await self.db.set_kv(key, "1")
        start = (local.normalize() - pd.Timedelta(days=6))   # понедельник 00:00
        rows = await self.db.signals_between(start.to_pydatetime(), now.to_pydatetime())
        span = dict(start=f"{start:%d.%m}", end=f"{local:%d.%m}")
        res = {r["id"]: signal_pips(r) for r in rows}
        closed = [r for r in rows if r["status"] in WIN + ("sl", "news") and res[r["id"]] is not None]
        win = [r for r in closed if res[r["id"]] > 0]
        sl = [r for r in rows if r["status"] == "sl"]
        n_open = sum(1 for r in rows if r["status"] == "open")
        total = sum(res[r["id"]] for r in closed)
        best = max(win, key=lambda r: res[r["id"]], default=None)

        def text(lang: str) -> str:
            if not rows:
                return t(lang, "weekly_none", **span)
            out = t(lang, "weekly_head", n=len(rows), win=len(win), sl=len(sl), **span,
                    open=t(lang, "weekly_open", n=n_open) if n_open else "",
                    wr=f"{100 * len(win) / len(closed):.0f}%" if closed else "—", pips=f"{total:+.0f}")
            if best:
                out += t(lang, "weekly_best", id=best["id"], side="BUY" if best["direction"] == 1 else "SELL",
                         pips=f"{res[best['id']]:.0f}")
            return out

        pnl: dict[int, float] = {}
        for x in await self.db.lots_between(start.to_pydatetime(), now.to_pydatetime()):
            v = res.get(x["signal_id"])
            if v is not None:
                pnl[x["user_id"]] = pnl.get(x["user_id"], 0.0) + money(x["lot"], abs(v)) * (1 if v >= 0 else -1)
        real: dict[int, list[dict]] = {}   # автоторговля: настоящий итог счетов у брокера за неделю
        if self.autotrader:
            try:
                await self.autotrader.sync_results()
            except Exception:  # noqa: BLE001
                log.warning("sync results before weekly report", exc_info=True)
        for r in await self.db.auto_results(since=start.to_pydatetime()):
            real.setdefault(r["user_id"], []).append(r)
        images: dict[str, bytes] = {}
        if rows:
            for lang in LANGS:
                try:
                    images[lang] = await asyncio.to_thread(render_stats, list(reversed(rows)), lang,
                                                           config.display_tz, PIP, 10, t(lang, "weekly_title"))
                except Exception:  # noqa: BLE001
                    log.warning("weekly chart", exc_info=True)
        langs = await self.db.user_langs()

        def make(u: int):
            lang = norm(langs.get(u))
            body = text(lang)
            if u in pnl:
                v = pnl[u]
                body += t(lang, "weekly_lot", pnl=f"{'+' if v >= 0 else '−'}${fmt_usd(abs(v))}")
            if u in real:
                rs = summarize_results(real[u])
                body += t(lang, "at_week_real", pnl=fmt_pnl(rs["pnl"]), n=rs["n"], win=rs["win"])
            if lang in images:
                return self.bot.send_photo(u, BufferedInputFile(images[lang], "week.png"), caption=body)
            return self.bot.send_message(u, body)

        async def chan_week(cid, lang):
            body = text(lang) + await self.chan_cta(lang)
            if lang in images:
                return await self.bot.send_photo(cid, BufferedInputFile(images[lang], "week.png"), caption=body)
            return await self.bot.send_message(cid, body)
        await self.to_channel(chan_week)
        only_prop = await self.ps_only_uids()   # отчёт по обычным сигналам — не тем, кто их отключил
        n = await self.broadcast([u for u in await self.db.all_user_ids() if u not in only_prop], make)
        log.info("weekly report sent to %s users", n)
        return True

    async def weekly_report_loop(self) -> None:
        while True:
            try:
                await self.weekly_report()
            except Exception:  # noqa: BLE001
                log.exception("weekly report failed")
            await asyncio.sleep(120)

    async def daily_report(self, now: pd.Timestamp | None = None) -> bool:
        """Итоги торгового дня, когда рынок золота закрывается (пн–пт 17:00 по Нью-Йорку): сколько сделок в плюсе
        и в минусе, пипсы, каждый сигнал. Всем подписчикам и в канал, всегда картинкой с подписью на языке
        получателя; у кого был лот — его результат за день в $."""
        if not config.daily_report:
            return False
        now = now or pd.Timestamp.now(tz="UTC")
        close = dr.day_close(now - pd.Timedelta(minutes=config.daily_report_delay_min))
        if close is None:
            return False
        key = f"daily:{close:%Y-%m-%d}"
        if await self.db.get_kv(key):
            return False
        await self.db.set_kv(key, "1")
        start, end = dr.day_open(close).to_pydatetime(), close.to_pydatetime()
        # сигнал мог открыться раньше, а закрыться сегодня: берём неделю назад и фильтруем по закрытию
        recent = await self.db.signals_between(start - timedelta(days=7), end)
        day = dr.summarize(recent, start, end)
        if not day.rows and not config.daily_report_empty:
            return False
        date = f"{close:%d.%m.%Y}"
        res = {r.s["id"]: r.pips for r in day.closed if r.pips is not None}
        pnl: dict[int, float] = {}
        for x in await self.db.lots_between(start - timedelta(days=7), end):
            v = res.get(x["signal_id"])
            if v is not None:
                pnl[x["user_id"]] = pnl.get(x["user_id"], 0.0) + money(x["lot"], abs(v)) * (1 if v >= 0 else -1)
        images: dict[str, bytes] = {}
        for lang in LANGS:
            try:
                images[lang] = await asyncio.to_thread(dr.render_daily, day, lang, config.display_tz, date)
            except Exception:  # noqa: BLE001
                log.warning("daily report chart", exc_info=True)
        local = now.tz_convert(config.display_tz)
        silent = local.hour < 8 or local.hour >= 23
        langs = await self.db.user_langs()

        def send(chat, lang: str, body: str):
            if lang in images:
                return self.bot.send_photo(chat, BufferedInputFile(images[lang], f"day_{close:%Y%m%d}.png"),
                                           caption=body, disable_notification=silent)
            return self.bot.send_message(chat, body, disable_notification=silent)

        def make(u: int):
            lang = norm(langs.get(u))
            tail = ""
            if u in pnl:
                v = pnl[u]
                tail += t(lang, "daily_lot", pnl=f"{'+' if v >= 0 else '−'}${fmt_usd(abs(v))}")
            return send(u, lang, dr.caption(lang, day, date, tail))

        async def chan_day(cid, lang):
            return await send(cid, lang, dr.caption(lang, day, date, await self.chan_cta(lang)))
        await self.to_channel(chan_day)
        only_prop = await self.ps_only_uids()   # отчёт по обычным сигналам — не тем, кто их отключил
        n = await self.broadcast([u for u in await self.db.all_user_ids() if u not in only_prop], make)
        log.info("daily report %s: %s signals, sent to %s users", date, len(day.rows), n)
        return True

    async def daily_report_loop(self) -> None:
        while True:
            try:
                await self.daily_report()
            except Exception:  # noqa: BLE001
                log.exception("daily report failed")
            await asyncio.sleep(60)

    async def calendar_loop(self) -> None:
        while True:
            try:
                n = await econ_calendar.refresh(self.db)
                log.info("calendar refreshed: %s events", n)
            except Exception:  # noqa: BLE001
                log.exception("calendar refresh")
            await asyncio.sleep(1800)

    async def news_alert_loop(self) -> None:
        async def fetch(e: dict):
            return await news_alerts.claude_fetch_actual(e, config.anthropic_model)

        while True:
            try:
                await news_alerts.process(self.db, config.display_tz, self.broadcast_all, fetch)
            except Exception:  # noqa: BLE001
                log.exception("news alerts")
            await asyncio.sleep(30)

    async def market_status(self, now=None) -> None:
        """Рынок открылся или закрылся — сообщаем всем. Ночью по местному времени — без звука."""
        import pandas as pd
        now = now or pd.Timestamp.now(tz="UTC")
        state = "open" if market_open(now) else "closed"
        prev = await self.db.get_kv("market_state")
        if prev == state:
            return
        await self.db.set_kv("market_state", state)
        if prev is None:
            return  # первый запуск: только запоминаем
        local = now.tz_convert(config.display_tz)
        silent = local.hour < 8 or local.hour >= 23
        if state == "open":
            make_text = lambda lang: t(lang, "market_open")  # noqa: E731
        else:
            nxt = next_open(now).tz_convert(config.display_tz)
            weekend = (nxt - now).total_seconds() > 6 * 3600
            when = nxt.strftime("%d.%m %H:%M")
            make_text = lambda lang: t(lang, "market_closed_week" if weekend else "market_closed", when=when)  # noqa: E731
        langs = await self.db.user_langs()

        def make(u: int):
            return self.bot.send_message(u, make_text(norm(langs.get(u))), disable_notification=silent)

        await self.chan_text(make_text, disable_notification=silent)
        n = await self.broadcast(await self.db.all_user_ids(), make)
        log.info("market %s: sent to %s users", state, n)

    async def market_status_loop(self) -> None:
        while True:
            try:
                await self.market_status()
            except Exception:  # noqa: BLE001
                log.exception("market status")
            await asyncio.sleep(60)

    async def morning_review(self, now: pd.Timestamp | None = None) -> bool:
        """Утренний разбор рынка всем подписчикам в MORNING_REVIEW по местному времени (пн–пт), раз в день."""
        at = parse_hhmm(config.morning_review)
        now = now or pd.Timestamp.now(tz="UTC")
        local = now.tz_convert(config.display_tz)
        if at is None or local.weekday() > 4 or not market_open(now) or local < local.normalize() + at:
            return False
        key = f"morning_review:{local:%Y-%m-%d}"
        if await self.db.get_kv(key):
            return False
        await self.db.set_kv(key, "1")
        news = None
        try:
            news = await self.news.bias(await self.engine.market_text(now))
        except Exception:  # noqa: BLE001
            log.exception("morning news")
        texts = {lang: await self.engine.morning_review(lang, now, news) for lang in LANGS}
        langs = await self.db.user_langs()
        await self.chan_text(lambda lang: texts.get(lang, texts["ru"]))
        n = await self.broadcast(await self.db.active_user_ids(),
                                 lambda u: self.bot.send_message(u, texts.get(norm(langs.get(u)), texts["ru"])))
        log.info("morning review sent to %s users", n)
        try:
            await self.prop_morning()
        except Exception:  # noqa: BLE001
            log.exception("prop morning")
        return True

    async def morning_review_loop(self) -> None:
        while True:
            try:
                await self.morning_review()
            except Exception:  # noqa: BLE001
                log.exception("morning review")
            await asyncio.sleep(60)

    async def autotrade_billing(self) -> None:
        """Напоминание за сутки до конца оплаты автоторговли; после конца — счёт отключается из MetaApi
        (иначе он продолжает стоить денег)."""
        if not self.autotrader:
            return
        exempt = frozenset(config.admin_ids)
        for acc in await self.db.autotrade_expiring(timedelta(days=1), exempt):
            uid, until = acc["user_id"], acc["paid_until"]
            if self.bot_paid():   # автоторговля входит в доступ к боту — напоминает access_billing
                continue
            key = f"at_remind:{acc['id']}:{until}"
            if await self.db.get_kv(key):
                continue
            await self.db.set_kv(key, "1")
            lang = await self.lang_of(uid)
            await self._send(uid, lambda u=uid, lg=lang, un=until, lo=acc["login"]: self.bot.send_message(
                u, t(lg, "at_expiring_acc", login=lo, until=self.fmt_dt(un)) + "\n\n" + self.price_line(lg)))
            await self._send(uid, lambda u=uid, lg=lang, a=acc: self.send_auto_invoice(u, lg, a))
        for acc in await self.db.autotrade_expired_accounts(exempt):
            uid = acc["user_id"]
            if uid in self._connecting:
                continue
            await self.autotrader.disconnect(acc["id"])
            log.info("autotrade expired for %s: account %s disconnected", uid, acc["login"])
            lang = await self.lang_of(uid)
            await self._send(uid, lambda u=uid, lg=lang, lo=acc["login"]: self.bot.send_message(
                u, t(lg, "at_expired_acc", login=lo)))

    async def autotrade_billing_loop(self) -> None:
        while True:
            try:
                await self.access_billing()
                await self.autotrade_billing()
            except Exception:  # noqa: BLE001
                log.exception("autotrade billing")
            await asyncio.sleep(600)


    async def offer_release(self, admin_id: int, rel: dict) -> None:
        """Админу — готовое сообщение об обновлении (как его увидят подписчики) и кнопки."""
        sent = bool(await self.db.get_kv(changelog.sent_key(rel["version"])))
        n = len(await self.db.all_user_ids())
        note = (f"🆕 <b>Обновление {rel['version']}</b>\n"
                + ("Эта версия уже разослана. " if sent else "")
                + f"Ниже — сообщение, которое получат подписчики ({n} чел., каждый на своём языке). "
                "Отправить всем?")
        await self._send(admin_id, lambda: self.bot.send_message(admin_id, note))
        lang = await self.lang_of(admin_id)
        caption = changelog.release_text(rel, lang)
        await self._send(admin_id, lambda: self.bot.send_photo(
            admin_id, BufferedInputFile(changelog.LOGO.read_bytes(), "logo.jpg"),
            caption=caption, reply_markup=release_kb(rel["version"], sent)))

    async def broadcast_release(self, rel: dict) -> int:
        """Всем подписчикам — логотип и что нового, каждому на его языке."""
        langs = await self.db.user_langs()
        photo: dict = {}  # file_id после первой загрузки, чтобы не грузить картинку каждому

        async def send(u: int):
            m = await self.bot.send_photo(
                u, photo.get("id") or BufferedInputFile(changelog.LOGO.read_bytes(), "logo.jpg"),
                caption=changelog.release_text(rel, langs.get(u)),
                reply_markup=menu(norm(langs.get(u)), u))   # заодно обновляем клавиатуру (новые кнопки)
            if m.photo and "id" not in photo:
                photo["id"] = m.photo[-1].file_id
            return m

        n = await self.broadcast(await self.db.all_user_ids(), send)
        log.info("release %s sent to %s users", rel["version"], n)
        return n

    async def release_offer_on_start(self) -> None:
        """После обновления — один раз предложить админам разослать новость о новой версии."""
        try:
            await asyncio.sleep(10)  # дать боту спокойно запуститься
            rel = await changelog.to_offer(self.db)
            if rel:
                for admin_id in config.admin_ids:
                    await self.offer_release(admin_id, rel)
        except Exception:  # noqa: BLE001
            log.exception("release offer")

    async def run(self) -> None:
        await self.db.connect()
        await self.load_access()
        # поправка /offset — к цене Swissquote; старая (manual_offset) была к gold-api.com и сюда не подходит
        mo = await self.db.get_kv("manual_offset_sq")
        if mo and isinstance(self.provider, Failover):
            try:
                self.provider.manual_offset = float(mo)
            except ValueError:
                pass
        cap = await self.db.get_kv("stars_cap")
        if cap and cap.isdigit() and int(cap) < self.stars_cap:   # Telegram раньше не принял большую сумму
            await self.set_stars_cap(int(cap))
        if config.admin_alerts and config.admin_ids:
            self.alerts = AlertHandler(config.alert_repeat_min * 60)
            logging.getLogger().addHandler(self.alerts)
            rel = changelog.latest()
            await self.notify_admins("🔄 <b>Бот запущен</b>" + (f" (версия {rel['version']})" if rel else "")
                                     + ". Если вы его не перезапускали, значит он упал и Docker поднял его снова.",
                                     disable_notification=True)
        tasks = [
            asyncio.create_task(self.health_loop()),
            asyncio.create_task(self.partial_loop()),
            asyncio.create_task(self.backup_loop()),
            asyncio.create_task(self.watchdog_loop()),
            asyncio.create_task(self.weekly_report_loop()),
            asyncio.create_task(self.daily_report_loop()),
            asyncio.create_task(self.engine.run_forever(config.check_interval)),
            asyncio.create_task(self.calendar_loop()),
            asyncio.create_task(self.news_alert_loop()),
            asyncio.create_task(self.market_status_loop()),
            asyncio.create_task(self.morning_review_loop()),
            asyncio.create_task(self.autotrade_billing_loop()),
            asyncio.create_task(self.usdt_loop()),
            asyncio.create_task(self.review_loop()),
            asyncio.create_task(self.prop_loop()),
            asyncio.create_task(self.live_card_loop()),
            asyncio.create_task(self.reconcile_loop()),
            asyncio.create_task(self.account_watch_loop()),
            asyncio.create_task(self.results_loop()),
            asyncio.create_task(self.release_offer_on_start()),
            asyncio.create_task(self.video_check_loop()),
            asyncio.create_task(self.price_alert_loop()),
            asyncio.create_task(self.contest_loop()),
            asyncio.create_task(self.site_loop()),
            asyncio.create_task(self.ai_status_loop()),
            asyncio.create_task(self.funnel_remind_loop()),
        ]
        if self.ai_trader:
            tasks.append(asyncio.create_task(self.ai_trader.loop()))
        if self.webapp:
            tasks.append(asyncio.create_task(self.webapp.loop()))
        try:
            await self.dp.start_polling(self.bot)
        finally:
            for task in tasks:
                task.cancel()
            await self.provider.close()
            if self.webapp:
                await self.webapp.stop()
            if self.autotrader:
                await self.autotrader.api.close()
            await self.db.close()
