# Result report — S4-QC — round 1

Fields follow the EWO author-report contract (EWO design §8.2).

| Field | Value |
|---|---|
| Task ID | S4-QC — calculation runs stop recording parameter packages (DR-064 item 13, PR-S2ST-020) |
| Round | 1 |
| Branch / head commit | `task/S4-QC`; code and tests at `628df7e`; this report is committed on top (report only) |
| status | COMPLETED |
| CI result on head commit | full suite on `628df7e`: `3153 passed, 267 skipped`, 0 failed ("Final runs") |

## summary

`POST /revisions/{id}/runs` no longer calls `allocations.adopt_definitions`, so a run never writes lockfile section A
(which it did without raising the revision ETag, PR-S2ST-020). What the run reads is unchanged (`_reader` →
`allocations._target`), so verdict, rule results, plan and input hashes and staleness are unchanged. A DRAFT run carries
one NOTE per newer permitted range it checks that the design has not recorded (owner answer Q1 a); in draft the range
follows the newest published package until submit or an allocation records it (Q2 a). The IN_REVIEW blocking text and
the docstrings that said a run records the package are corrected. Allocations and submit keep recording and raising
the ETag. No migration (0025 stays head). Records: DR-075 (PROPOSED), OI-152 (found, out of scope), S4QC-N-01, N-02.

## files_changed_claimed

| Path | Change |
|---|---|
| `src/peep/analysis/runs.py` | `start`: `adopt_definitions` call removed, replaced by read-only `unrecorded_range_notes` for DRAFT; import changed; module docstring item 0 and `_reader` docstring corrected |
| `src/peep/analysis/allocations.py` | NEW `_unrecorded`, `unrecorded_range_notes` (Q1 note text); `unadopted_ranges` uses `_unrecorded`, wording "(submitting or saving an allocation records the package)"; `adopt_definitions` returns nothing (no NOTE; only allocations call it), docstring; `_definition` docstring and the `allocation_findings` comment corrected |
| `tests/db/test_s4qc_api.py` | NEW: five shared tests KB-1…KB-5 (KB-1 also replays a frozen parent, KB-6 seam) |
| `tests/db/test_s2st_api.py` | three tests changed to the decided behaviour (below); helper `adopted` → `unrecorded` (new text) |
| `docs/adr/DR-075.md`, `register_data.py` (+ generated CSV/XLSX/`T_governance.md`) | DR-075 and OI-152 rows |
| `tasks/S4-QC/DECISIONS.md` | S4QC-N-01, S4QC-N-02 (PROPOSED) |

### Changed test expectations (AC-7), none deleted

All in `tests/db/test_s2st_api.py`:

1. `test_a_draft_made_before_the_range_was_published_is_not_feasible_with_a_negative_headroom`: after the run, pins
   `["1.1.0"]` (was `["1.1.0", "1.2.0"]`); the NOTE lines are the Q1 text; NEW assertion that submit pins 1.2.0.
   Verdict, reasons, ERROR result, plan hash change, freeze and replay assertions unchanged.
2. `test_a_rule_without_a_method_checks_a_range_published_after_the_values_were_entered`: DRAFT run pins `["1.1.0"]`
   (was `[…, "1.2.0"]`) with the Q1 note; IN_REVIEW blocking text in the corrected wording; after `:return` the run
   pins nothing (was `[…, "1.2.0"]`) and carries the note; NEW assertion that submit pins 1.2.0. Replay results unchanged.
3. `test_a_new_draft_from_a_design_frozen_before_the_range_was_published_is_not_feasible`: child run pins `["1.1.0"]`
   (was `[…, "1.2.0"]`); NEW assertion that submit pins 1.2.0; docstring.

`test_t2_01_publishing_newer_packages_leaves_a_frozen_revision_unchanged` (KB-6) passes unchanged.
`test_values_that_name_the_older_package_…` (allocation pins `NEWEST_CORE`) passes unchanged (AC-4).

## acceptance_criteria

