import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import overnight_bot
import opportunity_router as router


class OvernightBotProfileTests(unittest.TestCase):
    def test_contest_paper_profile_is_active_trading_paper_profile(self):
        args = overnight_bot.parse_args(["--profile", "contest-paper", "--session-name", "test-session"])

        self.assertFalse(args.live)
        self.assertEqual(args.amount, 3.0)
        self.assertEqual(args.max_exposure, 9.0)
        self.assertEqual(args.max_positions, 3)
        self.assertEqual(args.max_trade_attempts, 12)
        self.assertEqual(args.interval_sec, 60)
        self.assertEqual(args.hours, 2.0)
        self.assertEqual(args.until, "")
        self.assertEqual(args.min_score, 60.0)
        self.assertEqual(args.max_buy_price_impact, 3.0)
        self.assertEqual(args.max_roundtrip_loss_pct, -3.0)
        self.assertEqual(args.take_profit_pct, 4.0)
        self.assertEqual(args.stop_loss_pct, -3.0)
        self.assertEqual(args.max_hold_minutes, 20.0)
        self.assertEqual(args.min_observations, 2)
        self.assertEqual(args.observation_window_minutes, 8.0)
        self.assertEqual(args.max_impact_drift_pct, 2.5)
        self.assertEqual(args.max_roundtrip_drift_pct, 2.0)

    def test_profile_defaults_do_not_override_explicit_cli_flags(self):
        args = overnight_bot.parse_args([
            "--profile",
            "contest-paper",
            "--amount",
            "7",
            "--min-score",
            "80",
            "--interval-sec",
            "90",
            "--session-name",
            "test-session",
        ])

        self.assertEqual(args.amount, 7.0)
        self.assertEqual(args.min_score, 80.0)
        self.assertEqual(args.interval_sec, 90)

    def test_contest_live_micro_profile_requires_explicit_live_flag(self):
        paper_args = overnight_bot.parse_args(["--profile", "contest-live-micro", "--session-name", "test-session"])
        live_args = overnight_bot.parse_args(["--profile", "contest-live-micro", "--live", "--session-name", "test-session"])

        self.assertFalse(paper_args.live)
        self.assertTrue(live_args.live)
        self.assertEqual(paper_args.amount, 1.0)
        self.assertEqual(paper_args.max_exposure, 3.0)
        self.assertEqual(paper_args.max_positions, 1)
        self.assertEqual(paper_args.max_trade_attempts, 3)
        self.assertEqual(paper_args.min_score, 75.0)
        self.assertEqual(paper_args.max_buy_price_impact, 1.5)
        self.assertEqual(paper_args.max_roundtrip_loss_pct, -1.5)
        self.assertEqual(paper_args.min_observations, 3)
        self.assertEqual(paper_args.observation_window_minutes, 10.0)
        self.assertEqual(paper_args.max_impact_drift_pct, 0.75)
        self.assertEqual(paper_args.max_roundtrip_drift_pct, 1.0)

    def test_contest_live_micro_3_profile_keeps_micro_budget_with_three_positions(self):
        args = overnight_bot.parse_args(["--profile", "contest-live-micro-3", "--live", "--session-name", "test-live-micro-3"])

        bot = overnight_bot.Bot(args)

        self.assertTrue(bot.live)
        self.assertEqual(args.amount, 1.0)
        self.assertEqual(args.max_exposure, 3.0)
        self.assertEqual(args.max_positions, 3)
        self.assertEqual(args.max_trade_attempts, 3)
        self.assertEqual(args.min_usdc_reserve, 10.0)
        self.assertEqual(args.min_score, 75.0)
        self.assertEqual(args.max_buy_price_impact, 1.5)
        self.assertEqual(args.max_roundtrip_loss_pct, -1.5)
        self.assertEqual(args.max_auto_slippage, 1.5)
        self.assertEqual(args.stop_loss_pct, -2.5)
        self.assertEqual(args.max_hold_minutes, 15.0)
        self.assertEqual(args.min_observations, 3)
        self.assertEqual(args.max_impact_drift_pct, 0.75)
        self.assertEqual(args.max_roundtrip_drift_pct, 1.0)
        self.assertTrue(args.close_at_end)

    def test_session_name_must_stay_under_runtime(self):
        for bad_name in ["../evil", "/tmp/evil", "nested/session", "bad session"]:
            with self.subTest(bad_name=bad_name):
                with self.assertRaises(ValueError):
                    overnight_bot.safe_session_dir(bad_name)

        safe = overnight_bot.safe_session_dir("safe-session_01.2")
        self.assertEqual(safe.parent, overnight_bot.RUNTIME_DIR.resolve())

    def test_live20_profile_is_user_approved_20_usdc_budget(self):
        args = overnight_bot.parse_args(["--profile", "contest-live-20", "--session-name", "test-live20"])

        self.assertFalse(args.live)
        self.assertEqual(args.amount, 4.0)
        self.assertEqual(args.max_exposure, 20.0)
        self.assertEqual(args.max_positions, 5)
        self.assertEqual(args.max_trade_attempts, 10)
        self.assertEqual(args.min_score, 72.0)
        self.assertEqual(args.max_buy_price_impact, 2.0)
        self.assertEqual(args.max_roundtrip_loss_pct, -2.25)
        self.assertEqual(args.max_auto_slippage, 2.0)
        self.assertEqual(args.stop_loss_pct, -3.0)
        self.assertEqual(args.take_profit_pct, 5.5)
        self.assertEqual(args.max_hold_minutes, 30.0)
        self.assertEqual(args.min_observations, 3)
        self.assertEqual(args.max_impact_drift_pct, 1.0)
        self.assertEqual(args.max_roundtrip_drift_pct, 1.25)

    def test_live_requires_approved_live_profile(self):
        args = overnight_bot.parse_args(["--profile", "contest-paper", "--live", "--session-name", "test-live-blocked"])

        with self.assertRaises(ValueError):
            overnight_bot.Bot(args)

    def test_live20_caps_are_enforced_even_with_loose_cli_flags(self):
        args = overnight_bot.parse_args([
            "--profile",
            "contest-live-20",
            "--live",
            "--amount",
            "99",
            "--max-exposure",
            "99",
            "--max-positions",
            "9",
            "--max-trade-attempts",
            "99",
            "--min-usdc-reserve",
            "0.01",
            "--min-score",
            "1",
            "--max-buy-price-impact",
            "9",
            "--max-roundtrip-loss-pct",
            "-99",
            "--max-auto-slippage",
            "9",
            "--stop-loss-pct",
            "-99",
            "--max-hold-minutes",
            "99",
            "--min-observations",
            "1",
            "--max-impact-drift-pct",
            "9",
            "--max-roundtrip-drift-pct",
            "9",
            "--session-name",
            "test-live20-caps",
        ])

        bot = overnight_bot.Bot(args)

        self.assertTrue(bot.live)
        self.assertEqual(args.amount, 4.0)
        self.assertEqual(args.max_exposure, 20.0)
        self.assertEqual(args.max_positions, 5)
        self.assertEqual(args.max_trade_attempts, 10)
        self.assertEqual(args.min_usdc_reserve, 10.0)
        self.assertEqual(args.min_score, 72.0)
        self.assertEqual(args.max_buy_price_impact, 2.0)
        self.assertEqual(args.max_roundtrip_loss_pct, -2.25)
        self.assertEqual(args.max_auto_slippage, 2.0)
        self.assertEqual(args.stop_loss_pct, -3.0)
        self.assertEqual(args.max_hold_minutes, 30.0)
        self.assertEqual(args.min_observations, 3)
        self.assertEqual(args.max_impact_drift_pct, 1.0)
        self.assertEqual(args.max_roundtrip_drift_pct, 1.25)
        self.assertTrue(args.close_at_end)

    def test_numeric_runtime_args_must_be_positive(self):
        bad_cases = [
            ["--amount", "-1"],
            ["--min-score", "-1"],
            ["--leaderboard-wallet-rows", "0"],
            ["--leaderboard-tokens-per-wallet", "0"],
            ["--take-profit-pct", "0"],
        ]
        for flags in bad_cases:
            with self.subTest(flags=flags):
                args = overnight_bot.parse_args(flags + ["--session-name", "bad-negative"])
                with self.assertRaises(ValueError):
                    overnight_bot.Bot(args)

    def test_non_finite_runtime_args_are_rejected(self):
        fields = [
            "--amount",
            "--max-exposure",
            "--min-usdc-reserve",
            "--min-score",
            "--max-buy-price-impact",
            "--max-roundtrip-loss-pct",
            "--max-auto-slippage",
            "--stop-loss-pct",
            "--max-hold-minutes",
            "--max-impact-drift-pct",
            "--max-roundtrip-drift-pct",
        ]
        for flag in fields:
            for bad_value in ["nan", "inf", "-inf"]:
                with self.subTest(flag=flag, bad_value=bad_value):
                    args = overnight_bot.parse_args([
                        "--profile",
                        "contest-live-20",
                        "--live",
                        f"{flag}={bad_value}",
                        "--session-name",
                        "bad-nonfinite",
                    ])
                    with self.assertRaises(ValueError):
                        overnight_bot.Bot(args)

    def test_live_micro_caps_are_enforced_even_with_loose_cli_flags(self):
        args = overnight_bot.parse_args([
            "--profile",
            "contest-live-micro",
            "--live",
            "--amount",
            "9",
            "--max-exposure",
            "99",
            "--max-positions",
            "9",
            "--max-trade-attempts",
            "9",
            "--min-usdc-reserve",
            "0.01",
            "--min-score",
            "1",
            "--max-buy-price-impact",
            "9",
            "--max-roundtrip-loss-pct",
            "-99",
            "--max-auto-slippage",
            "9",
            "--stop-loss-pct",
            "-99",
            "--max-hold-minutes",
            "99",
            "--min-observations",
            "1",
            "--max-impact-drift-pct",
            "9",
            "--max-roundtrip-drift-pct",
            "9",
            "--session-name",
            "test-live-caps",
        ])

        bot = overnight_bot.Bot(args)

        self.assertTrue(bot.live)
        self.assertEqual(args.amount, 1.0)
        self.assertEqual(args.max_exposure, 3.0)
        self.assertEqual(args.max_positions, 1)
        self.assertEqual(args.max_trade_attempts, 3)
        self.assertEqual(args.min_usdc_reserve, 10.0)
        self.assertEqual(args.min_score, 75.0)
        self.assertEqual(args.max_buy_price_impact, 1.5)
        self.assertEqual(args.max_roundtrip_loss_pct, -1.5)
        self.assertEqual(args.max_auto_slippage, 1.5)
        self.assertEqual(args.stop_loss_pct, -2.5)
        self.assertEqual(args.max_hold_minutes, 15.0)
        self.assertEqual(args.min_observations, 3)
        self.assertEqual(args.max_impact_drift_pct, 0.75)
        self.assertEqual(args.max_roundtrip_drift_pct, 1.0)
        self.assertTrue(args.close_at_end)

    def test_wallet_balance_does_not_use_force_flag(self):
        args = overnight_bot.parse_args(["--session-name", "test-no-force"])
        captured = {}

        def fake_run_cmd(self, cmd, timeout=120):
            captured["cmd"] = cmd
            return 0, {"data": {"details": []}}, "", ""

        with patch.object(overnight_bot.Bot, "run_cmd", fake_run_cmd):
            bot = overnight_bot.Bot(args)
            bot.token_assets()

        self.assertNotIn("--force", captured["cmd"])

    def test_live_buy_preflight_auto_topups_sol_before_scan(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--profile", "contest-live-100", "--live", "--session-name", "test-sol-auto-topup"
                ])
                bot = overnight_bot.Bot(args)
                bot.usdc_balance = lambda: 253.5
                sol_balances = [0.003, 0.030]
                bot.native_sol_balance = lambda: sol_balances.pop(0)
                executions = []
                bot.execute_swap = lambda from_token, to_token, amount, reason: executions.append((from_token, to_token, amount, reason)) or (True, {"txHash": "TopupTx111"})

                ok, reason = bot.can_buy()

                self.assertTrue(ok, reason)
                self.assertEqual(executions, [("usdc", "sol", args.sol_topup_usdc, "sol_topup")])
                self.assertAlmostEqual(bot.last_sol_balance, 0.030)
                events = bot.events_path.read_text(encoding="utf-8")
                self.assertIn('"event": "sol_topup_selected"', events)
                self.assertIn('"event": "sol_topup_complete"', events)

    def test_live_buy_preflight_blocks_low_sol_when_auto_topup_disabled(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--profile", "contest-live-100", "--live", "--no-auto-sol-topup", "--session-name", "test-low-sol-reserve"
                ])
                bot = overnight_bot.Bot(args)
                bot.usdc_balance = lambda: 253.5
                bot.native_sol_balance = lambda: 0.003
                bot.scan = lambda: (_ for _ in ()).throw(AssertionError("low SOL must block before scan"))

                bot.maybe_buy()

                events = [line for line in bot.events_path.read_text(encoding="utf-8").splitlines() if line]
                self.assertTrue(any('"event": "buy_skip"' in line and "SOL" in line for line in events))

    def test_live_execute_accounts_sol_burn_after_successful_swap(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--profile", "contest-live-100", "--live", "--session-name", "test-sol-burn"
                ])
                bot = overnight_bot.Bot(args)
                balances = [0.050, 0.0468]
                bot.native_sol_balance = lambda: balances.pop(0)
                bot.run_cmd = lambda cmd, timeout=120: (0, {"ok": True, "txHash": "TxHash111111111111111111111111111111111111111111"}, "", "")

                success, result = bot.execute_swap("usdc", "Token111", 10.0, reason="buy")

                self.assertTrue(success)
                self.assertEqual(result["txHash"], "TxHash111111111111111111111111111111111111111111")
                self.assertAlmostEqual(bot.sol_burn_est, 0.0032)
                self.assertAlmostEqual(bot.last_sol_balance, 0.0468)
                events = bot.events_path.read_text(encoding="utf-8")
                self.assertIn('"event": "sol_fee_spent"', events)
                self.assertIn('"sol_spent": 0.0032', events)

    def test_security_low_blocks_string_boolean_honeypot_flags(self):
        args = overnight_bot.parse_args(["--session-name", "test-security-flags"])

        def fake_run_cmd(self, cmd, timeout=120):
            return 0, {"data": [{"riskLevel": "LOW", "isHoneyPot": "true"}]}, "", ""

        with patch.object(overnight_bot.Bot, "run_cmd", fake_run_cmd):
            bot = overnight_bot.Bot(args)
            ok, risk, row = bot.security_low("token")

        self.assertFalse(ok)
        self.assertEqual(risk, "LOW")
        self.assertEqual(row["isHoneyPot"], "true")

    def test_entry_observation_gate_requires_repeated_samples(self):
        ready, reason, metrics = overnight_bot.evaluate_entry_observations(
            [{"impact": 0.7, "roundtrip_pnl_pct": -0.8}],
            min_observations=2,
            max_impact_drift_pct=1.0,
            max_roundtrip_drift_pct=1.25,
        )

        self.assertFalse(ready)
        self.assertIn("needs 2 observations", reason)
        self.assertEqual(metrics["observation_count"], 1)

    def test_entry_observation_gate_blocks_unstable_quotes(self):
        ready, reason, metrics = overnight_bot.evaluate_entry_observations(
            [
                {"impact": 0.4, "roundtrip_pnl_pct": -0.4},
                {"impact": 2.0, "roundtrip_pnl_pct": -2.5},
            ],
            min_observations=2,
            max_impact_drift_pct=1.0,
            max_roundtrip_drift_pct=1.25,
        )

        self.assertFalse(ready)
        self.assertIn("impact drift", reason)
        self.assertGreater(metrics["impact_drift_pct"], 1.0)

    def test_entry_observation_gate_allows_stable_quotes(self):
        ready, reason, metrics = overnight_bot.evaluate_entry_observations(
            [
                {"impact": 0.6, "roundtrip_pnl_pct": -0.8},
                {"impact": 0.9, "roundtrip_pnl_pct": -1.0},
            ],
            min_observations=2,
            max_impact_drift_pct=1.0,
            max_roundtrip_drift_pct=1.25,
        )

        self.assertTrue(ready)
        self.assertEqual(reason, "quote_stable")
        self.assertEqual(metrics["observation_count"], 2)

    def test_router_caps_fresh_pump_exhaustion_at_watch(self):
        cand = router.Candidate(
            chain="501",
            address="FreshPump111",
            symbol="PUMP",
            name="Fresh Pump",
            score=81.0,
            metrics={
                "quote_status": "ok",
                "security_risk": "LOW",
                "price_impact": 1.2,
                "liquidity_usd": 45_000,
                "pair_age_minutes": 175,
                "change_percent": 6313,
                "price_change_m5": -13.0,
            },
        )

        router.finalize_decisions([cand], "usdc")

        self.assertEqual(cand.decision, "WATCH")
        self.assertEqual(cand.metrics["market_risk"], "EXTREME")
        self.assertTrue(any("fresh pump exhaustion" in risk for risk in cand.risks))

    def test_candidate_ok_blocks_extreme_market_risk_even_if_security_low(self):
        args = overnight_bot.parse_args(["--profile", "contest-live-20", "--session-name", "test-market-risk"])
        bot = overnight_bot.Bot(args)
        cand = SimpleNamespace(
            decision="CANDIDATE",
            score=90,
            symbol="PUMP",
            name="Fresh Pump",
            address="FreshPump111",
            risks=[],
            metrics={
                "quote_status": "ok",
                "security_risk": "LOW",
                "market_risk": "EXTREME",
                "price_impact": 1.0,
            },
        )

        ok, reason = bot.candidate_ok(cand)

        self.assertFalse(ok)
        self.assertIn("market risk EXTREME", reason)

    def test_entry_observation_gate_blocks_non_finite_metrics(self):
        ready, reason, metrics = overnight_bot.evaluate_entry_observations(
            [
                {"impact": 0.6, "roundtrip_pnl_pct": -0.8},
                {"impact": "nan", "roundtrip_pnl_pct": -1.0},
            ],
            min_observations=2,
            max_impact_drift_pct=1.0,
            max_roundtrip_drift_pct=1.25,
        )

        self.assertFalse(ready)
        self.assertIn("non-finite quote metrics", reason)
        self.assertEqual(metrics["observation_count"], 2)

    def test_candidate_ok_blocks_non_finite_score_and_impact(self):
        args = overnight_bot.parse_args(["--profile", "contest-live-20", "--session-name", "test-nonfinite-candidate"])
        bot = overnight_bot.Bot(args)
        base = dict(
            decision="CANDIDATE",
            symbol="GOOD",
            name="Good Token",
            address="TokenAddress111",
            risks=[],
            metrics={"quote_status": "ok", "security_risk": "LOW", "price_impact": 1.0},
        )

        ok, reason = bot.candidate_ok(SimpleNamespace(score="nan", **base))
        self.assertFalse(ok)
        self.assertIn("non-finite score", reason)

        bad_impact = dict(base)
        bad_impact["metrics"] = {"quote_status": "ok", "security_risk": "LOW", "price_impact": "inf"}
        ok, reason = bot.candidate_ok(SimpleNamespace(score=80, **bad_impact))
        self.assertFalse(ok)
        self.assertIn("non-finite impact", reason)

    def test_quote_blocks_non_finite_external_metrics(self):
        args = overnight_bot.parse_args(["--profile", "contest-live-20", "--session-name", "test-nonfinite-quote"])

        def fake_run_cmd(self, cmd, timeout=120):
            return 0, {
                "data": [{
                    "fromTokenAmount": "4000000",
                    "toTokenAmount": "1000000000",
                    "priceImpactPercent": "nan",
                    "fromToken": {"decimal": "6", "taxRate": "0", "tokenSymbol": "USDC"},
                    "toToken": {"decimal": "6", "taxRate": "0", "tokenSymbol": "BAD", "isHoneyPot": "false"},
                    "dexRouterList": [],
                }]
            }, "", ""

        with patch.object(overnight_bot.Bot, "run_cmd", fake_run_cmd):
            bot = overnight_bot.Bot(args)
            quote = bot.quote("usdc", "bad", 4)

        self.assertFalse(quote["ok"])
        self.assertIn("priceImpactPercent", quote["error"])

    def test_live_monitor_reconciles_zero_wallet_balance_instead_of_selling_stale_amount(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--profile", "contest-live-20", "--live", "--session-name", "test-zero-live-balance"
                ])
                bot = overnight_bot.Bot(args)
                bot.positions = [overnight_bot.Position(
                    id="pos-1",
                    symbol="ZERO",
                    address="ZeroToken111",
                    entry_usdc=4.0,
                    token_amount=12345.0,
                    entry_time=overnight_bot.iso_now(),
                    buy_tx="BuyTx111",
                )]
                bot.token_balance_checked = lambda address: (True, 0.0, "ZERO")

                def should_not_quote(*args, **kwargs):
                    raise AssertionError("live zero balance must not quote/sell stale token_amount")

                bot.quote = should_not_quote
                bot.execute_swap = should_not_quote

                bot.monitor_positions()

                self.assertEqual(bot.positions, [])
                self.assertEqual(len(bot.closed), 1)
                self.assertEqual(bot.closed[0]["reason"], "live_zero_balance")
                self.assertEqual(bot.closed[0]["status"], "closed")
                self.assertEqual(bot.closed[0]["exit_usdc_est"], 0.0)

    def test_live_monitor_keeps_position_open_when_wallet_balance_check_fails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--profile", "contest-live-20", "--live", "--session-name", "test-balance-failure"
                ])
                bot = overnight_bot.Bot(args)
                bot.positions = [overnight_bot.Position(
                    id="pos-1",
                    symbol="UNKNOWN",
                    address="UnknownToken111",
                    entry_usdc=4.0,
                    token_amount=12345.0,
                    entry_time=overnight_bot.iso_now(),
                    buy_tx="BuyTx111",
                )]
                bot.token_balance_checked = lambda address: (False, 0.0, "")

                def should_not_quote(*args, **kwargs):
                    raise AssertionError("failed balance check must not quote/sell stale token_amount")

                bot.quote = should_not_quote
                bot.execute_swap = should_not_quote

                bot.monitor_positions()

                self.assertEqual(len(bot.positions), 1)
                self.assertEqual(bot.closed, [])

    def test_soft_stop_requires_confirmation_and_keeps_position_when_quote_recovers(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--session-name", "test-soft-stop-recovery",
                    "--stop-loss-pct", "-4",
                    "--hard-stop-pct", "-10",
                    "--soft-stop-confirm-delay-sec", "0",
                ])
                bot = overnight_bot.Bot(args)
                bot.positions = [overnight_bot.Position(
                    id="pos-1",
                    symbol="WICK",
                    address="WickToken111",
                    entry_usdc=10.0,
                    token_amount=100.0,
                    entry_time=overnight_bot.iso_now(),
                )]
                quotes = [
                    {"ok": True, "to_amount": 9.30, "route": "bad wick"},
                    {"ok": True, "to_amount": 9.80, "route": "recovered"},
                ]
                executions = []
                bot.quote = lambda *a, **k: quotes.pop(0)
                bot.execute_swap = lambda *a, **k: executions.append(a) or (True, {"paper": True})

                bot.monitor_positions()

                self.assertEqual(len(bot.positions), 1)
                self.assertEqual(bot.closed, [])
                self.assertEqual(executions, [])
                self.assertEqual(bot.positions[0].last_value_usdc, 9.80)
                self.assertAlmostEqual(bot.positions[0].last_pnl_pct, -2.0)

    def test_hard_stop_requires_confirmation_quote_before_exit(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--session-name", "test-hard-stop",
                    "--stop-loss-pct", "-4",
                    "--hard-stop-pct", "-10",
                    "--soft-stop-confirm-delay-sec", "0",
                ])
                bot = overnight_bot.Bot(args)
                bot.positions = [overnight_bot.Position(
                    id="pos-1",
                    symbol="DUMP",
                    address="DumpToken111",
                    entry_usdc=10.0,
                    token_amount=100.0,
                    entry_time=overnight_bot.iso_now(),
                )]
                quotes = [
                    {"ok": True, "to_amount": 8.80, "route": "dump"},
                    {"ok": True, "to_amount": 8.70, "route": "confirmed dump"},
                ]
                reasons = []
                bot.quote = lambda *a, **k: quotes.pop(0)
                bot.execute_swap = lambda from_token, to_token, amount, reason: reasons.append(reason) or (True, {"paper": True})

                bot.monitor_positions()

                self.assertEqual(bot.positions, [])
                self.assertEqual(len(bot.closed), 1)
                self.assertEqual(bot.closed[0]["reason"], "hard_stop_confirmed")
                self.assertEqual(reasons, ["hard_stop_confirmed"])

    def test_hard_stop_quote_recovery_keeps_position_open(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--session-name", "test-hard-stop-recovery",
                    "--stop-loss-pct", "-4",
                    "--hard-stop-pct", "-10",
                    "--soft-stop-confirm-delay-sec", "0",
                ])
                bot = overnight_bot.Bot(args)
                bot.positions = [overnight_bot.Position(
                    id="pos-1",
                    symbol="WICKDUMP",
                    address="WickDumpToken111",
                    entry_usdc=10.0,
                    token_amount=100.0,
                    entry_time=overnight_bot.iso_now(),
                )]
                quotes = [
                    {"ok": True, "to_amount": 8.80, "route": "bad wick"},
                    {"ok": True, "to_amount": 9.90, "route": "recovered"},
                ]
                executions = []
                bot.quote = lambda *a, **k: quotes.pop(0)
                bot.execute_swap = lambda *a, **k: executions.append(a) or (True, {"paper": True})

                bot.monitor_positions()

                self.assertEqual(len(bot.positions), 1)
                self.assertEqual(bot.closed, [])
                self.assertEqual(executions, [])
                self.assertEqual(bot.positions[0].last_value_usdc, 9.90)
                self.assertAlmostEqual(bot.positions[0].last_pnl_pct, -1.0)

    def test_trailing_stop_takes_priority_after_runner_activation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)):
                args = overnight_bot.parse_args([
                    "--session-name", "test-trailing-before-take-profit",
                    "--take-profit-pct", "8",
                    "--trail-after-pct", "5",
                    "--trail-drop-pct", "2.5",
                ])
                bot = overnight_bot.Bot(args)
                bot.positions = [overnight_bot.Position(
                    id="pos-1",
                    symbol="RUNNER",
                    address="RunnerToken111",
                    entry_usdc=10.0,
                    token_amount=100.0,
                    entry_time=overnight_bot.iso_now(),
                    peak_pnl_pct=12.0,
                )]
                reasons = []
                bot.quote = lambda *a, **k: {"ok": True, "to_amount": 10.90, "route": "runner pullback"}
                bot.execute_swap = lambda from_token, to_token, amount, reason: reasons.append(reason) or (True, {"paper": True})

                bot.monitor_positions()

                self.assertEqual(bot.positions, [])
                self.assertEqual(len(bot.closed), 1)
                self.assertEqual(bot.closed[0]["reason"], "trailing_stop")
                self.assertEqual(reasons, ["trailing_stop"])

    def test_live_open_position_uses_execute_to_amount_not_existing_wallet_balance(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)), patch.object(overnight_bot.time, "sleep", lambda *_: None):
                args = overnight_bot.parse_args([
                    "--profile", "contest-live-100", "--live", "--session-name", "test-live-buy-execute-amount"
                ])
                bot = overnight_bot.Bot(args)
                cand = SimpleNamespace(
                    decision="CANDIDATE",
                    score=90,
                    symbol="DELTA",
                    name="Delta Token",
                    address="DeltaToken111",
                    risks=[],
                    metrics={"quote_status": "ok", "security_risk": "LOW", "price_impact": 1.0},
                )
                bot.can_buy = lambda: (True, "ok")
                bot.scan = lambda: [cand]
                bot.security_low = lambda address: (True, "LOW", {})
                quotes = [
                    {"ok": True, "to_amount": 100.0, "price_impact_pct": 1.0, "route": "buy", "to_honeypot": False, "to_tax": 0, "to_symbol": "DELTA"},
                    {"ok": True, "to_amount": 9.8, "price_impact_pct": 1.0, "route": "sell"},
                ]
                bot.quote = lambda *a, **k: quotes.pop(0)
                bot.record_entry_observation = lambda *a, **k: (True, "quote_stable", {"observation_count": 2})
                bot.execute_swap = lambda *a, **k: (True, {"txHash": "BuyTx111", "obj": {"data": {"toAmount": "88.8"}}, "stdout": ""})
                bot.token_balance = lambda address: (188.8, "DELTA")

                bot.maybe_buy()

                self.assertEqual(len(bot.positions), 1)
                self.assertAlmostEqual(bot.positions[0].token_amount, 88.8)
                self.assertEqual(bot.positions[0].buy_tx, "BuyTx111")

    def test_live_open_position_prefers_wallet_delta_over_raw_execute_to_amount(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmpdir)), patch.object(overnight_bot.time, "sleep", lambda *_: None):
                args = overnight_bot.parse_args([
                    "--profile", "contest-live-100", "--live", "--session-name", "test-live-buy-wallet-delta"
                ])
                bot = overnight_bot.Bot(args)
                cand = SimpleNamespace(
                    decision="CANDIDATE",
                    score=90,
                    symbol="RAW",
                    name="Raw Amount Token",
                    address="RawToken111",
                    risks=[],
                    metrics={"quote_status": "ok", "security_risk": "LOW", "price_impact": 1.0},
                )
                bot.can_buy = lambda: (True, "ok")
                bot.scan = lambda: [cand]
                bot.security_low = lambda address: (True, "LOW", {})
                quotes = [
                    {"ok": True, "to_amount": 68263.399354, "price_impact_pct": 1.0, "route": "buy", "to_honeypot": False, "to_tax": 0, "to_symbol": "RAW"},
                    {"ok": True, "to_amount": 9.8, "price_impact_pct": 1.0, "route": "sell"},
                ]
                bot.quote = lambda *a, **k: quotes.pop(0)
                bot.record_entry_observation = lambda *a, **k: (True, "quote_stable", {"observation_count": 2})
                bot.execute_swap = lambda *a, **k: (True, {"txHash": "BuyTxRaw", "obj": {"data": {"toAmount": "68273905843"}}, "stdout": ""})
                balances = iter([(0.0, "RAW"), (68263.399354, "RAW")])
                bot.token_balance = lambda address: next(balances)

                bot.maybe_buy()

                self.assertEqual(len(bot.positions), 1)
                self.assertAlmostEqual(bot.positions[0].token_amount, 68263.399354)
                events = [json.loads(line) for line in (Path(tmpdir) / "test-live-buy-wallet-delta" / "events.jsonl").read_text().splitlines()]
                accounted = [e for e in events if e.get("event") == "position_amount_accounted"][-1]
                self.assertEqual(accounted["amount_source"], "wallet_delta")
                self.assertEqual(bot.positions[0].buy_tx, "BuyTxRaw")


if __name__ == "__main__":
    unittest.main()
