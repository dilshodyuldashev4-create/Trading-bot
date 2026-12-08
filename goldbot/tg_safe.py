"""Ответ на нажатие кнопки, который опоздал, не должен ронять обработчик.

Telegram принимает answerCallbackQuery только ~15 секунд после нажатия. Если обработчик думал дольше
(запрос к брокеру, Claude, большая рассылка) или бот перезапускался, пока человек жал кнопку, Telegram
отвечает «query is too old and response timeout expired or query ID is invalid». Сама кнопка при этом
уже сработала, просто у человека дольше крутились часики. Раньше эта ошибка обрывала обработчик на
`c.answer()` (действие после него не выполнялось) и приходила админу как «⚠️ Ошибка в боте»."""
from __future__ import annotations

import logging

from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import AnswerCallbackQuery

log = logging.getLogger(__name__)

STALE_QUERY = ("query is too old", "query id is invalid")


def is_stale_query(text: str) -> bool:
    t = text.lower()
    return any(x in t for x in STALE_QUERY)


class StaleCallbackMiddleware(BaseRequestMiddleware):
    """Только для answerCallbackQuery: опоздавший ответ пропускаем, обработчик идёт дальше.
    Любые другие ошибки и любые другие методы — как раньше."""

    async def __call__(self, make_request, bot, method):
        try:
            return await make_request(bot, method)
        except TelegramBadRequest as e:
            if isinstance(method, AnswerCallbackQuery) and is_stale_query(str(e)):
                log.info("Ответ на кнопку опоздал, пропускаю: %s", e.message)
                return True
            raise
