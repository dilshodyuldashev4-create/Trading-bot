"""Удобство: короткие подписи меню (старые тоже работают) и короткий текст сигнала."""
import re
import unittest

from goldbot import bot as botmod
from goldbot import engine
from goldbot.i18n import OLD_BUTTONS, TEXTS, t, variants
from goldbot.live_strategy import STRATEGIES


class MenuTests(unittest.TestCase):
    def test_old_labels_still_work(self):
        for key, old in OLD_BUTTONS.items():
            for label in old:
                self.assertIn(label, variants(key))
                self.assertIn(label, botmod.MENU_TEXTS)   # не попадёт во ввод капитала / баланса

    def test_menu_labels_short(self):
        for lang in TEXTS:
            for row in botmod.menu(lang).keyboard:
                for b in row:
                    self.assertLessEqual(len(b.text), 20, b.text)


    def test_meme_button_only_for_admin(self):
        texts = lambda kb: {b.text for row in kb.keyboard for b in row}  # noqa: E731
        old = set(botmod.config.admin_ids)
        botmod.config.admin_ids.clear()
        botmod.config.admin_ids.add(777)
        try:
            self.assertIn(botmod.MEME_BTN, texts(botmod.menu("ru", 777)))
            self.assertNotIn(botmod.MEME_BTN, texts(botmod.menu("ru", 555)))
            self.assertNotIn(botmod.MEME_BTN, texts(botmod.menu("ru")))
        finally:
            botmod.config.admin_ids.clear()
            botmod.config.admin_ids.update(old)
        self.assertIn(botmod.MEME_BTN, botmod.MENU_TEXTS)   # не попадёт во ввод капитала / баланса


class SignalTextTests(unittest.TestCase):
    def caption(self, lang):
        strat = next(iter(STRATEGIES.values()))
        txt = engine.format_signal(strat, 1, 2650.4, 2645.4, 2662.9, 50, 125, "26.11 14:30", lang)
        txt = engine.with_partial(txt, 2655.4, 50, 0.5, lang)
        return botmod.signal_caption(lang, txt, 1000, 1, 2650.4, 50, 125, 50, 0.5, 1.0)

    def test_signal_keeps_key_info_and_is_short(self):
        for lang in TEXTS:
            cap = self.caption(lang)
            for s in ("2650.40", "2645.40", "2662.90", "2655.40", "0.02", "2653.40"):
                self.assertIn(s, cap)
            self.assertLess(len(re.sub("<[^>]+>", "", cap)), 680, lang)
            self.assertLess(cap.index("⚖️"), cap.index("📦"))   # лот — после уровней
            self.assertTrue(cap.rstrip().endswith("</i>"))      # приписка — в самом конце

    def test_prop_signal_stop_rule_on_own_line(self):
        for lang in TEXTS:
            txt = t(lang, "ps_signal", id=1, side="🟢 BUY", entry="1", sl="1", tp="1", sl_pips="1", tp_pips="1",
                    lot="0.10", size="10 000", risk_usd="$1", risk_pct="1", profit_usd="$2", note="", reset="02:00")
            last = txt.rstrip().split("\n")[-1]
            self.assertIn("02:00", last)


class StatsPeriodTests(unittest.TestCase):
    def rows(self):
        from datetime import datetime, timedelta, timezone
        at = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
        mk = lambda i, days, st: {"id": i, "created_at": (at - timedelta(days=days)).isoformat(),  # noqa: E731
                                   "status": st, "direction": 1, "entry": 2650.0, "sl": 2645.0, "tp": 2660.0,
                                   "tp1": None, "part": 0, "part_at": None, "exit_price": None, "size": 1.0}
        return at, [mk(3, 2, "tp"), mk(2, 20, "sl"), mk(1, 100, "tp")]

    def test_rows_filtered_by_period(self):
        at, rows = self.rows()
        self.assertEqual([r["id"] for r in botmod.stats_period_rows(rows, "week", at)], [3])
        self.assertEqual([r["id"] for r in botmod.stats_period_rows(rows, "month", at)], [3, 2])
        self.assertEqual(len(botmod.stats_period_rows(rows, "all", at)), 3)

    def test_three_buttons_and_title(self):
        for lang in TEXTS:
            kb = botmod.stats_period_kb(lang).inline_keyboard
            self.assertEqual([b.callback_data for b in kb[0]], ["stp:week", "stp:month", "stp:all"])
            txt = botmod.stats_text(lang, self.rows()[1][:1], "UTC", "week")
            self.assertIn(t(lang, "stats_title_week"), txt)
            self.assertIn(t(lang, "stats_title_month"), botmod.stats_text(lang, [], "UTC", "month"))


if __name__ == "__main__":
    unittest.main()
