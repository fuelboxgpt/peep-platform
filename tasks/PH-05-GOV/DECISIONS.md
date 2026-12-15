# PH-05-GOV — owner decisions

Only the owner approves. The builder notes at the end were PROPOSED until the owner approved them on 2026-12-16 (§3).

## 1. ADR-089 approval — owner, 2026-12-15 19:51 IST ("Approved … With all decisions approved")

ADR-089 (`docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md` §6, register row `ADR-089`) APPROVED with Q-1…Q-5 all (a) and the
V-model stage labels `V-REQ` … `V-SYS` (§2a).

| Q | Question | Answer | Rationale (as put on the card) |
|---|---|---|---|
| Q-1 | The record was requested as "ADR-059", but DR-059 already uses 059. Which number? | **(a)** next free number, ADR-089, file renamed | otherwise "059" means two different decisions in reviews and chats |
| Q-2 | Do the new phase numbers continue the old ones (S5 → PH-05)? | **(a)** yes | restarting at PH-00 would make PH-00…PH-04 mean two things |
| Q-3 | Old reviews have a fourth severity, OBSERVATION; the new scheme has three | **(a)** map it to Minor with "no fix required" | a fourth severity would change the requested taxonomy |
| Q-4 | May a product variant be switched from Mode B back to Mode A? | **(a)** only with an owner decision record | keeps the audit trail for BMS / charger |
| Q-5 | Automotive SPICE version (4.1 was named) | **(a)** confirm 4.1 against the published PAM before the package is authored | package content and process IDs depend on it |

## 2. Card after review r1 — owner, 2026-12-15 22:25 IST: "1a 2a 3a 4a"

Asked by `REVIEW_claude_PH-05-GOV_r1.md` (REWORK_REQUIRED: 3 MAJOR, 6 MINOR, 3 OBSERVATION).

| # | Question | Answer | Rationale | Where it is applied (fix round r1) |
|---|---|---|---|---|
| 1 | How is this task's approval recorded? (finding 009: no brief, no decisions file, no result report) | **(a)** add `DECISIONS.md` (the 19:51 approval and these four answers, with time) and a result report, as for every task | every task since S4 has these records (DR-074); a later reader finds the approval where he looks for it | this file; `TASK_BRIEF.md`; `RESULT.md` (result report and the answer to every r1 finding) |
| 2 | May the orchestrator create and remove task worktrees and branches, or only show them? (ADR-089 §8 said "shows") | **(a)** keep as built; add a sentence saying so to ADR-089 §8 | the 1-click parallel sessions need it; it is local and git refuses to remove a folder with unsaved work | ADR-089 §8 "Worktrees and branches", §6a; register row `ADR-089` |
| 3 | How strict is the release sign-off? (findings 002, 004) | **(a)** strict: always judge the latest review round, require an ACCEPT / PASS verdict, refuse a Mode B sign-off when the author cannot be established | a gate that can be pointed at an older clean review, or signed by the author, is not a gate | `tools/orchestrator/server.py` `_gate_check`, `GET /api/gates/check`, `POST /api/gates`; ADR-089 §8 "Human Gate sign-off" |
| 4 | May the builder commit on its own task branch without asking each time? (finding 008: the author skill forbade it, `builder.md` allows it) | **(a)** yes; push, pull request and merge still need the owner | commits on a task branch are local and reversible; what reaches `main` stays the owner's decision | ADR-089 §8 "Who may commit"; skill `peep-vmodel-author` |

The owner's fix-round request (2026-12-15, after 22:25 IST) restates these answers and sets the scope of the round:
escape helper, strict gate, duplicate-ID test, telemetry hardening, quoted Windows Terminal commands, tests for the
nine surviving planted defects, the four-tab Control Tower, full suite, local commit, **no push**.

## 3. Builder notes of fix round r1 — APPROVED by the owner, 2026-12-16 ~00:10 IST

Owner instruction (2026-12-16, start of the closing session): "Mark proposed notes N-01 through N-06 as APPROVED".
All six are approved as built, option (a). None of them changes an earlier owner answer.

