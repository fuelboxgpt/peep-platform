# RESPONSE_r2 — answers to REV-WP-05-002-STANDARDS-R2 (fix round 2)

Author side, branch `task/WT-2-STANDARDS`, after the pull of review commit `30dc540`. I did not edit the review.
Owner answer A-20 (`tasks/PH-05/OWNER-ANSWERS-R1.md`, pull request #88; not yet readable on this branch, cited from the
coordinating session's message) allows the `.dockerignore` edit. Nothing here is an approval.

| Finding | Severity | Answer | Where |
|---|---|---|---|
| FND-012 | Blocker | Fixed. `.dockerignore` re-includes `!packages/standards` after `packages/*`. The Dockerfile test now also reads `.dockerignore` and fails when the folder is excluded (checked: with the line removed the test fails). The real proof is the CI `stack` job on #85, which must go green; I did not run `docker compose` locally | `.dockerignore`; `tests/contracts/test_wp05_002_standard_packages.py` |
| FND-007 | Minor | Closes with FND-012 (the image now gets the files; CI `stack` confirms). `--prepare` still does not publish the standards (OP-5) | as above |
| FND-013 | Minor | Fixed. ASIL D `source_ref` now points at `tasks/PH-05/STAGE_PLAN.md:32` and uses the same wording as B and C for the unchecked licensed text. Values unchanged (99 / 90 / 10, `OWNER_STATED`). Pinned `iso26262` hash updated in the same commit; version stays 1.0.0 (not published) | `packages/standards/iso26262.v2018.json:188`; `SHIPPED_CONTENT_HASH` |
| FND-014 | Minor | Not mine, for the coordinating records session: register rows for WT2-Q1, WT2-Q2 and A-07 to A-10 in `register_data.py` on `dev/PH-05`, and the stale review path `tasks/WP-05-002/REV-WP-05-002-R1.md` in OWNER-ANSWERS-R1 line 7. Nothing changed on this branch | — |
| FND-015 | Minor | Fixed. The SYSTEM-row test uses the `private_database` fixture and builds its own stack; trigger toggling and cleanup removed | `tests/db/test_wp05_002_standards_api.py` |

## Tests run

Windows, `PYTHONPATH=src`, throwaway `postgres:16` (own container, removed afterwards):

| Command | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| `pytest -q tests/contracts/test_wp05_002_standard_packages.py tests/db/test_wp05_002_standards_api.py` | 25 passed |
| same contract file with the `.dockerignore` line removed | 1 failed, 20 passed |
| Full suite | not run locally; CI on the pull request (ADR-091) |
