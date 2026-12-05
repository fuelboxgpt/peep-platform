# PEEP handoff — start a new chat from here

Last updated: 2026-12-06 03:40 IST (S1-R merged to main, PR #13, 3d01cc9). Nothing else in progress.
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
| main | 3d01cc9 — S0, S1 (CL-01…CL-11e) and the S1 rework S1-R merged (PR #12 owner decisions, PR #13 S1-R) |
| Open branches | None in progress |
| Tests | 709 pass on S1-R head (`PEEP_REQUIRE_DB=1 pytest -q`) |
| Waiting for owner | Merge PR `task/S1-records` (decision times, GC-07 record, stage-end Codex loop). Nothing else |

## 5. Next steps, in order (no new task until the owner agrees)

1. Owner opens a new chat and says "continue from the PEEP handoff".
2. Claude gives the owner ONE full prompt for the Codex full-S1 review (phase review; scope = everything on main for
   S0–S1 incl. S1-R; Codex writes `tasks/S1/REVIEW_codex_r1.md`), with step-by-step instructions where to paste it.
3. Fix Codex findings → self-check → independent Claude check → owner merges.
4. (Done 2026-12-06: decision times and GC-07 record corrected in `task/S1-records`.)
5. Then, only after the owner agrees: CL-04b (include the N-40 deviation), GD-01; then S2 (CL-07b, UI-01,
   OD-TEN-1/2 decisions by question card).
6. Dashboard: refresh datasets for the merged S1-R state (remember `source.url`).

## 6. Process per build task

1. Branch from the previous branch (stacked).
2. Build + tests (`pytest -q` must pass).
3. Author self-check (5 points): requirements vs sources; claims vs code line by line;
   tests through the real public path; owner decisions word for word; defect classes swept codebase-wide.
4. Independent Claude review → fix → re-review until ACCEPT.
5. Owner decisions via question card → `DECISIONS.md`.
6. Owner merges the pull request. Codex once per stage; if it finds defects: fix branch → self-check → independent
   Claude check → owner merge → Codex re-checks the fixed findings (max 3 rounds, then the owner decides).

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
- Give specific instructions with detailed steps every time.

## 10. Notes

- Migration 0006's data-present guard needs a migration login that bypasses RLS (superuser/BYPASSRLS).
