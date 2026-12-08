"""Публичная страница с результатами сигналов на telegra.ph — сайт бота без хостинга и домена.

Telegraph (API Telegram, бесплатно, без регистрации) даёт постоянный адрес вида telegra.ph/XAUUSD-Gold-...,
страницы индексируют Google и Яндекс. Бот сам создаёт по странице на ru / en / uz и раз в SITE_EVERY_H часов
обновляет на них итоги сигналов: за 30 дней, всё время, по месяцам и последние сделки, со ссылкой в бота.
Ключ доступа к страницам бот хранит в своей базе (kv site_token).
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

import aiohttp

from .results import WIN, signal_pips

log = logging.getLogger(__name__)

API = "https://api.telegra.ph"
LANGS = ("ru", "en", "uz")

L = {
    "ru": {"title": "XAUUSD Gold — сигналы по золоту: результаты",
           "intro": "Бесплатные сигналы по золоту (XAUUSD) в Telegram: вход, стоп-лосс, тейк-профит и лот под ваш депозит. "
                    "Ниже — настоящие итоги всех сигналов бота, страница обновляется автоматически.",
           "d30": "За последние 30 дней", "all": "За всё время", "months": "По месяцам", "last": "Последние сделки",
           "line": "{n} сигналов · {wr} прибыльных · {pips} пипсов", "how": "Как это работает",
           "how_t": "Бот круглосуточно следит за рынком по 12 стратегиям, проверенным на истории золота с 2023 года. "
                    "Когда условия совпадают, он присылает сигнал с уровнями и сопровождает сделку: частичная фиксация, "
                    "перенос стопа в безубыток, итог по каждой сделке.",
           "feat": "Что есть в боте", "f": ["📊 Сигналы с лотом под ваш капитал — бесплатно",
                                            "🤖 Автоторговля на вашем счёте MT5", "🏆 Сигналы для проп-фирм (FundedNext)",
                                            "📱 Мини-приложение с живым графиком и оповещениями о цене",
                                            "🎓 Уроки и видеокурс для начинающих"],
           "cta": "👉 Открыть бота в Telegram", "upd": "Обновлено: {ts} UTC",
           "risk": "Торговля на рынке связана с риском. Прошлые результаты не гарантируют будущих."},
    "en": {"title": "XAUUSD Gold — gold trading signals: results",
           "intro": "Free gold (XAUUSD) signals in Telegram: entry, stop loss, take profit and a lot size for your deposit. "
                    "Below are the real results of all bot signals; the page updates automatically.",
           "d30": "Last 30 days", "all": "All time", "months": "By month", "last": "Latest trades",
           "line": "{n} signals · {wr} winning · {pips} pips", "how": "How it works",
           "how_t": "The bot watches the market around the clock with 12 strategies tested on gold history since 2023. "
                    "When conditions line up, it sends a signal with levels and manages the trade: partial take profit, "
                    "stop to breakeven and a result for every trade.",
           "feat": "What the bot offers", "f": ["📊 Signals with a lot size for your capital — free",
                                               "🤖 Auto trading on your MT5 account", "🏆 Prop firm signals (FundedNext)",
                                               "📱 Mini app with a live chart and price alerts",
                                               "🎓 Lessons and a video course for beginners"],
           "cta": "👉 Open the bot in Telegram", "upd": "Updated: {ts} UTC",
           "risk": "Trading involves risk. Past results do not guarantee future returns."},
    "uz": {"title": "XAUUSD Gold — oltin signallari: natijalar",
           "intro": "Telegramda oltin (XAUUSD) boʻyicha bepul signallar: kirish, stop-loss, take-profit va depozitingizga mos lot. "
                    "Quyida botning barcha signallari boʻyicha haqiqiy natijalar, sahifa avtomatik yangilanadi.",
           "d30": "Soʻnggi 30 kun", "all": "Butun davr", "months": "Oylar boʻyicha", "last": "Soʻnggi savdolar",
           "line": "{n} signal · {wr} foydali · {pips} pips", "how": "Qanday ishlaydi",
           "how_t": "Bot 2023-yildan beri oltin tarixida sinovdan oʻtgan 12 strategiya boʻyicha bozorni kecha-kunduz kuzatadi. "
                    "Shartlar mos kelganda darajalar bilan signal yuboradi va savdoni kuzatib boradi: qisman foyda olish, "
                    "stopni zararsizlikka koʻchirish va har bir savdo natijasi.",
           "feat": "Botda nimalar bor", "f": ["📊 Kapitalingizga mos lotli signallar — bepul",
                                             "🤖 MT5 hisobingizda avtosavdo", "🏆 Prop-firmalar uchun signallar (FundedNext)",
                                             "📱 Jonli grafik va narx xabarlari bilan mini-ilova",
                                             "🎓 Yangi boshlovchilar uchun darslar va videokurs"],
           "cta": "👉 Botni Telegramda ochish", "upd": "Yangilangan: {ts} UTC",
           "risk": "Savdo xavf bilan bogʻliq. Oʻtgan natijalar kelajakdagi daromadni kafolatlamaydi."},
}


def _closed(rows: list[dict]) -> list[tuple[datetime, dict, float | None]]:
    out = []
    for r in rows:
        if r.get("status") in (None, "open"):
            continue
        out.append((datetime.fromisoformat(r.get("closed_at") or r["created_at"]), r, signal_pips(r)))
    out.sort(key=lambda x: x[0])
    return out


def _stat(items) -> dict:
    w = sum(1 for _, r, _ in items if r["status"] in WIN)
    lo = sum(1 for _, r, _ in items if r["status"] == "sl")
    pips = sum(v for _, _, v in items if v is not None)
    return {"n": len(items), "wr": f"{100 * w / (w + lo):.0f}%" if w + lo else "—",
            "pips": f"{'+' if pips >= 0 else '−'}{abs(pips):,.0f}".replace(",", " ")}


REV_TITLE = {"ru": "Отзывы подписчиков", "en": "What subscribers say", "uz": "Obunachilar fikri"}


def content(rows: list[dict], lang: str, bot: str, now: datetime | None = None,
            reviews: list[dict] | None = None) -> list:
    """Тело страницы в формате узлов Telegraph."""
    T = L.get(lang) or L["en"]
    now = now or datetime.now(timezone.utc)
    items = _closed(rows)
    link = f"https://t.me/{bot}?start=site" if bot else "https://t.me/"
    line = lambda s: T["line"].format(**s)  # noqa: E731
    nodes: list = [{"tag": "p", "children": [T["intro"]]},
                   {"tag": "p", "children": [{"tag": "a", "attrs": {"href": link}, "children": [{"tag": "b", "children": [T["cta"]]}]}]},
                   {"tag": "h3", "children": [T["d30"]]},
                   {"tag": "p", "children": [{"tag": "b", "children": [line(_stat([x for x in items if x[0] >= now - timedelta(days=30)]))]}]},
                   {"tag": "h3", "children": [T["all"]]},
                   {"tag": "p", "children": [line(_stat(items))]}]
    months: dict[str, list] = {}
    for x in items:
        months.setdefault(f"{x[0]:%m.%Y}", []).append(x)
    if months:
        nodes.append({"tag": "h3", "children": [T["months"]]})
        nodes.append({"tag": "ul", "children": [{"tag": "li", "children": [f"{m}: {line(_stat(v))}"]}
                                                for m, v in list(reversed(months.items()))[:12]]})
    last = items[-10:][::-1]
    if last:
        rows_ = []
        for ts, r, v in last:
            side = "BUY" if r["direction"] == 1 else "SELL"
            res = r["status"].upper()
            pv = f"{'+' if (v or 0) >= 0 else '−'}{abs(v or 0):,.0f}".replace(",", " ")
            rows_.append({"tag": "li", "children": [f"{ts:%d.%m %H:%M} · {side} {r['entry']:.2f} → {res} · {pv} pips"]})
        nodes += [{"tag": "h3", "children": [T["last"]]}, {"tag": "ul", "children": rows_}]
    if reviews:   # одобренные админом отзывы: оценка, текст, имя
        nodes += [{"tag": "h3", "children": [REV_TITLE.get(lang, REV_TITLE["en"])]},
                  {"tag": "ul", "children": [{"tag": "li", "children": [
                      f"{'⭐' * int(r['stars'])} «{r.get('text') or ''}» — {(r.get('first_name') or 'Trader')[:20]}"]}
                      for r in reviews]}]
    nodes += [{"tag": "h3", "children": [T["how"]]}, {"tag": "p", "children": [T["how_t"]]},
              {"tag": "h3", "children": [T["feat"]]},
              {"tag": "ul", "children": [{"tag": "li", "children": [f]} for f in T["f"]]},
              {"tag": "p", "children": [{"tag": "a", "attrs": {"href": link}, "children": [{"tag": "b", "children": [T["cta"]]}]}]},
              {"tag": "p", "children": [{"tag": "i", "children": [T["upd"].format(ts=f"{now:%d.%m.%Y %H:%M}")]}]},
              {"tag": "p", "children": [{"tag": "i", "children": [T["risk"]]}]}]
    return nodes


class TelegraphError(RuntimeError):
    pass


class Telegraph:
    def __init__(self, token: str = "", timeout: float = 20):
        self.token = token
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def _call(self, method: str, data: dict) -> dict:
        async with aiohttp.ClientSession(timeout=self.timeout) as s:
            async with s.post(f"{API}/{method}", data=data) as r:
                j = await r.json(content_type=None)
        if not j or not j.get("ok"):
            raise TelegraphError(f"{method}: {(j or {}).get('error')}")
        return j["result"]

    async def create_account(self, name: str, url: str = "") -> str:
        res = await self._call("createAccount", {"short_name": name[:32], "author_name": name[:128], "author_url": url})
        self.token = res["access_token"]
        return self.token

    async def save(self, path: str | None, title: str, nodes: list, author: str, url: str) -> dict:
        """Создаёт страницу (path пустой) или правит существующую. Возвращает {path, url}."""
        data = {"access_token": self.token, "title": title[:256], "content": json.dumps(nodes, ensure_ascii=False),
                "author_name": author[:128], "author_url": url, "return_content": "false"}
        res = await self._call(f"editPage/{path}" if path else "createPage", data)
        return {"path": res["path"], "url": res["url"]}
