# Review — S2 (whole stage) — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (stage reviewer, DR-061; no part in the authoring or in the round-1 fixes), 2026-12-09 |
| Reviewed branch / commit | `task/S2-ST` at `65b068a` (worktree `/tmp/wt-s2st`); fix diff `git diff origin/main...HEAD` against `main` at `bc378dc` |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S2/REVIEW_claude_S2ST_r1.md`; `tasks/S2/RESULT_r1.md`; `tasks/S2/DECISIONS.md`; `docs/adr/DR-064.md`, `DR-062.md`; `migrations/sql/0014_s2_stage_review.sql`, `migrations/versions/0014_s2_stage_review.py`; the diff of `src/peep/analysis/runs.py`, `allocations.py`, `plan.py`, `src/peep/parameters/service.py`, `definitions.py`, `src/peep/revision/service.py` (milestones, replay, quarantine), `milestones.py`, `requirements.py`, `src/peep/design_model/revision_port.py`, `src/peep/api/routes/revisions.py`; `tests/db/test_s2st_api.py` (all), helpers in `tests/db/api_support.py`, `conftest.py`, `test_s2runb_api.py`, `test_s2rel_api.py`, `test_s2meth_api.py`, `test_s2runa_api.py`; register diff (`register_data.py`: RC-087…089, DR-064, OI-063…073), `T_governance.md` diff; `tasks/HANDOFF.md` §5 |
| Outcome | **REWORK_REQUIRED** — one prior MAJOR is only partly fixed (PR-S2ST-003; new finding PR-S2ST-013, MAJOR). Also new: 3 MINOR, 2 OBSERVATION. Nine of the twelve round-1 findings are closed |

What holds: eleven of the twelve fixes do what the result report says, through HTTP and PostgreSQL, and each of the
four MAJOR fixes has a test that fails when the fix is taken out. Migration 0014 applies on an empty database and on a
database that holds runs, results and frozen designs made with `main`. Tampering with stored results or the evidence
document is now caught on replay (quarantine, security event, HTTP 409). What does not hold: a negative headroom or a
negative required voltage can still end as TC-05 PASS, assessment FEASIBLE and a WORKING freeze recorded as PASS —
the exact output of the round-1 probe — on three paths through the public API (PR-S2ST-013).

Words used: a *rule* is a design check such as TC-05 ("the DC link voltage is high enough"); a *run* is one calculation
of the methods and rules of a design; the *assessment* is the run's verdict; a *freeze* makes a design read-only; a
*replay* repeats the calculation of a frozen design; a *pin* is a package version recorded in the design's lockfile;
*validity range* is the permitted range a parameter definition declares (new in `params.core` 1.2.0).

## Validation run

Environment for every command: `PYTHONPATH=/tmp/wt-s2st/src PEEP_REQUIRE_DB=1 PEEP_TEST_DSN="host=/tmp/pg5551 port=5551 user=postgres dbname=postgres"`.
The full suite was not re-run here (the lead ran it on this commit: 2,323 passed, 267 skipped).

| # | Command | Real output |
|---|---|---|
| 1 | `python3 -m pytest -q -p no:cacheprovider tests/db/test_s2st_api.py tests/db/test_s2rel_api.py tests/db/test_s2runb_api.py tests/api tests/contracts` | `631 passed in 172.13s (0:02:52)` (includes OpenAPI-file-equals-served-schema and registers-in-sync) |
| 2 | `ruff check src tests migrations` | `All checks passed!` |
| 3 | `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | Planted defects, in a copy of the tree (`/tmp/s2st-r2-scratch/plant`, source restored after each; `diff -rq` against the worktree: none). Each run: `tests/db/test_s2st_api.py` plus the two XS2 chain tests (38 tests) | see the table below |
| 5 | Legacy database: `git worktree add --detach /tmp/s2st-r2-scratch/main origin/main`; database `r2_old` migrated to 0013 and filled **with the `main` code** through HTTP (frozen design A; draft B; in-review C; frozen design D with headroom −0.1, FEASIBLE on `main`); then `alembic upgrade head` and every later call **with the fix-branch code** | `alembic: [('0014',)]`; 4 runs, 4 results with no definition-version link, 4 assessments with no coverage; results quoted under "Legacy database" and in PR-S2ST-013, -014 |
| 6 | Probe scripts on a fresh database `r2_probe` (created empty, `alembic upgrade head`), using the repo's helpers `Stack`, `setup`, `run`, `frozen`, `tamper`; tampering as superuser with `ALTER TABLE … DISABLE TRIGGER USER`, as the repo's N-03/N-04 tests do | quoted as "Probe" below |

