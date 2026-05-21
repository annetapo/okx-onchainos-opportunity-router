# Copy/Paste Form Answers

## Skill name

OnchainOS Opportunity Router

## Category / use case

Trading analysis, autonomous paper trading, micro-live Agentic Wallet execution, OKX DEX opportunity routing, and trading signal monitoring.

## Short pitch

OnchainOS Opportunity Router is an OnchainOS-first paper→micro-live Agentic Wallet trading agent that converts signals into quote-tested OKX DEX trade decisions, executes only through guarded profiles, exits automatically, and produces compact operator notifications plus auditable reports.

## Description

OnchainOS Opportunity Router scans smart-money, whale/KOL, hot-token, memepump, and leaderboard signals from OnchainOS. It ranks trade candidates, checks liquidity/risk metadata, token security, contest eligibility, OKX DEX route availability, price impact, and immediate buy→sell roundtrip quality.

The Skill is not a passive scanner. In `contest-paper` mode it runs an active trading loop: scan, qualify, require repeated stable quote observations, open simulated positions, monitor stop-loss/take-profit/trailing/max-hold exits, and generate an auditable session report.

For live hardening it supports explicit capped profiles. The current contest-debugging profile is `contest-live-micro-many --live`: 1 USDC entries, max 10 USDC exposure, max 10 positions, max 30 attempts, 130 USDC reserve preserved, strict micro gates, and no `--force`. Larger live profiles exist but are not required to demonstrate Skill Quality.

## Why it is useful

The Skill helps Agentic Wallet users convert OnchainOS signals into higher-quality trading activity instead of blind churn. It shows why candidates were traded, skipped, or blocked; records quote/roundtrip quality; tracks execution failures; monitors exits and estimated PnL; and emits compact Telegram-style operator alerts for buys, closes, failures, and status heartbeats without raw log spam.

## OnchainOS components used

- `onchainos signal list`
- `onchainos token hot-tokens`
- `onchainos memepump tokens`
- `onchainos leaderboard list`
- `onchainos security token-scan`
- `onchainos swap quote`
- optional guarded execution through `onchainos swap execute`

## Demo prompt

```text
Run the OKX Agentic Wallet contest trading agent on Solana.
Use OnchainOS signals, hot tokens, memepump tokens, and leaderboard traders.
Require fresh quotes, immediate roundtrip checks, and repeated stable observations before entry.
Default to PAPER mode; if live is explicitly approved, use the micro-many profile with 1 USDC entries and hard exposure/reserve caps.
Monitor exits, report execution failures, send compact operator notifications, and generate a session report.
```

## Safety note

This Skill does not promise guaranteed profit. Digital asset trading is risky. PAPER mode is the default; live execution requires explicit authorization, an approved capped profile, fresh quotes, repeated observations, hard reserve/exposure limits, final risk checks, automatic exits, and operator visibility. The bot never uses `--force`.
