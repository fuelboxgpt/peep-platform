# PH-05-STAGE-R1-FIX1 — status

- Step: shared tests written (K1–K6 and the Minors' tests); build next
- Last update: 2026-12-18 01:45 IST (cloud session)
- Tests run: ruff (pass); shared tests before the fix: `13 failed, 8 passed` (K1–K4, FND-008, FND-012 fail; the six
  planted-defect tests pass on the correct code); `ui` vitest `2 failed | 48 passed` (K5); e2e `ui/e2e/ph05.spec.ts`
  against a local stack of the old code: Mode A and Mode B pass, SEooC (K5) fails at the assumptions card
- Blockers: Docker Hub is not reachable from this workspace, so the stack runs as two local API processes (N-01)
- Next: migration 0031, service and UI changes, records; then pre-hand-over checks
