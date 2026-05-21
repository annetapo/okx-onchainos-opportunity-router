# Agentic Trading Session Report

Session: `contest-live-100-softstop-20260521-112504`
Window: 2026-05-21T04:25:04+00:00 → 2026-05-21T07:59:11+00:00
Mode: LIVE

## Trading ladder summary
SCAN → WATCH/REJECT → QUALIFY → PAPER/LIVE → EXIT → MICRO_READY
- Scan cycles: 241
- Raw candidates seen: 2892
- Repeated entry observations: 18
- Qualified candidates: 8
- Candidate skips: 2809
- Pre-buy gate blocks: 25
- Paper/live buy selections: 8
- Opened positions: 6
- Position marks: 8
- Closed positions: 6
- Micro-ready candidates: 0
- Estimated realized PnL: -2.2766 USDC

## Why trades were blocked
- candidate_skip `decision WATCH`: 1529
- candidate_skip `decision REJECT`: 993
- candidate_skip `already traded this session`: 153
- candidate_skip `score 51.0 below min 60.0`: 81
- candidate_skip `buy failed earlier this session`: 18
- candidate_skip `score 52.0 below min 60.0`: 14
- candidate_skip `score 55.0 below min 60.0`: 12
- candidate_skip `impact 4.01%`: 2
- buy_gate_block `fresh_impact`: 12
- buy_gate_block `observation_stability`: 10
- buy_gate_block `roundtrip_loss`: 3

## Recent blocked / skipped examples
- Kurumi `2t6o75…Qspump` — observation_stability, needs 2 observations, has 1
- Kurumi `2t6o75…Qspump` — fresh_impact, impact 14.77%
- Kurumi `2t6o75…Qspump` — fresh_impact, impact 11.78%
- DHA `V5g6kX…AQpump` — roundtrip_loss, roundtrip -3.36%
- DHA `V5g6kX…AQpump` — fresh_impact, impact 10.18%
- DHA `V5g6kX…AQpump` — roundtrip_loss, roundtrip -3.34%
- DHA `V5g6kX…AQpump` — observation_stability, needs 2 observations, has 1
- DHA `V5g6kX…AQpump` — observation_stability, impact drift 3.35% > max 3.00%
- Tobi `9KCtxS…fNpump` — fresh_impact, impact 28.24%
- ICM `HRwo5G…pjpump` — observation_stability, needs 2 observations, has 1

## Qualified candidates
- PERPAD `C4AYNM…HUz5Ak`: observations 2, impact drift 0.38%, roundtrip drift 1.32%
- NEXF `FJ92Ho…YDpump`: observations 2, impact drift 1.42%, roundtrip drift 0.00%
- Pain `D7Jzuy…wxpump`: observations 2, impact drift 1.47%, roundtrip drift 0.02%
- tip `EtcnHo…DZpump`: observations 2, impact drift 0.77%, roundtrip drift 0.23%
- ser `EwwHLq…EZpump`: observations 2, impact drift 0.03%, roundtrip drift 0.30%
- Kurumi `2t6o75…Qspump`: observations 2, impact drift 0.68%, roundtrip drift 0.52%
- DHA `V5g6kX…AQpump`: observations 3, impact drift 2.81%, roundtrip drift 2.81%
- ICM `HRwo5G…pjpump`: observations 2, impact drift 2.58%, roundtrip drift 1.08%

## Trade decisions and executions
- BUY_SELECTED PERPAD `C4AYNM…HUz5Ak`: 10.0000 USDC, impact 0.50%, roundtrip -2.57%
- BUY_SELECTED NEXF `FJ92Ho…YDpump`: 10.0000 USDC, impact 3.96%, roundtrip -2.77%
- BUY_SELECTED Pain `D7Jzuy…wxpump`: 10.0000 USDC, impact 1.91%, roundtrip -2.27%
- BUY_SELECTED tip `EtcnHo…DZpump`: 10.0000 USDC, impact 2.54%, roundtrip -2.59%
- BUY_SELECTED ser `EwwHLq…EZpump`: 10.0000 USDC, impact 2.89%, roundtrip -2.30%
- BUY_SELECTED Kurumi `2t6o75…Qspump`: 10.0000 USDC, impact 3.31%, roundtrip -2.17%
- BUY_SELECTED DHA `V5g6kX…AQpump`: 10.0000 USDC, impact 1.04%, roundtrip 0.22%
- BUY_SELECTED ICM `HRwo5G…pjpump`: 10.0000 USDC, impact 1.20%, roundtrip -2.51%
- OPENED PERPAD `C4AYNM…HUz5Ak`: 10.0000 USDC
- OPENED NEXF `FJ92Ho…YDpump`: 10.0000 USDC
- OPENED Pain `D7Jzuy…wxpump`: 10.0000 USDC
- OPENED Kurumi `2t6o75…Qspump`: 10.0000 USDC
- OPENED DHA `V5g6kX…AQpump`: 10.0000 USDC
- OPENED ICM `HRwo5G…pjpump`: 10.0000 USDC
- FAILED execution: buy, transaction simulation failed: InstructionError[3]: {"Custom":1}
- FAILED execution: buy, transaction simulation failed: {"InsufficientFundsForRent":{"account_index":0}}
- FAILED execution: stop_loss_confirmed, transaction simulation failed: Min return not reached.
- CLOSE PERPAD `C4AYNM…HUz5Ak`: reason take_profit, PnL +6.2858 USDC (+62.86%)
- CLOSE NEXF `FJ92Ho…YDpump`: reason hard_stop, PnL -2.0311 USDC (-20.31%)
- CLOSE Pain `D7Jzuy…wxpump`: reason hard_stop, PnL -1.0798 USDC (-10.80%)
- CLOSE Kurumi `2t6o75…Qspump`: reason hard_stop, PnL -1.3656 USDC (-13.66%)
- CLOSE DHA `V5g6kX…AQpump`: reason hard_stop, PnL -2.6640 USDC (-26.64%)
- CLOSE ICM `HRwo5G…pjpump`: reason hard_stop, PnL -1.4221 USDC (-14.22%)

## Micro-ready candidates
- none yet — paper exits must be profitable before micro-live escalation

## Errors
- live_execute_failed: transaction simulation failed: InstructionError[3]: {"Custom":1}
- live_execute_failed: transaction simulation failed: {"InsufficientFundsForRent":{"account_index":0}}
- live_execute_failed: transaction simulation failed: Min return not reached.

## Contest positioning
This is an active paper→live trading agent workflow, not a passive scanner: it scans OnchainOS signals, attempts paper/live entries when gates pass, forces exits, and produces an auditable trade journal.
Live mode remains separately gated by explicit `--live` authorization and approved hard-capped profiles: `contest-live-micro` or `contest-live-20`.
