# S3-PLAN + S3-METH-A — response to the deliverable review, round 1

| Field | Value |
|---|---|
| Review answered | `tasks/S3-PLAN/REVIEW_claude_S3PLAN_r1.md` (outcome ACCEPT; four MINOR findings, four observations) |
| Author | Claude, 2026-12-09 |
| Branch | `task/S3-PLAN` (review head 614f8f4) |
| Status | Claims of the author. Every choice is PROPOSED (DR-065, `DECISIONS.md` N-13, N-14); nothing is approved |

## 1. Findings

| ID | Response | Change | Where (file:line on the final tree) | Proving test (fails with the fix removed: §3) |
|---|---|---|---|---|
| PR-S3PLAN-001 | ACCEPTED | The replay takes the plan format of a completed run from its **hashed** evidence document (`plan.plan_version`, absent = 1), checked inside the integrity check: a run manifest that names another format (changed, removed, or unknown) is an integrity mismatch, the run is INTEGRITY_FAILURE and the revision is quarantined. Swept to FAILED runs (no evidence document): their format is the one whose plan document gives the stored plan hash (a planner 1.0.0 fingerprint counts as format 1), and a disagreeing manifest is an integrity failure as well. Docstring of `replay_run` corrected | `src/peep/analysis/runs.py:1146` (`evidence_plan_version`), `:1152` (`_plan_format_finding`), `:1161` (`_stored_run_check`), `:1253` (format from evidence), `:1276` (FAILED runs) | `tests/db/test_s3plan_api.py::test_the_integrity_checks_cover_the_rows_of_the_chain` — the reviewer's three tamper statements added (plan_version set to 1; plan_version and planner removed; plan_version 3), each 409 LOCKFILE_INTEGRITY_FAILURE with the mismatch named and the revision quarantined; `::test_a_failed_run_whose_manifest_names_another_plan_format_is_an_integrity_failure` (sweep) |
| PR-S3PLAN-002 | ACCEPTED | A non-finite number (NaN, Infinity, -Infinity, 1e400) in the variables of a context, of an envelope or of a named point is refused at entry with 422 REQ_SCHEMA_INVALID naming the field; nothing is written. One helper `peep.shared.canonical.non_finite_path`. **Sweep** (every free-form request field, `src/peep/api/models.py`): parameter values (already, CL-S3PLAN-001), requirements (already, `revision/requirements.py`), AI proposals (through `_check_value`), context / envelope / named-point variables (this fix), **stage configuration** — found by the sweep: a NaN there failed canonical hashing with a 500; now 422 as well. No other request model carries free numbers | `src/peep/shared/canonical.py:35`; `src/peep/parameters/service.py:264` (`_check_variables`, all three write paths); `src/peep/design_model/structure.py:473` (stage configuration) | `tests/db/test_s3plan_api.py::test_a_non_finite_context_variable_is_refused_at_entry_on_every_route` (3 routes × 4 tokens, raw JSON body, positive control each); `::test_a_non_finite_number_in_a_stage_configuration_is_refused_at_entry` (3 tokens) |
| PR-S3PLAN-003 | ACCEPTED | (a) a format-1 run of a design with the OI-064 `or` rule is stored (governing context LOW, evaluator 1.0.0), frozen and replayed: REPRODUCED with plan format 1 and the stored output hash; (b) a run whose manifest names planner 2.0.1 lists `planner: run 2.0.1, now 2.0.0` on replay; (c) each `plan.methods` row of the evidence carries the run's kernel hash, and a kernel hash alone changes the order document (and so the plan hash); (d) DERIVED boundary vectors, D.3.2: ESR = 0 → P_ESR 0 (TV-G03-S3A-24), I_out = 0 (TV-G03-S3A-14), P = 0 for both G-01 methods (TV-G01-S3A-04, -16), Δt = 0 and P = 0 for the hold-up (TV-G03-S3A-03, -04), I_d = 0 → V_d = V_d0 (TV-G02-S3A-15). Package files `methods.ac`, `methods.dclink`, `methods.rectifier` 1.0.0 gain these vectors (DRAFT, not yet published by the owner; kernels unchanged) | packages `packages/fixtures/methods.{ac,dclink,rectifier}@1.0.0.json` | (a) `test_s3plan_api.py::test_a_format_1_run_is_replayed_with_the_evaluator_1_0_governing_context`; (b) `::test_a_run_of_another_planner_version_lists_the_planner_difference_on_replay`; (c) `tests/analysis/test_planner.py::test_the_order_document_carries_each_kernel_hash_so_the_plan_hash_covers_the_kernels` and `test_s3plan_api.py:651` in `::test_replay_of_a_frozen_revision_with_the_chain_gives_identical_hashes`; (d) `tests/analysis/methods/test_s3_scalar_methods.py::test_every_package_vector_passes_through_the_kernel` (and at package load) |
| PR-S3PLAN-004 | ACCEPTED | A resolved method whose manifest declares `applicability` fails the run before anything runs (`APPLICABILITY_NOT_EVALUATED`, named finding with the binding key and the method) and is a P1 freeze finding. The `plan.py` docstring no longer says the planner evaluates applicability. RC-090 and DR-065 item 8 updated; owner question N-14 (alternative: refuse at package load) | `src/peep/analysis/runs.py:328`, `:332`, `:349`; `src/peep/analysis/revision_port.py:71`; `src/peep/analysis/plan.py:17` | `test_s3plan_api.py::test_a_method_that_declares_applicability_fails_the_run_and_blocks_the_freeze` (positive control: the same design without the gated method runs) |
| PR-S3PLAN-005 | ACCEPTED (narrowest option: stated, not aligned) | DR-065 item 2 states why a cycle is refused with nothing written (D.11.2 "raise DEPENDENCY_CYCLE") while a duplicate producer stores a FAILED run (a case D.11.2 does not name, recorded as S2 records any run that cannot compute; both P1). RC-090 points to it; owner question N-13 | `docs/adr/DR-065.md` item 2; register RC-090 | — (no behaviour change; `test_two_methods_that_produce_the_same_binding_fail_the_run` unchanged) |
| PR-S3PLAN-006 | ACCEPTED | RC-092 lists the author-chosen ranges: P < 0 refused in both G-01 methods, P_out > P_in refused in `eff.stage`, PF = 0 accepted by the ripple method, V_d ≤ 0 → MODEL_NOT_APPLICABLE in the overlap method, and the zero boundaries of PR-S3PLAN-003 (d), each with its vector | register RC-092 | kernel docstrings and vectors named in RC-092 |
| PR-S3PLAN-007 | NOTED | No change (reviewer: none now). A validity domain on `ripple.dc_current_2l` belongs with f_sw and f₁ as inputs | — | — |
| PR-S3PLAN-008 | NOTED | No change | — | — |

