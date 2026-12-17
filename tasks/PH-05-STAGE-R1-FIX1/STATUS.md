# PH-05-STAGE-R1-FIX1 — status

- Step: fix round r2 (after task review r2) done; RESULT_r3.md written; ready for the focused independent check of
  PR-006, PR-007, PR-008 (no pull request opened)
- Last update: 2026-12-18 04:35 IST (cloud session)
- Done: PR-007 `ApprovalOut.needed_for_release` from the gate's rule, mark only where needed (N-16, RC-208, ADR-092
  note); PR-008 tests (3 reviewer plants KILLED); PR-006 known limit OI-223; N-17 owner question (not built)
- Tests run (code `f69cf01`): ruff pass; openapi up to date; PH-05 DB/API + contracts + golden + hardening + s1_rework
  `1641 passed, 9 skipped`; heads ['0031']; registers 513 rows, no duplicates; ui `212 passed`, tsc, eslint, build;
  e2e all specs `8 passed`; 19 planted defects all KILLED
- Blockers: Docker Hub not reachable here — the CI `stack` job runs only in CI
- Next: focused independent check; owner answer on N-17; then the pull request into dev/PH-05
