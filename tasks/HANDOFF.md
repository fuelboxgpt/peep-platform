# PEEP handoff — start a new chat from here

Last updated: 2026-12-06, at the commit that writes this line (S2-entry reviews r1+r2 answered, ready for the owner's merge; CL-04b built and under independent review; GD-01 and CL-07b being built).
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
| PR-S1-xxx, PR-S1CX-xxx | Review finding | A defect the independent Claude reviewer found |
| CX-S1-D-xxx | Codex finding | A defect Codex found in the stage review |
| DR-xxx | Decision record | The written, approved decision (docs/adr/) |
| RC-xxx | Reconciliation / erratum row | Appendix A: how a source statement was treated, incl. corrections to Rev 3.0 text |
| IN-xx | Real-world input | Data from outside (datasheets, standards) we must not invent |

## 3. Where to find reviews and fixes

For every build task there is a folder `tasks/<TASK>/`:
- `PREREVIEW_claude_rN.md` / `REVIEW_*_rN.md` — what a reviewer found (round N).
- `RESPONSE_rN.md` / `RESULT_rN.md` — what Claude fixed and how, plus the 5-point self-check.
- `DECISIONS.md` — the owner's answers, word for word.
Links: `https://github.com/fuelboxgpt/peep-platform/tree/<branch>/tasks/<TASK>`.
The dashboard "Reviews" table lists every round and its verdict.

## 4. Current state (2026-12-06 evening)

| Item | State |
|---|---|
| main | PR #17 (Codex S1 review r2, ACCEPT) merged 18:45 IST on top of 0fb19d2. **S1 stage checkpoint passed.** |
| `task/S2-entry` (from main) | OD-TEN-1/2, DR-051 (React, N.2 routes, passkey in UI-01, install key + launcher), errata RC-062/080/081; OD-12 PE designer; OD-LIB-1, DR-015, DR-035, DR-036, OI-041 deferred; dashboard generator; S2 plan rev 0.2 APPROVED. Independent review r1 REWORK → r2 ACCEPT_WITH_OBSERVATIONS → fixes (RESULT_r2). **Ready for the owner's merge (first in order)** |
| `task/CL-04b` (from main) | Built (ef5ccbf, CI green, 824 tests): WP4A change sheet CS-001 (W-01…W-19, C-01…C-08) with tests, D-16 corrections, errata RC-063…068, p.187 build checked. Independent review running. Owner answered its OQ-1…4 (canonical path values later; follow-up task for lost capabilities; DR-002 correction note; RC-063 approved; D-07/D-16 close on merge) — to be recorded on its branch after the review |
| `task/GD-01` (from main) | Packet APPROVED: K3 must match exactly, must-pass gates then compare, CEL screening of 3 libraries, spikes/gd01 on main with CI, structural functions included, winner seeds S2. Work agent running (port 5547, RC-070+, DR-050) |
| `task/CL-07b` (stacked on S2-entry) | REST API + workspace service + install key/launcher sign-in (server keeps only a hash, Docker secret/mounted file) + N.2 conventions + OpenAPI + DEP-01 (all compose ports on 127.0.0.1, MinIO dropped/unpublished) + install guide + PT checklist. Work agent running (port 5548). UI-01 (React + TS, passkey off by default, PE designer) follows |
| EWO repo | `fuelboxgpt/engineering-workflow-orchestrator` attached read-only (clone `/home/claude/engineering-workflow-orchestrator`): source PDFs WP4A, S1 Rev 0.2, CP in `projects/PEEP/source/baseline/`; lineage comparison and disagreement register in `audit/consolidated/` |
| Dashboard | Refreshed 15:15 (S1 done, S2 started, new reviews/decisions); page card "task in progress" now matches any "* build" track |
| Owner decisions today | OD-05 defer to S5; next work = all four; OD-TEN-1/2; CL-04b and GD-01 packets + answers; S2 packet + React/N.2 routes/passkey; install key + launcher; OD-12 PE designer; OD-LIB-1, DR-015, DR-036, OI-041 deferred |
| Tests | 777 on S2-entry; CI needs `openpyxl` (dev extra) |
| Usage limit | Agents stop when the 5-hour limit hits; resume each with SendMessage (work is saved in its /tmp clone); restart its PostgreSQL cluster |

## 5. Next steps, in order (no new task until the owner agrees)

1. (Done) PR #17 merged.
2. S2-entry review → fixes → PR → owner merge (before CL-07b's PR, which is stacked on it).
3. As each agent reports: run an independent Claude review (fresh agent, own clone + own DB port), fix, PR, owner merge. Order of merges: S2-entry, then CL-04b / GD-01 / CL-07b as ready (renumber RC/DR rows at merge if they clash).
4. GD-01 result → owner decides OD-01b (gate GD) → S2-EVAL.
5. UI-01 after CL-07b merge. Owner runs PT-01…PT-09 on his PC with the install guide.
6. Keep `tools/dashboard/status.py` current; rerun, upload JSON, set `datasets/<id>.source.url`.

## 6. Process per build task

1. Branch from the previous branch (stacked).
2. Build + tests (`pytest -q` must pass); CI must be green before the result report.
3. Author self-check (5 points): requirements vs sources; claims vs code line by line;
   tests through the real public path; owner decisions word for word; defect classes swept codebase-wide.
4. Independent Claude review → fix → re-review until ACCEPT.
5. Owner decisions via question card → `DECISIONS.md`.
6. Owner merges the pull request. Codex once per stage; if it finds defects: fix branch → self-check → independent
   Claude check → owner merge → Codex re-checks the fixed findings (max 3 rounds, then the owner decides).

## 7. Running tests locally

```
mkdir -p /tmp/pg && chown postgres /tmp/pg
su postgres -c "/usr/lib/postgresql/16/bin/initdb -D /tmp/pg/data -A trust"   # fresh workspace only
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pg/data -o '-k /tmp/pg -p 5544' -l /tmp/pg/log start -w"
pip install --break-system-packages -e ".[dev]"
PEEP_TEST_DSN="host=/tmp/pg port=5544 user=postgres dbname=postgres" PEEP_REQUIRE_DB=1 python3 -m pytest -q
```
Reviewer clones need `PYTHONPATH=<clone>/src`. Registers: edit `docs/architecture/registers/register_data.py`, then
run `python3 registers/build_registers.py` from `docs/architecture` (writes Part T, Appendix A, xlsx and CSVs).

## 8. Dashboard

- https://claude.ai/artifact/VFLfcZ4Kb7UVQu3Aw6zmYn (slug e4c06a29-fd19-4f31-ac44-bce4c84bcc9b); generator
  `tools/dashboard/status.py` (in the repo since S2-entry): `python3 tools/dashboard/status.py <out_dir>`.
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
- Update this handoff after every major step (project copy `claude/PEEP_HANDOFF.md` and this repo copy).
- Give specific instructions with detailed steps every time.

## 10. Notes

- Migration 0006's data-present guard needs a migration login that bypasses RLS (superuser/BYPASSRLS).
- GitHub GraphQL is blocked from Claude sessions; use `gh api repos/...` (REST) for PRs and CI runs.
- Codex (cloud) could not run tests locally in the S1 review (no network/PostgreSQL); it relied on CI logs.