## 2. Merge of `task/S2-ST` round 2 (3e094c1), on the lead's instruction

Merged with a normal merge (commit bb3a41a), not a rebase. Resolutions:

| Topic | Resolution |
|---|---|
| Register clash OI-074 / OI-075 | S2-ST keeps both numbers (its rows: what a replay does not verify; method results no rule reads). S3-PLAN's two rows are renumbered **OI-080** (value transfer along port bindings) and **OI-081** (verdict on an OUT_OF_MODEL_RANGE value) — first to OI-076/077, then, on the lead's numbering note (S3-COMP uses OI-076…079, RC-093…095), to OI-080/081. Every reference changed: `register_data.py` (RC-092, OI-066 rows and the rows themselves), rebuilt registers, `docs/adr/DR-065.md`, `tasks/S3-PLAN/TASK_PACKET.md`, `RESULT_r1.md`, `DECISIONS.md`. The review file is the reviewer's and keeps the old numbers (its OI-074 and OI-075 are now OI-080 and OI-081). No code or test named them |
| DR-064 / DR-065 rows | S2-ST's extended DR-064 and S3-PLAN's DR-065 both kept |
| `resolve_bind` / `method_bind` | S2-ST re-added both to `allocations.py`; kept once in `planner.py` (the S3-PLAN de-duplication), imported by `allocations.py` and `runs.py` |
| "METHOD INPUT OUT OF RANGE" (PR-S2ST-013 b) | `evaluate_rules` passes the method output rows to `assess` in both plan formats. Format 1 means "the S2-ST software as it stands", so the new INCOMPLETE reason applies to format-1 replays too; the S2 reference design has no such output, so `S2_GOLDEN` still reproduces |
| Parameter package pins at run (NOTE finding), unpinned packages in P1 | Taken from S2-ST unchanged; the run keeps planner 2.0.0 and plan format 2. Tests that expected params.core 1.2.0 to be the newest package now expect 1.3.0 (`NEWEST_CORE` in `test_s2st_api.py`): S3-METH-A's 1.3.0 keeps the 1.2.0 ranges. `old_install` publishes only the S2 packages (1.3.0 declares the range too) |
| Planner 1.0.0 runs re-run on replay (PR-S2ST-014) and the plan-format selection (PR-S3PLAN-001) | A planner 1.0.0 run is plan format 1: its evidence document has no `plan_version`, its manifest neither, so the two agree; the replay builds the format-1 plan document and, when its hash differs, accepts the 1.0.0 fingerprint (`plan_document_1_0`) — only in format 1. For a FAILED run the 1.0.0 fingerprint is one of the candidates of the format search. The S2-ST fixture `software_before_s2st` now also stores plan format 1 (`runs.PLAN_VERSION = 1`) and accepts the extra `plan_document` arguments; `PLANNER_DIFF` reads "now peep-planner 2.0.0" |
| New INTEGRITY_FAILURE causes (PR-S2ST-016) | `failed_run_findings` runs for FAILED runs before the S3-PLAN format check; completed runs go through `_stored_run_check` (output hash, evidence, links, then the plan format) |
| LOCK_STAGE_PASSED on more routes | Taken unchanged; no S3-PLAN route is affected |

