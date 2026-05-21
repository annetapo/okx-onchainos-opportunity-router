#!/usr/bin/env python3
"""Guarded overnight runner for okx-opportunity-router.

This is a small live/paper execution wrapper around opportunity_router.py.
Default is PAPER mode. Live mode requires OKX_ROUTER_LIVE=1 or --live.

It intentionally uses strict limits and never passes --force.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shlex
import subprocess
import sys
import time
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
RUNTIME_DIR = SKILL_DIR / "runtime"

# Import sibling scanner.
sys.path.insert(0, str(SCRIPT_DIR))
import opportunity_router as router  # noqa: E402

SOLANA_WALLET = "6u9xQGg6GK78X9vR7WCueKUSXonhzVAhyWS9h6EA8uia"
USDC_SOL = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
DEFAULT_MIN_SOL_RESERVE = 0.02
DEFAULT_SOL_ENTRY_BUFFER = 0.005
DEFAULT_SOL_TOPUP_USDC = 5.0

STABLES = {"usdc", "usdt", "dai", "usd coin", "tether"}
NATIVES = {"sol", "wsol", "wrapped sol", "okb", "wokb", "eth", "weth", "bnb", "wbnb"}
SAFE_SESSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
LIVE_CAPS = {
    "amount": 1.0,
    "max_exposure": 3.0,
    "max_positions": 1,
    "max_trade_attempts": 3,
    "min_usdc_reserve": 10.0,
    "min_sol_reserve": DEFAULT_MIN_SOL_RESERVE,
    "sol_entry_buffer": DEFAULT_SOL_ENTRY_BUFFER,
    "min_score": 75.0,
    "max_buy_price_impact": 1.5,
    "max_roundtrip_loss_pct": -1.5,
    "max_auto_slippage": 1.5,
    "stop_loss_pct": -2.5,
    "hard_stop_pct": -10.0,
    "soft_stop_confirm_delay_sec": 20.0,
    "max_hold_minutes": 15.0,
    "min_observations": 3,
    "max_impact_drift_pct": 0.75,
    "max_roundtrip_drift_pct": 1.0,
}
LIVE_MICRO3_CAPS = {**LIVE_CAPS, "max_positions": 3}
LIVE_MICRO_MANY_CAPS = {
    **LIVE_CAPS,
    "amount": 5.0,
    "max_exposure": 20.0,
    "max_positions": 4,
    "max_trade_attempts": 30,
    "min_usdc_reserve": 130.0,
    "min_sol_reserve": DEFAULT_MIN_SOL_RESERVE,
    "sol_entry_buffer": DEFAULT_SOL_ENTRY_BUFFER,
    # Trade-seeking contest profile: 5 USDC entries with a 20 USDC exposure cap,
    # still preserving the contest participation balance buffer and never using force.
    "min_score": 50.0,
    "max_buy_price_impact": 4.0,
    "max_roundtrip_loss_pct": -4.0,
    "max_auto_slippage": 2.5,
    "stop_loss_pct": -3.0,
    "hard_stop_pct": -10.0,
    "soft_stop_confirm_delay_sec": 20.0,
    "min_observations": 2,
    "max_impact_drift_pct": 3.0,
    "max_roundtrip_drift_pct": 3.0,
}
LIVE20_CAPS = {
    "amount": 4.0,
    "max_exposure": 20.0,
    "max_positions": 5,
    "max_trade_attempts": 10,
    "min_usdc_reserve": 10.0,
    "min_sol_reserve": DEFAULT_MIN_SOL_RESERVE,
    "sol_entry_buffer": DEFAULT_SOL_ENTRY_BUFFER,
    "min_score": 72.0,
    "max_buy_price_impact": 2.0,
    "max_roundtrip_loss_pct": -2.25,
    "max_auto_slippage": 2.0,
    "stop_loss_pct": -3.0,
    "hard_stop_pct": -10.0,
    "soft_stop_confirm_delay_sec": 20.0,
    "max_hold_minutes": 30.0,
    "min_observations": 3,
    "max_impact_drift_pct": 1.0,
    "max_roundtrip_drift_pct": 1.25,
}
LIVE100_CAPS = {
    "amount": 10.0,
    "max_exposure": 100.0,
    "max_positions": 10,
    "max_trade_attempts": 30,
    "min_usdc_reserve": 130.0,
    "min_sol_reserve": DEFAULT_MIN_SOL_RESERVE,
    "sol_entry_buffer": DEFAULT_SOL_ENTRY_BUFFER,
    "min_score": 55.0,
    "max_buy_price_impact": 4.0,
    "max_roundtrip_loss_pct": -3.0,
    "max_auto_slippage": 2.5,
    "stop_loss_pct": -4.0,
    "hard_stop_pct": -10.0,
    "soft_stop_confirm_delay_sec": 20.0,
    # Keep timer exits profit-only; do not realize a loss solely because time passed.
    "max_hold_minutes": 15.0,
    "min_observations": 2,
    "max_impact_drift_pct": 3.0,
    "max_roundtrip_drift_pct": 3.0,
}
LIVE_CAPS_BY_PROFILE = {
    "contest-live-micro": LIVE_CAPS,
    "contest-live-micro-3": LIVE_MICRO3_CAPS,
    "contest-live-micro-many": LIVE_MICRO_MANY_CAPS,
    "contest-live-20": LIVE20_CAPS,
    "contest-live-100": LIVE100_CAPS,
}

PROFILE_DEFAULTS: dict[str, dict[str, Any]] = {
    "custom": {},
    # Active PAPER demo profile for the contest: it is not a passive guard.
    # It scans every minute, can open simulated positions, and forces exits.
    "contest-paper": {
        "amount": 3.0,
        "max_exposure": 9.0,
        "max_positions": 3,
        "max_trade_attempts": 12,
        "min_usdc_reserve": 10.0,
        "min_sol_reserve": DEFAULT_MIN_SOL_RESERVE,
        "sol_entry_buffer": DEFAULT_SOL_ENTRY_BUFFER,
        "min_score": 60.0,
        "max_buy_price_impact": 3.0,
        "max_roundtrip_loss_pct": -3.0,
        "max_auto_slippage": 2.0,
        "take_profit_pct": 4.0,
        "stop_loss_pct": -3.0,
        "hard_stop_pct": -10.0,
        "soft_stop_confirm_delay_sec": 20.0,
        "trail_after_pct": 3.0,
        "trail_drop_pct": 1.5,
        "max_hold_minutes": 20.0,
        "close_at_end": True,
        "interval_sec": 60,
        "hours": 2.0,
        "until": "",
        "limit": 8,
        "quote_top": 3,
        "leaderboard_wallet_rows": 5,
        "leaderboard_tokens_per_wallet": 1,
        "min_observations": 2,
        "observation_window_minutes": 8.0,
        "max_impact_drift_pct": 2.5,
        "max_roundtrip_drift_pct": 2.0,
    },
    # Live-cap profile: intentionally tiny and still requires explicit --live.
    # Without --live it runs as the same risk profile in PAPER mode.
    "contest-live-micro": {
        "amount": 1.0,
        "max_exposure": 3.0,
        "max_positions": 1,
        "max_trade_attempts": 3,
        "min_usdc_reserve": 10.0,
        "min_sol_reserve": DEFAULT_MIN_SOL_RESERVE,
        "sol_entry_buffer": DEFAULT_SOL_ENTRY_BUFFER,
        "min_score": 75.0,
        "max_buy_price_impact": 1.5,
        "max_roundtrip_loss_pct": -1.5,
        "max_auto_slippage": 1.5,
        "take_profit_pct": 4.0,
        "stop_loss_pct": -2.5,
        "hard_stop_pct": -10.0,
        "soft_stop_confirm_delay_sec": 20.0,
        "trail_after_pct": 3.0,
        "trail_drop_pct": 1.5,
        "max_hold_minutes": 15.0,
        "close_at_end": True,
        "interval_sec": 60,
        "hours": 0.5,
        "until": "",
        "limit": 8,
        "quote_top": 3,
        "leaderboard_wallet_rows": 5,
        "leaderboard_tokens_per_wallet": 1,
        "min_observations": 3,
        "observation_window_minutes": 10.0,
        "max_impact_drift_pct": 0.75,
        "max_roundtrip_drift_pct": 1.0,
    },
    # User-approved higher budget profile: $20 total exposure, still staged and gated.
    # This is not a $20 all-in entry; it splits risk across repeated-observation trades.
    "contest-live-20": {
        "amount": 4.0,
        "max_exposure": 20.0,
        "max_positions": 5,
        "max_trade_attempts": 10,
        "min_usdc_reserve": 10.0,
        "min_sol_reserve": DEFAULT_MIN_SOL_RESERVE,
        "sol_entry_buffer": DEFAULT_SOL_ENTRY_BUFFER,
        "min_score": 72.0,
        "max_buy_price_impact": 2.0,
        "max_roundtrip_loss_pct": -2.25,
        "max_auto_slippage": 2.0,
        "take_profit_pct": 5.5,
        "stop_loss_pct": -3.0,
        "hard_stop_pct": -10.0,
        "soft_stop_confirm_delay_sec": 20.0,
        "trail_after_pct": 4.0,
        "trail_drop_pct": 2.0,
        "max_hold_minutes": 30.0,
        "close_at_end": True,
        "interval_sec": 60,
        "hours": 1.0,
        "until": "",
        "limit": 10,
        "quote_top": 4,
        "leaderboard_wallet_rows": 8,
        "leaderboard_tokens_per_wallet": 1,
        "min_observations": 3,
        "observation_window_minutes": 10.0,
        "max_impact_drift_pct": 1.0,
        "max_roundtrip_drift_pct": 1.25,
    },
    "contest-live-100": {
        "amount": 10.0,
        "max_exposure": 100.0,
        "max_positions": 10,
        "max_trade_attempts": 30,
        "min_usdc_reserve": 130.0,
        "min_sol_reserve": DEFAULT_MIN_SOL_RESERVE,
        "sol_entry_buffer": DEFAULT_SOL_ENTRY_BUFFER,
        "min_score": 55.0,
        "max_buy_price_impact": 4.0,
        "max_roundtrip_loss_pct": -3.0,
        "max_auto_slippage": 2.5,
        "take_profit_pct": 8.0,
        "stop_loss_pct": -4.0,
        "hard_stop_pct": -10.0,
        "soft_stop_confirm_delay_sec": 20.0,
        "trail_after_pct": 5.0,
        "trail_drop_pct": 2.5,
        "max_hold_minutes": 15.0,
        "close_at_end": True,
        "interval_sec": 45,
        "hours": 1.0,
        "until": "",
        "limit": 12,
        "quote_top": 5,
        "leaderboard_wallet_rows": 10,
        "leaderboard_tokens_per_wallet": 1,
        "min_observations": 2,
        "observation_window_minutes": 10.0,
        "max_impact_drift_pct": 3.0,
        "max_roundtrip_drift_pct": 3.0,
    },
}
PROFILE_DEFAULTS["contest-live-micro-3"] = {
    **PROFILE_DEFAULTS["contest-live-micro"],
    "max_positions": 3,
}
PROFILE_DEFAULTS["contest-live-micro-many"] = {
    **PROFILE_DEFAULTS["contest-live-micro"],
    "max_exposure": 10.0,
    "max_positions": 10,
    "max_trade_attempts": 30,
    "min_usdc_reserve": 130.0,
    "hours": 1.0,
    "limit": 12,
    "quote_top": 5,
    "leaderboard_wallet_rows": 10,
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utc_now().isoformat(timespec="seconds")


def fnum(x: Any, default: float = 0.0) -> float:
    try:
        if x is None or x == "":
            return default
        value = float(str(x).replace(",", ""))
        return value if math.isfinite(value) else default
    except Exception:
        return default


def first_readable_amount(obj: Any, keys: tuple[str, ...]) -> float:
    """Find a positive already-readable amount in nested CLI JSON.

    OKX quote fields such as toTokenAmount are raw base-unit integers, so this
    helper intentionally only accepts explicitly readable fields like toAmount.
    """
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in keys:
                amount = fnum(value)
                if amount > 0:
                    return amount
        for value in obj.values():
            amount = first_readable_amount(value, keys)
            if amount > 0:
                return amount
    elif isinstance(obj, list):
        for value in obj:
            amount = first_readable_amount(value, keys)
            if amount > 0:
                return amount
    return 0.0


def executed_to_amount(result: dict[str, Any]) -> float:
    """Return actual readable output amount from a swap execute result, if present."""
    keys = ("toAmount", "to_amount", "readableToAmount", "readable_to_amount")
    amount = first_readable_amount(result.get("obj"), keys)
    if amount > 0:
        return amount
    stdout = str(result.get("stdout") or "").strip()
    if stdout:
        try:
            parsed = json.loads(stdout)
        except Exception:
            parsed = None
        amount = first_readable_amount(parsed, keys)
        if amount > 0:
            return amount
    return 0.0


def finite_float(x: Any, field: str) -> float:
    try:
        value = float(str(x).replace(",", ""))
    except Exception as exc:
        raise ValueError(f"{field} must be a finite number") from exc
    if not math.isfinite(value):
        raise ValueError(f"{field} must be a finite number")
    return value


def finite_int(x: Any, field: str) -> int:
    value = finite_float(x, field)
    if not value.is_integer():
        raise ValueError(f"{field} must be an integer")
    return int(value)


def truthy_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return False


def normalize_flag_name(name: str) -> str:
    return "".join(ch.lower() for ch in name if ch.isalnum())


def safe_session_dir(session_name: str) -> Path:
    name = str(session_name or "")
    if not SAFE_SESSION_RE.fullmatch(name):
        raise ValueError("session name must be a simple slug: letters, numbers, dot, underscore, dash")
    candidate = (RUNTIME_DIR / name).resolve()
    runtime_root = RUNTIME_DIR.resolve()
    if candidate.parent != runtime_root:
        raise ValueError("session name must stay directly under runtime/")
    return candidate


def validate_runtime_args(args: argparse.Namespace, *, live_requested: bool) -> None:
    chain = str(args.chain).lower()
    if chain != "solana":
        raise ValueError("overnight_bot currently supports only --chain solana; use opportunity_router.py for quote-only scans on other chains")

    positive_fields = [
        "amount",
        "max_exposure",
        "max_positions",
        "max_trade_attempts",
        "min_usdc_reserve",
        "min_sol_reserve",
        "sol_entry_buffer",
        "sol_topup_usdc",
        "min_score",
        "max_buy_price_impact",
        "max_auto_slippage",
        "take_profit_pct",
        "trail_after_pct",
        "trail_drop_pct",
        "max_hold_minutes",
        "interval_sec",
        "hours",
        "limit",
        "quote_top",
        "leaderboard_wallet_rows",
        "leaderboard_tokens_per_wallet",
        "min_observations",
        "observation_window_minutes",
        "max_impact_drift_pct",
        "max_roundtrip_drift_pct",
    ]
    for field in positive_fields:
        if finite_float(getattr(args, field, 0), field) <= 0:
            raise ValueError(f"{field} must be positive")
    if finite_float(getattr(args, "soft_stop_confirm_delay_sec", 0), "soft_stop_confirm_delay_sec") < 0:
        raise ValueError("soft_stop_confirm_delay_sec must be non-negative")
    for field in ["max_roundtrip_loss_pct", "stop_loss_pct", "hard_stop_pct"]:
        if finite_float(getattr(args, field, 0), field) >= 0:
            raise ValueError(f"{field} must be negative")
    if finite_float(args.max_exposure, "max_exposure") < finite_float(args.amount, "amount"):
        raise ValueError("max_exposure must be >= amount")

    # Every buy-capable bot mode requires repeated quote/roundtrip observations.
    # A single fresh quote is allowed for quote-only reports, but not for bot buys.
    args.min_observations = max(2, finite_int(args.min_observations, "min_observations"))

    if not live_requested:
        if finite_float(args.hard_stop_pct, "hard_stop_pct") >= finite_float(args.stop_loss_pct, "stop_loss_pct"):
            raise ValueError("hard_stop_pct must be deeper than stop_loss_pct")
        return

    caps = LIVE_CAPS_BY_PROFILE.get(args.profile)
    if not caps:
        allowed = ", ".join(sorted(LIVE_CAPS_BY_PROFILE))
        raise ValueError(f"live trading is only allowed with one of: {allowed}")

    # Hard live caps are enforced even if the caller passes looser explicit flags.
    args.amount = min(finite_float(args.amount, "amount"), caps["amount"])
    args.max_exposure = min(finite_float(args.max_exposure, "max_exposure"), caps["max_exposure"])
    args.max_positions = min(finite_int(args.max_positions, "max_positions"), caps["max_positions"])
    args.max_trade_attempts = min(finite_int(args.max_trade_attempts, "max_trade_attempts"), caps["max_trade_attempts"])
    args.min_usdc_reserve = max(finite_float(args.min_usdc_reserve, "min_usdc_reserve"), caps["min_usdc_reserve"])
    args.min_sol_reserve = max(finite_float(args.min_sol_reserve, "min_sol_reserve"), caps["min_sol_reserve"])
    args.sol_entry_buffer = max(finite_float(args.sol_entry_buffer, "sol_entry_buffer"), caps["sol_entry_buffer"])
    args.sol_topup_usdc = min(finite_float(args.sol_topup_usdc, "sol_topup_usdc"), caps.get("sol_topup_usdc", DEFAULT_SOL_TOPUP_USDC))
    args.min_score = max(finite_float(args.min_score, "min_score"), caps["min_score"])
    args.max_buy_price_impact = min(finite_float(args.max_buy_price_impact, "max_buy_price_impact"), caps["max_buy_price_impact"])
    args.max_roundtrip_loss_pct = max(finite_float(args.max_roundtrip_loss_pct, "max_roundtrip_loss_pct"), caps["max_roundtrip_loss_pct"])
    args.max_auto_slippage = min(finite_float(args.max_auto_slippage, "max_auto_slippage"), caps["max_auto_slippage"])
    args.stop_loss_pct = max(finite_float(args.stop_loss_pct, "stop_loss_pct"), caps["stop_loss_pct"])
    args.hard_stop_pct = max(finite_float(args.hard_stop_pct, "hard_stop_pct"), caps["hard_stop_pct"])
    args.soft_stop_confirm_delay_sec = max(
        finite_float(args.soft_stop_confirm_delay_sec, "soft_stop_confirm_delay_sec"),
        caps["soft_stop_confirm_delay_sec"],
    )
    args.max_hold_minutes = min(finite_float(args.max_hold_minutes, "max_hold_minutes"), caps["max_hold_minutes"])
    args.min_observations = max(finite_int(args.min_observations, "min_observations"), caps["min_observations"])
    args.max_impact_drift_pct = min(finite_float(args.max_impact_drift_pct, "max_impact_drift_pct"), caps["max_impact_drift_pct"])
    args.max_roundtrip_drift_pct = min(finite_float(args.max_roundtrip_drift_pct, "max_roundtrip_drift_pct"), caps["max_roundtrip_drift_pct"])
    if args.max_exposure < args.amount:
        raise ValueError("max_exposure must be >= amount after live caps")
    if args.hard_stop_pct >= args.stop_loss_pct:
        raise ValueError("hard_stop_pct must be deeper than stop_loss_pct after live caps")
    # Preserve an explicit --no-close-at-end for contest runs. Forced session-end
    # liquidation can realize avoidable losses when the operator wants to let a
    # position recover instead of closing only because the bot deadline arrived.


def evaluate_entry_observations(
    observations: list[dict[str, Any]],
    *,
    min_observations: int,
    max_impact_drift_pct: float,
    max_roundtrip_drift_pct: float,
) -> tuple[bool, str, dict[str, Any]]:
    """Return whether repeated quote/roundtrip observations are stable enough to buy.

    Observations are already filtered to a recent window by the caller. The gate
    intentionally checks the latest repeated samples rather than a single fresh
    quote, so a one-off pump spike cannot immediately trigger a buy.
    """
    usable = [o for o in observations if isinstance(o, dict)]
    sample = usable[-max(1, int(min_observations)):]
    try:
        impacts = [abs(finite_float(o.get("impact"), "observation.impact")) for o in sample]
        roundtrips = [finite_float(o.get("roundtrip_pnl_pct"), "observation.roundtrip_pnl_pct") for o in sample]
    except ValueError as exc:
        return False, f"non-finite quote metrics: {exc}", {
            "observation_count": len(usable),
            "sample_count": len(sample),
            "impact_drift_pct": 0.0,
            "roundtrip_drift_pct": 0.0,
        }
    metrics: dict[str, Any] = {
        "observation_count": len(usable),
        "sample_count": len(sample),
        "impact_drift_pct": 0.0,
        "roundtrip_drift_pct": 0.0,
    }
    if len(usable) < max(1, int(min_observations)):
        return False, f"needs {int(min_observations)} observations, has {len(usable)}", metrics
    if not impacts or not roundtrips:
        return False, "missing quote metrics", metrics

    impact_drift = max(impacts) - min(impacts)
    roundtrip_drift = max(roundtrips) - min(roundtrips)
    metrics.update(
        {
            "latest_impact_pct": impacts[-1],
            "latest_roundtrip_pnl_pct": roundtrips[-1],
            "impact_drift_pct": impact_drift,
            "roundtrip_drift_pct": roundtrip_drift,
            "worst_roundtrip_pnl_pct": min(roundtrips),
            "best_roundtrip_pnl_pct": max(roundtrips),
        }
    )
    if impact_drift > max_impact_drift_pct:
        return False, f"impact drift {impact_drift:.2f}% > max {max_impact_drift_pct:.2f}%", metrics
    if roundtrip_drift > max_roundtrip_drift_pct:
        return False, f"roundtrip drift {roundtrip_drift:.2f}% > max {max_roundtrip_drift_pct:.2f}%", metrics
    return True, "quote_stable", metrics


def short(addr: str) -> str:
    if not addr:
        return ""
    return addr[:6] + "…" + addr[-6:] if len(addr) > 14 else addr


OPERATOR_NOTIFY_EVENTS = {
    "bot_start",
    "candidate_qualified",
    "buy_selected",
    "position_opened",
    "exit_selected",
    "position_closed",
    "micro_ready_candidate",
    "live_execute_failed",
    "buy_failed_skip_token",
    "loop_error",
    "final_close_error",
    "wallet_balance_failed",
    "sol_balance_low",
    "sol_topup_selected",
    "sol_topup_complete",
    "sol_topup_failed",
    "sol_fee_spent",
    "exit_quote_failed",
    "bot_done",
}
ERROR_NOTIFY_EVENTS = {
    "live_execute_failed",
    "buy_failed_skip_token",
    "loop_error",
    "final_close_error",
    "wallet_balance_failed",
    "sol_balance_low",
    "sol_topup_failed",
    "exit_quote_failed",
}


def _fmt_pct(value: Any) -> str:
    try:
        return f"{fnum(value):+.2f}%"
    except Exception:
        return "n/a"


def _fmt_usdc(value: Any) -> str:
    try:
        return f"{fnum(value):.4f} USDC"
    except Exception:
        return "n/a"


def format_notification(row: dict[str, Any]) -> str | None:
    """Format one operator-facing notification, or None for noisy events."""
    event = str(row.get("event") or "")
    if event not in OPERATOR_NOTIFY_EVENTS:
        return None

    ts = str(row.get("ts") or iso_now())
    symbol = str(row.get("symbol") or "")
    address = short(str(row.get("address") or ""))
    token = f"{symbol} `{address}`".strip() if symbol or address else ""
    mode = str(row.get("mode") or "")

    if event == "bot_start":
        limits = row.get("limits") if isinstance(row.get("limits"), dict) else {}
        profile = limits.get("profile") or row.get("profile") or "custom"
        live_mode = mode or ("LIVE" if row.get("live") else "PAPER")
        return (
            f"🟢 OKX Router START — {live_mode}\n"
            f"profile: `{profile}`\n"
            f"per trade: `{limits.get('max_usdc_per_trade', '?')}` USDC\n"
            f"max positions: `{limits.get('max_open_positions', '?')}`\n"
            f"max exposure: `{limits.get('max_total_exposure_usdc', '?')}` USDC"
        )
    if event == "candidate_qualified":
        return f"✅ Candidate qualified: {token}\nobservations: `{row.get('observations', '?')}`\nimpact: `{_fmt_pct(row.get('latest_impact_pct'))}`"
    if event == "buy_selected":
        return f"🟡 BUY selected: {token}\namount: `{_fmt_usdc(row.get('amount_usdc'))}`\nroundtrip est: `{_fmt_pct(row.get('roundtrip_pnl_pct'))}`"
    if event == "position_opened":
        tx = str(row.get("buy_tx") or "")
        live_mode = mode or "PAPER"
        return f"🟢 BUY/OPEN — {live_mode}\n{token}\nentry: `{_fmt_usdc(row.get('entry_usdc'))}`\ntx: `{tx or 'paper'}`"
    if event == "exit_selected":
        return f"🟠 EXIT selected: {token}\nreason: `{row.get('reason', '?')}`\nest value: `{_fmt_usdc(row.get('value_usdc_est'))}`\nPnL: `{_fmt_pct(row.get('pnl_pct'))}`"
    if event == "position_closed":
        tx = str(row.get("sell_tx") or "")
        return f"🔵 CLOSE: {token}\nreason: `{row.get('reason', '?')}`\nPnL: `{_fmt_usdc(row.get('pnl_usdc_est'))}` / `{_fmt_pct(row.get('pnl_pct_est'))}`\ntx: `{tx or 'paper'}`"
    if event == "micro_ready_candidate":
        return f"🧪 PAPER winner: {token}\nPnL: `{_fmt_usdc(row.get('pnl_usdc_est'))}` / `{_fmt_pct(row.get('pnl_pct_est'))}`\nready for micro-review"
    if event == "bot_done":
        return f"🏁 OKX Router DONE\nsummary: `{row.get('summary', '')}`\nstate: `{row.get('state', '')}`"
    if event == "sol_balance_low":
        return (
            "⛔ OKX Router SOL guard\n"
            f"balance: `{fnum(row.get('sol_balance')):.6f} SOL`\n"
            f"required: `{fnum(row.get('required_sol')):.6f} SOL`\n"
            f"reason: `{row.get('reason', 'low SOL reserve')}`"
        )
    if event == "sol_topup_selected":
        return (
            "🟡 OKX Router SOL top-up selected\n"
            f"amount: `{_fmt_usdc(row.get('amount_usdc'))}`\n"
            f"SOL before: `{fnum(row.get('sol_before')):.6f}`\n"
            f"required: `{fnum(row.get('required_sol')):.6f}`"
        )
    if event == "sol_topup_complete":
        return (
            "🟢 OKX Router SOL top-up complete\n"
            f"tx: `{row.get('txHash', '')}`\n"
            f"SOL after: `{fnum(row.get('sol_after')):.6f}`"
        )
    if event == "sol_topup_failed":
        return (
            "⚠️ OKX Router SOL top-up failed\n"
            f"amount: `{_fmt_usdc(row.get('amount_usdc'))}`\n"
            f"reason: `{str(row.get('reason') or row.get('error') or 'see events.jsonl')[:500]}`"
        )
    if event == "sol_fee_spent":
        return (
            "⛽ OKX Router SOL spent\n"
            f"reason: `{row.get('reason', '?')}`\n"
            f"spent: `{fnum(row.get('sol_spent')):.6f} SOL`\n"
            f"total est: `{fnum(row.get('sol_burn_est')):.6f} SOL`\n"
            f"balance: `{fnum(row.get('sol_after')):.6f} SOL`"
        )

    # Error / degraded-operation events.
    reason = row.get("reason") or row.get("error") or row.get("stderr") or "see events.jsonl"
    return f"⚠️ OKX Router alert: `{event}`\n{token}\nreason: `{str(reason)[:500]}`"


def find_onchainos() -> str:
    for path in (
        os.environ.get("ONCHAINOS_BIN"),
        shutil_which("onchainos"),
        str(Path.home() / ".local/bin/onchainos"),
    ):
        if path and Path(path).exists():
            return path
    return "onchainos"


def shutil_which(name: str) -> str | None:
    # tiny inline shutil.which equivalent to keep imports explicit in logs
    import shutil

    return shutil.which(name)


@dataclass
class Position:
    id: str
    symbol: str
    address: str
    entry_usdc: float
    token_amount: float
    entry_time: str
    buy_tx: str = ""
    peak_pnl_pct: float = 0.0
    last_pnl_pct: float = 0.0
    last_value_usdc: float = 0.0
    status: str = "open"


class Bot:
    def __init__(self, args: argparse.Namespace) -> None:
        live_requested = bool(args.live or os.environ.get("OKX_ROUTER_LIVE") == "1")
        validate_runtime_args(args, live_requested=live_requested)
        self.args = args
        self.live = live_requested
        self.session_dir = safe_session_dir(args.session_name)
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.events_path = self.session_dir / "events.jsonl"
        self.state_path = self.session_dir / "state.json"
        self.summary_path = self.session_dir / "summary.md"
        notify_file = getattr(args, "notify_file", None)
        if notify_file:
            notify_path = Path(str(notify_file)).expanduser()
            self.notifications_path = notify_path if notify_path.is_absolute() else self.session_dir / notify_path
        else:
            self.notifications_path = self.session_dir / "notifications.jsonl"
        self.notify_command = str(getattr(args, "notify_command", "") or os.environ.get("OKX_ROUTER_NOTIFY_COMMAND", ""))
        self.notify_timeout = int(getattr(args, "notify_timeout", 10) or 10)
        self.positions: list[Position] = []
        self.closed: list[dict[str, Any]] = []
        self.buy_blocklist: set[str] = set()
        self.trade_attempts = 0
        self.realized_pnl_est = 0.0
        self.sol_burn_est = 0.0
        self.last_sol_balance = 0.0
        self.start_usdc = 0.0
        self.entry_observations: dict[str, list[dict[str, Any]]] = {}
        self.stop_requested = False
        self.load_state()

    def log(self, event: str, **data: Any) -> None:
        row = {"ts": iso_now(), "event": event, **data}
        with self.events_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        compact = {k: v for k, v in row.items() if k not in {"raw", "stdout", "stderr"}}
        # The bot may be launched from a terminal/session whose stdout is later
        # closed. Logging to events.jsonl is authoritative; stdout is best-effort.
        # Never let BrokenPipe kill live monitoring/stop-loss logic.
        try:
            print(json.dumps(compact, ensure_ascii=False, default=str), flush=True)
        except BrokenPipeError:
            pass
        self.emit_notification(row)

    def emit_notification(self, row: dict[str, Any]) -> None:
        message = format_notification(row)
        if not message:
            return
        notice = {
            "ts": row.get("ts") or iso_now(),
            "event": row.get("event"),
            "level": "error" if row.get("event") in ERROR_NOTIFY_EVENTS else "info",
            "message": message,
        }
        try:
            self.notifications_path.parent.mkdir(parents=True, exist_ok=True)
            with self.notifications_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(notice, ensure_ascii=False, default=str) + "\n")
        except Exception as exc:
            try:
                print(json.dumps({"event": "notification_write_failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr, flush=True)
            except BrokenPipeError:
                pass
        if not self.notify_command:
            return
        try:
            subprocess.run(
                shlex.split(self.notify_command),
                input=message + "\n",
                text=True,
                capture_output=True,
                timeout=max(1, self.notify_timeout),
                check=False,
            )
        except Exception as exc:
            try:
                print(json.dumps({"event": "notification_command_failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr, flush=True)
            except BrokenPipeError:
                pass

    def save_state(self) -> None:
        state = {
            "updated_at": iso_now(),
            "mode": "LIVE" if self.live else "PAPER",
            "limits": self.limits_dict(),
            "positions": [asdict(p) for p in self.positions],
            "closed": self.closed[-50:],
            "trade_attempts": self.trade_attempts,
            "realized_pnl_est": self.realized_pnl_est,
            "sol_burn_est": self.sol_burn_est,
            "last_sol_balance": self.last_sol_balance,
            "start_usdc": self.start_usdc,
            "entry_observations": self.entry_observations,
        }
        self.state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        self.write_summary(state)

    def load_state(self) -> None:
        if not self.state_path.exists():
            return
        try:
            obj = json.loads(self.state_path.read_text(encoding="utf-8"))
            self.positions = [Position(**p) for p in obj.get("positions", []) if p.get("status") == "open"]
            self.closed = obj.get("closed", [])
            self.trade_attempts = int(obj.get("trade_attempts", 0))
            self.realized_pnl_est = fnum(obj.get("realized_pnl_est"))
            self.sol_burn_est = fnum(obj.get("sol_burn_est"))
            self.last_sol_balance = fnum(obj.get("last_sol_balance"))
            self.start_usdc = fnum(obj.get("start_usdc"))
            raw_observations = obj.get("entry_observations") or {}
            if isinstance(raw_observations, dict):
                self.entry_observations = {
                    str(addr): [row for row in rows if isinstance(row, dict)]
                    for addr, rows in raw_observations.items()
                    if isinstance(rows, list)
                }
        except Exception as exc:
            self.log("state_load_failed", error=str(exc))

    def write_summary(self, state: dict[str, Any]) -> None:
        lines = []
        lines.append("# OKX Opportunity Router — Overnight Bot")
        lines.append("")
        lines.append(f"Updated: {state['updated_at']}")
        lines.append(f"Mode: **{state['mode']}**")
        lines.append(f"Estimated SOL spent: `{fnum(state.get('sol_burn_est')):.6f}`")
        lines.append(f"Last SOL balance: `{fnum(state.get('last_sol_balance')):.6f}`")
        lines.append("")
        lines.append("## Limits")
        for k, v in state["limits"].items():
            lines.append(f"- {k}: `{v}`")
        lines.append("")
        lines.append("## Open positions")
        if not self.positions:
            lines.append("- none")
        for p in self.positions:
            lines.append(
                f"- {p.symbol} `{short(p.address)}`: entry {p.entry_usdc:.4f} USDC, "
                f"amount {p.token_amount:.8g}, last value {p.last_value_usdc:.4f} USDC, "
                f"last PnL {p.last_pnl_pct:.2f}%, peak {p.peak_pnl_pct:.2f}%"
            )
        lines.append("")
        lines.append("## Closed positions")
        if not self.closed:
            lines.append("- none")
        for c in self.closed[-20:]:
            lines.append(
                f"- {c.get('symbol')} `{short(c.get('address',''))}`: "
                f"entry {fnum(c.get('entry_usdc')):.4f}, exit est {fnum(c.get('exit_usdc_est')):.4f}, "
                f"PnL est {fnum(c.get('pnl_usdc_est')):.4f} USDC, reason {c.get('reason')}"
            )
        self.summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def limits_dict(self) -> dict[str, Any]:
        return {
            "profile": self.args.profile,
            "chain": self.args.chain,
            "max_usdc_per_trade": self.args.amount,
            "max_total_exposure_usdc": self.args.max_exposure,
            "max_open_positions": self.args.max_positions,
            "max_trade_attempts": self.args.max_trade_attempts,
            "min_usdc_reserve": self.args.min_usdc_reserve,
            "min_sol_reserve": self.args.min_sol_reserve,
            "sol_entry_buffer": self.args.sol_entry_buffer,
            "auto_sol_topup": self.args.auto_sol_topup,
            "sol_topup_usdc": self.args.sol_topup_usdc,
            "min_score": self.args.min_score,
            "max_buy_price_impact_pct": self.args.max_buy_price_impact,
            "max_roundtrip_loss_pct": self.args.max_roundtrip_loss_pct,
            "max_auto_slippage_pct": self.args.max_auto_slippage,
            "take_profit_pct": self.args.take_profit_pct,
            "stop_loss_pct": self.args.stop_loss_pct,
            "hard_stop_pct": self.args.hard_stop_pct,
            "soft_stop_confirm_delay_sec": self.args.soft_stop_confirm_delay_sec,
            "trail_after_pct": self.args.trail_after_pct,
            "trail_drop_pct": self.args.trail_drop_pct,
            "max_hold_minutes": self.args.max_hold_minutes,
            "min_observations": self.args.min_observations,
            "observation_window_minutes": self.args.observation_window_minutes,
            "max_impact_drift_pct": self.args.max_impact_drift_pct,
            "max_roundtrip_drift_pct": self.args.max_roundtrip_drift_pct,
            "close_at_end": self.args.close_at_end,
            "notification_file": str(self.notifications_path),
            "notification_command": "configured" if self.notify_command else "off",
            "force_flag": "never",
        }

    def run_cmd(self, cmd: list[str], timeout: int = 120) -> tuple[int, dict[str, Any], str, str]:
        env = os.environ.copy()
        env["PATH"] = str(Path.home() / ".local/bin") + os.pathsep + env.get("PATH", "")
        try:
            p = subprocess.run(cmd, text=True, capture_output=True, timeout=timeout, env=env)
            raw = p.stdout.strip() or p.stderr.strip()
            obj: dict[str, Any] = {}
            if raw:
                try:
                    parsed = json.loads(raw)
                    obj = parsed if isinstance(parsed, dict) else {"data": parsed}
                except Exception:
                    obj = {"ok": False, "error": raw[:1000]}
            return p.returncode, obj, p.stdout, p.stderr
        except subprocess.TimeoutExpired as exc:
            return 124, {"ok": False, "error": f"timeout after {timeout}s"}, exc.stdout or "", exc.stderr or ""

    def token_assets_checked(self, token_address: str | None = None) -> tuple[bool, list[dict[str, Any]]]:
        cmd = ["onchainos", "wallet", "balance", "--chain", self.args.chain]
        if token_address:
            cmd.extend(["--token-address", token_address])
        code, obj, stdout, stderr = self.run_cmd(cmd, timeout=120)
        if code != 0 or obj.get("ok", True) is False:
            self.log("wallet_balance_failed", token=token_address or "all", code=code, error=obj.get("error"), stderr=stderr[-500:])
            return False, []
        assets: list[dict[str, Any]] = []
        for detail in obj.get("data", {}).get("details", []):
            assets.extend(detail.get("tokenAssets", []) or [])
        return True, assets

    def token_assets(self, token_address: str | None = None) -> list[dict[str, Any]]:
        _ok, assets = self.token_assets_checked(token_address)
        return assets

    def usdc_balance(self) -> float:
        for a in self.token_assets(USDC_SOL):
            if (a.get("symbol") or "").lower() == "usdc" or a.get("tokenAddress") == USDC_SOL:
                return fnum(a.get("balance"))
        return 0.0

    def native_sol_balance(self) -> float:
        """Return native SOL balance from wallet assets, best-effort.

        OKX/onchainos wallet output represents native SOL like a token asset in
        some versions (symbol=SOL, often without tokenAddress). If the native
        row is absent, return 0 so live preflight fails safe instead of burning
        a doomed transaction on rent/service-charge errors.
        """
        for a in self.token_assets():
            symbol = str(a.get("symbol") or a.get("tokenSymbol") or "").lower()
            token_address = str(a.get("tokenAddress") or a.get("address") or "")
            name = str(a.get("name") or a.get("tokenName") or "").lower()
            if symbol == "sol" or name == "solana" or (not token_address and symbol in {"sol", "native"}):
                return fnum(a.get("balance"))
        return 0.0

    def required_sol_for_entry(self) -> float:
        return fnum(self.args.min_sol_reserve) + fnum(self.args.sol_entry_buffer)

    def maybe_top_up_sol(self, *, sol_balance: float, required_sol: float) -> tuple[bool, str, float]:
        """Best-effort live SOL refill from USDC before candidate scanning.

        This is intentionally bounded: it never uses --force, spends at most
        --sol-topup-usdc, and refuses to dip below the configured USDC reserve
        plus the next intended entry amount.
        """
        if not self.live:
            return True, "paper mode does not need SOL top-up", sol_balance
        if not self.args.auto_sol_topup:
            return False, "auto SOL top-up disabled", sol_balance

        topup_usdc = fnum(self.args.sol_topup_usdc)
        usdc_balance = self.usdc_balance()
        required_usdc = fnum(self.args.amount) + fnum(self.args.min_usdc_reserve) + topup_usdc
        if usdc_balance < required_usdc:
            reason = f"USDC balance {usdc_balance:.4f} below amount+reserve+SOL top-up {required_usdc:.4f}"
            self.log(
                "sol_topup_failed",
                reason=reason,
                amount_usdc=topup_usdc,
                usdc_balance=usdc_balance,
                required_usdc=required_usdc,
                sol_balance=sol_balance,
                required_sol=required_sol,
            )
            return False, reason, sol_balance

        self.log(
            "sol_topup_selected",
            reason="low native SOL before live buy scan",
            amount_usdc=topup_usdc,
            usdc_balance=usdc_balance,
            sol_before=sol_balance,
            required_sol=required_sol,
        )
        success, result = self.execute_swap("usdc", "sol", topup_usdc, reason="sol_topup")
        if not success:
            reason = str(result.get("obj", {}).get("error") if isinstance(result.get("obj"), dict) else result.get("stderr") or result.get("stdout") or "top-up swap failed")
            self.log(
                "sol_topup_failed",
                reason=reason[:500],
                amount_usdc=topup_usdc,
                sol_balance=sol_balance,
                required_sol=required_sol,
            )
            return False, reason, sol_balance

        sol_after = sol_balance
        for attempt in range(3):
            if attempt:
                time.sleep(4)
            sol_after = self.native_sol_balance()
            self.last_sol_balance = sol_after
            if sol_after >= required_sol:
                break
        tx = str(result.get("txHash") or "")
        self.log(
            "sol_topup_complete",
            amount_usdc=topup_usdc,
            txHash=tx,
            sol_before=sol_balance,
            sol_after=sol_after,
            required_sol=required_sol,
        )
        if sol_after < required_sol:
            return False, f"SOL top-up broadcast but balance {sol_after:.6f} still below {required_sol:.6f}", sol_after
        return True, "SOL top-up complete", sol_after

    def token_balance_checked(self, address: str) -> tuple[bool, float, str]:
        ok, assets = self.token_assets_checked(address)
        if not ok:
            return False, 0.0, ""
        if not assets:
            return True, 0.0, ""
        a = assets[0]
        return True, fnum(a.get("balance")), str(a.get("symbol") or "")

    def token_balance(self, address: str) -> tuple[float, str]:
        _ok, balance, symbol = self.token_balance_checked(address)
        return balance, symbol

    def quote(self, from_token: str, to_token: str, amount: float | str) -> dict[str, Any]:
        cmd = [
            "onchainos",
            "swap",
            "quote",
            "--from",
            str(from_token),
            "--to",
            str(to_token),
            "--readable-amount",
            str(amount),
            "--chain",
            self.args.chain,
        ]
        code, obj, stdout, stderr = self.run_cmd(cmd, timeout=120)
        if code != 0 or obj.get("ok", True) is False:
            return {"ok": False, "code": code, "error": obj.get("error") or stderr[-1000:] or stdout[-1000:]}
        data = (obj.get("data") or [{}])[0]
        to_token_obj = data.get("toToken", {}) or {}
        from_token_obj = data.get("fromToken", {}) or {}
        try:
            to_raw = finite_float(data.get("toTokenAmount"), "quote.toTokenAmount")
            to_dec = finite_int(to_token_obj.get("decimal", 0), "quote.toToken.decimal")
            from_raw = finite_float(data.get("fromTokenAmount"), "quote.fromTokenAmount")
            from_dec = finite_int(from_token_obj.get("decimal", 0), "quote.fromToken.decimal")
            impact_pct = finite_float(data.get("priceImpactPercent"), "quote.priceImpactPercent")
            to_tax = finite_float(to_token_obj.get("taxRate", 0), "quote.toToken.taxRate")
            from_tax = finite_float(from_token_obj.get("taxRate", 0), "quote.fromToken.taxRate")
        except ValueError as exc:
            return {"ok": False, "code": code, "error": str(exc), "raw": obj}
        if to_dec < 0 or from_dec < 0:
            return {"ok": False, "code": code, "error": "quote token decimals must be non-negative", "raw": obj}
        to_amount = to_raw / (10 ** to_dec)
        from_amount = from_raw / (10 ** from_dec)
        if to_amount <= 0 or from_amount <= 0:
            return {"ok": False, "code": code, "error": "quote amounts must be positive", "raw": obj}
        route = []
        for hop in data.get("dexRouterList", []) or []:
            name = ((hop or {}).get("dexProtocol") or {}).get("dexName")
            if name:
                route.append(name)
        return {
            "ok": True,
            "code": code,
            "from_amount": from_amount,
            "to_amount": to_amount,
            "price_impact_pct": impact_pct,
            "to_symbol": to_token_obj.get("tokenSymbol"),
            "from_symbol": from_token_obj.get("tokenSymbol"),
            "to_honeypot": truthy_flag(to_token_obj.get("isHoneyPot")),
            "from_honeypot": truthy_flag(from_token_obj.get("isHoneyPot")),
            "to_tax": to_tax,
            "from_tax": from_tax,
            "route": " -> ".join(route),
            "raw": obj,
        }

    def security_low(self, address: str) -> tuple[bool, str, dict[str, Any]]:
        token_prefix = "501"  # Solana; validate_runtime_args blocks non-Solana bot runs.
        cmd = ["onchainos", "security", "token-scan", "--tokens", f"{token_prefix}:{address}"]
        code, obj, stdout, stderr = self.run_cmd(cmd, timeout=120)
        if code != 0 or obj.get("ok", True) is False:
            return False, "SCAN_FAILED", {"error": obj.get("error") or stderr[-1000:]}
        row = (obj.get("data") or [{}])[0]
        risk = str(row.get("riskLevel") or "UNKNOWN").upper()
        blocked_flags = {"ishoneypot", "isfakeliquidity", "isliquidityremoval"}
        bad_flags = [
            k
            for k, v in row.items()
            if normalize_flag_name(str(k)) in blocked_flags and truthy_flag(v)
        ]
        ok = risk == "LOW" and not bad_flags
        return ok, risk, row

    def scan(self) -> list[Any]:
        argv = [
            "scan",
            "--chain",
            self.args.chain,
            "--from-token",
            "usdc",
            "--amount",
            str(self.args.amount),
            "--limit",
            str(self.args.limit),
            "--quote-top",
            str(self.args.quote_top),
            "--security-scan",
            "--include-memepump",
            "--include-leaderboard",
            "--leaderboard-wallet-rows",
            str(self.args.leaderboard_wallet_rows),
            "--leaderboard-tokens-per-wallet",
            str(self.args.leaderboard_tokens_per_wallet),
        ]
        ns = router.build_parser().parse_args(argv)
        candidates, logs = router.run_scan(ns)
        self.log("scan_done", count=len(candidates), sources=logs[-8:])
        for c in candidates[:5]:
            self.log(
                "scan_candidate",
                symbol=c.symbol,
                address=c.address,
                decision=c.decision,
                score=c.score,
                risk=c.metrics.get("security_risk"),
                market_risk=c.metrics.get("market_risk"),
                age_minutes=c.metrics.get("pair_age_minutes"),
                m5=c.metrics.get("price_change_m5"),
                impact=c.metrics.get("price_impact"),
                risks=c.risks[:5],
                quote_status=c.metrics.get("quote_status"),
            )
        return candidates

    def candidate_ok(self, c: Any) -> tuple[bool, str]:
        if c.decision != "CANDIDATE":
            return False, f"decision {c.decision}"
        try:
            score = finite_float(getattr(c, "score", 0), "candidate.score")
        except ValueError:
            return False, "non-finite score"
        if score < self.args.min_score:
            return False, f"score {score:.1f} below min {self.args.min_score:.1f}"
        if c.risks:
            soft_risks = ("leader win rate only",)
            hard_risks = [str(r) for r in c.risks if not str(r).lower().startswith(soft_risks)]
            if hard_risks:
                return False, "has risks: " + "; ".join(hard_risks[:3])
        sym = (c.symbol or "").lower()
        name = (c.name or "").lower()
        if sym in STABLES or name in STABLES or sym in NATIVES or name in NATIVES:
            return False, "stable/native excluded"
        if c.metrics.get("quote_status") != "ok":
            return False, "no quote"
        if str(c.metrics.get("security_risk", "")).upper() != "LOW":
            return False, f"security {c.metrics.get('security_risk')}"
        market_risk = str(c.metrics.get("market_risk", "LOW")).upper()
        if market_risk in {"HIGH", "EXTREME"}:
            return False, f"market risk {market_risk}"
        try:
            impact = abs(finite_float(c.metrics.get("price_impact"), "candidate.price_impact"))
        except ValueError:
            return False, "non-finite impact"
        if impact > self.args.max_buy_price_impact:
            return False, f"impact {impact:.2f}%"
        if any(p.address == c.address and p.status == "open" for p in self.positions):
            return False, "already open"
        if c.address in self.buy_blocklist:
            return False, "buy failed earlier this session"
        if any(cl.get("address") == c.address for cl in self.closed[-20:]):
            return False, "already traded this session"
        return True, "ok"

    def prune_observations(self, address: str) -> list[dict[str, Any]]:
        window_seconds = max(60.0, float(self.args.observation_window_minutes) * 60.0)
        cutoff = utc_now().timestamp() - window_seconds
        rows = [
            row
            for row in self.entry_observations.get(address, [])
            if fnum(row.get("ts_epoch"), 0.0) >= cutoff
        ]
        self.entry_observations[address] = rows[-20:]
        return self.entry_observations[address]

    def record_entry_observation(
        self,
        c: Any,
        *,
        impact: float,
        roundtrip_pnl_pct: float,
        exit_value_usdc: float,
        buy_route: str,
        exit_route: str,
    ) -> tuple[bool, str, dict[str, Any]]:
        rows = self.prune_observations(c.address)
        rows.append(
            {
                "ts": iso_now(),
                "ts_epoch": utc_now().timestamp(),
                "symbol": c.symbol,
                "score": fnum(getattr(c, "score", 0.0)),
                "impact": impact,
                "roundtrip_pnl_pct": roundtrip_pnl_pct,
                "exit_value_usdc": exit_value_usdc,
                "buy_route": buy_route,
                "exit_route": exit_route,
            }
        )
        self.entry_observations[c.address] = rows[-20:]
        ready, reason, metrics = evaluate_entry_observations(
            self.entry_observations[c.address],
            min_observations=self.args.min_observations,
            max_impact_drift_pct=self.args.max_impact_drift_pct,
            max_roundtrip_drift_pct=self.args.max_roundtrip_drift_pct,
        )
        self.log(
            "candidate_observed",
            symbol=c.symbol,
            address=c.address,
            observations=len(self.entry_observations[c.address]),
            ready=ready,
            stability_reason=reason,
            **metrics,
        )
        return ready, reason, metrics

    def open_exposure(self) -> float:
        return sum(p.entry_usdc for p in self.positions if p.status == "open")

    def can_buy(self) -> tuple[bool, str]:
        if len([p for p in self.positions if p.status == "open"]) >= self.args.max_positions:
            return False, "max open positions reached"
        if self.open_exposure() + self.args.amount > self.args.max_exposure:
            return False, "max exposure reached"
        if self.trade_attempts >= self.args.max_trade_attempts:
            return False, "max trade attempts reached"
        bal = self.usdc_balance()
        if self.live and bal < self.args.amount + self.args.min_usdc_reserve:
            return False, f"USDC balance {bal:.4f} below amount+reserve"
        if self.live:
            sol_balance = self.native_sol_balance()
            self.last_sol_balance = sol_balance
            required_sol = self.required_sol_for_entry()
            if sol_balance < required_sol:
                topup_ok, topup_reason, sol_balance = self.maybe_top_up_sol(sol_balance=sol_balance, required_sol=required_sol)
                if not topup_ok:
                    self.log(
                        "sol_balance_low",
                        reason=topup_reason,
                        sol_balance=sol_balance,
                        required_sol=required_sol,
                        min_sol_reserve=self.args.min_sol_reserve,
                        sol_entry_buffer=self.args.sol_entry_buffer,
                        auto_sol_topup=self.args.auto_sol_topup,
                        sol_topup_usdc=self.args.sol_topup_usdc,
                    )
                    return False, f"SOL balance {sol_balance:.6f} below reserve+entry buffer {required_sol:.6f}: {topup_reason}"
        return True, "ok"

    def execute_swap(self, from_token: str, to_token: str, amount: float, reason: str) -> tuple[bool, dict[str, Any]]:
        cmd = [
            "onchainos",
            "swap",
            "execute",
            "--from",
            str(from_token),
            "--to",
            str(to_token),
            "--readable-amount",
            str(amount),
            "--chain",
            self.args.chain,
            "--wallet",
            self.args.wallet,
            "--gas-level",
            "fast",
            "--max-auto-slippage",
            str(self.args.max_auto_slippage),
        ]
        # Never add --force here.
        if not self.live:
            self.log("paper_execute", reason=reason, cmd=" ".join(cmd))
            return True, {"paper": True, "cmd": cmd}
        self.log("live_execute_start", reason=reason, from_token=from_token, to_token=to_token, amount=amount, cmd=" ".join(cmd))
        sol_before = self.native_sol_balance()
        code, obj, stdout, stderr = self.run_cmd(cmd, timeout=240)
        tx = self.find_tx_hash(obj) or self.find_tx_hash_text(stdout + "\n" + stderr)
        ok = code == 0 and obj.get("ok", True) is not False and not obj.get("confirming")
        if not ok:
            self.log("live_execute_failed", reason=reason, code=code, error=obj.get("error"), confirming=obj.get("confirming"), stdout=stdout[-2000:], stderr=stderr[-2000:])
            return False, {"code": code, "obj": obj, "stdout": stdout, "stderr": stderr}
        self.log("live_execute_broadcast", reason=reason, txHash=tx, stdout=stdout[-2000:])
        sol_after = self.native_sol_balance()
        self.last_sol_balance = sol_after
        sol_spent = sol_before - sol_after
        if sol_before > 0 and sol_spent > 0:
            self.sol_burn_est += sol_spent
            self.log(
                "sol_fee_spent",
                reason=reason,
                txHash=tx,
                sol_before=sol_before,
                sol_after=sol_after,
                sol_spent=sol_spent,
                sol_burn_est=self.sol_burn_est,
            )
        return True, {"code": code, "obj": obj, "txHash": tx, "stdout": stdout}

    def find_tx_hash(self, obj: Any) -> str:
        if isinstance(obj, dict):
            for key in ("swapTxHash", "txHash", "transactionHash", "hash"):
                val = obj.get(key)
                if isinstance(val, str) and len(val) > 20:
                    return val
            for val in obj.values():
                found = self.find_tx_hash(val)
                if found:
                    return found
        elif isinstance(obj, list):
            for val in obj:
                found = self.find_tx_hash(val)
                if found:
                    return found
        return ""

    def find_tx_hash_text(self, text: str) -> str:
        import re

        m = re.search(r"[1-9A-HJ-NP-Za-km-z]{43,88}", text or "")
        return m.group(0) if m else ""

    def maybe_buy(self) -> None:
        ok, why = self.can_buy()
        if not ok:
            self.log("buy_skip", reason=why)
            return
        candidates = self.scan()
        for c in candidates:
            ok, why = self.candidate_ok(c)
            if not ok:
                self.log("candidate_skip", symbol=c.symbol, address=c.address, reason=why)
                continue

            # Fresh gates immediately before live/paper buy.
            sec_ok, risk, sec = self.security_low(c.address)
            q = self.quote("usdc", c.address, self.args.amount)
            impact = abs(fnum(q.get("price_impact_pct"))) if q.get("ok") else 999.0
            if not sec_ok or risk != "LOW":
                self.log("buy_gate_block", symbol=c.symbol, address=c.address, reason="security", risk=risk, security=sec)
                continue
            if not q.get("ok"):
                self.log("buy_gate_block", symbol=c.symbol, address=c.address, reason="fresh_quote_failed", quote=q)
                continue
            if q.get("to_honeypot") or q.get("to_tax", 0) > 0:
                self.log("buy_gate_block", symbol=c.symbol, address=c.address, reason="honeypot_or_tax", quote=q)
                continue
            if impact > self.args.max_buy_price_impact:
                self.log("buy_gate_block", symbol=c.symbol, address=c.address, reason="fresh_impact", impact=impact, quote=q)
                continue

            token_amount = fnum(q.get("to_amount"))
            if token_amount <= 0:
                self.log("buy_gate_block", symbol=c.symbol, address=c.address, reason="zero_token_amount", quote=q)
                continue
            exit_q = self.quote(c.address, "usdc", token_amount)
            if not exit_q.get("ok"):
                self.log("buy_gate_block", symbol=c.symbol, address=c.address, reason="roundtrip_exit_quote_failed", quote=exit_q)
                continue
            exit_value = fnum(exit_q.get("to_amount"))
            roundtrip_pnl_pct = ((exit_value / self.args.amount) - 1.0) * 100.0 if self.args.amount else -999.0
            if roundtrip_pnl_pct < self.args.max_roundtrip_loss_pct:
                self.log(
                    "buy_gate_block",
                    symbol=c.symbol,
                    address=c.address,
                    reason="roundtrip_loss",
                    roundtrip_pnl_pct=roundtrip_pnl_pct,
                    exit_value_usdc=exit_value,
                    threshold_pct=self.args.max_roundtrip_loss_pct,
                    buy_quote=q,
                    exit_quote=exit_q,
                )
                continue

            ready, stability_reason, stability = self.record_entry_observation(
                c,
                impact=impact,
                roundtrip_pnl_pct=roundtrip_pnl_pct,
                exit_value_usdc=exit_value,
                buy_route=str(q.get("route") or ""),
                exit_route=str(exit_q.get("route") or ""),
            )
            if not ready:
                self.log(
                    "buy_gate_block",
                    symbol=c.symbol,
                    address=c.address,
                    reason="observation_stability",
                    stability_reason=stability_reason,
                    observations=stability.get("observation_count"),
                    **stability,
                )
                self.save_state()
                continue

            self.log(
                "candidate_qualified",
                symbol=c.symbol,
                address=c.address,
                stage="QUALIFY",
                observations=stability.get("observation_count"),
                stability_reason=stability_reason,
                **stability,
            )

            self.trade_attempts += 1
            self.log(
                "buy_selected",
                symbol=c.symbol,
                address=c.address,
                amount_usdc=self.args.amount,
                impact=impact,
                roundtrip_pnl_pct=roundtrip_pnl_pct,
                roundtrip_exit_value_usdc=exit_value,
                route=q.get("route"),
                exit_route=exit_q.get("route"),
            )
            pre_buy_balance = 0.0
            if self.live:
                pre_buy_balance, _pre_buy_sym = self.token_balance(c.address)

            success, result = self.execute_swap("usdc", c.address, self.args.amount, reason="buy")
            if not success:
                self.buy_blocklist.add(c.address)
                self.log("buy_failed_skip_token", symbol=c.symbol, address=c.address, attempts=self.trade_attempts)
                self.save_state()
                if self.trade_attempts >= self.args.max_trade_attempts:
                    return
                continue

            token_amount = fnum(q.get("to_amount"))
            if self.live:
                # Wallet state is authoritative. In practice OKX execute JSON can
                # expose `toAmount` as a raw base-unit integer, while wallet
                # balance is readable. Prefer the live wallet delta whenever it
                # appears; only fall back to execute output when the wallet delta
                # is still unavailable (for example indexer lag with a known
                # pre-existing balance).
                actual_amount = executed_to_amount(result)
                post_buy_balance = pre_buy_balance
                wallet_symbol = ""
                for _ in range(5):
                    time.sleep(12)
                    bal, sym = self.token_balance(c.address)
                    post_buy_balance = bal
                    wallet_symbol = sym
                    delta = max(0.0, bal - pre_buy_balance)
                    if delta > 0 or actual_amount > 0:
                        break
                delta_amount = max(0.0, post_buy_balance - pre_buy_balance)
                amount_source = "quote"
                if delta_amount > 0:
                    token_amount = delta_amount
                    amount_source = "wallet_delta"
                elif actual_amount > 0:
                    token_amount = actual_amount
                    amount_source = "execute_output"
                self.log(
                    "position_amount_accounted",
                    symbol=c.symbol,
                    address=c.address,
                    quote_token_amount=fnum(q.get("to_amount")),
                    execute_to_amount=actual_amount,
                    pre_buy_balance=pre_buy_balance,
                    post_buy_balance=post_buy_balance,
                    wallet_delta=delta_amount,
                    wallet_symbol=wallet_symbol,
                    recorded_token_amount=token_amount,
                    amount_source=amount_source,
                )
            pos = Position(
                id=f"{int(time.time())}-{c.symbol}",
                symbol=c.symbol or q.get("to_symbol") or "TOKEN",
                address=c.address,
                entry_usdc=float(self.args.amount),
                token_amount=token_amount,
                entry_time=iso_now(),
                buy_tx=str(result.get("txHash") or ""),
                peak_pnl_pct=0.0,
                last_pnl_pct=0.0,
                last_value_usdc=float(self.args.amount),
            )
            self.positions.append(pos)
            self.log("position_opened", **asdict(pos), mode="LIVE" if self.live else "PAPER")
            self.save_state()
            return
        self.log("no_buy_candidate")

    def age_minutes(self, p: Position) -> float:
        try:
            t = datetime.fromisoformat(p.entry_time)
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
            return (utc_now() - t).total_seconds() / 60.0
        except Exception:
            return 0.0

    def close_zero_balance_position(self, p: Position, symbol: str = "") -> None:
        p.token_amount = 0.0
        p.last_value_usdc = 0.0
        p.last_pnl_pct = -100.0 if p.entry_usdc else 0.0
        closed = {
            **asdict(p),
            "status": "closed",
            "closed_at": iso_now(),
            "reason": "live_zero_balance",
            "exit_usdc_est": 0.0,
            "pnl_usdc_est": -p.entry_usdc,
            "pnl_pct_est": p.last_pnl_pct,
            "sell_tx": "",
            "wallet_symbol": symbol,
        }
        self.realized_pnl_est -= p.entry_usdc
        self.closed.append(closed)
        self.log(
            "position_reconciled_zero_balance",
            symbol=p.symbol,
            address=p.address,
            wallet_symbol=symbol,
            entry_usdc=p.entry_usdc,
            buy_tx=p.buy_tx,
            reason="live wallet reports zero token balance; not attempting stale-amount sell",
        )
        self.log("position_closed", **closed)

    def monitor_positions(self, final_close: bool = False) -> None:
        still_open: list[Position] = []
        for p in self.positions:
            if p.status != "open":
                continue
            amount = p.token_amount
            live_balance = 0.0
            if self.live:
                ok, bal, sym = self.token_balance_checked(p.address)
                if not ok:
                    self.log("position_balance_unknown", symbol=p.symbol, address=p.address, reason="wallet_balance_check_failed")
                    still_open.append(p)
                    continue
                if bal <= 0:
                    self.close_zero_balance_position(p, sym)
                    continue
                live_balance = bal
                if p.token_amount <= 0:
                    amount = bal
                    p.token_amount = bal
                elif bal < p.token_amount:
                    # Wallet has less than the tracked entry amount (manual sell,
                    # partial fill, or indexer correction). Sell only what exists.
                    tracked_before = p.token_amount
                    amount = bal
                    p.token_amount = bal
                    self.log(
                        "position_amount_reduced_to_wallet_balance",
                        symbol=p.symbol,
                        address=p.address,
                        tracked_amount=tracked_before,
                        wallet_balance=bal,
                        wallet_symbol=sym,
                    )
                else:
                    # Do not overwrite with full wallet balance: the wallet may
                    # hold tokens from before this bot entry. Track/sell only the
                    # amount bought for this position.
                    amount = p.token_amount
                    if bal > p.token_amount * 1.001:
                        self.log(
                            "position_wallet_balance_exceeds_tracked_amount",
                            symbol=p.symbol,
                            address=p.address,
                            tracked_amount=p.token_amount,
                            wallet_balance=bal,
                            wallet_symbol=sym,
                        )
            if amount <= 0:
                self.log("position_balance_zero", symbol=p.symbol, address=p.address)
                still_open.append(p)
                continue
            q = self.quote(p.address, "usdc", amount)
            if not q.get("ok"):
                self.log("exit_quote_failed", symbol=p.symbol, address=p.address, amount=amount, quote=q)
                still_open.append(p)
                continue
            value = fnum(q.get("to_amount"))
            pnl_pct = ((value / p.entry_usdc) - 1.0) * 100.0 if p.entry_usdc else 0.0
            p.last_value_usdc = value
            p.last_pnl_pct = pnl_pct
            p.peak_pnl_pct = max(p.peak_pnl_pct, pnl_pct)
            age = self.age_minutes(p)
            self.log("position_mark", symbol=p.symbol, address=p.address, value_usdc=value, pnl_pct=pnl_pct, peak_pnl_pct=p.peak_pnl_pct, age_min=age, route=q.get("route"))

            reason = ""
            trailing_active = p.peak_pnl_pct >= self.args.trail_after_pct
            trailing_triggered = trailing_active and pnl_pct <= p.peak_pnl_pct - self.args.trail_drop_pct
            if final_close and self.args.close_at_end:
                if pnl_pct >= 0:
                    reason = "session_end_close_profit"
                else:
                    self.log(
                        "exit_deferred_loss",
                        symbol=p.symbol,
                        address=p.address,
                        reason="session_end_loss_not_closed",
                        value_usdc_est=value,
                        pnl_pct=pnl_pct,
                        age_min=age,
                    )
            elif pnl_pct <= self.args.stop_loss_pct:
                stop_kind = "hard_stop" if pnl_pct <= self.args.hard_stop_pct else "soft_stop"
                self.log(
                    f"{stop_kind}_pending",
                    symbol=p.symbol,
                    address=p.address,
                    amount=amount,
                    value_usdc_est=value,
                    pnl_pct=pnl_pct,
                    stop_loss_pct=self.args.stop_loss_pct,
                    hard_stop_pct=self.args.hard_stop_pct,
                    confirm_delay_sec=self.args.soft_stop_confirm_delay_sec,
                )
                delay = max(0.0, fnum(self.args.soft_stop_confirm_delay_sec))
                if delay:
                    time.sleep(delay)
                confirm_q = self.quote(p.address, "usdc", amount)
                if not confirm_q.get("ok"):
                    self.log(f"{stop_kind}_confirmation_quote_failed", symbol=p.symbol, address=p.address, amount=amount, quote=confirm_q)
                    still_open.append(p)
                    continue
                value = fnum(confirm_q.get("to_amount"))
                pnl_pct = ((value / p.entry_usdc) - 1.0) * 100.0 if p.entry_usdc else 0.0
                p.last_value_usdc = value
                p.last_pnl_pct = pnl_pct
                p.peak_pnl_pct = max(p.peak_pnl_pct, pnl_pct)
                self.log(
                    f"{stop_kind}_confirmed_quote",
                    symbol=p.symbol,
                    address=p.address,
                    value_usdc=value,
                    pnl_pct=pnl_pct,
                    peak_pnl_pct=p.peak_pnl_pct,
                    route=confirm_q.get("route"),
                )
                if pnl_pct <= self.args.hard_stop_pct:
                    reason = "hard_stop_confirmed"
                elif pnl_pct <= self.args.stop_loss_pct:
                    reason = "stop_loss_confirmed"
                else:
                    self.log(
                        f"{stop_kind}_recovered",
                        symbol=p.symbol,
                        address=p.address,
                        value_usdc_est=value,
                        pnl_pct=pnl_pct,
                    )
            elif trailing_triggered:
                reason = "trailing_stop"
            elif trailing_active:
                self.log(
                    "runner_hold",
                    symbol=p.symbol,
                    address=p.address,
                    value_usdc_est=value,
                    pnl_pct=pnl_pct,
                    peak_pnl_pct=p.peak_pnl_pct,
                    trail_after_pct=self.args.trail_after_pct,
                    trail_drop_pct=self.args.trail_drop_pct,
                    take_profit_pct=self.args.take_profit_pct,
                    reason="trailing_active_take_profit_suppressed",
                )
            elif pnl_pct >= self.args.take_profit_pct:
                reason = "take_profit"
            elif age >= self.args.max_hold_minutes:
                if pnl_pct >= 0:
                    reason = "time_stop_profit"
                else:
                    self.log(
                        "exit_deferred_loss",
                        symbol=p.symbol,
                        address=p.address,
                        reason="time_stop_loss_not_closed",
                        value_usdc_est=value,
                        pnl_pct=pnl_pct,
                        age_min=age,
                    )

            if not reason:
                still_open.append(p)
                continue

            self.log("exit_selected", symbol=p.symbol, address=p.address, reason=reason, amount=amount, value_usdc_est=value, pnl_pct=pnl_pct)
            pre_sell_balance = live_balance if self.live else amount
            success, result = self.execute_swap(p.address, "usdc", amount, reason=reason)
            if not success:
                still_open.append(p)
                continue
            if self.live:
                # OKX can return ok + tx hash before the wallet indexer reflects a real close,
                # and in practice one sell was reported ok while the token balance stayed.
                # Never remove a live position from tracking until the wallet balance is drained.
                drained = False
                remaining = amount
                wallet_symbol = ""
                expected_remaining = max(0.0, pre_sell_balance - amount)
                for _ in range(6):
                    time.sleep(10)
                    ok_bal, bal, sym = self.token_balance_checked(p.address)
                    if ok_bal:
                        remaining = bal
                        wallet_symbol = sym
                        if bal <= expected_remaining + max(1e-9, amount * 0.001):
                            drained = True
                            break
                if not drained:
                    p.token_amount = remaining
                    self.log(
                        "live_sell_unverified_keep_open",
                        symbol=p.symbol,
                        address=p.address,
                        reason=reason,
                        attempted_amount=amount,
                        remaining_balance=remaining,
                        wallet_symbol=wallet_symbol,
                        sell_tx=result.get("txHash") or "",
                        message="sell command returned ok but wallet still holds token; keeping position open",
                    )
                    still_open.append(p)
                    continue
            closed = {
                **asdict(p),
                "status": "closed",
                "closed_at": iso_now(),
                "reason": reason,
                "exit_usdc_est": value,
                "pnl_usdc_est": value - p.entry_usdc,
                "pnl_pct_est": pnl_pct,
                "sell_tx": result.get("txHash") or "",
            }
            self.realized_pnl_est += value - p.entry_usdc
            self.closed.append(closed)
            self.log("position_closed", **closed)
            if not self.live and fnum(closed.get("pnl_usdc_est")) > 0:
                self.log(
                    "micro_ready_candidate",
                    symbol=p.symbol,
                    address=p.address,
                    pnl_usdc_est=closed.get("pnl_usdc_est"),
                    pnl_pct_est=closed.get("pnl_pct_est"),
                    reason="profitable_paper_exit",
                )
        self.positions = still_open
        self.save_state()

    def run(self) -> None:
        self.log("bot_start", mode="LIVE" if self.live else "PAPER", session_dir=str(self.session_dir), limits=self.limits_dict())
        if self.live:
            self.log("risk_notice", text="Live mode authorized by user request; never uses --force; bounded by config limits.")
        self.start_usdc = self.start_usdc or self.usdc_balance()
        self.save_state()
        stop_at = parse_until(self.args.until, self.args.tz)
        if not stop_at:
            stop_at = utc_now() + timedelta(hours=self.args.hours)
        self.log("stop_at", stop_at=stop_at.isoformat(timespec="seconds"))

        while utc_now() < stop_at:
            try:
                self.monitor_positions(final_close=False)
                self.maybe_buy()
                self.save_state()
            except KeyboardInterrupt:
                self.log("keyboard_interrupt")
                break
            except Exception as exc:
                self.log("loop_error", error=str(exc), traceback=traceback.format_exc()[-3000:])
            sleep_s = max(30, int(self.args.interval_sec))
            remaining = (stop_at - utc_now()).total_seconds()
            if remaining <= 0:
                break
            time.sleep(min(sleep_s, remaining))

        self.log("session_stopping", close_at_end=self.args.close_at_end)
        try:
            self.monitor_positions(final_close=True)
        except Exception as exc:
            self.log("final_close_error", error=str(exc), traceback=traceback.format_exc()[-3000:])
        self.save_state()
        self.log("bot_done", summary=str(self.summary_path), state=str(self.state_path), events=str(self.events_path))


def parse_until(until: str, tz_name: str) -> datetime | None:
    if not until:
        return None
    tz = ZoneInfo(tz_name)
    now_local = datetime.now(tz)
    # Accept HH:MM local time. If already passed today, choose tomorrow.
    if len(until) <= 5 and ":" in until:
        hh, mm = [int(x) for x in until.split(":", 1)]
        target = now_local.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now_local:
            target += timedelta(days=1)
        return target.astimezone(timezone.utc)
    # Accept ISO datetime with or without tz.
    target = datetime.fromisoformat(until)
    if target.tzinfo is None:
        target = target.replace(tzinfo=tz)
    return target.astimezone(timezone.utc)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Guarded overnight bot for OKX Opportunity Router")
    p.add_argument(
        "--profile",
        choices=sorted(PROFILE_DEFAULTS),
        default="custom",
        help="prebuilt contest profile; explicit CLI flags override profile defaults",
    )
    p.add_argument("--live", action="store_true", help="enable live swap execute; otherwise paper mode")
    p.add_argument("--chain", default="solana")
    p.add_argument("--wallet", default=SOLANA_WALLET)
    p.add_argument("--amount", type=float, default=5.0)
    p.add_argument("--max-exposure", type=float, default=15.0)
    p.add_argument("--max-positions", type=int, default=2)
    p.add_argument("--max-trade-attempts", type=int, default=3)
    p.add_argument("--min-usdc-reserve", type=float, default=10.0)
    p.add_argument("--min-sol-reserve", type=float, default=DEFAULT_MIN_SOL_RESERVE, help="Keep at least this much native SOL after estimated tx/rent fees")
    p.add_argument("--sol-entry-buffer", type=float, default=DEFAULT_SOL_ENTRY_BUFFER, help="Extra SOL buffer required before each live buy attempt")
    p.add_argument("--auto-sol-topup", action=argparse.BooleanOptionalAction, default=True, help="Before live buys, auto-swap bounded USDC to SOL when native SOL is below reserve")
    p.add_argument("--sol-topup-usdc", type=float, default=DEFAULT_SOL_TOPUP_USDC, help="Max USDC to swap into native SOL during an automatic fee/rent top-up")
    p.add_argument("--min-score", type=float, default=65.0, help="Minimum candidate score before considering a buy")
    p.add_argument("--max-buy-price-impact", type=float, default=3.0)
    p.add_argument("--max-roundtrip-loss-pct", type=float, default=-2.5, help="Block entries whose immediate buy->sell quote would lose more than this percent")
    p.add_argument("--max-auto-slippage", type=float, default=3.0)
    p.add_argument("--take-profit-pct", type=float, default=12.0)
    p.add_argument("--stop-loss-pct", type=float, default=-8.0, help="Soft stop threshold; moderately bad quotes require confirmation before selling")
    p.add_argument("--hard-stop-pct", type=float, default=-12.0, help="Immediate exit threshold for catastrophic loss; must be deeper than stop-loss-pct")
    p.add_argument("--soft-stop-confirm-delay-sec", type=float, default=20.0, help="Seconds to wait before re-quoting a soft stop")
    p.add_argument("--trail-after-pct", type=float, default=12.0)
    p.add_argument("--trail-drop-pct", type=float, default=6.0)
    p.add_argument("--max-hold-minutes", type=float, default=120.0)
    p.add_argument("--min-observations", type=int, default=2, help="Require repeated fresh quote/roundtrip observations before buying")
    p.add_argument("--observation-window-minutes", type=float, default=8.0, help="Recent window for repeated entry observations")
    p.add_argument("--max-impact-drift-pct", type=float, default=2.0, help="Max drift across repeated buy price-impact observations")
    p.add_argument("--max-roundtrip-drift-pct", type=float, default=2.0, help="Max drift across repeated roundtrip PnL observations")
    p.add_argument("--close-at-end", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--interval-sec", type=int, default=600)
    p.add_argument("--hours", type=float, default=6.0)
    p.add_argument("--until", default="08:00", help="local HH:MM or ISO time; default 08:00 local")
    p.add_argument("--tz", default="Asia/Novosibirsk")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--quote-top", type=int, default=5)
    p.add_argument("--leaderboard-wallet-rows", type=int, default=5)
    p.add_argument("--leaderboard-tokens-per-wallet", type=int, default=1)
    p.add_argument("--notify-file", default="", help="JSONL operator notification sink; default runtime/<session>/notifications.jsonl")
    p.add_argument("--notify-command", default="", help="optional command that receives important notification text on stdin")
    p.add_argument("--notify-timeout", type=int, default=10, help="seconds before an optional notify command is abandoned")
    default_session = "overnight-" + datetime.now(ZoneInfo("Asia/Novosibirsk")).strftime("%Y%m%d-%H%M%S")
    p.add_argument("--session-name", default=default_session)
    return p


def explicit_cli_dests(argv: list[str], parser: argparse.ArgumentParser) -> set[str]:
    """Return argparse dest names explicitly provided on the command line."""
    option_to_dest: dict[str, str] = {}
    for action in parser._actions:
        for option in action.option_strings:
            option_to_dest[option] = action.dest

    explicit: set[str] = set()
    for token in argv:
        if not token.startswith("--"):
            continue
        option = token.split("=", 1)[0]
        dest = option_to_dest.get(option)
        if dest:
            explicit.add(dest)
    return explicit


def apply_profile_defaults(args: argparse.Namespace, explicit: set[str]) -> argparse.Namespace:
    profile = getattr(args, "profile", "custom")
    defaults = PROFILE_DEFAULTS.get(profile, {})
    for dest, value in defaults.items():
        if dest not in explicit:
            setattr(args, dest, value)
    return args


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = build_parser()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(raw_argv)
    explicit = explicit_cli_dests(raw_argv, parser)
    return apply_profile_defaults(args, explicit)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    bot = Bot(args)
    bot.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
