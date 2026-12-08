import asyncio
import os
import sqlite3
import string
import tempfile
import unittest

from goldbot import i18n
from goldbot.db import DB
from goldbot.econ_calendar import impact_text
from goldbot.engine import format_signal
from goldbot.live_strategy import STRATEGIES


class I18nTests(unittest.TestCase):
    def test_all_languages_have_same_keys_and_placeholders(self):
        ru = i18n.TEXTS["ru"]
        fields = lambda s: {f for _, f, _, _ in string.Formatter().parse(s) if f}  # noqa: E731
        for lang in i18n.LANGS:
            self.assertEqual(set(i18n.TEXTS[lang]), set(ru), lang)
            for k, v in ru.items():
                self.assertEqual(fields(i18n.TEXTS[lang][k]), fields(v), f"{lang}:{k}")

    def test_menu_buttons_unique_per_language(self):
        keys = ["btn_signal", "btn_fund", "btn_cal", "btn_stats", "btn_sub", "btn_profile"]
        for lang in i18n.LANGS:
            labels = [i18n.t(lang, k) for k in keys]
            self.assertEqual(len(set(labels)), len(labels))
        self.assertIn("📊 Signal", i18n.variants("btn_signal"))

    def test_unknown_language_falls_back_to_russian(self):
        self.assertEqual(i18n.t(None, "btn_sub"), "💎 Подписка")
        self.assertEqual(i18n.t("xx", "btn_sub"), "💎 Подписка")

    def test_signal_and_impact_translated(self):
        st = STRATEGIES["combo"]
        en = format_signal(st, 1, 2900, 2890, 2920, 100, 200, "now", "en")
        uz = format_signal(st, -1, 2900, 2910, 2880, 100, 200, "now", "uz")
        self.assertIn("Entry: <b>2900.00</b>", en)
        self.assertIn("Kirish: <b>2900.00</b>", uz)
        self.assertIn("gold ⬆️", impact_text("CPI m/m", "0.3%", "0.1%", "en"))
        self.assertIn("oltin ⬆️", impact_text("CPI m/m", "0.3%", "0.1%", "uz"))


class LangDBTests(unittest.TestCase):
    def test_old_database_gets_lang_column(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "t.db")
                con = sqlite3.connect(path)
                con.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, "
                            "joined_at TEXT NOT NULL, trial_until TEXT NOT NULL, paid_until TEXT, "
                            "blocked INTEGER NOT NULL DEFAULT 0)")
                con.execute("INSERT INTO users VALUES (5, 'a', 'A', '2026-01-01', '2026-01-04', NULL, 0)")
                con.commit()
                con.close()
                db = DB(path)
                await db.connect()
                self.assertIsNone((await db.get_user(5))["lang"])
                await db.set_lang(5, "uz")
                self.assertEqual(await db.user_langs(), {5: "uz"})
                self.assertEqual(await db.lang_stats(), {"uz": 1})
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()


class NewsSelectTests(unittest.TestCase):
    def test_weekend_falls_back_to_three_days(self):
        import time
        from goldbot.news import NewsService
        now = time.time()
        items = [{"title": "Gold rises as Fed pauses", "summary": "", "ts": now - 50 * 3600},
                 {"title": "Football results", "summary": "", "ts": now}]
        self.assertEqual(NewsService._select(items, 24, 5), [])
        self.assertEqual([i["title"] for i in NewsService._select(items, 72, 5)], ["Gold rises as Fed pauses"])


class NewsTranslateTests(unittest.TestCase):
    def test_core_filter_and_english_passthrough(self):
        import asyncio
        from goldbot.news import CORE, NewsService
        self.assertTrue(CORE.search("Gold prices fall as strong US jobs data fuels rate hike bets"))
        self.assertFalse(CORE.search("Protests in France turn violent as inflation anger boils over"))
        self.assertFalse(CORE.search("Trump Admin cancels Billion-Dollar Solar Project"))
        svc = NewsService((), "m")
        self.assertEqual(asyncio.run(svc._translate(["Gold up"], "en")), ["Gold up"])


class ExtraLanguagesTests(unittest.TestCase):
    """Новые языки из goldbot/locales: перевод подписчицкой части, плейсхолдеры, мини-приложение."""
    # длинные тексты автоторговли/проп/оплаты и выплат партнёрам — из языка-запаски
    SKIP = ("at_", "prop_", "ps_", "usdt_", "refm_")

    def test_locales_translate_user_texts_with_same_placeholders(self):
        from goldbot import webapp_texts
        fields = lambda s: {f for _, f, _, _ in string.Formatter().parse(s) if f}  # noqa: E731
        en, wen = i18n.TEXTS["en"], webapp_texts.TEXTS["en"]
        for code, mod in i18n.LOCALES.items():
            self.assertIn(mod.FALLBACK, i18n.BASE_LANGS, code)
            self.assertFalse(set(mod.TEXTS) - set(en), code)
            missing = [k for k in en if not k.startswith(self.SKIP) and k not in mod.TEXTS]
            self.assertEqual(missing, [], code)
            for k, v in mod.TEXTS.items():
                self.assertEqual(fields(v), fields(en[k]), f"{code}:{k}")
            self.assertEqual(set(mod.WEBAPP), set(wen), code)
            for k, v in mod.WEBAPP.items():
                self.assertEqual(fields(v), fields(wen[k]), f"{code}:web:{k}")

    def test_language_menu_and_buttons(self):
        self.assertEqual(len(i18n.LANG_BUTTONS), len(i18n.LANGS))
        self.assertIn(("tr", "🇹🇷 Türkçe"), i18n.LANG_BUTTONS)
        self.assertIn("Тілді таңдаңыз", i18n.CHOOSE)
        self.assertIn("📊 Sinyal", i18n.variants("btn_signal"))
        self.assertIn("📊 Señal", i18n.variants("btn_signal"))
        # непереведённое берётся из языка-запаски: казахский — русский, испанский — английский
        self.assertEqual(i18n.t("kk", "at_broker"), i18n.t("ru", "at_broker"))
        self.assertEqual(i18n.t("es", "at_broker"), i18n.t("en", "at_broker"))
        self.assertEqual(i18n.base("hi"), "en")
        self.assertEqual(i18n.base("tg"), "ru")

    def test_signal_in_new_languages(self):
        st = STRATEGIES["combo"]
        self.assertIn("Giriş: <b>2900.00</b>", format_signal(st, 1, 2900, 2890, 2920, 100, 200, "now", "tr"))
        self.assertIn("Entrada: <b>2900.00</b>", format_signal(st, 1, 2900, 2890, 2920, 100, 200, "now", "es"))
        self.assertIn("الدخول", format_signal(st, -1, 2900, 2910, 2880, 100, 200, "now", "ar"))
