# S2-RUN-b — result report r2

| Field | Value |
|---|---|
| Task | S2-RUN PR b: calculation run, results, assessment, evidence, freeze link (`TASK_PACKET.md` rev 0.2, APPROVED; DR-057, DR-058, DR-059) |
| Branch | `task/S2-RUN-b` (from main after #29) |
| Tests | `pytest -q` with DB: 2221 passed, 267 skipped; `tests/db/test_s2runb_api.py` 32; ruff clean; OpenAPI up to date |
| Status | Review r2 ACCEPT (`REVIEW_claude_S2RUNb_r2.md`; notes 011–013 fixed); owner answers next |

## 1. What was built

| Part | Where |
|---|---|
| Migration 0012 | `migrations/sql/0012_runs_evidence.sql`: `wp5.calculation_run`, `wp5.run_output`, `wp5.constraint_result` (WP5); `wp2.artifact` (bytes in the database, content-addressed per tenant), `wp2.evidence`, `wp2.assessment_record` (WP2); RECORD triggers (insert-only), RLS, grants; `wp2.freeze_evaluation.run_id` / `run_current` |
| Run service (WP5) | `src/peep/analysis/runs.py`: inputs, method execution with kernel re-check, rule checks, assessment, hashes, records; run port `latest_run` for the freeze |
| Evidence port (WP2) | `src/peep/revision/evidence.py`: store/read artefact (re-hashed on read), evidence, assessment |
| WP2/WP3 ports | `state_port.lock_for_run` (FOR SHARE) and `runnable` (new runs in DRAFT/IN_REVIEW only, checked after the key lookup); `parameters/revision_port.contexts`, `binding_values` |
| Freeze link | `revision/service.py`: the freeze stores the latest run, whether it is current, and its assessment (S1 values); P5 lists the run line |
| Alignment | WP3's definition lookup now prefers a pinned package version, as WP5 does (PR-S2RUNA-012, DR-059 item 3) |
| Evaluator | `STATUS_CODES` passes INVALID_INPUT and PARAM_RANGE_VIOLATION from methods through as statuses |
| API | `POST /revisions/{id}/runs` (Idempotency-Key), `GET /runs/{id}`, `/results`, `/evidence`; freeze response gains `assessment`, `assessment_basis`, `run_id`, `run_current` |

## 2. Acceptance (packet §4)

| # | Criterion | Result |
|---|---|---|
| 1 | XS2 chain: requirement → DIRECT allocation to TC-05 → resolved `dc.min_voltage_2l` → run → results, assessment, evidence → WORKING freeze naming the run | Met (`test_requirement_to_run_to_evidence_to_freeze`): TC-05 PASS, margin = 650·k_mod − 415·1.05, governing ENV-RUN/OP2; V_dc,min per operating point = worksheet G-04 × 1.05; evidence CALCULATION, L1, REVIEW_REQUIRED, artefact hash = canonical JSON hash; freeze assessment PASS, `run_id` = the run, current |
| 2 | Reproducible hashes | Met: a second run gives the same input snapshot, plan, lockfile and output hashes and reuses the same artefact; the same key returns the stored run (200) |
| 3 | Per-context statuses and TC-05 states stored; UNKNOWN never defaulted | Met: PASS, FAIL, UNKNOWN (unknown requirement; missing operating value), ERROR (DPWM60, method MODEL_NOT_APPLICABLE per context); UNKNOWN_INPUT outputs have no value |
| 4 | Assessment FEASIBLE / INCOMPLETE / INFEASIBLE | Met, plus "nothing checked" → INCOMPLETE; DERIVED rule per operating point (PASS at OP1, FAIL at OP2 → INFEASIBLE) |
| 5 | RECORD rows insert-only; ownership by grants; artefact hash verified on read | Met: UPDATE/DELETE refused by triggers even for a superuser; role probes; tampered artefact → 409 ARTIFACT_HASH_MISMATCH; other tenant 404 |
| 6 | pytest, ruff, CI, review | pytest and ruff green; CI and review next |

Also: runs allowed in DRAFT and IN_REVIEW, refused when FROZEN (REVISION_FROZEN); a changed kernel file fails the run
(FAILED, no evidence); an input change makes the run stale (freeze assessment UNKNOWN, `run_current` false); a
requirement replacing an entered value is a finding; unresolved analyses and stale allocations are findings; deleting
an allocation after a run keeps the run's records.

## 3. Discrepancies found (recorded)

- **Owner of the calculation run.** M_data puts `calculation_run` in `wp5`; S1 §6.2 (KIND_INFO) lists CALCULATION_RUN
  under WP2. Built in WP5 (the module that executes it); `KIND_INFO` changed (S2RB-N-01).
- **Assessment table.** The approved packet says `wp5.assessment_record`; M_data and S1 §6.2 put `assessment_record` in
  WP2. Built as `wp2.assessment_record` (WP2), written through WP2's evidence port (S2RB-N-01).
- **Artefact scope.** M_data's `wp2.artifact` is global (UNIQUE sha256); built tenant-scoped (UNIQUE tenant, sha256)
  for RLS (S2RB-N-08). Media type JSON, not Parquet (DR-057 item 4).
- **`constraint_result` shape** (PR-S2RUNB-006). M_data: `context_id` / `governing_context_id` as uuids with FKs to
  operating contexts, an FK for the instance, `margin numeric`. Built: context keys as text (results stay readable
  after a context is renamed or removed in DRAFT), no instance FK (S2RB-N-12), margins as double precision (the
  evaluator computes in binary floating point).
- **OUT_OF_MODEL_RANGE** (D.11.3, PR-S2RUNB-005): the value is kept in `run_output`; rules see the status until OI-066
  decides how a flagged value propagates.
- **ARTIFACT_HASH_MISMATCH** (catalogue: "Quarantine and security alert"): the read is refused; quarantine and alerting
  are deferred to the security work (CL-08 / S9) (PR-S2RUNB-009).

## 4. NEW items needing an owner answer

| ID | What | Proposal |
|---|---|---|
| S2RB-N-01 | Ownership | Runs, method outputs, rule results in WP5; artefacts, evidence, assessments in WP2 (M_data); KIND_INFO CALCULATION_RUN → WP5 |
| S2RB-N-02 | Run behaviour | Synchronous in S2; status COMPLETED / COMPLETED_WITH_FINDINGS / FAILED; Idempotency-Key per revision (201 new, 200 stored, also after a freeze; concurrent requests serialised per key); no If-Match (records do not change the version); an AI actor may not start a run |
| S2RB-N-03 | Run inputs | DESIGN_WIDE and operating-point values only; a parameter without a value is UNKNOWN; an allocated requirement replaces the entered value (finding); an UNKNOWN requirement stays UNKNOWN |
| S2RB-N-04 | Method execution | Every resolved analysis, over the operating points (or DESIGN_WIDE), inputs converted to the manifest's units, outputs bound per context (OK → value, UNKNOWN_INPUT → UNKNOWN, other status → that status); kernel re-checked first, a mismatch fails the run |
| S2RB-N-05 | Rule checks | Constraint instances only (unallocated topology rules are not checked in S2); stage-scoped via the stage path; EACH_CONTEXT per operating point, every other mode (WORST_CASE_OVER_ENVELOPE; NAMED_CONTEXTS and DESIGN_ONLY, unused in S2) once over the envelope; a rule that does not type-check is stored as ERROR with its code |
| S2RB-N-06 | Evaluator statuses | INVALID_INPUT and PARAM_RANGE_VIOLATION from methods pass through rules as statuses (ERROR with that code) |
| S2RB-N-07 | Assessment | Packet rule, plus: nothing checked → INCOMPLETE; a SOFT or PREFERENCE FAIL is listed as a reason, not infeasible |
| S2RB-N-08 | Artefact | Canonical JSON of hashes, input snapshot, plan and outputs; tenant-scoped content addressing; classification INTERNAL; retention class RUN_EVIDENCE |
| S2RB-N-09 | Evidence and freeze link | Evidence fidelity = lowest method fidelity run (L0 when only rules); freeze assessment PASS / FAIL / UNKNOWN from a current run's FEASIBLE / INFEASIBLE / INCOMPLETE, UNKNOWN when stale or absent; freeze stores `run_id`, `run_current`; P5 lists the run |
| S2RB-N-10 | Run status | COMPLETED only when FEASIBLE with no findings (NOTE lines excepted); otherwise COMPLETED_WITH_FINDINGS |
| S2RB-N-11 | Hashes | Input snapshot = bindings + sources before the methods run; plan = methods with kernel hashes + instances with their unit signatures + operating points; lockfile = sections A–D now; output = method outputs + results + assessment; lists in code-point order; "current" = same input snapshot and plan hashes |
| S2RB-N-12 | Record links | Rule results keep the instance id without a foreign key, so deleting an allocation in DRAFT keeps past runs; run outputs keyed by run, analysis, output, context |

## 5. Not in this PR

Asynchronous runs and job queue; replay of a frozen revision and RELEASE freeze (S2-REL, OD-06); writing run values back
to parameters (S1 Q-18); run screens (UI-02); unallocated topology rules in runs.
