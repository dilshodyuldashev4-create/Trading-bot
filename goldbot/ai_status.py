"""Общее состояние ИИ (Claude): включён или выключен из-за пустого баланса Anthropic.

Любой вызов Claude (разбор графика, новости, ИИ-мозг, факт новости) при ошибке сообщает её сюда через note_error().
Если API ответил «нет денег на счёте» (credit balance too low / billing / usage limit), ИИ помечается выключенным:
кнопка «Разбор графика» прячется, новости и ИИ-мозг тихо пропускают запросы. Бот раз в час делает крошечный
пробный запрос (probe) — после пополнения баланса всё включается само. Сообщения админу шлёт App.ai_status_loop."""
from __future__ import annotations

import logging
import os
import time

log = logging.getLogger(__name__)

# слова в тексте ошибки Anthropic, когда кончились деньги или упёрлись в лимит расходов
NO_CREDIT_WORDS = ("credit balance", "billing", "purchase credits", "usage limit", "spend limit")

_off = False
_since = 0.0
_reason = ""


def has_key() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


def enabled() -> bool:
    """ИИ не выключен из-за баланса (наличие ключа не проверяет)."""
    return not _off


def usable() -> bool:
    """Можно звать Claude: ключ есть и баланс не кончился."""
    return has_key() and not _off


def off_since() -> float:
    return _since if _off else 0.0


def reason() -> str:
    return _reason if _off else ""


def is_no_credit(e: BaseException) -> bool:
    """Ошибка API Anthropic «нет денег/лимит расходов»."""
    code = getattr(e, "status_code", None)
    if code not in (400, 402, 403, 429):
        return False
    msg = str(getattr(e, "message", "") or e).lower()
    return any(w in msg for w in NO_CREDIT_WORDS)


def mark_off(why: str = "") -> None:
    global _off, _since, _reason
    if not _off:
        _off, _since = True, time.time()
        log.warning("ИИ выключен: нет баланса Anthropic (%s)", why[:300])
    _reason = why[:300] or _reason


def mark_on() -> None:
    global _off, _since, _reason
    if _off:
        log.info("ИИ снова работает: баланс Anthropic пополнен")
    _off, _since, _reason = False, 0.0, ""


def note_error(e: BaseException) -> bool:
    """Вызывать при любой ошибке запроса к Claude. True — это была ошибка баланса, ИИ выключен."""
    if is_no_credit(e):
        mark_off(str(getattr(e, "message", "") or e))
        return True
    return False


def note_ok() -> None:
    """Вызывать после удачного ответа Claude: значит, баланс есть."""
    if _off:
        mark_on()


async def probe(model: str) -> bool | None:
    """Пробный запрос на 1 токен (доли цента). True — баланс есть (ИИ включён), False — денег нет,
    None — другая ошибка (сеть, ключ, модель): состояние не меняем."""
    if not has_key():
        return None
    import anthropic

    client = anthropic.AsyncAnthropic(timeout=60, max_retries=1)
    try:
        await client.messages.create(model=model, max_tokens=1, messages=[{"role": "user", "content": "ping"}])
    except Exception as e:  # noqa: BLE001
        if note_error(e):
            return False
        log.warning("ai probe: %s: %s", type(e).__name__, e)
        return None
    mark_on()
    return True
