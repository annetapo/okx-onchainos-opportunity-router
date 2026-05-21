#!/usr/bin/env python3
"""Build a judge/user readable report from an overnight_bot runtime session."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def fnum(x: Any, default: float = 0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(str(x).replace(",", ""))
    except Exception:
        return default


def short(addr: str) -> str:
    if not addr:
        return ""
    return addr[:6] + "…" + addr[-6:] if len(addr) > 14 else addr


def read_events(session_dir: Path) -> list[dict[str, Any]]:
    events_path = session_dir / "events.jsonl"
    rows: list[dict[str, Any]] = []
    if not events_path.exists():
        return rows
    for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def event_count(events: list[dict[str, Any]], name: str) -> int:
    return sum(1 for e in events if e.get("event") == name)


def latest_mode(events: list[dict[str, Any]]) -> str:
    for row in reversed(events):
        if row.get("event") == "bot_start":
            return str(row.get("mode") or "UNKNOWN")
    return "UNKNOWN"


def top_rows(rows: list[dict[str, Any]], n: int = 8) -> list[dict[str, Any]]:
    return rows[-n:]


def fmt_pnl(value: float) -> str:
    return f"{value:+.4f} USDC"


def build_report(session_dir: str | Path) -> str:
    session_path = Path(session_dir)
    events = read_events(session_path)
    mode = latest_mode(events)
    buys = [e for e in events if e.get("event") == "buy_selected"]
    closed = [e for e in events if e.get("event") == "position_closed"]
    opened = [e for e in events if e.get("event") == "position_opened"]
    skips = [e for e in events if e.get("event") == "candidate_skip"]
    blocks = [e for e in events if e.get("event") == "buy_gate_block"]
    marks = [e for e in events if e.get("event") == "position_mark"]
    observed = [e for e in events if e.get("event") == "candidate_observed"]
    qualified = [e for e in events if e.get("event") == "candidate_qualified"]
    micro_ready = [e for e in events if e.get("event") == "micro_ready_candidate"]
    failures = [e for e in events if str(e.get("event", "")).endswith("failed")]
    errors = [
        e
        for e in events
        if str(e.get("event", "")).endswith("error")
        or e.get("event") in {"loop_error", "final_close_error"}
        or e in failures
    ]

    pnl = sum(fnum(e.get("pnl_usdc_est")) for e in closed)
    scan_cycles = event_count(events, "scan_done")
    total_candidates = sum(int(fnum(e.get("count"), 0)) for e in events if e.get("event") == "scan_done")

    skip_reasons = Counter(str(e.get("reason") or "unknown") for e in skips)
    block_reasons = Counter(str(e.get("reason") or "unknown") for e in blocks)

    first_ts = events[0].get("ts") if events else "n/a"
    last_ts = events[-1].get("ts") if events else "n/a"

    lines: list[str] = []
    lines.append("# Agentic Trading Session Report")
    lines.append("")
    lines.append(f"Session: `{session_path.name}`")
    lines.append(f"Window: {first_ts} → {last_ts}")
    lines.append(f"Mode: {mode}")
    lines.append("")
    lines.append("## Trading ladder summary")
    lines.append("SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT → MICRO_READY")
    lines.append(f"- Scan cycles: {scan_cycles}")
    lines.append(f"- Raw candidates seen: {total_candidates}")
    lines.append(f"- Repeated entry observations: {len(observed)}")
    lines.append(f"- Qualified candidates: {len(qualified)}")
    lines.append(f"- Candidate skips: {len(skips)}")
    lines.append(f"- Pre-buy gate blocks: {len(blocks)}")
    lines.append(f"- Paper/live buy selections: {len(buys)}")
    lines.append(f"- Opened positions: {len(opened)}")
    lines.append(f"- Position marks: {len(marks)}")
    lines.append(f"- Closed positions: {len(closed)}")
    lines.append(f"- Micro-ready candidates: {len(micro_ready)}")
    lines.append(f"- Estimated realized PnL: {fmt_pnl(pnl)}")
    lines.append("")

    lines.append("## Why trades were blocked")
    if not skip_reasons and not block_reasons:
        lines.append("- none")
    for reason, count in skip_reasons.most_common(8):
        lines.append(f"- candidate_skip `{reason}`: {count}")
    for reason, count in block_reasons.most_common(8):
        lines.append(f"- buy_gate_block `{reason}`: {count}")
    lines.append("")

    lines.append("## Recent blocked / skipped examples")
    examples = top_rows(skips + blocks, 10)
    if not examples:
        lines.append("- none")
    for e in examples:
        symbol = e.get("symbol") or "TOKEN"
        addr = short(str(e.get("address") or ""))
        reason = e.get("reason") or "unknown"
        extra = ""
        if "roundtrip_pnl_pct" in e:
            extra = f", roundtrip {fnum(e.get('roundtrip_pnl_pct')):.2f}%"
        elif "impact" in e:
            extra = f", impact {fnum(e.get('impact')):.2f}%"
        if e.get("stability_reason"):
            extra += f", {e.get('stability_reason')}"
        lines.append(f"- {symbol} `{addr}` — {reason}{extra}")
    lines.append("")

    lines.append("## Qualified candidates")
    if not qualified:
        lines.append("- none")
    for e in qualified[-8:]:
        lines.append(
            f"- {e.get('symbol') or 'TOKEN'} `{short(str(e.get('address') or ''))}`: "
            f"observations {int(fnum(e.get('observations') or e.get('observation_count')))}, "
            f"impact drift {fnum(e.get('impact_drift_pct')):.2f}%, "
            f"roundtrip drift {fnum(e.get('roundtrip_drift_pct')):.2f}%"
        )
    lines.append("")

    lines.append("## Trade decisions and executions")
    if not buys and not opened and not closed and not failures:
        lines.append("- No simulated/live buy decisions passed all gates in this session yet.")
    for e in buys[-10:]:
        lines.append(
            f"- BUY_SELECTED {e.get('symbol')} `{short(str(e.get('address') or ''))}`: "
            f"{fnum(e.get('amount_usdc')):.4f} USDC, "
            f"impact {fnum(e.get('impact')):.2f}%, "
            f"roundtrip {fnum(e.get('roundtrip_pnl_pct')):.2f}%"
        )
    for e in opened[-10:]:
        lines.append(
            f"- OPENED {e.get('symbol')} `{short(str(e.get('address') or ''))}`: "
            f"{fnum(e.get('entry_usdc')):.4f} USDC"
        )
    for e in failures[-10:]:
        symbol = e.get("symbol") or "execution"
        reason = e.get("reason") or e.get("event")
        err = str(e.get("error") or "")[:180]
        lines.append(f"- FAILED {symbol}: {reason}, {err}")
    for e in closed[-10:]:
        lines.append(
            f"- CLOSE {e.get('symbol')} `{short(str(e.get('address') or ''))}`: "
            f"reason {e.get('reason')}, PnL {fmt_pnl(fnum(e.get('pnl_usdc_est')))} "
            f"({fnum(e.get('pnl_pct_est')):+.2f}%)"
        )
    lines.append("")

    lines.append("## Micro-ready candidates")
    if not micro_ready:
        lines.append("- none yet — paper exits must be profitable before micro-live escalation")
    for e in micro_ready[-8:]:
        lines.append(
            f"- {e.get('symbol') or 'TOKEN'} `{short(str(e.get('address') or ''))}`: "
            f"PnL {fmt_pnl(fnum(e.get('pnl_usdc_est')))} "
            f"({fnum(e.get('pnl_pct_est')):+.2f}%), reason {e.get('reason')}"
        )
    lines.append("")

    lines.append("## Errors")
    if not errors:
        lines.append("- none")
    for e in errors[-5:]:
        lines.append(f"- {e.get('event')}: {e.get('error')}")
    lines.append("")

    lines.append("## Contest positioning")
    lines.append("This is an active paper→live trading agent workflow, not a passive scanner: it scans OnchainOS signals, attempts paper/live entries when gates pass, forces exits, and produces an auditable trade journal.")
    lines.append("Live mode remains separately gated by explicit `--live` authorization and approved hard-capped profiles: `contest-live-micro` or `contest-live-20`.")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Build markdown report from overnight_bot runtime session")
    p.add_argument("session_dir", help="runtime session directory containing events.jsonl")
    p.add_argument("--out", help="write markdown report to this path")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(args.session_dir)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
