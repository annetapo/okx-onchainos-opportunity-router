# OKX Agentic Wallet Trading Contest — Submission Brief

Updated: 2026-05-21T08:15:39Z

## Skill name

OnchainOS Opportunity Router

## One-line pitch

OnchainOS Opportunity Router is an OnchainOS-first paper→micro-live trading agent that converts OKX/OnchainOS signals into quote-tested DEX trade decisions, executes only through guarded profiles, exits automatically, and produces an auditable operator/reporting trail.

## What judges should see

This is not a passive dashboard. The agent runs a complete trading loop:

```text
SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT/FAIL-SAFE → REPORT
```

It uses OnchainOS for:

- smart-money / whale / KOL signals;
- hot tokens;
- memepump launchpad candidates;
- leaderboard trader expansion;
- token security checks;
- OKX DEX quote and route validation;
- optional guarded Agentic Wallet swap execution.

## Current submission evidence

- Quote-only judge report regenerated in `sample-report.md`.
- LIVE trading report included in `live-session-report.md` / `micro-live-current-report.md`.
- Post-review runtime issue fixed: hard-stop exits now require confirmation before selling, preventing one noisy sell quote from immediately closing a fresh position.
- Tests pass: `36 passed, 42 subtests passed`.
- Public archive excludes runtime logs, wallet/session/env files, caches, and local-machine references.

## Honest trading evidence

The most recent useful LIVE report is intentionally honest:

- 8 live buy selections;
- 6 opened live positions;
- 6 closed live positions;
- estimated realized PnL: `-2.2766 USDC`;
- included both profitable take-profit and losing stop/hard-stop exits;
- exposed the post-entry hard-stop issue that was fixed before packaging.

This proves the trading ladder exists and is auditable. It does not claim guaranteed profit.

## Safety and quality gates

Before any live attempt, the bot requires:

1. candidate score above profile threshold;
2. token not blocked by security/risk checks;
3. fresh OKX DEX quote;
4. buy price impact below cap;
5. immediate buy→sell roundtrip loss below cap;
6. repeated stable observations across recent scans;
7. exposure, reserve, max-position, and max-attempt caps;
8. no `--force` flag.

Post-entry exits include take-profit, trailing stop, time-stop-profit, stop-loss confirmation, hard-stop confirmation, and wallet-balance reconciliation.

## Operator UX

The bot writes a full audit log to `runtime/<session>/events.jsonl`, but the operator-facing status is compact and human-readable:

```text
OKX contest bot: LIVE
Positions: 0/10
Trades: 8 selected, 6 opened, 6 closed
Realized PnL: -2.2766 USDC
Last action: hard-stop confirmed / take-profit / no-entry reason
```

Important events such as buy, sell, execution failure, and bot errors are emitted separately with PnL and tx/hash snippets where available.

## Verdict

Skill Quality: GO.

PnL/live trading: separate risk track; continue only with explicit budget/risk approval.
