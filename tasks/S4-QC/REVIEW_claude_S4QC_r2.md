# Review — S4-QC — calculation runs stop recording parameter packages — round 2 (fix round)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074), 2026-12-10 |
| Reviewed branch / commit | `task/S4-QC` head `cdbbbf9`; scope = fix round only, `git diff 9e604e3..cdbbbf9` (13 files; round-1 review commit `9e604e3`) |
| Inputs read | The fix-round diff and every changed file: `tests/db/test_s4qc_api.py`, `src/peep/analysis/allocations.py` and `runs.py` (docstrings), `docs/adr/DR-075.md`, `registers/register_data.py`, `csv/ADR.csv`, `csv/Open_issues.csv`, `PEEP_Registers.xlsx`, `src/T_governance.md`, `tasks/S4-QC/{DECISIONS,TASK_BRIEF,RESULT_r1,RESPONSE_r1}.md`. My round-1 review `REVIEW_claude_S4QC_r1.md` (findings and plants R15, KB-6). Touched code: `allocations._definitions/_definition/_target/_unrecorded/unadopted_ranges/allocation_findings/adopt_definitions` (code under the new and changed tests; l.173/l.199 callers for OI-153), `runs._reader` (KB-6 seam), `src/peep/revision/service.py` l.780 (replay accepts FROZEN and SUPERSEDED, for plant N5), `tests/db/conftest.py` (per-test database, to run plants in parallel), `registers/build_registers.py` (rebuild check). Owner answers as given in the lead's task message (2026-12-10 question card). `RESPONSE_r1.md` read after my runs and plants were recorded |
| Outcome | **ACCEPT** (both MINOR findings verified closed; no new CRITICAL, MAJOR or MINOR finding; two OBSERVATIONS) |

## Validation runs (quoted)

