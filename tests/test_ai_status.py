"""Пустой баланс Anthropic: ИИ выключается, «Разбор графика» прячется, новости/мозг молчат, админу одно сообщение;
пробный запрос раз в час и автоматическое включение после пополнения."""
import asyncio
import os
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

import anthropic

from goldbot import ai_status, chart_vision
from goldbot import bot as botmod
from goldbot.ai_brain import AIBrain
from goldbot.i18n import t
from goldbot.news import NewsService
from tests.test_chart_vision import PNG, FakeMsg, make

CREDIT = "Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits."


def api_err(status, msg):
    cls = {400: anthropic.BadRequestError, 401: anthropic.AuthenticationError,
           429: anthropic.RateLimitError}.get(status, anthropic.APIStatusError)
    e = cls.__new__(cls)
    Exception.__init__(e, msg)
    e.message, e.status_code = msg, status
    return e


def menu_texts(lang):
    return [b.text for row in botmod.menu(lang).keyboard for b in row]


class Raiser:
    """Клиент Anthropic, который на любой запрос отвечает ошибкой и считает вызовы."""

    def __init__(self, e):
        self.e, self.calls = e, 0
        self.messages = self
        self.beta = SimpleNamespace(messages=self)

    async def create(self, **kw):
        self.calls += 1
        raise self.e


