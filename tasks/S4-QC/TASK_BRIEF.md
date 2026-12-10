# Task brief — S4-QC — Calculation runs stop recording parameter packages

| Field | Value |
|---|---|
| Stage | S4 (first task) |
| Branch | `task/S4-QC` (from `main` at `4fb213c`, merge of PR #38) |
| Written by | the lead (Opus), 2026-12-10. `stage-planner` not run for this task: the change is one owner decision already taken (DR-064 item 13), small and inside S2 code |
| Built by / reviewed by | builder (Opus) / task-reviewer (Opus), each in its own agent |
| Register ID ranges | DR-075; OI-152…154; RC-154…156; no migration expected (0026 reserved, unused unless needed) |
| Brief status | OWNER DECISIONS ANSWERED (2026-12-10, question card) |

## 1. Scope

**Built.** A calculation run no longer writes lockfile section A. Today a run on a DRAFT revision first calls
`allocations.adopt_definitions` (`src/peep/analysis/runs.py` ~l.1121), which pins the package of every parameter
definition the rules read — and, where the pinned version declares no validity range but a newer published version
does, pins that newer version. That write changes the lockfile without raising the revision's edit counter (ETag), so a
client holding the old ETag can still write (PR-S2ST-020, MINOR). Owner decision Q-C = (b), 2026-12-09 (DR-064 item 13):
runs stop recording packages; allocations and submit already record them and they raise the ETag.

After the change:
- A DRAFT run reads exactly what it reads today (`_reader` → `allocations._target`: the pinned version, or the newest
  visible one where only that declares a range). Only the pin write is removed. The plan document already contains the
  range (PR-S2ST-003), so the run's inputs/plan hashes, verdict and staleness are unchanged.
- Allocations (create/update, `allocations.py` l.173, l.199) and submit (`lockfile.write_header` →
  `pin_referenced_packages`) keep recording packages, as today.
- The NOTE line "…now applies to this design; that package is recorded in lockfile section A" can no longer be true on
  a run; it is replaced per owner answer Q1.
- Docstrings that say "a DRAFT run has pinned that package" (`runs._reader`, `allocations.adopt_definitions`,
  `allocations.unadopted_ranges`, the IN_REVIEW blocking finding text "submitting, an allocation or a run records the
  package") are corrected.
- Existing tests that assert a run pins (`tests/db/test_s2st_api.py` around l.991, 1044–1047, 1065, 1093 and any
  others found) are changed to the decided behaviour — each change named in the result, none deleted.

**Not built.** No change to what a frozen revision or a replay reads (they read section A only, S1 T2-01); no change to
allocations, submit, freeze checks P1/P7/P8 or section C/D/E; no data migration (runs stored before the task keep their
recorded `lockfile_hash`; pins they made stay).

Sources: AIB §6.3 (P1, P7, P8); S1 §4.6 (section A content); DR-064 item 13; PR-S2ST-020 (`tasks/S2/REVIEW_claude_S2ST_r3.md`).

## 2. Acceptance criteria

| AC | Criterion (testable) | Source |
|---|---|---|
| AC-1 | A run on a DRAFT, with a newer unrecorded range in play, leaves section A, the lockfile sections hash and the revision ETag byte-for-byte unchanged (also on an idempotent repeat of the same run request) | DR-064 #13 |
| AC-2 | That run's verdict, rule results, plan hash and inputs hash are the same as today's run gives (same range read) | PR-S2ST-013 |
| AC-3 | Submit after such a run pins the newer package; the run stays current (not stale); a WORKING freeze passes P1, P7, P8; replay is REPRODUCED | AIB §6.3 |
| AC-4 | Allocation create/update still pins and raises the ETag (unchanged behaviour) | DR-064 #13 |
| AC-5 | The run's findings follow owner answer Q1 (note or no note); an IN_REVIEW run keeps today's blocking finding, with corrected wording | §3 |
| AC-6 | A frozen revision and its replay read only its own pins after newer packages are published (existing T2-01 test passes unchanged) | S1 T2-01 |
| AC-7 | Full suite passes; changed test expectations listed one by one in `RESULT_r1.md` | tasks/README.md |

## 3. Owner decisions — asked as one question card BEFORE the task is built

| Q | Question in plain words | Options (recommended first) | Impact of each | Owner answer (date) |
|---|---|---|---|---|
| Q1 | A newer parameter package sets a permitted range (e.g. "headroom must be ≥ 0"); a draft design has not recorded it yet. The run already checks against the newer range. Today the run records it and says so. After the change the run no longer records it. What should the run tell the engineer? | (a) A note on the run: "the permitted range … from package … is checked here; it is recorded in the design when you submit or save an allocation"; (b) say nothing on the run | (a) the engineer knows why the range applies and when it is fixed in the design; one line per range, no effect on the verdict. (b) quieter, but a range appears on results with no explanation until submit | **(a)** — owner, 2026-12-10 |
| Q2 | Until a draft records the package, a still newer published package could change the range again, and the next run would check against that one (the earlier run is then shown as out of date, correctly). Today the first run "locks in" the range | (a) Accept: in draft the range follows the newest published package until submit or an allocation records it; (b) make draft runs read only recorded packages (the newer range would then be missed in draft runs and only show at submit) | (a) safe: results always use the newest range and stale runs are flagged; small change. (b) draft results could pass a check that submit then fails — not recommended | **(a)** — owner, 2026-12-10 |

## 4. Known bug types — one shared test each

Shared tests go in `tests/db/test_s4qc_api.py` (HTTP through the test client, as `test_s2st_api.py` does).

| KB | Bug type (plain words) | Where it was seen before | Shared test (file::name) | Public path | What it asserts |
|---|---|---|---|---|---|
| KB-1 | Some run path still writes a section A pin (first run, repeated idempotency key, run after a range change, run in a child draft) | PR-S2ST-020 | `test_s4qc_api.py::test_run_never_writes_section_a` | `POST /revisions/{id}/runs`, `GET /revisions/{id}`, `GET …/lockfile` | pins, lockfile sections, ETag identical before/after each run variant |
| KB-2 | Removing the pin also changes what the run reads (reads the pinned no-range version) → a FEASIBLE that should be INCOMPLETE | PR-S2ST-013 | `::test_draft_run_still_checks_the_newer_range` | run with headroom −0.1 | verdict INCOMPLETE, rule ERROR / method PARAM_RANGE_VIOLATION, as on `main` |
| KB-3 | The run becomes stale or not reproducible after submit records the package (range or lockfile wrongly part of the staleness key) | PR-S2ST-003 | `::test_submit_after_run_keeps_run_current_and_freeze_passes` | run → submit → WORKING freeze → replay | run current, P1/P7/P8 pass, REPRODUCED |
| KB-4 | Submit or allocation stopped pinning together with the run (regression) | — | `::test_allocation_and_submit_still_record_the_package` | allocation create, submit | pins grow, ETag raised |
| KB-5 | Note text still claims the run recorded the package, or the note appears where it should not (IN_REVIEW, frozen, nothing to adopt) | NOTE in `adopt_definitions` | `::test_run_findings_about_unrecorded_ranges` | run in DRAFT / IN_REVIEW | findings match Q1; IN_REVIEW blocking text has the corrected wording, one line per unrecorded range (PR-S4QC-002) |
| KB-6 | A frozen design reads a newer package after the change | S1 T2-01, PR-S2ST-013 plant B | `test_s4qc_api.py::test_frozen_revision_reads_only_its_pins` and the frozen-parent replay in `::test_run_never_writes_section_a` (review r1 PR-S4QC-001: the existing `test_s2st_api.py::test_t2_01_publishing_newer_packages_leaves_a_frozen_revision_unchanged` stays as a regression test but cannot see this bug type, its frozen pins already declare a range) | replay | unchanged |

## 5. Probe types that apply

- **P2** headroom −0.1 and −0.0 with the newer range unrecorded (INCOMPLETE vs PASS).
- **P3** publish a further FIXTURE package version between two draft runs (Q2 behaviour; earlier run stale).
- **P4** freeze after run+submit, replay, tamper a section A pin → integrity failure as today.
- **P5** a design run on `main` (run pinned 1.2.0) upgraded to the branch: reads, freezes and replays unchanged.
- **P6** write with the ETag held before the run → still accepted after the change (nothing changed), and rejected
  with 412 after an allocation that pinned.
- **P8** run × allocation × submit × freeze × replay × IN_REVIEW blocking finding.
- P1, P7 not applicable (no new input or formula).

## 6. Out of scope / deferred in writing

- Run findings and manifest are not part of replay verification (OI-074, S9) — unchanged.
- Raising the ETag on any other lockfile write that may exist is not in scope; the builder lists any found as a new OI
  (OI-152…).
