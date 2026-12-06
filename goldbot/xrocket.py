"""Оплата автоторговли через @xRocket (xRocket Pay API) — в одно касание прямо в Telegram.

Работает как оплата через @CryptoBot (goldbot/cryptobot.py), но через другой кошелёк: к заявке USDT бот создаёт
счёт в xRocket, подписчик платит кнопкой из своего кошелька @xrocket, бот раз в USDT_CHECK_SEC секунд спрашивает
статус счёта и засчитывает оплаченный. Перевод USDT TRC20 на адрес (goldbot/usdt.py) остаётся как был.

Токен: @xrocket → Rocket Pay → Создать приложение → API-токен, в .env XROCKET_TOKEN. Пусто — кнопки нет.
API: https://pay.xrocket.tg/api (заголовок Rocket-Pay-Key, POST /tg-invoices, GET /tg-invoices/{id}).
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime

import aiohttp

log = logging.getLogger(__name__)

MAIN = "https://pay.xrocket.tg"


class XRocketError(RuntimeError):
    pass


class XRocketPay:
    def __init__(self, token: str, base: str = "", timeout: float = 20):
        self.token = token
        self.base = (base or MAIN).rstrip("/")
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        async with aiohttp.ClientSession(timeout=self.timeout) as s:
            async with s.request(method, f"{self.base}{path}", json=body,
                                 headers={"Rocket-Pay-Key": self.token, "Accept": "application/json"}) as r:
                j = await r.json(content_type=None)
        if not isinstance(j, dict) or not j.get("success"):
            err = (j.get("message") or j.get("errors")) if isinstance(j, dict) else j
            raise XRocketError(f"{method} {path}: {err}")
        return j.get("data") or {}

    async def create_invoice(self, amount: float, description: str, payload: str, expires_in: int) -> dict:
        """Счёт в USDT на одну оплату. Возвращает invoice с id и link (ссылка t.me/xrocket?start=…)."""
        return await self._call("POST", "/tg-invoices", {
            "amount": round(float(amount), 2), "numPayments": 1, "currency": "USDT",
            "description": description[:1000], "payload": payload[:4000], "commentsEnabled": False,
            "expiredIn": max(60, min(int(expires_in), 86_400))})

    async def invoice(self, invoice_id: int) -> dict:
        return await self._call("GET", f"/tg-invoices/{int(invoice_id)}")

    async def invoices(self, ids: list[int]) -> list[dict]:
        """Счета по номерам; счёт, который не удалось спросить, пропускается (спросим в следующий раз)."""
        res = await asyncio.gather(*(self.invoice(i) for i in ids), return_exceptions=True)
        out = []
        for i, r in zip(ids, res):
            if isinstance(r, BaseException):
                log.warning("xrocket invoice %s: %s", i, r)
            elif r:
                out.append(r)
        return out


def _ms(v) -> int:
    try:
        return int(datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp() * 1000)
    except (TypeError, ValueError):
        return 0


def paid_ms(inv: dict) -> int:
    """Время оплаты в мс (поле paid счёта или первой оплаты, ISO 8601); если нет — 0."""
    for p in inv.get("payments") or []:
        if _ms(p.get("paid")):
            return _ms(p.get("paid"))
    return _ms(inv.get("paid"))


def received(inv: dict) -> float:
    """Сколько USDT заплатили по счёту (без комиссии xRocket — если поле есть, иначе сумма счёта)."""
    pays = inv.get("payments") or []
    got = sum(float(p.get("paymentAmount") or p.get("amount") or 0) for p in pays)
    return got or float(inv.get("amount") or 0)


def paid(invoices: list[dict]) -> dict[int, dict]:
    """Оплаченные счета USDT: id → invoice."""
    return {int(i["id"]): i for i in invoices
            if str(i.get("status")).lower() == "paid" and str(i.get("currency") or "USDT").upper() == "USDT"}
