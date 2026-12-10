# Response — S3-SEL — review round 1

Answers `tasks/S3-SEL/REVIEW_claude_S3SEL_r1.md` (REWORK_REQUIRED, commit 19ddca4), one row per finding, with the lead's
instructions of 2026-12-10 applied. Head: the commit that adds this file. Migration 0024 was edited in place (not yet on
`main`; no database outside the test runs carries it).

| Finding | Response | What was done | Proof (each new test fails with its fix removed: table below) |
|---|---|---|---|
| PR-S3SEL-001 (MAJOR) core search ranks another design | ACCEPTED | (1) An objective may name the positions it reads (`positions`, a target or scratch position of the request); the core objectives read G-10's slot outputs `pos.core_candidate.p_core + p_cu` and `pos.core_candidate.b_pk` at `l_core_1` (all three slots hold the candidate). (2) Each core candidate carries a `winding_check`: the winding entered at `l_out` (turns, conductor area) against G-10's design of that core per context. **Narrowest option chosen: flag, not refuse, not set.** Setting the winding from G-10 needs one method to steer another's inputs (S3-MAG M-04: not possible with fixed bindings); refusing would deadlock (entering the designed winding first makes the selection stale). An applied core whose G-10 design matches the entered winding at no operating point gets the decision finding `WINDING_NOT_DESIGNED_FOR_CORE` (stored in `comp.selection_decision.findings`, returned by apply and GET). G-10 designs per point (CORE-C: 29 turns at PF 0.95, 28 at PF 1.0), so "matches at no point" is the test. (3) SEL-08, DR-072 item 8, the DR-072 register row corrected | `test_the_core_search_runs_as_a_selection_over_library_cores`: CORE-C 197.6 W, 1.172 T at OP1 (G-10 worksheet) dominates CORE-C-L (G-10: 23 turns, more loss and flux) — CORE-C-L DOMINATED by CORE-C; CORE-C's winding check fits (OP1 among the matching contexts), CORE-C-L's matches nowhere; applying CORE-C-L returns the finding naming 29 and 23 turns; `test_s3sel_ranking.py::test_an_objective_reads_its_own_positions` |
| PR-S3SEL-002 (MAJOR) selection blocks reviews and approvals | ACCEPTED | `ComponentLibraryImpl._claim` locks `FOR NO KEY UPDATE` (the claim updates non-key columns only; it does not conflict with the FK `FOR KEY SHARE` the scratch rows hold). Sweep: every `FOR UPDATE` / `FOR SHARE` in `src` and `migrations/sql` read — `claim_edit` (design revision row: no scratch row references it), `structure.py` port instances (the copy has its own), the audit chain head (never touched in the scratch, proved by the reviewer), the comp triggers' `FOR SHARE` on facts/curves/reviews (taken by the reviewer's own transaction; compatible with `FOR KEY SHARE`). Packet §4 and the RESULT statement corrected | `test_reviews_and_approvals_complete_while_a_selection_runs`: during a running 3-candidate selection a review of the design's IGBT fact, a review and an approval of a non-FIXTURE capacitor assigned in the design finish in under 3 s while the selection is still running; the selection then completes (201) |
| PR-S3SEL-003 apply trusts the rows | ACCEPTED | Apply reads the report artefact through WP2's `read_artifact` (tampered: 409 `ARTIFACT_HASH_MISMATCH`), takes the candidate's outcome, content hash and multiplicities from the verified document and requires the record row to equal it (else 409 `SELECTION_RECORD_MISMATCH`, NEW code); both refusals write the audit event `SECURITY:<code>:<selection>` in their own transaction. Database guard (0024): composite FK decision → `(selection_report_id, component_revision_id)` of `comp.candidate_evaluation`, and trigger `tr_decision_feasible` refusing a decision for a REJECTED candidate (`SELECTION_CANDIDATE_REJECTED`) | `test_selection_records_are_insert_only_and_the_artefact_is_verified_on_read`: module-role insert of a decision for the rejected part refused; the rejected row made DOMINATED behind the service → apply 409 `SELECTION_RECORD_MISMATCH` + one security event; tampered artefact → GET and apply 409 `ARTIFACT_HASH_MISMATCH` + security event; nothing assigned |
| PR-S3SEL-004 run verdict not read | ACCEPTED, with one stated exception | `screen` reads `run.assessment`: anything but FEASIBLE rejects with `RUN_ASSESSMENT_<verdict>` and its reasons. **Exception (PROPOSED, SEL-04, DR-072 item 4):** a structural finding the design itself has in the selection's snapshot (`runs.structural_findings` of the design: CV-02, STRUCTURE_UNDETERMINED) is the same for every part, so it is reported to every candidate as a design finding, not a rejection. Without it the shipped 1.12.0 topology (CV-02 on the floating `l_out`, OI-101) rejects every core and every switch, and the core search could not run at all. Every other reason — an unresolved binding, a non-OK output under the stage-fix rule S2ST-N-12 b, a HARD FAIL or UNKNOWN — rejects. **For the lead:** if the exception is not wanted, it is one line (`shared`), and the S3-INT reference designs then give EMPTY_FEASIBLE_SET with CV-02 as the binding constraint | `test_a_hard_failure_outside_the_target_positions_rejects_the_candidate` (R2: FAIL at leg C, targets A and B; also `RUN_ASSESSMENT_INFEASIBLE`); `test_s3sel_ranking.py::test_a_hard_error_alone_rejects_and_the_run_verdict_is_read` (R20 HARD ERROR alone; design finding exempt; a new structural finding and an unresolved binding reject); the core test asserts CV-02 as a design finding |
| PR-S3SEL-005 request errors as rejections | ACCEPTED | 422 `REQ_SCHEMA_INVALID` at request time: objective context not a context of the revision (named, generated or DESIGN_WIDE); margin rules of different units in one objective (from the instances' definition `units`, WP5's new `rule_units`); `RULE_MARGIN_MIN` with sense MIN; objective positions outside the request | `test_the_request_is_checked_against_the_revision_and_is_idempotent` (four new 422 cases); ranking test parameters |
| PR-S3SEL-006 test gaps | ACCEPTED | R2, R20 (above); R6 multiplicity 2 evaluated and applied; R7 each candidate records `started_from_clean_copy` (no earlier run in its scratch scope), asserted for every candidate; R8 unknown scratch position 422; R9 plan-only change (an analysis removed) → `current` false, apply `SELECTION_STALE`; R10 a fault injected into the run service for candidate 1 → `EVALUATION_ERROR`, candidate 2's digest equals its solo digest; R11 one injected serialization failure is retried, three give 409 `REVISION_CONFLICT`; R12 the same key on a second revision gives a new report; R14b the R-06 RLS sweep covers schema `comp` | `test_apply_writes_the_evaluated_multiplicity_and_a_plan_change_makes_the_selection_stale`, `test_the_switch_selection…`, request test, `test_an_evaluation_error_is_recorded_and_the_other_candidates_continue` (fault injection by `monkeypatch` through HTTP: no data path makes a candidate's run raise), `tests/db/test_baseline.py::test_r06_rls_enabled_and_forced_on_every_tenant_owned_table` |
| PR-S3SEL-007 CL-S3SEL-001 confirmed | NOTED | No action (lead: stays on this branch; the stage-fix branch is built on it) | — |
| PR-S3SEL-008 B-02 is a proxy | ACCEPTED | RESULT, RC-143, OI-145 and SEL-09 now read "NFR-005 not verified (proxy measurement)", with the reviewer's re-measure and the p95 caveat | text |
| PR-S3SEL-009 knowledge versions unresolvable | ACCEPTED | The report's design snapshot stores lockfile sections A (package versions) and C (method resolutions) read in the selection's snapshot | multiplicity/plan test asserts A contains `topo.inverters`, `methods.losses` and C is present |
| PR-S3SEL-010 budget; multiplicity outside the snapshot | ACCEPTED | (a) OI-143 states that the 180 s budget and the 20-candidate limit do not fit the NFR-size design; (b) multiplicities are read inside the REPEATABLE READ snapshot and stored in the design snapshot; apply uses the verified artefact's values | OI-143; R6 test |
| PR-S3SEL-011 margin unit | ACCEPTED (record) | OI-147 for the rule engine | register |

