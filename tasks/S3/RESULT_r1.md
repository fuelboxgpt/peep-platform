# Result report — S3 stage review fixes (S3-ST-FIX) — round 1

Fields follow the EWO author-report contract (EWO design §8.2). Reports are claims; the evidence is named.

| Field | Value |
|---|---|
| Task | Fixes for `tasks/S3/REVIEW_claude_S3ST_r1.md` (PR-S3ST-001…010 and the leftovers) |
| Branch / commits | `task/S3-ST-FIX` from `task/S3-SEL` 64e2f87 + merge of `task/S3-ST` 2d99174 (a7facb8); code e56188b, records 55950c3, this report: the commit that adds it |
| Status | COMPLETED; every item built or re-gated in writing; owner questions Q-1…Q-6 in `tasks/S3/DECISIONS.md` (Q-1 already APPROVED, S2ST-N-12 b) |
| Decision record | DR-073 (PROPOSED, except item 1 = APPROVED DR-064 item 12) |
| Selection code | `src/peep/components/selection.py` not touched |

## 1. One row per finding and leftover

| ID | Change | Where (file:line) | Proving test(s) |
|---|---|---|---|
| PR-S3ST-001 (MAJOR) | Every planned method output that is not OK is a reason `METHOD RESULT NOT OK: <analysis> (<outputs>) in <contexts>: <status> — <plain words>`, assessment INCOMPLETE; UNKNOWN_INPUT, MISSING_COMPONENT_DATA, INVALID_INPUT, MODEL_NOT_APPLICABLE, OUT_OF_MODEL_RANGE, SOLVER_*, any other code. **No status excluded**: every shipped MODEL_NOT_APPLICABLE is "model cannot answer" (G_methods "10 Errors"; N_contracts 422). Outputs of a non-converged group context are named by the group's line. PARAM_RANGE_VIOLATION keeps its old line (S2 golden texts unchanged). Planner 2.1.0. Replay explains a changed verdict (NOT_REPRODUCED) or changed reasons (REPRODUCED_WITHIN_TOLERANCE), never quarantine. Conflict with OI-081 (a) / N-03 recorded (RC-150), N-03 superseded | `src/peep/analysis/runs.py:903` (NOT_OK_TEXT), `:916` (not_ok_outputs), `:985` (reason), `:1760` (replay text); `src/peep/analysis/plan.py:48` | `tests/db/test_s3st_api.py:92` (probe A1, UNKNOWN_INPUT), `:128` (probe A4, OUT_OF_MODEL_RANGE), `:166` (MISSING_COMPONENT_DATA, MODEL_NOT_APPLICABLE), `:190` (frozen design replays NOT_REPRODUCED twice, no quarantine, planner difference); `tests/analysis/test_assess_not_ok.py` (INVALID_INPUT, uncatalogued code, group exclusion, precedence) |
| PR-S3ST-002 (MAJOR) | Manifest field `context_scope` (EACH_CONTEXT \| ENVELOPE; RC-152); `methods.magnetics` 1.1.0 = `mag.core_choice_envelope` 1.1.0, same frozen kernel, ENVELOPE (1.0.0 not edited; topology `^1.0` resolves 1.1.0, no topology bump); impact engine 1.1.0 fingerprints an ENVELOPE result with every context and the point list; a plan resolving unmarked 1.0.0 → report, preview and save summary INCOMPLETE with a note. Sweep: the shipped kernels hold no other cross-context method; envelope rules were already covered (PR-S3IMP-009) | `contracts/schemas/domain/method_package.schema.json:92`; `src/peep/analysis/impact.py:76`, `:83`, `:154`, `:354`; `tools/packages/build_s3st_packages.py`; `packages/fixtures/methods.magnetics@1.1.0.json` | strict xfail now passing: `tests/db/test_s3int_api.py::test_the_envelope_core_choice_goes_stale_when_the_generated_point_set_changes`; `tests/db/test_s3st_api.py:223` (probe E1/E2: preview, save summary COMPLETE with right counts, all five envelope and rule results stale, new run 3 → 0, INFEASIBLE), `:252` (point set), `:265` (unmarked 1.0.0 INCOMPLETE); `tests/contracts/test_s3st_packages.py` |
| PR-S3ST-003 | N-15 built: `POST /revisions/{id}/dependency-edges` refuses VALUE_DEPENDENCY with EDGE_TYPE_NOT_AUTHORABLE (catalogued, 422); other kinds REQ_SCHEMA_INVALID (no trace graph yet, RC-153). N-12 (b) / OI-069 re-gated to S5 as Q-4 (PROPOSED). OI-087 → S4, OI-088 closed for generated points (OI-132 carries hand-made points), OI-096 → S9. Pin maps → S6 (OI-150) | `src/peep/analysis/edges.py`; `src/peep/api/routes/runs.py:175`; `contracts/errors/error_codes.json` (EDGE_TYPE_NOT_AUTHORABLE); register | `tests/db/test_s3st_api.py:282`; route map `tests/api/test_api_contract.py` |
| PR-S3ST-004 | `_keys_free` before the insert + unique-violation backstop: envelope key, context key, named-point name (legacy key, unique across envelopes), second DESIGN_WIDE → 409 RESOURCE_EXISTS naming it. Sweep of create routes: requirements, allocations, rule instances, components, generator check first; workspace catches; assignments delete-then-insert; selection by idempotency key — no other unhandled unique violation found | `src/peep/parameters/service.py:55`, `:81`, `:335`, `:356` | `tests/db/test_s3st_api.py:297` (probe C1 and the sweep, nothing written) |
| PR-S3ST-005 | D18 test. PR-S3THERM-009: replay compares members, unknowns, policy, runner, reason exactly, stability 1e-6 relative (author-chosen, PROPOSED), residuals with the replay's pinned tol_abs; residual differences within it are a note. -010: owner's unknowns must cut every cycle (graph without the unknown edges acyclic); DR-069 item 1 / RC-121 wording corrected. -011: T08, N11, N12 (HTTP), N04, N06, N07 (runner), N08/N09 (parametrised tamper). -012: a `derived_inputs` entry the rule does not read refuses the package | `src/peep/analysis/runs.py:1537`, `:1549`; `src/peep/analysis/planner.py:153`; `src/peep/knowledge/loader.py:351` | `tests/db/test_s3st_api.py:321` (D18/N11/N12), `:342` (T08), `:399` (7 one-field tampers); `tests/analysis/test_solver_groups.py` (cases 08/09, N04, N06, N07); `tests/contracts/test_s3st_packages.py` (loader) |
| PR-S3ST-006 | RC-151: 36/36 vectors at worksheet level, 32/36 through methods; TV-G05-001, -N1, TV-G06-001 → S4, TV-G14-001 → S7 | register | — (text) |
| PR-S3ST-007 | PR-S3ENV-017 (i) within one specification, (ii) at entry, (iii) at a merge — DUPLICATE_QUANTITY_BINDING; -018: value entered where the generated binding of that definition is dead → GENERATED_VALUE_CONFLICT, finding text says "regenerate … send a corrected specification"; -019 finding/E-17 text; -021 precision assertions (X07, X08, X13, X14). OI-134 (a) reworded to the three routes and closed; (b) → S4 | `src/peep/parameters/generation.py:160`, `:369`, `:385`, `:418`; `src/peep/parameters/service.py:651`; `src/peep/parameters/revision_port.py:189` | `tests/db/test_s3st_api.py:428`, `:442`, `:455` (017 i–iii), `:472` (021 merges), `:506` (018 + narrow mask); `tests/db/test_s3env_api.py::test_an_unresolved_generated_binding_reads_unknown_where_the_method_reads_it` (last line now 409, as the r3 review asked) |
| PR-S3ST-008 | `moved` list and reason for a kept NAMED point with changed coordinates (response and `last_regeneration`); DR-071 item 2 corrected | `src/peep/parameters/generation.py:296`; `src/peep/api/models.py` (GenerationOut.moved) | `tests/db/test_s3st_api.py:527` |
| PR-S3ST-009, -010 | Owner card Q-6 (text only) | `tasks/S3/DECISIONS.md` | — |
| Q-2 | `topo.inverters` 2.13.0 / `inv.vsi2l/3w` 1.13.0 = 2.12.0 + HARD `mag.flux_limit` (B̂ ≤ B_max at `l_out`, B̂ a derived input); flag kept | `tools/packages/build_s3st_packages.py`; `packages/fixtures/topo.inverters@2.13.0.json` | `tests/db/test_s3st_api.py:562` (FAIL → INFEASIBLE at 2.344 T, PASS on CORE-C, UNKNOWN without the core-loss analysis); `tests/contracts/test_s3st_packages.py` |
| Q-5, Q-6 | E-15/E-16 per specification as built; conditional exit — text only | `tasks/S3/DECISIONS.md` | — |
| PR-S3ENV-019 | Text in the run finding and E-17 | `src/peep/parameters/revision_port.py:189`; `tasks/S3-ENV/DECISIONS.md` | `tests/db/test_s3st_api.py:506` (finding text) |
| PR-S3COMP-023 | One-line check: migration 0025 `(approval = 'APPROVED_FOR_DESIGN') = (approved_at IS NOT NULL)`; the "approve only a LOCKED revision" half needs a replaced guard function → OI-151 (S9) | `migrations/sql/0025_s3st_approval_time.sql` | migration chain test (head 0025); every component test that approves passes |

