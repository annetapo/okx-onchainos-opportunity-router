---
name: okx-opportunity-router
description: "Use when the user wants an OKX OnchainOS trading-agent skill that turns smart-money, whale, KOL, hot-token, memepump, and leaderboard signals into ranked OKX DEX swap candidates with risk gates, contest eligibility checks, quote-first execution, and judge-ready reports. Triggers: opportunity router, trade loop, scout trades, find trades, smart money signals to swap, contest trading bot, agentic trading skill, generate OKX DEX trade candidates, route signals into swaps."
version: 0.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [okx, onchainos, agentic-wallet, dex, trading, contest, signals]
    related_skills: [okx-agentic-wallet, okx-dex-signal, okx-dex-token, okx-dex-trenches, okx-dex-market, okx-security, okx-dex-swap, okx-growth-competition]
---

# OKX OnchainOS Opportunity Router

## Overview

Opportunity Router is a signal-to-swap trading Skill for OKX OnchainOS / Agentic Wallet.

The Skill does not claim magic alpha. Its job is to convert OnchainOS-native signals into executable OKX DEX trade candidates:

signal sources → token/risk validation → contest eligibility → OKX DEX quote → guarded execution plan → post-trade report.

This is built for the OKX Agentic Trading Contest Skill Quality Prize: it uses OnchainOS as the primary data source and trading tool, is executable, produces useful results, and is visibly aligned with high-quality Agentic Wallet trading activity.

## When to Use

Use this Skill when the user says things like:

- "find trades for the Agentic Wallet contest"
- "scan smart money signals and give me swaps"
- "build the opportunity router"
- "show trade candidates from OnchainOS"
- "route signals into OKX DEX trades"
- "what trades should the Agentic Wallet make now"
- "find signals and build a swap plan"
- "OKX contest bot that trades instead of only analyzing"

Do not use this Skill for:

- direct wallet login / deposit / balance only → use `okx-agentic-wallet`;
- one-off user-specified swaps with no signal workflow → use `okx-dex-swap`;
- generic crypto news or CoinGecko-only market checks;
- named DApp execution like Raydium / Polymarket / Aave / Hyperliquid → use `okx-dapp-discovery`.

## User Communication for Confused Contest Sessions

When the operator is confused or frustrated about “what the skill is,” “why we are doing this,” whether the bot is ready, or why live trading is losing/mute, do not start with implementation details or defend the current system. Start with the contest map, the current operating mode, and the prototype-vs-product boundary:

Important: this is a reusable trading-agent Skill, not a single contest-date script. Do not refuse to run the scanner, PAPER loop, or explicitly authorized LIVE profiles merely because the current OKX competition is ended or inactive. If no active competition exists, label the run as outside contest / not qualifying for contest rewards, but still run the Skill when the operator explicitly authorizes it and the normal wallet/risk prerequisites pass.

1. Explain the four prize tracks separately: PnL%, realized PnL, Participation, Skill Quality.
2. Do **not** frame this as a non-trading skill. The contest requirement is a real trading-agent ladder: PAPER trade loop → approved micro-live/live budget → entries/exits/PnL/risk gates/reports. Skill Quality packaging is a bonus/submission wrapper, not a substitute for trading.
3. Say explicitly whether the current artifact is a demo/prototype or a live trading product. Do not call it “ready” for funds unless Telegram/operator UX, status/PnL visibility, notification path, restart behavior, and post-entry logic have been verified.
4. State current economic status separately: wallet registration / balance / volume / live trades.
5. Use short separated blocks. Avoid dense paragraphs.
6. Give the next concrete action: run/refresh the PAPER loop, inspect trade journal, move to explicitly approved micro-live/live profile, or package the Skill Quality submission after the agent demonstrates trading behavior.
7. If the user says “nothing to do, just write,” do not make tool calls or patch code; provide the architectural assessment only.

If the user asks “what are you doing?”, “how does it work?”, or “found anything?” while a paper/live loop is running, answer in this order:

1. **Mode first**: `PAPER` or `LIVE`; whether real funds/transactions are touched.
2. **Current finding**: whether any candidate is actually tradable now; do not bury “nothing good yet” under logs.
3. **Top rejected names with reasons**: token symbol, address short form, gate that blocked it (impact, score, risk, no quote, sold ratio, roundtrip loss).
4. **Meaning**: e.g. “old bot would have bought this; v2 is correctly blocking it.”
5. **Next action**: continue observing, tighten/loosen one named gate, change signal source, or stop. Do not dump raw JSON unless requested.