| N | Question in plain words | Options | Impact | Status |
|---|---|---|---|---|
| PH05GOV-N-01 | Which review verdicts open the gate? Answer 3 says "ACCEPT / PASS". The repository's review template also has ACCEPT_WITH_OBSERVATIONS (no open CRITICAL or MAJOR, only notes); most accepted S2–S4 reviews carry it. | **(a) as built: PASS, ACCEPT and ACCEPT_WITH_OBSERVATIONS open the gate; ACCEPT_WITH_FIXES, ACCEPT_WITH_CHANGES, REWORK, REWORK_REQUIRED, REJECT, HUMAN_DECISION_REQUIRED, INCONCLUSIVE and "no verdict line" keep it closed.** (b) only PASS and ACCEPT, word for word | (b): a review that ends "accepted, two notes" cannot be signed until the reviewer rewrites the verdict | **APPROVED** (a), owner 2026-12-16 |
| PH05GOV-N-02 | A work package with no worktree (for example a merged legacy task) has no recorded mode. | **(a) as built: the signer must state "GENERAL_PE" himself; stating Mode B, or a work package whose removed worktree was Mode B, is refused (no author can be checked).** (b) refuse every sign-off without a worktree | (b): legacy S0–S4 tasks cannot be signed in the orchestrator at all | **APPROVED** (a), owner 2026-12-16 |
| PH05GOV-N-03 | Tab 1 shows a V-model stage per work package. No stage is recorded anywhere yet (that is PH-05 work). | **(a) as built: the stage is inferred from the records and labelled "inferred": no brief → V-REQ; brief → V-DESIGN; changes → V-IMPL; result report → V-UNIT; review not accepting → V-INT; review accepting → V-SYS; owner sign-off → released.** (b) show no stage until it is recorded | (b): the tracker stays empty until PH-05 builds the stage record | **APPROVED** (a), owner 2026-12-16 |
| PH05GOV-N-04 | "1-click launcher": does the page start the terminal itself? | **(a) as built: one click copies the command `wt.exe -d "<path>" cmd /k claude --model <model>`; the owner pastes it (Win+R or any terminal). The server never starts a program.** (b) the server starts Windows Terminal | (b): any page that could reach the local server could start programs; needs its own review | **APPROVED** (a), owner 2026-12-16 |
| PH05GOV-N-05 | When is a task "off plan" in the model mix? | **(a) as built: when the planned tier wrote less than 50 % of the output tokens, or a lower tier wrote more than 10 %.** (b) other thresholds | thresholds are two constants in `server.py` | **APPROVED** (a), owner 2026-12-16 |
| PH05GOV-N-06 | The generator `registers/build_registers.py` wrote Windows line ends on Windows, so two register tests failed on this computer at `a7f5f7b` and before (they pass in CI on Linux). | **(a) as built: the generator writes the same bytes on every system (two `open(...)` calls); generated files unchanged.** (b) leave it and note it | (b): the full suite cannot be green on the owner's computer | **APPROVED** (a), owner 2026-12-16 |

## 4. Closeout — owner, 2026-12-16 (two instructions in the closing session)

| # | Subject | Owner decision | Where it is applied |
|---|---|---|---|
| 1 | Builder notes PH05GOV-N-01 … N-06 | **APPROVED** as built (00:10 IST, repeated ~00:35 IST) | §3 |
| 2 | The two Windows-only failures of `tests/contracts/test_ops_ci_timeout.py` (task OPS-CI-FAST) | stay untouched; documented in `RESULT.md` and the commit message (00:10 IST) | `RESULT.md` §5, §7 |
| 3 | Full suite before the commit (DR-087) | 00:10 IST: run it with 2 workers. ~00:35 IST, replacing that: "do NOT run the full suite locally (CI will run the full suite on push)"; only the targeted orchestrator and register tests locally | `RESULT.md` §5, §7; commit message. An owner exception to DR-087 for this commit, not a change of DR-087 |
| 4 | Push and merge | "push task/PH-05-GOV and merge it into main (human approval granted for push and merge)" (~00:35 IST) | pull request `task/PH-05-GOV` → `main` |

Builder remarks (not decisions): the owner named the register test file `test_register_sync.py`; the file run is
`tests/contracts/test_registers_in_sync.py`. `ci.yml` tests pull requests and `main`, not a bare branch push, so the
full-suite run is the one on the pull request. Review r1 was REWORK_REQUIRED and fix round r1 is merged without an
independent review r2; the next review that covers it is the PH-05 stage review unless the owner asks for one earlier.
