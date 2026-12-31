"""Автоторговля на счетах подписчиков MT4/MT5 через MetaApi (metaapi.cloud).

Подписчик присылает боту номер счёта, пароль и сервер брокера. Бот один раз передаёт их в MetaApi
(облако с терминалами MetaTrader), а у себя хранит только id счёта в MetaApi, номер счёта и сервер —
пароль в базу бота не попадает. Дальше по каждому сигналу бот открывает сделку на счёте подписчика
по рынку и сразу ставит у брокера Stop Loss и Take Profit (от цены брокера, а не от котировок бота:
они отличаются на несколько долларов). Когда сигнал закрывается в боте (TP/SL, новость, вручную,
«Отклонить»), бот закрывает то, что ещё открыто на счёте.
"""
from __future__ import annotations

import asyncio
import json
from datetime import timedelta
import logging
import math
import re
import secrets
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from . import prop as pr
from .data import PIP
from .market import Provider, _frame

log = logging.getLogger(__name__)

PROVISIONING = "https://mt-provisioning-api-v1.agiliumtrade.agiliumtrade.ai"
CLIENT = "https://mt-client-api-v1.{region}.agiliumtrade.ai"
MARKET = "https://mt-market-data-client-api-v1.{region}.agiliumtrade.ai"
MT_TF = {"5min": "5m", "15min": "15m", "30min": "30m", "1h": "1h", "4h": "4h", "1day": "1d"}
OK_CODES = {"TRADE_RETCODE_DONE", "TRADE_RETCODE_DONE_PARTIAL", "TRADE_RETCODE_PLACED",
            "TRADE_RETCODE_NO_CHANGES", "ERR_NO_ERROR"}
CENT_CURRENCIES = {"USC", "USX", "USc", "UScent"}

# брокеры кнопками (название на кнопке, что искать в списке серверов MetaApi); любой другой — «Другой брокер»
BROKERS: tuple[tuple[str, str], ...] = (
    ("Exness", "Exness"), ("XM", "XMGlobal"), ("RoboForex", "RoboForex"), ("Alpari", "Alpari"),
    ("FBS", "FBS"), ("IC Markets", "ICMarkets"), ("Pepperstone", "Pepperstone"), ("Tickmill", "Tickmill"),
    ("FxPro", "FxPro"), ("Octa", "Octa"), ("JustMarkets", "JustMarkets"), ("InstaForex", "InstaForex"),
    ("HFM", "HFMarkets"), ("FreshForex", "FreshForex"), ("AMarkets", "AMarkets"), ("Grand Capital", "GrandCapital"),
    ("FXTM", "ForexTime"), ("Admirals", "Admirals"), ("Vantage", "Vantage"), ("FXOpen", "FXOpen"),
)

GOLD = re.compile(r"^(XAUUSD|GOLD)", re.I)


async def _tell(progress, key: str) -> None:
    """Сообщение о ходе подключения; его сбой подключение не прерывает."""
    try:
        await progress(key)
    except Exception:  # noqa: BLE001
        log.warning("progress message %s failed", key, exc_info=True)


def retry_after(value: Any, default: float = 10) -> float:
    """Заголовок Retry-After: секунды («10») или HTTP-дата («Sun, 22 Nov 2026 23:52:20 GMT») — MetaApi
    присылает оба вида. Возвращает, сколько секунд ждать."""
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        pass
    from email.utils import parsedate_to_datetime
    try:
        when = parsedate_to_datetime(str(value))
    except (TypeError, ValueError, IndexError):
        return default
    if when.tzinfo is None:
        return default
    return max((when - _now()).total_seconds(), 0.0)


class MetaApiError(Exception):
    def __init__(self, message: str, code: str = "", status: int = 0):
        super().__init__(message)
        self.code, self.status = code, status


# MetaApi отказывает из-за баланса самого сервиса MetaApi (не брокерского счёта): 402 или текст про оплату
_BILLING = re.compile(r"insufficient (funds|balance)|top[ -]?up|billing|payment required|not enough (funds|money)|"
                      r"negative balance|balance is (too )?low|replenish", re.I)


def _error(status: int, body: Any) -> MetaApiError:
    e = _error_raw(status, body)
    if status == 402 or (not e.code and _BILLING.search(str(body))):
        e.code = "BILLING"
    return e


def _error_raw(status: int, body: Any) -> MetaApiError:
    if isinstance(body, dict):
        details = body.get("details")
        code = details.get("code", "") if isinstance(details, dict) else (details if isinstance(details, str) else "")
        msg = body.get("message") or body.get("error") or str(body)
        if isinstance(details, list):  # ValidationError: какие поля не прошли проверку
            parts = [f"{d.get('parameter', '')}: {d.get('message', '')}".strip(": ") for d in details
                     if isinstance(d, dict) and (d.get("parameter") or d.get("message"))]
            if parts:
                msg = f"{msg} ({'; '.join(parts)})"[:300]
        if not code:
            m = re.search(r"\bE_[A-Z_]+\b", str(body))
            code = m.group(0) if m else ""
        return MetaApiError(msg, code, status)
    m = re.search(r"\bE_[A-Z_]+\b", str(body))
    return MetaApiError(str(body)[:300], m.group(0) if m else "", status)


class MetaApi:
    """Тонкий клиент REST API MetaApi (без тяжёлого SDK)."""

    def __init__(self, token: str):
        self.token = token
        self._session: aiohttp.ClientSession | None = None

    async def _http(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90))
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def request(self, method: str, url: str, json: Any = None,
                      headers: dict | None = None, timeout: float = 90) -> tuple[int, Any, dict]:
        """Запрос к MetaApi. Таймаут и обрыв связи — MetaApiError с кодом TIMEOUT / NETWORK."""
        h = {"auth-token": self.token, "Accept": "application/json", **(headers or {})}
        s = await self._http()
        try:
            async with s.request(method, url, json=json, headers=h,
                                 timeout=aiohttp.ClientTimeout(total=timeout)) as r:
                try:
                    body = await r.json(content_type=None)
                except Exception:  # noqa: BLE001
                    body = await r.text()
                return r.status, body, dict(r.headers)
        except asyncio.TimeoutError as e:
            raise MetaApiError(f"MetaApi did not answer in {timeout:.0f}s", "TIMEOUT") from e
        except aiohttp.ClientError as e:
            raise MetaApiError(f"{type(e).__name__}: {e}", "NETWORK") from e

    async def _ok(self, method: str, url: str, json: Any = None, timeout: float = 90) -> Any:
        status, body, _ = await self.request(method, url, json, timeout=timeout)
        if status >= 400:
            raise _error(status, body)
        return body

    # ── provisioning ────────────────────────────────────────────────────────
    async def search_servers(self, version: int, query: str) -> dict[str, list[str]]:
        from urllib.parse import quote
        body = await self._ok("GET", f"{PROVISIONING}/known-mt-servers/{version}/search?query={quote(query)}")
        return body if isinstance(body, dict) else {}

    async def create_account(self, *, name: str, login: str, password: str, server: str, platform: str,
                             magic: int, region: str = "", max_wait: float = 600, progress=None) -> dict:
        """Создаёт счёт в MetaApi. 202 — MetaApi ещё определяет настройки брокера (у нового для MetaApi сервера
        это бывает долго): ждём и повторяем с тем же transaction-id. Не дождались — MetaApiError BROKER_SETUP.
        progress(key) — сообщить подписчику, что идёт («setup» — MetaApi настраивает сервер брокера)."""
        body = {"name": name, "login": login, "password": password, "server": server, "platform": platform,
                "magic": magic, "type": "cloud-g2", "reliability": "regular"}
        if region:
            body["region"] = region
        tid = secrets.token_hex(16)
        loop = asyncio.get_running_loop()
        start = loop.time()
        setup_told = False
        while True:
            try:  # MetaApi может долго проверять логин у брокера — ждём долго
                status, resp, headers = await self.request("POST", f"{PROVISIONING}/users/current/accounts", body,
                                                           {"transaction-id": tid}, timeout=180)
            except MetaApiError as e:
                # ответ не дошёл: повторяем с тем же transaction-id, MetaApi вернёт уже созданный счёт, а не второй
                if e.code in ("TIMEOUT", "NETWORK") and loop.time() - start < max_wait:
                    log.info("create account: %s, retrying", e)
                    await asyncio.sleep(5)
                    continue
                raise
            waited = loop.time() - start
            if status in (200, 201):
                return resp
            if status == 202:
                if waited >= max_wait:
                    raise MetaApiError(f"MetaApi is still detecting settings of {server}", "BROKER_SETUP", 202)
                if progress and not setup_told:
                    setup_told = True
                    await _tell(progress, "setup")
                delay = min(max(retry_after(headers.get("Retry-After")), 3), 60)
                await asyncio.sleep(delay)
                continue
            raise _error(status, resp)

    async def list_accounts(self, query: str) -> list[dict]:
        from urllib.parse import quote
        body = await self._ok("GET", f"{PROVISIONING}/users/current/accounts?query={quote(query)}&limit=100")
        if isinstance(body, dict):  # в новых версиях API список лежит в items
            body = body.get("items", [])
        return body or []

    async def get_account(self, account_id: str, timeout: float = 90) -> dict:
        return await self._ok("GET", f"{PROVISIONING}/users/current/accounts/{account_id}", timeout=timeout)

    async def deploy(self, account_id: str) -> None:
        await self._ok("POST", f"{PROVISIONING}/users/current/accounts/{account_id}/deploy")

    async def undeploy(self, account_id: str) -> None:
        await self._ok("POST", f"{PROVISIONING}/users/current/accounts/{account_id}/undeploy")

    async def remove(self, account_id: str) -> None:
        await self._ok("DELETE", f"{PROVISIONING}/users/current/accounts/{account_id}")

    # ── терминал ────────────────────────────────────────────────────────────
    def _client(self, account_id: str, region: str) -> str:
        return f"{CLIENT.format(region=region or 'new-york')}/users/current/accounts/{account_id}"

    async def account_info(self, account_id: str, region: str, timeout: float = 90) -> dict:
        return await self._ok("GET", f"{self._client(account_id, region)}/account-information", timeout=timeout)

    async def symbols(self, account_id: str, region: str) -> list[str]:
        body = await self._ok("GET", f"{self._client(account_id, region)}/symbols")
        return [x if isinstance(x, str) else x.get("symbol", "") for x in body or []]

    async def specification(self, account_id: str, region: str, symbol: str) -> dict:
        return await self._ok("GET", f"{self._client(account_id, region)}/symbols/{symbol}/specification")

    async def price(self, account_id: str, region: str, symbol: str) -> dict:
        return await self._ok("GET", f"{self._client(account_id, region)}/symbols/{symbol}/current-price")

    async def positions(self, account_id: str, region: str) -> list[dict]:
        return await self._ok("GET", f"{self._client(account_id, region)}/positions") or []

    async def deals_by_position(self, account_id: str, region: str, position_id: str) -> list[dict]:
        body = await self._ok("GET", f"{self._client(account_id, region)}/history-deals/position/{position_id}")
        return body.get("deals", []) if isinstance(body, dict) else (body or [])

    async def deals_by_time(self, account_id: str, region: str, start: str, end: str,
                            offset: int = 0, limit: int = 1000) -> list[dict]:
        body = await self._ok("GET", f"{self._client(account_id, region)}/history-deals/time/{start}/{end}"
                                     f"?offset={offset}&limit={limit}", timeout=30)
        return body.get("deals", []) if isinstance(body, dict) else (body or [])

    async def history_orders(self, account_id: str, region: str, start: str, end: str) -> list[dict]:
        body = await self._ok("GET", f"{self._client(account_id, region)}/history-orders/time/{start}/{end}",
                              timeout=20)
        return body.get("historyOrders", []) if isinstance(body, dict) else (body or [])

    async def trade(self, account_id: str, region: str, req: dict) -> dict:
        resp = await self._ok("POST", f"{self._client(account_id, region)}/trade", req)
        if not isinstance(resp, dict) or resp.get("stringCode") not in OK_CODES:
            code = resp.get("stringCode", "") if isinstance(resp, dict) else ""
            msg = resp.get("message", str(resp)) if isinstance(resp, dict) else str(resp)
            raise MetaApiError(msg, code)
        return resp