| AC | Met? | Evidence |
|---|---|---|
| AC-1 | MET | `test_s4qc_api.py::test_run_never_writes_section_a` (first run, idempotent repeat, run after a range change, IN_REVIEW run, child draft: version, ETag, section A, sections hash, pin rows identical; run `lockfile_hash` = sections before) |
| AC-2 | MET | `::test_draft_run_still_checks_the_newer_range` (INCOMPLETE, ERROR PARAM_RANGE_VIOLATION; plan, inputs and output hash equal to a run after submit pinned 1.2.0); P5 (plan and output hash equal to the run `main` made) |
| AC-3 | MET | `::test_submit_after_run_keeps_run_current_and_freeze_passes` (run current after submit, release-check P7/P8 pass, WORKING freeze P1/P7 pass with `run_current`, REPRODUCED) |
| AC-4 | MET | `::test_allocation_and_submit_still_record_the_package`; P6. There is no allocation *update* route (only create/delete); both `adopt_definitions` calls are in create (l.173, l.199) |
| AC-5 | MET | `::test_run_findings_about_unrecorded_ranges`; P8 |
| AC-6 | MET | T2-01 passes unchanged; KB-1 replays a parent frozen on 1.1.0 after 1.2.0 is published (REPRODUCED); P5 |
| AC-7 | MET | "Final runs"; changed expectations listed above |

## finding_responses

None (round 1).

## Pre-hand-over checks (mandatory before the task goes to the reviewer; DR-074)

### Author self-check (tasks/README.md items 1–5)

1. Requirements checked against their sources: DR-064 item 13 ("runs stop recording packages in lockfile section A"),
   PR-S2ST-020 (pin without ETag), brief §1/§2 AC-1…7, Q1/Q2 answers. The brief says "create/update" for allocations;
   only create exists (noted under AC-4, no gap). The brief's P6 says "412"; the documented code for a stale If-Match is
   409 REVISION_CONFLICT (`api/deps.py`, N-115) and that is what is asserted.
2. Every claim here was checked against the code and tests (diff `4fb213c..628df7e`).
3. All shared tests go through HTTP (`TestClient`) against PostgreSQL; the only direct reads are of stored lockfile rows
   for comparison (`lockfile.sections`, pin rows), as `params_core_pins` already does.
4. Q1 (a) and Q2 (a) applied word for word: the note is "the permitted range (…) declared by <package> is checked here;
   it is recorded in the design when you submit or save an allocation", DRAFT only, one per unrecorded range.
5. Sweep of the defect class (a lockfile write without raising the ETag): every other section A–E writer —
   `parameters/service.py` `_pin_definitions` (in `put` after `claim_edit` l.142), `design_model/structure.py` `_pin`,
   `_refresh_stage_hashes` (`_revision_state`/`_claim`), `design_model/assignments.py` (l.68), `analysis/plan.py`
   (l.208), allocations (`_editable` → `claim_edit` l.225), submit (`write_header`, `claim_edit` l.252) — runs inside a
   `claim_edit` that raises the version. S3-SEL candidate runs are in a rolled-back scratch scope. No new OI from it.

### Owner decisions

Q1 (a) and Q2 (a), owner, 2026-12-10, question card before building; recorded in `TASK_BRIEF.md` §3 and `DECISIONS.md`.
Builder rows S4QC-N-01 (blocking wording) and S4QC-N-02 (which ranges get the note) are PROPOSED.

### Known bug types — shared tests

Before the code: run on the unchanged code at `05a56c2` (tests only). Output quoted:
`FAILED ::test_run_never_writes_section_a` (pins grew, version stayed 20), `::test_draft_run_still_checks_the_newer_range`
(`['1.1.0', '1.2.0'] == ['1.1.0']`), `::test_submit_after_run_keeps_run_current_and_freeze_passes` (same, l.141),
`::test_allocation_and_submit_still_record_the_package` (same, after the run, l.173),
`::test_run_findings_about_unrecorded_ranges` (old NOTE text "…now applies to this design; that package is recorded in
lockfile section A"). After that run three assertions in KB-3/KB-4 were corrected (wrong staleness key, P1 of RELEASE
vs WORKING, a wrong precondition of my own); each still fails on `main` at its pin assertion, which comes first.

