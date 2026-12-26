import os
import tempfile
import unittest

from memebot import safety
from memebot.report import build_report
from memebot.sim import open_position
from memebot.store import Store

DAY = 86400


def pos(rule="safe", chain="bsc", liq=50_000.0):
    return open_position(chain, "T", "TST", rule, "pancakeswap_v2", 10.0, 1.0, liq, 0.0)


class SimTest(unittest.TestCase):
    def test_buy_costs(self):
        p = pos()
        # 0.25 DEX + 1 бот + 0.1 USDT + 1 отставание + 0.04 проскальзывание ≈ 2.39 %
        self.assertAlmostEqual(p.tokens, 10 * (1 - 0.0239), places=3)
        self.assertAlmostEqual(p.spent(), 10.10)
        self.assertLess(p.pnl(), 0)          # сразу после покупки — минус на расходах

    def test_ladder_x2_x10_trail(self):
        p = pos()
        p.update(2.0, 50_000, 60, 7 * DAY)
        self.assertTrue(p.took2)
        self.assertAlmostEqual(p.left, 0.5)
        ev = p.update(12.0, 50_000, 120, 7 * DAY)
        self.assertEqual(ev, ["x10"])
        self.assertAlmostEqual(p.left, 0.25)
        p.update(100.0, 50_000, 180, 7 * DAY)
        self.assertEqual(p.status, "open")
        p.update(49.0, 50_000, 240, 7 * DAY)   # упало вдвое от пика 100
        self.assertEqual(p.status, "closed")
        self.assertGreater(p.pnl(), 100)

    def test_stop_and_rug(self):
        p = pos()
        p.update(0.25, 50_000, 60, 7 * DAY)
        self.assertEqual(p.status, "closed")
        self.assertIn("стоп", p.reason)
        self.assertGreater(p.cash, 0)
        r = pos()
        r.update(0.1, 2_000, 60, 7 * DAY)     # ликвидность −96 %, цена −90 %
        self.assertEqual(r.reason, "вынули ликвидность")
        self.assertEqual(r.cash, 0)
        self.assertAlmostEqual(r.pnl(), -r.spent())

    def test_back_to_entry_after_x2(self):
        p = pos()
        p.update(2.5, 50_000, 60, 7 * DAY)
        p.update(0.95, 50_000, 120, 7 * DAY)
        self.assertEqual(p.status, "closed")
        self.assertIn("вернулась", p.reason)

    def test_max_hold_and_dead(self):
        p = pos()
        p.update(1.2, 50_000, 7 * DAY + 1, 7 * DAY)
        self.assertEqual(p.reason, "прошло 7 дней")
        d = pos()
        d.update(None, None, 7 * 3600, 7 * DAY)
        self.assertEqual(d.reason, "исчез из торгов")

    def test_tax_eats_profit(self):
        a, b = pos(), open_position("bsc", "T", "TST", "safe", "pancakeswap_v2", 10.0, 1.0, 50_000, 0.0, 5, 5)
        for p in (a, b):
            p.update(3.0, 50_000, 60, 7 * DAY)
        self.assertLess(b.pnl(), a.pnl())


class SafetyTest(unittest.TestCase):
    def test_evm_honeypot_and_tax(self):
        g = {"is_honeypot": "1", "sell_tax": "0.3", "buy_tax": "0", "is_open_source": "1", "owner_address": ""}
        bad = safety.check_evm_fast(g, None)
        self.assertTrue(any("honeypot" in b for b in bad))
        self.assertTrue(any(b.startswith("налог") for b in bad))
        hp = {"honeypotResult": {"isHoneypot": True}, "simulationSuccess": True}
        self.assertIn("Honeypot.is: пробная продажа не прошла", safety.check_evm_fast({"is_open_source": "1"}, hp))

    def test_evm_owner_rights_only_if_not_renounced(self):
        g = {"is_mintable": "1", "is_blacklisted": "1", "is_open_source": "1", "owner_address": "0xabc"}
        self.assertEqual(len(safety.check_evm_fast(g, None)), 2)
        g["owner_address"] = "0x0000000000000000000000000000000000000000"
        self.assertEqual(safety.check_evm_fast(g, None), [])

    def test_evm_full_holders_lp(self):
        g = {"is_open_source": "1", "owner_address": "", "creator_percent": "0.01",
             "dex": [{"pair": "0xpool"}],
             "holders": [{"address": "0xpool", "percent": "0.6"}, {"address": "0xwhale", "percent": "0.2"},
                         {"address": "0xlock", "percent": "0.1", "is_locked": 1}],
             "lp_holders": [{"address": "0x000000000000000000000000000000000000dead", "percent": "0.5"},
                            {"address": "0xdev", "percent": "0.5"}]}
        bad = safety.check_evm_full(g, None, sellers=10, liq=20_000, min_liq=5000)
        self.assertIn("один кошелёк держит 20 %", bad)
        self.assertIn("ликвидность заперта только на 50 % (могут вынуть)", bad)
        self.assertFalse(any("пул" in b for b in bad))

    def test_solana_fast(self):
        g = {"mintable": {"status": "0"}, "freezable": {"status": "1"}, "balance_mutable_authority": {"status": "0"},
             "transfer_hook": [], "default_account_state": "1"}
        self.assertEqual(safety.check_solana_fast(g, None), ["создатель может заморозить ваши токены (продать нельзя)"])
        r = {"rugged": False, "creatorTokens": [{"mint": "x", "rugged": True}]}
        self.assertIn("у создателя уже были обманные токены (1)", safety.check_solana_fast(None, r))

    def test_solana_full_skips_pool_accounts(self):
        r = {"token": {"supply": 1000}, "creatorBalance": 0,
             "knownAccounts": {"POOL": {"type": "AMM"}},
             "markets": [{"pubkey": "MKT", "marketType": "pump_fun", "liquidityA": "VAULT"}],
             "topHolders": [{"owner": "POOL", "address": "VAULT", "pct": 70}, {"owner": "a", "address": "a1", "pct": 4},
                            {"owner": "b", "address": "b1", "pct": 3}]}
        top1, top10, creator = safety.holders_solana(r)
        self.assertEqual((top1, top10, creator), (4, 7, 0))
        self.assertEqual(safety.check_solana_full({}, r, sellers=20, liq=9000, min_liq=5000, sell_impact=3), [])
        bad = safety.check_solana_full({}, r, sellers=1, liq=900, min_liq=5000, sell_impact=40)
        self.assertEqual(len(bad), 3)

    def test_hype(self):
        pair = {"info": {"socials": [{"type": "twitter"}, {"type": "telegram"}], "websites": [{"url": "x"}]},
                "boosts": {"active": 10}}
        score, why = safety.hype_score(pair, 40, None)
        self.assertEqual(score, 5)
        self.assertEqual(safety.hype_score(None, 0, None)[0], 0)


class ReportTest(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.db")
            self.assertIn("ещё не запускался", build_report(path))
            s = Store(path)
            p = pos("all")
            p.update(3.0, 50_000, 60, 7 * DAY)
            s.add_position(p)
            s.add_position(pos("safe"))
            s.set_check("bsc", "T", "fast", ["код контракта скрыт"])
            s.set_check("bsc", "T2", "fast", [])
            text = build_report(path)
            self.assertIn("Все подряд", text)
            self.assertIn("x2: 1", text)
            self.assertIn("проверено 2, прошли 1 (50 %)", text)
            self.assertEqual(len(s.open_positions()), 2)


if __name__ == "__main__":
    unittest.main()