## Verification of the new tests (each fix removed alone; `/tmp/s3sel_scratch/mut2.py`)

| Fix removed | Result |
|---|---|
| F001a objective positions ignored | KILLED (1 failed, 19 passed in 1.39s) |
| F001b no winding finding on apply | KILLED (1 failed in 21.82s) |
| F002 claim FOR UPDATE again | KILLED (1 failed in 17.98s) |
| F003a apply trusts the record row (the whole artefact comparison removed) | KILLED (1 failed in 14.65s) |
| F003b no database guard | KILLED (1 failed in 14.07s) |
| F003c no security event | KILLED (1 failed in 13.95s) |
| F004 run verdict not read | KILLED (1 failed, 4 passed in 1.45s) |
| F005a objective context not checked | KILLED (1 failed in 10.15s) |
| F005b mixed margin units accepted | KILLED (1 failed in 9.98s) |
| F005c margin sense MIN accepted | KILLED (1 failed, 15 passed in 0.40s) |
| R2 HARD FAIL only at targets | KILLED (1 failed in 10.44s) |
| R6 apply multiplicity 1 | KILLED (1 failed in 10.42s) |
| R7 candidate savepoint released | KILLED (1 failed in 32.91s) |
| R8 scratch positions unchecked | KILLED (1 failed in 6.76s) |
| R9 current ignores the plan hash | KILLED (1 failed in 14.06s) |
| R10 evaluation error aborts the selection | KILLED (1 failed in 11.32s) |
| R11 no serialization retry | KILLED (1 failed in 15.17s) |
| R12 idempotency key across revisions | KILLED (1 failed in 15.79s) |
| R14b no RLS on candidate_evaluation | KILLED (1 failed in 0.72s) |
| R20 HARD ERROR passes | KILLED (1 failed, 18 passed in 0.41s) |

