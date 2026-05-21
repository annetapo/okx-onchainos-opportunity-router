# Agentic Trading Session Report

Session: `contest-live-100-runnerfix-20260521-150016`
Window: 2026-05-21T08:00:16+00:00 → 2026-05-21T08:12:09+00:00
Mode: LIVE

## Trading ladder summary
SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT → MICRO_READY
- Scan cycles: 12
- Raw candidates seen: 144
- Repeated entry observations: 1
- Qualified candidates: 0
- Candidate skips: 143
- Pre-buy gate blocks: 1
- Paper/live buy selections: 0
- Opened positions: 0
- Position marks: 0
- Closed positions: 0
- Micro-ready candidates: 0
- Estimated realized PnL: +0.0000 USDC

## Why trades were blocked
- candidate_skip `decision REJECT`: 75
- candidate_skip `decision WATCH`: 49
- candidate_skip `score 51.0 below min 60.0`: 19
- buy_gate_block `observation_stability`: 1

## Recent blocked / skipped examples
- PERPAD `C4AYNM…HUz5Ak` — score 51.0 below min 60.0
- GOOBY `6EW2c3…xYpump` — score 51.0 below min 60.0
- VIRL `BiywH8…sypump` — decision WATCH
- RKC `7HgfXf…3Apump` — decision REJECT
- BURNIE `CGEDT9…7Spump` — decision REJECT
- WORLDCUP `33eum8…T5pump` — decision REJECT
- BULL `3TYgKw…Hspump` — decision REJECT
- HYPE `98sMhv…FNMh5g` — decision REJECT
- PUMP `pumpCm…7H9Dfn` — decision REJECT
- PERPAD `C4AYNM…HUz5Ak` — observation_stability, needs 2 observations, has 1

## Qualified candidates
- none

## Trade decisions and executions
- No simulated/live buy decisions passed all gates in this session yet.

## Micro-ready candidates
- none yet — paper exits must be profitable before micro-live escalation

## Errors
- none

## Contest positioning
This is an active paper→live trading agent workflow, not a passive scanner: it scans OnchainOS signals, attempts paper/live entries when gates pass, forces exits, and produces an auditable trade journal.
Live mode remains separately gated by explicit `--live` authorization and approved hard-capped profiles: `contest-live-micro` or `contest-live-20`.
