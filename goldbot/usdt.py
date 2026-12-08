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


def parse_plans(raw: str) -> list[tuple[int, float]]:
    """«1:0,3:10,12:20» → [(1, 0.0), (3, 10.0), (12, 20.0)] — месяцев и скидка %. Без 1 месяца — он добавляется
    первым (продлить на месяц можно всегда); повторы и ошибки пропускаются."""
    out: dict[int, float] = {}
    for part in (raw or "").split(","):
        m, _, d = part.partition(":")
        try:
            months, disc = int(m.strip()), float(d.strip() or 0)
        except ValueError:
            continue
        if 1 <= months <= 36 and months not in out:
            out[months] = min(max(disc, 0.0), 90.0)
    out.setdefault(1, 0.0)
    return sorted(out.items())


def plan_price(month_price: float, months: int, disc: float) -> float:
    """Цена за months месяцев со скидкой disc %, до цента."""
    return round(month_price * months * (1 - disc / 100), 2)


def parse_fees(raw: str) -> list[tuple[str, float]]:
    """«Binance:1,Bybit:1,Кошелёк:0» → [(«Binance», 1.0), …] — комиссия биржи за вывод USDT TRC20."""
    out = []
    for part in (raw or "").split(","):
        name, _, fee = part.rpartition(":")
        try:
            if name.strip():
                out.append((name.strip(), max(0.0, float(fee))))
        except ValueError:
            continue
    return out


def _fits(o: dict, tr: Transfer, tol: int) -> bool:
    return tr.ts >= o["created_ms"] - 60_000 and o["amount"] - tol <= tr.amount <= o["amount"] + tol


def match(orders: list[dict], transfers: list[Transfer], used: set[str],
          tolerance: float = 0.0) -> list[tuple[dict, Transfer]]:
    """Пары (заявка, перевод), перевод не раньше заявки и ещё не засчитан. Сначала — сумма до цента; потом
    перевод, который отличается от суммы заявки не больше чем на tolerance USDT (биржа взяла другую комиссию),
    но только если такая заявка одна — иначе непонятно, чей перевод (тогда подписчик присылает TxID)."""
    pairs, taken, done = [], set(used), set()
    trs = sorted(transfers, key=lambda tr: tr.ts)
    for o in sorted(orders, key=lambda o: o["created_ms"]):
        for tr in trs:
            if tr.tx_id not in taken and tr.amount == o["amount"] and _fits(o, tr, 0):
                pairs.append((o, tr))
                taken.add(tr.tx_id)
                done.add(o["id"])
                break
    tol = to_units(tolerance)
    if tol > 0:
        for tr in trs:
            if tr.tx_id in taken:
                continue
            cands = [o for o in orders if o["id"] not in done and _fits(o, tr, tol)]
            if len(cands) == 1:
                pairs.append((cands[0], tr))
                taken.add(tr.tx_id)
                done.add(cands[0]["id"])
    return pairs


def fits_txid(o: dict, tr: Transfer, tolerance: float) -> bool:
    """Подписчик прислал TxID: перевод после заявки и не меньше суммы заявки минус допуск."""
    return tr.ts >= o["created_ms"] - 60_000 and tr.amount >= o["amount"] - to_units(tolerance)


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
