import asyncio
import dataclasses
import os
import random
import tempfile
import time
import unittest
from unittest import mock

from goldbot import bot as botmod
from goldbot import usdt
from goldbot.config import config
from goldbot.db import DB
from tests.test_channel import make_app

WALLET = "T" + "A" * 33
OTHER = "T" + "B" * 33


def tx(tid, amount, ts, to=WALLET, contract=usdt.USDT_CONTRACT):
    return {"transaction_id": tid, "token_info": {"address": contract, "decimals": 6, "symbol": "USDT"},
            "block_timestamp": ts, "from": OTHER, "to": to, "type": "Transfer", "value": str(amount)}


class PureTests(unittest.TestCase):
    def test_address_and_amounts(self):
        self.assertTrue(usdt.valid_address("TXviLoTmqa3SnHaquXaVuGHGKw9YJW1VEK"))
        self.assertFalse(usdt.valid_address("0x1234"))
        self.assertEqual(usdt.to_units(500), 500_000_000)
        self.assertEqual(usdt.fmt_usdt(500_370_000), "500.37")

    def test_pick_amount_unique_cents(self):
        busy = set()
        rng = random.Random(1)
        for _ in range(99):
            a = usdt.pick_amount(500, busy, rng)
            self.assertIsNotNone(a)
            self.assertNotIn(a, busy)
            self.assertTrue(500_010_000 <= a <= 500_990_000)
            self.assertEqual(a % 10_000, 0)   # ровно центы
            busy.add(a)
        self.assertIsNone(usdt.pick_amount(500, busy, rng))   # все метки заняты

    def test_parse_only_real_usdt_to_our_wallet(self):
        data = {"data": [tx("ok", 500_370_000, 1000),
                         tx("fake_token", 500_370_000, 1000, contract="TFakeToken"),
                         tx("other_wallet", 500_370_000, 1000, to=OTHER),
                         {"transaction_id": "broken"}]}
        self.assertEqual([t.tx_id for t in usdt.parse_transfers(data, WALLET)], ["ok"])

    def test_match_exact_amount_after_order_once(self):
        orders = [{"id": 1, "amount": 500_370_000, "created_ms": 100_000},
                  {"id": 2, "amount": 500_420_000, "created_ms": 100_000}]
        trs = [usdt.Transfer("old", 500_370_000, 1, OTHER),            # раньше заявки — не считается
               usdt.Transfer("less", 500_000_000, 200_000, OTHER),     # не та сумма
               usdt.Transfer("good", 500_370_000, 200_000, OTHER),
               usdt.Transfer("used", 500_420_000, 200_000, OTHER)]     # уже засчитан раньше
        pairs = usdt.match(orders, trs, used={"used"})
        self.assertEqual([(o["id"], t.tx_id) for o, t in pairs], [(1, "good")])


class FlowTests(unittest.TestCase):
    def setUp(self):
        cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=500.0, usdt_days=30, admin_ids={999})
        self.p = [mock.patch.object(botmod, "config", cfg)]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()

    def test_order_paid_on_chain_gives_connection_and_admin_report(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app._connecting = set()
                app.fmt_dt = lambda dt: "DT"
                await db.add_user(7, "trader", "Ali")
                await db.set_lang(7, "ru")
                self.assertFalse(await app.can_connect(7))
                await app.usdt_new_order(7, 7, "ru", None)
                o = (await db.usdt_pending(7))[0]
                self.assertIn(usdt.fmt_usdt(o["amount"]), app.bot.sent[-1][1])
                self.assertIn(WALLET, app.bot.sent[-1][1])
                await app.usdt_new_order(7, 7, "ru", None)          # повторно — та же заявка
                self.assertEqual(len(await db.usdt_pending(7)), 1)

                now_ms = int(time.time() * 1000)
                wrong = [usdt.Transfer("t_wrong", o["amount"] - 5_000_000, now_ms, OTHER)]   # на 5 USDT меньше
                with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=wrong)):
                    self.assertEqual(await app.usdt_check(), 0)
                self.assertFalse(await app.can_connect(7))

                right = wrong + [usdt.Transfer("t_ok", o["amount"], now_ms, OTHER)]
                with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=right)):
                    self.assertEqual(await app.usdt_check(), 1)
                    self.assertEqual(await app.usdt_check(), 0)      # один перевод — одна оплата
                self.assertEqual((await db.usdt_get(o["id"]))["status"], "paid")
                self.assertTrue(await app.can_connect(7))
                self.assertEqual(await db.take_usdt_conn(7), 30)
                admin = [x[1] for x in app.bot.sent if x[0] == 999]
                self.assertEqual(len(admin), 1)
                self.assertIn("@trader", admin[0])
                self.assertIn("USDT", admin[0])
                self.assertIn("tronscan.org/#/transaction/t_ok", admin[0])
                await db.close()
        asyncio.run(go())

    def test_expired_order_and_renewal(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app._connecting = set()
                app.fmt_dt = lambda dt: "DT"
                await db.add_user(7, None, "Ali")
                now_ms = int(time.time() * 1000)
                oid = await db.usdt_create(7, 7, None, 500_110_000, 30, now_ms - 10_000_000, now_ms - 1)
                with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=[])):
                    await app.usdt_check()
                self.assertEqual((await db.usdt_get(oid))["status"], "expired")
                self.assertIn("закрыта", app.bot.sent[-1][1])
                # просроченную сумму новой заявке не выдаём
                self.assertIn(500_110_000, await db.usdt_busy_amounts(now_ms - 6 * 3600_000))
                await db.close()
        asyncio.run(go())


