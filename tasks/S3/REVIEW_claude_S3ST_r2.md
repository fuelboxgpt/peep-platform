# Review — S3 (whole stage) — DELIVERABLES — round 2 (includes S3-SEL review round 2)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (stage reviewer, DR-061; no part in the authoring or in the round-1 fixes), 2026-12-10 |
| Reviewed branch / commit | `task/S3-ST-FIX` at `9d88c5f` (private worktree `/tmp/wt-s3stage2`, detached). Stage fixes `git diff 2d99174..9d88c5f` (75 files, +7,230 / −317, includes the S3-SEL merge a0e26e7); S3-SEL fixes `git diff 19ddca4..03d571c` (23 files, +693 / −117) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S2/REVIEW_claude_S2ST_r2.md` (style); `tasks/S3/REVIEW_claude_S3ST_r1.md`, `RESULT_r1.md` (incl. §9 and Q-7), `DECISIONS.md` (Q-1…Q-7); `docs/adr/DR-073.md`, `DR-072.md` (item 8 in full), DR-069 and DR-071 diffs; `tasks/S3-SEL/REVIEW_claude_S3SEL_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (SEL-04, SEL-08), `RESULT_r1.md` (B-02 text); `tasks/S2/DECISIONS.md` (S2ST-N-12 b, S2ST-N-04); register rows OI-068, -069, -075, -081, -087, -088, -096, -101, -132, -134, -140, -143…-147, -150, -151, RC-150…153, DR-072, DR-073 (`register_data.py`); `contracts/schemas/domain/method_package.schema.json` (context_scope); `migrations/sql/0016` (component_revision keys, guards), `0024` (decision FK and trigger), `0025`; source diffs: `src/peep/analysis/runs.py` (`not_ok_outputs`, `assess`, `evaluate_rules`, `group_record_differences`, `replay_run`), `impact.py` (`fingerprint_rows`, `compute`, `preview`, `after_save`), `planner.py` (`declared_group`), `plan.py`, `edges.py`, `knowledge/loader.py`, `parameters/generation.py`, `parameters/service.py` (`_keys_free`), `components/service.py` (`_claim`), `components/selection.py` (whole diff: `screen`, `winding_check`, `_check`, `_scratch`, `_candidate`, `apply`), `design_model/revision_port.py` (`assessment_findings`); all 21 shipped kernels' `compute` loops; `packages/fixtures/topo.inverters@2.13.0.json` (`mag.flux_limit`); tests `tests/db/test_s3st_api.py` (all), `test_s3sel_api.py` (helpers, core, approvals, record tests), `test_s3int_api.py` (reference), `api_support.py`, `conftest.py` |
| Outcome | **ACCEPT** — no CRITICAL or MAJOR finding open. Both round-1 MAJOR findings of the stage review (PR-S3ST-001, -002) and both MAJOR findings of the S3-SEL review (PR-S3SEL-001, -002) are closed as their corrections were written. New: 1 MINOR (PR-S3ST-011, the core search still screens `l_out` on the entered winding), 3 OBSERVATION. The MINOR item should be closed or re-gated in writing before the owner answers M-02 (OI-144) |

What holds: every planned method result that is not OK now makes the verdict INCOMPLETE with a named reason, and
designs frozen by the previous software — built and frozen in a database **by the S3-INT code itself**, then upgraded
to migration 0025 — replay as the decision says: NOT_REPRODUCED with the reason where the verdict changes,
REPRODUCED_WITHIN_TOLERANCE with a note where only the reasons change, REPRODUCED where nothing changes, never a
quarantine. `main`'s S2 designs (plan format 1, planner 1.1.0) replay REPRODUCED after the same upgrade. The envelope
core choice goes stale at every point; a draft that still resolves the unmarked 1.0.0 says INCOMPLETE until it is
resolved again, then COMPLETE. The S3-SEL fixes hold under concurrency and tampering, and all ten S3-SEL round-1
surviving defects are now caught. The merged inverter on topology 1.13.0 (flux rule) runs every feature, a selection
is applied, the design freezes, replays REPRODUCED and is quarantined when a component fact is tampered with. What
does not hold is narrow and conservative (PR-S3ST-011).

Words used: a *rule* is a design check; a *run* calculates all methods and rules of a design; the *verdict* is its
assessment (FEASIBLE, INFEASIBLE, INCOMPLETE); a *replay* repeats the calculation of a frozen design; a *candidate* is a
catalogue part tried by a selection in a throw-away copy of the design; *G-10* is the inductor design method that
designs a winding (turns, conductor area) for each candidate core in its own slot (`l_core_1…3`), while `l_out` is the
output inductor as built, with the winding the user entered.

## Validation runs (quoted)

Environment: `PYTHONPATH=<tree>/src PEEP_REQUIRE_DB=1`; full suite on `PEEP_TEST_DSN="host=/tmp/pg5564 port=5564 user=postgres dbname=postgres"`;
probes, upgrade builds and planted defects on a second private cluster `/tmp/pg5565` (so that the cluster-wide
`ALTER ROLE peep_app` of my probes could not disturb the suite, the round-1 failure cause). PostgreSQL 16, 2 CPUs.