Scratch databases and the scratch worktree were removed afterwards; `git status --short` in the worktree showed nothing
before this file was written.

Planted defects (does a test notice when the fix is taken out?):

| Fix taken out | Result |
|---|---|
| PR-001 (a): `if stage and wp2_milestones.locked(stage, passed):` → `if False:` (`parameters/service.py:411`) | `3 failed, 35 passed` — `test_t2_19_…`, `test_n14_only_values_locked_…`, `test_n14_a_newer_definition_version_…` |
| PR-002: `… or unresolved or structural` removed from `assess` (`runs.py:431`) | `4 failed, 34 passed` — `test_t2_17_…`, `test_open_cv02_findings_…`, both XS2 chain tests (as-built case). `test_structure_undetermined_makes_the_assessment_incomplete` still passed (PR-S2ST-018) |
| PR-003: rule-time range check forced empty (`runs.py:349`) | `2 failed, 36 passed` — the two `test_a_rule_reading_an_out_of_range_…` tests |
| PR-003: entry check and allocation check removed (`parameters/service.py:213`, `allocations.py:340`) | `4 failed, 34 passed` — `test_out_of_range_values_are_refused_at_entry`, `test_a_requirement_value_allocated_…`, `test_a_rule_reading_an_out_of_range_requirement_…`, `test_t2_01_…` |
| PR-004: `bad = stored_result_findings(…)` → `bad = []` (`runs.py:881`) | `6 failed, 32 passed` — all four reviewer-probe tests, the sha256 test, the links/definition-version test |
| PR-010: `IF st IN ('FROZEN','SUPERSEDED')` → `IF false` in `wp2.tr_no_result_when_frozen` (migration 0014) | `1 failed, 37 passed` — `test_the_database_refuses_run_records_for_a_frozen_revision` |

Probe results that found nothing wrong (kept as evidence of what was tried):

- **Tampering on a frozen design, each followed by `POST :replay`** (item 7 of the brief). Stored method output set
  to 1.0; rule result FAIL with assessment INFEASIBLE; evidence document rewritten with a matching sha256;
  `output_hash` set to zeros; assessment reasons only; rule explanation only; assessment coverage only; one output row
  deleted; the assessment row deleted → every one: `409 LOCKFILE_INTEGRITY_FAILURE`, one row in
  `wp2.replay_quarantine`, one audit event `SECURITY:LOCKFILE_INTEGRITY_FAILURE`, a stored report with outcome
  `INTEGRITY_FAILURE`, and the next replay refused `409`. A fully consistent forgery (output rows, evidence document,
  embedded hash and `output_hash` all changed together) → `201 NOT_REPRODUCED` with "stored (1.0, 'OK'), replay
  (616.2435598040763, 'OK')" — never REPRODUCED. The same check works on a run stored before migration 0014 (legacy
  frozen design A, result row changed → `409`, "the stored results do not give the run's output_hash").
  The evidence document is stored in the database (`wp2.artifact.content`, `storage_uri db:sha256:…`); there is no
  file on disk to tamper with. Reads are still not checked (option D-3 b, not built, as the report says): the changed
  values are served by `GET /runs/{id}/results` until a replay is run.
- **Assessment (AIB §6.2, item 6).** Reference design as built: `COMPLETED_WITH_FINDINGS`, `INCOMPLETE`, counts
  PASS 1, six reason lines "STRUCTURAL FINDING: CV-02 …TH_CASE…"; release check P6 failed (14 findings), P8 failed
  ("assessment is INCOMPLETE … not FEASIBLE"); WORKING freeze assessment `UNKNOWN`; replay `REPRODUCED`. Six terminals
  declared NOT_CONNECTED: `COMPLETED`, `FEASIBLE`, P8 passed, release check fails P1, P6, P9 only. Unresolved analysis
  in the plan: `INCOMPLETE`, reason "UNRESOLVED METHOD BINDING: sys/inverter[1]::DC_LINK_MIN_VOLTAGE …", no method
  output. STRUCTURE_UNDETERMINED: the repo test passes (but see PR-S2ST-018). The line "the verdict covers allocated
  rules only … not evaluated: TC-06 at sys/inverter[1]" appears on the run document (`outputs.assessment.coverage`),
  the run response (`assessment_coverage` and a NOTE finding), the freeze result (`assessment_basis` and a P5 line)
  and the release check (P8 finding) — in the FEASIBLE and in the INCOMPLETE case. A method that names a port the
  stage does not have: run `FAILED`, "PATH_NOT_FOUND: input v_ll_req binds port:AC_OUTT, but the stage object at
  sys/inverter[1] has no port AC_OUTT (ports: AC_OUT, DC_IN, GATE_HI, GATE_LO)" (repo test, passed).
