# Demo Script — OnchainOS Opportunity Router

## Demo goal

Show an OnchainOS-first trading agent that can scan, qualify, PAPER trade, exit, notify the operator only on important events, and report — with a safe path to micro-live Agentic Wallet execution.

## Demo prompt for the agent

```text
Run the OKX Agentic Wallet contest trading agent on Solana in PAPER mode.
Use OnchainOS signals, hot tokens, memepump tokens, and leaderboard traders.
Require fresh quotes, immediate roundtrip checks, and repeated stable observations before entry.
Open only simulated positions, monitor exits, and generate a session report.
```

## Command-line demo: active PAPER trading loop

```bash
python3 scripts/overnight_bot.py \
  --profile contest-paper \
  --session-name "contest-paper-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

What this does:

- scans every minute;
- ranks OnchainOS candidates;
- blocks weak or unsafe candidates;
- records repeated stable quote/roundtrip observations;
- opens PAPER positions when all gates pass;
- exits via stop-loss, take-profit, trailing stop, max-hold, or session close;
- writes `runtime/<SESSION>/events.jsonl`, `state.json`, and `summary.md`.

## Build judge-readable session report

```bash
python3 scripts/session_report.py runtime/<SESSION_DIR> \
  --out submission/session-report.md
```

The session report shows:

- `SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT → MICRO_READY` ladder;
- scan cycles and raw candidates seen;
- rejected/skipped candidates with reasons;
- pre-buy gate blocks such as impact, roundtrip loss, or unstable observations;
- qualified candidates with observation stability metrics;
- PAPER/LIVE buys;
- operator notifications in `runtime/<session>/notifications.jsonl` for start/qualified/buy/open/exit/close/error/done events;
- exits and estimated PnL;
- profitable PAPER exits that are eligible for micro-live review.

## Optional quote-only report

```bash
python3 scripts/opportunity_router.py report \
  --chain solana \
  --include-memepump \
  --include-leaderboard \
  --amount 10 \
  --limit 8 \
  --quote-top 5 \
  --out submission/sample-report.md
```

## Optional live hardening demo

Only after explicit user approval and accepted market risk. Current contest-debugging profile:

```bash
python3 scripts/overnight_bot.py \
  --profile contest-live-micro-many \
  --live \
  --session-name "contest-live-micro-many-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

Expected behavior:

1. The bot keeps the same signal/risk/quote/roundtrip gates.
2. It requires repeated observations before entry.
3. It uses micro hard caps: 1 USDC entries, 10 USDC max exposure, max 10 positions, max 30 attempts, 130 USDC reserve.
4. It emits compact operator notifications for status/buy/open/exit/close/execution-failure/error without raw scan spam.
5. It never uses `--force`.
6. It exits positions automatically and closes at session end.

## Do not claim

Do not claim guaranteed profit or superior alpha.

Correct framing:

```text
This Skill is an auditable paper→micro-live Agentic Wallet trading agent. It uses OnchainOS to find candidates, validates route quality with OKX DEX quotes, trades in PAPER by default, and escalates only after explicit authorization to capped micro-live profiles such as `contest-live-micro-many` for 1 USDC entries and rapid live hardening.
```