## 3. Fix verification (each fix removed in a scratch copy, the named tests run)

| Mutation (scratch copy of the final tree) | Result |
|---|---|
| `_plan_format_finding` never reports (manifest format ignored) | integrity test: 3 failed (the three new tamper cases); FAILED-run test: 1 failed |
| `non_finite_path` not called in `_check_variables` | 12 of 12 context/envelope tests failed |
| `non_finite_path` not called for the stage configuration | 3 of 3 failed |
| format-1 replay evaluated with the format-2 rules (evaluator 1.1.0) — reviewer's P07 | 1 failed |
| planner not compared in `run_runtime_differences` — P08 | 1 failed |
| `kernel_sha256` dropped from the order document — P05 | 2 failed (pure and API) |
| `cap.esr_loss` refuses ESR = 0 — K07 | 1 failed (TV-G03-S3A-24) |
| `applicability_not_evaluated` always False | 1 failed |

## 4. Author self-check (tasks/README.md)

1. **Requirements against their source text.** Each finding's recommended correction was applied as written; where a
   choice remained (005: align or state; 004: fail the run or refuse at load) the narrowest option was built and the
   other put to the owner (N-13, N-14). D.11.2 "evaluate_applicability" and D.3.2 "boundary … cases" quoted in RC-090,
   DR-065 and the vector sources.
2. **Claims against code and tests.** Every file:line and test name in §1 was checked against the final tree with grep;
   the vector ids exist in the package files.
3. **Real public path.** All new API tests go through HTTP against PostgreSQL; non-JSON tokens are sent as raw request
   text, as a client would. Tamper statements write to the database directly, as tampering does. Each fix is proved
   by a test that fails without it (§3).
4. **Owner decisions word for word.** DR-055 item 2 (methods DRAFT): the three changed method packages stay DRAFT,
   kernels unchanged. DR-062 item 2 (replay on other software runs and lists differences): (b) tests it. DR-061: this
   response does not close the review.
5. **Sweeps.** N-12 class: every free-form request field (see 002) — one more instance found and fixed (stage
   configuration). Manifest-trust class (001): the other manifest reads in `replay_run` are the kernel hashes (compared
   with the resolutions and reported as a difference; also covered by the plan hash, now tested by (c)) and the planner
   and evaluator versions (reported as differences only, never used to choose behaviour) — the plan format was the
   only manifest value that chose behaviour. Silent-ignore class (004): the other manifest fields that a run does not
   act on are `validity_domain` (acted on), `numerical_policy` (used by replay), `assumptions`, `errors`, `sources`
   (documentation) — no other field changes whether or how a method runs.

## 5. Test result

`PEEP_REQUIRE_DB=1 python3 -m pytest -q` on the final tree (PostgreSQL 16, after the merge and all fixes): **2526 passed, 267 skipped, 0 failed** in 503 s (base 614f8f4: 2479 passed, 267 skipped; the added tests are the S2-ST round-2 tests and the tests of this response). `ruff check src tests migrations tools spikes`: All checks passed. `python -m peep.api.openapi --check`: up to date (no route or response model changed).