# ── расчёты ──────────────────────────────────────────────────────────────────
def pick_symbol(symbols: list[str], override: str = "") -> str | None:
    """Символ золота у брокера: XAUUSD, XAUUSDm, XAUUSD.r, GOLD …"""
    if override and override in symbols:
        return override
    gold = [s for s in symbols if GOLD.match(s or "")]
    if not gold:
        return None
    # сначала ровно XAUUSD, потом самое короткое (XAUUSDm лучше XAUUSD.ecn.pro)
    gold.sort(key=lambda s: (s.upper() != "XAUUSD", not s.upper().startswith("XAUUSD"), len(s)))
    return gold[0]


def demo_servers(servers: dict[str, list[str]], demo_only: bool, limit: int = 0) -> list[str]:
    """Плоский список серверов; при demo_only — сначала (или только) демо-серверы. limit — сколько кнопок
    помещается: тогда демо-серверы не обрезаются, хоть реальных у брокера и много (до половины мест — демо)."""
    flat: list[str] = []
    for lst in servers.values():
        for s in lst:
            if s not in flat:
                flat.append(s)
    is_demo = lambda s: bool(re.search(r"demo|trial|contest", s, re.I))  # noqa: E731
    if demo_only:
        demo = [s for s in flat if is_demo(s)]
        return (demo or flat)[:limit or None]
    real = [s for s in flat if not is_demo(s)]
    demo = [s for s in flat if is_demo(s)]
    if limit and len(real) + len(demo) > limit:
        keep_demo = min(len(demo), max(limit // 2, limit - len(real)))
        return real[:limit - keep_demo] + demo[:keep_demo]
    return real + demo


def calc_volume(equity: float, currency: str, sl_dist: float, risk_pct: float, max_lot: float,
                spec: dict | None = None) -> float:
    """Лот: стоп забирает не больше risk_pct % средств, с шагом и пределами брокера и не больше max_lot."""
    spec = spec or {}
    contract = float(spec.get("contractSize") or 100)
    step = float(spec.get("volumeStep") or 0.01)
    vmin = float(spec.get("minVolume") or 0.01)
    vmax = float(spec.get("maxVolume") or 100)
    usd = equity / 100 if currency in CENT_CURRENCIES else equity
    if usd <= 0 or sl_dist <= 0:
        return 0.0
    raw = usd * risk_pct / 100 / (contract * sl_dist)
    vol = math.floor(raw / step + 1e-9) * step
    vol = max(vmin, min(vol, vmax, max_lot))
    return round(vol, 2)


def _retryable(e: MetaApiError) -> bool:
    """Временные сбои: нет связи, MetaApi перегружен, терминал не развёрнут/не синхронизирован."""
    if e.code in ("TIMEOUT", "NETWORK"):
        return True
    if e.status == 429 or e.status >= 500 or e.status == 404:
        return True
    text = str(e).lower()
    return any(w in text for w in ("undeployed", "not connected", "not synchronized", "notfound", "timed out"))


def round_price(x: float, digits: int | None) -> float:
    return round(x, digits if digits is not None else 2)


@dataclass
class OpenResult:
    uid: int
    ok: bool
    volume: float = 0
    price: float = 0
    sl: float = 0
    tp: float = 0
    symbol: str = ""
    error: str = ""
    aid: int = 0            # id счёта (у подписчика их может быть несколько)
    login: str = ""


@dataclass
class CloseResult:
    uid: int
    ok: bool
    profit: float | None = None
    currency: str = ""
    already: bool = False   # брокер уже закрыл сам (по своему SL/TP)
    error: str = ""
    aid: int = 0
    login: str = ""


@dataclass
class PartialResult:
    uid: int
    ok: bool
    closed: float = 0       # закрытый объём (0 — лот слишком мал, только безубыток)
    left: float = 0         # остался в сделке
    stop: float = 0         # новый стоп (цена входа у брокера)
    error: str = ""
    aid: int = 0
    login: str = ""


def split_volume(volume: float, fraction: float, spec: dict | None = None) -> float:
    """Сколько лота закрыть при фиксации части: с шагом брокера, округление вверх (0.03 → закрыть 0.02),
    и чтобы осталось не меньше минимального лота. 0 — разделить нельзя (например, 0.01)."""
    spec = spec or {}
    step = float(spec.get("volumeStep") or 0.01)
    vmin = float(spec.get("minVolume") or 0.01)
    part = math.ceil(volume * fraction / step - 1e-9) * step
    if volume - part < vmin - 1e-9:
        part = math.floor((volume - vmin) / step + 1e-9) * step   # оставить хотя бы минимальный лот
    if part < vmin - 1e-9 or volume - part < vmin - 1e-9:
        return 0.0
    return round(part, 2)


@dataclass
class AutoTrader:
    db: Any
    api: MetaApi
    demo_only: bool = True
    risk_pct: float = 2.0
    max_lot: float = 1.0
    symbol_override: str = ""
    region: str = ""
    magic: int = 7501
    connect_timeout: float = 600
    auth_grace: float = 180           # брокер столько секунд подряд не пускает терминал — неверный логин/пароль
    poll: float = 5
    concurrency: int = 10
    retry_delays: tuple[float, ...] = (5.0, 20.0)
    # ответ на ордер потерялся (таймаут / обрыв) — столько раз ждём (секунды) и ищем сделку у брокера,
    # прежде чем отправить ордер ещё раз: терминал MetaApi показывает новую позицию не сразу
    lost_waits: tuple[float, ...] = (10.0, 20.0)
    exempt: frozenset = frozenset()   # админы: любые счета (демо, инвесторский пароль)
    free: frozenset | None = None     # кто торгует без оплаты (None — как exempt)
    real_only: bool = False           # подключать только реальные счета и проп-счета (демо — нет)
    paid_days: int = 30               # на сколько дней оплачен новый счёт
    # проп-счета FundedNext
    prop_risk_pct: float = 0.5        # риск на сделку, % от размера счёта (больше 1 % не бывает)
    prop_strong_risk_pct: float = 1.0  # риск на сильный сигнал (сильный фон новостей в ту же сторону)
    prop_guard_pct: float = 0.5       # подушка до лимитов FundedNext, % от размера счёта
    prop_max_lot: float = 5.0
    prop_risk_cap: float = 3.0        # за день все сделки вместе — не больше 3 % счёта
    prop_max_trade: float = 1.0       # потолок риска одной сделки, % счёта
    prop_day_tz: str = "Europe/Athens"  # полночь сервера FundedNext
    prop_close: str = "all"           # что закрывать у лимита: all — всё на счёте, bot — только свои, none — ничего
    prop_day_losses: int = pr.DAY_LOSSES  # после стольких Stop Loss за день — до завтра без новых сделок (0 — выкл.)
    prop_dd_pct: float = pr.DD_PCT    # баланс ниже размера счёта на столько % — риск × prop_dd_mult (0 — выкл.)
    prop_dd_mult: float = pr.DD_MULT
    # тейк на проп-счёте в стопах (0 — как в сигнале). Фиксация части, безубыток и закрытие при развороте на
    # проп-счетах не делаются: по симуляции челленджей (reports/challenge_research.md) с ними хуже
    prop_tp_r: float = 0.0
    prop_partial: bool = False        # True — на проп-счетах так же, как на обычных
    prop_sl_mult: float = 1.0         # стоп на проп-счёте — во столько раз дальше стопа сигнала (риск в $ тот же)
    prop_day_neg_only: bool = False   # стоп дня только если баланс за день в минусе
    prop_strategy_risk: dict = field(default_factory=dict)   # множитель риска проп-сделки по стратегии
    # спред у брокера больше max_spread_pct % стопа — ждём до spread_wait секунд, потом сделку не открываем
    max_spread_pct: float = 0.0
    spread_wait: float = 60
    spread_poll: float = 5
    # сверка: повторное открытие неоткрывшейся сделки — не позже стольких секунд после сигнала, не больше
    # стольких попыток и только пока цена ушла от входа сигнала меньше чем на reopen_max_r стопа
    reopen_within: float = 600
    reopen_tries: int = 2
    reopen_max_r: float = 0.3
    prop_milestones: bool = True      # сообщения «пройдено 50 % / 90 % цели этапа»
    # защита обычного счёта от плохих дней (reports/day_guard_research.md), день — по времени сервера (prop_day_tz):
    # day_losses Stop Loss сделок бота за день — до завтра без новых сделок (0 — выкл.); day_side — за день только
    # в сторону первой сделки дня; баланс ниже своего максимума на dd_pct % — риск × dd_mult (0 — выкл.)
    day_losses: int = 4
    day_side: bool = False
    dd_pct: float = 0.0
    dd_mult: float = 0.5
    # режим «Разгон» (кнопка у обычного счёта): свой риск, не больше boost_max_open сделок бота сразу; баланс
    # boost_goal или упал на boost_stop_pct % от начала — выключается сам, событие в boost_events (сообщит бот)
    boost_risk_pct: float = 2.0
    boost_max_open: int = 3
    boost_goal_x: float = 10.0
    boost_stop_pct: float = 50.0
    boost_events: list = field(default_factory=list)
    _reopen: dict = field(default_factory=dict)   # (сигнал, счёт) → сколько раз сверка уже открывала заново
    _opening: set = field(default_factory=set)    # (сигнал, счёт), по которым ордер сейчас отправляется
    _dup_seen: set = field(default_factory=set)   # лишние позиции, о которых сверка уже сообщила
    _prop_seen: set = field(default_factory=set)  # (счёт, позиция) проп-сделок, закрытых брокером, — итог уже учтён

    @property
    def free_ids(self) -> frozenset:
        return self.exempt if self.free is None else self.free

    # ── подключение ────────────────────────────────────────────────────────
    async def connect(self, uid: int, platform: str, server: str, login: str, password: str,
                      prop: dict | None = None, paid_until=None, progress=None) -> dict:
        """Подключает ещё один счёт подписчика (их может быть сколько угодно). Возвращает данные счёта
        и его id (account_id); при ошибке — MetaApiError с кодом: E_AUTH (неверный логин/пароль/сервер),
        E_SRV_NOT_FOUND, REAL_NOT_ALLOWED, NO_GOLD, TIMEOUT …
        prop — {"plan", "stage", "size"} для проп-счёта FundedNext (там свои лимиты просадки).
        paid_until — до какого времени оплачен счёт. Тот же счёт (логин и сервер) подключается заново
        вместо старого и сохраняет его оплату."""
        same = [a for a in await self.db.user_accounts(uid) if a["login"] == login and a["server"] == server]
        for old in same:  # повторное подключение того же счёта — старую запись убираем из MetaApi
            paid_until = paid_until or self.db.paid_until(old)
            await self.disconnect(old["id"])
        if paid_until is None:   # новый счёт оплачен на paid_days дней (оплату проверяет бот до подключения)
            paid_until = _now() + timedelta(days=self.paid_days)
        await self._remove_orphans(uid)
        kw = {"progress": progress} if progress else {}
        acc = await self.api.create_account(name=f"tg{uid}-{login}", login=login, password=password,
                                            server=server, platform=platform, magic=self.magic, region=self.region,
                                            **kw)
        acc_id = acc.get("id") or acc.get("_id")
        try:
            if acc.get("state") != "DEPLOYED":
                await self.api.deploy(acc_id)
            info = await self._wait_connected(acc_id, progress)
            region = info.pop("_region")
            # проп-счёт — деньги фирмы, а не подписчика: его подключаем в любом режиме. Админу можно любой счёт;
            # его реальный счёт в режиме «только демо» и счёт с инвесторским паролем — только для цен (price_only)
            demo = info.get("type") in ("ACCOUNT_TRADE_MODE_DEMO", "ACCOUNT_TRADE_MODE_CONTEST")
            admin = uid in self.exempt
            if self.demo_only and not prop and not admin and not demo:
                raise MetaApiError("real account", "REAL_NOT_ALLOWED")
            if self.real_only and not prop and not admin and demo:
                raise MetaApiError("demo account", "DEMO_NOT_ALLOWED")
            read_only = info.get("tradeAllowed") is False   # вошли по инвесторскому паролю
            if read_only and not admin:
                raise MetaApiError("investor password", "READ_ONLY")
            symbol = pick_symbol(await self.api.symbols(acc_id, region), self.symbol_override)
            if not symbol:
                raise MetaApiError("no gold symbol", "NO_GOLD")
        except Exception as e:
            if getattr(e, "code", "") == "TIMEOUT" and uid in self.exempt:
                # счёт админа не вошёл к брокеру: оставляем его в MetaApi, чтобы в кабинете app.metaapi.cloud было
                # видно состояние и ошибку; при следующей попытке подключения он уберётся сам (_remove_orphans)
                log.warning("connect %s: timeout, account %s left in MetaApi for diagnosis", uid, acc_id)
                raise
            await self._remove_quietly(acc_id)
            raise
        aid = await self.db.save_trade_account(uid, acc_id, region, platform, server, login, symbol,
                                               info.get("broker") or "", info.get("currency") or "USD",
                                               info.get("type") == "ACCOUNT_TRADE_MODE_DEMO", paid_until,
                                               read_only=read_only)
        if prop:
            bal = float(info.get("balance") or prop["size"])
            eq = float(info.get("equity") or bal)
            await self.db.set_prop(aid, prop["plan"], prop["stage"], float(prop["size"]),
                                   pr.day_key(_now(), self.prop_day_tz), bal, max(float(prop["size"]), eq))
        return {**info, "symbol": symbol, "server": server, "login": login, "account_id": aid,
                "price_only": self.price_only({"demo": int(demo), "read_only": int(read_only),
                                               "prop_plan": prop and prop.get("plan")})}

    async def _remove_orphans(self, uid: int) -> None:
        """Счета этого подписчика в MetaApi, которых нет в базе бота (прошлая попытка оборвалась), — удаляем,
        чтобы не платить за них и не держать там пароль."""
        prefix = f"tg{uid}-"
        try:
            accounts = await self.api.list_accounts(prefix)
        except Exception as e:  # noqa: BLE001
            log.info("list accounts for %s: %s", uid, e)
            return
        known = {a["meta_id"] for a in await self.db.user_accounts(uid)}   # подключённые счета не трогаем
        for a in accounts:
            if str(a.get("name", "")).startswith(prefix) and (a.get("_id") or a.get("id")) not in known:
                log.info("removing leftover MetaApi account %s of user %s", a.get("_id") or a.get("id"), uid)
                await self._remove_quietly(a.get("_id") or a.get("id"))

    async def _wait_connected(self, acc_id: str, progress=None) -> dict:
        """Ждёт, пока терминал MetaApi войдёт к брокеру. Брокер отказывает дольше auth_grace секунд
        (DISCONNECTED_FROM_BROKER) — E_AUTH сразу, не дожидаясь таймаута. Таймаут — TIMEOUT с последним
        состоянием счёта в тексте ошибки, чтобы было видно, на чём застряло."""
        waited = 0.0
        last, state, info_err = "", "", ""
        told = False
        refused = 0.0   # сколько секунд подряд брокер не пускает терминал
        while waited <= self.connect_timeout:
            if progress and not told and waited >= 60:   # терминал запускается дольше минуты — говорим, что ждём
                told = True
                await _tell(progress, "broker")
            try:
                a = await self.api.get_account(acc_id)
            except MetaApiError as e:  # MetaApi ответил с ошибкой или не ответил — пробуем ещё
                log.info("get account %s: %s", acc_id, e)
                a = {}
            last = a.get("connectionStatus", last)
            state = a.get("state", state)
            log.info("connect %s: %s %s (%.0f s)", acc_id, state, last, waited)
            if state == "DEPLOYED" and last == "DISCONNECTED_FROM_BROKER":
                refused += self.poll
                if refused >= self.auth_grace:
                    raise MetaApiError(f"broker refuses the login ({state}, {last})", "E_AUTH")
            else:
                refused = 0.0
            if a.get("state") == "DEPLOYED" and last == "CONNECTED":
                region = a.get("region") or self.region or "new-york"
                try:
                    info = await self.api.account_info(acc_id, region, timeout=30)
                    return {**info, "_region": region}
                except MetaApiError as e:  # терминал ещё синхронизируется
                    log.info("account info not ready for %s: %s", acc_id, e)
                    info_err = str(e)[:120]
            await asyncio.sleep(self.poll)
            waited += self.poll
        if last == "DISCONNECTED_FROM_BROKER":
            raise MetaApiError(f"broker refuses the login ({state}, {last})", "E_AUTH")
        detail = f"{state or '?'}, {last or '?'}" + (f"; {info_err}" if info_err else "")
        raise MetaApiError(f"connection timeout ({detail})", "TIMEOUT")

    async def _remove_quietly(self, acc_id: str) -> None:
        for call in (self.api.undeploy, self.api.remove):
            try:
                await call(acc_id)
            except Exception as e:  # noqa: BLE001
                log.info("cleanup %s %s: %s", call.__name__, acc_id, e)

    async def disconnect(self, aid: int) -> bool:
        """Отключает один счёт (aid — его id в базе бота)."""
        acc = await self.db.get_account(aid)
        if not acc:
            return False
        await self._remove_quietly(acc["meta_id"])  # пароль удаляется из MetaApi вместе со счётом
        await self.db.delete_account(aid)
        return True

    def account_risk(self, acc: dict) -> float:
        """Риск на сделку обычного счёта, %: в режиме «Разгон» — boost_risk_pct, иначе выбранный подписчиком
        (кнопка «Риск») или общий risk_pct."""
        if self.boosting(acc):
            return self.boost_risk_pct
        try:
            pct = float(acc.get("risk_pct") or 0)
        except (TypeError, ValueError):
            pct = 0.0
        return pct if pct > 0 else self.risk_pct

    def boosting(self, acc: dict) -> bool:
        """Счёт в режиме «Разгон» (только обычный счёт и только если режим есть)."""
        return bool(self.boost_risk_pct > 0 and acc.get("boost_start") and acc.get("prop_plan") not in pr.PLANS)

    async def boost_on(self, acc: dict, balance: float) -> float:
        """Включает «Разгон» от текущего баланса; возвращает баланс-цель."""
        goal = round(balance * self.boost_goal_x, 2)
        await self.db.set_boost(acc["id"], round(balance, 2), goal)
        return goal

    async def _boost_check(self, acc: dict, info: dict) -> dict:
        """Перед сделкой на счёте в «Разгоне»: цель достигнута или сработала защита — выключаем режим (сделка пойдёт с
        обычным риском) и запоминаем событие; на счёте уже boost_max_open сделок бота — MetaApiError BOOST_MAX."""
        if not self.boosting(acc):
            return acc
        bal = float(info.get("balance") or info.get("equity") or 0)
        start, goal = float(acc["boost_start"]), float(acc.get("boost_goal") or 0)
        kind = ""
        if goal and bal >= goal:
            kind = "goal"
        elif self.boost_stop_pct > 0 and bal <= start * (1 - self.boost_stop_pct / 100):
            kind = "stop"
        if kind:
            await self.db.set_boost(acc["id"], None)
            self.boost_events.append({"uid": acc["user_id"], "aid": acc["id"], "login": acc["login"], "kind": kind,
                                      "start": start, "balance": bal, "currency": info.get("currency") or ""})
            return {**acc, "boost_start": None, "boost_goal": None}
        if self.boost_max_open > 0 and await self.db.open_trades_on(acc["id"]) >= self.boost_max_open:
            raise MetaApiError(f"boost: {self.boost_max_open} trades already open", "BOOST_MAX")
        return acc

    async def statuses(self, uid: int) -> list[dict]:
        """Все счета подписчика с балансом и средствами."""
        return [await self.status(a["id"]) for a in await self.db.user_accounts(uid)]

    async def status(self, aid: int) -> dict | None:
        acc = await self.db.get_account(aid)
        if not acc:
            return None
        try:
            info = await self.api.account_info(acc["meta_id"], acc["region"])
            acc = {**acc, "balance": info.get("balance"), "equity": info.get("equity"),
                   "currency": info.get("currency") or acc.get("currency")}
        except Exception as e:  # noqa: BLE001
            acc = {**acc, "info_error": str(e)}
        return acc

    # ── сделки ─────────────────────────────────────────────────────────────
    def price_only(self, acc: dict) -> bool:
        """Счёт только для цен и свечей, сделок по нему бот не открывает: вход по инвесторскому паролю или
        реальный счёт админа в режиме «только демо»."""
        return bool(acc.get("read_only") or (self.demo_only and not acc.get("demo", 1) and not acc.get("prop_plan")))

    async def open_signal(self, sid: int, direction: int, sl_dist: float, tp_dist: float,
                          uids: set[int] | None = None, strong: bool = False, prop_only: bool = False,
                          size: float = 1.0, skip_prop: bool = False, key: str = "") -> list[OpenResult]:
        """Открывает сделку по сигналу на всех включённых счетах (uids — только у этих подписчиков).
        strong — сильный сигнал: на проп-счетах риск prop_strong_risk_pct вместо prop_risk_pct.
        prop_only — только на проп-счетах; size — множитель риска на обычных счетах (согласие стратегий);
        skip_prop — кроме проп-счетов (скоро NFP / CPI / ФРС)."""
        if await self.db.get_kv("autotrade_off") == "1":
            return []
        accounts = [a for a in await self.db.trade_accounts(enabled_only=True, exempt=self.free_ids)
                    if (uids is None or a["user_id"] in uids)
                    and not self.price_only(a)
                    and (a.get("prop_plan") or not prop_only)
                    and not (a.get("prop_plan") and skip_prop)
                    and not (a.get("prop_plan") and a.get("prop_halt"))]  # проп-счёт у лимита — не торгуем
        accounts = _one_per_login(accounts)   # один и тот же счёт MT дважды в базе — сделка всё равно одна
        sem = asyncio.Semaphore(self.concurrency)

        async def one(acc: dict) -> OpenResult:
            async with sem:
                try:
                    sd, td = self._prop_dists(acc, sl_dist, tp_dist)
                    return await self._open_retry(acc, sid, direction, sd, td, strong=strong, size=size, key=key)
                except Exception as e:  # noqa: BLE001
                    log.warning("autotrade open #%s for %s failed: %s", sid, acc["user_id"], e)
                    err = getattr(e, "code", "") or str(e)[:200]
                    if err not in ("DUPLICATE", "EMPTY"):  # уже открытую сделку не затираем; пустой счёт — тихо
                        await self.db.save_auto_trade(sid, acc["id"], acc["user_id"], None, 0, "error", err)
                    return OpenResult(acc["user_id"], False, error=err, aid=acc["id"], login=acc["login"])

        return list(await asyncio.gather(*(one(a) for a in accounts)))

    def _prop_dists(self, acc: dict, sl_dist: float, tp_dist: float) -> tuple[float, float]:
        """Стоп и тейк сделки (расстояния от входа): на проп-счёте — свои (prop_sl_mult и prop_tp_r стопов сигнала)."""
        if not acc.get("prop_plan") or self.prop_partial:
            return sl_dist, tp_dist
        return (sl_dist * max(1.0, self.prop_sl_mult),
                sl_dist * self.prop_tp_r if self.prop_tp_r > 0 else tp_dist)

    async def _open_retry(self, acc: dict, sid: int, direction: int, sl_dist: float,
                          tp_dist: float, min_lot: bool = False, strong: bool = False,
                          size: float = 1.0, key: str = "") -> OpenResult:
        """Сбой связи с MetaApi или терминал не в сети — проверяем, что счёт развёрнут, и пробуем ещё.
        Перед каждой отправкой ордера ищем сделку «goldbot #N» у брокера: если она уже есть (ответ на прошлый
        ордер потерялся, бот перезапускали, сверка повторяет), второй ордер не отправляем."""
        okey = (sid, acc["id"])
        if okey in self._opening:   # по этому сигналу на этом счёте ордер уже отправляется
            raise MetaApiError("already opening", "DUPLICATE")
        self._opening.add(okey)   # до первого await: второй такой же вызов сразу получит DUPLICATE
        try:
            if await self.db.get_auto_trade(sid, acc["id"]):   # бот уже открывал сделку по этому сигналу
                raise MetaApiError("already opened", "DUPLICATE")
            lost = False
            for attempt in range(len(self.retry_delays) + 1):
                try:
                    found = await self._find_sent(acc, sid, self.lost_waits if lost else (), history=lost)
                    if found:
                        return found
                    return await self._open_one(acc, sid, direction, sl_dist, tp_dist, min_lot, strong, size, key)
                except MetaApiError as e:
                    if e.code == "SENT":   # ордер у брокера есть (в истории), а позиции нет — уже закрылась
                        raise
                    if not _retryable(e) or attempt == len(self.retry_delays):
                        raise
                    lost = lost or e.code in ("TIMEOUT", "NETWORK") or e.status >= 500
                    log.info("autotrade open #%s for %s: %s, retrying", sid, acc["user_id"], e)
                    await self._ensure_deployed(acc["meta_id"])
                    await asyncio.sleep(self.retry_delays[attempt])
            raise AssertionError("unreachable")
        finally:
            self._opening.discard(okey)

    async def test_trade(self, uid: int, hold: float = 5) -> tuple[OpenResult, CloseResult | None]:
        """Проверка для админа: та же заявка, что по сигналу, но минимальным лотом; через hold секунд закрываем."""
        accs = await self.db.user_accounts(uid)
        if not accs:
            return OpenResult(uid, False, error="NO_ACCOUNT"), None
        # первый счёт админа, по которому можно торговать (счёт только для цен пропускаем — например, демо после него)
        acc = next((a for a in accs if not self.price_only(a)), accs[0])
        if self.price_only(acc):
            return OpenResult(uid, False, error="REAL_NOT_ALLOWED", aid=acc["id"], login=acc["login"]), None
        sid = -int(asyncio.get_running_loop().time())  # отрицательный id — не путается с сигналами
        try:
            res = await self._open_retry({**acc}, sid, 1, 10.0, 10.0, min_lot=True)
        except MetaApiError as e:
            return OpenResult(uid, False, error=f"{e.code} {e}".strip()), None
        await asyncio.sleep(hold)
        tr = await self.db.get_auto_trade(sid, acc["id"])
        try:
            closed = await self._close_one(tr) if tr else None
        except MetaApiError as e:
            closed = CloseResult(uid, False, error=f"{e.code} {e}".strip())
        return res, closed

    async def _find_open(self, acc: dict, sid: int) -> OpenResult | None:
        tag = f"goldbot #{sid}"[:26]
        for p in await self.api.positions(acc["meta_id"], acc["region"]):
            if str(p.get("comment") or "") == tag:
                vol = float(p.get("volume") or 0)
                await self.db.save_auto_trade(sid, acc["id"], acc["user_id"], str(p.get("id")), vol, "open", "")
                return OpenResult(acc["user_id"], True, vol, float(p.get("openPrice") or 0),
                                  float(p.get("stopLoss") or 0), float(p.get("takeProfit") or 0), acc["symbol"],
                                  aid=acc["id"], login=acc["login"])
        return None

    async def _sent_before(self, acc: dict, sid: int, minutes: float = 60) -> bool:
        """В истории ордеров счёта за последний час есть ордер «goldbot #N» (позиция могла уже закрыться)."""
        if sid <= 0 or not hasattr(self.api, "history_orders"):
            return False
        end = _now() + timedelta(minutes=5)
        start = end - timedelta(minutes=minutes + 5)
        fmt = "%Y-%m-%dT%H:%M:%S.000Z"
        try:
            orders = await self.api.history_orders(acc["meta_id"], acc["region"], start.strftime(fmt),
                                                   end.strftime(fmt))
        except Exception as e:  # noqa: BLE001
            log.info("history orders %s: %s", acc["login"], e)
            return False
        tag = f"goldbot #{sid}"[:26]
        return any(str(o.get("comment") or "") == tag for o in orders or [])

    async def _find_sent(self, acc: dict, sid: int, waits: tuple[float, ...] = (),
                         history: bool = False) -> OpenResult | None:
        """Сделка по сигналу уже есть у брокера? Позиция с комментарием «goldbot #N» — запоминаем её и
        возвращаем. Ордер есть только в истории (позиция закрыта) — MetaApiError SENT, второй не открываем.
        waits — после потерянного ответа ждём и смотрим ещё раз: терминал показывает сделку не сразу;
        history — смотреть и историю ордеров (только после потерянного ответа, чтобы не задерживать вход)."""
        for w in (0.0, *waits):
            if w:
                await asyncio.sleep(w)
            found = await self._find_open(acc, sid)
            if found:
                return found
            if history and await self._sent_before(acc, sid):
                raise MetaApiError("order already sent", "SENT")
        return None

    async def _ensure_deployed(self, acc_id: str) -> None:
        try:
            a = await self.api.get_account(acc_id)
        except MetaApiError as e:
            log.info("get account %s: %s", acc_id, e)
            return
        if a.get("state") in ("UNDEPLOYED", "UNDEPLOYING"):
            log.warning("account %s was %s, deploying again", acc_id, a.get("state"))
            try:
                await self.api.deploy(acc_id)
            except MetaApiError as e:
                log.warning("deploy %s: %s", acc_id, e)

    async def _open_one(self, acc: dict, sid: int, direction: int, sl_dist: float, tp_dist: float,
                        min_lot: bool = False, strong: bool = False, size: float = 1.0, key: str = "") -> OpenResult:
        if await self.db.get_auto_trade(sid, acc["id"]):
            raise MetaApiError("already opened", "DUPLICATE")
        mid, region, symbol = acc["meta_id"], acc["region"], acc["symbol"]
        info = await self.api.account_info(mid, region)
        if float(info.get("equity") or 0) <= 0 and float(info.get("balance") or 0) <= 0:
            # пустой счёт (например, только для цен): молча пропускаем, пополнят — сделки пойдут сами
            raise MetaApiError("empty account", "EMPTY")
        try:
            spec = await self.api.specification(mid, region, symbol)
        except Exception:  # noqa: BLE001
            spec = {}
        if acc.get("prop_plan") and not min_lot:
            vol = await self._prop_volume(acc, info, spec, sl_dist, strong, direction, key)
        else:
            if not min_lot:
                acc = await self._boost_check(acc, info)
            risk = self.account_risk(acc) * (1.0 if min_lot else size)
            if not min_lot:
                risk *= await self._day_guard(acc, info, direction)
            vol = calc_volume(float(info.get("equity") or info.get("balance") or 0),
                              info.get("currency") or "USD", sl_dist, risk, self.max_lot, spec)
        if min_lot and vol > 0:
            vol = round(float(spec.get("minVolume") or 0.01), 2)
        if vol <= 0:
            raise MetaApiError("no money", "NO_MONEY")
        px = await self._fair_price(mid, region, symbol, sl_dist, min_lot)
        # SL/TP от цены брокера: у бота и у брокера котировки отличаются на несколько долларов
        open_px = float(px["ask"] if direction == 1 else px["bid"])
        digits = spec.get("digits")
        sl = round_price(open_px - direction * sl_dist, digits)
        tp = round_price(open_px + direction * tp_dist, digits)
        req = {"actionType": "ORDER_TYPE_BUY" if direction == 1 else "ORDER_TYPE_SELL", "symbol": symbol,
               "volume": vol, "stopLoss": sl, "takeProfit": tp, "comment": f"goldbot #{sid}"[:26]}
        resp = await self.api.trade(mid, region, req)
        pos = str(resp.get("positionId") or resp.get("orderId") or "")
        await self.db.save_auto_trade(sid, acc["id"], acc["user_id"], pos, vol, "open", "")
        return OpenResult(acc["user_id"], True, vol, open_px, sl, tp, symbol, aid=acc["id"], login=acc["login"])

    async def _fair_price(self, mid: str, region: str, symbol: str, sl_dist: float, test: bool = False) -> dict:
        """Цена брокера с нормальным спредом: спред больше max_spread_pct % стопа (скачок на новости, ночной
        ролловер) — ждём до spread_wait секунд, не стал нормальным — MetaApiError SPREAD."""
        px = await self.api.price(mid, region, symbol)
        if self.max_spread_pct <= 0 or test or sl_dist <= 0:
            return px
        waited = 0.0
        while True:
            spread = float(px.get("ask") or 0) - float(px.get("bid") or 0)
            if spread <= sl_dist * self.max_spread_pct / 100:
                return px
            if waited >= self.spread_wait:
                raise MetaApiError(f"spread {spread:.2f} > {self.max_spread_pct:g}% of stop {sl_dist:.2f}", "SPREAD")
            await asyncio.sleep(self.spread_poll)
            waited += self.spread_poll
            px = await self.api.price(mid, region, symbol)

    # ── сверка счетов с сигналами ───────────────────────────────────────────
    async def reconcile(self, price: float | None = None) -> list[dict]:
        """Раз в минуту: на каждом счёте сделки бота совпадают с сигналами. Возвращает события:
        sl_fixed — у сделки не было Stop Loss, бот поставил; zombie — сигнал закрыт, а сделка ещё открыта
        (обычный счёт), бот закрыл; reopened / reopen_failed — сделка по свежему сигналу не открылась, бот повторил."""
        if await self.db.get_kv("autotrade_off") == "1":
            return []
        rows = await self.db.open_auto_trades()
        if not rows:
            return []
        accounts = {a["id"]: a for a in await self.db.trade_accounts(enabled_only=True, exempt=self.free_ids)}
        events: list[dict] = []
        by_acc: dict[int, list[dict]] = {}
        tracked = {str(r["position_id"]) for r in rows if r.get("position_id")}   # позиции, которые ведёт бот
        for r in rows:
            if r["account_id"] in accounts:
                by_acc.setdefault(r["account_id"], []).append(r)
        for aid, trs in by_acc.items():
            acc = accounts[aid]
            try:
                events += await self._reconcile_one(acc, trs, price, tracked)
            except Exception as e:  # noqa: BLE001
                log.info("reconcile %s (%s): %s", acc["login"], acc["user_id"], e)
        return events

    async def _reconcile_one(self, acc: dict, trs: list[dict], price: float | None,
                             tracked: set[str] | None = None) -> list[dict]:
        mid, region = acc["meta_id"], acc["region"]
        tag = {"uid": acc["user_id"], "aid": acc["id"], "login": acc["login"]}
        positions = {str(p.get("id")): p for p in await self.api.positions(mid, region)}
        events: list[dict] = []
        spec: dict | None = None
        for tr in trs:
            sid = tr["signal_id"]
            if tr["status"] == "open":
                pos = positions.get(str(tr["position_id"]))
                if pos is not None:
                    events += await self._close_duplicates(acc, tr, pos, positions, tracked, tag)
                if pos is None:
                    if acc.get("prop_plan"):   # проп-сделка закрылась у брокера: убыток — стоп дня
                        await self._prop_broker_closed(acc, tr)
                    continue   # брокер закрыл по SL/TP — итог бот пришлёт, когда закроется сигнал
                if tr["signal_status"] != "open":
                    if acc.get("prop_plan") and not self.prop_partial:
                        continue
                    if _fresh(tr.get("signal_closed_at"), 120):
                        continue   # сигнал только что закрылся — его сделки сейчас закрывает сам бот   # проп-счёт после безубытка/разворота сигнала ведёт свои SL/TP у брокера
                    res = await self._close_one(tr)
                    events.append({**tag, "kind": "zombie", "sid": sid, "profit": res.profit,
                                   "currency": res.currency})
                    continue
                if not float(pos.get("stopLoss") or 0):
                    if spec is None:
                        try:
                            spec = await self.api.specification(mid, region, acc["symbol"])
                        except Exception:  # noqa: BLE001
                            spec = {}
                    d = 1 if "BUY" in str(pos.get("type") or "").upper() else -1
                    op = float(pos.get("openPrice") or 0)
                    # стоп как при открытии: на проп-счёте — PROP_SL_MULT стопов сигнала (под него считали лот)
                    dist = self._prop_dists(acc, abs(tr["entry"] - tr["sl"]), abs(tr["tp"] - tr["entry"]))[0]
                    stop = op if tr.get("part_at") and (not acc.get("prop_plan") or self.prop_partial) else op - d * dist
                    req = {"actionType": "POSITION_MODIFY", "positionId": str(pos.get("id")),
                           "stopLoss": round_price(stop, spec.get("digits"))}
                    if pos.get("takeProfit"):
                        req["takeProfit"] = float(pos["takeProfit"])
                    await self.api.trade(mid, region, req)
                    events.append({**tag, "kind": "sl_fixed", "sid": sid, "stop": req["stopLoss"]})
                continue
            # status == "error": сделка не открылась — повторяем, пока сигнал свежий и цена недалеко от входа
            if tr["signal_status"] != "open" or (tr.get("error") or "") in NO_REOPEN:
                continue
            if (tr.get("prop_only") and not acc.get("prop_plan")) or (acc.get("prop_plan") and acc.get("prop_halt")):
                continue
            tries = self._reopen.get((sid, acc["id"]), 0)
            if tries >= self.reopen_tries or not _fresh(tr["signal_at"], self.reopen_within):
                continue
            dist = abs(tr["entry"] - tr["sl"])
            if price is not None and dist and tr["direction"] * (price - tr["entry"]) > self.reopen_max_r * dist:
                continue   # цена ушла к тейку — поздно входить
            self._reopen[(sid, acc["id"])] = tries + 1
            mine = next((p for p in positions.values() if p.get("comment") == f"goldbot #{sid}"), None)
            if mine is not None:   # ордер дошёл до брокера, хоть ответ и потерялся — просто запоминаем сделку
                await self.db.save_auto_trade(sid, acc["id"], acc["user_id"], str(mine.get("id")),
                                              float(mine.get("volume") or 0), "open", "")
                continue
            if await self._sent_before(acc, sid):   # ордер был, позиция уже закрыта — второй раз не входим
                await self.db.save_auto_trade(sid, acc["id"], acc["user_id"], None, 0, "error", "SENT")
                continue
            await self.db.delete_auto_trade(sid, acc["id"])
            sd, td = self._prop_dists(acc, dist, abs(tr["tp"] - tr["entry"]))
            size = float(tr.get("size") or 1.0)
            try:
                res = await self._open_retry(acc, sid, tr["direction"], sd, td, size=size,
                                             key=tr.get("strategy") or "")
                events.append({**tag, "kind": "reopened", "sid": sid, "result": res})
            except Exception as e:  # noqa: BLE001
                err = getattr(e, "code", "") or str(e)[:200]
                await self.db.save_auto_trade(sid, acc["id"], acc["user_id"], None, 0, "error", err)
                events.append({**tag, "kind": "reopen_failed", "sid": sid, "error": err})
        return events

    async def _close_duplicates(self, acc: dict, tr: dict, pos: dict, positions: dict[str, dict],
                                tracked: set[str] | None, tag: dict) -> list[dict]:
        """По одному сигналу на счёте две позиции бота «goldbot #N» — лишнюю (её бот не ведёт: без фиксации,
        безубытка и закрытия по сигналу) закрываем и сообщаем."""
        sid = tr["signal_id"]
        name = f"goldbot #{sid}"[:26]
        extra = [p for pid, p in positions.items()
                 if pid != str(pos.get("id")) and pid not in (tracked or set())
                 and str(p.get("comment") or "") == name]
        events = []
        for p in extra:
            pid = str(p.get("id"))
            if (acc["id"], pid) in self._dup_seen:
                continue
            self._dup_seen.add((acc["id"], pid))
            try:
                await self.api.trade(acc["meta_id"], acc["region"], {"actionType": "POSITION_CLOSE_ID", "positionId": pid})
                profit = float(p.get("profit") or 0) + float(p.get("swap") or 0) + float(p.get("commission") or 0)
                events.append({**tag, "kind": "duplicate", "sid": sid, "position": pid,
                               "volume": float(p.get("volume") or 0), "profit": profit,
                               "currency": acc.get("currency") or "USD"})
            except Exception as e:  # noqa: BLE001
                log.warning("close duplicate %s #%s on %s: %s", pid, sid, acc["login"], e)
                events.append({**tag, "kind": "reopen_failed", "sid": sid,
                               "error": f"лишняя сделка {pid} не закрылась: {getattr(e, 'code', '') or e}"})
        return events

    # ── проп-счета ──────────────────────────────────────────────────────────
    async def _prop_volume(self, acc: dict, info: dict, spec: dict, sl_dist: float, strong: bool = False,
                           direction: int = 0, key: str = "") -> float:
        """Лот на проп-счёте: не больше prop_risk_pct % (≤ 1 %) и так, чтобы стоп этой сделки вместе со
        стопами уже открытых не довёл счёт до дневного или общего лимита FundedNext."""
        balance = float(info.get("balance") or 0)
        equity = float(info.get("equity") or balance)
        acc = await self._prop_roll(acc, balance)
        goal = pr.target_balance(acc)
        if goal is not None and balance + 1e-6 >= goal:
            # цель этапа уже есть: дальше только минимальный лот, чтобы набрать торговые дни и не потерять результат
            return round(float(spec.get("minVolume") or 0.01), 2)
        positions = [p for p in await self.api.positions(acc["meta_id"], acc["region"])
                     if not p.get("symbol") or p.get("symbol") == acc["symbol"]]
        contract = float(spec.get("contractSize") or 100)
        await self._prop_scan_closed(acc, {str(p.get("id")) for p in positions})
        if direction and any(_bot_side(p) == -direction for p in positions):
            # сделка бота в другую сторону ещё открыта (у обычного сигнала мог быть безубыток, на проп-счёте его нет):
            # встречную не открываем — в симуляции челленджей встречных сделок нет
            raise MetaApiError("prop: opposite bot trade is open", "PROP_SIDE")
        if await self._day_stopped(acc, balance):
            await self.db.update_prop_state(acc["id"], prop_halt="loss")
            raise MetaApiError("prop day stop after a stop loss", "PROP_DAY_LOSS")
        risk = (self.prop_strong_risk_pct if strong else self.prop_risk_pct) * self.prop_strategy_risk.get(key, 1.0)
        risk = pr.account_risk(acc, risk, balance, self.prop_dd_pct, self.prop_dd_mult)
        budget, reason = pr.risk_budget(acc, equity, positions, risk, self.prop_guard_pct, contract,
                                        min(self.prop_risk_cap, pr.DAILY_CAP_PCT), self.prop_max_trade)
        vol = pr.volume_for(budget, sl_dist, spec, self.prop_max_lot)
        if vol <= 0:
            raise MetaApiError(f"prop limit ({reason}, budget {budget:.2f})", "PROP_LIMIT")
        return vol

    async def _prop_roll(self, acc: dict, balance: float) -> dict:
        """Новый торговый день FundedNext: запоминаем баланс на начало дня, снимаем дневную остановку."""
        today = pr.day_key(_now(), self.prop_day_tz)
        if acc.get("prop_day") == today:
            return acc
        upd = {"prop_day": today, "prop_day_balance": balance}
        if acc.get("prop_halt") in ("daily", "loss"):
            upd["prop_halt"] = ""
        await self.db.update_prop_state(acc["id"], **upd)
        return {**acc, **upd, "_new_day": acc.get("prop_halt") in ("daily", "loss")}

    async def _day_stopped(self, acc: dict, balance: float | None = None) -> bool:
        """Сегодня (по времени FundedNext) уже было prop_day_losses убыточных сделок бота на проп-счёте:
        по сигналам, закрытым по Stop Loss, и по проп-сделкам, которые брокер закрыл в минус сам (после безубытка
        или разворота сигнала проп-сделка идёт к своему исходному SL — статус сигнала этого не покажет)."""
        if self.prop_day_losses <= 0:
            return False
        if (self.prop_day_neg_only and balance is not None
                and balance >= float(acc.get("prop_day_balance") or balance) - 1e-6):
            return False   # PROP_DAY_NEG_ONLY: за день баланс не в минусе (тейк перекрыл стоп) — торгуем дальше
        since = pr.day_start(_now(), self.prop_day_tz)
        sids = set(await self.db.stop_loss_signals_since(acc["id"], since))
        try:
            noted = json.loads(await self.db.get_kv(f"prop_loss:{acc['id']}") or "{}")
        except ValueError:
            noted = {}
        if noted.get("day") == pr.day_key(_now(), self.prop_day_tz):
            sids |= set(noted.get("sids") or [])
        return len(sids) >= self.prop_day_losses

    async def _prop_scan_closed(self, acc: dict, open_ids: set[str]) -> None:
        """Перед новой сделкой: проп-сделки бота, которых уже нет у брокера, — проверить на убыток (не ждать сверки)."""
        for tr in await self.db.open_auto_trades():
            if tr["account_id"] == acc["id"] and tr["status"] == "open" and str(tr["position_id"]) not in open_ids:
                try:
                    await self._prop_broker_closed(acc, tr)
                except Exception as e:  # noqa: BLE001
                    log.info("prop closed check %s: %s", tr["position_id"], e)

    async def _prop_broker_closed(self, acc: dict, tr: dict) -> None:
        """Проп-сделку закрыл брокер (SL/TP): убыток, закрытый сегодня по времени FundedNext, запоминаем для стопа дня."""
        pos = str(tr.get("position_id") or "")
        key = (acc["id"], pos)
        if not pos or key in self._prop_seen:
            return
        deals = await self.api.deals_by_position(acc["meta_id"], acc["region"], pos)
        exits = [d for d in deals or [] if "OUT" in str(d.get("entryType") or "").upper()]
        if not exits:
            return   # история у брокера ещё не обновилась — проверим при следующей сверке
        self._prop_seen.add(key)
        profit = sum(float(d.get(k) or 0) for d in deals for k in ("profit", "commission", "swap"))
        when = _parse_time(exits[-1].get("time")) or _now()
        today = pr.day_key(_now(), self.prop_day_tz)
        if profit < 0 and pr.day_key(when, self.prop_day_tz) == today:
            k = f"prop_loss:{acc['id']}"
            try:
                noted = json.loads(await self.db.get_kv(k) or "{}")
            except ValueError:
                noted = {}
            sids = set(noted.get("sids") or []) if noted.get("day") == today else set()
            sids.add(int(tr["signal_id"]))
            await self.db.set_kv(k, json.dumps({"day": today, "sids": sorted(sids)}))
            log.info("prop loss %.2f on %s (#%s): day stop counts it", profit, acc["login"], tr["signal_id"])
        if tr.get("signal_status") not in (None, "open") and not _fresh(tr.get("signal_closed_at"), 300):
            await self.db.set_auto_trade_status(tr["signal_id"], acc["id"], "closed")   # сигнал уже отчитан

    async def _day_guard(self, acc: dict, info: dict, direction: int) -> float:
        """Защита обычного счёта перед новой сделкой: стоп дня (DAY_LOSS), только сторона первой сделки дня
        (DAY_SIDE) — MetaApiError; иначе множитель риска (меньше 1 в просадке от максимума баланса)."""
        since = pr.day_start(_now(), self.prop_day_tz)
        if self.day_losses > 0 and await self.db.stop_losses_since(acc["id"], since) >= self.day_losses:
            raise MetaApiError(f"{self.day_losses} stop losses today", "DAY_LOSS")
        if self.day_side:
            first = await self.db.first_direction_since(acc["id"], since)
            if first and first != direction:
                raise MetaApiError("against today's first trade", "DAY_SIDE")
        if self.dd_pct <= 0:
            return 1.0
        balance = float(info.get("balance") or 0)
        key = f"peak_balance:{acc['id']}"
        peak = max(float(await self.db.get_kv(key) or 0), balance)
        if balance > 0 and peak > float(await self.db.get_kv(key) or 0):
            await self.db.set_kv(key, f"{peak:.2f}")
        return self.dd_mult if balance > 0 and balance <= peak * (1 - self.dd_pct / 100) else 1.0

    async def _close_all(self, acc: dict) -> int:
        """Закрывает позиции на счёте (prop_close: all — все, bot — только открытые ботом)."""
        if self.prop_close == "none":
            return 0
        n = 0
        for p in await self.api.positions(acc["meta_id"], acc["region"]):
            if self.prop_close == "bot" and not str(p.get("comment") or "").startswith("goldbot"):
                continue
            try:
                await self.api.trade(acc["meta_id"], acc["region"],
                                     {"actionType": "POSITION_CLOSE_ID", "positionId": str(p.get("id"))})
                n += 1
            except MetaApiError as e:
                log.warning("prop close %s for %s: %s", p.get("id"), acc["user_id"], e)
        await self.db.close_account_auto_trades(acc["id"])
        return n

    async def prop_check(self) -> list[dict]:
        """Проверка проп-счетов (раз в ~20 с). Следит за средствами с учётом открытых сделок; у лимита
        закрывает сделки и останавливает торговлю; отмечает торговые дни и прохождение этапа.
        Возвращает события для сообщений подписчикам: halt / new_day / passed."""
        events: list[dict] = []
        accounts = [a for a in await self.db.trade_accounts(enabled_only=True, exempt=self.free_ids)
                    if a.get("prop_plan") in pr.PLANS]
        for acc in accounts:
            try:
                events += await self._prop_check_one(acc)
            except Exception as e:  # noqa: BLE001
                log.info("prop check for %s: %s", acc["user_id"], e)
        return events

    async def _prop_check_one(self, acc: dict) -> list[dict]:
        uid, aid, events = acc["user_id"], acc["id"], []
        tag = {"uid": uid, "aid": aid, "login": acc["login"]}
        info = await self.api.account_info(acc["meta_id"], acc["region"], timeout=30)
        balance = float(info.get("balance") or 0)
        equity = float(info.get("equity") or balance)
        if balance <= 0:
            return events
        acc = await self._prop_roll(acc, balance)
        if acc.pop("_new_day", False):
            events.append({**tag, "kind": "new_day"})
        today = acc["prop_day"]
        upd: dict = {}
        if abs(balance - float(acc.get("prop_day_balance") or balance)) > 0.005 and acc.get("prop_last_day") != today:
            upd["prop_days"] = int(acc.get("prop_days") or 0) + 1   # сегодня была закрытая сделка
            upd["prop_last_day"] = today
        if equity > float(acc.get("prop_peak") or 0):
            upd["prop_peak"] = equity
        if equity < float(acc.get("prop_min_equity") or equity + 1):
            upd["prop_min_equity"] = equity
        day_loss = float(acc.get("prop_day_balance") or balance) - equity
        if day_loss > float(acc.get("prop_worst_day") or 0):
            upd["prop_worst_day"] = day_loss
        acc = {**acc, **upd}
        lim = pr.limits(acc, equity, min(self.prop_risk_cap, pr.DAILY_CAP_PCT))
        if not acc.get("prop_halt"):
            if lim.room <= 0 or lim.hard_room <= float(acc["prop_size"]) * self.prop_guard_pct / 100:
                upd["prop_halt"] = lim.binding
                closed = await self._close_all(acc)
                events.append({**tag, "kind": "halt", "limit": lim.binding, "equity": equity,
                               "floor": lim.floor, "closed": closed, "acc": {**acc, **upd}})
            elif pr.phase_passed(acc, balance) and not await self.api.positions(acc["meta_id"], acc["region"]):
                # этап пройден и всё закрыто: отключаемся от этого счёта, бот попросит счёт следующего этапа
                report = {**acc, **upd, "balance": balance}
                await self.disconnect(aid)
                nxt = pr.next_stage(acc)
                # оплаченные дни переходят на счёт следующего этапа — второй раз платить не нужно
                await self.db.set_kv(f"prop_next:{uid}", json.dumps(
                    {"plan": acc["prop_plan"], "stage": nxt, "size": acc["prop_size"],
                     "platform": acc.get("platform") or "mt5", "paid_until": acc.get("paid_until")}))
                events.append({**tag, "kind": "passed", "acc": report, "next": nxt})
                return events
            elif await self._day_stopped(acc, balance):
                # стоп по сделке бота: до полуночи FundedNext новых сделок нет, открытые идут до своих SL/TP
                upd["prop_halt"] = "loss"
                events.append({**tag, "kind": "loss_stop"})
        if self.prop_milestones and not acc.get("prop_halt") and not upd.get("prop_halt"):
            events += await self._milestones(acc, balance, tag)
        if upd:
            await self.db.update_prop_state(aid, **upd)
        return events

    async def _milestones(self, acc: dict, balance: float, tag: dict) -> list[dict]:
        """Пройдено 50 % / 90 % цели этапа — одно сообщение на каждую отметку (самую высокую из новых)."""
        frac = pr.progress(acc, balance)
        if frac is None or frac >= 1:
            return []   # цель уже есть — о прохождении этапа отдельное сообщение
        base = f"prop_ms:{acc['id']}:{acc.get('prop_stage')}"
        for m in (90, 50):
            if frac * 100 >= m:
                if await self.db.get_kv(f"{base}:{m}"):
                    return []
                for lower in (90, 50):
                    if lower <= m:
                        await self.db.set_kv(f"{base}:{lower}", "1")
                return [{**tag, "kind": "milestone", "pct": m, "frac": frac, "balance": balance, "acc": acc}]
        return []

    async def partial_signal(self, sid: int, fraction: float) -> list[PartialResult]:
        """Фиксация части прибыли по сигналу: на каждом счёте закрыть fraction позиции и перенести стоп в безубыток."""
        prop = set() if self.prop_partial else await self._prop_ids()
        trades = [tr for tr in await self.db.auto_trades(sid, status="open") if tr["account_id"] not in prop
                  and not await self.db.get_kv(f"partial_done:{sid}:{tr['account_id']}")]
        sem = asyncio.Semaphore(self.concurrency)

        async def one(tr: dict) -> PartialResult:
            async with sem:
                try:
                    for attempt in range(len(self.retry_delays) + 1):
                        try:
                            res = await self._partial_one(tr, fraction)
                            break
                        except MetaApiError as e:   # нет связи, терминал не в сети — пробуем ещё
                            if not _retryable(e) or attempt == len(self.retry_delays):
                                raise
                            log.info("autotrade partial #%s for %s: %s, retrying", sid, tr["user_id"], e)
                            await self._ensure_deployed((await self.db.get_account(tr["account_id"]) or {})
                                                        .get("meta_id", ""))
                            await asyncio.sleep(self.retry_delays[attempt])
                    if res.ok or res.error == "CLOSED":
                        await self.db.set_kv(f"partial_done:{sid}:{tr['account_id']}", "1")
                    return res
                except Exception as e:  # noqa: BLE001
                    log.warning("autotrade partial #%s for %s failed: %s", sid, tr["user_id"], e)
                    return PartialResult(tr["user_id"], False, error=getattr(e, "code", "") or str(e)[:200],
                                         aid=tr["account_id"])

        return list(await asyncio.gather(*(one(tr) for tr in trades)))

    async def _partial_one(self, tr: dict, fraction: float) -> PartialResult:
        uid, aid = tr["user_id"], tr["account_id"]
        acc = await self.db.get_account(aid)
        if not acc:
            return PartialResult(uid, False, error="NO_ACCOUNT", aid=aid)
        mid, region = acc["meta_id"], acc["region"]
        pos = await self._find_position(acc, tr)
        if pos is None:
            return PartialResult(uid, False, error="CLOSED", aid=aid, login=acc["login"])  # брокер уже закрыл
        pos_id = str(pos.get("id"))
        try:
            spec = await self.api.specification(mid, region, acc["symbol"])
        except Exception:  # noqa: BLE001
            spec = {}
        vol = float(pos.get("volume") or tr.get("volume") or 0)
        key = f"partial_vol:{tr['signal_id']}:{aid}"
        done = await self.db.get_kv(key)
        if done is not None:          # часть закрыта прошлой попыткой, не получился только перенос стопа
            part = float(done)
        elif tr.get("volume") and vol < float(tr["volume"]) - 1e-9:
            part = 0.0                # объём уже меньше открытого — подписчик закрыл часть сам
        else:
            part = split_volume(vol, fraction, spec)
            if part > 0:
                await self.api.trade(mid, region,
                                     {"actionType": "POSITION_PARTIAL", "positionId": pos_id, "volume": part})
                vol = round(vol - part, 2)
            await self.db.set_kv(key, str(part))
        open_px = float(pos.get("openPrice") or 0)
        stop = round_price(open_px, spec.get("digits"))
        d = 1 if str(pos.get("type", "")).endswith("BUY") else -1 if str(pos.get("type", "")).endswith("SELL") else 0
        cur = float(pos.get("stopLoss") or 0)
        at_be = bool(cur) and d != 0 and d * (cur - open_px) >= -1e-9   # стоп уже в безубытке или лучше
        if not at_be:
            req = {"actionType": "POSITION_MODIFY", "positionId": pos_id, "stopLoss": stop}
            if pos.get("takeProfit"):
                req["takeProfit"] = float(pos["takeProfit"])
            await self.api.trade(mid, region, req)
        return PartialResult(uid, True, part, round(vol, 2), stop, aid=aid,
                             login=acc["login"])

    async def _find_position(self, acc: dict, tr: dict) -> dict | None:
        """Позиция сделки у брокера: по номеру, а если номер в ответе на открытие был другой (номер ордера,
        а не позиции) — по комментарию «goldbot #N»; найденный номер запоминаем."""
        positions = await self.api.positions(acc["meta_id"], acc["region"])
        pos_id = str(tr.get("position_id") or "")
        pos = next((p for p in positions if str(p.get("id")) == pos_id), None)
        if pos is None:
            tag = f"goldbot #{tr['signal_id']}"[:26]
            found = [p for p in positions if str(p.get("comment") or "") == tag]
            if len(found) == 1:
                pos = found[0]
                log.warning("autotrade #%s for %s: position %s not found, using %s by comment", tr["signal_id"],
                            tr["user_id"], pos_id, pos.get("id"))
                await self.db.save_auto_trade(tr["signal_id"], tr["account_id"], tr["user_id"], str(pos.get("id")),
                                              float(tr.get("volume") or pos.get("volume") or 0), "open", "")
        return pos

    async def _prop_ids(self) -> set[int]:
        return {a["id"] for a in await self.db.trade_accounts() if a.get("prop_plan")}

    async def close_signal(self, sid: int, uids: set[int] | None = None, skip_prop: bool = False,
                           only_prop: bool = False) -> list[CloseResult]:
        """Закрывает по рынку всё, что ещё открыто по сигналу (uids — только у этих подписчиков;
        skip_prop — кроме проп-счетов: безубыток и разворот их не касаются, у них свои SL/TP у брокера;
        only_prop — только проп-счета: перед NFP / CPI / ФРС)."""
        prop = await self._prop_ids() if (skip_prop and not self.prop_partial) or only_prop else set()
        trades = [tr for tr in await self.db.auto_trades(sid, status="open")
                  if (uids is None or tr["user_id"] in uids)
                  and ((tr["account_id"] in prop) if only_prop else (tr["account_id"] not in prop))]
        sem = asyncio.Semaphore(self.concurrency)

        async def one(tr: dict) -> CloseResult:
            async with sem:
                try:
                    return await self._close_one(tr)
                except Exception as e:  # noqa: BLE001
                    log.warning("autotrade close #%s for %s failed: %s", sid, tr["user_id"], e)
                    return CloseResult(tr["user_id"], False, error=getattr(e, "code", "") or str(e)[:200],
                                       aid=tr["account_id"])

        return list(await asyncio.gather(*(one(tr) for tr in trades)))

    # ── итоги сделок у брокера ─────────────────────────────────────────────
    async def sync_results(self, give_up_days: float = 3) -> int:
        """Забирает из истории сделок MetaApi итог закрытых сделок бота (цена входа/выхода, прибыль с комиссией
        и свопом) и сохраняет в базу. Один запрос истории на счёт. Возвращает, сколько сделок сохранено."""
        rows = await self.db.pending_auto_results()
        by_acc: dict[int, list[dict]] = {}
        for r in rows:
            by_acc.setdefault(r["account_id"], []).append(r)
        saved = 0
        for aid, trs in by_acc.items():
            acc = await self.db.get_account(aid)
            if not acc:   # счёт отключили и удалили — историю уже не получить
                for tr in trs:
                    await self.db.save_auto_result(tr["signal_id"], aid, synced=2)
                continue
            try:
                saved += await self._sync_account(acc, trs, give_up_days)
            except Exception as e:  # noqa: BLE001
                log.info("sync results %s: %s", acc["login"], e)
        return saved

    async def _sync_account(self, acc: dict, trs: list[dict], give_up_days: float) -> int:
        mid, region = acc["meta_id"], acc["region"]
        fmt = "%Y-%m-%dT%H:%M:%S.000Z"
        first = min(_parse_time(tr["created_at"]) or _now() for tr in trs) - timedelta(hours=1)
        start, end = first.strftime(fmt), (_now() + timedelta(hours=1)).strftime(fmt)
        by_pos: dict[str, list[dict]] = {}
        page = 1000
        for n in range(50):   # не больше 50 000 сделок за раз
            deals = await self.api.deals_by_time(mid, region, start, end, offset=n * page, limit=page)
            for d in deals or []:
                if d.get("positionId"):
                    by_pos.setdefault(str(d["positionId"]), []).append(d)
            if len(deals or []) < page:
                break
        saved = 0
        for tr in trs:
            res = position_result(by_pos.get(str(tr["position_id"]), []))
            if res:
                await self.db.save_auto_result(tr["signal_id"], acc["id"], currency=acc.get("currency") or "USD",
                                               **res)
                saved += 1
            elif str(tr["position_id"]) not in by_pos and not _fresh(tr["created_at"], give_up_days * 86400):
                await self.db.save_auto_result(tr["signal_id"], acc["id"], synced=2)   # у брокера такой нет
        return saved

    async def _close_one(self, tr: dict) -> CloseResult:
        uid, sid, aid = tr["user_id"], tr["signal_id"], tr["account_id"]
        acc = await self.db.get_account(aid)
        if not acc:
            await self.db.set_auto_trade_status(sid, aid, "closed")
            return CloseResult(uid, False, error="NO_ACCOUNT", aid=aid)
        mid, region = acc["meta_id"], acc["region"]
        found = await self._find_position(acc, tr)
        already = found is None
        pos = str(found.get("id")) if found else tr["position_id"]
        if not already:
            await self.api.trade(mid, region, {"actionType": "POSITION_CLOSE_ID", "positionId": pos})
        await self.db.set_auto_trade_status(sid, aid, "closed")
        profit = None
        try:
            await asyncio.sleep(1)
            deals = await self.api.deals_by_position(mid, region, pos)
            if deals:
                profit = round(sum(float(d.get(k) or 0) for d in deals for k in ("profit", "commission", "swap")), 2)
        except Exception as e:  # noqa: BLE001
            log.info("deals for %s: %s", pos, e)
        return CloseResult(uid, True, profit, acc.get("currency") or "USD", already, aid=aid, login=acc["login"])


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


def position_result(deals: list[dict]) -> dict | None:
    """Итог позиции по её сделкам у брокера: средняя цена входа и выхода, прибыль с комиссией и свопом,
    время закрытия. None — позиция ещё открыта (закрыта не вся) или сделок нет."""
    ins, outs = [], []
    for d in deals or []:
        et = str(d.get("entryType") or "").upper()
        if "OUT" in et:
            outs.append(d)
        elif et.endswith("IN"):
            ins.append(d)
    vol = lambda ds: sum(float(d.get("volume") or 0) for d in ds)  # noqa: E731
    vin, vout = vol(ins), vol(outs)
    if not outs or vin <= 0 or vout + 1e-6 < vin:
        return None

    def avg(ds):
        v = vol(ds)
        return round(sum(float(d.get("price") or 0) * float(d.get("volume") or 0) for d in ds) / v, 5) if v else None
    profit = sum(float(d.get(k) or 0) for d in deals for k in ("profit", "commission", "swap"))
    times = [t for t in (_parse_time(d.get("time")) for d in outs) if t is not None]
    return {"open_price": avg(ins), "close_price": avg(outs), "profit": round(profit, 2),
            "closed_at": (max(times) if times else _now()).isoformat()}


def summarize_results(rows: list[dict]) -> dict:
    """Итог закрытых у брокера сделок: прибыль по валютам счетов, сколько сделок и в плюсе,
    проскальзывание входа против цены сигнала (среднее и худшее, в пипсах)."""
    pnl: dict[str, float] = {}
    slips: list[float] = []
    for r in rows:
        cur = r.get("currency") or "USD"
        pnl[cur] = round(pnl.get(cur, 0.0) + float(r.get("profit") or 0), 2)
        sp = slippage_pips(int(r.get("direction") or 0), r.get("signal_entry"), r.get("open_price"))
        if sp is not None:
            slips.append(sp)
    return {"pnl": pnl, "n": len(rows), "win": sum(1 for r in rows if float(r.get("profit") or 0) > 0),
            "slip_avg": sum(slips) / len(slips) if slips else None, "slip_max": max(slips) if slips else None}


def fmt_pnl(pnl: dict[str, float]) -> str:
    """{'USD': 12.5, 'USC': -300} → «+12.50 USD, −300.00 USC»."""
    if not pnl:
        return "0.00"
    return ", ".join(f"{'+' if v >= 0 else '−'}{abs(v):,.2f} {c}".replace(",", " ") for c, v in sorted(pnl.items()))


def slippage_pips(direction: int, signal_entry: float | None, open_price: float | None) -> float | None:
    """Проскальзывание входа в пипсах: + — брокер открыл хуже цены сигнала, − — лучше."""
    if not signal_entry or not open_price:
        return None
    return direction * (open_price - signal_entry) / PIP


def _bot_side(p: dict) -> int:
    """Сторона позиции, открытой ботом (комментарий «goldbot #…»): 1 BUY, -1 SELL, 0 — чужая позиция."""
    if not str(p.get("comment") or "").startswith("goldbot"):
        return 0
    return 1 if "BUY" in str(p.get("type", "")).upper() else -1


# ошибки, после которых сверка не открывает сделку повторно: нет денег, лимиты проп-счёта, счёт не тот
NO_REOPEN = {"EMPTY", "NO_MONEY", "TRADE_RETCODE_NO_MONEY", "PROP_LIMIT", "PROP_DAY_LOSS", "DAY_LOSS", "BOOST_MAX", "DAY_SIDE", "PROP_SIDE",
             "DUPLICATE", "SENT", "NO_ACCOUNT",
             "REAL_NOT_ALLOWED", "DEMO_NOT_ALLOWED", "READ_ONLY", "BROKER_SETUP", "TRADE_RETCODE_TRADE_DISABLED"}


def _one_per_login(accounts: list[dict]) -> list[dict]:
    """Один счёт MT (сервер + номер) — одна запись: если тот же счёт подключён в базе дважды (два пользователя,
    старая запись), сделку по сигналу открываем один раз."""
    seen, out = set(), []
    for a in accounts:
        key = (str(a.get("server") or "").lower(), str(a.get("login") or ""))
        if key in seen:
            log.warning("account %s (%s) is connected twice, skipping id %s", a.get("login"), a.get("server"), a.get("id"))
            continue
        seen.add(key)
        out.append(a)
    return out


def _parse_time(v) -> "datetime | None":
    """Время сделки MetaApi (ISO, «...Z») → datetime с часовым поясом; None — не разобрать."""
    from datetime import datetime, timezone
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _fresh(iso: str | None, within: float) -> bool:
    """Сигнал создан не раньше чем within секунд назад."""
    from datetime import datetime
    if not iso:
        return False
    try:
        ts = datetime.fromisoformat(iso)
    except ValueError:
        return False
    return (_now() - ts).total_seconds() <= within


def quote_age(body: dict) -> float | None:
    """Сколько секунд назад пришла котировка MetaApi (поле time, UTC); None — время неизвестно."""
    from datetime import datetime
    raw = body.get("time") if isinstance(body, dict) else None
    if not isinstance(raw, str) or not raw:
        return None
    try:
        ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if ts.tzinfo is None:
        return None
    return (_now() - ts).total_seconds()


def _not_connected(e: MetaApiError) -> bool:
    """Ошибка, которую стоит сразу повторить: копия терминала без связи с брокером, перегрузка, обрыв."""
    text = str(e).lower()
    return (e.code in ("TIMEOUT", "NETWORK") or e.status in (502, 503, 504)
            or "not connected" in text or "does not match the account region" in text)


GONE = "❌ счёта нет в MetaApi (удалён): отключите его в боте (🤖 Автоторговля) и подключите новый"


def describe_account(a: dict) -> str:
    """Состояние счёта в MetaApi по-русски: развёрнут ли и есть ли связь с брокером (для /feed)."""
    state, conn = a.get("state", "?"), a.get("connectionStatus", "?")
    if state in ("UNDEPLOYED", "UNDEPLOYING"):
        return f"❌ выключен в MetaApi ({state})"
    if state != "DEPLOYED":
        return f"⏳ {state} · {conn}"
    if conn == "CONNECTED":
        return "✅ развёрнут, связь с брокером есть"
    if conn == "DISCONNECTED_FROM_BROKER":
        return ("❌ брокер не пускает терминал MetaApi (DISCONNECTED_FROM_BROKER): проверьте вход в MT5 с этим "
                "логином и паролем; не прошёл — демо-счёт истёк или сменился пароль")
    return (f"❌ развёрнут, но нет связи с брокером ({conn}): проверьте вход в MT5 с этим логином и паролем; "
            "не прошёл — демо-счёт истёк или сменился пароль")


class BrokerMarket(Provider):
    """Свечи и цена XAUUSD прямо с MetaTrader-счёта через MetaApi (тот же график, что в MT5 у брокера).
    source() → {"meta_id", "region", "symbol"} счёта, с которого берём данные (None — счёта нет)."""

    max_quote_age = 120   # секунд: старше — котировка зависла, берём запасной источник

    tries = 3             # попыток на запрос, если попали на копию терминала без связи с брокером
    retry_pause = 0.3

    def __init__(self, api: MetaApi, source):
        self.api, self.source = api, source

    async def _get(self, url: str, timeout: float) -> Any:
        """GET с повтором. У счёта с высокой надёжностью (high reliability) в MetaApi две копии терминала, и
        запросы раскидываются между ними. Если одна копия потеряла связь с брокером (в кабинете MetaApi:
        «Connected (no redundancy)»), часть запросов получает «account is not connected to broker yet or request
        URL you use does not match the account region», хотя другая копия отвечает. Повтор попадает на рабочую."""
        for attempt in range(self.tries):
            try:
                return await self.api._ok("GET", url, timeout=timeout)
            except MetaApiError as e:
                if attempt == self.tries - 1 or not _not_connected(e):
                    raise
                log.info("market data: retry %s after %s", url.split("/accounts/")[-1][:80], str(e)[:80])
                await asyncio.sleep(self.retry_pause)

    async def _src(self) -> dict:
        src = await self.source()
        if not src:
            raise MetaApiError("no market data account", "NO_ACCOUNT")
        return src

    async def account_state(self, timeout: float = 10) -> dict:
        """Состояние счёта для цен в MetaApi: state (DEPLOYED/UNDEPLOYED…) и connectionStatus (CONNECTED…)."""
        src = await self._src()
        return await self.api.get_account(src["meta_id"], timeout=timeout)

    async def heal(self, wait: float = 90, poll: float = 5) -> str:
        """Брокер долго не отдаёт цену: смотрим счёт в MetaApi. Выключен — включаем (deploy). Включён, но нет
        связи с брокером — перезапускаем (undeploy + deploy): MetaApi поднимает терминал заново, и если
        брокер просто обрывал связь (выходные, обслуживание сервера), вход проходит снова. Возвращает итог
        по-русски для /feed."""
        src = await self._src()
        mid = src["meta_id"]
        try:
            a = await self.api.get_account(mid, timeout=15)
        except MetaApiError as e:
            if e.status == 404:
                return GONE
            raise
        state, conn = a.get("state"), a.get("connectionStatus")
        if state == "DEPLOYED" and conn == "CONNECTED":
            return "счёт подключён к брокеру, перезапуск не нужен"
        if state == "DEPLOYED":
            log.warning("market data account %s is %s, redeploying", mid, conn)
            await self.api.undeploy(mid)
            loop = asyncio.get_running_loop()
            end = loop.time() + wait
            while loop.time() < end:
                await asyncio.sleep(poll)
                try:
                    if (await self.api.get_account(mid, timeout=15)).get("state") == "UNDEPLOYED":
                        break
                except MetaApiError as e:
                    log.info("get account %s: %s", mid, e)
            await self.api.deploy(mid)
            return f"не было связи с брокером ({conn}) — счёт перезапущен в MetaApi"
        if state in ("UNDEPLOYED", "UNDEPLOYING"):
            log.warning("market data account %s was %s, deploying", mid, state)
            await self.api.deploy(mid)
            return f"счёт был выключен в MetaApi ({state}) — включён снова"
        return f"счёт в состоянии {state} · {conn}, ждём"

    async def candles(self, tf: str, count: int):
        src = await self._src()
        url = (f"{MARKET.format(region=src['region'] or 'new-york')}/users/current/accounts/{src['meta_id']}"
               f"/historical-market-data/symbols/{src['symbol']}/timeframes/{MT_TF[tf]}/candles"
               f"?limit={min(count, 1000)}")
        body = await self._get(url, timeout=12)
        if not body:
            raise MetaApiError("no candles", "NO_DATA")
        rows = [{"time": c["time"], "open": c["open"], "high": c["high"], "low": c["low"],
                 "close": c["close"], "volume": c.get("tickVolume") or 0} for c in body]
        df = _frame(rows)
        return df[~df.index.duplicated(keep="last")].iloc[-count:]

    async def price(self) -> float:
        src = await self._src()
        body = await self._get(
            f"{self.api._client(src['meta_id'], src['region'])}/symbols/{src['symbol']}/current-price"
            f"?keepSubscription=true", timeout=6)
        p = float(body.get("bid") or 0)   # графики в MetaTrader строятся по bid
        if p <= 0:
            raise MetaApiError(f"no price: {body}", "NO_DATA")
        age = quote_age(body)
        if age is not None and age > self.max_quote_age:
            # MetaApi отдаёт последнюю запомненную котировку, даже если связь терминала с брокером
            # подвисла: цена «замирает» на минуты и расходится с живым графиком MT5
            raise MetaApiError(f"stale quote: {age:.0f} s old ({body.get('time')})", "STALE")
        return p


def sl_tp_dist(entry: float, sl: float, tp: float, sl_pips: float = 0, tp_pips: float = 0) -> tuple[float, float]:
    """Расстояние до стопа и тейка в $ цены (пипсы сигнала × PIP или из уровней)."""
    sd = sl_pips * PIP if sl_pips else abs(entry - sl)
    td = tp_pips * PIP if tp_pips else abs(tp - entry)
    return sd, td