Paper-loop result phrasing:

```text
This is not real trading. PAPER checks whether the bot would buy trash or not.
If v2 buys nothing, that can be a good result: the filters are rejecting bad entries.
For a live candidate, the score must pass, security must be LOW, fresh impact must be under cap, roundtrip loss must be within cap, and the quote must be stable.
```

Important framing:

```text
We are submitting a Skill Quality package: an OnchainOS-first signal-to-quote trade-candidate workflow.
We are not claiming guaranteed profit and we are not starting live trading until execution/risk controls are explicitly approved.
```

## Core Pitch

One-line contest pitch:

> OnchainOS Opportunity Router turns OnchainOS smart-money, whale, KOL, hot-token, launchpad, and leaderboard signals into executable OKX DEX swaps, while rejecting unsafe or non-qualifying trades.

Why it should interest OKX:

1. It creates a funnel from OnchainOS data into OnchainOS trade execution.
2. It encourages real Agentic Wallet swap activity, not passive dashboards.
3. It includes risk gates, so it looks like a serious trading agent instead of a reckless churn bot.
4. It can produce a judge-friendly report showing every signal, rejection reason, quote, and execution gate.

## Data Sources

Primary OnchainOS sources:

| Source | Command family | Purpose |
|---|---|---|
| Smart money / KOL / whale signals | `onchainos signal list` | Aggregated buy alerts and wallet cohort activity |
| Hot tokens | `onchainos token hot-tokens` | Trending tokens by score, volume, inflow, holders, liquidity |
| Launchpad trenches | `onchainos memepump tokens` | New / migrating / migrated meme tokens and launchpad activity |
| Top traders | `onchainos leaderboard list` | Traders ranked by PnL, win rate, volume, ROI |
| Wallet/trader feed | `onchainos tracker activities` | Raw buys/sells for smart money, KOL, or custom wallets |
| Token validation | `onchainos token price-info`, `advanced-info`, `holders`, `cluster-overview` | Liquidity, market cap, holders, concentration, risk metadata |
| Security validation | `onchainos security token-scan` | Honeypot / tax / critical token risk check |
| Trading route | `onchainos swap quote`, `swap execute` | OKX DEX quote and final guarded execution |
| Contest state | `onchainos competition ...` | Registration, thresholds, rank, reward eligibility |

## Fast MVP Commands

The helper script is in `scripts/opportunity_router.py`.

For contest demo / submission packaging, see `references/demo-submission-packaging.md`. For the English-only packaging and operator-message rule, see `references/english-only-submission-and-ops.md`. For late-contest “we need to win money” triage — Skill Quality vs PnL/ROI/Participation, volume gates, funding tradeoffs, and backend rank checks — see `references/contest-endgame-money-strategy.md`. For scoring alignment against the Skill Quality Prize rubric, see `references/skill-quality-rubric-check.md`. Before submitting or enabling a watchdog, run the judge-style safe test sequence in `references/self-test-and-risk-gates.md`; it captures the risk-gate pitfalls found during self-testing. For how public OKX Plugin Store trading skills are structured (paper→live bots, config switches, dashboards, exits), see `references/plugin-store-trading-skill-patterns.md`. For the live BrokenPipe/stop-loss incident and safe 2-hour paper-HFT test pattern, see `references/live-incident-and-paper-hft.md`. For the contest-specific paper→micro-live hardening checklist and review regressions to test, see `references/contest-paper-micro-live-hardening.md`. For long-running LIVE bot launches, deadline `--until` handling, watchdog setup, and the communication pitfall around short sessions being mistaken for continuous monitoring, see `references/long-running-live-bot-operations.md`. For the recovery pattern when the operator expected a LIVE bot to still be running — verify process truth, restart the approved LIVE daemon, enable watchdog/notifier cron, and do not substitute PAPER proof runs — see `references/live-bot-recovery-and-watchdog.md`. For live micro trading operator UX, prototype-vs-product framing, pretty Telegram notification format, loss-explanation pattern, and the "don't layer fixes blindly" correction, see `references/live-micro-operator-ux-lessons.md`. For volatile low-liquidity meme-token stop-loss review, two-tier stop confirmation, faster open-position monitoring, and realized/open/total PnL message semantics, see `references/volatile-meme-stop-and-pnl.md`. For live runner exits and position accounting, including take-profit preempting trailing-stop and using swap `toAmount`/balance deltas instead of full wallet balances, see `references/live-runner-exit-and-position-accounting.md`. All submission-facing README/DEMO/report/operator files must be English-only.

