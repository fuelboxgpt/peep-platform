# S4-QC — response to review round 1 (author rework and self-check)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_S4QC_r1.md` (reviewed `bd1ebf5`, outcome ACCEPT_WITH_OBSERVATIONS: PR-S4QC-001…007, two MINOR, five OBSERVATION) |
| Branch | `task/S4-QC`; fixes in `bdb2d52` on top of the review commit `9e604e3`. Not rebased, not force-pushed |
| Owner answers | 2026-12-10, question card in the lead chat: S4QC-N-01, S4QC-N-02 and DR-075 APPROVED; Q3 (PR-S4QC-003) = accept; Q4 (PR-S4QC-004) = keep the approved note text. Recorded in `DECISIONS.md`, `docs/adr/DR-075.md` (Status, items 3–5) and the DR-075 register row |
| Python | Tests and records only. Product code: two docstrings (`allocations._ranged`, PR-S4QC-005; `runs.py` module docstring "DR-075 PROPOSED" → "APPROVED"). No behaviour change, so the full suite was not re-run (lead's instruction) |

## 1. Findings

| ID | Sev. | Response | What changed | Proved by |
|---|---|---|---|---|
| PR-S4QC-001 | MINOR | ACCEPTED | New dedicated KB-6 shared test `test_s4qc_api.py::test_frozen_revision_reads_only_its_pins`: a design frozen on params.core 1.1.0 with headroom −0.1 (no range violation then), params.core 1.2.0 published, replay REPRODUCED with the frozen run's output hash, pins unchanged. The KB-1 frozen-parent replay stays. Brief §4 KB-6 row and RESULT_r1 KB table now name both; T2-01 kept as a regression test with the reason it cannot see this bug type | `tests/db/test_s4qc_api.py` (end); `TASK_BRIEF.md` KB-6 row; `RESULT_r1.md` KB-6 row | §3 plants 2, 3, 5: KILLED by `::test_frozen_revision_reads_only_its_pins` (`'PARTLY_REPLAYED' == 'REPRODUCED'`) |
| PR-S4QC-002 | MINOR | ACCEPTED | KB-5 asserts the exact list of blocking lines `[blocking(HEADROOM, ">= 0"), blocking(V_REQ, "> 0 V")]` on the IN_REVIEW run and in P1 of its release check | `tests/db/test_s4qc_api.py::test_run_findings_about_unrecorded_ranges` | §3 plant 1 (reviewer's R15) and plant 4: KILLED |
| PR-S4QC-003 | OBS | Owner: Q3 = accept | DR-075 item 4 now says the draft range follows the newest published package also when it removes or loosens a range; same sentence in the register row; Q3 row in `DECISIONS.md` | records only |
| PR-S4QC-004 | OBS | Owner: Q4 = keep text | Note text unchanged; Q4 row in `DECISIONS.md`; DR-075 item 3 records that entering a value also records the package | records only |
| PR-S4QC-005 | OBS | ACCEPTED | `_ranged` docstring: "Not used by a run: a DRAFT or IN_REVIEW run reads ``_target``, a replay ``_definition``." | `src/peep/analysis/allocations.py:313` |
| PR-S4QC-006 | OBS | ACCEPTED | OI-152 description: "a WORKING freeze then also accepts that run as current (run_current = true; PR-S4QC-006)" | `register_data.py` OI-152; registers rebuilt |
| PR-S4QC-007 | OBS | ACCEPTED as a new OI | Not covered by any existing OI (searched the OPEN register for `adopt_definitions` and two-package tests): recorded as **OI-153** (OPEN, PROPOSED; WP5 owner; options: add a two-package FIXTURE test, or accept the gap). OI-154 not used | `register_data.py` OI-153; registers rebuilt (`issues 78`) |

## 2. Decisions now recorded

| Item | Status before | Status now |
|---|---|---|
| DR-075 | PROPOSED | APPROVED (owner, 2026-12-10); ADR file Status and register Status in sync, Closure gate "S4-QC merge" unchanged (`tests/contracts` pass) |
| S4QC-N-01 | PROPOSED | APPROVED (owner, 2026-12-10) |
| S4QC-N-02 | PROPOSED | APPROVED (owner, 2026-12-10) |
| Q3 (PR-S4QC-003) | — | accept |
| Q4 (PR-S4QC-004) | — | keep the approved note text |

## 3. Planted defects (round-1 fix)

Each alone in a fresh `git archive bdb2d52` copy, run with `PYTHONPATH=<copy>/src` (checked: `peep.__file__` in the
copy), `pytest -q -x` on the named test.

| # | Defect (one line) | Test run | Result | First failing test |
|---|---|---|---|---|
| 1 | R15: `unadopted_ranges` over `_unrecorded(c, revision)[:1]` (IN_REVIEW blocking lists the first range only) | `::test_run_findings_about_unrecorded_ranges` | KILLED (`1 failed`; was SURVIVED in review) | `::test_run_findings_about_unrecorded_ranges` |
| 2 | KB-6 (reviewer): `_reader`: `cache[key] = _target(c, revision, key)[0]` (always) | `::test_frozen_revision_reads_only_its_pins` | KILLED (`'PARTLY_REPLAYED' == 'REPRODUCED'`; T2-01 alone was SURVIVED) | `::test_frozen_revision_reads_only_its_pins` |
| 3 | KB-6 (author): `live = … in ("DRAFT", "IN_REVIEW", "FROZEN")` | `::test_frozen_revision_reads_only_its_pins` | KILLED (`1 failed`) | `::test_frozen_revision_reads_only_its_pins` |
| 4 | `unadopted_ranges` over `reversed(_unrecorded(...))` (blocking lines out of order) | `::test_run_findings_about_unrecorded_ranges` | KILLED (`1 failed`) | `::test_run_findings_about_unrecorded_ranges` |
| 5 | `live = … in ("DRAFT", "IN_REVIEW", "FROZEN", "SUPERSEDED")` | `::test_frozen_revision_reads_only_its_pins` | KILLED (`1 failed`) | `::test_frozen_revision_reads_only_its_pins` |

## 4. Runs on `bdb2d52` (quoted)

| Command | Output |
|---|---|
| `PEEP_TEST_DSN=… PEEP_REQUIRE_DB=1 nice python3 -m pytest -q tests/db/test_s4qc_api.py tests/db/test_s2st_api.py tests/contracts` | `451 passed in 243.50s (0:04:03)` |
| `pytest -q tests/db/test_s4qc_api.py` | `6 passed in 25.43s` |
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| `python3 registers/build_registers.py` | `recon 115 adr 75 decisions 33 issues 78` |
| register ID duplicates | `RECON 115 []`, `ADR 75 []`, `OPEN 111 []` |
| migrations | none in the change set; chain unchanged (one head `0025`, review run 5) |

Full suite not re-run: no product behaviour change (two docstrings only).

## 5. Open

- OI-152 and OI-153 stay OPEN (out of S4-QC scope).
- Reviewer's unverified items (`GET /revisions/{id}/impact` for OI-152; read-through definitions with ranges in real
  packages) unchanged.
