"""Защита от мошеннических токенов.

Два уровня:
* быстрая проверка (секунды после запуска) — то, что видно сразу из кода токена: можно ли допечатать,
  заморозить, забрать токены у владельца, налог, чёрный список, пауза торговли; на BNB/ETH — пробная
  продажа (Honeypot.is) и проверка GoPlus;
* проверка создателя (правило «dev») — сколько токенов этот кошелёк уже выпустил и чем они кончились
  (RugCheck, своя база агента), отметки GoPlus о мошенничестве с адреса создателя, его доля;
* полная проверка (через MEME_SAFE_DELAY_MIN минут) — плюс то, что видно только по торгам:
  у кого токены (один кошелёк или связанная группа), ликвидность и заперта ли она, были ли настоящие
  продажи, история создателя (прошлые обманные токены), проскальзывание пробной продажи.

Функции check_* получают уже скачанные ответы сервисов, поэтому их легко проверять тестами.
Ответ: список причин отказа; пустой список — токен прошёл.
"""
from __future__ import annotations

DEAD = {"", "0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead",
        "11111111111111111111111111111111"}

MAX_TAX = 10.0         # налог на покупку/продажу больше 10 % — отказ
TOP1_MAX = 10.0        # один кошелёк (не пул, не замок) держит больше 10 % — отказ
TOP10_MAX = 35.0       # десять крупнейших держат больше 35 % — отказ
CREATOR_MAX = 5.0      # у создателя больше 5 % — отказ
LP_LOCK_MIN = 90.0     # ликвидность заперта или сожжена меньше чем на 90 % — отказ
MIN_SELLERS = 5        # меньше 5 настоящих продавцов — продажу никто не проверил
MAX_SELL_IMPACT = 15.0  # пробная продажа ставки теряет больше 15 % — отказ