## 2. Verification that each new test fails with its fix removed

Planted one at a time with `/tmp/s3st_mut/mutate.py` (backup and restore, no git), selected tests run:
20 of 20 caught — 001 assess (3 failed), 002 env marker (2), 002 unmarked note (1), 004 key check (1), D18 (1), T08
(1), 009 group fields (4: members, unknowns, policy, runner), 009 tolerance source (1), 009 reason (1), 009 stability
(1), 010 planner (1), 012 loader (1), 017 i/ii/iii (1 each), 018 (1), 008 (1), N06, N07, N04 (1 each). The N-15 route and
the Q-2 rule do not exist without their fix (404 / no rule). Tree clean after the run.

## 3. Changed test expectations (each justified)

| Test | Before → after | Reason |
|---|---|---|
| `tests/db/test_s3plan_api.py::test_an_out_of_model_range_value_is_kept_passed_on_and_the_rule_carries_the_warning` | FEASIBLE with one WARNING → INCOMPLETE with three `METHOD RESULT NOT OK … OUT_OF_MODEL_RANGE` reasons + the WARNING | APPROVED OI-075 (b) supersedes N-03 / OI-081 (a) (RC-150); value kept and evaluated as before |
| `tests/db/test_s2runb_api.py::test_nothing_checked_is_incomplete` | "nothing checked" was the last reason → first reason, followed by the DC_LINK_MIN_VOLTAGE UNKNOWN_INPUT reason | verdict unchanged (INCOMPLETE); the unanswered planned analysis is now named |
| `tests/db/test_s3env_api.py::test_an_unresolved_generated_binding_reads_unknown_where_the_method_reads_it` | last write 200 → 409 GENERATED_VALUE_CONFLICT | PR-S3ENV-018 as the r3 review wrote it |
| `tests/db/test_parameters.py::test_r02_env_inv_001_and_design_wide` | second DESIGN_WIDE context raised `psycopg UniqueViolation` → PortError RESOURCE_EXISTS naming DESIGN_WIDE | PR-S3ST-004 sweep (found by the full suite run 1) |
| `tests/db/test_s3int_api.py::test_the_envelope_core_choice_goes_stale_when_the_generated_point_set_changes` | strict xfail → passes | PR-S3ST-002 |
| `test_s3plan_api.py` (3 lines), `test_s2st_api.py` PLANNER_DIFF | planner 2.0.0 → 2.1.0 | version bump for the changed verdict rule |
| `tests/contracts/test_shipped_packages.py` | 31 → 33 packages | methods.magnetics 1.1.0, topo.inverters 2.13.0 |
| `tests/contracts/test_migration_heads.py` | head 0024 → 0025 | migration 0025 |
| `tests/db/test_s3mag_api.py` OLD list | also leaves out methods.magnetics 1.1.0 and topo.inverters 2.13.0 | 1.1.0 needs params.magnetics, which OLD leaves out |

