import asyncio
import os
import sqlite3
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


class CreatorTest(unittest.TestCase):
    def test_creator_of(self):
        self.assertEqual(safety.creator_of("solana", None, {"creator": "DEV"}), "DEV")
        self.assertEqual(safety.creator_of("solana", {"creators": [{"address": "G"}]}, {}), "G")
        self.assertEqual(safety.creator_of("bsc", {"creator_address": "0xABC"}, None), "0xabc")
        self.assertEqual(safety.creator_of("bsc", {}, None), "")

    def test_check_creator(self):
        self.assertEqual(safety.check_creator("", None, None, None, None), ["создателя узнать не удалось"])
        self.assertEqual(safety.check_creator("D", None, {"n": 0, "bad": 0}, {"cybercrime": "0"}, 1.0), [])
        # серийный выпуск: RugCheck видит 50 прошлых токенов
        many = [{"mint": str(i), "marketCap": 20_000} for i in range(50)]
        self.assertEqual(safety.check_creator("D", many, None, None, None),
                         ["создатель уже выпустил 50+ токенов (конвейер)"])
        # своя база: 3 других токена за 2 дня — тоже конвейер
        self.assertIn("конвейер", safety.check_creator("D", None, {"n": 3, "bad": 0}, None, None)[0])
        # один прошлый токен умер
        self.assertEqual(safety.check_creator("D", [{"mint": "a", "marketCap": 35}], None, None, None),
                         ["из 1 прошлых токенов создателя 1 умерли или были обманом"])
        self.assertEqual(safety.check_creator("D", None, {"n": 2, "bad": 1}, None, None),
                         ["из 2 прошлых токенов создателя 1 умерли или были обманом"])
        bad = safety.check_creator("D", None, None, {"honeypot_related_address": "1", "number_of_malicious_contracts_created": "2"}, 30)
        self.assertEqual(bad, ["создатель помечен GoPlus: связан с ловушками (honeypot), создавал вредные контракты",
                               "у создателя 30 %"])

    def test_creator_share_ignores_stale_goplus(self):
        stale = {"creator_percent": "1.000000", "holder_count": "1"}
        self.assertIsNone(safety.creator_share("bsc", stale, None))
        live = {"creator_percent": "0.20", "holder_count": "40", "dex": [{"pair": "0xp"}]}
        self.assertAlmostEqual(safety.creator_share("bsc", live, None), 20.0)

    def test_scam_reason(self):
        self.assertTrue(safety.is_scam_reason(["GoPlus: продать нельзя (honeypot)"]))
        self.assertTrue(safety.is_scam_reason(["можно допечатать токены"]))
        self.assertFalse(safety.is_scam_reason(["продавцов всего 2 — продажу никто не проверил"]))

    def test_history_and_old_db(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.db")
            old = sqlite3.connect(path)    # база прошлой версии: без колонок creator и dev
            old.executescript("""CREATE TABLE seen (chain TEXT, token TEXT, pool TEXT, dex TEXT, symbol TEXT,
                created TEXT, price REAL, liq REAL, seen_at REAL, fast TEXT, full TEXT, hype INTEGER,
                PRIMARY KEY (chain, token));""")
            old.close()
            s = Store(path)
            for t in ("A", "B", "C", "NEW"):
                s.add_seen({"chain": "solana", "token": t, "pool": "p", "dex": "pump-fun", "symbol": t,
                            "created": "", "price": 1.0, "liq": 5000.0}, 0)
                s.set_creator("solana", t, "DEV")
            s.set_check("solana", "A", "fast", ["создатель может заморозить ваши токены (продать нельзя)"])
            s.set_check("solana", "B", "full", ["продавцов всего 1 — продажу никто не проверил"])
            r = open_position("solana", "C", "C", "all", "pump-fun", 10.0, 1.0, 5000.0, 0.0)
            r.update(0.05, 100, 60, 7 * DAY)
            self.assertEqual(r.reason, "вынули ликвидность")
            s.add_position(r)
            self.assertEqual(s.creator_history("solana", "DEV", "NEW"), {"n": 3, "bad": 2})
            self.assertEqual(s.creator_history("solana", "OTHER", "NEW"), {"n": 0, "bad": 0})


class FakeApi:
    def __init__(self, rug, flags=None):
        self.rug_resp, self.flags, self.addr_calls = rug, flags or {}, 0

    async def new_pools(self, chain):
        return [{"chain": chain, "token": "MINT", "pool": "P", "dex": "pump-fun", "symbol": "NEW", "created": "",
                 "price": 1.0, "liq": 5000.0, "buyers": 0, "sellers": 0}]

    async def prices(self, chain, tokens, gt_fallback=True):
        return {}

    async def goplus(self, chain, token):
        return {"mintable": {"status": "0"}, "freezable": {"status": "0"}}

    async def rugcheck(self, mint):
        return self.rug_resp

    async def address_flags(self, chain, address):
        self.addr_calls += 1
        return self.flags


class AgentDevRuleTest(unittest.TestCase):
    def run_scan(self, api):
        from memebot.config import Config
        from memebot.runner import Agent
        with tempfile.TemporaryDirectory() as d:
            s = Store(os.path.join(d, "m.db"))
            asyncio.run(Agent(Config(), api, s).scan_chain("solana"))
            return sorted(p.rule for _, p in s.open_positions())

    def test_clean_creator_buys_dev(self):
        api = FakeApi({"creator": "DEV", "token": {"supply": 1000}, "creatorBalance": 0})
        self.assertEqual(self.run_scan(api), ["all", "dev", "fast"])
        self.assertEqual(api.addr_calls, 1)

    def test_serial_creator_skips_dev_only(self):
        many = [{"mint": str(i), "marketCap": 20} for i in range(10)]
        api = FakeApi({"creator": "DEV", "token": {"supply": 1000}, "creatorBalance": 0, "creatorTokens": many})
        self.assertEqual(self.run_scan(api), ["all", "fast"])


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
            s.add_position(pos("dev"))
            s.set_check("bsc", "T", "dev", ["создатель уже выпустил 7 токенов (конвейер)"])
            text = build_report(path)
            self.assertIn("история создателя", text)
            self.assertIn("Создатель: проверено 1, прошли 0", text)
            self.assertIn("создатель уже выпустил N токенов (конвейер) — 1", text)


class HonestPoolTest(unittest.TestCase):
    """28.12.2026: minecat +$50 727 (пик x22690) и SKYNET — цена из опустошённого пула при $0 денег в нём."""

    def test_honest_liq_from_quote_side(self):
        from memebot.sources import honest_liq
        # SKYNET 7s2M…: DexScreener пишет $49 млн ликвидности, а SOL в пуле 0.0001
        skynet = {"priceUsd": "1508.015", "priceNative": "11.6",
                  "liquidity": {"usd": 49130417.88, "base": 32579, "quote": 0.0001042}}
        self.assertLess(honest_liq(skynet), 1.0)
        # обычный пул: обе стороны равны — ничего не меняется
        ok = {"priceUsd": "0.000062", "priceNative": "0.000000477",
              "liquidity": {"usd": 23088.06, "base": 186154839, "quote": 125.5844}}
        self.assertAlmostEqual(honest_liq(ok), 23088.06, delta=1.0)
        # «0 $» — это ноль, а не «неизвестно»; без поля liquidity — неизвестно
        self.assertEqual(honest_liq({"priceUsd": "0.42", "priceNative": "0.003",
                                     "liquidity": {"usd": 0, "quote": 3.5e-08}}), 0.0)
        self.assertIsNone(honest_liq({"priceUsd": "0.000006"}))

    def test_empty_pool_is_not_a_peak(self):
        p = pos(chain="solana", liq=20_000)
        p.update(22690.0, 0.0, 60, 7 * DAY)          # дикая цена, а в пуле пусто
        self.assertEqual(p.status, "closed")
        self.assertEqual(p.reason, "вынули ликвидность")
        self.assertLess(p.peak_mult, 2)
        self.assertLess(p.pnl(), 0)

    def test_sale_capped_by_pool_money(self):
        p = pos(chain="solana", liq=20_000)
        p.update(1.5, 20_000, 60, 7 * DAY)
        p.update(5000.0, 400.0, 120, 7 * DAY)       # x5000, но в пуле всего $200 второй стороны
        self.assertLessEqual(p.cash + p.value(), 200.0)
        p2 = pos(chain="solana", liq=20_000)
        p2.update(5000.0, None, 60, 7 * DAY)        # ликвидность неизвестна — берётся последняя известная
        self.assertLessEqual(p2.cash + p2.value(), 10_000.0)

    def test_old_suspect_rows_flagged_in_report(self):
        from dataclasses import replace
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.db")
            s = Store(path)
            fake = replace(pos("all", chain="solana"), symbol="minecat", honest=False, peak=22690.0,
                           cash=50_000.0, status="closed")
            s.add_position(fake)
            s.add_position(pos("all", chain="solana"))
            s.commit()
            text = build_report(path)
            self.assertIn("Под сомнением 1 шт.", text)
            self.assertIn("minecat x22690", text)
            self.assertNotIn("Лучшая: minecat", text)


if __name__ == "__main__":
    unittest.main()
