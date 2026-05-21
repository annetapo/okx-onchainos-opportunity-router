#!/usr/bin/env python3
"""Pretty Telegram notifier for OKX contest bot runtime.

Read-only. Prints only important trade events or a compact periodic heartbeat.
The Hermes cron job delivers stdout to Telegram.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
RUNTIME = Path(os.environ.get("OKX_ROUTER_RUNTIME_DIR", SKILL_ROOT / "runtime"))
STATE_FILE = Path(os.environ.get("OKX_NOTIFIER_STATE_FILE", DEFAULT_STATE_DIR / "okx_contest_notifier_state.json"))
HEARTBEAT_SECONDS = int(os.environ.get("OKX_NOTIFIER_HEARTBEAT_SECONDS", "900"))

IMPORTANT_EVENTS = {
    "bot_start",
    "session_stopping",
    "candidate_qualified",
    "paper_buy",
    "live_buy",
    "buy_executed",
    "position_opened",
    "exit_deferred_loss",
    "exit_executed",
    "position_closed",
    "sell_executed",
    "stop_loss",
    "take_profit",
    "trailing_stop",
    "bot_error",
    "error",
    "live_execute_failed",
    "buy_failed_skip_token",
    "bot_done",
    "final_summary",
}

STATUS_EVENTS = {
    "scan_candidate",
    "candidate_observed",
    "buy_gate_block",
    "candidate_skip",
    "no_buy_candidate",
    "scan_done",
}


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not path.exists():
        return out
    for line in path.read_text(errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            continue
    return out


def latest_session() -> Path | None:
    if not RUNTIME.exists():
        return None
    sessions = [p for p in RUNTIME.iterdir() if p.is_dir() and p.name.startswith("contest-live")]
    if not sessions:
        return None
    return max(sessions, key=lambda p: p.stat().st_mtime)


def bot_process_running(session: str) -> bool:
    try:
        r = subprocess.run(
            ["pgrep", "-af", "overnight_bot.py"],
            text=True,
            capture_output=True,
            timeout=5,
            check=False,
        )
        return session in r.stdout
    except Exception:
        return False


def short_session(name: str) -> str:
    return name.replace("contest-live-", "").replace("-until-end-", " · ")


def fmt_num(value: Any, digits: int = 2, signed: bool = True) -> str:
    try:
        sign = "+" if signed else ""
        return f"{float(value):{sign}.{digits}f}"
    except Exception:
        return str(value)


def tx_short(tx: Any) -> str:
    s = str(tx or "")
    if not s:
        return ""
    if len(s) <= 14:
        return s
    return f"{s[:6]}…{s[-6:]}"


def reason_en(reason: Any) -> str:
    mapping = {
        "stop_loss": "stop loss",
        "take_profit": "take profit",
        "trailing_stop": "trailing stop",
        "time_stop": "time stop",
        "observation_stability": "unstable quote",
        "fresh_impact": "impact above limit",
        "score": "score below limit",
        "CANDIDATE": "candidate, waiting for gates",
        "WATCH": "watch, no entry",
        "REJECT": "reject",
        "BLOCK": "block",
    }
    r = str(reason or "")
    if r.startswith("decision "):
        return mapping.get(r.split(" ", 1)[1], r.split(" ", 1)[1].lower())
    if r.startswith("has risks: "):
        return r.replace("has risks: ", "risk: ", 1)
    if r.startswith("score ") and " below min " in r:
        return r.replace(" below min ", " < min ")
    return mapping.get(r, r.replace("_", " "))


def event_time(e: dict[str, Any]) -> str:
    ts = str(e.get("ts") or "")
    if "T" in ts:
        return ts.split("T", 1)[1][:5] + " UTC"
    return ""


def fmt_event(e: dict[str, Any]) -> str:
    ev = e.get("event", "event")
    sym = e.get("symbol") or e.get("token_symbol") or e.get("name") or "?"
    t = event_time(e)
    prefix = f"🕒 {t}\n" if t else ""

    if ev in {"position_opened", "live_buy", "buy_executed"}:
        amount = e.get("entry_usdc") or e.get("amount_usdc") or e.get("from_amount") or "?"
        tx = tx_short(e.get("buy_tx") or e.get("tx") or e.get("txid"))
        lines = [f"{prefix}🟢 **BUY {sym}**", f"💵 `{amount}` USDC"]
        if tx:
            lines.append(f"🔗 `{tx}`")
        return "\n".join(lines)

    if ev in {"position_closed", "exit_executed", "sell_executed"}:
        pnl = e.get("pnl_usdc_est") or e.get("realized_pnl_usdc") or e.get("pnl")
        pnl_pct = e.get("pnl_pct_est") or e.get("realized_pnl_pct") or e.get("pnl_pct")
        icon = "🟢" if (pnl is not None and float(pnl) >= 0) else "🔴"
        reason = reason_en(e.get("reason") or e.get("exit_reason"))
        tx = tx_short(e.get("sell_tx") or e.get("tx") or e.get("txid"))
        lines = [f"{prefix}{icon} **SELL {sym}**", f"📍 {reason}"]
        if pnl is not None:
            line = f"💰 `{fmt_num(pnl, 4)} USDC`"
            if pnl_pct is not None:
                line += f" · `{fmt_num(pnl_pct, 2)}%`"
            lines.append(line)
        if tx:
            lines.append(f"🔗 `{tx}`")
        return "\n".join(lines)

    if ev in {"bot_error", "error", "live_execute_failed"}:
        msg = str(e.get("message") or e.get("error") or "unknown")[:220]
        reason = reason_en(e.get("reason"))
        return f"{prefix}🚨 **EXECUTION FAILED**\n📍 {reason}\n`{msg}`"

    if ev == "buy_failed_skip_token":
        attempts = e.get("attempts", "?")
        return f"{prefix}⚠️ **BUY FAILED — {sym}**\nToken skipped for the rest of this session · attempts `{attempts}`"

    if ev == "bot_start":
        return f"{prefix}🟢 **Bot started**"

    if ev == "session_stopping":
        return f"{prefix}⏹ **Bot stopping**\nclose_at_end: `{e.get('close_at_end')}`"

    if ev == "exit_deferred_loss":
        pnl = e.get("pnl_pct")
        value = e.get("value_usdc_est")
        reason = reason_en(e.get("reason"))
        return (
            f"{prefix}⚠️ **LEFT OPEN {sym}**\n"
            f"📍 {reason}\n"
            f"💵 `{fmt_num(value, 4)} USDC` · `{fmt_num(pnl, 2)}%`"
        )

    if ev == "bot_done":
        return f"{prefix}🏁 **Bot done**\nstate: `{e.get('state', '')}`"

    msg = e.get("message") or e.get("reason") or e.get("decision") or ""
    lines = [f"{prefix}🔔 **{ev}**", f"🪙 {sym}"]
    if msg:
        lines.append(f"`{str(msg)[:180]}`")
    return "\n".join(lines)


def last_unique(items: list[str], n: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in reversed(items):
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
        if len(out) >= n:
            break
    return list(reversed(out))


def summarize_status(session_dir: Path, state: dict[str, Any], events: list[dict[str, Any]], running: bool) -> str:
    mode = state.get("mode", "?")
    limits = state.get("limits", {}) or {}
    positions = state.get("positions", []) or []
    closed = state.get("closed", []) or []
    attempts = state.get("trade_attempts", 0)
    pnl = state.get("realized_pnl_est", 0)

    recent = [e for e in events[-100:] if e.get("event") in STATUS_EVENTS]
    candidates: list[str] = []
    blocks: list[str] = []

    for e in recent[-35:]:
        ev = e.get("event")
        sym = e.get("symbol") or e.get("token_symbol") or "?"
        if ev == "scan_candidate":
            dec = str(e.get("decision", ""))
            score = e.get("score", "?")
            icon = {"CANDIDATE": "🟢", "WATCH": "🟡", "REJECT": "⚪", "BLOCK": "🔴"}.get(dec, "•")
            candidates.append(f"{icon} **{sym}** · {dec} · `{score}`")
        elif ev in {"buy_gate_block", "candidate_skip"}:
            reason = e.get("reason") or e.get("message") or e.get("decision") or ""
            reason_s = str(reason)
            # Keep the status clean: omit routine REJECT/BLOCK scan tail noise.
            # Show only actual gates that prevented an entry.
            if "decision REJECT" in reason_s or "decision BLOCK" in reason_s or reason_s in {"REJECT", "BLOCK"}:
                continue
            blocks.append(f"⛔ **{sym}** · {reason_en(reason)}"[:140])

    max_pos = limits.get("max_open_positions", "?")
    max_attempts = limits.get("max_trade_attempts", "?")
    profile = str(limits.get("profile", "?")).replace("contest-live-", "")
    run_icon = "🟢" if running else "🔴"
    pnl_icon = "🟢" if float(pnl or 0) >= 0 else "🔴"

    lines = [
        f"{run_icon} **OKX micro live**",
        f"`{profile}` · {mode}",
        f"`{short_session(session_dir.name)}`",
        "",
        f"📌 Positions: `{len(positions)}/{max_pos}`",
        f"🔁 Trades: `{attempts}/{max_attempts}` · closed `{len(closed)}`",
        f"{pnl_icon} PnL: `{fmt_num(pnl, 4)} USDC`",
    ]

    if positions:
        lines += ["", "📂 **Open positions**"]
        for p in positions[:5]:
            sym = p.get("symbol") or p.get("token_symbol") or "?"
            entry = p.get("entry_usdc") or p.get("entry_value_usdc") or p.get("entry_price") or "?"
            last = p.get("last_pnl_pct")
            tail = f" · `{fmt_num(last, 2)}%`" if last is not None else ""
            lines.append(f"• **{sym}** · `{entry}` USDC{tail}")
    else:
        lines.append("📂 Open: `0`")

    lu_cand = last_unique(candidates, 4)
    lu_blocks = last_unique(blocks, 3)

    if lu_cand:
        lines += ["", "🎯 **Candidates**"]
        lines += lu_cand
    if lu_blocks:
        lines += ["", "🚧 **No entry**"]
        lines += lu_blocks
    if not positions and not lu_cand:
        lines += ["", "💤 Alive. No valid entry yet."]

    return "\n".join(lines)


def main() -> int:
    now = time.time()
    st = load_json(STATE_FILE, {})
    session_dir = latest_session()
    if not session_dir:
        return 0

    session = session_dir.name
    bot_state = load_json(session_dir / "state.json", {})
    events = load_jsonl(session_dir / "events.jsonl")
    running = bot_process_running(session)

    sess_state = st.setdefault(session, {})
    last_idx = int(sess_state.get("last_event_idx", 0))
    if last_idx < 0 or last_idx > len(events):
        last_idx = 0
    new_events = events[last_idx:]
    sess_state["last_event_idx"] = len(events)

    important = [e for e in new_events if e.get("event") in IMPORTANT_EVENTS]
    last_heartbeat = float(sess_state.get("last_heartbeat", 0))

    message = ""
    if important:
        lines = ["🔔 **OKX event**", f"`{short_session(session)}`", ""]
        lines += [fmt_event(e) for e in important[-4:]]
        message = "\n".join(lines)
    elif running and now - last_heartbeat >= HEARTBEAT_SECONDS:
        message = summarize_status(session_dir, bot_state, events, running)
        sess_state["last_heartbeat"] = now

    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2))

    if message:
        print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