## 4. Golden hashes

No golden or worksheet hash changed (`tests/golden` passes; `packages/fixtures/HASHES.json` untouched). Runs whose method
outputs are all OK hash exactly as before. Output hashes of runs with a non-OK output change (new reason lines); no test
pins such a hash. Plan hashes of designs that now resolve `mag.core_choice_envelope` 1.1.0 instead of 1.0.0 differ (the
method name is in the plan); the S3-INT test compares hashes run against run only.

## 5. New versions and migrations

peep-planner 2.1.0; impact engine 1.1.0; `methods.magnetics` 1.1.0; `topo.inverters` 2.13.0 / `inv.vsi2l/3w` 1.13.0;
manifest schema field `context_scope`; catalogue code EDGE_TYPE_NOT_AUTHORABLE; route
`POST /revisions/{id}/dependency-edges`; `GenerationOut.moved`; migration 0025 (down_revision 0024). Register numbers
used: DR-073, RC-150…153, OI-150, OI-151.

## 6. Verification performed

| Command | Result |
|---|---|
| `nice -n 10 python -m pytest -q -rfE -p no:cacheprovider` (full) | run 1 stopped by the 30-min background limit at 71 % (machine shared), one failure seen; run 2: `1 failed, 3105 passed, 267 skipped in 2022.42s` — the one failure is `test_parameters.py::test_r02_env_inv_001_and_design_wide`, which expected the old raw UniqueViolation (§3); expectation updated after run 2 had collected the file, then `tests/db/test_parameters.py`: `52 passed`. Baseline was 3,060 passed + 267 skipped + 1 xfailed: +46 new tests, the strict xfail now passes |
| targeted DB + non-DB set before commit (`tests/db/test_s2*/s3*`, shipped, knowledge, parameters, analysis, api, contracts, golden) | `2092 passed in 1254.06s`; `tests/db/test_s3st_api.py`: `26 passed` |
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| register IDs | ADR 73, OPEN 108, RECON 115, no duplicate; `test_registers_in_sync.py` passes |

