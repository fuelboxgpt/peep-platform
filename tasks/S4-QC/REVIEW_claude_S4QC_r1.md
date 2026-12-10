# Review — S4-QC — calculation runs stop recording parameter packages — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074), 2026-12-10 |
| Reviewed branch / commit | `task/S4-QC` head `bd1ebf5` (code and tests at `628df7e`); base `main` `4fb213c`; change set `git diff 4fb213c..bd1ebf5` |
| Inputs read | Change set (13 files) and every changed file in full: `src/peep/analysis/runs.py`, `src/peep/analysis/allocations.py`, `tests/db/test_s4qc_api.py`, `tests/db/test_s2st_api.py`, `docs/adr/DR-075.md`, `register_data.py`, `ADR.csv`, `Open_issues.csv`, `T_governance.md`, `tasks/S4-QC/{TASK_BRIEF,DECISIONS,RESULT_r1}.md`. Files the change touches: `src/peep/revision/lockfile.py` (`pin_packages`, `pin_referenced_packages`, `write_header`: submit path and `lockfile.sections` used by the run's `lockfile_hash`); `src/peep/revision/state_port.py` (`claim_edit`: ETag / If-Match code, for P6); `src/peep/revision/service.py` (submit, freeze, replay callers of `referenced_packages`); `src/peep/analysis/read_through.py` and `src/peep/parameters/revision_port.py::read_through_definitions` (the other run-time readers of `pinned_package_ids`, to check whether removing the run's pin changes what a run reads); `src/peep/parameters/service.py` `_definition`/`_pin_definitions` and `parameters/generation.py` l.330 (other section A writers, author's sweep); `src/peep/api/models.py::RunStalenessOut` (OI-152); `contracts/errors/error_codes.json` `REVISION_CONFLICT` (409 vs 412); test helpers `tests/db/{conftest,api_support,test_s2rel_api,test_s2runa_api,test_s2runb_api}.py`. `CLAUDE.md`, `tasks/README.md` §"Process from S4", review template. Author's report read only after my runs and probes were recorded |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** (no CRITICAL or MAJOR finding; two MINOR, five OBSERVATION) |

## Validation runs (quoted)

Fresh copies: `git worktree add --detach /tmp/rev-S4QC bd1ebf5`; main copy `git archive 4fb213c` in `/tmp/rev-main`.
Note: the installed `peep` package is an editable install of `/home/claude/peep-platform/src`; every run of a copy
(probes on main, every plant) was made with `PYTHONPATH=<copy>/src`, checked with `python3 -c "import peep; print(peep.__file__)"`
(`/tmp/rev-main/src/peep/__init__.py`).

| # | Command | Real output |
|---|---|---|
| 1 | targeted: `pytest -q tests/db/test_s4qc_api.py tests/db/test_s2st_api.py` (full suite not re-run: author's run `3153 passed`; no plant suggested a wider effect) | `56 passed in 248.31s (0:04:08)` |
| 1b | `test_s4qc_api.py` four times in parallel (flakiness check) | `5 passed in 42.67s` / `44.34s` / `44.90s` / `45.33s` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (all lists in `register_data.py`) | `ADR 75 dups []`, `OPEN 110 dups []`, `RECON 115 dups []` (others none); OI-152 only new OI; `build_registers.py` re-run: `recon 115 adr 75 decisions 33 issues 77`, CSV and `T_governance.md` unchanged, XLSX cell values identical (binary metadata only) |
| 5 | migration chain, one head | `heads ['0025']`; no migration in the change set |

## Known bug types (from the brief)

Each run alone in a fresh `git archive bd1ebf5` copy, `pytest -q -x` against the shared test of the type.

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-1 | `test_s4qc_api.py::test_run_never_writes_section_a` | pass | `runs.start`: `unrecorded = (…allocations.adopt_definitions(c, self.tenant, revision) or []) if state == "DRAFT" else []` | KILLED (`assert ((...` snapshot differs) |
| KB-2 | `::test_draft_run_still_checks_the_newer_range` | pass | `_reader`: `cache[key] = _definition(c, revision, key)` | KILLED (own test, run alone) |
| KB-3 | `::test_submit_after_run_keeps_run_current_and_freeze_passes` | pass | `_validity`: `d = _definition(c, revision, k)` (plan range follows the pins) | KILLED (own test, run alone) |
| KB-4 | `::test_allocation_and_submit_still_record_the_package` | pass | (a) `adopt_definitions`: `if False:`; (b) `write_header`: `pin_referenced_packages(...)` → `pass` | KILLED, KILLED (own test, run alone) |
| KB-5 | `::test_run_findings_about_unrecorded_ranges` | pass | (a) notes `if state in ("DRAFT", "IN_REVIEW")`; (b) blocking text back to "(submitting, an allocation or a run records the package)" | KILLED, KILLED |
| KB-6 | `test_s2st_api.py::test_t2_01_publishing_newer_packages_leaves_a_frozen_revision_unchanged` (brief) | pass | `_reader`: `cache[key] = _target(c, revision, key)[0]` (frozen reads like a draft) | **SURVIVED** T2-01 (`1 passed`); KILLED by `test_s4qc_api.py::test_run_never_writes_section_a` (parent replay added in `628df7e`) → PR-S4QC-001 |

## Probes (P1…P8, `tasks/README.md`)

Probe file outside the repository (`/tmp/rev-probes/test_zz_reviewer_probes.py`, copied into the main and the branch
copy), through `TestClient` on fresh migrated databases; FIXTURE packages only (params.core 1.2.5 / 1.2.9 are my own
FIXTURE copies of 1.2.0 with headroom `>= 0.2` / no headroom range). Same script on `main` and on the branch.

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P2 / AC-2 (main vs branch) | old install, headroom −0.1, −0.0, −1e−9, 0.0, 0.05, −5.0; publish 1.2.0; one DRAFT run each | main −0.1: `"plan": "1ddcc897fbf9", "inputs": "0b9d6eee6962", "output": "9060d5b4a69a", "assessment": "INCOMPLETE", "tc05": ["ERROR", "PARAM_RANGE_VIOLATION", null], "pins": ["1.1.0", "1.2.0"], "secs_same": false`; branch −0.1: identical plan/inputs/output/verdict, `"pins": ["1.1.0"], "secs_same": true, "etag_same": true`. −1e−9: both `INCOMPLETE … "f409d06718d3"`; −0.0 and 0.0: both `FEASIBLE`, `PASS 44.61940777125585`, output `3318357ad44a`; −5.0 both INCOMPLETE `9e2ed5599d44`. Hash install-independence checked first: `"stability" … "same": true` on both | none — a draft run reads the same range as on main |
| P3 (Q2) | headroom 0.1; publish 1.2.0, run A; publish 1.2.5 (`>= 0.2`), run B; publish 1.2.9 (headroom range removed), run C; submit; freeze | branch: `a_current_after_125: false`; B `INCOMPLETE … ERROR PARAM_RANGE_VIOLATION` with note `(>= 0.2) declared by params.core 1.2.5`; C `FEASIBLE`, headroom note gone, plan `d05587f73a1e`; after submit `pins ["1.1.0", "1.2.9"]`, freeze `[true, "PASS"]`. main: A, B, C all `FEASIBLE` plan `1ddcc897fbf9`, `pins ["1.1.0", "1.2.0"]` (range locked in by the first run) | none (Q2 a as answered); range-removal case → PR-S4QC-003 |
| P4 | headroom 0.05, run, submit, WORKING freeze, replay; tamper the params.core 1.2.0 pin `content_hash` (superuser, triggers off) | branch = main: `"freeze": [true, "PASS", true], "replay": "REPRODUCED", "tampered": "INTEGRITY_FAILURE", "pkg_ok": false` (409 LOCKFILE_INTEGRITY_FAILURE) | none |
| P5 (real upgrade) | phase A with `main` code: headroom −0.1 draft run after 1.2.0 published (main pinned), second design run+submit+freeze; phase B with branch code on the same database | A: `{"pins": ["1.1.0", "1.2.0"], "r0": ["INCOMPLETE", "1ddcc897fbf9", "0b9d6eee6962", "9060d5b4a69a"]}`; B: `{"r0_current": true, "r1": ["INCOMPLETE", "1ddcc897fbf9", "0b9d6eee6962", "9060d5b4a69a"], "notes": [], "freeze": [true, "UNKNOWN"], "replay": "REPRODUCED", "runs": ["REPRODUCED", "REPRODUCED"], "frozen_on_main_replay": "REPRODUCED"}` | none |
| P6 | ETag before two runs; PUT parameters with it after the runs; allocation with If-Match; PUT with the pre-allocation ETag; other tenant; no Idempotency-Key; run on FROZEN | branch: `"etag_unchanged_by_runs": true, "write_with_prerun_etag": 200, "alloc": 201, "stale_after_alloc": [409, "REVISION_CONFLICT"], "other_tenant": [404, "REVISION_NOT_FOUND"], "no_idem_key": [422, "REQ_SCHEMA_INVALID"]`; frozen `409 REVISION_FROZEN`. Same codes on main. `claim_edit` raises `REVISION_CONFLICT`; `contracts/errors/error_codes.json`: `"code": "REVISION_CONFLICT", "http_status": 409` | none — the brief's "412" is wrong; 409 is the contract code and the author asserted 409 (correct) |
| P8 a | run (1.2.0 unrecorded), PUT a new headroom value, run, submit, freeze, replay | branch = main hashes (`inputs 01ee5d16c59c`, `output 3bfa68cba537`); second run `notes: []` (the parameter write pinned 1.2.0); `b_current_after_submit: true`, `freeze [true, "PASS", true]`, `replay REPRODUCED` both runs | none; note text → PR-S4QC-004 |
| P8 b | allocated on 1.1.0, submit, publish 1.2.0; IN_REVIEW run; return; draft run; delete + re-save allocation; run; submit; freeze | branch: blocking `…(submitting or saving an allocation records the package)` ×2, `notes_in_review: []`, draft run 2 notes, `pins_after_delete ["1.1.0"]`, `pins_after_alloc ["1.1.0", "1.2.0"]`, `notes_after_alloc: []`, plan unchanged `1ddcc897fbf9`, `freeze [true, "PASS", true]` | none |
| P8 c (OI-152) | run; delete allocation; re-save; earlier run's staleness; submit; WORKING freeze | main = branch: after delete `{"current": false, "stale_constraint_results": 1, "stale_outputs": 2}`; after re-save `{"current": true, "stale_constraint_results": 1, "stale_outputs": 0}`; freeze `passed: true, run: true (the earlier run), run_current: true` | pre-existing; OI-152 accurate → PR-S4QC-006 |

P1 and P7 not applicable (brief §5: no new input or formula).

## Planted defects (reviewer's own, at least 10)

Single line, alone in a fresh `git archive bd1ebf5` copy, `pytest -q -x`. `T` = `tests/db/test_s4qc_api.py`.

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| R01 | `_unrecorded`: `if adopt and not is_pinned` → `if adopt` | T | SURVIVED (equivalent: `adopt` implies the target is not pinned — a pinned newest would be `used`) | — |
| R02 | `_unrecorded`: `if adopt and not is_pinned` → `if not is_pinned` (S4QC-N-02 b) | T; T + `test_s2st_api.py` | SURVIVED (clean re-run: `5 passed`, `56 passed`; one earlier KILLED was an infrastructure error, `tuple concurrently updated` on `ALTER ROLE peep_app` from parallel runs) | — (author's E1, N-02) |
| R03 | findings: `+ mfind + unrecorded` → `+ mfind` | T | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| R04 | notes `if state != "DRAFT"` | T | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| R05 | `_target`: drop `and newest.package_version_id != used.package_version_id` | T | SURVIVED (equivalent: same version ⇒ same validity) | — |
| R06 | `_target`: `target = used` | T | KILLED | `::test_run_never_writes_section_a` |
| R07 | `referenced_packages` via `_definition` instead of `_target` (submit stops pinning the newer range) | T | KILLED | `::test_run_never_writes_section_a` |
| R08 | `allocation_findings`: `if state == "DRAFT"` (blocking in the wrong state) | T | KILLED | `::test_submit_after_run_keeps_run_current_and_freeze_passes` |
| R09 | run `lf_hash = sha256_hex([sections, 1])` | T | KILLED | `::test_run_never_writes_section_a` |
| R10 | note `show_range(d.validity, "")` (unit dropped) | T | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| R11 | `adopt_definitions`: `_targets(c, revision)` (ignores `extra`) | T + `test_s2st_api.py` + `test_s2runa_api.py` | SURVIVED (`90 passed`); invisible with FIXTURE data: l.199 pins the same params.core package after the instance exists | — → PR-S4QC-007 |
| R12 | `adopt_definitions` loop `_targets(...)[1:]` | T + s2st | SURVIVED (`56 passed`): all read definitions are in one package | — → PR-S4QC-007 |
| R13 | `adopt_definitions` loop `_targets(...)[:1]` | T + s2st | SURVIVED (`56 passed`): same reason | — → PR-S4QC-007 |
| R14 | `_unrecorded` over `_targets(...)[:1]` (one note only) | T | KILLED | `::test_run_findings_about_unrecorded_ranges` |
| R15 | `unadopted_ranges` over `_unrecorded(...)[:1]` (IN_REVIEW blocking lists only the first range) | T + s2st | **SURVIVED** (`56 passed`, clean re-run) | — → PR-S4QC-002 |

15 plants: 9 KILLED, 6 SURVIVED (R01, R05 equivalent; R02 is the disclosed N-02 choice; R11–R13 invisible with
single-package FIXTURE data, allocation behaviour unchanged from main; R15 a test gap).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| P6: "write with the pre-run ETag 200 … 409 REVISION_CONFLICT after the allocation; no key 422; other tenant 404; frozen 409 REVISION_FROZEN" | my P6 above: `200`, `[409, "REVISION_CONFLICT"]`, `[422, "REQ_SCHEMA_INVALID"]`, `[404, "REVISION_NOT_FOUND"]`, `409 REVISION_FROZEN` | yes |
| KB-6 plant: "SURVIVED T2-01 alone; KILLED by KB-1 (parent replay)" | `_target` always: T2-01 `1 passed`; `::test_run_never_writes_section_a` `1 failed` | yes |
| E1: "`_unrecorded`: `if not is_pinned` SURVIVED test_s4qc_api.py" | R02: `5 passed` (and `56 passed` with s2st) | yes |
| (extra) P5: main-built design upgraded, plan/output same, REPRODUCED | my real two-process P5 with headroom −0.1: hashes identical, `REPRODUCED` ×2, main-frozen replay `REPRODUCED` | yes |
| (extra) P4 tamper → INTEGRITY_FAILURE | yes, quoted above | yes |

## Specific checks requested

- **Draft run reads the same range as on main.** Yes: identical plan, inputs and output hashes, verdict and TC-05 result
  for six headroom values on main and branch (P2), and in the real upgrade (P5). The other run-time reader of section A,
  `read_through.bind_component_data` (`pinned_package_ids`), could in principle see a difference for a read-through
  definition whose package only the run used to pin; the FIXTURE read-through definitions declare no ranges and the
  assignment service pins them, so no reachable difference was found.
- **No run path writes section A or changes the ETag.** `adopt_definitions` is now called only from
  `AllocationServiceImpl.create` (l.173, l.199, inside `claim_edit`); the remaining `pin_packages` callers (submit,
  parameter writes, envelope generation, structure) all run inside a `claim_edit`. P2 (`etag_same`, `secs_same` true for
  every value), P6 (two runs, ETag unchanged), KB-1 (repeat key, IN_REVIEW, child draft).
- **Submit still pins; P1/P7/P8 pass; replay REPRODUCED.** KB-3 and KB-4 pass; plants KB-4b and R07 are killed; P4, P5,
  P8 freezes pass and replays are REPRODUCED.
- **Changed expectations in `test_s2st_api.py`.** Three tests, as listed in RESULT_r1: each "pins after the run" changes
  from `["1.1.0", "1.2.0"]` to `["1.1.0"]`, and a new assertion that submit pins 1.2.0 follows; the note helper uses the
  Q1 text; IN_REVIEW blocking text in the N-01 wording; the second test now also asserts the note on the run after
  `:return`. No assertion deleted or weakened beyond the decided behaviour; verdicts, reasons, plan hashes, freeze and
  replay assertions unchanged.
- **S4QC-N-01** (bracket wording): accurate for the two writes the brief names; text only. Agree with (a).
- **S4QC-N-02** (note only in the newer-range case): reproduced the author's E1 survivor (R02). The reachability argument
  holds as far as I could test: a definition whose package is not pinned at all and whose newest version declares a range
  is read like any other (range checked, result explanation shows it), only the note is missing. Agree with (a); owner decides.
- **409 vs 412 in P6.** The contract code for a stale If-Match is `REVISION_CONFLICT` 409 (`error_codes.json`,
  `claim_edit`); the brief's "412" is a slip in the brief. The author is right.
- **OI-152.** Reproduced on main and branch (P8 c). Accurate and pre-existing; see PR-S4QC-006 for one addition.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4QC-001 | MINOR | `TASK_BRIEF.md` §4 KB-6 row; `RESULT_r1.md` KB table | The shared test the brief names for KB-6 (`test_t2_01_…`) does not catch its own bug type (frozen revision reads like a draft): its frozen pins already declare a range. The bug type *is* caught by a shared test of this task (the parent replay added to `test_run_never_writes_section_a` in `628df7e`) and by `test_a_new_draft_from_a_design_frozen_before_…`. Rated MINOR, not MAJOR, because coverage of the bug type exists in the task's shared tests and the author disclosed it; only the record names the wrong test | plant `_target` always: T2-01 `1 passed`; KB-1 `1 failed` | Record `test_s4qc_api.py::test_run_never_writes_section_a` (parent replay) as the KB-6 shared test in the brief/result, or split the parent replay into a named `test_frozen_revision_reads_only_its_pins` | — | NEW |
| PR-S4QC-002 | MINOR | `tests/db/test_s4qc_api.py::test_run_findings_about_unrecorded_ranges` (KB-5); `allocations.unadopted_ranges` | A defect that makes the IN_REVIEW blocking finding list only the first unrecorded range survives the shared tests and `test_s2st_api.py`: KB-5 asserts the blocking line for `HEADROOM` only, while it asserts both notes for the DRAFT case. The freeze is still refused (one P1 finding suffices), so the effect is an incomplete message | R15 `_unrecorded(...)[:1]` in `unadopted_ranges`: `56 passed` | In KB-5 assert the exact list of blocking lines `[blocking(HEADROOM, ">= 0"), blocking(V_REQ, "> 0 V")]` (as done for the notes) | — | NEW |
| PR-S4QC-003 | OBSERVATION | Q2 (a) behaviour; `allocations._target` | With Q2 (a), a still newer package that *removes* (or loosens) a range is followed in draft and pinned at submit: the design freezes without the headroom range although 1.2.0 and 1.2.5 declared one. On main the first run had locked in 1.2.0's range. This matches the Q2 (a) words ("follows the newest published package") but the card's impact line spoke only of newer ranges being used | P3: branch C `FEASIBLE`, no headroom note, submit `pins ["1.1.0", "1.2.9"]`, freeze `PASS`; main `pins ["1.1.0", "1.2.0"]` | No code change; owner may confirm (below). If confirmed, say so in DR-075 item 4 | — | NEW |
| PR-S4QC-004 | OBSERVATION | Q1 note text; S4QC-N-01 text | The note and the blocking text say the package is recorded "when you submit or save an allocation"; entering a parameter value of that package (and envelope generation, `generation.py` l.330) also records it. The text is the owner-approved Q1 wording and is not false, only incomplete | P8 a: after `PUT /parameters` the next run has `notes: []` | None required; optionally "…when you submit, save an allocation or enter a value of that package" if the owner wants | — | NEW |
| PR-S4QC-005 | OBSERVATION | `allocations._ranged` docstring | Still says "Never used by a run or a replay: those read ``_definition`` only"; since PR-S2ST-013 a DRAFT/IN_REVIEW run reads `_target`. Pre-existing, next to the docstrings this task corrected | code read | Correct in passing ("a run reads ``_target`` (draft) or ``_definition`` (replay)") | — | NEW |
| PR-S4QC-006 | OBSERVATION | OI-152 text (`register_data.py`) | OI-152 is accurate and pre-existing. One addition: a WORKING freeze also accepts that run as `run_current: true` | P8 c: `{"current": true, "stale_constraint_results": 1}`; freeze `passed: true, run_current: true` on main and branch | Add "the freeze link accepts it as current" to OI-152's description | — | NEW |
| PR-S4QC-007 | OBSERVATION | `allocations.adopt_definitions` (rewritten loop) | Three single-line defects in the allocation pin loop (ignore `extra`, skip the first or all but the first definition) survive 90 tests, because every definition read in the FIXTURE designs is in one package (params.core) and l.199 pins it anyway. Behaviour is unchanged from main; the gap is pre-existing | R11 `90 passed`, R12/R13 `56 passed` | None for this task; a later test with definitions from two packages would close it | — | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| AC-1 | MET | KB-1; P2 `etag_same`/`secs_same` true for six inputs; P6 |
| AC-2 | MET | P2 main vs branch identical plan/inputs/output hashes and verdicts; KB-2; P5 |
| AC-3 | MET | KB-3; P4, P5, P8 freeze PASS and REPRODUCED |
| AC-4 | MET | KB-4 (plants KB-4a/b killed); only create exists (no allocation update route) |
| AC-5 | MET | KB-5; P8 b. Blocking list completeness not pinned by a test (PR-S4QC-002) |
| AC-6 | MET | T2-01 passes unchanged; KB-1 parent replay REPRODUCED; P5 main-frozen replay REPRODUCED |
| AC-7 | MET | author's full suite (not re-run); my targeted 56 passed; changed expectations listed and checked |

## Validation-claims check

No unsupported claims found. Every author claim I re-ran reproduced (P4, P5, P6, KB-6 plant, E1). The author's full
suite run was not repeated (optional per the request); targeted modules pass.

## Items the reviewer could not verify

- `GET /revisions/{id}/impact` for OI-152 (checked `GET /runs/{id}` only).
- Whether any real (non-FIXTURE) parameter package declares a read-through definition with a validity range; with such a
  package the read-through binding of an unpinned newer version could differ from main (see "Specific checks").

## Decisions the reviewer believes need the owner

1. **S4QC-N-01, S4QC-N-02, DR-075** — as the author lists them. Reviewer agrees with (a) for both N rows.
2. **Q2 (a) when a newer package drops or loosens a range (PR-S4QC-003).** In a draft not yet submitted, if a still newer
   published package removes the permitted range (or makes it looser), the draft follows it and submit records it, so
   the design is frozen without that range. Options: (a) accept, it is what "follows the newest published package"
   means (recommended; no change, one sentence in DR-075); (b) keep the tightest range seen so far — new rule and code,
   not in the brief.
3. **Optional note wording (PR-S4QC-004).** (a) keep the approved Q1 text (recommended); (b) add "or enter a value of
   that package".