- **Range at entry.** Headroom −0.1 → `422 PARAM_RANGE_VIOLATION`; −10 % → 422; named `@1.1.0` → 422; INTERVAL form
  and an operating-point context are refused by the definition itself. Required voltage 0, −415 V, −415000 mV → 422.
  Requirement −415 V or −415000 mV allocated to TC-05 on a design that pins `params.core` 1.2.0 → 422.
- **Lock stages (item 3; S1 T2-19 as quoted in round 1 and in `milestones.py`).** Milestone recorded on a draft
  (`201`, with actor and time); change of a value locked at that stage → `409 LOCK_STAGE_PASSED`; also refused: taking
  the lock off, a status-only change, moving the lock to a later stage, entering a new value as already locked.
  Recording the same or an earlier milestone → `409 LOCK_STAGE_PASSED`; an unknown stage → 422; on IN_REVIEW →
  `409 REVISION_NOT_EDITABLE`; on FROZEN → `409 REVISION_FROZEN` (also by direct SQL as `peep_wp2`). The milestone
  survives return-to-draft. S2ST-N-01 as described: a child draft of a frozen design has no milestones, keeps the
  `lock_stage` of its values, and the value is editable until the milestone is recorded again in the child.
  S2ST-N-09 as described: one value row per definition key, element and context; writing with another definition
  version replaces it in place (in both directions: 1.1.0 → 1.2.0 and back to 1.1.0).
- **Output frequency (T2-18 a).** `f_out` as an operating variable → `422 CONTEXT_VARIABLE_NOT_OPERATING`;
  `power_factor` → 201.
- **Two parameter package versions in one design (item 4; S2ST-N-05, OI-073).** Lockfile section A of the standard
  design lists `params.core` 1.1.0 and 1.2.0 and `methods.modulation` 1.0.0; all values carry definition version
  1.2.0. TC-05 margin and method outputs are identical to the same design built on `main` with 1.1.0 only
  (`PASS 23.86940777125585`; `v_dc_min 616.2435598040763` in both operating points). `POST lockfile:verify`: all five
  checks true, no mismatch. Replay: `REPRODUCED`.
- **Migration 0014 and the frozen-design guard (item 2).** New tables `wp2.revision_milestone`, `wp2.evidence_link`,
  `wp5.constraint_definition_version`: row security on and forced, tenant policy with check, insert-only (UPDATE and
  DELETE: permission denied), TRUNCATE guard; grants only to the owning module role and SELECT to `peep_integrity`.
  `tr4_no_result_when_frozen` is on `wp5.calculation_run`, `run_output`, `constraint_result`, `wp2.assessment_record`,
  `evidence`, `evidence_link`. As `peep_wp5` / `peep_wp2` on a frozen design: insert of a run output and of an
  evidence link → `REVISION_FROZEN`; a run output that names the frozen run but a draft revision id → foreign-key
  violation; an evidence link with another tenant's id → `TENANT_MISMATCH`. The guard also holds for a design frozen
  before 0014 (legacy design A). A second tenant sees 0 rows in each new table and gets 404 on milestones (GET and
  POST), run evidence, replay list and replay of the first tenant. `wp2.lockfile_runtime_pin` now has
  `tr_truncate_forbidden`. `GET /revisions/{random id}/replays` → `404 REVISION_NOT_FOUND`. Replay of a frozen design
  still works and stores no run.

Legacy database (item 5 of the brief — the case the author reports as untested, S2ST-N-07):