Default Solana scan:

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/opportunity_router.py scan --chain solana --amount 10 --limit 8
```

X Layer scan:

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/opportunity_router.py scan --chain xlayer --amount 10 --limit 8
```

Include memepump launchpad candidates:

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/opportunity_router.py scan --chain solana --include-memepump --memepump-stage MIGRATED --amount 10 --limit 8
```

Full source scan: signal/list + hot-tokens + memepump + leaderboard, with quote for the top candidate:

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/opportunity_router.py scan --chain solana --include-memepump --include-leaderboard --leaderboard-wallet-rows 10 --leaderboard-tokens-per-wallet 2 --amount 10 --limit 8 --quote-top 1
```

Generate a judge-ready report:

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/opportunity_router.py report --chain solana --include-memepump --include-leaderboard --amount 10 --limit 8 --out /tmp/onchainos-opportunity-report.md
```

Quote a specific candidate:

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/opportunity_router.py quote --chain solana --from-token usdc --to-token <TOKEN_CA> --amount 10
```

Active contest PAPER bot profile (trades in simulation, no real tx):

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/overnight_bot.py \
  --profile contest-paper \
  --session-name "contest-paper-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

Micro-live profile (tiny caps, one open position; still requires explicit `--live`; without it the same profile runs as PAPER):

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/overnight_bot.py \
  --profile contest-live-micro \
  --live \
  --session-name "contest-live-micro-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

Micro-live-3 profile (same 1 USDC entries / 3 USDC total exposure as micro, but up to 3 simultaneous small positions; still requires explicit `--live`):

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/overnight_bot.py \
  --profile contest-live-micro-3 \
  --live \
  --session-name "contest-live-micro-3-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

Micro-many live profile for debugging many tiny trades (1 USDC entries, up to 10 USDC total exposure, up to 10 simultaneous positions, up to 30 attempts, strict micro gates, 130 USDC reserve preserved; still requires explicit `--live`):

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/overnight_bot.py \
  --profile contest-live-micro-many \
  --live \
  --session-name "contest-live-micro-many-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

Budgeted live-20 profile (user-approved higher live budget; $20 total exposure split into up to $4 entries, still gated and close-at-end):

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/overnight_bot.py \
  --profile contest-live-20 \
  --live \
  --session-name "contest-live-20-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

Aggressive live-100 profile (user-approved contest push; up to $100 total exposure split into up to $10 entries, preserves a $130 USDC reserve so random balance snapshots should remain above $100; uses a short 15-minute max hold because the current bot lacks a dynamic momentum-based hold rule):

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/overnight_bot.py \
  --profile contest-live-100 \
  --live \
  --session-name "contest-live-100-$(TZ=Asia/Novosibirsk date +%Y%m%d-%H%M%S)"
```

Build a judge/user readable trading-session report from runtime logs:

```bash
python3 ~/.hermes/skills/okx/okx-opportunity-router/scripts/session_report.py \
  ~/.hermes/skills/okx/okx-opportunity-router/runtime/<SESSION_DIR> \
  --out ~/.hermes/skills/okx/okx-opportunity-router/submission/session-report.md
