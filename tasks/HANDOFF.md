# PEEP handoff — start a new chat from here

Last updated: 2026-12-09 ~13:15 IST (S2 stage review ACCEPT → PR #35 waits for the owner; UI-02 r2 review, S3-COMP rework, S3-IMP + S3-PLAN r2 review running).
Paste this file's link into a new chat and say "continue from the handoff".

## 0. Latest state (2026-12-09 13:15 IST) — read this first

**WARNING — only one chat may drive the work.** Two chats were live at once on 9 Dec 11:09–11:45: a second chat
started from this handoff, restarted the same jobs, noticed this chat's pushes at 11:27 and stood down without pushing
(its leftovers were local only). The leading chat is session …CFxj9jDpWxrCHfbam. **Before starting agents in a new
chat, run `git ls-remote --heads origin` and compare with the table below; if heads are newer, another session is
live — ask the owner which chat leads.**

**Owner instruction 9 Dec 06:17 (replaces the 06:08 "one agent at a time, ask first" rule):** use parallel agents
where justified, take the whole of S3 after S2, continue from this handoff; 06:28: continue without interruption while
the owner is away. Nothing merges without the owner; S2 exit and gate GE are declared only by him.

Work runs in worktrees under /tmp (`/tmp/wt-<task>`), each with its own PostgreSQL (ports 5551–5555). A new chat
gets a fresh machine: add the repo, clone, fetch the task branches, recreate worktrees and databases, run with
`PYTHONPATH=<worktree>/src`. Uncommitted work never survives a new chat — commit and push every green increment.
The 5-hour usage limit stopped all agents at ~07:45; they resumed at 11:06 with their saved context.

| Branch | Head (pushed) | State |
|---|---|---|
| `task/S2-ST` → **PR #35** | `fe4e7d1` | **S2 stage review done: round 3 ACCEPT** (`tasks/S2/REVIEW_claude_S2ST_r3.md`, `RESULT_r3.md`). 2,342 passed + 267 skipped. Waits for the owner: answers in `tasks/S2/DECISIONS.md` (D-1…D-7, S2ST-N-01…12, Q-4 of r2, Q-B, Q-C) and the merge. S2 exit + gate GE only after that |
| `task/UI-02` | `99faab2` | Rework r1 done + S2-ST 3e094c1 merged by the lead (2,369 passed; vitest 123). Independent review r2 running. Needs a merge of S2-ST `fe4e7d1` (tests/text only) before its PR |
| `task/S3-PLAN` | `ef1e149` | Review r1 ACCEPT (4 minor) → fixed (`RESPONSE_r1.md`), S2-ST 3e094c1 merged, own OI rows renumbered OI-080/081. 2,526 passed. Short r2 check running |
| `task/S3-IMP` (on S3-PLAN) | `d6b1262` | Impact engine v1 built: per-result CALC_STALE by input fingerprints, impact summary on parameter save, `GET /revisions/{id}/impact` + preview. Migration **0020** (down_revision 0014), DR-067, RC-096/097, OI-082/083, I-01…I-06. 2,554 passed. Review r1 running |
| `task/S3-COMP` (on S3-PLAN 0c9d556) | `f7f9e8b` | Component library built (2,558 passed): comp tables, D.8 curves, assignments with multiplicity, lockfile section D, read-through, TC-03 on six switches, FIXTURE devices. Migration **0016** (down 0014), DR-066, RC-093…095, OI-076…079. **Review r1 REWORK_REQUIRED** (3 major: FIXTURE could be approved; ambiguous fact picked silently; deleted pinned part not quarantined) — author fixing, then merges S3-PLAN ef1e149 |

**Merge-order notes:** S3-COMP 0016 and S3-IMP 0020 both point at 0014 → whichever lands second must set its
`down_revision` to the other (one line), else alembic has two heads. Register number ranges: S2-ST OI-074/075;
S3-COMP OI-076…079, RC-093…095, DR-066; S3-PLAN OI-080/081, RC-090…092, DR-065; S3-IMP OI-082/083, RC-096/097, DR-067.

Plan for the rest of S3 (packet `tasks/S3-entry/S3_PLAN_AND_PACKET.md` §3): after S3-PLAN review → S3-MAG, S3-ENV,
S3-IMP in parallel; after S3-COMP → S3-LOSS → S3-THERM → S3-SEL; then the S3 stage review. Every open owner
question (D-1…D-7, S2ST-N-01…10, UI02-N-*, S3-Q1…Q6, S3-PLAN N-01…N-12) is built to the recommended option and is
PROPOSED. S3 uses FIXTURE devices only: no loss/Tj number is validated until real datasheets and a calibration
product (OD-13) arrive.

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
| S0 … S9 | Stage | A big step of the roadmap (S1 = data model and revisions, S2 = first web UI and one calculation end to end, S3 = coupled engineering model) |
| CL-xx, GD-xx, UI-xx, S3-xxx | Build task | One piece of work = one branch = one pull request |
| GA … GF | Checkpoint | A gate the project must pass before the next stage |
| OD-xx, D-x, S3-Qx | Your decision | An open design choice only the owner can settle |
| N-xx, S2ST-N-xx, UI02-N-xx | My proposal | Something Claude decided while building; needs owner OK |
| PR-<task>-xxx | Review finding | A defect an independent Claude reviewer found |
| PR-S2ST-xxx | Stage review finding | A defect the independent Claude stage reviewer found |
| DR-xxx | Decision record | The written decision (docs/adr/); PROPOSED until the owner approves |
| RC-xxx | Reconciliation row | How a source statement was treated, incl. corrections |
| OI-xxx | Open issue | Register row for something still to do |
| IN-xx | Real-world input | Data from outside (datasheets, standards) we must not invent |

## 3. Where to find reviews and fixes

For every build task there is a folder `tasks/<TASK>/`: `REVIEW_claude_*_rN.md` (reviewer findings, round N),
`RESULT_rN.md` / `RESPONSE_rN.md` (what Claude fixed, plus the 5-point self-check), `DECISIONS.md` (open choices and
the owner's answers word for word). Links: `https://github.com/fuelboxgpt/peep-platform/tree/<branch>/tasks/<TASK>`.

## 4. Earlier state (main)

main = S0 + S1 complete; S2-entry (#18); GD-01 (#19, DR-050); CL-04b (#20); CL-07b REST API + Docker stack (#21);
UI-01a (#25), UI-01b (#26), S2-EVAL (#27), S2-METH (#28), S2-RUN-a (#29), S2-RUN-b (#30), S2-REL (#32), status (#33).
Open status PR branch `status/s2-stage-review` (dashboard generator + earlier handoff) — waiting for the owner.
Checkpoint GE: 4 of 4 decided (Q-12, Q-13, Q-17 DR-058; OD-06 DR-062); passes at S2 exit.
Owner checks: PT-01, PT-02 passed (8 Dec); PT-03…PT-09 open. Carry-overs: PR-UI01A-007, -009, -013; PR-UI01B-009;
FV-01 (before S4); LC-01 (with CL-08); P-01/P-02; one-shot migrate service (N-109); OI-068…073 (S3).

## 5. Process per build task

1. Branch from the previous branch (stacked). 2. Build + tests (`pytest -q` must pass). 3. Author 5-point
self-check. 4. Independent Claude review → fix → re-review until ACCEPT. 5. Owner decisions → `DECISIONS.md`.
6. Owner merges the PR. Stage end: independent stage review, max 3 rounds, then the owner decides.

## 6. Running tests locally

```
mkdir -p /tmp/pg && chown postgres /tmp/pg
su postgres -c "/usr/lib/postgresql/16/bin/initdb -D /tmp/pg/data -A trust"   # fresh workspace only
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pg/data -o '-k /tmp/pg -p 5544' -l /tmp/pg/log start -w"
pip install --break-system-packages -e ".[dev]"
PEEP_TEST_DSN="host=/tmp/pg port=5544 user=postgres dbname=postgres" PEEP_REQUIRE_DB=1 python3 -m pytest -q
```
Full suite ~7 min on 2 CPUs. Registers: edit `docs/architecture/registers/register_data.py`, then run
`python3 registers/build_registers.py` from `docs/architecture`.

## 7. Dashboard

https://claude.ai/artifact/VFLfcZ4Kb7UVQu3Aw6zmYn (slug e4c06a29-fd19-4f31-ac44-bce4c84bcc9b); generator
`tools/dashboard/status.py`. Datasets `tasks, decisions, gates, graph, phases, reviews, blockers`; the page reads
`datasets/<id>.source.url` — upload new JSON, then set `source.url` after the upload returns.

## 8. Standing owner instructions

- Full prompts for other tools; full merge steps and links; decisions asked explicitly in plain words with impact.
- Never invent manufacturer/standard data (FIXTURE). UNKNOWN is never defaulted. Never force-push or rewrite history.
- Update this handoff after every major step. Suggest a new chat whenever it saves usage.
- No Codex: every review is done by a separate independent Claude agent (DR-061).
- Usage: parallel agents allowed where justified (9 Dec 06:17); avoid waste.

## 9. Notes

- GitHub GraphQL is blocked from Claude sessions; use `gh api repos/...` (REST).
- Migration 0006's data-present guard needs a migration login that bypasses RLS.
- Agents sharing a machine: never `pkill -f pytest` (kills other agents' runs).