| # | Command (tree) | Real output |
|---|---|---|
| 1 | `nice -n 10 python -m pytest -q -p no:cacheprovider` (worktree, once, normal order) | `3114 passed, 267 skipped in 2419.32s (0:40:19)`, exit 0 — equal to the author's count; the test-order flake (`test_shipped` after `test_ui01b`) does not occur in normal order |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` (the contract test comparing the file with the served schema is in run 1) |
| 4 | Register IDs: every list of `register_data.py` imported, IDs counted | `ADR 73`, `OPEN 109`, `RECON 115` … `total 426`, no duplicate in any list |
| 5 | Migration chain `migrations/versions` | `0023 → 0024 → 0025`, one head `0025` |
| 6 | Error catalogue `contracts/errors/error_codes.json` | `110` codes, no duplicate; `EDGE_TYPE_NOT_AUTHORABLE`, `SELECTION_RECORD_MISMATCH`, `WINDING_NOT_DESIGNED_FOR_CORE`, `SELECTION_CANDIDATE_REJECTED` present (the code-sweep test is in run 1) |
| 7 | Upgrade U1: `/tmp/rev-s3stage2/build_old.py` **with S3-INT code** (`git archive a89a2ef`, planner 2.0.0, head 0023) builds and freezes five designs; `/tmp/rev-s3stage2/upgrade_new.py` **with 9d88c5f code** runs `alembic upgrade head`, publishes `methods.magnetics@1.1.0` and `topo.inverters@2.13.0`, replays each frozen design twice, probes the draft | quoted under PR-S3ST-001 and -002 |
| 8 | Upgrade U2: round-1 `build_on_main.py` **with `main`'s code** (`fb3ae3f`, head 0014) on a fresh database, then the replay part of U1 with 9d88c5f code | `alembic after 0025`; `REPLAY xs2_feasible … REPRODUCED` (×2), `xs2_incomplete … REPRODUCED` (×2), `headroom_bad … REPRODUCED` (×2), runtime differences `evaluator 1.0.0 → 1.1.0`, `planner 1.1.0 → 2.1.0`; state `FROZEN`, security events `0` |
| 9 | Probe file `tests/db/test_zz_rev2.py` (throwaway copy `/tmp/rev-s3stage2/probe`, run with `-s`, never in the worktree) | P01…P06, quoted below |
| 10 | Planted defects: 37 one-at-a-time edits in a copy (`/tmp/rev-s3stage2/plant`, restored after each; `diff -rq` against the worktree afterwards: no difference), targeted tests with `-x` | 34 caught, 3 survive (2 of them equivalent); § Planted defects |

Probe results (each through HTTP and PostgreSQL, FIXTURE data only):

