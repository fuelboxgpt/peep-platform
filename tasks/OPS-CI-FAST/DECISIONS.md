# OPS-CI-FAST — owner decisions

Asked on one question card (chat, 2026-12-13). Questions as written in `PROPOSAL.md` §4. Owner words, 2026-12-13
01:33 IST: "I accept all recommended (a) options on both cards: OPS-CI-FAST: Q1 = a, Q2 = a, Q3 = a"; and "Build
`OPS-CI-FAST` first (or in parallel) so that records-only PRs and parallel CI tests take effect immediately."

| Q | Owner answer (2026-12-13) | What is built |
|---|---|---|
| Q1 | **(a)** | records-only PRs run the 4-second contract + golden check and the dashboard generator; full suite, GD-01 spike, `ui` and `stack` skipped; records list widened to `tools/dashboard/`, any `*.md`, `*.svg` under `tasks/`/`docs/` |
| Q2 | **(a)** | `pytest -n auto` (pytest-xdist) in `ci / test` on the standard runner; cluster roles created once before workers migrate |
| Q3 | **(a)** | `CLAUDE.md` rule: full `pytest -q` before every commit that touches anything outside the records list; a records-only commit runs `pytest -q tests/contracts tests/golden` + `python3 tools/dashboard/status.py <tmp>` instead and says so in the message; recorded as DR-087 |

Proposals the builder makes while building (N-xx) are added below and asked on a card at the end of the task.
