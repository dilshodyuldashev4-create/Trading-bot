import asyncio
import tempfile
import unittest

from goldbot import i18n
from tests.test_autotrade import FakeApi, make_db, trader


class RiskChoiceTests(unittest.TestCase):
    def test_account_risk_changes_lot(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = FakeApi(equity=10000.0)
                tr = trader(db, api, risk_pct=1.0)
                await tr.connect(1, "mt5", "Exness-MT5Trial7", "1", "p")
                acc = (await db.user_accounts(1))[0]
                self.assertIsNone(acc["risk_pct"])
                self.assertEqual(tr.account_risk(acc), 1.0)            # не выбирал — общий риск

                await tr.open_signal(1, 1, 20, 30)
                self.assertEqual(api.trades[-1][1]["volume"], 0.05)    # $10 000 × 1 % / (100 × $20)

                await db.set_account_risk(acc["id"], 2.0)
                acc = await db.get_account(acc["id"])
                self.assertEqual(tr.account_risk(acc), 2.0)
                await tr.open_signal(2, 1, 20, 30)
                self.assertEqual(api.trades[-1][1]["volume"], 0.1)     # смелый 2 % — лот вдвое больше

                await db.set_account_risk(acc["id"], 0.5)
                await tr.open_signal(3, 1, 20, 30)
                self.assertEqual(api.trades[-1][1]["volume"], 0.02)    # спокойный 0.5 % (0.025 → вниз, не больше риска)

                await db.set_account_risk(acc["id"], None)
                self.assertEqual(tr.account_risk(await db.get_account(acc["id"])), 1.0)
                await db.close()
        asyncio.run(go())

    def test_menu_shows_risk_button_and_choices(self):
        from goldbot import bot as botmod

        class FakeBot:
            def __init__(self):
                self.sent = []

            async def send_message(self, uid, text, reply_markup=None, **kw):
                btns = [b for row in (reply_markup.inline_keyboard if reply_markup else []) for b in row]
                self.sent.append((text, [(b.text, b.callback_data) for b in btns]))

        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                app = botmod.App.__new__(botmod.App)
                app.db, app.bot, app._connecting = db, FakeBot(), set()
                app.stars_cap = 10000
                app.autotrader = trader(db, FakeApi(), risk_pct=1.0)
                await app.autotrader.connect(1, "mt5", "Exness-MT5Trial7", "1", "p")
                acc = (await db.user_accounts(1))[0]
                await app.autotrade_menu(1, 1, "ru")
                text, btns = app.bot.sent[-1]
                self.assertIn("Риск на сделку: 1%", text)
                self.assertIn(("⚖️ Риск 1% · 1", f"at:risk:{acc['id']}"), btns)
                await app.risk_menu(1, "ru", acc)
                text, btns = app.bot.sent[-1]
                self.assertIn("$10 000 стоп ≈ −$200", text)
                self.assertEqual([c for _, c in btns], [f"at:setrisk:{acc['id']}:0.5", f"at:setrisk:{acc['id']}:1",
                                                        f"at:setrisk:{acc['id']}:2", "at:menu"])
                self.assertTrue(btns[1][0].startswith("✅"))       # текущий отмечен
                await db.close()
        asyncio.run(go())

    def test_texts_in_all_languages(self):
        for lang in i18n.LANGS:
            for k in ("btn_risk_acc", "btn_back", "risk_low", "risk_mid", "risk_high", "at_risk_line",
                      "at_risk_ask", "at_risk_set", "at_risk_high_note"):
                self.assertIn(k, i18n.TEXTS[lang], (lang, k))


if __name__ == "__main__":
    unittest.main()