| Step (fix-branch code on data made by `main`) | Real result |
|---|---|
| `alembic upgrade head` on the 0013 database with data | applied; `0014` |
| `GET /runs/{id}`, `/evidence` of runs stored before | 200; assessment as stored (FEASIBLE), `assessment_coverage: null`, `links: []` |
| `POST :replay` of design A (frozen on `main`, replayed REPRODUCED on `main`) | `201`, outcome **`PARTLY_REPLAYED`**; integrity all true, `stored_results_ok: true`; `runtime.differences: ["planner: pinned peep-planner 1.0.0, now peep-planner 1.1.0"]`; the one run, which the freeze names: result **`PLAN_NOT_IN_FROZEN_CONTENT`**, "the run's plan (methods, rule instances, operating points) is not the frozen plan", no replay output hash. The calculation is **not** re-run (PR-S2ST-014) |
| Draft B, in-review C: stored run | release check P7 "STALE: plan changed since run …", P8 "assessment of run … is stale" — as S2ST-N-07 says |
| New run in B and C | `INCOMPLETE` with the six CV-02 reasons and the coverage note |
| Freeze C, replay | freeze 200 (assessment UNKNOWN); replay `PARTLY_REPLAYED`: old run `PLAN_NOT_IN_FROZEN_CONTENT`, new run `REPRODUCED` |
| New draft from frozen design D (headroom −0.1), six terminals declared, run | **`FEASIBLE`, TC-05 `PASS`, margin 86.119…** (PR-S2ST-013) |

## Prior findings — closure

| ID | Round-1 severity | Closure | Evidence |
|---|---|---|---|
| PR-S2ST-001 | MAJOR | **CLOSED** for what was built: (a) lock stages, (c, part a) output frequency, (g) evidence links and constraint definition versions. Parts (b), (c, part b), (d), (e), (f) are **not built**; they are deferred to S3 in writing (OI-068…OI-072, "PROPOSED deferral") and wait for owner decision D-1 | Lock-stage and `f_out` probes above; `GET /runs/{id}/evidence` returns links with target, element path, element kind and context; planted defect caught by 3 tests. The T2-01…T2-23 table is in `RESULT_r1.md` §2. New observation on the reach of a lock: PR-S2ST-015 |
| PR-S2ST-002 | MAJOR | **CLOSED** (D-2 a + b, PROPOSED; difference recorded as RC-087) | Round-1 probes re-run: unresolved analysis → INCOMPLETE; reference design → INCOMPLETE, P8 fails; declared NOT_CONNECTED → FEASIBLE; coverage note in all four places. Planted defect caught by 4 tests |
| PR-S2ST-003 | MAJOR | **PARTLY — NOT CLOSED** | Entry check and allocation check work on a design that pins `params.core` 1.2.0. The round-1 probe output still reproduces on three public paths: PR-S2ST-013 |
| PR-S2ST-004 | MAJOR | **CLOSED** (D-3 a, PROPOSED) | Round-1 probes 1–4 re-run: all `409 LOCKFILE_INTEGRITY_FAILURE` with quarantine and security event; `output_hash` zeros is no longer "within tolerance". Planted defect caught by 6 tests. Remaining gaps are smaller: PR-S2ST-016, -017 |
| PR-S2ST-005 | MINOR | **CLOSED** | Claim corrected in `RESULT_r1.md`; `test_a_not_applicable_rule_result_is_stored_and_read_back` passes (FIXTURE rule TC-95) |
| PR-S2ST-006 | MINOR | **CLOSED** (OI-065 built; OI-063, -064, -066 re-gated to S3, PROPOSED, D-4) | `test_a_method_bind_to_a_port_the_stage_does_not_have_fails_the_run` and its control pass; register rows read |
| PR-S2ST-007 | MINOR | **CLOSED** (record only; choice waits for D-5) | RC-088 in `register_data.py`; registers-in-sync tests pass |
| PR-S2ST-008 | MINOR | **PARTLY** | `tasks/README.md` and the review template state DR-061, Codex text struck through. `tasks/HANDOFF.md` §5 still lists "3. DR-015 fidelity levels before S2-METH." and "4. Then S2-REL (gate GE)…" (left to the lead author by the report) |
| PR-S2ST-009 | MINOR | **CLOSED** | Probe: random id and other tenant → `404 REVISION_NOT_FOUND`; sweep test over every GET route with an id passes |
| PR-S2ST-010 | MINOR | **CLOSED** | Guard probes above, also on a design frozen before 0014; planted defect caught |
| PR-S2ST-011 | MINOR | **NOT CLOSED — deferred** (no UI code; waits for D-6) | As reported; nothing to verify |
| PR-S2ST-012 | OBSERVATION | **CLOSED** | `pg_trigger` of `wp2.lockfile_runtime_pin`: `tr06_tenant, tr3_mutability, tr_truncate_forbidden` |

