"""Виртуальная сделка с новым токеном: все расходы как у настоящей покупки за USDT.

Деньги лежат в USDT. Покупка: USDT → монета сети (ETH/BNB/SOL) → токен. Продажа: токен → монета сети → USDT.
На каждом шаге платим: обмен USDT↔монета сети, комиссия DEX, комиссия бота/агрегатора, налог токена,
проскальзывание (размер сделки к ликвидности), отставание от снайперов и газ сети.

Выход: половина на x2 (ставка вернулась), четверть на x10, остаток — когда цена падает вдвое от пика
(так ловится и x100, и x1000). До x2 стоп на −70 %; после x2 остаток закрывается, если цена вернулась ко входу.
Вынули ликвидность или токен пропал из торгов — остаток стоит 0.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# газ за одну транзакцию, $ (Solana — с платой за приоритет, чтобы успеть в первые секунды)
GAS_USD = {"solana": 0.15, "bsc": 0.10, "eth": 1.50}
# одобрение токена перед первой продажей (только сети EVM)
APPROVE_USD = {"solana": 0.0, "bsc": 0.05, "eth": 0.60}
# комиссия площадки, % за сторону
DEX_FEE = {"pump-fun": 1.25, "pumpswap": 0.30, "raydium": 0.25, "raydium-clmm": 0.25, "raydium-launchlab": 1.0,
           "meteora": 0.25, "meteora-dbc": 1.0, "four-meme": 1.0, "pancakeswap_v2": 0.25, "pancakeswap-v3-bsc": 0.25,
           "uniswap_v2": 0.30, "uniswap_v3": 0.30, "uniswap-v4-ethereum": 0.30}
DEFAULT_DEX_FEE = 1.0
BOT_FEE = 1.0          # % за сторону: торговые боты в Telegram берут ~1 %, агрегаторы 0.5–0.9 %
USDT_SWAP = 0.10       # % за обмен USDT ↔ монета сети
LAG = {"all": 3.0, "fast": 3.0, "dev": 3.0, "safe": 1.0, "hype": 1.0}   # % хуже цены: впереди снайперы в том же блоке

TAKE2, TAKE10 = 2.0, 10.0
STOP_MULT = 0.30       # стоп до x2: −70 %
TRAIL = 0.50           # после x10: остаток продаётся при падении вдвое от пика
RUG_LIQ = 0.10         # ликвидность упала ниже 10 % от входа и цена рухнула — вынули ликвидность
MIN_SELL_LIQ = 100.0   # ликвидность меньше $100 — продать нечего


def impact_pct(usd: float, liq: float | None) -> float:
    """Проскальзывание пула x·y=k: при ликвидности liq (обе стороны) сделка на usd двигает цену ~2·usd/liq."""
    if not liq or liq <= 0:
        return 5.0
    return min(100.0, 200.0 * usd / liq)


def pool_out_usd(gross: float, liq: float) -> float:
    """Сколько $ реально выйдет из пула x·y=k, если продать токенов на gross $ по текущей цене.
    Во второй стороне пула liq/2 $ — больше этого не получить никогда, как бы высоко ни стояла цена."""
    half = liq / 2.0
    return half * gross / (half + gross) if half > 0 and gross > 0 else 0.0


def side_cost_pct(chain: str, dex: str, rule: str, usd: float, liq: float | None, tax: float = 0.0,
                  buy: bool = True) -> float:
    pct = DEX_FEE.get(dex, DEFAULT_DEX_FEE) + BOT_FEE + USDT_SWAP + tax + impact_pct(usd, liq)
    if buy:
        pct += LAG.get(rule, 1.0)
    return min(pct, 100.0)


@dataclass
class Position:
    chain: str
    token: str
    symbol: str
    rule: str
    dex: str
    stake: float
    entry_price: float          # рыночная цена в момент покупки
    entry_liq: float | None
    tokens: float               # сколько токенов купили (после всех расходов)
    opened_at: float
    buy_tax: float = 0.0
    sell_tax: float = 0.0
    left: float = 1.0           # доля купленных токенов, что ещё не продана
    cash: float = 0.0           # сколько USDT вернулось от продаж
    gas: float = 0.0            # газ всего
    peak: float = 0.0           # пиковая цена
    took2: bool = False
    took10: bool = False
    approved: bool = False
    status: str = "open"        # open | closed
    reason: str = ""
    closed_at: float | None = None
    last_price: float | None = None
    last_liq: float | None = None
    last_seen: float | None = None
    events: list = field(default_factory=list)
    honest: bool = False        # открыта после исправления учёта (28.12.2026): пик и продажи — по деньгам в пуле

    @property
    def mult(self) -> float:
        return (self.last_price or 0) / self.entry_price if self.entry_price else 0.0

    @property
    def peak_mult(self) -> float:
        return self.peak / self.entry_price if self.entry_price else 0.0

    def spent(self) -> float:
        return self.stake + self.gas

    def value(self) -> float:
        """Сколько USDT получили бы, если бы продали остаток сейчас (уже за вычетом расходов)."""
        if self.status == "closed" or not self.last_price:
            return 0.0
        return self._proceeds(self.left, self.last_price, self.last_liq)[0]

    def pnl(self) -> float:
        return self.cash + self.value() - self.spent()

    def _proceeds(self, frac: float, price: float, liq: float | None) -> tuple[float, float]:
        gross = self.tokens * frac * price
        if liq is None:                 # источник не знает ликвидность — берём последнюю известную
            liq = self.last_liq if self.last_liq is not None else self.entry_liq
        if liq is not None and liq < MIN_SELL_LIQ:
            return 0.0, 0.0
        gas = GAS_USD.get(self.chain, 0.2) + (0.0 if self.approved else APPROVE_USD.get(self.chain, 0.0))
        fees = DEX_FEE.get(self.dex, DEFAULT_DEX_FEE) + BOT_FEE + USDT_SWAP + self.sell_tax
        if liq is None:                 # ликвидность не знали никогда — прежний приблизительный учёт
            cost = side_cost_pct(self.chain, self.dex, self.rule, gross, liq, self.sell_tax, buy=False)
            return max(0.0, gross * (1 - cost / 100.0)), gas
        # продажа в пул x·y=k: выйдет не больше, чем лежит во второй стороне пула
        return max(0.0, pool_out_usd(gross, liq) * (1 - min(fees, 100.0) / 100.0)), gas

    def _sell(self, frac: float, price: float, liq: float | None, why: str, now: float):
        frac = min(frac, self.left)
        if frac <= 0:
            return
        usd, gas = self._proceeds(frac, price, liq)
        if usd > gas:                   # продавать за меньше, чем газ, смысла нет
            self.cash += usd
            self.gas += gas
            self.approved = True
            if self.last_liq is not None:   # деньги ушли из пула: следующей продаже достанется меньше
                self.last_liq = max(0.0, self.last_liq - 2 * usd)
        self.left -= frac
        self.events.append((now, why, round(price / self.entry_price, 2), round(usd, 2)))
        if self.left <= 1e-9:
            self.left = 0.0
            self._close(why, now)

    def _close(self, why: str, now: float):
        self.status, self.reason, self.closed_at = "closed", why, now

    def update(self, price: float | None, liq: float | None, now: float, max_hold_sec: float,
               dead_sec: float = 6 * 3600) -> list[str]:
        """Новая цена. Возвращает события: 'x10', 'x100', 'x1000' — для мгновенного сообщения админу."""
        if self.status != "open":
            return []
        out = []
        if price is None or price <= 0:
            if self.last_seen is not None and now - self.last_seen > dead_sec:
                self.left = 0.0
                self._close("исчез из торгов", now)
            return out
        prev_peak = self.peak_mult
        self.last_price, self.last_seen = price, now
        if liq is not None:
            self.last_liq = liq
        mult = price / self.entry_price
        if (liq is not None and self.entry_liq and liq < self.entry_liq * RUG_LIQ and mult < 0.2) or \
                (liq is not None and liq < MIN_SELL_LIQ):
            self.left = 0.0
            self._close("вынули ликвидность", now)
            return out              # цена из пустого пула — не пик: продать по ней нельзя
        self.peak = max(self.peak, price)
        for m in (10, 100, 1000):
            if prev_peak < m <= self.peak_mult:
                out.append(f"x{m}")
        if not self.took2 and mult >= TAKE2:
            self.took2 = True
            self._sell(0.5, price, self.last_liq, "x2: продана половина", now)
        if self.status == "open" and not self.took10 and mult >= TAKE10:
            self.took10 = True
            self._sell(0.25, price, self.last_liq, "x10: продана четверть", now)
        if self.status != "open":
            return out
        if self.took10:
            if price <= self.peak * TRAIL:
                self._sell(1.0, price, self.last_liq, f"после пика x{self.peak_mult:.0f} цена упала вдвое", now)
        elif self.took2:
            if mult <= 1.0:
                self._sell(1.0, price, self.last_liq, "после x2 цена вернулась ко входу", now)
        elif mult <= STOP_MULT:
            self._sell(1.0, price, self.last_liq, "стоп −70 %", now)
        if self.status == "open" and now - self.opened_at >= max_hold_sec:
            self._sell(1.0, price, self.last_liq, "прошло 7 дней", now)
        return out


def open_position(chain: str, token: str, symbol: str, rule: str, dex: str, stake: float, price: float,
                  liq: float | None, now: float, buy_tax: float = 0.0, sell_tax: float = 0.0) -> Position:
    cost = side_cost_pct(chain, dex, rule, stake, liq, buy_tax, buy=True)
    tokens = stake * (1 - cost / 100.0) / price
    p = Position(chain=chain, token=token, symbol=symbol, rule=rule, dex=dex, stake=stake, entry_price=price,
                 entry_liq=liq, tokens=tokens, opened_at=now, buy_tax=buy_tax, sell_tax=sell_tax,
                 gas=GAS_USD.get(chain, 0.2), peak=price, last_price=price, last_liq=liq, last_seen=now,
                 honest=True)
    return p
