# PH-05-STAGE-R1-FIX1 — status

- Step: fix round r2 (after task review r2): tests written first for PR-007 and PR-008; they fail before the build
  (no pull request opened)
- Last update: 2026-12-18 03:50 IST (cloud session)
- Done: owner answers after review r2 recorded (cfb4f8c); route tests `test_pr007_*` (2) fail with
  `KeyError: 'needed_for_release'`; vitest PR-007 / PR-008 cases: 4 fail, 77 pass
- Tests run: ruff pass; `test_ph05_stage_r1_fix1.py -k pr007` 2 failed (by design, before the build); vitest as above
- Blockers: Docker Hub not reachable here — the CI `stack` job runs only in CI
- Next: build `ApprovalOut.needed_for_release` (N-16), the page marks from it, PR-006 OI row; checks; RESULT_r3.md
