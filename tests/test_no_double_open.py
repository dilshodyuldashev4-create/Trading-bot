"""Одна сделка по сигналу на счёте: потерянный ответ на ордер, повтор сверки, тот же счёт дважды в базе."""
import asyncio
import tempfile
import unittest

from goldbot import autotrade as at
from tests.test_autotrade import make_db, trader
from tests.test_improvements import ReconcileApi


def run(coro):
    return asyncio.run(coro)


def orders(api):
    return [q for _, q in api.trades if q["actionType"].startswith("ORDER")]


class LaggyApi(ReconcileApi):
    """Ордер исполняется, ответ теряется (TIMEOUT), а позиция в списке MetaApi появляется не сразу."""

    def __init__(self, hide_polls=1, **kw):
        super().__init__(**kw)
        self.lose_answer = True
        self.hide_polls = hide_polls
        self.hidden: dict[str, dict] = {}
        self.history: list[dict] = []

    async def positions(self, acc_id, region):
        if self.hidden and self.hide_polls > 0:
            self.hide_polls -= 1
            return list(self.pos.values())
        self.pos.update(self.hidden)
        self.hidden.clear()
        return list(self.pos.values())

    async def history_orders(self, acc_id, region, start, end):
        return list(self.history)

    async def trade(self, acc_id, region, req):
        resp = await super().trade(acc_id, region, req)
        if req["actionType"].startswith("ORDER") and self.lose_answer:
            self.lose_answer = False
            pid = resp["positionId"]
            self.hidden[pid] = self.pos.pop(pid)
            raise at.MetaApiError("MetaApi did not answer in 90s", "TIMEOUT")
        return resp


class NoDoubleOpenTests(unittest.TestCase):
    def test_lost_answer_waits_for_position_instead_of_second_order(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = LaggyApi(hide_polls=1, equity=10_000)
                tr = trader(db, api, lost_waits=(0, 0))
                await tr.connect(1, "mt5", "S", "1", "p")
                sid = await db.add_signal("fvg_m15", -1, 2650.0, 2670.0, 2600.0)
                res = await tr.open_signal(sid, -1, 20.0, 50.0)
                self.assertTrue(res[0].ok, res[0].error)
                self.assertEqual(len(orders(api)), 1)          # второй ордер не ушёл
                self.assertEqual((await db.get_auto_trade(sid, 1))["status"], "open")
                await db.close()
        run(go())

    def test_lost_answer_and_position_already_closed_no_second_order(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = LaggyApi(hide_polls=99, equity=10_000)
                tr = trader(db, api, lost_waits=(0,))
                await tr.connect(1, "mt5", "S", "1", "p")
                sid = await db.add_signal("fvg_m15", -1, 2650.0, 2670.0, 2600.0)
                api.history = [{"comment": f"goldbot #{sid}"}]   # ордер в истории есть, позиции нет
                res = await tr.open_signal(sid, -1, 20.0, 50.0)
                self.assertFalse(res[0].ok)
                self.assertEqual(res[0].error, "SENT")
                self.assertEqual(len(orders(api)), 1)
                # сверка тоже не открывает заново
                self.assertEqual(await tr.reconcile(2650.0), [])
                self.assertEqual(len(orders(api)), 1)
                await db.close()
        run(go())

    def test_reconcile_does_not_reopen_when_order_in_history(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = LaggyApi(equity=10_000)
                api.lose_answer = False
                tr = trader(db, api)
                await tr.connect(1, "mt5", "S", "1", "p")
                sid = await db.add_signal("fvg_m15", -1, 2650.0, 2670.0, 2600.0)
                await db.save_auto_trade(sid, 1, 1, None, 0, "error", "TIMEOUT")
                api.history = [{"comment": f"goldbot #{sid}"}]
                self.assertEqual(await tr.reconcile(2650.0), [])
                self.assertEqual(orders(api), [])
                self.assertEqual((await db.get_auto_trade(sid, 1))["error"], "SENT")
                await db.close()
        run(go())

    def test_same_account_twice_in_db_opens_once(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = ReconcileApi(equity=10_000)
                tr = trader(db, api)
                await tr.connect(1, "mt5", "S", "777", "p")
                await tr.connect(2, "mt5", "S", "777", "p")    # тот же счёт у второго пользователя
                sid = await db.add_signal("fvg_m15", -1, 2650.0, 2670.0, 2600.0)
                res = await tr.open_signal(sid, -1, 20.0, 50.0)
                self.assertEqual(len(res), 1)
                self.assertEqual(len(orders(api)), 1)
                await db.close()
        run(go())

    def test_concurrent_open_same_signal_once(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = ReconcileApi(equity=10_000)
                tr = trader(db, api)
                await tr.connect(1, "mt5", "S", "1", "p")
                sid = await db.add_signal("fvg_m15", -1, 2650.0, 2670.0, 2600.0)
                a, b = await asyncio.gather(tr.open_signal(sid, -1, 20.0, 50.0), tr.open_signal(sid, -1, 20.0, 50.0))
                self.assertEqual(sorted(x.ok for x in a + b), [False, True])
                self.assertEqual(len(orders(api)), 1)
                await db.close()
        run(go())

    def test_reconcile_closes_extra_position_of_same_signal(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = await make_db(d)
                api = ReconcileApi(equity=10_000)
                tr = trader(db, api)
                await tr.connect(1, "mt5", "S", "1", "p")
                sid = await db.add_signal("fvg_m15", -1, 2650.0, 2670.0, 2600.0)
                await tr.open_signal(sid, -1, 20.0, 50.0)
                main = next(iter(api.pos))
                extra = dict(api.pos[main], id="9999", profit=12.5)   # вторая сделка с тем же комментарием
                api.pos["9999"] = extra
                ev = await tr.reconcile(2650.0)
                self.assertEqual([e["kind"] for e in ev], ["duplicate"])
                self.assertEqual(ev[0]["position"], "9999")
                self.assertEqual(ev[0]["profit"], 12.5)
                self.assertEqual(list(api.pos), [main])        # основная осталась
                self.assertEqual(await tr.reconcile(2650.0), [])
                await db.close()
        run(go())


if __name__ == "__main__":
    unittest.main()
