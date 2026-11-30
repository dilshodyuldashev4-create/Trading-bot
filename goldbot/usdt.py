"""Оплата автоторговли в USDT (сеть TRON, TRC20) без посредников.

Как работает: подписчик получает адрес кошелька владельца (USDT_TRC20_WALLET) и точную сумму с «метку» в центах
(например 500.37 USDT) — по ней бот узнаёт, чей это перевод. Бот раз в USDT_CHECK_SEC секунд смотрит входящие
переводы на кошелёк через публичный TronGrid API и засчитывает оплату, только когда перевод уже в блокчейне и
подтверждён, токен — именно USDT (контракт TR7NHqjeKQxGTCi8q8ZEkrHmd9qdGb4Ld6t), получатель — наш кошелёк, сумма
совпадает до цента, а время перевода — после создания заявки. Один перевод засчитывается только один раз."""
from __future__ import annotations

import logging
import random
from dataclasses import dataclass

import aiohttp

log = logging.getLogger(__name__)

USDT_CONTRACT = "TR7NHqjeKQxGTCi8q8ZEkrHmd9qdGb4Ld6t"   # официальный контракт USDT в сети TRON
DECIMALS = 6                                             # 1 USDT = 1 000 000 единиц
TRONGRID = "https://api.trongrid.io"
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def valid_address(addr: str) -> bool:
    """Похоже ли на адрес TRON: 34 символа base58, начинается с T."""
    return len(addr) == 34 and addr.startswith("T") and all(c in _B58 for c in addr)


def to_units(usdt: float) -> int:
    return int(round(usdt * 10 ** DECIMALS))


def fmt_usdt(units: int) -> str:
    return f"{units / 10 ** DECIMALS:.2f}"


def pick_amount(price_usdt: float, busy: set[int], rng: random.Random | None = None) -> int | None:
    """Уникальная сумма заявки: цена + от 0.01 до 0.99 USDT, не совпадающая с открытыми заявками (busy, в единицах).
    None — все 99 меток заняты."""
    base = to_units(price_usdt)
    tags = list(range(1, 100))
    (rng or random).shuffle(tags)
    for cents in tags:
        amount = base + cents * 10 ** (DECIMALS - 2)
        if amount not in busy:
            return amount
    return None


@dataclass
class Transfer:
    tx_id: str
    amount: int          # в единицах (6 знаков)
    ts: int              # время блока, мс
    sender: str


def parse_transfers(payload: dict, wallet: str) -> list[Transfer]:
    """Из ответа TronGrid — только входящие переводы USDT на наш кошелёк."""
    out = []
    for x in payload.get("data") or []:
        token = x.get("token_info") or {}
        if token.get("address") != USDT_CONTRACT or x.get("to") != wallet:
            continue
        if x.get("type") not in (None, "Transfer"):
            continue
        try:
            out.append(Transfer(str(x["transaction_id"]), int(x["value"]), int(x["block_timestamp"]),
                                str(x.get("from") or "")))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def match(orders: list[dict], transfers: list[Transfer], used: set[str]) -> list[tuple[dict, Transfer]]:
    """Пары (заявка, перевод): сумма совпадает до единицы, перевод не раньше заявки и ещё не засчитан."""
    pairs, taken = [], set(used)
    for o in sorted(orders, key=lambda o: o["created_ms"]):
        for tr in sorted(transfers, key=lambda tr: tr.ts):
            if tr.tx_id in taken or tr.amount != o["amount"] or tr.ts < o["created_ms"] - 60_000:
                continue
            pairs.append((o, tr))
            taken.add(tr.tx_id)
            break
    return pairs


class TronGrid:
    def __init__(self, wallet: str, api_key: str = "", base: str = TRONGRID):
        self.wallet, self.api_key, self.base = wallet, api_key, base.rstrip("/")

    async def incoming(self, since_ms: int) -> list[Transfer]:
        """Подтверждённые входящие переводы USDT на кошелёк начиная с since_ms (до 200 последних)."""
        headers = {"TRON-PRO-API-KEY": self.api_key} if self.api_key else {}
        params = {"only_to": "true", "only_confirmed": "true", "limit": "200",
                  "contract_address": USDT_CONTRACT, "min_timestamp": str(max(0, since_ms))}
        url = f"{self.base}/v1/accounts/{self.wallet}/transactions/trc20"
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as s:
            async with s.get(url, params=params, headers=headers) as r:
                if r.status != 200:
                    raise RuntimeError(f"TronGrid HTTP {r.status}: {(await r.text())[:200]}")
                data = await r.json()
        if data.get("success") is False:
            raise RuntimeError(f"TronGrid error: {str(data)[:200]}")
        return parse_transfers(data, self.wallet)