F003a first survived when only the outcome clause was removed: the rejections clause of the same comparison still
caught the tampered row (redundant by design). Removing the whole comparison kills it.

## Runs

| Run | Result |
|---|---|
| `tests/db/test_s3sel_api.py` + `tests/db/test_baseline.py` (+ the core test alone after the winding rule fix) | 100 passed, then 1 passed |
| `tests/analysis/test_s3sel_ranking.py` | 20 passed |
| Full suite, `nice -n 10`, PEEP_REQUIRE_DB=1 (a first attempt was cut at 66 % by the machine restart) | **1 failed, 3067 passed, 267 skipped, 1 xfailed** in 1801 s: `test_code_sweep.py::test_every_coded_run_finding_is_catalogued` — the new decision finding `WINDING_NOT_DESIGNED_FOR_CORE` was not catalogued. Fixed (catalogue entry, surface FINDING); then `tests/contracts tests/api`: 625 passed. The fix adds one catalogue row only; the full suite was not repeated (CPU budget) |
| `ruff check src tests migrations tools`; `python -m peep.api.openapi --check` | All checks passed; up to date |

## Author self-check (tasks/README.md)

1. **Requirements against the source.** Each row quotes the finding's recommended correction and the lead's instruction;
   the one departure (the structural-finding exception of PR-S3SEL-004) is stated as a PROPOSED decision and put to the
   lead, not hidden.
2. **Claims against code and tests.** Every "Proof" cell names the asserting test; the mutation table is the script's
   output; register and document edits were regenerated (`build_registers.py`).
3. **Public path.** All new database tests go through HTTP and PostgreSQL. Three use direct means where no public path
   exists, and say so: fault injection with `monkeypatch` for R10/R11 (no data makes a candidate's run raise), the
   superuser to tamper a record row and the artefact (as earlier tamper tests), the service for reviews during a running
   HTTP selection (a second client thread).
4. **Owner decisions word for word.** S3-Q2 (a) FIXTURE only (the non-FIXTURE capacitor of the lock test is test data
   under a `REAL-LIKE` test manufacturer, as in S3-COMP); M-02 unanswered — positions kept; SEL-08 now says (b) ranks on
   G-10's design and flags the winding; nothing marked APPROVED.
5. **Defect classes swept.** (a) Locks a long scratch transaction holds on rows others claim: every `FOR UPDATE` /
   `FOR SHARE` site swept (row PR-S3SEL-002). (b) Decisions trusting editable rows: apply now takes outcome, content hash
   and multiplicity from the verified artefact; GET already verified; no other path reads candidate rows to act. (c)
   Request errors turned into candidate rejections: objective context, margin units, margin sense, objective positions,
   scratch positions — all now 422; the remaining `OBJECTIVE_UNAVAILABLE` cases are data-dependent (a missing or non-OK
   output). (d) RLS sweep scope: schema `comp` added; every `comp` table already passed.