- **U1, frozen by S3-INT code, replayed by 9d88c5f (twice each):** `xs2_feasible` → `REPRODUCED`; `merged_feasible` (topology 1.12.0, every terminal declared NOT_CONNECTED, `mag.core_choice_envelope@1.0.0`) → `REPRODUCED`; `a1_feasible_unknown` (FEASIBLE on S3-INT, planned `DC_LINK_ESR_LOSS` with no inputs) → `NOT_REPRODUCED`, differences `["assessment: stored FEASIBLE, replay INCOMPLETE", "this software (peep-planner 2.1.0) makes every planned method result that is not OK a reason for INCOMPLETE … METHOD RESULT NOT OK: sys/inverter[1]::DC_LINK_ESR_LOSS (p_esr) in ENV-S3/OP1: UNKNOWN_INPUT — an input is UNKNOWN, so the analysis gave no value"]`; `a1_incomplete_unknown` (INCOMPLETE already, six CV-02) → `REPRODUCED_WITHIN_TOLERANCE`, `["output hash differs; …", "the reasons listed with the assessment differ: this software (peep-planner 2.1.0) …"]`. Every revision still `FROZEN`, security events `0`, runtime difference `planner: pinned peep-planner 2.0.0, now peep-planner 2.1.0`.
- **U1, the draft that resolved 1.0.0:** old run `current: true`; `GET /impact` → `INCOMPLETE`, note "the analysis plan resolves mag.core_choice_envelope@1.0.0, which reads every operating context but predates the context_scope marker …"; preview of PF at OP1 → `INCOMPLETE`; the save summary `{'stale_outputs': 133, 'stale_constraint_results': 13, …, 'completeness': 'INCOMPLETE'}` (the 1.0.0 under-count of round 1, now labelled); a new run still takes `mag.core_choice_envelope@1.0.0` (the stored resolution); `POST …/analyses:resolve` → `200` with 1.1.0; `GET /impact` → `COMPLETE`, note `None`; the next run takes `@1.1.0`.
- **P01 zero-load point** (merged reference, all terminals declared, control `FEASIBLE []`; then `port.ac_3ph.p` = 0 kW at OP1): `INCOMPLETE`; not OK at OP1 `OUTPUT_INDUCTOR_DESIGN MODEL_NOT_APPLICABLE`, `OUTPUT_INDUCTOR_CORE_CHOICE MODEL_NOT_APPLICABLE`; at the four generated points the choice is `UNKNOWN_INPUT`; reasons `UNKNOWN: mag.core_choice … ` ×4, `ERROR MODEL_NOT_APPLICABLE: mag.core_choice … OP1`, two `METHOD RESULT NOT OK` lines (PR-S3ST-012).
- **P02 core search, a core G-10 designs feasibly** (`FIX-CORE-C-S`: FIX-CORE-C with A_e × 0.9, A_w × 1.5, V_e × 0.9, Steinmetz k × 0.5, MLT × 0.8; reviewer FIXTURE): PR-S3ST-011.
- **P03 second tenant on the new routes** (tenant B on tenant A's ids): `POST /revisions/{id}/dependency-edges` → `404 REVISION_NOT_FOUND`; `GET /selections/{id}` → `404 RESOURCE_NOT_FOUND`; `POST /selections/{id}:apply` → `404 RESOURCE_NOT_FOUND`; `POST /revisions/{id}/selections` → `404 REVISION_NOT_FOUND`; `GET /revisions/{id}/impact` → `404`.
- **P04 duplicate creates** (S2 reference): requirement `409 RESOURCE_EXISTS` ×2, allocation `409` ×2, envelope with an existing key `201` then `409`, context `201` then `409`; no `500` anywhere.
- **P05 FOR NO KEY UPDATE (PR-S3SEL-002):** four concurrent reviews of four facts of one locked non-FIXTURE revision through the service (four connections): version `6 → 10`, no error, all four `VERIFIED_FROM_DATASHEET` (no lost update). Lock modes as superuser: a second `FOR NO KEY UPDATE` on a row held `FOR NO KEY UPDATE` → `blocked` (lock_timeout 1 s); `FOR KEY SHARE` → `acquired`. `comp.component_revision`'s keys are `id`, `(tenant_id, id)` and `(tenant_id, component_id, spec_revision)`; `_bump` and the claims change none of them, so no UPDATE escalates to a key lock.
- **P06 cross-feature on topology 1.13.0** (merged reference on `inv.vsi2l/3w@1.13.0`, TC-03, T_j rules, `mag.core_choice`, `mag.flux_limit`; terminals declared through the service): run `FEASIBLE []`; `mag.flux_limit` `PASS` in all five contexts; switch selection {base IGBT, LSW variant} → base `DOMINATED`, LSW `PARETO`; apply `200`; `GET /impact` → `COMPLETE`, old run not current, `310` stale outputs, `66` stale rule results; new run `FEASIBLE []`; freeze `PASS`; replay `REPRODUCED` (both runs); `comp.spec_fact` `r_th_jc` × 1.5 of the applied part (triggers off) → `409 LOCKFILE_INTEGRITY_FAILURE` "… quarantined for replay: section D sys/inverter[1]/leg[A]/S_hi: the component revision…".

## Closure — stage review round 1 (PR-S3ST-001…010)

| ID | Round-1 severity | Closure | Evidence |
|---|---|---|---|
| PR-S3ST-001 | MAJOR | **VERIFIED_CLOSED** | `runs.not_ok_outputs` / `assess` (every status but OK and PARAM_RANGE_VIOLATION, which keeps its own line; members of a non-converged group context left to the group's line); applied in both plan formats (`evaluate_rules`). Author tests A1, A4, MISSING_COMPONENT_DATA, MODEL_NOT_APPLICABLE, frozen replay; `tests/analysis/test_assess_not_ok.py` (INVALID_INPUT, uncatalogued code, precedence). U1 replays above (real S3-INT data, no monkeypatch); U2 (S2 golden designs unchanged). Planted M01–M04 caught; M05 (note on an unchanged verdict) survives → PR-S3ST-014. **Excluding nothing is correct**: every MODEL_NOT_APPLICABLE of the 21 shipped kernels means "this model cannot answer this design" (G-07/G-03 for SPWM_3H/SVPWM/DPWM60, m > 1, the undamped filter at resonance, the rectifier at V_d ≤ 0, G-10 with no current); none is a method planned for a topology it does not apply to (methods are resolved per topology binding). The one doubtful case, an idle operating point, was already INCOMPLETE before the fix (P01, PR-S3ST-012) |
| PR-S3ST-002 | MAJOR | **VERIFIED_CLOSED** | `context_scope: ENVELOPE` in the schema (optional, absent = EACH_CONTEXT); `methods.magnetics@1.1.0` (same frozen kernel); `impact.fingerprint_rows` reads every context for an ENVELOPE method, plus the point list in its PLAN row; `UNMARKED_ENVELOPE_METHODS` → INCOMPLETE with note in report, preview and save summary. One-point PF case and point-set change: author tests (E1/E2, added point, the former strict xfail now passing). Unmarked 1.0.0: U1 (INCOMPLETE until re-resolved, then COMPLETE). **Sweep:** I read the `compute` loop of all 21 kernels — 20 compute context *i* from inputs at *i* only; `mag.core_choice_envelope` is the only cross-context reader; envelope rules were already covered (`rule_read_contexts`). Planted M06, M08 caught; M07 (point list removed from the ENVELOPE plan fingerprint) survives as an **equivalent** mutant: an added or removed point already adds or removes the cross-context rows, which stales the result by itself |
| PR-S3ST-003 | MINOR | **VERIFIED_CLOSED** | `POST /revisions/{id}/dependency-edges`: VALUE_DEPENDENCY → 422 `EDGE_TYPE_NOT_AUTHORABLE`, other kinds 422 `REQ_SCHEMA_INVALID`, unknown revision 404; second tenant 404 (P03); M09 caught. Every re-gate has a register row: OI-069 → S5 (Q-4), OI-087 → S4, OI-088 closed for generated points (OI-132 keeps hand-made points), OI-096 → S9, pin maps OI-150 → S6, RC-153 for the partial build |
| PR-S3ST-004 | MINOR | **VERIFIED_CLOSED** | `_keys_free` + unique-violation backstop; P04 (no 500 on the create routes tried); M10 caught |
| PR-S3ST-005 | MINOR | **VERIFIED_CLOSED** | D18 test (`test_probe_d18_…`, one reason naming OP2); PR-S3THERM-009 (group fields, reason, stability, tolerance from the replay's manifest) M11, M12, M13 caught; -010 M14 caught; -011 tests added (T08, N04, N06, N07, N08/N09, N11, N12); -012 M15 caught |
| PR-S3ST-006 | MINOR | **VERIFIED_CLOSED** | RC-151 (36/36 at worksheet level, 32/36 through methods; the four vectors move to S4/S7) |
| PR-S3ST-007 | MINOR | **VERIFIED_CLOSED** | PR-S3ENV-017 (i) M19, (ii) M18 caught, (iii) merge test; -018 M17 caught; -019 text; -021 precision assertions (N07c not added, stated in RESULT §8 — accepted, code path unchanged since S3-ENV r3). OI-134 (a) closed, (b) → S4 |
| PR-S3ST-008 | OBSERVATION | **VERIFIED_CLOSED** | `moved` list and reason (`generation.py:296-305`); DR-071 item 2 corrected; M16 caught |
| PR-S3ST-009 | OBSERVATION | **CLOSED (recorded)** | Owner card Q-6 in `tasks/S3/DECISIONS.md`; owner answer pending |
| PR-S3ST-010 | OBSERVATION | **CLOSED (recorded)** | Q-6 (UI-02 before the exit) |

## Closure — round-1 leftovers

| Item | Closure | Evidence |
|---|---|---|
| PR-S3THERM-009, -010, -011, -012 | VERIFIED_CLOSED | as PR-S3ST-005 |
| PR-S3ENV-017, -018, -019, -021 | VERIFIED_CLOSED | as PR-S3ST-007 |
| PR-S3ENV-020 (per specification or per point) | Owner (Q-5) | built per specification; safe (refusal) |
| S1 duplicate named point → 500 | VERIFIED_CLOSED | PR-S3ST-004 |
| S3-MAG Q1 → Q-2 (HARD flux limit) | VERIFIED (built as recommended; PROPOSED) | `topo.inverters@2.13.0` / topology 1.13.0: `mag.flux_limit` (HARD, OBJECT scope on role OUTPUT_INDUCTOR, `pos.inductor.b_pk` LE `l_f_b_max`, `derived_inputs: [pos.inductor.b_pk]`). P06: PASS ×5 on CORE-C, design FEASIBLE; author test FAIL → INFEASIBLE at 2.344 T, UNKNOWN without the core-loss analysis. **Older designs undisturbed:** U1 `merged_feasible` (1.12.0, frozen by S3-INT code) replays REPRODUCED; 2.12.0 stays published |
| S3-MAG Q2 (M-11 tolerance) | Owner | unchanged, labelled PROPOSED |
| S3-MAG Q3 / PR-S3MAG-012 (inductor as built vs the chosen core) | STILL_OPEN (recorded, OI-101) | For selections, `winding_check` now flags it; outside selections nothing compares `l_out` with G-10's choice |
| OI-140 | VERIFIED_CLOSED | PR-S3ST-002 |
| PR-S3COMP-023 | Half closed; rest re-gated | Migration 0025 `CHECK ((approval = 'APPROVED_FOR_DESIGN') = (approved_at IS NOT NULL))`; applied by `alembic upgrade head` on the U1 and U2 databases holding components, assignments and frozen designs without error; the state half is OI-151 (S9). The migration's comment names "register OI-155", which does not exist (PR-S3ST-013) |
| PR-S3LOSS-007, -008 | VERIFIED_CLOSED (round 1) | unchanged |

## Closure — S3-SEL review round 1 (PR-S3SEL-001…011)

| ID | Round-1 severity | Closure | Evidence |
|---|---|---|---|
| PR-S3SEL-001 | MAJOR | **VERIFIED_CLOSED** as written (objectives from G-10's slot outputs; `winding_check`; `WINDING_NOT_DESIGNED_FOR_CORE` on apply). A residual of the same class, in the conservative direction, is new finding **PR-S3ST-011** | Author core test (CORE-C 197.6 W / 1.172 T dominates CORE-C-L on G-10's design; CORE-C-L applied with the finding naming 29 and 23 turns); M23 (winding always fits), M24 (objective positions ignored) caught. P02: G-10's slot outputs for a candidate are read correctly (`c1_n 32`, `c1_b_pk 1.180`, `c1_reject 0`) |
| PR-S3SEL-002 | MAJOR | **VERIFIED_CLOSED** | `_claim … FOR NO KEY UPDATE`; author test (review + approve < 3 s during a running selection); P05 (no lost update: +4 versions from 4 concurrent reviews; NO KEY UPDATE still excludes NO KEY UPDATE; KEY SHARE not blocked; no key column updated); M20 caught. The comp triggers' `FOR SHARE` (0016 lines 171, 239) still conflicts with NO KEY UPDATE, so a fact or curve written outside the claim still waits for a claim in progress |
| PR-S3SEL-003 | MINOR | **VERIFIED_CLOSED** | Apply reads the artefact through `read_artifact`, compares outcome, content hash and rejections with the row, takes outcome, on-front and multiplicity from the verified artefact; security event on both refusals; 0024 composite FK + `tr_decision_feasible`. M26 (trigger dropped) caught. M21 (outcome clause removed from the row/artefact comparison) survives as an **equivalent** mutant: every later decision reads the artefact's outcome, and a REJECTED↔feasible tamper is still caught by the rejections clause |
| PR-S3SEL-004 | MINOR | **VERIFIED_CLOSED**; the SEL-04 exception is **safe** | `screen` reads `run.assessment`; reasons other than the design's own structural findings reject (`RUN_ASSESSMENT_<verdict>`). Why the exception cannot hide a candidate-caused structural finding: `revision_port.assessment_findings` computes CV-02 and STRUCTURE_UNDETERMINED from nets, terminals, NOT_CONNECTED declarations and stored instantiation findings only — an assignment (all a candidate changes) touches none of them; the match is on the exact reason text read from the original revision inside the selection's snapshot; any other line (a new structural finding of the copy, an unresolved binding, a non-OK output, UNKNOWN/ERROR/FAIL) is in `rest` and rejects; a verdict other than FEASIBLE with no reasons also rejects. M22 (exception swallows every reason) caught; R2, R20 caught. Its cost is stated: on 1.12.0/1.13.0 every "feasible" candidate is feasible except for the design's own CV-02 (Q-7) |
| PR-S3SEL-005 | MINOR | **VERIFIED_CLOSED** | 422 for objective context, mixed margin units, MIN margin sense, objective positions; M25 caught; R8, R12 caught |
| PR-S3SEL-006 | MINOR | **VERIFIED_CLOSED** | Re-planted R2, R6, R7, R8, R9, R10, R11, R12, R14b, R20: **10 of 10 caught** (§ Planted defects) |
| PR-S3SEL-007 | OBSERVATION | Noted | CL-S3SEL-001 fix is on this branch (`impact.compute` hashes `input_document`) |
| PR-S3SEL-008 | OBSERVATION | VERIFIED_CLOSED | RESULT, RC-143, OI-145, SEL-09 read "NFR-005 not verified (proxy measurement)" |
| PR-S3SEL-009 | OBSERVATION | VERIFIED_CLOSED | design snapshot stores lockfile sections A and C (`_scratch`), asserted by the multiplicity/plan test |
| PR-S3SEL-010 | OBSERVATION | VERIFIED_CLOSED | (a) OI-143 states the budget and limit do not fit the NFR-size design; (b) multiplicities read inside the REPEATABLE READ snapshot (`selection.py:635-637`), apply uses the artefact's values; R6 caught |
| PR-S3SEL-011 | OBSERVATION | Recorded | OI-147 (rule engine, S3 exit) |

## New findings

| ID | Severity | Location | Finding | Evidence | Exact correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3ST-011 | MINOR | `src/peep/components/selection.py:322-328` (`screen`: every non-OK output anywhere rejects) with `_candidate` placing the core at the target `l_out`; `docs/adr/DR-072.md` item 8 ("the flux check at `l_out` applies"; "flagged, not refused"); `tasks/S3-SEL/DECISIONS.md` SEL-08 | **The core search still screens each core on the winding entered at `l_out`, so a core that G-10 designs feasibly can be rejected, and the front can miss its best member.** Round 1 fixed the ranking (G-10's slot outputs). The screen still reads the `l_out` methods, which use the entered turns and conductor area: a core needing more turns than entered gives `b_pk > B_max` at `l_out`, `OUT_OF_MODEL_RANGE`, so `METHOD_OUTPUT_NOT_OK` (and on topology 1.13.0 also `mag.flux_limit` FAIL, `RUN_ASSESSMENT_INFEASIBLE`). The rejection names `l_out` and b_pk, not the winding; the winding is "flagged, not refused" (SEL-08) only for cores needing *fewer* turns. If every library core needs more turns than the entered winding, the report is `EMPTY_FEASIBLE_SET` although G-10 finds feasible cores. Conservative (never a wrong feasible part), but SEL-08 tells the owner something that does not hold, and M-02 (removing the candidate-core positions, OI-144) rests on the core search being a faithful replacement | P02 (topology 1.12.0, `positions [l_out]`, `scratch_positions` the three slots, criteria `mag.core_choice`, objectives IND_LOSS, FLUX as in the author's core test). `FIX-CORE-C-S`, G-10's own design in its slot at OP1: `c1_n 32`, `c1_b_pk 1.1804 T` (≤ 1.2), `c1_window 0.496`, `c1_d_t 20.6 K`, `c1_reject 0`, objectives `inductor_loss 147.4 W`, `peak_flux 1.1804 T` (CORE-C: 197.6 W, 1.1722 T — the two trade off, so both belong on the front). Outcome: CORE-C `PARETO`; CORE-C-S `REJECTED` `[METHOD_OUTPUT_NOT_OK OUT_OF_MODEL_RANGE, RUN_ASSESSMENT_INCOMPLETE]`, rejections `OUTPUT_INDUCTOR_CORE_LOSS b_pk at sys/inverter[1]/l_out: OUT_OF_MODEL_RANGE` in all five contexts (`l_out` b_pk 1.302 T with 29 turns); `winding_check.fits false`, designed 32/31 turns vs entered 29 | In a core selection (`slot is not None`) when `winding_check.fits` is False, give the rejections that come only from `l_out` results reading the entered winding (outputs of analyses reading `pos.inductor.n_turns` or `pos.inductor.a_cu` at the target, and HARD results reading those outputs) the reason `WINDING_NOT_DESIGNED_FOR_CORE` with G-10's designed turns and area per context ("G-10 designs this core feasibly with N turns; enter that winding and run the selection again"), keeping it a rejection. Correct DR-072 item 8 and SEL-08: a core whose designed winding differs from the entered one may be rejected at `l_out`; "flagged, not refused" applies only when `l_out` stays inside its limits. Test: P02 as an HTTP test (FIXTURE core with A_e × 0.9) asserting the new reason and G-10's `c1_reject 0`. Do not remove the candidate-core positions (OI-144) on the strength of the core search until this is closed | PR-S3SEL-001 | NEW |
| PR-S3ST-012 | OBSERVATION | `src/peep/analysis/methods/kernels/mag_inductor_design_v1_0_0.py:91-96` (`a_cu = i_rms/J ≤ 0 → MODEL_NOT_APPLICABLE`); `mag.core_choice_envelope` (a non-OK point makes every point non-OK) | **An idle operating point (no load current) makes the whole envelope core choice INCOMPLETE.** G-10 has no answer at I_rms = 0, and the envelope choice passes that to every point. The verdict was already INCOMPLETE before PR-S3ST-001 (the rule `mag.core_choice` is UNKNOWN/ERROR), so the fix changes only the reason lines; it is the only MODEL_NOT_APPLICABLE I found that a designer may meet on a sound design (a no-load corner of a generated envelope) | P01: control `FEASIBLE []`; with 0 kW at OP1: `OUTPUT_INDUCTOR_DESIGN` and `…_CORE_CHOICE` `MODEL_NOT_APPLICABLE` at OP1, the choice `UNKNOWN_INPUT` at the four other points, verdict `INCOMPLETE` | None required now. Owner question Q-8: should a point where G-10 does not apply (no current) be left out of the envelope core choice, with a finding, instead of making it unknown everywhere? Until answered, the INCOMPLETE verdict is the safe answer | — | NEW |
| PR-S3ST-013 | OBSERVATION | `migrations/sql/0025_s3st_approval_time.sql:5`; register OI-101 (`register_data.py:297`); `src/peep/analysis/runs.py:1769` | Three text slips. (a) Migration 0025 says the state half of PR-S3COMP-023 "stays open (register OI-155)"; the row is OI-151. (b) OI-101 says the `l_out` CV-02 findings block RELEASE; they make every assessment of a 1.12.0/1.13.0 design INCOMPLETE (Q-7), and Q-7 is in no register row. (c) The replay sentence for a run stored by planner 1.0.0 lists "open structural findings, analyses without a method and method inputs outside their range" but not "method results that are not OK" (the reasons it appends do show them) | `grep OI-155` → only the migration comment; OI-101 text as quoted; `runs.py:1769-1772` | (a) Correct the comment to OI-151 (comment only; the migration's SQL is unchanged, so no new migration is needed). (b) In OI-101 replace "it blocks RELEASE" with "every assessment of such a design is INCOMPLETE (owner question Q-7, tasks/S3/DECISIONS.md)" and name Q-7 in its status. (c) Add ", and method results that are not OK (DR-064 item 12)" to that sentence | — | NEW |
| PR-S3ST-014 | OBSERVATION | `tests/db/test_s3st_api.py` (replay tests); `runs.py` `replay_run` (the `new_lines and not legacy` note on an unchanged verdict) | The REPRODUCED_WITHIN_TOLERANCE branch of the DR-064 item 12 replay (verdict unchanged, reasons changed) has no test: removing its note passes 117 tests (planted M05). The behaviour is right (U1 `a1_incomplete_unknown`) | M05 MISSED: `tests/db/test_s3st_api.py tests/db/test_s3plan_api.py tests/db/test_s2rel_api.py tests/db/test_s3therm_api.py` → `117 passed` | Add the case to `test_a_design_frozen_feasible_before_the_rule_…`: a design already INCOMPLETE (no TH_CASE declaration) with the unanswered analysis, frozen under the monkeypatched 2.0.0 rule, replays `REPRODUCED_WITHIN_TOLERANCE` with the "reasons listed with the assessment differ" note, no quarantine | — | NEW |

## Q-7 (CV-02 at `l_out`): judgement

- **Merge with Q-7 open: acceptable.** The INCOMPLETE verdict of every 1.12.0/1.13.0 design is the true
  verdict: a series part in no net. It is the safe direction; nothing is reported FEASIBLE that should not be. Frozen
  designs replay unchanged (U1 `merged_feasible`). The author's diagnosis reproduces: with the six TH_CASE and the two
  `l_out` terminals declared not connected, the merged design is FEASIBLE on 1.12.0 (U1) and on 1.13.0 (P06), with the
  flux rule passing.
- **Recommendation (a) plus (c) in the meantime: sound.**
  - (b) would hide exactly the floating series part PR-S3MAG-011 was about.
  - (c) is safe, as argued under PR-S3SEL-004, and harmless after (a): it then never matches.
- **Three points for the owner card:**
  - (a) needs a new topology version, and drafts must be re-pinned to it to leave INCOMPLETE. Say so in the answer and
    move OI-101's gate (S6) to the stage that builds (a).
  - Independently of Q-7, no inverter design can reach FEASIBLE through the HTTP API until a route to declare a terminal
    NOT_CONNECTED exists (S2ST-N-04 (a), APPROVED, with UI-02): the six TH_CASE CV-02 findings cannot be cleared
    without it, and P06 and U1 cleared them through the service.
  - The register should carry Q-7 (PR-S3ST-013 b).

## Planted defects

Each defect was planted alone in `/tmp/rev-s3stage2/plant`, the tests named were run with `-x` on the second
cluster, and the file was restored (`plant_runner.py`, results in `plant_results.txt`).

| # | Planted defect (fix taken out or broken) | Tests run | Result |
|---|---|---|---|
| M01 | not-OK rule skips MODEL_NOT_APPLICABLE | `test_s3st_api.py -k status`, `test_assess_not_ok.py` | CAUGHT (`…not_ok_is_its_own_named_reason[MODEL_NOT_APPLICABLE]`) |
| M02 | not-OK rule skips OUT_OF_MODEL_RANGE (OI-081 a back) | `-k probe_a4`, `test_assess_not_ok.py` | CAUGHT (`test_probe_a4_…`) |
| M03 | uncatalogued error codes ignored | `test_assess_not_ok.py` | CAUGHT |
| M04 | replay drops the plain-words reason for a changed verdict | `-k frozen` | CAUGHT |
| M05 | replay drops the note when only the reasons change | `test_s3st_api.py`, `test_s3plan_api.py`, `test_s2rel_api.py`, `test_s3therm_api.py` | **MISSED** (`117 passed`) → PR-S3ST-014 |
| M06 | ENVELOPE method rows read their own context only | `-k "envelope or e1"` | CAUGHT (`test_probe_e1_e2_…`) |
| M07 | ENVELOPE plan fingerprint without the point list | `-k "envelope or e1"`, `test_s3int_api.py` | **MISSED — equivalent** (point changes already add/remove the cross-context rows) |
| M08 | unmarked 1.0.0 reports COMPLETE | `-k unmarked` | CAUGHT |
| M09 | N-15 refusal removed | `-k edge` | CAUGHT |
| M10 | envelope key check before insert skipped | `-k resource_exists`, `test_parameters.py` | CAUGHT |
| M11 | convergence record: runner not compared | `-k "tamper or record"`, `test_s3therm_api.py` | CAUGHT |
| M12 | convergence record: tolerance from the stored record | same | CAUGHT |
| M13 | convergence record: stability not compared | same | CAUGHT |
| M14 | planner: owner unknowns need not cut every cycle | `tests/analysis/test_solver_groups.py` | CAUGHT |
| M15 | loader: misspelt `derived_inputs` accepted | `tests/contracts/test_s3st_packages.py` | CAUGHT |
| M16 | moved NAMED point not listed | `-k moved` | CAUGHT |
| M17 | value at a dead generated binding accepted (PR-S3ENV-018) | `-k "dead or 018 or narrow"`, `test_s3env_api.py` | CAUGHT |
| M18 | E.9 across kinds not checked at entry (017 ii) | `-k "017 or kinds or bindable"` | CAUGHT |
| M19 | E.9 across kinds not checked within one specification (017 i) | same | CAUGHT |
| M20 | component claim `FOR UPDATE` again | `test_s3sel_api.py -k approvals` | CAUGHT |
| M21 | apply: outcome clause of the row/artefact comparison removed | `-k insert_only` | **MISSED — equivalent** (decisions read the artefact's outcome; the rejections clause still refuses a REJECTED→feasible tamper) |
| M22 | SEL-04 exception swallows every reason | `test_s3sel_ranking.py`, `test_s3sel_api.py -k "hard or outside or ranking or verdict or error"` | CAUGHT |
| M23 | winding check always fits | `-k core` | CAUGHT |
| M24 | objective positions ignored | `test_s3sel_ranking.py`, `-k "core or position"` | CAUGHT |
| M25 | margin sense MIN accepted | `test_s3sel_ranking.py` | CAUGHT |
| M26 | decision guard trigger dropped (0024) | `-k insert_only` | CAUGHT |
| R2 | HARD FAIL rejects only at the target positions | `-k outside` | CAUGHT |
| R6 | apply assigns multiplicity 1 | `-k multiplicity` | CAUGHT |
| R7 | per-candidate savepoint released | `-k switch_selection` | CAUGHT |
| R8 | scratch positions not checked | `-k request` | CAUGHT |
| R9 | `current` and apply ignore the plan hash | `-k multiplicity` | CAUGHT |
| R10 | an evaluation error aborts the selection | `-k evaluation_error` | CAUGHT |
| R11 | no serialization retry | `-k evaluation_error` | CAUGHT |
| R12 | idempotency key looked up across revisions | `-k request` | CAUGHT |
| R14b | `comp.candidate_evaluation` without RLS | `tests/db/test_baseline.py -k r06` | CAUGHT |
| R20 | HARD rule ERROR passes the screen | `test_s3sel_ranking.py` | CAUGHT |

34 of 37 caught; of the three that survive, M07 and M21 are equivalent (no behaviour lost), M05 is a test gap with
correct behaviour (PR-S3ST-014). All ten S3-SEL round-1 survivors (R2, R6–R12, R14b, R20) are now caught.

## Validation-claims check

- The S3-ST RESULT and the S3-SEL RESPONSE reproduce where I checked them:
  - every file:line and test named for the closures;
  - the replay behaviour, on real S3-INT data instead of the author's monkeypatched 2.0.0 rule;
  - one migration head 0025, 33 package files, 110 error codes, no duplicate register ID, OpenAPI up to date;
  - the full suite (row 1).
- The author's mutation table holds. Its F003a note is right: removing the outcome clause alone leaves the refusal in
  place, which is why my M21 is equivalent.
- RESULT §9 ("Flux rule vs SEL objectives … agree") is right for what it says: CORE-A/B fail SEL's screen twice on
  1.13.0. It does not cover the residual of PR-S3ST-011: a core that G-10 designs feasibly can be screened out at
  `l_out`.
- No claim of simulation or physical validation was found; all data are FIXTURE.

## Items the reviewer could not verify

- Review Gate 2 itself (OD-13, an agreed tolerance, an independent tool).
- Docker, the UI and the Playwright e2e.
- B-02 on the NPC + 3-stage design.
- That the owner answers recorded in DECISIONS files are his words.
- A selection at the NFR size with concurrent approvals. P05 and the author's test use the 5-context reference.
- An upgrade of a database that holds S3-SEL rows written by the pre-fix 0024. The migration was edited in place
  (RESPONSE), so no such database may exist outside test runs. I upgraded from S3-INT (0023) and `main` (0014) data
  only.

## Owner questions

- **Q-7 (open, from the author): (a) with (c) until then — sound.** See the judgement above, and add that a web route
  to declare "not connected" (S2ST-N-04 a, with UI-02) is needed before any inverter design can be FEASIBLE through the
  web at all.
- **Q-8 (new, PR-S3ST-012) — An operating point with no load current.** At such a point the inductor design method
  has no answer. Today that makes the core choice "unknown" at every point and the design incomplete. Options:
  - (a) leave such a point out of the core choice, with a visible finding;
  - (b) keep it as it is (incomplete, safe);
  - (c) refuse idle points in envelopes that use the core choice.
  **Recommended: (b) for S3, (a) with the next magnetics method version.**
- **M-02 / OI-144 (existing):** do not remove the candidate-core positions until PR-S3ST-011 is closed. Today the core
  search can reject a core that the inductor method designs feasibly with a different number of turns.

## Outcome

**ACCEPT.**
- No CRITICAL or MAJOR finding is open. PR-S3ST-001, -002 and PR-S3SEL-001, -002 are closed, as are all other round-1
  findings of both reviews, apart from the items left with the owner.
- New findings: one MINOR (PR-S3ST-011) and three OBSERVATIONs (PR-S3ST-012…014). They may be fixed on this branch or
  re-gated in writing. PR-S3ST-011 should be settled before the owner answers M-02.
- The stage exit remains conditional on the owner cards (Q-2…Q-8, SEL-01…12, DR-072, DR-073) and on Review Gate 2
  data (Q-6).