| KB | Shared test | Failed before the code? | Passes now? | Planted defect | KILLED? |
|---|---|---|---|---|---|
| KB-1 | `test_s4qc_api.py::test_run_never_writes_section_a` | yes | yes | run calls `adopt_definitions` again | KILLED |
| KB-2 | `::test_draft_run_still_checks_the_newer_range` | yes | yes | `_reader` reads the pinned version | KILLED |
| KB-3 | `::test_submit_after_run_keeps_run_current_and_freeze_passes` | yes | yes | plan range taken from the pinned version | KILLED |
| KB-4 | `::test_allocation_and_submit_still_record_the_package` | yes | yes | allocation stops pinning; submit stops pinning | KILLED, KILLED |
| KB-5 | `::test_run_findings_about_unrecorded_ranges` | yes | yes | note also in IN_REVIEW; old blocking wording; (round-1 fix, PR-S4QC-002) blocking lists only the first range | KILLED, KILLED, KILLED |
| KB-6 | `test_s4qc_api.py::test_frozen_revision_reads_only_its_pins` (added in the round-1 fix, PR-S4QC-001) and the frozen-parent replay in KB-1; `test_s2st_api.py::test_t2_01_…` kept as regression | n/a (unchanged behaviour) | yes | frozen revision reads like a draft | SURVIVED T2-01 alone (its frozen pins already declare a range); KILLED by `test_a_new_draft_from_a_design_frozen_before_…`, by KB-1 (parent replay) and, round-1 fix, by `::test_frozen_revision_reads_only_its_pins` (`RESPONSE_r1.md` §3) |

### Probes run (P1…P8, `tasks/README.md`)

Scripts outside the repo (`/tmp/probes/`), through the HTTP API (`TestClient`) on fresh migrated databases; FIXTURE data
only (params.core 1.2.1 is a FIXTURE copy of 1.2.0 with a tighter headroom range). P1 and P7 do not apply (brief §5).

| Probe | What was tried | Real output (quoted) | Defect → test |
|---|---|---|---|
| P2 | headroom −0.1, −0.0, 0.0 entered on a 1.1.0 install, 1.2.0 published, run; then entering −0.1 | `headroom -0.1: INCOMPLETE TC-05 ERROR PARAM_RANGE_VIOLATION margin None pins ['1.1.0']` / `headroom -0.0: FEASIBLE TC-05 PASS None margin 44.61940777125585 pins ['1.1.0']` / `headroom 0.0: FEASIBLE TC-05 PASS None margin 44.61940777125585 pins ['1.1.0']` / `entering -0.1 now: 422 PARAM_RANGE_VIOLATION \| inv.vsi2l.stage.headroom = -0.1 is outside its declared validity range (>= 0)` | none |
| P3 | run A, publish FIXTURE 1.2.1 (headroom ≥ 0.1), run B, submit | `run A: FEASIBLE ['NOTE: inv.vsi2l.stage.headroom: the permitted range (>= 0) declared by params.core 1.2.0 is checked here; …'] pins ['1.1.0']` / `run A after publishing FIXTURE 1.2.1 …: {'current': False, … 'stale_constraint_results': 1 …}` / `run B: INCOMPLETE ['ERROR PARAM_RANGE_VIOLATION: TC-05 at sys/inverter[1]'] ['NOTE: … (>= 0.1) declared by params.core 1.2.1 is checked here; …'] pins ['1.1.0']` / `after submit pins ['1.1.0', '1.2.1'] run B current: True run A current: False` | none (Q2 a as answered) |
| P4 | run + submit, WORKING freeze, replay; tamper the params.core 1.2.0 pin hash (superuser, triggers off) | `freeze True PASS run_current True \| replay REPRODUCED` / `after tampering params.core 1.2.0 pin: 409 LOCKFILE_INTEGRITY_FAILURE \| report INTEGRITY_FAILURE {'lockfile_hash_ok': False, 'package_hashes_ok': False}` | none |
| P5 | with `main` 4fb213c code: draft run after 1.2.0 published (main pinned 1.2.0), second design run, submitted, frozen; then the branch code on that database | main: `draft run COMPLETED FEASIBLE pins ['1.1.0', '1.2.0']`, `frozen on main: True PASS pins ['1.1.0', '1.2.0']`. Branch: `draft revision unchanged on read: {'version': True, 'etag': True, 'packages': True}` / `main run read back: COMPLETED FEASIBLE lockfile_hash same: True staleness: {'current': True, …}` / `branch run on the main-pinned draft: COMPLETED FEASIBLE plan same: True output same: True range notes: [] version after: 20` / `draft -> submit -> WORKING freeze: True PASS run_current True \| replay REPRODUCED {'cee2e94e': 'REPRODUCED', 'fcafc45c': 'REPRODUCED'}` / `frozen-on-main revision: hashes same: True lockfile same: True` / `verify mismatches: [] \| replay: REPRODUCED True pins ['1.1.0', '1.2.0']` | none |
| P6 | ETag held before a run; then after an allocation; repeated key; no key; other tenant; frozen | `ETag before run "rev-19" \| write with it after the run: 200 new ETag "rev-20"` / `allocation: 201 ETag "rev-21" pins ['1.1.0', '1.2.0']` / `write with the ETag held before the allocation: 409 REVISION_CONFLICT` / `repeated run request: 201 200 same run True version 21` / `no Idempotency-Key: 422 REQ_SCHEMA_INVALID` / `other tenant: 404 REVISION_NOT_FOUND` / `frozen revision: 409 REVISION_FROZEN` | none (409 is the documented code; the brief said 412) |
| P8 | allocated on 1.1.0, submit, 1.2.0 published; IN_REVIEW run; freeze; return; draft run; allocation deleted and saved again; run; submit; impact; freeze; replay | `IN_REVIEW run: FEASIBLE COMPLETED_WITH_FINDINGS … pins ['1.1.0']` with `blocking: ['inv.vsi2l.stage.headroom: params.core 1.2.0 declares a permitted range (>= 0) that this design has not recorded in its lockfile, so it cannot be frozen as it is; return the design to draft and submit it again (submitting or saving an allocation records the package)', 'port.ac_3ph.v_ll_rms_required: …']` / `WORKING freeze: 409 FREEZE_POLICY_UNMET ['P1']` / `back in DRAFT run: FEASIBLE plan = IN_REVIEW run: True notes 2 pins ['1.1.0'] version 22 -> 22` / `allocation deleted and saved again: pins ['1.1.0', '1.2.0'] version -> 24` / `run after the allocation: FEASIBLE notes [] plan = previous: True` / `freeze: True PASS run after-allocation current True \| replay PARTLY_REPLAYED {'pre-upgrade': 'PLAN_NOT_IN_FROZEN_CONTENT', 'IN_REVIEW': 'REPRODUCED', 'draft': 'REPRODUCED', 'after-allocation': 'REPRODUCED'}` | none for S4-QC; OI-152 (below) |

