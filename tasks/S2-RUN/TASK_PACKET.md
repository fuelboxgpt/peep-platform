# S2-RUN — Requirements, allocations, one calculation run, evidence, assessment (task packet, rev 0.2)

| Field | Value |
|---|---|
| Stage | S2 |
| Origin | S2 plan rev 0.2 §2 row 6: "Requirements and allocations (DIRECT, DERIVED), one CalculationRun, one evidence artefact, assessment"; S_roadmap S2 scope and exit XS2 ("one end-to-end requirement → run → evidence → freeze chain") |
| Needs | S2-METH (merged, PR #28) |
| Author / review | Claude; independent Claude review; Codex at the S2 stage review |
| Status | APPROVED (owner, 2026-12-08, `DECISIONS.md`; DR-057, DR-058) |

## 1. What it delivers (plain words)

The first complete engineering chain in PEEP: an engineer enters a requirement ("the AC output must deliver 400 V line
to line"), allocates it to a rule of the design, presses **Run**, and gets a stored, reproducible calculation run with
the method result per operating point, the rule results with margins, an overall assessment (feasible / incomplete /
infeasible), and an evidence record that a freeze can point to.

## 2. Sources

Rev 3.0: FR-REQ-003 (allocations DIRECT, DERIVED, VERIFICATION; AIB §11, REV R-14), WF-02 step 7 ("each allocation
compiles to a constraint instance", I-11), WF-05 (method execution: snapshot, per-context status, derived values,
constraint evaluation, assessment), D.7 (result mapping; assessment INFEASIBLE > INCOMPLETE > FEASIBLE, AIB §6.2),
D.11.2/D.11.3 (plan, execution, status propagation), M_data (`wp5.calculation_run`, `wp5.constraint_result`,
`wp2.artifact`, `wp2.evidence`; `req` schema), P_traceability (ALLOCATED_TO), G-05 item 9 (an example DERIVED
allocation). Open items carried in: OI-064 (deciding branch), OI-065 (port names), OI-066 (OUT_OF_MODEL_RANGE values).

**Source limit, stated:** AIB §11 (the allocation semantics) is in the EWO source repository, which this session could
not attach. The DIRECT/DERIVED meanings below are a proposal from the Rev 3.0 text (Q-2).

## 3. Scope — proposed as two pull requests (Q-1)

| PR | Item | What is built |
|---|---|---|
| a | Requirements | `req.requirement` (CONTENT, revision-scoped): key (REQ-…), text, quantity (value or interval with unit, parsed by the unit library), verification method, source; UNKNOWN allowed with a reason (WF-02 step 5); API list/create/edit in DRAFT |
| a | Allocations → constraint instances | `req.requirement_allocation` + `wp5.constraint_instance`: an allocation names requirement, kind (DIRECT / DERIVED), the stage and the rule or method output it feeds; it compiles to one constraint instance (I-11). VERIFICATION allocations come with S4 (tests) |
| b | Calculation run | `wp5.calculation_run` (RECORD, M_data fields): input snapshot (parameters of the plan, hashed), plan hash (section C + constraint instances + contexts), lockfile hash, runtime manifest (evaluator, unit library, kernel hashes); executes the resolved methods per context (kernel re-check, S2M-N-14) and every constraint instance per context; per-context status (D.11.3); idempotency key; COMPLETED / COMPLETED_WITH_FINDINGS / FAILED |
| b | Results | `wp5.run_output` and `wp5.constraint_result` (RECORD): values with status per context; result, margin, governing context, explanation (S2-EVAL trace) |
| b | Assessment | `wp5.assessment_record` (RECORD): INFEASIBLE if any HARD result FAIL, else INCOMPLETE if any UNKNOWN/ERROR, else FEASIBLE (D.7, AIB §6.2) |
| b | Evidence | `wp2.artifact` (content-addressed run output, canonical JSON) + `wp2.evidence` (type CALCULATION, fidelity of the method, status REVIEW_REQUIRED) |
| b | Freeze link | the freeze record states the latest run's assessment and whether it is current (input snapshot equals the revision's); WORKING freeze reports, RELEASE (S2-REL) will require it |
| b | API | `POST /revisions/{id}/runs` (Idempotency-Key), `GET /runs/{id}`, `GET /runs/{id}/results`, `GET /runs/{id}/evidence` |

**Not in scope:** UI screens (UI-02), VERIFICATION allocations, simulation-backed runs, solver groups (no coupled
methods yet), RELEASE freeze and replay (S2-REL), requirement import from ReqIF/XLSX (manual entry only).

## 4. Acceptance

1. XS2 chain through the API: requirement → DIRECT allocation to TC-05 → resolved `dc.min_voltage_2l` → run →
   results, assessment, evidence → WORKING freeze that names the run.
2. Run reproducible: the same revision and inputs give the same input snapshot hash, plan hash and output hash.
3. Per-context statuses and the five TC-05 result states appear in stored results; UNKNOWN never defaulted.
4. Assessment rules tested for FEASIBLE, INCOMPLETE and INFEASIBLE.
5. RECORD rows are insert-only; module ownership by grants and tests; evidence artefact hash verified on read.
6. `pytest -q`, ruff, CI (incl. stack) green; independent review until ACCEPT.

Estimated effort: PR a about 1 day, PR b about 2 days, each with its review.

## 5. Proposed allocation meanings (for Q-2)

- **DIRECT:** the requirement's value is used as-is by the rule — e.g. REQ "V_LL ≥ 400 V at the AC output" feeds TC-05's
  required AC voltage at `sys/inverter[1]:AC_OUT`. The run takes that input from the requirement, not from an entered
  parameter.
- **DERIVED:** the requirement is turned into a requirement on another quantity by a method, and that derived quantity
  is checked — e.g. the same REQ, through `dc.min_voltage_2l`, becomes "the DC link must stay at or above V_dc,min",
  checked against the lowest DC voltage per operating point (the same physics as TC-05, as the S2-METH cross-check shows).

## 6. Gate GE (S1 Rev 0.2 §9.1) — prepared here (should have been with S2-METH; it was missed)

| Item | Proposal |
|---|---|
| Q-12 source of v_dc | In S2 the lowest DC voltage per operating point is entered (`port.dc_bus.v_dc_lo`, DR-056); `port.dc_bus.v_dc` stays DERIVED and gets its method with the DC-source / rectifier work (G-02, S3) |
| Q-13 method package ID | Settled by DR-055/056: package `methods.modulation@1.0.0`, method `dc.min_voltage_2l@1.0.0`, pinned in section C — close |
| Q-17 writes during IN_REVIEW | Content stays DRAFT-only (as today); runs, results, assessments and evidence (RECORD rows) are allowed in DRAFT and IN_REVIEW, so a reviewer can run the calculation; none on FROZEN except replay (S2-REL) |
| OD-06 runtime pins | Decided at S2-REL start (needed before the first RELEASE freeze) |

## 7. Owner questions

See the question cards of the chat; answers are recorded in `DECISIONS.md`.
