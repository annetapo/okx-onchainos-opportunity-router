# Agentic Trading Session Report

Session: `contest-paper-v3b-20260516-122902`
Window: 2026-05-16T05:29:02+00:00 → 2026-05-16T05:36:15+00:00
Mode: PAPER

## Trading ladder summary
SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT → MICRO_READY
- Scan cycles: 7
- Raw candidates seen: 56
- Repeated entry observations: 2
- Qualified candidates: 1
- Candidate skips: 47
- Pre-buy gate blocks: 1
- Paper/live buy selections: 1
- Opened positions: 1
- Position marks: 1
- Closed positions: 1
- Micro-ready candidates: 1
- Estimated realized PnL: +0.1842 USDC

## Why trades were blocked
- candidate_skip `decision WATCH`: 30
- candidate_skip `decision REJECT`: 13
- candidate_skip `already traded this session`: 3
- candidate_skip `impact 4.51%`: 1
- buy_gate_block `observation_stability`: 1

## Recent blocked / skipped examples
- MEMELON `BaGxfK…Ptf7DK` — decision REJECT
- GAPLA `3y3X6B…Jhpump` — impact 4.51%
- Wish `2ssMot…SHpump` — decision WATCH
- BabyElon `AncN5j…k7pump` — decision WATCH
- Jim `BnK8Qg…kRpump` — decision WATCH
- CANNIBAL `J45BdF…Nepump` — decision WATCH
- TROLL `5UUH9R…TBhgH2` — decision WATCH
- WORLDCUP `33eum8…T5pump` — decision REJECT
- MEMELON `BaGxfK…Ptf7DK` — decision REJECT
- GAPLA `3y3X6B…Jhpump` — observation_stability, needs 2 observations, has 1

## Qualified candidates
- GAPLA `3y3X6B…Jhpump`: observations 2, impact drift 0.83%, roundtrip drift 0.15%

## Trades
- BUY GAPLA `3y3X6B…Jhpump`: 3.0000 USDC, impact 1.86%, roundtrip -2.53%
- CLOSE GAPLA `3y3X6B…Jhpump`: reason take_profit, PnL +0.1842 USDC (+6.14%)

## Micro-ready candidates
- GAPLA `3y3X6B…Jhpump`: PnL +0.1842 USDC (+6.14%), reason profitable_paper_exit

## Errors
- none

## Contest positioning
This is an active paper→live trading agent workflow, not a passive scanner: it scans OnchainOS signals, attempts paper/live entries when gates pass, forces exits, and produces an auditable trade journal.
Live mode remains separately gated by explicit `--live` authorization and approved hard-capped profiles: `contest-live-micro` or `contest-live-20`.