## New findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S2ST-013 | MAJOR | `src/peep/analysis/allocations.py:243-257` (`_definition`: the pinned package version first), `:273`, `:340` (`_requirement_range`); `src/peep/analysis/runs.py:278` (`_validity`), `:304` (`_range_errors`); `src/peep/parameters/service.py:176` (`_ranged`, entry only); `tests/db/test_s2st_api.py:422-457`; `tasks/S2/DECISIONS.md` D-4, S2ST-N-05; register OI-073 | The range check when a requirement is allocated and the range check inside the rule both read the range from the definition version **the design has pinned**. A design that pins only `params.core` 1.1.0 has no range, so both checks do nothing. Only the entry check for parameter values looks at the newest package (`_ranged`). Result: the round-1 defect is still there for (1) a new design on a fresh install whose values are written naming `@1.1.0` (the API accepts a version in the definition name) with a negative requirement; (2) every draft that existed before `params.core` 1.2.0 was published; (3) every new draft made from a design frozen before — the normal way to continue work on a frozen design. The method reports PARAM_RANGE_VIOLATION in all three, the verdict says FEASIBLE and the freeze says PASS. The two tests named for this case do not build it: they change a stored number on a design that already pins 1.2.0. `DECISIONS.md` D-4 tells the owner "a rule that reads such a value that got in earlier returns ERROR, so the verdict is INCOMPLETE"; for values that really got in earlier this is not true. S2ST-N-05 and OI-073 mention "the new ranges do not apply … until a value is entered again" but present the matter as "two versions of the package, results are the same", not as "a negative headroom is still judged feasible" | Probe 1 (fresh database, 1.2.0 published; all six values written as `…@1.1.0`, `PUT` 200; requirement −415 V `201`; `POST allocations` DIRECT → **`201`**): run `COMPLETED_WITH_FINDINGS`, **`FEASIBLE`**, TC-05 **`PASS`**, margin `895.3694077712559` (round-1 value: 895.369), method statuses `['PARAM_RANGE_VIOLATION']`; WORKING freeze `200`, assessment **`PASS`**; lockfile section A: `params.core 1.1.0` only. Probe 2 (tenant with packages up to 1.1.0; `setup(headroom=-0.1)`; then 1.2.0 published; run): `FEASIBLE`, TC-05 `PASS`, margin `86.11940777125585` (round-1 value: 86.119); release check P8 `passed: true`; WORKING freeze `PASS`. Same for a requirement −415 V allocated before 1.2.0. Probe 3 (legacy database, new draft from frozen design D): value `('inv.vsi2l.stage.headroom', '1.1.0', -0.1)`; run `FEASIBLE`, TC-05 `PASS`, margin 86.119…; P8 passed; WORKING freeze `PASS` | Make the rule-time check and the allocation check independent of which parameter package the design happens to pin, without breaking replay of frozen designs (the plan hash contains the ranges, and `test_t2_01_publishing_newer_packages_leaves_a_frozen_revision_unchanged` must keep passing). Two workable ways: (a) when a run or an allocation in a DRAFT reads a definition whose pinned version declares no range and a newer visible version does, use that version and pin its package in lockfile section A (as a value write does), so run, freeze and replay all see the same range; or (b) make the assessment INCOMPLETE whenever a method output of the run has status PARAM_RANGE_VIOLATION (the method's validity domain is pinned in section C, so it is replay-stable), and apply the newest range in the allocation check. Add the three probes as tests through HTTP (the upgrade case by publishing 1.2.0 after the values are entered, not by editing a row). Correct D-4, S2ST-N-05 and OI-073 so the owner sees the consequence in plain words | PR-S2ST-003 | NEW |
| PR-S2ST-014 | MINOR | `src/peep/analysis/runs.py:903-908`; `src/peep/revision/service.py:799-808`; `src/peep/analysis/plan.py:42`; `tasks/S2/DECISIONS.md` S2ST-N-07; `tasks/S2/RESULT_r1.md` §4, §6 item 4; `docs/adr/DR-062.md` item 2 | A design frozen before this change can no longer be replayed, and the records describe this wrongly. Actual behaviour: `201`, outcome PARTLY_REPLAYED; the run named by the freeze is PLAN_NOT_IN_FROZEN_CONTENT and is **not re-run**; the message says the run's plan "is not the frozen plan", which is false (the plan is the frozen plan; the software that fingerprints it changed). S2ST-N-07 says such a design "will replay as 'not reproduced / plan not in frozen content' … as decided in DR-062 item 2". DR-062 item 2 (APPROVED) says: "A replay on software that differs from section E still runs, lists every version difference, and passes only when the outputs match the stored output hashes or lie within the method's declared reproducibility tolerance." Here it does not run. PARTLY_REPLAYED for a design of which nothing was replayed also reads better than it is. No real frozen design is known to exist yet, hence MINOR; it becomes MAJOR once one does | Legacy-database table above (design A and D). `runs.py:905`: `if sha256_hex(plan_doc) != plan_hash:` → `report["result"] = "PLAN_NOT_IN_FROZEN_CONTENT"`, return before `run_methods` | Either (a) keep the old fingerprint for runs stored by planner 1.0.0 (plan document without `unresolved_analyses`, `structural_findings`, `coverage` and the per-instance `validity`), re-run, compare, and report NOT_REPRODUCED with the real differences (for the reference design: "assessment: stored FEASIBLE, replay INCOMPLETE") — this is what DR-062 item 2 and the S2ST-N-07 text promise; or (b) keep the behaviour, but give the run its own result and message ("stored by planner 1.0.0; this software cannot re-run it"), do not call the outcome PARTLY_REPLAYED when no run was replayed, and rewrite S2ST-N-07 to say plainly that designs frozen before the change cannot be replayed again and that this departs from DR-062 item 2. Add the legacy case as a test (a run row with a 1.0.0-shape plan hash) | — | NEW |
| PR-S2ST-015 | MINOR | `src/peep/parameters/service.py:397-415` (the only place LOCK_STAGE_PASSED is raised for values); `src/peep/analysis/runs.py:150` ("requirement … replaces the entered value"); `src/peep/revision/requirements.py`; `tasks/S2/DECISIONS.md` S2ST-N-01 | A locked value can still be changed in effect without touching it. (1) After REQUIREMENTS_BASELINE is recorded, a requirement can be created and allocated to the input whose entered value is locked; the run then uses the requirement instead of the locked value. Requirements themselves stay freely editable after "requirements baselined". (2) A second value of the same definition at an operating point is accepted with lock NONE while the design-wide value is locked. T2-19 itself passes; AIB §8.2 (as quoted in `milestones.py`) says values locked at or before a passed milestone "can change only through a change request". S2ST-N-01 does not mention either case | Probe: `port.ac_3ph.v_ll_rms_required` = 415 V entered with lock REQUIREMENTS_BASELINE; milestone recorded; change to 300 V → `409 LOCK_STAGE_PASSED`; then `POST requirements` (300 V) `201`, `POST allocations` DIRECT **`201`**; run `FEASIBLE`, TC-05 input source `{'requirement': 'REQ-AC-01'}`, margin `144.619…` (23.87 with the locked 415 V), finding "requirement REQ-AC-01 replaces the entered value in DESIGN_WIDE (415 V)"; `PUT requirements/REQ-AC-01` 300 → 200 V: `200`. Probe: `port.ac_3ph.v_ll_rms` locked design-wide at 400 V; `PUT` of the same definition at `ENV-L/OPX` = 380 V, lock NONE → `200` | Put it to the owner (question Q-2 below). If the lock is meant to hold: refuse with LOCK_STAGE_PASSED an allocation (create or delete) or a requirement edit that changes what replaces a locked entered value, and a new value of the same definition and element in another context while a locked one exists; add the negative tests. Otherwise record the limit in S2ST-N-01 | — | NEW |
| PR-S2ST-016 | MINOR | `src/peep/analysis/runs.py:879` (`if status != "FAILED":` skips `stored_result_findings`) | A database-level change that also sets the run's status to FAILED (with `output_hash` and the artefact link removed, which the table's CHECK then requires) is not treated as tampering. The changed outputs are served under a FAILED run; replay answers `201 PARTLY_REPLAYED` with "the stored run FAILED (None); the replay produced outputs" — no quarantine, no security event. It is not reported as REPRODUCED, so nothing false is claimed, but the D-3 rule "any mismatch quarantines" is not met for this case | Probe on a frozen design: `UPDATE wp5.run_output SET value = 1.0`; `UPDATE wp5.calculation_run SET status='FAILED', output_hash=NULL, outputs_artifact_id=NULL` → `GET /runs/{id}`: FAILED, `GET results`: `[1.0]`; replay `[201, "PARTLY_REPLAYED", true, [["NO_STORED_OUTPUT", […]]]]`; quarantine `[]`, audit `[]` | Treat a FAILED run that has output rows, rule results, an assessment or evidence, or no "FAILED: …" finding, or that a passed freeze names with an assessment, as an integrity failure. Add the probe as a test | PR-S2ST-004 | NEW |
| PR-S2ST-017 | OBSERVATION | `tasks/S2/RESULT_r1.md` §3 (sweep row "Stored rows served or used without a hash check"); `tasks/S2/DECISIONS.md` D-3 | The report states honestly that `wp2.evidence.fidelity` and `.status`, `calculation_run.findings` and `runtime_manifest`, the freeze evaluation and earlier replay reports are not verified on replay. Confirmed by probe. This limit is not in the owner's decision text (D-3 reads as if everything shown is checked) and has no register row. Fidelity level and review status are facts an engineer relies on | Probe: `UPDATE wp2.evidence SET fidelity='L6', status='ACCEPTED'` → served by `GET /runs/{id}/evidence`; replay `REPRODUCED`. `UPDATE wp5.calculation_run SET findings='["forged"]'` → served; replay `REPRODUCED` | Add one sentence to D-3 and an open-issue row (gate: security stage or S3). Fidelity can be checked cheaply: it is the lowest fidelity of the pinned methods of the run | PR-S2ST-004 | NEW |
| PR-S2ST-018 | OBSERVATION | `tests/db/test_s2st_api.py:346`; `tasks/S2/DECISIONS.md:31`; `tasks/S2/RESULT_r1.md` §1 note | Small record and test points. (1) `test_structure_undetermined_makes_the_assessment_incomplete` still passes with the fix removed: its design has no allocated rule, so the verdict is INCOMPLETE anyway; it proves the reason line, not that the finding decides the verdict. (2) The heading "New proposals of this fix (S2ST-N-01…08)" stands over nine rows (…N-09). (3) The note under RESULT §1 counts "three tests added after that run" and names four | Planted-defect table, row PR-002 | (1) Give that test an allocated, passing rule (FEASIBLE without the finding). (2), (3) correct the text | — | NEW |

