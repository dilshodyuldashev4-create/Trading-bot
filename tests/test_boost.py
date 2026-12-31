import asyncio
import tempfile
import unittest

from goldbot import i18n
from tests.test_autotrade import FakeApi, make_db, trader


class BoostTests(unittest.TestCase):
    def test_boost_risk_max_open_goal_and_stop(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = FakeApi(equity=10000.0)
                tr = trader(db, api, risk_pct=1.0, boost_risk_pct=2.0, boost_max_open=2, boost_goal_x=10,
                            boost_stop_pct=50)
                await tr.connect(1, "mt5", "Exness-MT5Trial7", "1", "p")
                acc = (await db.user_accounts(1))[0]
                self.assertFalse(tr.boosting(acc))
                await db.set_account_risk(acc["id"], 0.5)
                goal = await tr.boost_on(acc, 10000.0)
                self.assertEqual(goal, 100000.0)
                acc = await db.get_account(acc["id"])
                self.assertTrue(tr.boosting(acc))
                self.assertEqual(tr.account_risk(acc), 2.0)            # разгон важнее выбранного риска
                await tr.open_signal(1, 1, 20, 30)
                self.assertEqual(api.trades[-1][1]["volume"], 0.1)     # $10 000 × 2 % / (100 × $20)
                await tr.open_signal(2, 1, 20, 30)
                n = len(api.trades)
                res = await tr.open_signal(3, 1, 20, 30)               # уже 2 сделки разгона — третью не открываем
                self.assertEqual(len(api.trades), n)
                self.assertEqual(res[0].error, "BOOST_MAX")
                await db.set_auto_trade_status(1, acc["id"], "closed")
                await db.set_auto_trade_status(2, acc["id"], "closed")

                api.equity = 4900.0                                    # −51 % от начала — защита
                await tr.open_signal(4, 1, 20, 30)
                self.assertEqual(tr.boost_events[-1]["kind"], "stop")
                acc = await db.get_account(acc["id"])
                self.assertFalse(tr.boosting(acc))
                self.assertEqual(tr.account_risk(acc), 0.5)            # снова выбранный риск
                self.assertEqual(api.trades[-1][1]["volume"], 0.01)

                await tr.boost_on(acc, 100.0)                          # цель 1000
                api.equity = 1000.0
                await tr.open_signal(5, 1, 20, 30)
                self.assertEqual(tr.boost_events[-1]["kind"], "goal")
                self.assertFalse(tr.boosting(await db.get_account(acc["id"])))
                await db.close()
        asyncio.run(go())

    def test_prop_account_never_boosts(self):
        tr = trader(None, FakeApi(), boost_risk_pct=2.0)
        self.assertFalse(tr.boosting({"boost_start": 100.0, "prop_plan": "2step"}))
        self.assertTrue(tr.boosting({"boost_start": 100.0, "prop_plan": None}))
        self.assertFalse(trader(None, FakeApi(), boost_risk_pct=0).boosting({"boost_start": 100.0}))

    def test_toggle_button_and_small_deposit_warning(self):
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
                api = FakeApi(equity=100.0)
                app.autotrader = trader(db, api, risk_pct=1.0)
                await app.autotrader.connect(1, "mt5", "Exness-MT5Trial7", "1", "p")
                acc = (await db.user_accounts(1))[0]
                await app.autotrade_menu(1, 1, "ru")
                self.assertIn(("🚀 Разгон: выкл · 1", f"at:boost:{acc['id']}"), app.bot.sent[-1][1])
                await app.boost_toggle(1, "ru", acc)
                text = app.bot.sent[-1][0]
                self.assertIn("Разгон включён", text)
                self.assertIn("центовый счёт", text)                   # $100 на обычном счёте — предупреждение
                acc = await db.get_account(acc["id"])
                self.assertEqual(acc["boost_goal"], 1000.0)
                await app.autotrade_menu(1, 1, "ru")
                text, btns = app.bot.sent[-1]
                self.assertIn("цель 1 000.00", text)
                self.assertIn(("🚀 Разгон: ВКЛ ✅ · 1", f"at:boost:{acc['id']}"), btns)
                await app.boost_toggle(1, "ru", acc)
                self.assertIn("выключен", app.bot.sent[-1][0])
                self.assertIsNone((await db.get_account(acc["id"]))["boost_start"])

                api.equity, api.currency = 10000.0, "USC"             # центовый $100 — без предупреждения
                await app.boost_toggle(1, "ru", await db.get_account(acc["id"]))
                self.assertNotIn("центовый счёт", app.bot.sent[-1][0])
                await db.close()
        asyncio.run(go())

    def test_texts_in_all_languages(self):
        for lang in i18n.LANGS:
            for k in i18n.BOOST_TEXTS["ru"]:
                self.assertIn(k, i18n.TEXTS[lang], (lang, k))


if __name__ == "__main__":
    unittest.main()
