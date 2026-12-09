# Review — S3-SEL — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (task review per DR-061; no part in the authoring), 2026-12-10 |
| Reviewed branch / commit | `task/S3-SEL` at `64e2f87` (stacked on `task/S3-INT` a89a2ef, merged at f63459d); task diff `git diff a89a2ef..64e2f87` (35 files, +3,521 / −62) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-SEL/TASK_PACKET.md`, `RESULT_r1.md`, `DECISIONS.md`; `docs/adr/DR-072.md`; register rows DR-072, RC-141…RC-144, OI-141…OI-146, RC-109 (`docs/architecture/registers/csv/*.csv`); `tasks/S3-entry/S3_PLAN_AND_PACKET.md` row 9; `tasks/S3-MAG/DECISIONS.md` M-02, M-03; `docs/architecture/src/H_components_bom.md` H.5–H.7; `A_product.md` NFR-005; `R_deployment.md` (R.5 table, DB row); `S_roadmap.md` S.3 "S3"; source: `src/peep/components/selection.py`, `src/peep/api/routes/selection.py`, `src/peep/design_model/assignments.py`, `src/peep/revision/service.py` (`scratch_copy`, `_copy`), `src/peep/revision/state_port.py`, `src/peep/revision/evidence.py`, `src/peep/db/session.py`, `src/peep/analysis/runs.py` (scratch flag, `input_document`, `snapshot`, assessment, run status), `src/peep/analysis/impact.py` (CL-S3SEL-001), `src/peep/parameters/generation.py`, `src/peep/components/service.py` (`_claim`, `review`, `approve`), `packages/fixtures/methods.magnetics@1.0.0.json` (G-10 inputs/outputs); `migrations/sql/0024_s3_selection.sql`, `migrations/versions/0024_s3_selection.py`; tests `tests/db/test_s3sel_api.py`, `tests/analysis/test_s3sel_ranking.py`, `tests/db/test_s3sel_bench.py`, `tests/db/test_baseline.py` (R-06 RLS sweep), `tests/db/test_s3int_api.py`, `tests/db/test_s3mag_api.py` (reference design values) |
| Outcome | **REWORK_REQUIRED** (two MAJOR findings: PR-S3SEL-001, PR-S3SEL-002) |

Plain summary. Most of the task holds up under real probes: the scratch scope is truly isolated and leaves nothing
behind (not even a consumed audit sequence number), a crash mid-selection leaves nothing, the switch Pareto front is
right by hand, apply is atomic and serialises correctly, and the CL-S3SEL-001 fix is real. Two things need rework:
(1) the core search (M-02 option b) screens each core with G-10's own winding design but ranks it with the winding
entered for the current core, so the core front is wrong; (2) a running selection blocks every review or approval of
a component the design uses, for the whole selection (no timeout). Both have small, exact fixes.

## Validation runs (quoted)

Environment: PostgreSQL 16.15, Python 3.13.18, 2 CPUs shared (load average 2.3–2.7 during the probes);
`PEEP_TEST_DSN="host=/tmp/pg5561 port=5561 …"`, `PEEP_REQUIRE_DB=1`. The full suite was not rerun (lead's instruction).

| Run | Command (tree) | Result |
|---|---|---|
| S3-SEL tests | `pytest -q tests/db/test_s3sel_api.py tests/analysis/test_s3sel_ranking.py` (worktree, `PYTHONPATH=/tmp/wt-s3sel/src`) | `25 passed in 195.28s` |
| Contracts, API, impact, S3-INT | `pytest -q tests/contracts tests/api tests/db/test_s3imp_api.py tests/db/test_s3int_api.py` (worktree) | `663 passed, 1 xfailed in 201.96s` |
| Reviewer probes (HTTP + direct SQL), 5 tests | `tests/db/test_zz_probe_sel.py` in a scratch copy of 64e2f87 | `5 passed in 206.25s`; evidence JSON in the findings below |
| CL-S3SEL-001 probe on S3-INT | `tests/db/test_zz_probe_cl001.py` on `git archive a89a2ef` | `1 passed in 23.37s`; `"right_after_run": [false, false]` (GET /runs staleness, impact report) |
| CL-S3SEL-001 probe on S3-SEL | same probe on 64e2f87 | `1 passed in 23.27s`; `"right_after_run": [true, true]` |
| Core-search probe | `tests/db/test_zz_probe_cores.py` on 64e2f87 | `1 passed in 20.88s` (PR-S3SEL-001) |
| Planted defects | 17 mutants, each alone in a fresh `git archive HEAD`, against the tests named per mutant | 7 KILLED, 10 SURVIVED (table below) |
| B-02 re-measure | `PEEP_BENCH=1 pytest tests/db/test_zz_b02_review.py` (the author's bench, selection part removed, 10 requests) | `1 passed in 176.75s`; preview median 2.390 s, max 2.468 s (PR-S3SEL-008) |

Probe evidence (all on 64e2f87 unless stated):

- **Side effects of a selection (p1).** Row count of every table in every schema plus every sequence's `last_value`,
  as the superuser, before and after one 4-candidate selection: the only differences are
  `comp.candidate_evaluation 0→4`, `comp.selection_report 0→1`, `wp2.artifact 1→2` (the report). The two sequences
  that exist (`platform.audit_event_id_seq`, `comp.review_seq_seq`) did not move, so not even a rolled-back audit
  insert was attempted. Evidence storage is in the database (`store_artifact`, `storage_uri db:sha256:…`); `src/peep`
  writes no files at run time (the only `write_text` is the OpenAPI generator). Confirmed the author's static claim.
- **Crash (p4).** `pg_terminate_backend` on the selection's backend 10 s in (state `idle in transaction`): the client
  gets `OperationalError('the connection is lost')`, the all-table diff is `{}`, the next request answers 200.
- **Concurrency (p2).** During a 6-candidate selection (30.9 s): a parameter edit on the same revision took 1.39 s, a
  design run 10.65 s, submit 0.10 s and return 0.02 s (all 200); a selection by another tenant ran alongside in 11.5 s
  with objectives and result digests equal to the same request run alone. Approving the design's own IGBT revision
  waited 21.2 s (PR-S3SEL-002). The report's `current` was false afterwards (the revision had changed), as it should be.
- **Concurrent review of a not-yet-evaluated candidate (p3)** committed in 0.06 s; the selection still completed (201,
  36.1 s) without a serialization retry.
- **Apply (p5).** Multiplicity changed at a target position after the selection → `current` false, apply 409
  `SELECTION_STALE`, multiplicity left at 2 (the input hash covers it). Two applies at once with the same If-Match:
  `one: 200`, `two: 409 REVISION_CONFLICT`, one decision row. Tampering: see PR-S3SEL-003.

### Pareto front re-derived by hand

Switch case (p2; objectives `semiconductor_loss` MIN [W], `tj_margin` MAX [degC], worst context `ENV-S3/C-20E3225FA0D8`
for every candidate):

| Candidate | Loss (W) | T_j margin | Dominated by (by hand) | Report |
|---|---|---|---|---|
| LSW150 | 2074.12 | 34.65 | none (lowest loss) | PARETO 1 |
| LSW | 2258.20 | 53.32 | none (highest margin) | PARETO 2 |
| LSW-TWIN | 2258.20 | 53.32 | none (equal vector to LSW: neither dominates) | PARETO 3 (tie broken by reference `…LSW#A` < `…LSWTWIN#A`) |
| base 1200-300 | 2449.83 | 46.72 | LSW, TWIN (lower loss and higher margin); not LSW150 (34.65 < 46.72) | DOMINATED by LSW, TWIN |
| HRTH | 2514.33 | 35.58 | base, LSW, TWIN; not LSW150 (34.65 < 35.58) | DOMINATED by base, LSW, TWIN |
| TJ125 | — | −3.28 | rejected: `HARD_RULE_FAIL thermal.tj_limit_t` | REJECTED |

All relations match. Sign: the margin is limit − value (TJ125's negative margin is the failure), so MAX is the right
sense. Determinism: the author's reversed-order test plus p2 (another tenant, concurrent, same digests).

Core case (p5): CORE-C (197.6 W, 1.172 T) and CORE-C-L (214.6 W, 0.938 T) trade off, so both are on the front and the
order follows the first objective. The arithmetic is right, but the numbers are not G-10's for CORE-C-L (PR-S3SEL-001).

### Planted defects

| ID | Defect planted | Result |
|---|---|---|
| R1 | OUT_OF_MODEL_RANGE outputs pass the screen | KILLED (ranking) |
| R2 | HARD FAIL rejects only at the target positions (not elsewhere in the run) | **SURVIVED** |
| R4 | `RULE_MARGIN_MIN` takes the largest margin per context | KILLED (switch test) |
| R5 | `OUTPUT_SUM` sums the first position only | KILLED (ranking) |
| R6 | apply assigns multiplicity 1 instead of the evaluated multiplicity | **SURVIVED** |
| R7 | per-candidate savepoint released instead of rolled back (candidates accumulate) | **SURVIVED** (whole API file) |
| R8 | `scratch_positions` not checked against the revision (no 422) | **SURVIVED** |
| R9 | `current` compares the input hash only (not the plan hash) | **SURVIVED** |
| R10 | a candidate whose evaluation raises aborts the whole selection (no `EVALUATION_ERROR`) | **SURVIVED** (whole API file) |
| R11 | no serialization retry | **SURVIVED** |
| R12 | idempotency key looked up across revisions | **SURVIVED** |
| R14 | `comp.candidate_evaluation` without trigger and RLS | KILLED (insert-only test, by the trigger) |
| R14b | `comp.candidate_evaluation` without RLS only | **SURVIVED** (`test_baseline.py`, `tests/contracts`, `test_s2st_api.py`, tenant test: 524 passed) |
| R15 | solver-group screen looks at the first context only | KILLED (ranking) |
| R17 | `SELECTION_ALREADY_APPLIED` check removed | KILLED (apply test: unique violation → 500) |
| R20 | HARD rule ERROR (not UNKNOWN) passes the screen | **SURVIVED** |
| R21 | an unknown candidate id is skipped instead of 422 | KILLED (request test) |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3SEL-001 | MAJOR | `selection.py` objectives with `scratch_positions`; AC10; DECISIONS SEL-08; DR-072 item 8 | **The core search screens one design and ranks another.** With the candidate-core positions kept (M-02 unanswered), each library core is placed in the three G-10 slots and at `l_out`. The screen uses G-10's own design of that core in its slot (`mag.core_choice`, `cN_n`, `cN_b_pk`). The objectives (`pos.inductor.p_core + p_cu`, `b_pk` at `l_out`) come from the `l_out` methods, which read the **entered** winding `pos.inductor.n_turns = 29` and `a_cu` sized for CORE-C (`test_s3int_api.py:77-78`). For any core but CORE-C, the ranked numbers belong to a winding G-10 did not design and no rule checks (no window check at `l_out`). | `p6_cores.json`, OP1. CORE-C: slot `c1_n` 29, `c1_b_pk` 1.172 T, `c1_p_core + c1_p_cu` = 63.2 + 134.4 = 197.6 W; `l_out` gives the same. **CORE-C-L: G-10 designs `c1_n` = 23, `c1_b_pk` 1.182 T, 89.8 + 122.6 = 212.4 W; `l_out` (29 turns) gives `b_pk` 0.938 T, 60.0 + 154.6 = 214.6 W.** On G-10's own design CORE-C (1.172 T, 197.6 W) dominates CORE-C-L (1.182 T, 212.4 W); the report puts CORE-C-L on the front ("the larger FIXTURE core trades loss for flux", `test_the_core_search_runs_as_a_selection_over_library_cores`) only because of the 29-turn winding. After apply, the design holds CORE-C-L at `l_out` with 29 turns while its own G-10 run still chooses CORE-C from the catalogue slots. | In a core selection, take the objectives from the outputs G-10 produces for the candidate in its own slot (`c1_p_core + c1_p_cu`, `c1_b_pk` at `l_core_1`; all three slots hold the same core). Alternatively, make the `l_out` winding follow G-10's design before the `l_out` methods run. Add a test that the front of {CORE-C, CORE-C-L} matches G-10's per-core numbers (CORE-C-L dominated with these FIXTURE values). Until then, SEL-08 and DR-072 item 8 must say that option (b) ranks with the entered winding, and that apply leaves that winding unchecked against the new core's window. | | NEW |
| PR-S3SEL-002 | MAJOR | scratch scope (`selection.py` `_scratch`, `scratch_copy`) × `components/service.py:360` `_claim … FOR UPDATE`; packet §4 risk row 2; RESULT `verification_performed` (audit-chain claim) | **A running selection blocks component reviews and approvals, with no timeout.** The copy's assignment and section D pin rows reference the design's component revisions, so the FK checks take `FOR KEY SHARE` on those rows. The rows are inserted in released savepoints of the outer transaction, so the locks last until the whole selection ends. Each candidate's row is also locked during its own evaluation; by PostgreSQL's subtransaction semantics, the per-candidate rollback releases that lock. `review`, `approve` (and other `_claim(open_only=False)` users) lock the component revision `FOR UPDATE`, which conflicts with `FOR KEY SHARE`. They wait for the whole selection: at the NFR size, 145 s per candidate × up to 20 candidates ≈ 48 min. The packet's mitigation ("writes only to new rows") and the RESULT's static claim cover audit and row writes, not FK locks. | p2: `POST /component-revisions/{base IGBT}:approve` sent about 10 s into a 30.9 s selection took **21.2 s**. While it waited, `pg_stat_activity` showed `active / Lock / transactionid` on `SELECT state, approval, … FROM comp.component_revision … FOR UPDATE`, with the selection's backend `idle in transaction`. Design edits, a run, submit and return on the same revision were not blocked (1.39 s, 10.65 s, 0.10 s, 0.02 s). | In `_claim`, lock with `FOR NO KEY UPDATE`: the claim then updates only non-key columns (`version`, `approval`, `approved_*`), and `FOR NO KEY UPDATE` does not conflict with `FOR KEY SHARE`. Sweep every `FOR UPDATE` on rows the scratch copy or a candidate references; today `comp.component_revision` is the only one, since `claim_edit` locks the source revision row, which no scratch row references. Add a test: a review and an approve of a component referenced by a running selection finish promptly, and the selection still completes. Optionally set a `lock_timeout` on interactive writes. Correct packet §4 and the RESULT statement. | | NEW |
| PR-S3SEL-003 | MINOR | `selection.py` `apply` | **Apply trusts the record rows and never verifies the report artefact.** GET re-hashes the artefact (AC8). Apply reads only `comp.candidate_evaluation` and neither checks the artefact nor cross-checks the candidate's outcome against it. | p5: artefact tampered → `GET 409 ARTIFACT_HASH_MISMATCH`, but `apply 200`. Candidate row changed by the DB owner with triggers off (650 V part `REJECTED` → `DOMINATED`, rejections `[]`; the artefact still says REJECTED) → `apply 200`, which assigns a part that failed TC-03 at all six switches. | In apply, read the artefact through `read_artifact` (a mismatch refuses with `ARTIFACT_HASH_MISMATCH`) and take the candidate's outcome from the verified document, or require row = artefact. Optionally add a DB guard so a decision names a candidate of its report: a composite FK `(selection_report_id, component_revision_id)` → `comp.candidate_evaluation`, plus a check that its outcome is not REJECTED. | | NEW |
| PR-S3SEL-004 | MINOR | `selection.py` `screen`; SEL-04 (a); AC3 | **The screen does not read the run's own verdict.** SEL-04 (a) says "anything not clean anywhere in its run". `screen` never looks at `run.assessment` or `run.findings`, and the run service can give `assessment = INCOMPLETE` for reasons the screen does not re-derive: an unresolved method binding ("in the plan but not resolved; not run") or a structural finding (`runs.py` assessment). Such a candidate is ranked when its other outputs are OK and its HARD results PASS. Two named statuses are untested: a HARD rule result ERROR alone (R20 survived) and a HARD FAIL outside the target positions (R2 survived). That second case is the case SEL-04 (a) exists for. | Code reading (`screen`, lines 282-318; `runs.py` assessment, lines 900-935). Mutants R2, R20. | Reject when `run.assessment != "FEASIBLE"` and no other rejection explains it, with reason `RUN_ASSESSMENT_INCOMPLETE` and the run's `assessment_reasons`, or record the exception in SEL-04 in plain words. Add a unit test for HARD ERROR, and an HTTP test where the candidate causes a HARD FAIL at a position that is not a target. | | NEW |
| PR-S3SEL-005 | MINOR | `selection.py` `parse_request` / `_check` / `objective_value`; AC1 | **Request errors become rejections of every candidate instead of a 422.** (a) An objective `context` that is not an operating context of the revision rejects every candidate `OBJECTIVE_UNAVAILABLE` (asserted by the request test). (b) A `RULE_MARGIN_MIN` naming rules with different margin units (e.g. TC-03 in V with a T_j rule in degC) does the same. (c) `RULE_MARGIN_MIN` with sense MIN is accepted: the per-context value is still the smallest margin, and the front then prefers candidates with *less* margin. All three can be decided at request time. | p5 `margin_sense_min_accepted`: `{"m": {"value": 46.72, "unit": "degC", …}}`; `test_s3sel_api.py` request test (`ENV-S3/NOPE` → `OBJECTIVE_UNAVAILABLE`); `objective_value` lines 266-272. | At request time, check the objective context against the revision's operating contexts (named and generated) and the margin units of the named rules; answer 422 `REQ_SCHEMA_INVALID` naming the field. Refuse sense MIN for `RULE_MARGIN_MIN`, or document what it means. | | NEW |
| PR-S3SEL-006 | MINOR | tests | **Test gaps shown by surviving planted defects.** Besides R2 and R20 (PR-S3SEL-004), these survive: R6 (apply ignores the evaluated multiplicity: every test uses multiplicity 1); R7 (the per-candidate savepoint is not rolled back); R8 (unknown `scratch_positions` not 422); R9 (`current` ignores the plan hash); R10 (no test makes a candidate's evaluation raise, so AC4 "a candidate whose evaluation errors does not affect the next candidate" is unproved: RUNAWAY returns a non-converged run, it does not raise); R11 (no serialization retry); R12 (idempotency key looked up across revisions); and R14b (RLS removed from `comp.candidate_evaluation`: the R-06 RLS sweep in `test_baseline.py` covers schemas `platform`, `ws` and `wp2` only, and the tenant test reaches candidate rows only through the RLS-protected report). | Planted-defect table above. | Add one test per surviving defect. R6: a target position at multiplicity 2, select, apply → 2. R10: a candidate that makes the scratch run raise a PortError (e.g. a deadline of a few ms on that candidate, or a FIXTURE part whose assignment fails late), and the next candidate's digest equals its solo digest. R8: an unknown scratch position → 422. R9: a plan-only change (e.g. a planned analysis removed) → `current` false and apply `SELECTION_STALE`. R12: the same key on two revisions gives two reports. Extend `test_baseline.py` R-06 to schema `comp`. | | NEW |
| PR-S3SEL-007 | OBSERVATION | `impact.py` (CL-S3SEL-001) | **CL-S3SEL-001 is confirmed and fixed; nothing is falsely current.** On a89a2ef a run of the reference design (curves) is not current right after it runs: `[false, false]` from `GET /runs/{id}` staleness and from the impact report. On 64e2f87 it is `[true, true]`. It becomes false after a multiplicity change and after another part is assigned at one switch, and true again when the original content is restored (content-addressed, correct). `impact.compute` now hashes exactly the documents `runs.snapshot` hashes (`input_document` with curves when read, and `plan_document`), so anything that changes a run's input or plan hash changes `current`: curve digests and read-through facts through the sources, generated points through the operating points and bindings. `record_run_inputs` fingerprints curve inputs through their sources (digest, component revision, section D hash), so output-level staleness covers curves too. | `cl001_a89a2ef.json`, `cl001_s3sel.json`. | None in S3-SEL. The defect belongs to S3-INT's scope (S3-LOSS curves × S3-IMP currency), and the fix is only on this branch. If S3-INT merges to main first, main carries the defect until S3-SEL merges, so the lead may want the one-line fix on S3-INT's fix branch. The parallel S3 stage review on S3-INT may raise the same defect independently. | | NEW |
| PR-S3SEL-008 | OBSERVATION | RESULT "Benchmark B-02"; RC-143 / OI-145 | **B-02 is a proxy, honestly caveated; NFR-005 itself is not demonstrated.** NFR-005 counts "instance nodes … derived per method-binding, not per (method, context)". The bench counts `wp5.run_input` rows of a per-(binding, context) graph: 4,581 result nodes + 32,950 input nodes = 37,531, so the 10,000-node size is reached by counting fingerprint input rows. The per-binding graph of this design is far smaller. R.5's trigger is p95, which 5 requests cannot estimate (the RESULT uses the maximum). The RESULT states all three caveats, so "marginal pass on a different design" is reported honestly. Only the headline "inside the target" should read "proxy; NFR-005 not verified". | Bench code; RESULT table. Reviewer re-measure (same bench, selection part removed, 10 requests, load average 1.0–1.5): graph reproduced exactly (4,581 + 32,950 = 37,531 nodes, 55,296 edges); impact preview **median 2.390 s, max 2.468 s, min 2.332 s**; impact report median 1.942 s, max 2.044 s; one run 125.2 s. Consistent with the author's 2.946 / 2.988 s under load 2.1–2.3. | Phrase the result as "proxy measurement at 37.5 k fingerprint nodes / 55.3 k edges: median … s, max … s; NFR-005 not verified (per-binding graph, NPC + 3 stages: OI-145)". Use ≥ 20 requests if a p95 is to be quoted. | | NEW |
| PR-S3SEL-009 | OBSERVATION | report artefact; RC-144 | **The report's links to knowledge versions point at documents that are kept nowhere.** H.5 asks that candidate evaluations be "linked … to the knowledge versions used". The report keeps the plan, input and lockfile hashes and the kernel source hashes. The plan document (method key@version list), the scratch lockfile sections and the input document were rolled back, and the design's DRAFT lockfile sections change later. So a hash cannot be resolved to package versions afterwards. | `selection.py` `_candidate` (`cand.run`), `start` (design snapshot); `lockfile.sections`. | For the owner under RC-144. A cheap improvement: store lockfile sections A and C (package and method versions) and the plan's method list in the artefact once per report. | | NEW |
| PR-S3SEL-010 | OBSERVATION | `selection.py` `CANDIDATE_BUDGET_S = 180`, `_check` before the snapshot | (a) At the NFR size one candidate takes about 145 s, so the 180 s budget leaves about 24 % headroom. On a loaded machine or the NPC design, candidates will be rejected `EVALUATION_ERROR / DEADLINE_EXCEEDED`. The request is synchronous and holds the scratch transaction, with the locks of PR-S3SEL-002, for up to 20 × 180 s (OI-143). (b) Positions, roles and multiplicities are read in an earlier READ COMMITTED transaction, before the REPEATABLE READ snapshot. An edit in between can pair the old multiplicity with the new design snapshot; apply then writes the old multiplicity, and the report is not stale. The window is a few milliseconds. | Bench figures (RESULT); code reading. | (a) State in OI-143 that the budget and the 20-candidate limit do not fit the NFR-size design. (b) Read the multiplicities inside the scratch snapshot and store those. | | NEW |
| PR-S3SEL-011 | OBSERVATION | T_j-limit rule margins | The T_j margin is a temperature difference reported in `degC`. A difference should be K, or pint's `delta_degC`. This comes from the rule engine (S3-THERM), not from S3-SEL. The selection only passes the unit through and compares it within one objective. | Switch report `tj_margin.unit = "degC"`. | Record for S3-THERM or the stage review; no S3-SEL change. | | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 request, idempotency | PARTIAL | Field checks and idempotency verified. An unknown objective context and mixed margin units are not 422 (PR-S3SEL-005); unknown scratch positions are checked but untested (R8). |
| 2 pre-screen | MET | Core at a switch and OPEN revision → PRE_SCREEN, not evaluated (author test; R21 killed). |
| 3 evaluation screen | PARTIAL | Every listed status rejects (R1, R15 killed; author tests). HARD ERROR alone and a HARD FAIL outside the targets are untested (R20, R2), and the run's INCOMPLETE assessment is not consulted (PR-S3SEL-004). |
| 4 design never mutated | MET | Verified by p1 (every table and sequence), p4 (crash), p2 (concurrent edit, run and another tenant), and the author's release-check, replay and impact comparisons. The "errored candidate does not affect the next" clause is unproved by tests (R10, PR-S3SEL-006). |
| 5 envelopes regenerated | MET | Author's test (`envelopes_regenerated`, every context covered). |
| 6 Pareto, determinism | MET | Re-derived by hand (switch); ties and order verified; concurrent determinism (p2). |
| 7 empty set | MET | Author test (`EMPTY_FEASIBLE_SET`, binding constraints counted per candidate). |
| 8 report as evidence | MET (read path) | Re-hash on GET verified; insert-only verified. Apply does not verify (PR-S3SEL-003). |
| 9 apply | MET | If-Match, rationale, stale (including multiplicity), once, atomic, concurrent applies, dominated `on_front` false. Gaps: PR-S3SEL-003, and R6 untested. |
| 10 cores (M-02 b) | NOT_MET | A and B rejected and C feasible as worded, but the ranking judges a different winding from the one screened (PR-S3SEL-001). |
| 11 frozen, tenant, AI, replay | MET | Author test; two tenants concurrent (p2). AI refusal only through the service (no AI login in HTTP, as in S3-COMP). |
| 12 B-02 | MET as worded | Measured and recorded with conditions. Proxy only (PR-S3SEL-008). |
| 13 HTTP and contracts | MET | Contract tests pass (`663 passed, 1 xfailed`, includes `tests/contracts`, `tests/api`); migration head 0024 → 0023 (`test_migration_heads`). |
| 14 records | MET | DR-072, RC-141…144, OI-141…146, SEL-01…12 present and PROPOSED. |

## Validation-claims check

- The author's statement that no service in the scratch scope writes an audit event was a code reading. It is now
  proven: the audit sequence did not move (p1).
- The RESULT and packet claim that the scratch transaction does not block other users. This is not true for component
  reviews and approvals (PR-S3SEL-002).
- The mutation table (M1–M16) is credible, but it left the gaps in PR-S3SEL-006.
- B-02 and the mutation check predate the S3-INT merge (stated by the author). The S3-SEL tests pass after it (25 passed).
- No conformance or physical validation is claimed. All data are labelled FIXTURE.

## Items the reviewer could not verify

- B-02 on the NPC + 3-stage design R.5 names (does not exist before S4), and a p95 figure.
- A full-size (183-point) selection with the lock probe: the lock was shown on the 5-context design. The duration at
  full size is extrapolated from the author's 145 s per candidate.
- The AI-actor refusal through HTTP (no AI login exists). Verified only by reading the service and the author's
  service-level test.
- That the proposed `FOR NO KEY UPDATE` fix leaves no other blocking path: argued from PostgreSQL's lock-conflict
  table and a `grep` of `FOR UPDATE` sites, not yet probed.

## Decisions the reviewer believes need the owner

1. **SEL-04, strictness of the screen (author's question).** Screening the whole run is the safe reading of H.5
   ("F = all HARD PASS in all required contexts") and of CLAUDE.md ("UNKNOWN is never defaulted") for HARD rules.
   For non-OK method outputs elsewhere in the run, it is stricter than H.5 asks. It is still the narrowest *safe*
   rule, because a part can change any downstream result and the report names the binding constraint. The cost: one
   unrelated design fault rejects every candidate. The reviewer recommends keeping (a), but adding to the report a
   marker for rejections that every candidate shares and that the design's own part also has ("fix the design
   first"). The narrower option (b) needs a rule for "related to the part" that does not exist.
2. **SEL-08 / M-02.** With PR-S3SEL-001 open, option (b) is not yet a faithful replacement for option (a). The owner
   should not remove the candidate-core positions (OI-144) on the strength of this task until the core objectives
   come from G-10's per-core design.
3. **SEL-05 / RC-141.** Not screening on APPROVED_FOR_DESIGN departs from H.5's `C0` query. With FIXTURE data only,
   it is the only workable reading. Recorded honestly; the owner decides.
4. **RC-144 / PR-S3SEL-009.** Whether rolled-back scratch runs need resolvable knowledge-version evidence (package
   versions) in the report.
5. **RC-143 / OI-145.** Accept B-02 as a proxy for S3 and re-measure on NPC + 3 stages in S4. Recommended, worded as
   "NFR-005 not verified".

Other decisions (SEL-01, 02, 03, 06, 07, 09–12; RC-142) are faithful, narrow readings of their sources. SEL-01 (a)
is the safest scratch design available. Its one side effect is PR-S3SEL-002, which needs no change of decision.
