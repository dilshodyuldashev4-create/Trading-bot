"""Бесплатные источники: новые пулы (GeckoTerminal), цены и ссылки (DexScreener), проверки (RugCheck,
GoPlus, Honeypot.is), пробная продажа на Solana (Jupiter). Платный — только X API (если задан ключ)."""
from __future__ import annotations

import asyncio
import logging
import time

import aiohttp

log = logging.getLogger("memebot")

GT = "https://api.geckoterminal.com/api/v2"
DS = "https://api.dexscreener.com"
GT_NET = {"solana": "solana", "bsc": "bsc", "eth": "eth"}
DS_NET = {"solana": "solana", "bsc": "bsc", "eth": "ethereum"}
GOPLUS_ID = {"bsc": "56", "eth": "1"}
HP_ID = {"bsc": "56", "eth": "1"}
# базовые монеты: если «новый» токен — одна из них, пул перевёрнут, берём другую сторону
QUOTES = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
          "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
          "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c", "0x55d398326f99059ff775485246999027b3197955",
          "0x8ac76a51cc950d9822d68b83fe1ad97b32cd580d", "0xe9e7cea3dedca5984780bafc599bd69add087d56",
          "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2", "0xdac17f958d2ee523a2206206994597c13d831ec7",
          "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"}

# не чаще, чем раз в столько секунд, на один сервис (бесплатные лимиты; у GeckoTerminal ~10 запросов в минуту)
MIN_GAP = {"gt": 8.0, "ds": 0.25, "rug": 1.0, "goplus": 2.0, "gpa": 2.0, "hp": 0.5, "jup": 1.0, "x": 1.0}


def honest_liq(pair: dict) -> float | None:
    """Сколько денег на самом деле в пуле DexScreener, $ (обе стороны по честной цене).

    DexScreener считает liquidity.usd как «токены × цена + монета сети × её цена». Когда из пула вынули почти все
    SOL/BNB/ETH и последняя сделка прошла по дикой цене, токенная сторона стоит миллионы на бумаге, а продать не
    за что (SKYNET: $49 млн «ликвидности» при 0.0001 SOL в пуле). Честно — по второй стороне: её деньги ×2.
    liquidity.usd = 0 — это ноль, а не «неизвестно»; нет поля liquidity — неизвестно (None)."""
    lq = pair.get("liquidity")
    if not isinstance(lq, dict) or lq.get("usd") is None:
        return None
    usd = float(lq.get("usd") or 0)
    try:
        native, price_usd, quote = float(pair.get("priceNative") or 0), float(pair.get("priceUsd") or 0), lq.get("quote")
    except (TypeError, ValueError):
        return usd
    if quote is None or native <= 0 or price_usd <= 0:
        return usd
    quote_usd = float(quote) * price_usd / native      # priceUsd / priceNative = цена монеты второй стороны в $
    return min(usd, 2 * quote_usd)