class AIStatusTests(unittest.TestCase):
    def setUp(self):
        os.environ["ANTHROPIC_API_KEY"] = "test"
        ai_status.mark_on()

    def tearDown(self):
        os.environ.pop("ANTHROPIC_API_KEY", None)
        ai_status.mark_on()

    def test_detects_only_balance_errors(self):
        self.assertTrue(ai_status.is_no_credit(api_err(400, CREDIT)))
        self.assertTrue(ai_status.is_no_credit(api_err(400, "You have reached your specified API usage limits.")))
        self.assertFalse(ai_status.is_no_credit(api_err(401, "invalid x-api-key")))
        self.assertFalse(ai_status.is_no_credit(api_err(429, "Number of request tokens has exceeded your rate limit")))
        self.assertFalse(ai_status.is_no_credit(api_err(400, "fallbacks: unknown field")))
        self.assertFalse(ai_status.is_no_credit(ValueError(CREDIT)))   # не ошибка API
        self.assertFalse(ai_status.note_error(api_err(500, "overloaded")))
        self.assertTrue(ai_status.usable())

    def test_menu_hides_chart_button_while_off(self):
        self.assertIn(t("ru", "btn_chart"), menu_texts("ru"))
        self.assertTrue(ai_status.note_error(api_err(400, CREDIT)))
        self.assertFalse(ai_status.usable())
        for lang in ("ru", "uz", "en"):
            self.assertNotIn(t(lang, "btn_chart"), menu_texts(lang))
        ai_status.note_ok()
        self.assertIn(t("ru", "btn_chart"), menu_texts("ru"))

    def test_chart_vision_credit_error_turns_ai_off_and_stops_calls(self):
        fake = Raiser(api_err(400, CREDIT))
        with mock.patch("anthropic.AsyncAnthropic", lambda **k: fake):
            with self.assertRaises(chart_vision.ChartVisionError):
                asyncio.run(chart_vision.analyze(PNG, "Russian", "", "m"))
            self.assertFalse(ai_status.enabled())
            n = fake.calls
            with self.assertRaises(chart_vision.ChartVisionError) as cm:
                asyncio.run(chart_vision.analyze(PNG, "Russian", "", "m"))
        self.assertEqual(fake.calls, n)   # второй раз API уже не дёргаем
        self.assertIn("ИИ выключен", str(cm.exception))

    def test_success_turns_ai_back_on(self):
        ai_status.mark_off("test")

        class Ok:
            async def create(self, **kw):
                return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="ok")])
        fake = SimpleNamespace(messages=Ok())
        with mock.patch("anthropic.AsyncAnthropic", lambda **k: fake):
            self.assertTrue(asyncio.run(ai_status.probe("m")))
        self.assertTrue(ai_status.enabled())

    def test_probe_results(self):
        with mock.patch("anthropic.AsyncAnthropic", lambda **k: Raiser(api_err(400, CREDIT))):
            self.assertFalse(asyncio.run(ai_status.probe("m")))
        self.assertFalse(ai_status.enabled())
        with mock.patch("anthropic.AsyncAnthropic", lambda **k: Raiser(api_err(500, "overloaded"))):
            self.assertIsNone(asyncio.run(ai_status.probe("m")))   # другая ошибка — состояние не меняем
        self.assertFalse(ai_status.enabled())

    def test_news_and_brain_skip_quietly_while_off(self):
        fake = Raiser(api_err(400, CREDIT))
        with mock.patch("anthropic.AsyncAnthropic", lambda **k: fake):
            brain = AIBrain("m")
            self.assertIsNone(asyncio.run(brain.review("ctx")))   # первая ошибка выключает ИИ
            self.assertFalse(ai_status.enabled())
            n = fake.calls
            self.assertIsNone(asyncio.run(brain.review("ctx")))
            news = NewsService((), "m")
            self.assertIsNone(asyncio.run(news.bias("market")))
            self.assertIsNone(asyncio.run(news._summarize([{"title": "x", "summary": ""}])))
            from goldbot import news_alerts
            ev = {"title": "CPI", "ts": "2026-12-08T13:30:00+00:00", "forecast": "", "previous": ""}
            self.assertIsNone(asyncio.run(news_alerts.claude_fetch_actual(ev, "m")))
        self.assertEqual(fake.calls, n)

    def test_breaking_remembers_headlines_while_off(self):
        news = NewsService((), "m")
        items = [{"title": "Gold jumps on Fed", "summary": "", "ts": time.time()}]

        async def fetch(feeds):
            return items
        news._fetch_all = fetch
        asyncio.run(news.breaking())                   # первый проход только запоминает
        items.append({"title": "Gold falls as dollar rises", "summary": "", "ts": time.time()})
        ai_status.mark_off("test")
        self.assertIsNone(asyncio.run(news.breaking()))
        ai_status.mark_on()
        asked = []

        async def ask(*a, **k):
            asked.append(a)
            return {"bias": "bullish"}
        news._ask_bias = ask
        self.assertIsNone(asyncio.run(news.breaking()))   # старая новость после пополнения — без сигнала
        self.assertEqual(asked, [])

    def test_chart_button_answer_while_off(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app = await make(d)
                ai_status.mark_off("test")
                replies = []

                class Msg(FakeMsg):
                    async def answer(self, text, **kw):
                        replies.append((text, kw))
                        return SimpleNamespace(delete=self._noop)
                await app.chart_review(Msg(5))
                text, kw = replies[-1]
                self.assertEqual(text, t("uz", "chart_off"))
                kb = [b.text for row in kw["reply_markup"].keyboard for b in row]
                self.assertNotIn(t("uz", "btn_chart"), kb)        # клавиатура обновлена без кнопки
                await app.chart_review(Msg(1))
                self.assertIn("закончились деньги", replies[-1][0])   # админу — причина
                await db.close()
        asyncio.run(go())

    def test_admin_told_once_and_auto_restore(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app = await make(d)
                told = []

                async def tell(text, **kw):
                    told.append(text)
                app.tell_admins = tell
                probes = []

                async def probe(model):
                    probes.append(model)
                    return False
                with mock.patch.object(ai_status, "probe", probe):
                    await app.ai_status_step()
                    self.assertEqual((told, probes), ([], []))      # всё работает — ни запросов, ни сообщений
                    ai_status.note_error(api_err(400, CREDIT))
                    await app.ai_status_step()
                    await app.ai_status_step()
                    await app.ai_status_step()
                self.assertEqual(len(told), 1)
                self.assertIn("ИИ выключен", told[0])
                self.assertEqual(len(probes), 1)                     # следующая проверка через час
                self.assertEqual(await db.get_kv("ai_off"), "1")

                async def ok(model):
                    ai_status.mark_on()
                    return True
                app._ai_probe_at = time.time() - 3601
                with mock.patch.object(ai_status, "probe", ok):
                    await app.ai_status_step()
                    await app.ai_status_step()
                self.assertEqual(len(told), 2)
                self.assertIn("снова работает", told[1])
                self.assertEqual(await db.get_kv("ai_off"), "0")
                self.assertIn(t("ru", "btn_chart"), menu_texts("ru"))
                await db.close()
        asyncio.run(go())

    def test_after_restart_checks_balance_first(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db, app = await make(d)
                await db.set_kv("ai_off", "1")
                told = []

                async def tell(text, **kw):
                    told.append(text)
                app.tell_admins = tell
                seen = []

                async def probe(model):
                    seen.append(ai_status.enabled())
                    return False
                with mock.patch.object(ai_status, "probe", probe):
                    await app.ai_status_step()
                self.assertEqual(seen, [False])          # кнопка спрятана сразу, до проверки
                self.assertFalse(ai_status.enabled())
                self.assertEqual(told, [])               # админу повторно не пишем
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
