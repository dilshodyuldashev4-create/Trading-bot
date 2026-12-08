import asyncio
import logging
import unittest

from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import AnswerCallbackQuery, SendMessage

from goldbot.health import AlertHandler
from goldbot.tg_safe import StaleCallbackMiddleware

OLD = "Telegram server says - Bad Request: query is too old and response timeout expired or query ID is invalid"


def failing(msg):
    async def make_request(bot, method):
        raise TelegramBadRequest(method=method, message=msg)
    return make_request


class StaleCallbackTests(unittest.TestCase):
    def run_mw(self, method, msg):
        return asyncio.run(StaleCallbackMiddleware()(failing(msg), None, method))

    def test_late_answer_is_swallowed(self):
        self.assertTrue(self.run_mw(AnswerCallbackQuery(callback_query_id="1"), OLD))

    def test_other_errors_still_raise(self):
        with self.assertRaises(TelegramBadRequest):   # другая ошибка у ответа на кнопку
            self.run_mw(AnswerCallbackQuery(callback_query_id="1"), "Bad Request: message text is empty")
        with self.assertRaises(TelegramBadRequest):   # тот же текст, но не answerCallbackQuery
            self.run_mw(SendMessage(chat_id=1, text="x"), OLD)

    def test_success_passes_through(self):
        async def ok(bot, method):
            return "done"
        self.assertEqual(asyncio.run(StaleCallbackMiddleware()(ok, None, AnswerCallbackQuery(callback_query_id="1"))),
                         "done")

    def test_not_sent_to_admin(self):
        h = AlertHandler(repeat=60)
        lg = logging.getLogger("goldbot.test_stale")
        lg.addHandler(h)
        try:
            try:
                raise TelegramBadRequest(method=AnswerCallbackQuery(callback_query_id="1"), message=OLD)
            except TelegramBadRequest:
                lg.exception("Cause exception while process update id=%d by bot id=%d", 1, 2)
            lg.error("real problem")
            self.assertEqual(h.take(now=0), ["real problem"])
        finally:
            lg.removeHandler(h)


if __name__ == "__main__":
    unittest.main()