## 7. Author self-check (tasks/README.md)

1. Every requirement checked against its source: DR-064 item 12 quoted word for word in `runs.assess`; OI-140 (a), N-15
   (S1 T2-20), E.9, G-10 item 9 as quoted in DR-073; PR-S3ENV-017/018 built as the r3 review wrote them.
2. Every claim in this report re-checked against code and tests (file:line in §1 taken from the committed tree).
3. Every new test goes through HTTP and PostgreSQL except the runner, planner, loader, package and `assess` unit tests,
   which test pure functions; each fix proved by a test that fails without it (§2).
4. Owner decisions applied word for word: S2ST-N-12 (b) built; Q-C (b) NOT built (separate S2 follow-up); nothing
   marked APPROVED that the owner did not approve.
5. Sweeps: non-OK statuses (all kernels' MODEL_NOT_APPLICABLE read, none excluded); cross-context methods (all kernels;
   only the envelope choice); unique violations on create routes (§1 PR-S3ST-004); E.9 routes (three).

## 8. Not done, and why

- PR-S3ENV-021 N07c (rebinding a kept coordinate from another element to the locked one after a milestone): needs a
  second inverter in the test design; not added. The code path is unchanged since the r3 review, which found it correct.
- PR-S3COMP-023 state half: not a one-line check (OI-151, S9).
- Q-C (b): not built, as instructed.

## 9. Merge of S3-SEL round-1 fixes