Observations, not defects of this task: (1) P8 impact after re-saving the allocation lists the earlier runs as
`current: True` with `stale_constraint_results` (the old instance was deleted), although `RunStalenessOut.current` says a
run with a stale result is never current — reproduced on `main` 4fb213c (`main: run current True stale results 1`);
recorded as OI-152. (2) A first P8 attempt published 1.2.1 after an allocation had pinned 1.2.0: 1.2.1's tighter range
is not taken in draft, because PR-S2ST-013 option (a) takes a newer version only while the version in use declares no
range. Same on `main`; consistent with the brief; not changed.

### Planted-bug check

Each defect alone in a fresh `git archive HEAD` copy (HEAD `9595f81` for the batch; KB-6 / KB-2 / KB-3 / KB-4b rerun on
`628df7e` against their own test), `pytest -x`.

| # | Defect planted (one line) | Tests run | Result | First failing test |
|---|---|---|---|---|
| KB-1 | `start`: `adopt_definitions(...)` called again before the notes | test_s4qc_api.py | KILLED | `::test_run_never_writes_section_a` |
| KB-2 | `_reader`: `cache[key] = _definition(c, revision, key)` | test_s4qc_api.py; `::test_draft_run_still_checks_the_newer_range` | KILLED, KILLED | `::test_run_never_writes_section_a`; `::test_draft_run_still_checks_the_newer_range` |
| KB-3 | `_validity`: `d = _definition(c, revision, k)` (range in the plan follows the pins) | test_s4qc_api.py; KB-3 test | KILLED, KILLED | `::test_run_never_writes_section_a`; `::test_submit_after_run_keeps_run_current_and_freeze_passes` |
| KB-4a | `adopt_definitions`: `if False:` | test_s4qc_api.py | KILLED | `::test_allocation_and_submit_still_record_the_package` |
| KB-4b | `pin_referenced_packages`: `for pid in []:` | test_s4qc_api.py; KB-4 test | KILLED, KILLED | `::test_run_never_writes_section_a`; `::test_allocation_and_submit_still_record_the_package` |
| KB-5a | notes also `if state in ("DRAFT", "IN_REVIEW")` | test_s4qc_api.py | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| KB-5b | blocking text back to "(submitting, an allocation or a run records the package)" | test_s4qc_api.py | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| KB-6 | `_reader`: `live = … in ("DRAFT", "IN_REVIEW", "FROZEN")` | T2-01; two s2st siblings; test_s4qc_api.py | SURVIVED T2-01; KILLED; KILLED | T2-01 cannot see it (frozen pins declare a range); `test_s2st_api.py::test_a_new_draft_from_a_design_frozen_before_…`; `::test_run_never_writes_section_a` (parent replay added in `628df7e`) |
| E1 | `_unrecorded`: `if not is_pinned` (drops `adopt and`) | test_s4qc_api.py | SURVIVED | The plant only differs for a definition whose package the design has not pinned at all and that is not a newer-range case. Reachable only through a rule instance read before any value or allocation of that package (rule instances do not pin); every reference design writes params.core values first. Effect: one extra NOTE line, no verdict/hash change. Rule recorded as S4QC-N-02 (PROPOSED) |
| E2 | note prefix `INFO:` (status counts it as a finding) | test_s4qc_api.py | KILLED | `::test_submit_after_run_keeps_run_current_and_freeze_passes` |
| E3 | notes dropped from the findings | test_s4qc_api.py | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| E4 | notes `if state != "DRAFT"` | test_s4qc_api.py | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| E5 | `unadopted_ranges` returns nothing (`if False`) | test_s4qc_api.py | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| E6 | `_target`: `target = used` | test_s4qc_api.py | KILLED | `::test_run_never_writes_section_a` |
| E7 | only the first unrecorded range gets a note (`[:1]`) | test_s4qc_api.py | KILLED | `::test_run_findings_about_unrecorded_ranges` |

