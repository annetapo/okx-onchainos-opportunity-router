# Test Results — OnchainOS Opportunity Router

Updated: 2026-05-21T16:54:21Z
Mode: safe / quote-only verification plus historical micro-live evidence
Live trades in this verification run: none
Transaction broadcast in this verification run: none

## Verdict

PASS for Skill Quality submission readiness.

This package demonstrates an OnchainOS-first trading-agent workflow, not a passive scanner:

OnchainOS sources → ranked candidates → risk gates → fresh quote → immediate roundtrip check → repeated stable observations → PAPER/LIVE entry → automatic exit/fail-safe → session report.

It does not claim guaranteed profit. PnL/live trading remains a separate risk track.

## Tests performed

### 1. Python syntax check

Command:

```bash
python3 -m py_compile scripts/opportunity_router.py scripts/overnight_bot.py scripts/session_report.py scripts/okx_contest_notifier.py scripts/notify_telegram.py
```

Result: PASS.

### 2. Unit/regression tests

Command:

```bash
python3 -m unittest discover -s tests -v
```

Result: PASS — `37 unittest tests passed`.

Covered safety/regression areas:

- approved live profiles and live hard caps;
- positive numeric argument validation;
- safe runtime session names;
- no `--force` swap execution path;
- repeated observation entry stability gate;
- token balance/state reconciliation before closing live positions;
- soft-stop confirmation and recovery handling;
- hard-stop confirmation before sell after the post-review fix;
- compact operator notification formatting;
- session report generation;
- live buy amount-source regression: readable wallet delta is authoritative over raw/base-unit execute `toAmount`.

### 3. Quote-only judge report

Command:

```bash
python3 scripts/opportunity_router.py report   --chain solana   --include-memepump   --include-leaderboard   --leaderboard-wallet-rows 5   --leaderboard-tokens-per-wallet 1   --amount 10   --limit 8   --quote-top 5   --security-scan   --out submission/sample-report.md
```

Result: PASS — report generated, OnchainOS sources queried, OKX DEX quotes checked, no swap execution.

### 4. Historical live trading evidence

Latest useful LIVE evidence file: `submission/live-session-report.md`.

Summary from `contest-live-100-softstop-20260521-112504`:

- Mode: LIVE.
- Scan cycles: 241.
- Raw candidates seen: 2892.
- Qualified candidates: 8.
- Live buy selections: 8.
- Opened positions: 6.
- Closed positions: 6.
- Estimated realized PnL: `-2.2766 USDC`.
- Evidence includes buy/sell tx-backed events, execution failures, take-profit, stop/hard-stop exits, blocked candidates, and skipped candidates.

This live evidence is included as proof that the Skill runs a real trading ladder. It is not presented as profitable-alpha evidence.

### 5. Post-review hard-stop fix

Review of the LIVE session showed a real issue: several positions were closed by `hard_stop` after one sell quote roughly 46–60 seconds after opening.

Fix applied before this archive:

- hard-stop now enters a confirmation path, just like soft-stop;
- the bot logs `hard_stop_pending`;
- waits `--soft-stop-confirm-delay-sec`;
- re-quotes the exit;
- only sells as `hard_stop_confirmed` if the confirmed quote is still below the hard-stop threshold;
- if the quote recovers, the position stays open and logs `hard_stop_recovered`;
- regression tests were added for both confirmed hard-stop and recovered hard-stop cases.

### 6. Live wallet amount-source regression

A live execution edge case can expose `toAmount` as a raw/base-unit integer while the wallet balance is already readable. The current implementation treats wallet balance delta as authoritative so position sizing stays in human-readable token units.

Current safeguards:

- live buy accounting treats the wallet as authoritative;
- if `post_buy_balance - pre_buy_balance` is positive, that readable wallet delta is recorded as the position size;
- execute JSON `toAmount` is only a fallback when wallet delta is unavailable;
- the bot logs `amount_source` in `position_amount_accounted` for auditability;
- regression test added: raw execute `toAmount=68273905843` plus readable wallet delta `68263.399354` must record `68263.399354`.

### 7. Secret/language/package checks

- Secret-pattern scan: PASS on the public archive contents.
- Cyrillic/non-English scan: PASS on the public archive contents.
- Runtime/wallet/env files: excluded from public archive.
- `__pycache__`, `.pytest_cache`, `paper-trades`, and live runtime logs: excluded.

## Final status

Skill Quality: GO.

Live/PnL contest trading: separate risk decision; do not infer profitability from this package.