| Item | Result |
|---|---|
| Merge | `task/S3-SEL` 03d571c (checked with `git ls-remote`) merged normally into `task/S3-ST-FIX` as a0e26e7 |
| Conflicts | Registers only: `register_data.py` (two hunks: SEL's changed DR-072 next to DR-073; SEL's OI-147 next to OI-150/151), resolved by keeping every row of both sides; the generated files (`ADR.csv`, `Open_issues.csv`, `T_governance.md`, `PEEP_Registers.xlsx`) rebuilt with `build_registers.py`. ADR 73, OPEN 109, RECON 115, no duplicate ID. SEL's edits to RC-143, OI-143 and OI-145 merged without a conflict |
| Migrations | 0024 (edited in place on SEL) merged without a conflict; one head, chain 0025 → 0024 → 0023 (`test_migration_heads.py` passes) |
| `error_codes.json` | merged without a conflict: 110 codes, no duplicate; EDGE_TYPE_NOT_AUTHORABLE, SELECTION_RECORD_MISMATCH and WINDING_NOT_DESIGNED_FOR_CORE all present |
| Count tests | no conflict; shipped package count 33 and migration head 0025 still pass |
| Flux rule vs SEL objectives | They agree. `mag.flux_limit` (topology 1.13.0) reads `pos.inductor.b_pk` at `l_out` (from `mag.core_loss_igse` on the core placed there) and the stage's `l_f_b_max`; it does not read `l_core_*`. SEL places a candidate core at `l_out` (target) and at `l_core_*` (scratch), takes its objectives from `l_out` outputs, and compares the entered winding with the `l_core_*` design. On a 1.13.0 design, a candidate driven above B_max already fails SEL's screen twice: the core-loss output is OUT_OF_MODEL_RANGE (METHOD_OUTPUT_NOT_OK) and the HARD rule FAILs. SEL's tests use topology 1.12.0, which has no flux rule |

**CV-02 at `l_out` (owner question Q-7).** Since S3-INT the output inductor's terminals A and B are required again
(S3-MAG minor 011), but no topology version connects `l_out`. I checked this on the merged reference design
(`test_s3int_api.reference`, a throwaway probe file that has been deleted):
- As built, the verdict is INCOMPLETE with eight CV-02 findings: `l_out.A`, `l_out.B` and the six switch `TH_CASE` terminals.
- With the `TH_CASE` terminals declared not connected, it is INCOMPLETE with exactly two reasons, the `l_out` CV-02 findings.
- With those two declared not connected as well, it is FEASIBLE with no reason.

So every design on topology 1.12.0 or 1.13.0 is INCOMPLETE because of the floating inductor alone, and my new
method-result rule adds nothing there (all outputs OK). My new tests do not depend on it:
- probe E1/E2 ends INFEASIBLE, which takes precedence;
- the flux test checks the rule result, and INFEASIBLE for CORE-A;
- the A1/A4 and per-status tests use topologies 1.6.0 and 1.11.0, which have no inductor.

SEL's exception (SEL-04 / DR-072 item 4) shows this design-level finding to every candidate instead of rejecting them
all. Recorded as Q-7 in `tasks/S3/DECISIONS.md`:
- (a) connect `l_out` in a new reference topology version;
- (b) make the terminals not required until a filter stage exists;
- (c) keep SEL's exception.

**Recommended: (a), with (c) kept until that version exists.** Nothing built; tests unchanged.

**Full suite after the merge** (run once with `nice -n 10`, in chunks so that each part finishes inside the
tool limit):

| Part | Result |
|---|---|
| everything outside `tests/db` | 2183 passed, 267 skipped |
| S1/UI DB files | 491 passed, 1 failed (see below) |
| S2 DB files | 185 passed |
| S3 COMP/ENV/IMP | 107 passed |
| S3 INT/LOSS/MAG/PLAN | 90 passed |
| S3 THERM/S3-ST | 43 passed |
| S3-SEL, bench, shipped | 31 passed |

- **Total:** 3,114 passed, 267 skipped, of 3,381 collected.
- **The one failure** was `test_shipped.py::test_a_requirement_outside_the_directory_is_reported_by_name`. My chunk ran
  `test_ui01b_api.py` before `test_shipped.py`, the opposite of the normal alphabetical order, and ui01b publishes a
  SYSTEM `vocab.porttypes`, which that test does not expect. It passes alone and in its normal place (last part: 17 of
  17). This is an ordering dependency in the tests, not caused by this branch.
- PostgreSQL 5563 stopped once during the run; I restarted it and re-ran the affected part.
- `ruff check src tests migrations tools`: all checks passed.
- `python -m peep.api.openapi --check`: up to date.