Plants each in a fresh `git archive cdbbbf9` copy under `/tmp/r2p/<id>`, run with `PYTHONPATH=<copy>/src` from the copy
(checked: `peep.__file__` = `/tmp/r2p/R15/src/peep/__init__.py`). DB `host=/tmp/pg port=5544`, `PEEP_REQUIRE_DB=1`;
each test creates its own database (`conftest.database`), so copies ran in parallel.

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/db/test_s4qc_api.py tests/db/test_s2st_api.py tests/contracts` (on `cdbbbf9`) | `451 passed in 282.71s (0:04:42)` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (`register_data.py`) | `RECON 115 []`, `ADR 75 []`, `OPEN 111 []` |
| 5 | migration chain | no file under `migrations/` in the fix round (`git diff --stat 9e604e3..cdbbbf9 -- migrations` empty) |
| 6 | product code | `git diff 9e604e3..cdbbbf9 -- src`: two docstring lines only (`allocations._ranged`, `runs.py` module docstring PROPOSED → APPROVED) |
| 7 | register rebuild in a copy (`build_registers.py`) vs committed | `recon 115 adr 75 decisions 33 issues 78`; CSVs and `T_governance.md` identical; xlsx cell contents equal (`True`) |

## Known bug types (from the brief) — fix-round part

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-5 | `::test_run_findings_about_unrecorded_ranges` | pass | R15: `unadopted_ranges` over `_unrecorded(c, revision)[:1]` | **yes** — `1 failed, 5 passed`; `Right contains one more item: 'port.ac_3ph.v_ll_rms_required: params.core 1.2.0 declares a permitted range (> 0 V) …'` (SURVIVED in round 1) |
| KB-6 | `::test_frozen_revision_reads_only_its_pins` (new) and `::test_run_never_writes_section_a` (parent replay) | pass | KB-6: `_reader` `cache[key] = _target(c, revision, key)[0]` (frozen reads like a draft) | **yes** — `2 failed, 4 passed`; new test: `assert ('PARTLY_REPLAYED' == 'REPRODUCED')` |

## KB-6 test: public path, not tautological

- Path: HTTP only (`setup`, `run`, `POST /revisions/{id}:submit`, `freeze`, `publish` = package publish through the
  API helper of `test_s2st_api`, `POST /revisions/{id}:replay`); the pin list is read from the database only as an
  assertion (`params_core_pins`).
- Not tautological: the expected value is the frozen run's own `output_hash` taken before 1.2.0 exists, and a
  precondition asserts the frozen run had no range violation; reading 1.2.0's range at replay changes the output.
  Plants KB-6 and N4 (two different seams) both fail it.
- Docstring says "the newer range does not reach it (no finding)"; the test does not assert findings — the output-hash
  equality covers the same thing. No change needed.

## Planted defects (reviewer's own, fix round)

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| R15 | `unadopted_ranges`: `… for k, d in _unrecorded(c, revision)[:1]]` (round-1 plant) | `test_s4qc_api.py` | KILLED (`1 failed, 5 passed`) | `::test_run_findings_about_unrecorded_ranges` |
| KB6 | `_reader`: `cache[key] = _target(c, revision, key)[0]` (round-1 KB-6 plant) | `test_s4qc_api.py` | KILLED (`2 failed, 4 passed`) | `::test_run_never_writes_section_a`, `::test_frozen_revision_reads_only_its_pins` |
| N1 | `allocation_findings`: `blocking += unadopted_ranges(c, revision)[1:]` (drops the first blocking line in run and P1) | `test_s4qc_api.py` | KILLED (`1 failed, 5 passed`) | `::test_run_findings_about_unrecorded_ranges` |
| N2 | `unadopted_ranges`: `show_range(d.validity, None)` (unit dropped from the blocking line) | `test_s4qc_api.py` | KILLED (`1 failed, 5 passed`) | `::test_run_findings_about_unrecorded_ranges` |
| N3 | `_unrecorded`: `if adopt` (drops `and not is_pinned`) | `test_s4qc_api.py` | SURVIVED (`6 passed`) — **equivalent**: `_definitions` ranks pinned rows first, then by version, so a pinned newest version becomes `used` and `adopt` is already false | — |
| N4 | `_definition`: `return _definitions(c, revision, key)[1]` (replay/freeze read the newest visible version) | `test_s4qc_api.py` | KILLED (`2 failed, 4 passed`) | `::test_run_never_writes_section_a`, `::test_frozen_revision_reads_only_its_pins` |
| N5 | `_reader`: `live = wp2.revision_state(c, revision) != "FROZEN"` (a SUPERSEDED revision reads like a draft) | `test_s4qc_api.py` + `test_s2st_api.py` | **SURVIVED** (`57 passed`) | — → PR-S4QC-008 |

7 plants: 5 KILLED, 1 equivalent, 1 SURVIVED (pre-existing gap, behaviour unchanged by S4-QC).

## Author's pre-hand-over check re-run (`RESPONSE_r1.md` §3)

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| 1: R15 KILLED by `::test_run_findings_about_unrecorded_ranges` | `1 failed, 5 passed` (same test) | yes |
| 2: KB-6 `_target` always, KILLED with `'PARTLY_REPLAYED' == 'REPRODUCED'` | same message on `::test_frozen_revision_reads_only_its_pins` | yes |
| 4: `reversed(_unrecorded(...))` KILLED | `1 failed in 6.34s` | yes |
| §4 run `451 passed` | `451 passed in 282.71s` | yes |

## Round-1 findings

| ID | Sev. | Response | Check | Closure |
|---|---|---|---|---|
| PR-S4QC-001 | MINOR | New KB-6 shared test; brief and RESULT name it; T2-01 kept as regression with the reason | Test passes, goes through HTTP, fails under the KB-6 plant and N4; brief §4 KB-6 row and RESULT_r1 KB-6 row updated | VERIFIED_CLOSED |
| PR-S4QC-002 | MINOR | KB-5 asserts the exact list of blocking lines in the IN_REVIEW run and in P1 | R15, N1, N2 and author's reversed plant all KILLED | VERIFIED_CLOSED |
| PR-S4QC-003 | OBS | Owner Q3 = accept | DECISIONS Q3 row "accept … one sentence added to DR-075 item 4"; DR-075 item 4 and the register row carry the sentence | VERIFIED_CLOSED |
| PR-S4QC-004 | OBS | Owner Q4 = keep text | Note and blocking text unchanged in code; DECISIONS Q4 row "keep the approved text"; DR-075 item 3 records it | VERIFIED_CLOSED |
| PR-S4QC-005 | OBS | Docstring corrected | `allocations.py:313` | VERIFIED_CLOSED |
| PR-S4QC-006 | OBS | OI-152 description extended (run_current = true) | `register_data.py` OI-152; rebuilt registers match | VERIFIED_CLOSED |
| PR-S4QC-007 | OBS | Recorded as OI-153 | See records check; one wording nit, PR-S4QC-009 | VERIFIED_CLOSED |

## Records against the owner answers

- DECISIONS.md: header line for the post-review card; S4QC-N-01 and S4QC-N-02 Status `APPROVED (owner, 2026-12-10)`;
  Q3 `accept`, Q4 `keep the approved text`; Q1/Q2 unchanged. Matches the owner answers.
- DR-075: file Status `APPROVED (owner, 2026-12-10, question card …)`; register row Status `APPROVED (owner, 2026-12-10;
  tasks/S4-QC/DECISIONS.md Q1–Q4, S4QC-N-01, S4QC-N-02)`; ADR.csv, xlsx and `T_governance.md` rebuilt from the same
  data (check 7). Closure gate "S4-QC merge" kept.
- Nothing else is marked APPROVED: OI-152 and OI-153 stay `OPEN … PROPOSED`. `RESULT_r1.md` still says PROPOSED in its
  round-1 text (l.21, 32, 88); that is the round-1 record, superseded by `RESPONSE_r1.md` §2 — acceptable.
- OI-153: accurate. `adopt_definitions` is called at l.173 (with `extra`) and l.199 (after the instance exists), and
  every FIXTURE definition read is in params.core, which is why R11–R13 survived; options and owner WP5 are sensible;
  stage S4. Unique ID, rows in sync.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4QC-008 | OBSERVATION | `runs._reader` l.651; KB-6 shared tests | A defect that lets a SUPERSEDED revision read like a draft survives the KB-6 tests and `test_s2st_api.py`. Replay accepts SUPERSEDED (`revision/service.py` l.780), so this is reachable; no S4-QC test makes a SUPERSEDED revision. Behaviour is correct and unchanged from main; a test gap, not a defect of this round | N5: `57 passed` | Add a SUPERSEDED replay to `test_frozen_revision_reads_only_its_pins` later, or add a line to OI-153 | — | NEW |
| PR-S4QC-009 | OBSERVATION | OI-153 description | "single-line defects … survive 90 tests": only R11 was run against 90 tests; R12/R13 were run against 56 | round-1 table R11–R13 | Say "survive the WP5 allocation and run tests" when OI-153 is next touched | PR-S4QC-007 | NEW |

## Acceptance-criteria check

Unchanged from round 1 (AC-1…AC-6 MET); the AC-5 note "blocking list completeness not pinned by a test" is resolved
by the PR-S4QC-002 fix.

## Validation-claims check

No unsupported claims. Every author claim I re-ran reproduced (plants 1, 2, 4; 451 passed; ruff; openapi; register
counts).

## Items the reviewer could not verify

The owner answers themselves (question card in the lead chat); checked against the lead's task message only.

## Decisions the reviewer believes need the owner

None.