class Api:
    def __init__(self, session: aiohttp.ClientSession, x_bearer: str = ""):
        self.s = session
        self.x_bearer = x_bearer
        self._last: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self.calls: dict[str, int] = {}
        self._addr_cache: dict[tuple[str, str], tuple[float, dict | None]] = {}

    async def _get(self, svc: str, url: str, params: dict | None = None, headers: dict | None = None):
        lock = self._locks.setdefault(svc, asyncio.Lock())
        async with lock:
            wait = self._last.get(svc, 0) + MIN_GAP.get(svc, 1.0) - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last[svc] = time.monotonic()
        self.calls[svc] = self.calls.get(svc, 0) + 1
        try:
            async with self.s.get(url, params=params, headers=headers,
                                  timeout=aiohttp.ClientTimeout(total=20)) as r:
                if r.status == 429:
                    log.warning("%s: лимит запросов, пауза", svc)
                    self._last[svc] = max(self._last[svc], time.monotonic() + 20)
                    return None
                if r.status >= 400:
                    return None
                return await r.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
            log.debug("%s %s: %s", svc, url, e)
            return None

    # ---- новые пулы ----
    async def new_pools(self, chain: str) -> list[dict]:
        d = await self._get("gt", f"{GT}/networks/{GT_NET[chain]}/new_pools", {"include": "base_token,quote_token,dex"})
        out = []
        for x in (d or {}).get("data") or []:
            a, rel = x.get("attributes") or {}, x.get("relationships") or {}
            base = ((rel.get("base_token") or {}).get("data") or {}).get("id", "").split("_", 1)[-1]
            quote = ((rel.get("quote_token") or {}).get("data") or {}).get("id", "").split("_", 1)[-1]
            price = a.get("base_token_price_usd")
            if base.lower() in QUOTES or base in QUOTES:
                base, price = quote, a.get("quote_token_price_usd")
            if not base or not price:
                continue
            tx = (a.get("transactions") or {}).get("m15") or {}
            out.append({"chain": chain, "token": base, "pool": a.get("address"),
                        "dex": ((rel.get("dex") or {}).get("data") or {}).get("id", ""),
                        "symbol": str(a.get("name", "?")).split(" / ")[0][:20],
                        "created": a.get("pool_created_at"), "price": float(price),
                        "liq": float(a.get("reserve_in_usd") or 0) or None,
                        "buyers": int(tx.get("buyers") or 0), "sellers": int(tx.get("sellers") or 0)})
        return out

    # ---- цены: DexScreener, запасной — GeckoTerminal ----
    async def prices(self, chain: str, tokens: list[str], gt_fallback: bool = True) -> dict[str, dict]:
        """token → {price, liq, pair, sellers, buyers15}. Берётся пара с наибольшей ликвидностью."""
        out: dict[str, dict] = {}
        for i in range(0, len(tokens), 30):
            part = tokens[i:i + 30]
            d = await self._get("ds", f"{DS}/tokens/v1/{DS_NET[chain]}/{','.join(part)}")
            for p in d or []:
                if not isinstance(p, dict):
                    continue
                t = ((p.get("baseToken") or {}).get("address") or "")
                key = next((x for x in part if x.lower() == t.lower()), None)
                if not key or not p.get("priceUsd"):
                    continue
                liq = honest_liq(p)
                if key in out and (out[key]["liq"] or 0) >= (liq or 0):
                    continue
                tx = p.get("txns") or {}
                h1, m15 = tx.get("h1") or {}, tx.get("m5") or {}
                out[key] = {"price": float(p["priceUsd"]), "liq": liq, "pair": p,
                            "sellers": int(h1.get("sells") or 0), "buys": int(h1.get("buys") or 0)}
        missing = [t for t in tokens if t not in out][:60] if gt_fallback else []   # не больше 2 запросов
        for i in range(0, len(missing), 30):
            part = missing[i:i + 30]
            d = await self._get("gt", f"{GT}/networks/{GT_NET[chain]}/tokens/multi/{','.join(part)}")
            for x in (d or {}).get("data") or []:
                a = x.get("attributes") or {}
                key = next((t for t in part if t.lower() == str(a.get("address", "")).lower()), None)
                if key and a.get("price_usd"):
                    liq = a.get("total_reserve_in_usd")
                    out[key] = {"price": float(a["price_usd"]), "liq": float(liq) if liq is not None else None,
                                "pair": None, "sellers": None, "buys": None}
        return out

    async def pool_trades(self, chain: str, pool: str) -> dict:
        d = await self._get("gt", f"{GT}/networks/{GT_NET[chain]}/pools/{pool}")
        a = ((d or {}).get("data") or {}).get("attributes") or {}
        tx = a.get("transactions") or {}
        h1, m15 = tx.get("h1") or {}, tx.get("m15") or {}
        return {"sellers": int(h1.get("sellers") or 0), "buyers15": int(m15.get("buyers") or 0),
                "liq": float(a.get("reserve_in_usd") or 0) or None,
                "price": float(a.get("base_token_price_usd") or 0) or None}

    # ---- проверки ----
    async def rugcheck(self, mint: str) -> dict | None:
        return await self._get("rug", f"https://api.rugcheck.xyz/v1/tokens/{mint}/report")

    async def goplus(self, chain: str, token: str) -> dict | None:
        if chain == "solana":
            d = await self._get("goplus", "https://api.gopluslabs.io/api/v1/solana/token_security",
                                {"contract_addresses": token})
        else:
            d = await self._get("goplus", f"https://api.gopluslabs.io/api/v1/token_security/{GOPLUS_ID[chain]}",
                                {"contract_addresses": token})
        res = (d or {}).get("result") or {}
        return res.get(token) or res.get(token.lower()) or (next(iter(res.values())) if res else None)

    async def address_flags(self, chain: str, address: str) -> dict | None:
        """GoPlus: отметки о мошенничестве с кошелька (создателя токена). Ответ кэшируется на час."""
        key = (chain, address)
        hit = self._addr_cache.get(key)
        if hit and time.monotonic() - hit[0] < 3600:
            return hit[1]
        cid = "solana" if chain == "solana" else GOPLUS_ID[chain]
        d = await self._get("gpa", f"https://api.gopluslabs.io/api/v1/address_security/{address}", {"chain_id": cid})
        res = (d or {}).get("result") if isinstance((d or {}).get("result"), dict) else None
        if len(self._addr_cache) > 5000:
            self._addr_cache.clear()
        self._addr_cache[key] = (time.monotonic(), res)
        return res

    async def honeypot(self, chain: str, token: str) -> dict | None:
        return await self._get("hp", "https://api.honeypot.is/v2/IsHoneypot",
                               {"address": token, "chainID": HP_ID[chain]})

    async def jup_sell_impact(self, mint: str, amount_raw: int) -> float | None:
        """Потеря при пробной продаже через Jupiter, %. None — маршрута нет (например, токен ещё на кривой)."""
        d = await self._get("jup", "https://lite-api.jup.ag/swap/v1/quote",
                            {"inputMint": mint, "outputMint": "So11111111111111111111111111111111111111112",
                             "amount": str(amount_raw), "slippageBps": "3000"})
        if not d or "priceImpactPct" not in d:
            return None
        try:
            return abs(float(d["priceImpactPct"])) * 100
        except (TypeError, ValueError):
            return None

    async def x_posts_hour(self, query: str) -> int | None:
        """Сколько постов в X за последний час (платно: $0.005 за запрос). Без ключа — None."""
        if not self.x_bearer:
            return None
        d = await self._get("x", "https://api.x.com/2/tweets/counts/recent",
                            {"query": query, "granularity": "hour"},
                            {"Authorization": f"Bearer {self.x_bearer}"})
        data = (d or {}).get("data") or []
        return int(data[-1].get("tweet_count", 0)) if data else None
