# PEEP handoff — start a new chat from here

Last updated: 2026-12-06 (S1-R round 2 fixes + owner round-2 decisions applied; independent review running).
Paste this file's link into a new chat and say "continue from the handoff".

## 1. What PEEP is and who does what

- PEEP = Power Electronics Engineering Platform. Repo: `fuelboxgpt/peep-platform`.
- Goal: Stages S0–S9 done by 4 Jan 2027.
- **Claude (author)** writes code, tests and task records on a branch.
- **Independent Claude reviewer** (a separate agent with no memory of the authoring) reviews every task.
- **Codex** reviews once per stage (one full S1 review, one full S2 review).
- **Parvez (owner)** answers decisions and merges each GitHub pull request. Only the owner approves.

## 2. Plain labels (use these when talking to the owner)

| Code in files | Plain label | Meaning |
|---|---|---|
| S0 … S9 | Stage | A big step of the roadmap (S1 = data model and revisions, S2 = first web UI …) |
| CL-xx, GD-xx, UI-xx | Build task | One piece of work = one branch = one pull request |
| GA … GF | Checkpoint | A gate the project must pass before the next stage |
| GC-xx | Checkpoint question | One condition inside a checkpoint |
| OD-xx, OD-TEN-x | Your decision | An open design choice only the owner can settle |
| N-xx | My proposal | Something Claude decided while building; needs owner OK |
| PR-S1-xxx | Review finding | A defect a reviewer found |
| DR-xxx | Decision record | The written, approved decision (docs/adr/) |
| IN-xx | Real-world input | Data from outside (datasheets, standards) we must not invent |

## 3. Where to find reviews and fixes

For every build task there is a folder `tasks/<TASK>/`:
- `PREREVIEW_claude_rN.md` / `REVIEW_*_rN.md` — what a reviewer found (round N).
- `RESPONSE_rN.md` / `RESULT_rN.md` — what Claude fixed and how, plus the 5-point self-check.
- `DECISIONS.md` — the owner's answers, word for word.
Links: `https://github.com/fuelboxgpt/peep-platform/tree/<branch>/tasks/<TASK>`.
The dashboard "Reviews" table lists every round and its verdict.

## 4. Current state (2026-12-06)

| Item | State |
|---|---|
| main | b631ace — S0 and S1 build tasks CL-01…CL-11e merged |
| `task/owner-decisions-2026-12-05` | Pushed, **waiting for owner merge** (GC-07, OD-TEN-4, review strategy, self-check) |
| `task/S1-R` (stacked on the above) | Round 1 + round 2 fixes, WP3/WP4A module ports (migration 0007), gate-port rule; 702 tests pass |
| S1-R review | Round 2 = REWORK_REQUIRED (`tasks/S1/REVIEW_claude_r2.md`), fixed in `tasks/S1/RESULT_r2.md`; round 3 confirmation running |
| Waiting for owner | N-96 (general port-coverage rule); confirm decision times / GC-07 record. (N-90…N-95, PR-S1-104, gate ports, E.8 decided 2026-12-06) |

Merge order: owner-decisions branch first, then S1-R.
- https://github.com/fuelboxgpt/peep-platform/compare/main...task/owner-decisions-2026-12-05
- https://github.com/fuelboxgpt/peep-platform/compare/main...task/S1-R

## 5. Next steps, in order (no new task until the owner agrees)

1. Independent review of the latest S1-R commit → fix if needed → owner OK on N-96 and decision times.
2. Owner merges both branches.
3. One full S1 Codex review (prompt to be given to the owner).
4. Then: CL-04b (include N-40 deviation), GD-01; then S2: CL-07b, UI-01, OD-TEN-1/2 decisions.

## 6. Process per build task

1. Branch from the previous branch (stacked).
2. Build + tests (`pytest -q` must pass).
3. Author self-check (5 points): requirements vs sources; claims vs code line by line;
   tests through the real public path; owner decisions word for word; defect classes swept codebase-wide.
4. Independent Claude review → fix → re-review until ACCEPT.
5. Owner decisions via question card → `DECISIONS.md`.
6. Owner merges the pull request. Codex once per stage.

## 7. Running tests locally

```
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pg/data -o '-k /tmp/pg -p 5544' -l /tmp/pg/log start -w"
PEEP_TEST_DSN="host=/tmp/pg port=5544 user=postgres dbname=postgres" PEEP_REQUIRE_DB=1 python3 -m pytest -q
```
Reviewer clones need `PYTHONPATH=<clone>/src`.

## 8. Dashboard

- https://claude.ai/artifact/VFLfcZ4Kb7UVQu3Aw6zmYn (slug e4c06a29-fd19-4f31-ac44-bce4c84bcc9b), source in `/home/claude/peep-dashboard/status.py`.
- Data lives in datasets `tasks, decisions, gates, graph, phases, reviews, blockers`.
  **The page reads `datasets/<id>.source.url`** — upload new JSON, then set `source.url` only after the upload returns.
- Page `files/index.html`: anything filled from data must be a `data-draw` element filled inside `dash.draw`.
- Graph menus: **Show** = "Whole roadmap, S0 to S9" (default) / "S0–S1 in detail" / "Everything not done yet" /
  "Your decisions and inputs, and what they unblock" / "Phase Sx only"; **Focus** = pick one item to see everything
  it needs (upstream) and everything waiting on it (downstream).

## 9. Standing owner instructions

- Give full prompts for other tools; don't instruct the owner to write them.
- Always give full merge steps and links.
- Ask decisions explicitly, with plain explanation, impact and steps.
- Explain terms plainly. Finish current tasks before starting new ones.
- Never invent manufacturer/standard data (label FIXTURE). UNKNOWN is never defaulted.
- Never force-push or rewrite history. Never paste tokens.
- Update this handoff after every major step.

## 10. Notes

- Migration 0006's data-present guard needs a migration login that bypasses RLS (superuser/BYPASSRLS).
