# Public Repository Manifest

Updated: 2026-05-21T17:18:46Z

## Files
- `.gitignore` — 154 bytes — sha256 `9dc00e18f422`
- `README.md` — 4557 bytes — sha256 `422a0f526561`
- `SKILL.md` — 28948 bytes — sha256 `810adf7cbf84`
- `scripts/notify_telegram.py` — 1759 bytes — sha256 `2d626861778c`
- `scripts/okx_contest_notifier.py` — 11339 bytes — sha256 `6e5ce9e00205`
- `scripts/opportunity_router.py` — 43941 bytes — sha256 `8368627ba93c`
- `scripts/overnight_bot.py` — 83012 bytes — sha256 `13f01b97728f`
- `scripts/session_report.py` — 8991 bytes — sha256 `6bf3ca17ad01`
- `submission/DEMO.md` — 3376 bytes — sha256 `96a067338956`
- `submission/FORM_ANSWERS.md` — 3044 bytes — sha256 `8c8f58aeaedc`
- `submission/NOTIFICATIONS.md` — 1724 bytes — sha256 `37374e1328fc`
- `submission/README.md` — 4557 bytes — sha256 `422a0f526561`
- `submission/SUBMISSION.md` — 4702 bytes — sha256 `a473df755b38`
- `submission/SUBMISSION_READY.md` — 2979 bytes — sha256 `0dbb0611704a`
- `submission/TEST_RESULTS.md` — 4645 bytes — sha256 `0040aadb93d7`
- `submission/current-runner-stopped-report.md` — 1965 bytes — sha256 `84af82641042`
- `submission/live-session-report.md` — 5008 bytes — sha256 `69fc1b69d1b8`
- `submission/micro-live-current-report.md` — 5008 bytes — sha256 `69fc1b69d1b8`
- `submission/sample-report.md` — 7634 bytes — sha256 `c3a9ec9abcad`
- `submission/session-report.md` — 2117 bytes — sha256 `299283a37a4a`
- `tests/__init__.py` — 0 bytes — sha256 `e3b0c44298fc`
- `tests/test_notifications.py` — 2056 bytes — sha256 `b461104a110c`
- `tests/test_overnight_bot_profiles.py` — 34453 bytes — sha256 `40254c83df1e`
- `tests/test_session_report.py` — 3367 bytes — sha256 `79b06b8da826`

## Verification
- Public repository contents are English-only for judge-facing artifacts.
- Secret-pattern scan passed before push.
- Runtime logs, wallet/session/env files, caches, local references, and paper-trades are excluded.
- Python scripts compile in the source tree.
- Unit/regression tests are included in `tests/` and passed: `37 unittest tests passed`.
- Live buy position sizing uses readable wallet delta as the authoritative amount source; raw/base-unit execute `toAmount` is only fallback and `amount_source` is logged.