## Acceptance-criteria check — the round-2 brief

| Item | Status | Note |
|---|---|---|
| 1. Each of PR-S2ST-001…012 re-probed through the public path; regression test for each MAJOR | MET for 001, 002, 004–007, 009, 010, 012; PARTIAL for 003, 008; deferred 011 | Closure table; planted-defect table |
| 2. Migration 0014 on a fresh database and on a database with 0013 data; guard on runs, results, assessments, evidence, evidence links; tenant isolation | MET | Validation rows 5, 6; guard probes |
| 3. Lock stages against S1 T2-19; S2ST-N-01, -N-09 | MET for the test as written | Source PDF not available to this reviewer (see below). Reach of the lock: PR-S2ST-015 |
| 4. `params.core` 1.1.0 and 1.2.0 pinned together: identical results, consistent lockfile, replay | MET | Probe above. The safety side of OI-073 is PR-S2ST-013 |
| 5. Replay of a design frozen before the plan-hash change | NOT_MET against DR-062 item 2 | PR-S2ST-014; exact behaviour in the legacy-database table |
| 6. AIB §6.2 semantics; NOT_CONNECTED gives FEASIBLE; wrong port name fails the run; coverage note in four places | MET | Probes above. The brief's "PORT_UNBOUND (OI-065)" joins two things: OI-065 is a wrong port name in a method (run FAILED, PATH_NOT_FOUND — verified); the structural finding PORT_UNBOUND does not change the verdict, by the author's reading of AIB §6.2 (RESULT §5 item 5; owner should confirm, Q-4) |
| 7. Replay integrity under direct tampering | MET, with one gap | PR-S2ST-016 (MINOR), PR-S2ST-017 (disclosed limit) |
| 8. Report claims against code; OpenAPI; ruff | MET, with the exceptions in PR-S2ST-013, -014, -018 | Validation rows 1–3 |

