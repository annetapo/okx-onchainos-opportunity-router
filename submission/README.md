# OnchainOS Opportunity Router

## One-line pitch

OnchainOS Opportunity Router is a paper→micro-live Agentic Wallet trading agent: it turns OnchainOS signals into repeated quote-tested OKX DEX trade attempts, exits positions automatically, emits quiet operator notifications, and produces an auditable session report.

## What it does

The Skill is not just a passive scanner. It runs a trading ladder:

```text
SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT → MICRO_READY
```

1. Scans OnchainOS-native sources for trade candidates.
2. Ranks candidates with transparent signal/risk scoring.
3. Requires fresh security, OKX DEX quote, and immediate roundtrip buy→sell checks.
4. Requires repeated stable observations before entry, so a single noisy quote cannot trigger a buy.
5. Opens PAPER positions by default, or approved hard-capped live positions only with explicit `--live` authorization (`contest-live-micro`, `contest-live-micro-3`, `contest-live-micro-many`, or user-approved larger profiles).
6. Monitors exits with stop-loss, take-profit, trailing stop, max-hold, and close-at-end rules.
7. Emits compact operator notifications for status, buy/open, exit/close, execution failures, errors, and PnL — without raw scan spam.
8. Produces a judge-readable session report with scans, skips, blocks, buy decisions, execution failures, opened/closed positions, PnL, and micro-ready candidates.

## OnchainOS components used

- Smart money / whale / KOL signals: `onchainos signal list`
- Hot tokens: `onchainos token hot-tokens`
- Memepump / launchpad candidates: `onchainos memepump tokens`
- Leaderboard traders: `onchainos leaderboard list`
- Security validation: `onchainos security token-scan`
- Trade route validation: `onchainos swap quote`
- Optional guarded execution: `onchainos swap execute`

## Safety and entry model

Before any buy attempt, the bot checks:

- candidate decision and score;
- stable/native/wrapped-native contest exclusions;
- token/security risk must be LOW;
- fresh OKX DEX quote must exist;
- buy price impact must be under the configured cap;
- immediate roundtrip buy→sell loss must be under the configured cap;
- repeated observations must be stable across recent scans;
- position/exposure/trade-attempt caps must allow entry.

Default behavior is PAPER. Live execution requires explicit `--live` or `OKX_ROUTER_LIVE=1` and an approved live profile. `contest-live-micro` uses tiny one-position caps; `contest-live-micro-3` keeps the same 1 USDC entries / 3 USDC exposure but allows up to 3 positions; `contest-live-micro-many` is the contest-hardening profile with 1 USDC entries, up to 10 USDC exposure, up to 10 positions, up to 30 attempts, and a 130 USDC reserve. The bot never passes `--force` to swap execution.

## Demo commands

### Quote-only judge report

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

### Active PAPER trading demo

```bash
python3 scripts/overnight_bot.py \
  --profile contest-paper \
  --session-name "contest-paper-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

### Build session report

```bash
python3 scripts/session_report.py runtime/<SESSION_DIR> \
  --out submission/session-report.md
```

### Optional micro-live hardening profile

Only after explicit user approval and accepted market risk:

```bash
python3 scripts/overnight_bot.py \
  --profile contest-live-micro-many \
  --live \
  --session-name "contest-live-micro-many-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

This profile is for collecting many tiny live edge cases quickly: 1 USDC entries, max 10 USDC exposure, max 10 positions, max 30 attempts, strict micro gates, and no `--force`.

## Why this fits the contest

The OKX Agentic Wallet Trading Contest rewards useful Agent Skills that use OnchainOS as the primary data source and trading tool. This Skill demonstrates an executable OnchainOS-first trading workflow, not a dashboard:

- OnchainOS signal discovery;
- OKX DEX quote-first execution planning;
- PAPER trading loop with real exit logic;
- optional tiny live execution through Agentic Wallet;
- compact operator notifications via `scripts/okx_contest_notifier.py` for important execution events, without scan spam;
- auditable reports showing why trades were taken or rejected.

The goal is to increase high-quality Agentic Wallet trading activity while avoiding reckless churn and non-qualifying volume.
