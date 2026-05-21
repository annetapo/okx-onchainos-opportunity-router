import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import overnight_bot


class NotificationTests(unittest.TestCase):
    def test_scan_noise_does_not_emit_operator_notification(self):
        msg = overnight_bot.format_notification({"event": "scan_candidate", "symbol": "NOISE"})

        self.assertIsNone(msg)

    def test_position_opened_notification_includes_action_risk_and_tx(self):
        msg = overnight_bot.format_notification(
            {
                "ts": "2026-05-17T00:00:00+00:00",
                "event": "position_opened",
                "mode": "LIVE",
                "symbol": "GOOD",
                "address": "GoodTokenAddress1234567890",
                "entry_usdc": 1.0,
                "buy_tx": "TxHash1234567890abcdef",
            }
        )

        self.assertIsNotNone(msg)
        assert msg is not None
        self.assertIn("BUY/OPEN", msg)
        self.assertIn("LIVE", msg)
        self.assertIn("GOOD", msg)
        self.assertIn("1", msg)
        self.assertIn("TxHash1234567890abcdef", msg)

    def test_bot_log_writes_important_events_to_notifications_jsonl(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(overnight_bot, "RUNTIME_DIR", Path(tmp)):
                args = overnight_bot.parse_args(["--session-name", "notify-test"])
                bot = overnight_bot.Bot(args)

                bot.log("scan_candidate", symbol="NOISE")
                bot.log("position_closed", symbol="GOOD", pnl_usdc_est=0.12, pnl_pct_est=4.0, reason="take_profit")

                rows = [json.loads(line) for line in bot.notifications_path.read_text().splitlines()]

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["event"], "position_closed")
        self.assertIn("CLOSE", rows[0]["message"])
        self.assertIn("take_profit", rows[0]["message"])


if __name__ == "__main__":
    unittest.main()
