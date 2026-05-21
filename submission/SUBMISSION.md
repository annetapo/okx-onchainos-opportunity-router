# OKX Agentic Wallet Trading Contest — Skill Quality Submission

## Skill name

OnchainOS Opportunity Router

## One-line pitch

OnchainOS Opportunity Router is a paper→micro-live Agentic Wallet trading agent that turns OnchainOS signals into repeated quote-tested OKX DEX trade attempts, exits positions automatically, emits quiet operator notifications, and reports every decision.

## Short description

The Skill scans OnchainOS smart-money/KOL/whale signals, hot tokens, memepump launchpad tokens, and leaderboard traders. It ranks candidates, validates token security, contest eligibility, OKX DEX routeability, price impact, and immediate buy→sell roundtrip quality.

Unlike a passive dashboard, it can run an active PAPER trading loop. A candidate must pass repeated stable observations before the bot opens a simulated position. The bot then monitors stop-loss, take-profit, trailing stop, max-hold, and close-at-end exits, while emitting compact operator notifications for important events instead of scan spam. Optional live modes use the same gates with explicit `--live` authorization. The current contest-hardening profile is `contest-live-micro-many`: 1 USDC entries, max 10 USDC exposure, max 10 positions, max 30 attempts, and a 130 USDC reserve.

## Why it fits the contest

The contest rewards useful Agent Skills built on OnchainOS and Agentic Wallet flows. This Skill uses OnchainOS directly for both data and trading:

1. Data source: `signal list`, `token hot-tokens`, `memepump tokens`, `leaderboard list`, `security token-scan`.
2. Trading tool: `swap quote` and optional `swap execute` through OKX DEX / Agentic Wallet.
3. Agent behavior: scans, qualifies, paper trades, exits, notifies the operator on important events, and reports without manual log parsing.
4. Safety: rejects unsafe, non-routeable, unstable, or non-qualifying trades before execution.
5. Demo: generates judge-ready reports from real runtime events.

## Demo prompt

```text
Run the OKX Agentic Wallet contest trading agent on Solana in PAPER mode.
Use OnchainOS signals, hot tokens, memepump tokens, and leaderboard traders.
Require fresh quotes, immediate roundtrip checks, and repeated stable observations before entry.
Open only simulated positions, monitor exits, write quiet operator notifications, and generate a session report.
```

## Active PAPER demo command

```bash
python3 scripts/overnight_bot.py \
  --profile contest-paper \
  --session-name "contest-paper-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

## Session report command

```bash
python3 scripts/session_report.py runtime/<SESSION_DIR> \
  --out submission/session-report.md
```

## Quote-only report command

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

## Expected result

The session report demonstrates:

- OnchainOS sources queried;
- ranked candidates with token addresses;
- `CANDIDATE` / `WATCH` / `REJECT` / `BLOCK` decisions;
- `SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT → MICRO_READY` ladder;
- repeated observation stability checks;
- quote / roundtrip / price-impact gate results;
- PAPER buys and automated exits where gates pass;
- quiet operator notifications in `runtime/<session>/notifications.jsonl` for start/qualified/buy/open/exit/close/error/done events;
- estimated PnL and micro-ready candidates after profitable paper exits;
- no live execution without explicit authorization.

## Safety statement

This Skill does not claim guaranteed profit. Digital asset trading is risky. PAPER mode is the default. Live mode requires explicit `--live` authorization and an approved capped profile. The contest-hardening live profile uses 1 USDC entries, strict micro gates, 10 USDC max exposure, a 130 USDC reserve, automatic exits, close-at-end, compact operator notifications, and never uses `--force`.

## Files to review

- `SKILL.md` — main Hermes/Agent Skill instructions
- `scripts/opportunity_router.py` — quote-only scanner/report helper
- `scripts/overnight_bot.py` — active paper→micro-live trading loop
- `scripts/session_report.py` — judge-readable runtime report builder
- `scripts/okx_contest_notifier.py` — compact Telegram-style status/event formatter
- `submission/README.md` — judge-facing overview
- `submission/DEMO.md` — demo script
- `submission/NOTIFICATIONS.md` — operator notification feed design
- `submission/sample-report.md` — quote-only report
- `submission/micro-live-current-report.md` — current live-hardening report
- `submission/MANIFEST.md` — package file list
