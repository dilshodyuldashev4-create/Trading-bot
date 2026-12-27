"""Главный цикл агента: ищет новые токены, проверяет, покупает и продаёт виртуально, пишет админу."""
from __future__ import annotations

import asyncio
import html
import logging
import os
import time

import aiohttp

from . import safety
from .config import Config
from .report import CHAINS, RULES, build_report
from .sim import open_position
from .sources import Api
from .store import Store

log = logging.getLogger("memebot")

MIN_POOL_LIQ = 1000.0   # пул меньше $1000 — пустышка, в нём не купить и не продать даже $10


class Agent:
    def __init__(self, cfg: Config, api: Api, store: Store, send=None):
        self.cfg, self.api, self.store = cfg, api, store
        self.send = send or (lambda text: asyncio.sleep(0))

    def _budget(self, chain: str, rule: str, now: float) -> bool:
        return self.store.buys_last_hour(chain, rule, now) < self.cfg.max_buys_hour

    def _buy(self, chain, token, symbol, rule, dex, price, liq, now, buy_tax=0.0, sell_tax=0.0):
        p = open_position(chain, token, symbol, rule, dex, self.cfg.stake_usd, price, liq, now, buy_tax, sell_tax)
        self.store.add_position(p)
        log.info("BUY %s %s %s %s price=%s liq=%s", rule, chain, symbol, token, price, liq)

    # ---------- быстрая проверка ----------
    async def fast_check(self, chain: str, token: str) -> tuple[list[str], float, float, dict]:
        """Причины отказа, налоги и сырые ответы проверок (для проверки создателя без новых запросов)."""
        if chain == "solana":
            g, r = await asyncio.gather(self.api.goplus(chain, token), self.api.rugcheck(token))
            return safety.check_solana_fast(g, r), 0.0, 0.0, {"goplus": g, "rug": r}
        g, h = await asyncio.gather(self.api.goplus(chain, token), self.api.honeypot(chain, token))
        sim = (h or {}).get("simulationResult") or {}
        buy_tax = max(safety._f((g or {}).get("buy_tax")) * 100, safety._f(sim.get("buyTax")))
        sell_tax = max(safety._f((g or {}).get("sell_tax")) * 100, safety._f(sim.get("sellTax")))
        return safety.check_evm_fast(g, h), buy_tax, sell_tax, {"goplus": g, "rug": None}

    # ---------- проверка создателя ----------
    async def dev_check(self, chain: str, token: str, raw: dict) -> list[str]:
        """История создателя: его прошлые токены (RugCheck + своя база за 2 дня), отметки GoPlus, его доля.
        GeckoTerminal не трогает: один запрос к GoPlus address_security, ответ кэшируется на час."""
        g, r = raw.get("goplus"), raw.get("rug")
        creator = safety.creator_of(chain, g, r)
        if not creator:
            return safety.check_creator("", None, None, None, None)
        self.store.set_creator(chain, token, creator)
        prior = [t for t in (r or {}).get("creatorTokens") or [] if isinstance(t, dict) and t.get("mint") != token]
        history = self.store.creator_history(chain, creator, token)
        flags = await self.api.address_flags(chain, creator)
        return safety.check_creator(creator, prior, history, flags, safety.creator_share(chain, g, r))

    # ---------- полная проверка ----------
    async def full_check(self, chain: str, c: dict) -> tuple[list[str], int, list[str], dict | None, float, float]:
        token = c["token"]
        px = (await self.api.prices(chain, [token], gt_fallback=False)).get(token)
        if px:   # DexScreener уже знает токен — лишний запрос к GeckoTerminal не нужен
            trades = {"sellers": px.get("sellers") or 0, "buyers15": px.get("buys") or 0}
        else:
            trades = await self.api.pool_trades(chain, c["pool"])
        liq = (px or {}).get("liq") or trades.get("liq")
        price = (px or {}).get("price") or trades.get("price")
        sellers = max(trades.get("sellers") or 0, (px or {}).get("sellers") or 0)
        g = await self.api.goplus(chain, token)
        buy_tax = sell_tax = 0.0
        if chain == "solana":
            r = await self.api.rugcheck(token)
            impact = None
            dec = int(((r or {}).get("token") or {}).get("decimals") or 6)
            if price:
                amount = int(self.cfg.stake_usd / price * 10 ** dec)
                impact = await self.api.jup_sell_impact(token, amount) if amount > 0 else None
            bad = safety.check_solana_full(g, r, sellers, liq, self.cfg.safe_min_liq, impact)
            self.store.set_creator(chain, token, safety.creator_of(chain, g, r))
        else:
            h = await self.api.honeypot(chain, token)
            sim = (h or {}).get("simulationResult") or {}
            buy_tax = max(safety._f((g or {}).get("buy_tax")) * 100, safety._f(sim.get("buyTax")))
            sell_tax = max(safety._f((g or {}).get("sell_tax")) * 100, safety._f(sim.get("sellTax")))
            bad = safety.check_evm_full(g, h, sellers, liq, self.cfg.safe_min_liq)
            self.store.set_creator(chain, token, safety.creator_of(chain, g, None))
        x_posts = None
        if not bad and self.api.x_bearer:
            x_posts = await self.api.x_posts_hour(f"{token} OR ${c['symbol']}")
        score, why = safety.hype_score((px or {}).get("pair"), trades.get("buyers15") or 0, x_posts)
        return bad, score, why, {"price": price, "liq": liq}, buy_tax, sell_tax

    # ---------- один проход поиска ----------
    async def scan_chain(self, chain: str):
        now = time.time()
        pools = await self.api.new_pools(chain)
        fast_left = 3
        for p in pools:
            if self.store.is_seen(chain, p["token"]):
                continue
            self.store.add_seen(p, now)
            if (p["liq"] or 0) < MIN_POOL_LIQ:      # пустышка: в пул почти ничего не положили, купить нечего
                continue
            want_all = self._budget(chain, "all", now)
            want_fast, want_dev = self._budget(chain, "fast", now), self._budget(chain, "dev", now)
            check = fast_left > 0 and (want_fast or want_dev)
            if not (want_all or check):
                continue
            # цена входа из того же источника, что и цены потом; DexScreener ещё не знает токен — цена пула
            q = (await self.api.prices(chain, [p["token"]], gt_fallback=False)).get(p["token"]) or \
                {"price": p["price"], "liq": p["liq"]}
            liq = q.get("liq") or p["liq"]
            if want_all:
                self._buy(chain, p["token"], p["symbol"], "all", p["dex"], q["price"], liq, now)
            if check:
                fast_left -= 1
                bad, bt, st, raw = await self.fast_check(chain, p["token"])
                self.store.set_check(chain, p["token"], "fast", bad)
                if not bad and want_fast:
                    self._buy(chain, p["token"], p["symbol"], "fast", p["dex"], q["price"], liq, time.time(), bt, st)
                if not bad and want_dev:
                    try:
                        dbad = await self.dev_check(chain, p["token"], raw)
                    except Exception:   # noqa: BLE001 — сбой проверки создателя не должен мешать другим правилам
                        log.exception("dev check %s %s", chain, p["token"])
                        continue
                    self.store.set_check(chain, p["token"], "dev", dbad)
                    if not dbad:
                        self._buy(chain, p["token"], p["symbol"], "dev", p["dex"], q["price"], liq, time.time(), bt, st)
        if self._budget(chain, "safe", now) or self._budget(chain, "hype", now):
            for c in self.store.due_full(chain, now, self.cfg.safe_delay_min, 1):
                try:
                    bad, score, why, mk, bt, st = await self.full_check(chain, c)
                except Exception:   # noqa: BLE001 — один плохой ответ сервиса не должен ронять цикл
                    log.exception("full check %s %s", chain, c["token"])
                    continue
                self.store.set_check(chain, c["token"], "full", bad, score)
                if bad or not mk or not mk.get("price"):
                    continue
                t = time.time()
                if self._budget(chain, "safe", t):
                    self._buy(chain, c["token"], c["symbol"], "safe", c["dex"], mk["price"], mk["liq"], t, bt, st)
                if score >= 2 and self._budget(chain, "hype", t):
                    self._buy(chain, c["token"], c["symbol"], "hype", c["dex"], mk["price"], mk["liq"], t, bt, st)
                    log.info("hype %s: %s", c["symbol"], ", ".join(why))

    # ---------- цены открытых покупок ----------
    async def update_prices(self):
        now = time.time()
        opened = self.store.open_positions()
        by_chain: dict[str, list] = {}
        for pid, p in opened:
            by_chain.setdefault(p.chain, []).append((pid, p))
        for chain, items in by_chain.items():
            tokens = list(dict.fromkeys(p.token for _, p in items))
            px = await self.api.prices(chain, tokens)
            for pid, p in items:
                q = px.get(p.token) or {}
                events = p.update(q.get("price"), q.get("liq"), now, self.cfg.max_hold_days * 86400)
                self.store.save_position(pid, p)
                for e in events:
                    await self.send(f"🚀 <b>{html.escape(p.symbol)}</b> ({CHAINS.get(chain, chain)}) — {e} от покупки!\n"
                                    f"Правило: {RULES.get(p.rule, p.rule)}. Виртуальный итог сейчас "
                                    f"{p.pnl():+.2f} $ на ставку ${p.stake:.0f}.\n<code>{p.token}</code>")
        self.store.commit()

    async def maybe_report(self):
        t = time.gmtime()
        day = time.strftime("%Y-%m-%d", t)
        if t.tm_hour == self.cfg.report_hour and self.store.get_kv("report_day") != day:
            self.store.set_kv("report_day", day)
            await self.send(build_report(self.cfg.db_path))