```

By default the scanner is quote-first/read-only. The bot is paper by default. Live execution only happens with explicit `--live` or `OKX_ROUTER_LIVE=1` and never uses `--force`. Contest bot profiles also require repeated stable quote/roundtrip observations before entry (`--min-observations`, `--observation-window-minutes`, `--max-impact-drift-pct`, `--max-roundtrip-drift-pct`), so a single noisy pump quote cannot trigger a buy. Live buys also require native SOL preflight: `--min-sol-reserve` (default `0.02`) plus `--sol-entry-buffer` (default `0.005`) must be present before scanning/executing. If native SOL is low, the bot defaults to bounded self-refill (`--auto-sol-topup`, `--sol-topup-usdc`, default `5`) by swapping USDC→SOL before candidate scanning; it refuses top-up if doing so would dip below the configured USDC reserve plus the next entry amount. If top-up is disabled or fails, it emits `sol_balance_low`/`buy_skip` instead of burning a doomed rent/service-charge failure. Successful live swaps log estimated SOL spent as `sol_fee_spent` and persist `sol_burn_est`/`last_sol_balance` in state/summary.

Every bot session writes a quiet operator notification feed at `runtime/<session>/notifications.jsonl`. It intentionally ignores scan noise and emits only start, qualified candidate, buy/open, exit/close, SOL top-up/guard/spend events, errors, paper winners, and final summary events. Optional `--notify-command` can bridge those messages to Telegram/Slack/etc. without putting messaging secrets into the Skill.

Important operator pitfall: writing `notifications.jsonl` is not the same as notifying the operator in Telegram. A launch with `notification_command: off` is silent except for local files. For any real LIVE run, also install or verify a Hermes no-agent notifier cron (for example `~/.hermes/scripts/okx_contest_notifier.py`) that reads `runtime/<session>/events.jsonl`/`state.json`, delivers important events to `origin`, and sends a periodic heartbeat/status summary when no trades happen. Do not call a LIVE bot "ready" or "following the market" until both the trading process and the Telegram/operator notification path are verified.

Telegram/operator notifications must be compact and pretty, not raw logs. Use icons and short blocks: status/profile, positions, trade counts, PnL, a few candidates, and 2–3 meaningful no-entry reasons. Suppress routine REJECT/BLOCK scan spam, raw JSON, long DEX routes, and full scan tails. See `references/live-micro-operator-ux-lessons.md` for the preferred heartbeat and BUY/SELL notification style.

## Efficiency, Retries, and Fallbacks

Keep scans bounded so judge/demo runs stay fast and token-efficient:

- default `--limit 8` for printed candidates;
- cap leaderboard expansion with `--leaderboard-wallet-rows` and `--leaderboard-tokens-per-wallet`;
- quote only the top candidates with `--quote-top`, not every raw token;
- batch security checks where possible;
- preserve source logs so failures are visible without dumping huge JSON payloads.

Read-only OnchainOS calls are retried with a small budget. The helper uses `OKX_ROUTER_RETRIES` with default `2` and hard cap `5`. Retry only transport, timeout, CLI, or malformed-output failures. Do not retry a valid JSON semantic response such as “no route / no quote”; treat that as candidate risk and cap or reject it.

Fallback behavior:

- if `onchainos` is not on `PATH`, try `~/.local/bin/onchainos`;
- if an optional source fails or returns no rows, continue with the other OnchainOS sources and show the failed source in `Sources queried`;
- if quote fails, do not trade; mark quote status failed and add risk;
- if security scan fails, keep quote-only mode and surface the scan failure instead of hiding it;
- if live execution is requested, re-fetch quote/security first and require explicit confirmation.

## Operating Modes

Use the router in stages; do not jump straight from a working scanner to unattended trading.

0. **Contest demo package** — before funding or live trading, produce a reproducible judge-facing package: English `submission/README.md`, English `submission/DEMO.md`, and a fresh `submission/sample-report.md` generated in paper/quote-only mode. Run the self-test sequence in `references/self-test-and-risk-gates.md` and record/fix any issues before telling the operator it is ready to submit. This is enough to demonstrate Skill Quality readiness; funding/live execution are separate trading-reward steps.
1. **Manual scout** — user asks for a scan; run the helper script and return ranked candidates with risks and quotes.
2. **Scheduled scout / watchdog** — use Hermes cron or system cron every 15–60 minutes. Keep it read-only: scan, risk-check, quote top candidates, and alert only when a candidate passes clear gates. A good first gate is score >= 65, security not HIGH/CRITICAL, quote exists, price impact under 5–10%, and at least two independent OnchainOS sources.
3. **Semi-auto execution** — after several dry runs, the agent proposes an exact chain/pair/amount and waits for explicit user confirmation before `swap execute`.
4. **Bot deployment parity** — to match strong public OKX Plugin Store trading skills, package an optional `config.py` + long-running bot loop + trade journal/dashboard. Default must be paper/dry-run and paused; live mode requires explicit config/authorization. See `references/plugin-store-trading-skill-patterns.md`.
5. **Autotrader** — only after wallet funding, position sizing, max daily loss, max open positions, take-profit/stop-loss/trailing/time exits, PnL tracking, trade logs, and fresh pre-swap quote/security checks exist.

Recommended first deployment: run `overnight_bot.py --profile contest-paper` as an active PAPER trading demo, not a passive guard. It should scan, attempt simulated entries when gates pass, require repeated stable quote/roundtrip observations before entry, force exits, and then produce a `session_report.py` markdown report. If paper results are acceptable and the operator explicitly approves real risk, the next rung is `--profile contest-live-micro --live` with tiny caps, one open position, stricter repeated-observation stability, hard exits, close-at-end, and no `--force`. If the operator wants tiny entries but more simultaneous chances, use the approved `--profile contest-live-micro-3 --live`: 1 USDC entries, 3 USDC total exposure, up to 3 open positions, same strict observations/exits/close-at-end, and no `--force`. If the operator explicitly approves a larger but still bounded live budget, use `--profile contest-live-20 --live`: $20 total exposure, up to $4 per entry, max 5 positions, 3+ stable observations, stop-loss/take-profit/trailing/time exits, close-at-end, and no `--force`. If the operator compares us with OKX Plugin Store bots, state plainly that the router now has paper→micro/micro-3/live-20 bot profiles plus a trade journal, while live mode remains separately authorized.

Live-run incident note: if investigating whether a bot "ran", check both current processes **and** `runtime/*/events.jsonl`/`state.json`; a previous live run can leave an open wallet position even when no process is currently running. Long-running/live bot logging must treat stdout as best-effort and must not let `BrokenPipeError` kill monitoring/stop-loss/final-close logic; `scripts/overnight_bot.py` logs authoritative events to `events.jsonl` and ignores stdout broken pipes. For fixed-duration paper tests, pass `--until ""`; otherwise the default `--until 08:00` may roll to the next day and run far longer than the intended `--hours`. When the operator asks to "launch", "let it monitor", or "run until contest end", treat that as a request for a verified long-running LIVE process, not a short profile-default session: use an explicit absolute `--until`, verify PID/runtime files before saying it is running, and install a watchdog/cron restart check unless the operator opts out.

## Live Contest Operator Lessons

Before operating or reporting a LIVE contest bot, read `references/live-contest-operator-lessons.md` for proof-of-trading checks, stale process notification handling, safe risk-size escalation, backend-vs-local PnL reporting, and English-only artifact rules.

## Trading Flow

1. Collect candidates from at least two OnchainOS signal sources.
2. De-duplicate by chain + token contract address.
3. Score each candidate.
4. Run risk filters:
   - liquidity too low;
   - holder concentration too high;
   - sold ratio too high;
   - suspicious bundle/dev/insider concentration;
   - token security risk;
   - no OKX DEX quote;
   - price impact too high;
   - contest-excluded pair.
5. Produce one of these decisions:
   - `CANDIDATE` — good enough for user review;
   - `WATCH` — interesting but not ready;
   - `REJECT` — do not trade now;
   - `BLOCK` — unsafe or invalid.
6. If user asks to execute, re-fetch a fresh quote first.
7. Before submitting a Skill Quality package or calling it demo-ready, run `references/self-test-and-risk-gates.md` end-to-end and regenerate `submission/sample-report.md`.
8. Before live execution, say clearly:
   - digital assets are risky;
   - slippage/volatility can lose money;
   - this is not financial advice;
   - ask for explicit yes/no confirmation.
8. Execute only through `okx-dex-swap` / `onchainos swap execute` after confirmation.
9. Report as broadcast, not guaranteed final on-chain success.

## Scoring Model

The MVP helper uses a transparent score rather than a black-box prediction.

Positive signals:

- smart money / KOL / whale buy signal;
- multiple trigger wallets;
- larger USD signal amount;
- low `soldRatioPercent` after signal;
- high volume and positive inflow;
- enough holders and liquidity;
- healthy buy/sell ratio;
- token appears in multiple independent OnchainOS sources;
- OKX DEX quote available.

Negative signals:

- high sold ratio after signal;
- high top-10 holder concentration;
- low liquidity;
- risk level high or critical;
- dev/bundle/suspicious concentration;
- no route or failed quote;
- high price impact;
- pair is stable/native/wrapped-native excluded for contest volume.

## Contest Mode

For Agentic Trading Contest use these defaults:

- prefer Solana or X Layer;
- prefer quote-token `usdc` unless the user chooses otherwise;
- reject stablecoin ↔ stablecoin pairs;
- reject native ↔ stablecoin pairs such as `SOL/USDC` or `OKB/USDC`;
- reject native ↔ wrapped-native pairs such as `SOL/WSOL` or `OKB/WOKB`;
- show whether each candidate plausibly counts as qualifying volume;
- track `$100` participation and `$1,000` leaderboard thresholds if wallet status is requested.

## Output Format

When presenting scan results to the user, use this format:

```text
OnchainOS Opportunity Router — scan summary
Chain: Solana
Quote: 10 USDC -> candidate token
Mode: paper / quote-only

1. TOKEN / address
   Decision: CANDIDATE / WATCH / REJECT / BLOCK
   Score: 84
   Sources: signal, hot-token
   Why: 3 smart-money/KOL wallets bought; sold ratio low; liquidity ok
   Risks: top10 holders 24%; security LOW; quote ok
   Contest: likely qualifying / not qualifying / unknown
   Next: quote again before live execution
```

For judge reports, include:

- sources queried;
- number of raw candidates;
- number rejected;
- top candidates;
- rejected examples and reasons;
- quote status;
- execution safety gate.

## Safety and Execution Gates

Never execute a live trade from a scan alone.

Before manual single-pair live execution, the user must explicitly confirm the exact pair, chain, and amount. For approved autonomous live profiles, the user must explicitly confirm the profile, budget, chain, max per-entry amount, max exposure, and risk caps before launch (`contest-live-micro` or `contest-live-20`).

If any security scan returns `CRITICAL`, block buys.

If security scan returns `HIGH`, pause and require explicit confirmation before buying.

If quote is older than 10 seconds, re-fetch it before execution.

If quote fails, do not trade.

Before any bot buy, require repeated quote-stable observations unless the user intentionally overrides profile defaults: recent fresh quote + immediate roundtrip samples must meet `--min-observations`, `--max-impact-drift-pct`, and `--max-roundtrip-drift-pct`. This only means the route/quote is stable enough to execute; it does **not** mean the token or chart is stable. Log `candidate_observed`; only after quote stability passes should the bot log `candidate_qualified` and proceed to PAPER/LIVE buy.

Market risk is separate from token security risk. `security_risk=LOW` only means the token scan did not surface a critical security issue; it is not a buy signal. Bot scans should keep `--market-sanity` enabled so fresh low-liquidity pumps (for example age < 4h, liquidity < $50K, large pump, or 5m dump) are capped at `WATCH` with `market_risk=EXTREME` and blocked by `candidate_ok` even when security is LOW and the quote impact looks fine.

For volatile meme-token exits, do not rely on a single stop-loss quote when the loss is only moderately past threshold. Prefer a two-tier stop: soft-stop confirmation with a second fresh executable sell quote after a short delay, plus a deeper hard-stop that exits immediately. While a position is open, use faster monitoring than the scanner loop when possible. See `references/volatile-meme-stop-and-pnl.md`.

If price impact is above 5%, warn prominently and cap the candidate at `WATCH` unless a fresh quote improves.

If price impact is above 10%, default to reject unless the user explicitly overrides.

If sold ratio is very high, or merged risk notes contain high sold-ratio warnings, cap the candidate at `WATCH` even when momentum score is high.

## Common Pitfalls

1. Treating a signal as a buy command. A signal only creates a candidate.
2. Using CoinGecko or social search as the main source. The contest hard requirement is OnchainOS-first.
3. Building only a safety tool. Risk gates are valuable, but the main product must route users toward high-quality OKX DEX swaps.
4. Churning stable/native pairs. Those may not qualify for contest volume and look like low-quality behavior.
5. Saying "swap successful" after broadcast. Say transaction broadcast; final on-chain status is pending until confirmed.
6. Skipping token addresses. Names and symbols can be spoofed; always include contract address.
7. Ignoring OnchainOS CLI freshness. If a quote/source returns `Your OnChainOS CLI version is too old`, keep the candidate quote-failed / non-tradable for that run, then update or verify the CLI before live use.

## Verification Checklist

- [ ] `onchainos` CLI exists and runs.
- [ ] `signal list` works for target chain.
- [ ] `token hot-tokens` works for target chain.
- [ ] Optional `memepump tokens` works when enabled.
- [ ] Optional `leaderboard list` works when enabled and is capped internally.
- [ ] Script outputs ranked candidates.
- [ ] Script can produce a markdown report.
- [ ] Quote mode is read-only and does not broadcast.
- [ ] Live execution requires separate explicit user confirmation.
