# PEEP handoff — start a new chat from here

Last updated: 2026-12-09 ~03:20 IST, at the commit that writes this line (S2-REL merged as #32; dashboard refreshed; next: S2 stage review in a new chat).
Paste this file's link into a new chat and say "continue from the handoff".

## 1. What PEEP is and who does what

- PEEP = Power Electronics Engineering Platform. Repo: `fuelboxgpt/peep-platform`.
- Goal: Stages S0–S9 done by 4 Jan 2027.
- **Claude (author)** writes code, tests and task records on a branch.
- **Independent Claude reviewer** (a separate agent with no memory of the authoring) reviews every task.
- **Stage review**: a separate independent Claude agent reviews each whole stage at its end (owner, 9 Dec, DR-061;
  Codex is no longer used — it did the S1 stage review).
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
| CX-S1-D-xxx | Codex finding | A defect Codex found in the S1 stage review (history; Codex dropped 9 Dec) |
| PR-S2ST-xxx | Stage review finding | A defect the independent Claude stage reviewer found (from S2) |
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

## 4. Current state (2026-12-09 ~03:20 IST)

| Item | State |
|---|---|
| main | S0 + S1 complete (Codex S1 ACCEPT, PR #17); S2-entry (#18); GD-01 engine comparison (#19, **DR-050: PEEP's own evaluator, gate GD passed**); CL-04b WP4A change sheet + Appendix A corrections (#20); CL-07b REST API + local Docker stack (#21); status sync (#22) |
| Open PR | **status/s2-rel-merged** (dashboard data: S2-REL merged, reviews, DR-063; handoff) — waiting for the owner merge. **S2-REL merged** (#32, DR-062, DR-063): section E runtime pins, RELEASE P7–P9 + read-only release check, replay with integrity verification + quarantine, switch-state checks (T2-23), screens; 3 review rounds, ACCEPT. Earlier: S2-RUN-b (#30), S2-RUN-a (#29) |
| S2-METH | **Merged** (PR #28): method package format, frozen kernels, `dc.min_voltage_2l`, analysis plan + resolution, section C, DR-055/056; open items OI-065, OI-066 (S2-RUN) |
| Checkpoint GE | 4 of 4 decided: Q-12, Q-13, Q-17 (DR-058, 8 Dec); OD-06 (DR-062, 9 Dec: option A, section E built in S2-REL; container digest information only; replay on a different runtime runs and reports). Gate passes at S2 exit |
| S2-EVAL | **Merged** (PR #27): production evaluator `src/peep/analysis/evaluator/`, 3 review rounds (r3 ACCEPT), DR-053, DR-054; open items OI-063 (k_v range check, S2-METH), OI-064 (deciding-branch tracking, S2-RUN) |
| UI-01b | **Merged** (PR #26): design workspace; passkey deferred (DR-052, OI-062 — renumbered from a duplicate OI-061) |
| UI-01a | **Merged** (PR #25): web page served by the API, workspace pages, N-111/N-112/N-115/N-116/N-117 |
| Decision pack | DCP-001 §7: D-07 closed except W-16 and P-01/P-02; D-16 partly closed (closes with the lost-capabilities follow-up) |
| Tests | 2,278 passed + 267 skipped on main after S2-REL; UI: 30 unit tests + Playwright workspace test (CI runs it on the runner's Google Chrome: Playwright 1.57 cannot install Chromium on ubuntu-26.04) (incl. GD-01 spike tests when the `spike-gd01` extra is installed); CI jobs `test` and `stack` |
| Owner checks | **PT-01 (install) and PT-02 (health) PASSED** on the owner's Windows PC, 2026-12-08 (app log: six packages published, server up). PT-03…PT-09 still open (PT-03 waits for S2-RUN) |
| EWO repo | `fuelboxgpt/engineering-workflow-orchestrator` attached read-only: source PDFs (WP4A, S1 Rev 0.2, CP, AIB, v2.3) in `projects/PEEP/source/`; lineage comparison and disagreement register in `audit/consolidated/` |
| Dashboard | Refreshed **at least every 15 minutes while work is running** and after every finished step (owner, 9 Dec; replaces 7 Dec "after every finished task only"), from `tools/dashboard/status.py` |
| Usage limit | Agents stop at the 5-hour limit; resume each with SendMessage (work saved in its /tmp clone; restart its PostgreSQL). Run one reviewer at a time |

## 5. Next steps, in order (no new task until the owner agrees)

1. **S2-REVIEW** (new chat; S2-REL merged #32): whole-stage review by a separate independent Claude agent (DR-061), then S2 exit (gate GE). CL-08, CL-09, LC-01, FV-01 are not needed for the S2 exit (FV-01 before S4). OI-067 (DIRECT/DERIVED vs AIB §11) is inside S2-REL: the EWO repo attached read-only on 9 Dec (source PDFs in `projects/PEEP/source/baseline/`).
2. Carry-overs: PR-UI01B-021 (shared element read / lazy panels), -022 (label clipping), PR-UI01A-007 (state re-check inside claim_edit), -009 (dev-tool upgrades; npm 10.9.9 'edgesOut' bug), -011 (`revision_token` body field, S2 stage review), -013 (degraded health hint); PR-UI01B-009 (option literal types), -011 (package-metadata joins, S2 stage review); operating-point screens in UI-02 (owner 8 Dec).
3. ~~DR-015 fidelity levels before S2-METH.~~ Done: DR-015 is APPROVED (owner, 2026-12-08) and S2-METH is merged.
4. ~~Then S2-REL (gate GE), Claude S2 stage review at the end (DR-061).~~ Done: S2-REL is merged (#32); the S2 stage review is item 1.
5. Follow-ups: FV-01 fixed internal values in paths (before S4); LC-01 lost-capabilities dispositions (with CL-08; closes D-16); P-01/P-02 storage proposals; one-shot migrate service (N-109 / PR-CL07B-006).

## 6. Process per build task

1. Branch from the previous branch (stacked).
2. Build + tests (`pytest -q` must pass); CI must be green before the result report.
3. Author self-check (5 points): requirements vs sources; claims vs code line by line;
   tests through the real public path; owner decisions word for word; defect classes swept codebase-wide.
4. Independent Claude review → fix → re-review until ACCEPT.
5. Owner decisions via question card → `DECISIONS.md`.
6. Owner merges the pull request. At the end of each stage a separate independent Claude agent reviews the whole
   stage (DR-061, replaces Codex); if it finds defects: fix branch → self-check → owner merge → the stage reviewer
   re-checks the fixed findings (max 3 rounds, then the owner decides).
7. Usage: suggest a new chat from this handoff whenever it helps (long chats make every step cost more); the owner is
   on the Max plan from 9 Dec.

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
- Always suggest a new chat (or another saving) whenever it is beneficial (owner, 9 Dec).
- No Codex: every review, per task and per stage, is done by a separate independent Claude agent (owner, 9 Dec).
- Give specific instructions with detailed steps every time.
- Refresh the dashboard at least every 15 minutes while working (owner, 9 Dec): update `tools/dashboard/status.py`, upload the JSON files, then point each `datasets/<id>.source.url` at them.

## 10. Notes

- Migration 0006's data-present guard needs a migration login that bypasses RLS (superuser/BYPASSRLS).
- GitHub GraphQL is blocked from Claude sessions; use `gh api repos/...` (REST) for PRs and CI runs.
- Codex (cloud) could not run tests locally in the S1 review (no network/PostgreSQL); it relied on CI logs. Dropped 9 Dec (DR-061).