def _f(x, default=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def _on(x) -> bool:
    return str(x) == "1"


# ---------------- Solana ----------------

def check_solana_fast(goplus: dict | None, rug: dict | None) -> list[str]:
    bad = []
    if not goplus and not rug:
        return ["нет данных проверки"]
    g = goplus or {}
    if g:
        if _on((g.get("mintable") or {}).get("status")):
            bad.append("можно допечатать токены")
        if _on((g.get("freezable") or {}).get("status")):
            bad.append("создатель может заморозить ваши токены (продать нельзя)")
        if _on((g.get("balance_mutable_authority") or {}).get("status")):
            bad.append("создатель может забрать токены с вашего кошелька")
        if _on((g.get("closable") or {}).get("status")):
            bad.append("создатель может закрыть токен")
        if _on(g.get("non_transferable")):
            bad.append("токен нельзя передать или продать")
        if g.get("transfer_hook"):
            bad.append("скрытый код при каждой передаче (можно запретить продажу)")
        if _on((g.get("transfer_hook_upgradable") or {}).get("status")) or \
                _on((g.get("transfer_fee_upgradable") or {}).get("status")):
            bad.append("создатель может позже включить налог или запрет продажи")
        tf = g.get("transfer_fee") or {}
        if tf and _f((tf.get("current_fee_rate") or {}).get("fee_rate") if isinstance(tf.get("current_fee_rate"), dict)
                     else tf.get("fee_rate")) > 0:
            bad.append("налог на передачу")
        if str(g.get("default_account_state", "1")) not in ("1", ""):
            bad.append("новые кошельки замораживаются по умолчанию")
        if _on((g.get("metadata_mutable") or {}).get("status")):
            bad.append("создатель может поменять название и картинку (подделка)")
    r = rug or {}
    if r:
        if r.get("rugged"):
            bad.append("RugCheck: уже обманный (rugged)")
        if r.get("mintAuthority") not in (None, "", *DEAD) and "можно допечатать токены" not in bad:
            bad.append("можно допечатать токены")
        if r.get("freezeAuthority") not in (None, "", *DEAD) and not any("заморозить" in b for b in bad):
            bad.append("создатель может заморозить ваши токены (продать нельзя)")
        if _f((r.get("transferFee") or {}).get("pct")) > 0 and "налог на передачу" not in bad:
            bad.append("налог на передачу")
        rugged_before = [t for t in (r.get("creatorTokens") or []) if isinstance(t, dict) and t.get("rugged")]
        if rugged_before:
            bad.append(f"у создателя уже были обманные токены ({len(rugged_before)})")
    return bad


def _solana_skip_accounts(rug: dict) -> set[str]:
    """Пулы, замки и кривая запуска — не настоящие держатели."""
    skip = set()
    for addr, info in (rug.get("knownAccounts") or {}).items():
        if (info or {}).get("type") in ("AMM", "LOCKER"):
            skip.add(addr)
    for m in rug.get("markets") or []:
        for k in ("pubkey", "liquidityA", "liquidityB", "liquidityAAccount", "liquidityBAccount"):
            v = m.get(k)
            if isinstance(v, str):
                skip.add(v)
    return skip


def holders_solana(rug: dict) -> tuple[float, float, float]:
    """(доля крупнейшего, доля 10 крупнейших, доля создателя) без пулов и замков, в %."""
    skip = _solana_skip_accounts(rug)
    real = [h for h in rug.get("topHolders") or []
            if h.get("owner") not in skip and h.get("address") not in skip]
    pcts = sorted((_f(h.get("pct")) for h in real), reverse=True)
    supply = _f((rug.get("token") or {}).get("supply"))
    creator = 0.0
    if supply > 0:
        creator = 100.0 * _f(rug.get("creatorBalance")) / supply
    return (pcts[0] if pcts else 0.0), sum(pcts[:10]), creator


def check_solana_full(goplus: dict | None, rug: dict | None, sellers: int, liq: float | None,
                      min_liq: float, sell_impact: float | None) -> list[str]:
    bad = check_solana_fast(goplus, rug)
    r = rug or {}
    if not r:
        return bad + ["RugCheck не ответил"]
    top1, top10, creator = holders_solana(r)
    if top1 > TOP1_MAX:
        bad.append(f"один кошелёк держит {top1:.0f} %")
    if top10 > TOP10_MAX:
        bad.append(f"10 кошельков держат {top10:.0f} %")
    if creator > CREATOR_MAX:
        bad.append(f"у создателя {creator:.0f} %")
    if _f(r.get("graphInsidersDetected")) > 0:
        bad.append("группа связанных кошельков скупила запуск (инсайдеры)")
    for m in r.get("markets") or []:
        lp = m.get("lp") or {}
        mtype = str(m.get("marketType", ""))
        if lp and not mtype.startswith(("pump_fun", "meteora_dbc", "raydium_launchlab")) and \
                _f(lp.get("lpLockedPct"), 100.0) < LP_LOCK_MIN:
            bad.append(f"ликвидность заперта только на {_f(lp.get('lpLockedPct')):.0f} % (могут вынуть)")
            break
    for x in r.get("risks") or []:
        name = str(x.get("name", ""))
        if x.get("level") == "danger" and not name.startswith(("Single holder", "High holder", "Top 10")):
            bad.append(f"RugCheck: {name}")
    bad += _common_full(sellers, liq, min_liq, sell_impact)
    return bad


# ---------------- BNB Chain / Ethereum ----------------

def check_evm_fast(goplus: dict | None, hp: dict | None) -> list[str]:
    bad = []
    if not goplus and not hp:
        return ["нет данных проверки"]
    g = goplus or {}
    if g:
        if _on(g.get("is_honeypot")) or _on(g.get("cannot_sell_all")):
            bad.append("GoPlus: продать нельзя (honeypot)")
        if _on(g.get("cannot_buy")):
            bad.append("купить нельзя")
        if _f(g.get("buy_tax")) * 100 > MAX_TAX or _f(g.get("sell_tax")) * 100 > MAX_TAX:
            bad.append(f"налог покупка {_f(g.get('buy_tax')) * 100:.0f} % / продажа {_f(g.get('sell_tax')) * 100:.0f} %")
        owner = str(g.get("owner_address") or "").lower()
        renounced = owner in DEAD
        checks = [("hidden_owner", "скрытый владелец"), ("can_take_back_ownership", "владелец может вернуть права"),
                  ("owner_change_balance", "владелец может менять балансы"), ("selfdestruct", "контракт может самоуничтожиться"),
                  ("transfer_pausable", "владелец может остановить торговлю"),
                  ("honeypot_with_same_creator", "у создателя уже были ловушки"),
                  ("external_call", "контракт вызывает чужой код")]
        if not renounced:
            checks += [("is_blacklisted", "есть чёрный список (вас могут запретить)"),
                       ("slippage_modifiable", "владелец может поднять налог"),
                       ("personal_slippage_modifiable", "владелец может поднять налог отдельному кошельку"),
                       ("is_mintable", "можно допечатать токены"),
                       ("trading_cooldown", "ограничение частоты продаж"),
                       ("anti_whale_modifiable", "владелец может ограничить продажу")]
        for k, text in checks:
            if _on(g.get(k)):
                bad.append(text)
        if str(g.get("is_open_source", "1")) == "0":
            bad.append("код контракта скрыт")
        if _on(g.get("is_proxy")):
            bad.append("контракт можно подменить (proxy)")
    h = hp or {}
    if h:
        if (h.get("honeypotResult") or {}).get("isHoneypot"):
            bad.append("Honeypot.is: пробная продажа не прошла")
        elif h.get("simulationSuccess") is False:
            bad.append("Honeypot.is: пробную сделку сделать не удалось")
        sim = h.get("simulationResult") or {}
        if _f(sim.get("sellTax")) > MAX_TAX or _f(sim.get("buyTax")) > MAX_TAX:
            if not any(b.startswith("налог") for b in bad):
                bad.append(f"налог покупка {_f(sim.get('buyTax')):.0f} % / продажа {_f(sim.get('sellTax')):.0f} %")
        risk = str((h.get("summary") or {}).get("risk", "")).lower()
        if risk in ("high", "veryhigh", "honeypot"):
            bad.append(f"Honeypot.is: риск {risk}")
    return list(dict.fromkeys(bad))


def holders_evm(g: dict) -> tuple[float, float, float]:
    pools = {str(d.get("pair", "")).lower() for d in g.get("dex") or []}
    real = [h for h in g.get("holders") or []
            if not h.get("is_locked") and str(h.get("address", "")).lower() not in pools | DEAD
            and not (h.get("is_contract") and str(h.get("tag", "")))]
    pcts = sorted((_f(h.get("percent")) * 100 for h in real), reverse=True)
    return (pcts[0] if pcts else 0.0), sum(pcts[:10]), _f(g.get("creator_percent")) * 100


def lp_locked_evm(g: dict) -> float | None:
    """Доля ликвидности, что сожжена или заперта, %. None — пула V2 нет (кривая запуска или V3)."""
    holders = g.get("lp_holders") or []
    if not holders:
        return None
    return 100.0 * sum(_f(h.get("percent")) for h in holders
                       if h.get("is_locked") or str(h.get("address", "")).lower() in DEAD)


def check_evm_full(goplus: dict | None, hp: dict | None, sellers: int, liq: float | None,
                   min_liq: float) -> list[str]:
    bad = check_evm_fast(goplus, hp)
    g = goplus or {}
    if not g:
        return bad + ["GoPlus не ответил"]
    top1, top10, creator = holders_evm(g)
    if top1 > TOP1_MAX:
        bad.append(f"один кошелёк держит {top1:.0f} %")
    if top10 > TOP10_MAX:
        bad.append(f"10 кошельков держат {top10:.0f} %")
    if creator > CREATOR_MAX:
        bad.append(f"у создателя {creator:.0f} %")
    locked = lp_locked_evm(g)
    if locked is not None and locked < LP_LOCK_MIN:
        bad.append(f"ликвидность заперта только на {locked:.0f} % (могут вынуть)")
    ha = (hp or {}).get("holderAnalysis") or {}
    if _f(ha.get("failed")) > 0 or _f(ha.get("siphoned")) > 0:
        bad.append("Honeypot.is: у части держателей продажа не прошла или токены списаны")
    if _f(ha.get("highTaxWallets")) > 0:
        bad.append("Honeypot.is: у части держателей высокий налог")
    bad += _common_full(sellers, liq, min_liq, None)
    return list(dict.fromkeys(bad))


def _common_full(sellers: int, liq: float | None, min_liq: float, sell_impact: float | None) -> list[str]:
    bad = []
    if sellers < MIN_SELLERS:
        bad.append(f"продавцов всего {sellers} — продажу никто не проверил")
    if liq is not None and liq < min_liq:
        bad.append(f"ликвидность ${liq:,.0f} меньше ${min_liq:,.0f}".replace(",", " "))
    if sell_impact is not None and sell_impact > MAX_SELL_IMPACT:
        bad.append(f"пробная продажа теряет {sell_impact:.0f} %")
    return bad


# ---------------- создатель токена ----------------

MAX_DEV_TOKENS = 2      # создатель выпустил больше 2 других токенов за 2 дня — конвейер, отказ
DEAD_MCAP = 1000.0      # прошлый токен создателя стоит меньше $1000 — умер (бросили или вынули деньги)
# отметки GoPlus о кошельке создателя (бесплатный address_security)
ADDR_FLAGS = {
    "honeypot_related_address": "связан с ловушками (honeypot)",
    "number_of_malicious_contracts_created": "создавал вредные контракты",
    "fake_token": "выпускал поддельные токены",
    "phishing_activities": "фишинг",
    "stealing_attack": "кражи",
    "cybercrime": "киберпреступления",
    "financial_crime": "финансовые преступления",
    "money_laundering": "отмывание денег",
    "blacklist_doubt": "в чёрных списках",
    "sanctioned": "под санкциями",
    "darkweb_transactions": "сделки в даркнете",
    "blackmail_activities": "вымогательство",
    "fake_kyc": "поддельная проверка личности",
    "mixer": "прогоняет деньги через миксер",
}
# причины отказа прежних токенов, которые означают обман (а не просто «мало продавцов»)
SCAM_WORDS = ("обман", "honeypot", "продажа не прошла", "ловушк", "допечатать", "заморозить", "забрать токены",
              "остановить торговлю", "rugged", "вынули")


def creator_of(chain: str, goplus: dict | None, rug: dict | None) -> str:
    """Адрес создателя токена: на Solana — RugCheck (запасной — GoPlus), на BNB/ETH — GoPlus."""
    g = goplus or {}
    if chain == "solana":
        c = (rug or {}).get("creator") or ""
        if not c:
            cr = g.get("creators") or []
            c = (cr[0] or {}).get("address", "") if cr and isinstance(cr[0], dict) else ""
        return c if c not in DEAD else ""
    c = str(g.get("creator_address") or "").lower()
    return c if c not in DEAD else ""


def creator_share(chain: str, goplus: dict | None, rug: dict | None) -> float | None:
    """Доля токенов у создателя, %. None — неизвестно."""
    if chain == "solana":
        return holders_solana(rug)[2] if rug else None
    g = goplus or {}
    v = g.get("creator_percent")
    # сразу после запуска GoPlus часто видит токен до пула (один держатель — создатель, 100 %) — не верим
    if v in (None, "") or not g.get("dex") or _f(g.get("holder_count")) <= 1:
        return None
    return _f(v) * 100


def is_scam_reason(reasons: list[str] | None) -> bool:
    return any(any(w in r.lower() for w in SCAM_WORDS) for r in reasons or [])


def check_creator(creator: str, prior_tokens: list | None, history: dict | None, flags: dict | None,
                  share: float | None) -> list[str]:
    """Проверка создателя. prior_tokens — список RugCheck creatorTokens (mint, marketCap), history — своя база
    агента {n: сколько других токенов этого создателя видели за 2 дня, bad: сколько из них оказались обманом
    или вынули ликвидность}, flags — GoPlus address_security, share — доля создателя, %."""
    if not creator:
        return ["создателя узнать не удалось"]
    bad = []
    marked = [text for k, text in ADDR_FLAGS.items() if _f((flags or {}).get(k)) > 0]
    if marked:
        bad.append("создатель помечен GoPlus: " + ", ".join(marked[:3]))
    listed = [t for t in prior_tokens or [] if isinstance(t, dict)]
    h = history or {}
    n = max(len(listed), int(h.get("n") or 0))
    dead = sum(1 for t in listed if t.get("rugged") or _f(t.get("marketCap"), DEAD_MCAP) < DEAD_MCAP)
    dead = min(n, dead + int(h.get("bad") or 0))
    if n > MAX_DEV_TOKENS:
        bad.append(f"создатель уже выпустил {n}{'+' if len(listed) >= 50 else ''} токенов (конвейер)")
    elif dead:
        bad.append(f"из {n} прошлых токенов создателя {dead} умерли или были обманом")
    if share is not None and share > CREATOR_MAX:
        bad.append(f"у создателя {share:.0f} %")
    return bad


# ---------------- шум (hype) ----------------

def hype_score(ds_pair: dict | None, buyers_15m: int, x_posts: int | None) -> tuple[int, list[str]]:
    """Простой счёт шума: ссылки на X/Telegram/сайт, платное продвижение на DexScreener, число покупателей,
    упоминания в X (если подключён платный X API)."""
    score, why = 0, []
    info = (ds_pair or {}).get("info") or {}
    socials = {str(s.get("type", "")).lower() for s in info.get("socials") or []}
    if "twitter" in socials or "x" in socials:
        score += 1
        why.append("есть X")
    if "telegram" in socials:
        score += 1
        why.append("есть Telegram")
    if info.get("websites"):
        score += 1
        why.append("есть сайт")
    if _f(((ds_pair or {}).get("boosts") or {}).get("active")) > 0:
        score += 1
        why.append("платное продвижение")
    if buyers_15m >= 30:
        score += 1
        why.append(f"{buyers_15m} покупателей за 15 мин")
    if x_posts is not None and x_posts >= 20:
        score += 2
        why.append(f"{x_posts} постов в X за час")
    return score, why
