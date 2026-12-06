"""Оплата автоторговли через @CryptoBot (Crypto Pay API) — в одно касание прямо в Telegram.

Дополняет оплату USDT TRC20 (goldbot/usdt.py): к той же заявке бот создаёт счёт в CryptoBot, и подписчик может
заплатить кнопкой из своего кошелька @CryptoBot (или с биржи/карты, если CryptoBot это позволяет) вместо ручного
перевода на адрес. Бот раз в USDT_CHECK_SEC секунд спрашивает статус счетов и засчитывает оплаченные.

Токен: @CryptoBot → Crypto Pay → Create App → API Token, в .env CRYPTOBOT_TOKEN. Пусто — кнопки нет.
API: https://help.crypt.bot/crypto-pay-api (клиент свой; устройство запросов сверено с aiocryptopay, MIT).
"""
from __future__ import annotations

import logging
from datetime import datetime

import aiohttp

log = logging.getLogger(__name__)

MAIN = "https://pay.crypt.bot"
TEST = "https://testnet-pay.crypt.bot"


class CryptoPayError(RuntimeError):
    pass


class CryptoPay:
    def __init__(self, token: str, testnet: bool = False, timeout: float = 20):
        self.token = token
        self.base = TEST if testnet else MAIN
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def _call(self, method: str, params: dict | None = None) -> dict | list:
        async with aiohttp.ClientSession(timeout=self.timeout) as s:
            async with s.get(f"{self.base}/api/{method}", params=params or {},
                             headers={"Crypto-Pay-API-Token": self.token}) as r:
                j = await r.json(content_type=None)
        if not j or not j.get("ok"):
            raise CryptoPayError(f"{method}: {(j or {}).get('error')}")
        return j["result"]

    async def create_invoice(self, amount: float, description: str, payload: str, expires_in: int) -> dict:
        """Счёт в USDT. Возвращает invoice с invoice_id и bot_invoice_url (ссылка t.me/CryptoBot?start=…)."""
        return await self._call("createInvoice", {
            "asset": "USDT", "amount": f"{amount:.2f}", "description": description[:1024], "payload": payload,
            "expires_in": max(60, min(int(expires_in), 2_678_400)), "allow_comments": "false"})

    async def invoices(self, ids: list[int]) -> list[dict]:
        if not ids:
            return []
        res = await self._call("getInvoices", {"invoice_ids": ",".join(str(i) for i in ids), "count": 1000})
        return list(res.get("items") or [])


def paid_ms(inv: dict) -> int:
    """Время оплаты счёта в мс (paid_at в ISO 8601); если нет — 0."""
    try:
        return int(datetime.fromisoformat(str(inv.get("paid_at")).replace("Z", "+00:00")).timestamp() * 1000)
    except (TypeError, ValueError):
        return 0


def paid(invoices: list[dict]) -> dict[int, dict]:
    """Оплаченные счета USDT: invoice_id → invoice."""
    return {int(i["invoice_id"]): i for i in invoices
            if i.get("status") == "paid" and (i.get("paid_asset") or i.get("asset") or "USDT") == "USDT"}
