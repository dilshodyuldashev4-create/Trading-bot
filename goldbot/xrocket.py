"""Оплата автоторговли через @xRocket (xRocket Pay API) — в одно касание прямо в Telegram.

Работает как оплата через @CryptoBot (goldbot/cryptobot.py), но через другой кошелёк: к заявке USDT бот создаёт
счёт в xRocket, подписчик платит кнопкой из своего кошелька @xrocket, бот раз в USDT_CHECK_SEC секунд спрашивает
статус счёта и засчитывает оплаченный. Перевод USDT TRC20 на адрес (goldbot/usdt.py) остаётся как был.

Токен: @xRocket → Pay API → приложение → Настройки → «🔑 API Token», в .env XROCKET_TOKEN. Пусто — кнопки нет.

У xRocket два API, и токен подходит только к своему:
- текущий (API Version = Current): https://pay.api.xrocket.exchange/api/v1, заголовок Authorization: Bearer,
  POST /invoices, GET /invoice?invoiceId=… (https://docs.xrocket.exchange/api/pay/reference/pay-rest-api);
- старый (Legacy, устаревает): https://pay.xrocket.tg, заголовок Rocket-Pay-Key, POST /tg-invoices, GET /tg-invoices/{id}.
Клиент сначала пробует текущий API; если ключ ему неизвестен — старый, и запоминает, какой подошёл.
Счета клиент отдаёт в одном виде: {"id": str, "link": str, "status": str, "amount": float, "currency": str, "paid_ms": int}.
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
from datetime import datetime

import aiohttp

log = logging.getLogger(__name__)

CURRENT = "https://pay.api.xrocket.exchange/api/v1"
LEGACY = "https://pay.xrocket.tg"

_works: dict[str, str] = {}   # токен → "current" | "legacy" (какой API принял ключ)


class XRocketError(RuntimeError):
    def __init__(self, msg: str, status: int = 0):
        super().__init__(msg)
        self.status = status


class XRocketAuthError(XRocketError):
    pass


def _ms(v) -> int:
    try:
        return int(datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp() * 1000)
    except (TypeError, ValueError):
        return 0


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def norm_current(d: dict) -> dict:
    links = d.get("links") or {}
    return {"id": str(d.get("id") or ""), "link": links.get("telegramBotLink") or d.get("link") or "",
            "status": str(d.get("status") or "").lower(), "amount": _num(d.get("priceAmount") or d.get("amount")),
            "currency": str(d.get("priceCurrency") or d.get("currency") or "USDT").upper(),
            "paid_ms": _ms(d.get("paidAt") or d.get("finalizedAt"))}


def norm_legacy(d: dict) -> dict:
    pays = d.get("payments") or []
    paid_ms = next((_ms(p.get("paid")) for p in pays if _ms(p.get("paid"))), 0) or _ms(d.get("paid"))
    got = sum(_num(p.get("paymentAmount") or p.get("amount")) for p in pays)
    return {"id": str(d.get("id") or ""), "link": d.get("link") or "", "status": str(d.get("status") or "").lower(),
            "amount": got or _num(d.get("amount")), "currency": str(d.get("currency") or "USDT").upper(),
            "paid_ms": paid_ms}


class XRocketPay:
    def __init__(self, token: str, base: str = "", timeout: float = 20):
        self.token = token
        self.base = base.rstrip("/")   # задан XROCKET_API_URL — только этот адрес (xrocket.tg в адресе — старый API)
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    def _apis(self) -> list[str]:
        if self.base:
            return ["legacy" if "xrocket.tg" in self.base else "current"]
        first = _works.get(self.token, "current")
        return [first, "legacy" if first == "current" else "current"]

    def _url(self, api: str) -> str:
        return self.base or (CURRENT if api == "current" else LEGACY)

    async def _http(self, api: str, method: str, path: str, body: dict | None = None,
                    params: dict | None = None) -> dict:
        head = ({"Authorization": f"Bearer {self.token}"} if api == "current" else {"Rocket-Pay-Key": self.token})
        async with aiohttp.ClientSession(timeout=self.timeout) as s:
            async with s.request(method, f"{self._url(api)}{path}", json=body, params=params,
                                 headers={**head, "Accept": "application/json"}) as r:
                status = r.status
                j = await r.json(content_type=None)
        if api == "legacy":
            if isinstance(j, dict) and j.get("success"):
                return j.get("data") or {}
            msg = (j.get("message") or j.get("errors")) if isinstance(j, dict) else j
            err = XRocketAuthError if status in (401, 403) or "api key" in str(msg).lower() else XRocketError
            raise err(f"{method} {path}: {msg}", status)
        if 200 <= status < 300 and isinstance(j, dict):
            return j
        msg = (j.get("detail") or j.get("title") or j.get("message")) if isinstance(j, dict) else j
        err = XRocketAuthError if status in (401, 403) else XRocketError
        raise err(f"{method} {path}: {status} {msg}", status)

    async def _each(self, fn):
        """Пробует API по очереди: ключ неизвестен одному — другой. Запоминает, какой подошёл."""
        errs = []
        for api in self._apis():
            try:
                res = await fn(api)
            except XRocketAuthError as e:
                errs.append(f"{api}: {e}")
                continue
            _works[self.token] = api
            return res
        raise XRocketAuthError("token not accepted — " + "; ".join(errs), 401)

    async def create_invoice(self, amount: float, description: str, payload: str, expires_in: int) -> dict:
        """Счёт в USDT на одну оплату на expires_in секунд. Возвращает счёт в общем виде (id, link, …)."""
        sec = max(60, min(int(expires_in), 86_400))

        async def current(api):
            body = {"priceAmount": f"{float(amount):.2f}", "priceCurrency": "USDT", "payCurrencies": ["USDT"],
                    "clientInvoiceId": f"{payload.replace(':', '-')}-{secrets.token_hex(3)}",
                    "description": description[:1000], "expiresIn": sec * 1000}
            try:
                d = await self._http(api, "POST", "/invoices", body)
            except XRocketAuthError:
                raise
            except XRocketError as e:   # не принял необязательные поля — пробуем с самыми нужными
                if e.status != 400:
                    raise
                log.warning("xrocket create invoice: %s — retry with minimal fields", e)
                for k in ("payCurrencies", "expiresIn"):
                    body.pop(k)
                d = await self._http(api, "POST", "/invoices", body)
            return norm_current(d)

        async def legacy(api):
            return norm_legacy(await self._http(api, "POST", "/tg-invoices", {
                "amount": round(float(amount), 2), "numPayments": 1, "currency": "USDT",
                "description": description[:1000], "payload": payload[:4000], "commentsEnabled": False,
                "expiredIn": sec}))

        return await self._each(lambda api: current(api) if api == "current" else legacy(api))

    async def payout(self, tg_user_id: int, amount: float, client_id: str, description: str = "") -> dict:
        """Перевод USDT с баланса приложения xRocket пользователю Telegram (выплата партнёру).
        client_id — свой номер выплаты: повтор с тем же номером не платит второй раз. Возвращает ответ API."""
        amt = f"{float(amount):.2f}"

        async def current(api):
            return await self._http(api, "POST", "/payouts", {
                "target": str(tg_user_id), "targetType": "telegram_user_id", "asset": "USDT", "amount": amt,
                "clientPayoutId": client_id, "description": description[:200]})

        async def legacy(api):
            return await self._http(api, "POST", "/app/transfer", {
                "tgUserId": int(tg_user_id), "currency": "USDT", "amount": float(amt), "transferId": client_id,
                "description": description[:200]})

        res = await self._each(lambda api: current(api) if api == "current" else legacy(api))
        status = str((res or {}).get("status") or "").lower()
        if status == "failed":
            raise XRocketError(f"payout failed: {res}")
        return res or {}

    async def invoice(self, invoice_id: str) -> dict:
        async def get(api):
            if api == "current":
                return norm_current(await self._http(api, "GET", "/invoice", params={"invoiceId": str(invoice_id)}))
            return norm_legacy(await self._http(api, "GET", f"/tg-invoices/{invoice_id}"))
        return await self._each(get)

    async def invoices(self, ids: list[str]) -> list[dict]:
        """Счета по номерам; счёт, который не удалось спросить, пропускается (спросим в следующий раз)."""
        res = await asyncio.gather(*(self.invoice(i) for i in ids), return_exceptions=True)
        out = []
        for i, r in zip(ids, res):
            if isinstance(r, BaseException):
                log.warning("xrocket invoice %s: %s", i, r)
            elif r and r.get("id"):
                out.append(r)
        return out


def paid(invoices: list[dict]) -> dict[str, dict]:
    """Оплаченные счета USDT: id → счёт (в общем виде)."""
    return {str(i["id"]): i for i in invoices if i.get("status") == "paid" and i.get("currency", "USDT") == "USDT"}


def paid_ms(inv: dict) -> int:
    return int(inv.get("paid_ms") or 0) or int(time.time() * 1000)


def received(inv: dict) -> float:
    return float(inv.get("amount") or 0)