## Validation-claims check

No claim of simulation or physical validation was found. Claims that did not hold when run: (1) `DECISIONS.md` D-4
and `RESULT_r1.md` PR-S2ST-003 row — "a rule that reads an out-of-range value is ERROR … so the assessment is
INCOMPLETE": true only when the design pins `params.core` 1.2.0 (PR-S2ST-013). (2) S2ST-N-07 — a design frozen
before the change replays as "not reproduced … as decided in DR-062 item 2": the outcome is PARTLY_REPLAYED and the
run is not re-run (PR-S2ST-014); the report does say this statement was "by reading, not by test". The remaining
sampled claims (test names, sweep rows, register rows RC-087…089, OI-063…073, DR-064 PROPOSED, the list of what replay
does not cover) match the code and the test output.

## Items the reviewer could not verify

- The quoted source clauses (S1 Rev 0.2 §7.2 I-1, T2-11, T2-17, T2-18, T2-19; AIB Rev 1.1 §6.2, §8.2, §9.1): the
  source PDFs are not in the repository and were not available here. The quotes in round 1 and in the code were taken
  as given.
- The full suite on this commit (the lead's run is relied on), the UI unit tests (31), Playwright, Docker, CI.
- "30 of 32 new tests failed on the unfixed tree": not repeated; replaced by the planted-defect runs above.
- The behaviour of the web UI's parameter screen (which definition version it names when it writes a value).
- Concurrency (two milestone or value writes at once).

## Decisions the reviewer believes need the owner

D-1…D-7 and S2ST-N-01…09 of `tasks/S2/DECISIONS.md` stay open. New or changed questions:

- **Q-1 — Old drafts and negative inputs (PR-S2ST-013; replaces the wording of S2ST-N-05).** The new permitted
  ranges live in parameter package 1.2.0. A design that still uses package 1.1.0 — any draft made before the upgrade,
  any new draft made from an older frozen design, or a design whose values name the old version — is not protected: a
  negative headroom or required voltage is again judged FEASIBLE and frozen as PASS. Options: (a) the range check
  always uses the newest package and records that package in the design; (b) the verdict becomes INCOMPLETE whenever
  the method itself reports "input out of range"; (c) both; (d) leave until S3. Recommended: (c).
- **Q-2 — What does a recorded milestone lock (PR-S2ST-015; extends S2ST-N-01)?** After "requirements baselined",
  a locked input value cannot be edited, but a requirement can be added, changed or allocated so that the calculation
  uses another number, and requirements themselves stay editable. Options: (a) lock these paths too; (b) lock
  requirements and allocations after REQUIREMENTS_BASELINE as a whole; (c) leave as built until change requests exist
  (S3) and record it. Recommended: (a).
- **Q-3 — Designs frozen before this change (PR-S2ST-014; corrects S2ST-N-07).** After the upgrade their stored
  calculation is no longer re-run on replay; the report says "plan not in frozen content". Your decision DR-062 item 2
  says a replay on changed software still runs and reports the differences. Options: (a) keep the old fingerprint for
  old runs so they are re-run and compared (they will then show "not reproduced", with the reason, because the
  verdict rules changed); (b) accept that they cannot be replayed and say so clearly in the report and the records.
  Recommended: (a).
- **Q-4 — Unconnected ports (PORT_UNBOUND).** The author reads AIB §6.2 as naming only CV-02 and
  STRUCTURE_UNDETERMINED, so eight unbound ports do not make the verdict INCOMPLETE (they still block a RELEASE
  freeze). Confirm, or ask for PORT_UNBOUND to count as well.
- **Q-5 — What replay does not check (PR-S2ST-016, -017).** Fidelity level, review status and the finding lines of
  a run can be changed in the database without replay noticing. Options: (a) add them now; (b) record as an open item
  for the security stage. Recommended: (b), with the FAILED-status gap of PR-S2ST-016 fixed now.