async def tg_sender(session: aiohttp.ClientSession, cfg: Config):
    async def send(text: str):
        if not cfg.bot_token or not cfg.admin_ids:
            log.info("TG: %s", text)
            return
        for a in cfg.admin_ids:
            try:
                await session.post(f"https://api.telegram.org/bot{cfg.bot_token}/sendMessage",
                                   json={"chat_id": a, "text": text[:4000], "parse_mode": "HTML",
                                         "disable_web_page_preview": True},
                                   timeout=aiohttp.ClientTimeout(total=20))
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                log.warning("telegram: %s", e)
    return send


async def main():
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
    cfg = Config()
    os.makedirs(os.path.dirname(cfg.db_path) or ".", exist_ok=True)
    store = Store(cfg.db_path)
    async with aiohttp.ClientSession(headers={"User-Agent": "memebot/1.0", "Accept": "application/json"},
                                     trust_env=True) as s:
        api = Api(s, cfg.x_bearer)
        agent = Agent(cfg, api, store, await tg_sender(s, cfg))
        if not store.get_kv("started"):
            store.set_kv("started", str(time.time()))
            await agent.send("🪙 Агент новых токенов запущен. Покупки только виртуальные: "
                             f"по ${cfg.stake_usd:.0f} в сетях {', '.join(CHAINS.get(c, c) for c in cfg.chains)}. "
                             "Итог каждый день, о x10 и больше — сразу. Подробно: /meme")
        last_price = 0.0
        while True:
            res = await asyncio.gather(*(agent.scan_chain(c) for c in cfg.chains), return_exceptions=True)
            for c, r in zip(cfg.chains, res):
                if isinstance(r, Exception):
                    log.error("scan %s: %r", c, r)
            if time.time() - last_price >= cfg.price_sec:
                last_price = time.time()
                try:
                    await agent.update_prices()
                    await agent.maybe_report()
                    store.prune(time.time())
                except Exception:  # noqa: BLE001
                    log.exception("prices")
            await asyncio.sleep(cfg.scan_sec)
