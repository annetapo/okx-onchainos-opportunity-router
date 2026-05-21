import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import session_report


def write_event(path, **row):
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


class SessionReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="okx-report-test-"))

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_session_report_summarizes_trading_ladder_and_pnl(self):
        events = self.tmp_dir / "events.jsonl"
        write_event(events, ts="2026-05-16T00:00:00+00:00", event="bot_start", mode="PAPER", limits={"amount": 3})
        write_event(events, ts="2026-05-16T00:01:00+00:00", event="scan_done", count=8)
        write_event(events, ts="2026-05-16T00:01:01+00:00", event="candidate_skip", symbol="BAD", address="badaddr", reason="impact 8.00%")
        write_event(events, ts="2026-05-16T00:01:02+00:00", event="buy_gate_block", symbol="SPREAD", address="spreadaddr", reason="roundtrip_loss", roundtrip_pnl_pct=-6.2)
        write_event(events, ts="2026-05-16T00:01:30+00:00", event="candidate_observed", symbol="GOOD", address="goodaddr", observations=2, ready=True, stability_reason="stable")
        write_event(events, ts="2026-05-16T00:01:35+00:00", event="candidate_qualified", symbol="GOOD", address="goodaddr", observations=2, stage="QUALIFY")
        write_event(events, ts="2026-05-16T00:02:00+00:00", event="buy_selected", symbol="GOOD", address="goodaddr", amount_usdc=3.0, roundtrip_pnl_pct=-0.5)
        write_event(events, ts="2026-05-16T00:03:00+00:00", event="position_closed", symbol="GOOD", address="goodaddr", pnl_usdc_est=0.12, pnl_pct_est=4.0, reason="take_profit")
        write_event(events, ts="2026-05-16T00:03:01+00:00", event="micro_ready_candidate", symbol="GOOD", address="goodaddr", pnl_usdc_est=0.12, reason="profitable_paper_exit")

        report = session_report.build_report(self.tmp_dir)

        self.assertIn("Agentic Trading Session Report", report)
        self.assertIn("Mode: PAPER", report)
        self.assertIn("Scan cycles: 1", report)
        self.assertIn("Paper/live buy selections: 1", report)
        self.assertIn("Closed positions: 1", report)
        self.assertIn("Estimated realized PnL: +0.1200 USDC", report)
        self.assertIn("Qualified candidates: 1", report)
        self.assertIn("Micro-ready candidates: 1", report)
        self.assertIn("SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT → MICRO_READY", report)
        self.assertIn("BAD", report)
        self.assertIn("impact 8.00%", report)
        self.assertIn("SPREAD", report)
        self.assertIn("roundtrip_loss", report)
        self.assertIn("GOOD", report)
        self.assertIn("take_profit", report)

    def test_latest_mode_uses_last_bot_start_when_session_is_reused(self):
        events = self.tmp_dir / "events.jsonl"
        write_event(events, ts="2026-05-16T00:00:00+00:00", event="bot_start", mode="PAPER")
        write_event(events, ts="2026-05-16T00:10:00+00:00", event="bot_start", mode="LIVE")

        report = session_report.build_report(self.tmp_dir)

        self.assertIn("Mode: LIVE", report)


if __name__ == "__main__":
    unittest.main()
