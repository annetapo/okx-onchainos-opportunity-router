# Submission Manifest — Lean Public Upload

This lean archive contains only the runnable skill, scripts, judge-facing quickstart/evidence, and verification summary.

Excluded intentionally: form-answer draft, duplicate submission narrative, duplicate session-report copy, raw runtime logs/state, tests, references, caches, wallet/session/env files.

Generic `~/.hermes/...` install/run examples remain in `SKILL.md` by design; no absolute local user paths are included.

## Included files

- `SKILL.md` — 28494 bytes — sha256 `010b3accc9c87171`
- `scripts/opportunity_router.py` — 43941 bytes — sha256 `8368627ba93c4071`
- `scripts/overnight_bot.py` — 82599 bytes — sha256 `bade5b508ab7ace8`
- `scripts/okx_contest_notifier.py` — 10718 bytes — sha256 `32483ec1a478f6ef`
- `scripts/session_report.py` — 8991 bytes — sha256 `6bf3ca17ad01514d`
- `scripts/notify_telegram.py` — 1759 bytes — sha256 `2d626861778cce21`
- `submission/README.md` — 4557 bytes — sha256 `422a0f526561e8c0`
- `submission/DEMO.md` — 3376 bytes — sha256 `96a067338956036d`
- `submission/NOTIFICATIONS.md` — 1724 bytes — sha256 `37374e1328fc7a96`
- `submission/SUBMISSION_READY.md` — 2979 bytes — sha256 `0dbb0611704ad3fe`
- `submission/TEST_RESULTS.md` — 3734 bytes — sha256 `8ece5b8e7ba2a97f`
- `submission/sample-report.md` — 7634 bytes — sha256 `c3a9ec9abcadf5b4`
- `submission/live-session-report.md` — 5008 bytes — sha256 `69fc1b69d1b812a6`
- `submission/micro-live-current-report.md` — 5008 bytes — sha256 `69fc1b69d1b812a6`
- `submission/current-runner-stopped-report.md` — 1965 bytes — sha256 `84af8264104258f8`

## Verification

- Tests: `python3 -m pytest -q` → 36 passed, 42 subtests passed.
- Public scan: no real API keys, wallet secrets, private keys, raw runtime logs, absolute local user paths, `runtime/`, `tests/`, `references/`, `__pycache__`, `.pytest_cache`, or paper-trade folders included.
- Positioning: OnchainOS-first Agentic Wallet trading agent with guarded paper-to-live execution, not guaranteed-profit claims.