class FeeTests(unittest.TestCase):
    def test_parse_fees(self):
        self.assertEqual(usdt.parse_fees("Binance:1, OKX:1.5,Trust Wallet / TronLink:0,bad"),
                         [("Binance", 1.0), ("OKX", 1.5), ("Trust Wallet / TronLink", 0.0)])

    def test_tolerance_only_when_one_candidate(self):
        o1 = {"id": 1, "amount": 100_370_000, "created_ms": 0}
        o2 = {"id": 2, "amount": 100_550_000, "created_ms": 0}
        tr = usdt.Transfer("fee", 99_370_000, 10, OTHER)        # биржа взяла 1 USDT сверх
        self.assertEqual([(o["id"], t.tx_id) for o, t in usdt.match([o1], [tr], set(), 2)], [(1, "fee")])
        self.assertEqual(usdt.match([o1, o2], [tr], set(), 2), [])     # двое подходят — непонятно чей
        self.assertEqual(usdt.match([o1], [tr], set(), 0), [])          # допуск выключен
        exact = usdt.Transfer("exact", 100_550_000, 10, OTHER)
        pairs = usdt.match([o1, o2], [tr, exact], set(), 2)             # точный забирает o2, остаток — o1
        self.assertEqual(sorted((o["id"], t.tx_id) for o, t in pairs), [(1, "fee"), (2, "exact")])

    def test_txid_fallback(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app._connecting = set()
                app.fmt_dt = lambda dt: "DT"
                cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=100.0, usdt_tolerance=2.0,
                                          admin_ids={999})
                with mock.patch.object(botmod, "config", cfg):
                    await db.add_user(7, None, "Ali")
                    self.assertEqual(await app.usdt_by_txid(7, "ab" * 32), "usdt_tx_noorder")
                    await app.usdt_new_order(7, 7, "ru", None)
                    o = (await db.usdt_pending(7))[0]
                    now_ms = int(time.time() * 1000)
                    trs = [usdt.Transfer("ab" * 32, o["amount"] + 5_000_000, now_ms, OTHER),   # переплатил
                           usdt.Transfer("cd" * 32, o["amount"] - 9_000_000, now_ms, OTHER)]
                    with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=trs)):
                        self.assertEqual(await app.usdt_by_txid(7, "ef" * 32), "usdt_tx_notfound")
                        self.assertEqual(await app.usdt_by_txid(7, "cd" * 32), "usdt_tx_small")
                        self.assertEqual(await app.usdt_by_txid(7, "AB" * 32), "usdt_found")
                        self.assertEqual(await app.usdt_by_txid(7, "ab" * 32), "usdt_tx_used")
                    self.assertEqual(await db.take_usdt_conn(7), 30)
                await db.close()
        asyncio.run(go())

    def test_txid_of_someone_elses_payment_goes_to_its_owner(self):
        """Кошелёк виден в блокчейне: чужой TxID не должен засчитаться тому, кто его прислал."""
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app._connecting = set()
                app.fmt_dt = lambda dt: "DT"
                cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=100.0, usdt_tolerance=2.0,
                                          admin_ids={999})
                with mock.patch.object(botmod, "config", cfg):
                    for uid in (7, 8):
                        await db.add_user(uid, None, "U")
                        await app.usdt_new_order(uid, uid, "ru", None)
                    o8 = (await db.usdt_pending(8))[0]
                    tr = usdt.Transfer("aa" * 32, o8["amount"], int(time.time() * 1000), OTHER)
                    with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=[tr])):
                        self.assertEqual(await app.usdt_by_txid(7, "aa" * 32), "usdt_tx_used")
                    self.assertEqual((await db.usdt_get(o8["id"]))["status"], "paid")
                    self.assertEqual(len(await db.usdt_pending(7)), 1)
                await db.close()
        asyncio.run(go())

    def test_late_transfer_after_expiry_is_still_credited(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                app._connecting = set()
                app.fmt_dt = lambda dt: "DT"
                cfg = dataclasses.replace(config, usdt_wallet=WALLET, admin_ids={999})
                with mock.patch.object(botmod, "config", cfg):
                    await db.add_user(7, None, "Ali")
                    now_ms = int(time.time() * 1000)
                    oid = await db.usdt_create(7, 7, None, 100_370_000, 30, now_ms - 7_300_000, now_ms - 100_000)
                    old = await db.usdt_create(7, 7, None, 100_550_000, 30, now_ms - 9 * 3600_000,
                                               now_ms - 7 * 3600_000)
                    trs = [usdt.Transfer("late", 100_370_000, now_ms - 50_000, OTHER),
                           usdt.Transfer("toolate", 100_550_000, now_ms - 40_000, OTHER)]
                    with mock.patch.object(usdt.TronGrid, "incoming", mock.AsyncMock(return_value=trs)):
                        self.assertEqual(await app.usdt_check(), 1)
                    self.assertEqual((await db.usdt_get(oid))["status"], "paid")
                    self.assertNotEqual((await db.usdt_get(old))["status"], "paid")   # больше 6 ч — только вручную
                    self.assertEqual(await db.take_usdt_conn(7), 30)
                await db.close()
        asyncio.run(go())


class RefDiscountTests(unittest.TestCase):
    def test_half_price_after_10_friends(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                cfg = dataclasses.replace(config, usdt_wallet=WALLET, usdt_price=100.0, ref_discount_friends=10,
                                          ref_discount_pct=50.0)
                with mock.patch.object(botmod, "config", cfg):
                    await db.add_user(1, None, "Ref")
                    for i in range(9):
                        await db.add_user(100 + i, None, "F")
                        await db.set_referrer(100 + i, 1)
                        await db.set_lang(100 + i, "ru")
                    self.assertEqual(await app.usdt_price_for(1), 100.0)
                    await db.add_user(200, None, "F")
                    await db.set_referrer(200, 1)
                    await db.set_lang(200, "ru")
                    self.assertEqual(await app.usdt_price_for(1), 50.0)
                    await app.usdt_new_order(1, 1, "ru", None)
                    o = (await db.usdt_pending(1))[0]
                    self.assertTrue(50_010_000 <= o["amount"] <= 50_990_000)
                await db.close()
        asyncio.run(go())

class AdminPaysTests(unittest.TestCase):
    def test_admin_free_toggle(self):
        async def go():
            with tempfile.TemporaryDirectory() as d:
                db = DB(os.path.join(d, "t.db"))
                await db.connect()
                app = make_app(db)
                await db.add_user(999, None, "Admin")
                on = dataclasses.replace(config, admin_ids={999}, autotrade_admin_free=True)
                off = dataclasses.replace(on, autotrade_admin_free=False)
                with mock.patch.object(botmod, "config", on):
                    self.assertTrue(app.at_free(999))
                    self.assertTrue(await app.can_connect(999))
                    self.assertEqual(app.free_ids(), frozenset({999}))
                with mock.patch.object(botmod, "config", off):
                    self.assertTrue(app.is_admin(999))            # админка остаётся
                    self.assertFalse(app.at_free(999))            # а автоторговля платная
                    self.assertFalse(await app.can_connect(999))
                    self.assertEqual(app.free_ids(), frozenset())
                    await db.extend_autotrade(999, 3)             # подарок себе (/grantauto) работает
                    self.assertTrue(await app.can_connect(999))
                    self.assertEqual(await db.take_usdt_conn(999), 3)   # на столько дней, сколько выдали
                await db.close()
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