15 plants: 14 KILLED by the shared tests, E1 SURVIVED (reason above).

### Final runs (quoted)

Full suite on `628df7e`, `PEEP_TEST_DSN=… PEEP_REQUIRE_DB=1 nice python3 -m pytest -q` (PostgreSQL 16, 2 CPUs):
`3153 passed, 267 skipped in 2669.20s (0:44:29)` — 0 failed, 0 errors.

`ruff check src tests migrations tools spikes`: `All checks passed!` · `python3 -m peep.api.openapi --check`: `openapi: up to
date` · `alembic heads`: `0025 (head)` (no migration) · register duplicate check (RECON/ADR/OPEN ids): `RECON 115 dups []`,
`ADR 75 dups []`, `OPEN 110 dups []`; `build_registers.py`: `recon 115 adr 75 decisions 33 issues 77`.

## verification_performed

| Kind | What | Evidence reference |
|---|---|---|
| UNIT_TEST_RUN | shared tests on `main`+tests (5 failed) and on the build (5 passed); affected files `test_s2st/s2runa/s2runb/s2rel_api.py` on the build before the expectation changes (`3 failed, 146 passed`: the three tests listed above) | this report |
| UNIT_TEST_RUN | full suite on `628df7e` | "Final runs" |
| CALCULATION | probes P2, P3, P4, P5, P6, P8 | "Probes run" |
| STATIC_REVIEW | lockfile-writer sweep (self-check 5) | "Author self-check" |

## assumptions

- "Lockfile sections hash" in AC-1 is read as SHA-256 of the stored sections A–D (`lockfile.sections`), the hash a run
  stores as `lockfile_hash`; a DRAFT has no stored lockfile document to GET.

## open_questions

None blocking.

## human_decisions_required

| ID | Decision | Options | Recommendation | Blocking for |
|---|---|---|---|---|
| S4QC-N-01 | Wording of the IN_REVIEW blocking finding | (a) "(submitting or saving an allocation records the package)"; (b) drop the bracket | (a) | merge (text only) |
| S4QC-N-02 | Which unrecorded ranges get the Q1 note | (a) newer-range case only; (b) also a package not pinned at all | (a) | merge (one note line) |
| DR-075 | Record of the change | approve / change | approve | S4-QC merge |
| OI-152 | Run `current` with a stale result (pre-existing) | (a) not current; (b) correct the description | decide with the impact engine owner | not this task |
