# Result report — GD-01 — round 1

Fields follow the EWO author-report contract (EWO design §8.2). This report states claims, not approval.

| Field | Value |
|---|---|
| Task ID | GD-01 (OD-01c comparison; prepares the OD-01b decision, gate GD) |
| Round | 1 |
| Branch / head commit | `task/GD-01`. Code, data and this report: `d0707e0`; then a merge of `origin/main` (`cf877d9`, PR #18: DR-051, RC-062, RC-080, RC-081) with the register rows interleaved by number (DR-050 and RC-070…072 were still free on main) |
| status | COMPLETED (deliverables); the owner's decision and the independent review are pending |
| CI result on head commit | Run **47655731599** on `d0707e0`: success. Main step `pytest -q`: 1268 passed, 267 skipped (B tests skip without the extra). GD-01 spike step (`.[dev,spike-gd01]`, `PEEP_REQUIRE_SPIKE=1`): ruff clean, 785 passed, quick measurement "A gates True corpus [245, 245]" and B the same. The run on the merge commit is given in the final reply. Earlier runs: 47652964130 (corpus) success; 47654035840 failure (CL-GD-01-004, fixed); 47654576763 and 47654848319 success |

## summary

- **Corpus first.** I built the corpus from the original sources the owner made available (answer Q6), and committed and pushed it before any candidate code (`c966d31`):
  - S1 Rev 0.2 §4.8 and CP Rev 1.1 §2.6/§2.9;
  - WP4A §11.4, §12.2–12.3 and AIB Rev 1.1 §12.3, §12.5.
- **Corpus content: 245 cases**, with expected results fixed by `SHA256SUMS`:
  - the full set of **94 vectors** (12 TCs × V1–V6, 8 V7 vectors, 14 interlocks);
  - 3 extra TC cases;
  - 148 semantic cases.
- **Candidates.** Both are behind I-6:
  - **A** is a PEEP evaluator grown from v0;
  - **B** is the AST compiled to CEL (`common-expression-language` 0.10.0, chosen by the half-day screening) with PEEP extension functions.
- **Gates.** Both pass every owner gate (Q3) and match the oracle on 245/245 cases. They give identical results on 10,000 fuzz ASTs.
- **Comparison.**
  - Speed: A is about 1.7× faster per expression (also on the GitHub runner: 37,685 vs 23,645 in run 47654848319) and about 15× faster over 1,000 contexts.
  - Units: equal, because the pre-pass is shared.
  - Upkeep: A has 731 vs 884 PEEP SLOC, 0 vs 16 third-party packages, and no engine version to pin.
- **Recommendation (PROPOSED):** option A (`docs/adr/DR-050.md`, status PROPOSED). Table: `tasks/GD-01/RESULTS.md`.
- **Corpus pre-review.** As agreed with the coordinator, the step 6a pre-review of the corpus happens together with the independent review of the whole branch.
- **Numbering.** DR-050 and RC-070…072 follow the coordinator's numbering and may need renumbering at merge.

## files_changed_claimed

| Path | Change |
|---|---|
| `tasks/GD-01/TASK_PACKET.md` | Rev 0.2: APPROVED header, revision history, §9 reworded; approval time corrected (PR-S2E-101 rule) |
| `tasks/GD-01/DECISIONS.md` | Owner answers Q1–Q7 word for word as relayed; time "answered before 15:21 IST" |
| `spikes/__init__.py`, `spikes/gd01/__init__.py` | Package markers |
| `spikes/gd01/corpus/` | `build_corpus.py` (corpus and oracle), `cases/*.json` (13 groups), `fixtures.json`, `SHA256SUMS`, `README.md` (source map, conventions, gap status) |
| `spikes/gd01/common/semantics.py`, `typecheck.py` | Shared PEEP semantics and type/dimension pre-pass |
| `spikes/gd01/engine_a/evaluator.py` | Candidate A |
| `spikes/gd01/engine_b/evaluator.py`, `SCREENING.md` | Candidate B; library screening |
| `spikes/gd01/harness/runner.py`, `measure.py` | Shared harness; C1–C7 measurement |
| `spikes/gd01/results/results.json` | Cited measurement run |
| `tests/spikes/gd01/conftest.py`, `test_gd01_corpus.py`, `test_gd01_candidates.py` | Corpus checks; candidates against corpus and gates |
| `pyproject.toml` | Optional extra `spike-gd01 = ["common-expression-language==0.10.0"]`; `[project].dependencies` unchanged |
| `.github/workflows/ci.yml` | GD-01 spike step (installs the extra, ruff on `spikes`, spike tests with `PEEP_REQUIRE_SPIKE=1`, quick measurement) |
| `docs/adr/DR-050.md` | ADR draft "OD-01b engine selection", PROPOSED |
| `docs/architecture/registers/register_data.py` (+ regenerated `T_governance.md`, `Y_appendix_A.md`, CSVs, xlsx) | DR-050 PROPOSED; RC-070, RC-071, RC-072 (CONFLICT, deferred) |
| `tasks/GD-01/RESULTS.md`, `RESULT_r1.md` | Results table; this report |

`git diff origin/main -- src/ contracts/ migrations/` is empty (checked after the merge).

## Requirement checklist (packet §3)

| Req | Source (quoted / ID) | Implementing file | Test |
|---|---|---|---|
| R-01 corpus covers S1 §4.8 semantics, cites sources, labels derived cases | DCP-001 §6 OD-01c "The S1 §4.8 semantics (K3 truth tables, quantifiers, result mapping, vector amendments) as the test corpus" | `corpus/build_corpus.py`, `corpus/README.md` source map | `test_gd01_corpus.py::test_ids_unique_and_every_case_cites_a_source_and_label`, `test_k3_cases_equal_the_contract_fixture`, `test_quantifier_and_result_mapping_rows_of_the_fixture_are_covered`, `test_tc_vectors_follow_cp_26_as_amended_by_s1_48` |
| R-02 same corpus, same I-6 protocol | OD-01c "run against both engine candidates" | `harness/runner.py` | `test_both_candidates_implement_the_i6_port`, `test_corpus_case_matches_the_oracle[A/B]` |
| R-03 all seven criteria by the §6 method | OD-01c "criteria: K3 conformance, unit and dimension handling, error channel, determinism, performance, sandboxing, maintenance" | `harness/measure.py` | `test_results_file_holds_every_criterion_for_both_candidates` |
| R-04 A extends v0 behind I-6 | DCP-001 §6 OD-01b (A) | `engine_a/evaluator.py` | corpus tests [A] |
| R-05 B: AST → CEL + PEEP extensions; AST stays the stored form | OD-01b (B) "AST compiled to it" | `engine_b/evaluator.py` | corpus tests [B]; `test_b_never_splices_ast_strings_into_cel_source` |
| R-06 deterministic, no I/O, total, limits, EXPR_RESOURCE_LIMIT | S.4 MM-06.05 rows 14, 18; I-6 docstring (CP OD01-N3) | `common/semantics.py` (`Budget`, `static_limits`), both engines | `test_identical_results_across_hash_seeds_and_binding_order`, `test_no_file_or_network_access_and_limit_holds`, `test_fuzz_never_escapes`, `test_cpu_time_limit_gives_error_resource_limit`, cases `SB-*` |
| R-07 UNKNOWN never defaulted | CLAUDE.md; AIB §12.3 | `semantics.lookup` (absent → UNKNOWN) | cases `UK-*`, every V3 |
| R-08 no production change; pytest and ruff pass | CLAUDE.md | — | CI 47655731599; empty diff above |
| R-09 ADR selecting the engine, PROPOSED | OD-01c "the result goes to an ADR selecting the engine" | `docs/adr/DR-050.md`, register row | `tests/contracts/test_registers_in_sync.py` (DR-050 row/file agree) |
| R-10 no invented manufacturer/standard data; FIXTURE labels | CLAUDE.md | fixtures and numeric bindings labelled FIXTURE; k_mod is the mathematical form from Rev 3.0 F.8 (RC-031, PROPOSED) | `test_fixture_structures_are_labelled_fixture` |

## acceptance_criteria

| AC | Met? | Evidence |
|---|---|---|
| 1 schema validity / invalid-input marked; source and label | Yes | `test_case_validates_against_the_contract_schemas_unless_marked_invalid_input` (245 parametrised) |
| 2 all 4 NOT, 48 binary, 4 quantifier, 8 result-mapping rows; counts asserted against the fixture | Yes | `test_k3_cases_equal_the_contract_fixture`, `test_quantifier_and_result_mapping_rows_of_the_fixture_are_covered` |
| 3 TC-01…TC-12 present; inexpressible ones listed; TC-05 all five states | Yes | `test_tc_vectors_follow_cp_26_as_amended_by_s1_48`. All 12 are expressed; deviations from the WP4A sketches are in `corpus/README.md` G-7 |
| 4 corpus commit before the first candidate commit; its 6a pre-review recorded | Partly | Order: `c966d31` (corpus) before `c96323f` (candidates). The pre-review happens with the branch review (coordinator instruction) |
| 5 harness uses only the I-6 protocol; conformance test | Yes | `runner.py`; `test_both_candidates_implement_the_i6_port` |
| 6 `results.json` has C1–C7 per candidate from one re-runnable command | Yes | `results.json`; command in `RESULTS.md`; test above |
| 7 fuzz escapes, hash equality, audit events reported | Yes | `results.json` C3/C4/C6 (0, identical, 0) |
| 8 B-native K3 side run reported | Yes | `results.json` `b_native_k3_gap` (6 mismatches of 30, 22 not representable); `test_b_native_cel_logic_violates_e_absorption` |
| 9 no change under `src/ contracts/ migrations/`; pytest and ruff in CI | Yes | Empty diff; CI 47655731599 |
| 10 DR-050 PROPOSED with results and S2 consequences; nothing APPROVED | Yes | `docs/adr/DR-050.md` |
| 11 no standard/manufacturer numbers; FIXTURE labels | Yes | Corpus labels; README |
| 12 checklist, gaps, discrepancies, self-check here | Yes | This file |

## Gaps (packet §4.3) after reading the original text

| Gap | Status |
|---|---|
| G-1 | Closed (S1 §4.8 p. 54 vector-amendment table) |
| G-2 | Closed for forall/exists and max_over/min_over. Open: `count` with U/E elements; aggregation over an empty envelope (both candidates give ERROR: GD01-N-09) |
| G-3 | Open: margin for RELATIVE_TO_LIMIT/`safe_sign`, and any margin for SUBSET_OF/IN |
| G-4 | Partly closed: positive affine cases defined; the outcome of adding two absolute temperatures is still undefined |
| G-5 | Partly closed: division by zero → ERROR (CP V4, AIB §12.5); no catalogue code (both use EXPR_TYPE_ERROR) |
| G-6 | Closed (AIB §12.3: OUT_OF_MODEL_RANGE contributor → ERROR) |
| G-7 | All 12 TCs and both interlock sets expressed. Deviations: TC-02 (curve output as a per-context method output); TC-03 (division by k_v); TC-10 (IMPLIES split into applicability + ACTIVATE); TC-04 role-union scope selector not expressible in one `filter` |

## Discrepancies recorded (not resolved)

- **RC-070.** S.4 says EXPR_UNKNOWN_OPERATOR; the catalogue says EXPR_UNKNOWN_FUNCTION.
- **RC-071.** The CP §2.6 method (G1–G7, weighted comparison, second-engineer oracle, blind readability review, 15-day timebox) differs from DCP-001 OD-01c plus the owner's Q3 rule.
- **RC-072.** S1 §4.8 / AIB §12.4 require a governing context in results; I-6 `Evaluation` has no field for it.
- **Observation (packet D-3), not a register row.** D.5 names the codes STRUCTURE_UNDETERMINED / APPLICABILITY_UNKNOWN for UNKNOWN applicability; the result state is UNKNOWN. The spike reports state UNKNOWN and no code.

## NEW items (author proposals; owner OK needed, or settle in the S2 evaluator task)

| ID | Item |
|---|---|
| GD01-N-01 | Binding keys `<param>@<bind>`; a lambda-variable bind uses the bound object path; reserved keys `__structure__`, `__contexts__`, `__scope__` |
| GD01-N-02 | Binding value forms (number, bool, enum, enum list, `qty`, `interval`, `unknown`, `status`) |
| GD01-N-03 | Structural function semantics on the model (`objects` within stage/parent, `children`, `port`/`net` as 0/1-member sets, `assigned_type()` from `assigned_type@<scope>`, `path_crosses_barrier` from `paths`) |
| GD01-N-04 | `max_over`/`min_over` take (lambda) over the envelope or (set, lambda) over a set; `exists(set)` = non-empty |
| GD01-N-05 | Margin: GE → lhs − rhs, LE → rhs − lhs, in the declared unit; no margin for set comparators |
| GD01-N-06 | A type-check rejection gives constraint state `REJECTED` (code kept) before any evaluation |
| GD01-N-07 | Governing context reported in the trace as `governing=<key>` (until RC-072 is settled) |
| GD01-N-08 | Error codes where the sources name none: division by zero, count over an undefined role, inconsistent barrier path → EXPR_TYPE_ERROR; upstream status passes its own code (SOLVER_NOT_CONVERGED, MODEL_NOT_APPLICABLE, OUT_OF_MODEL_RANGE) |
| GD01-N-09 | Aggregation over an empty set → ERROR |
| GD01-N-10 | k_mod: SPWM_3H = 1/√2, grouped with SVPWM as WP4A §11.4 does |
| GD01-N-11 | Oracle tolerances abs_d per dimension (V, A 1e-9; s 1e-15; Hz 1e-6; dimensionless 1e-12), declared before any candidate ran (S1 §4.8 "Tolerance") |
| GD01-N-12 | CPU budget checked every 256 evaluation steps; static limits depth 32 / 2,000 nodes kept from v0 |
| GD01-N-13 | `OUT_OF_MODEL_RANGE` is accepted as an error code in results, although it is a status name and not in the catalogue |

## finding_responses (author self-findings)

| Finding ID | Response | Justification | Action / commit |
|---|---|---|---|
| CL-GD-01-001 | ACCEPTED | C4 found different hashes under PYTHONHASHSEED 1 vs 2: the trace printed a `frozenset` (enum set) in hash order | `show()` sorts enum sets and renders intervals (`c96323f`). **Sweep:** dimension tuples are sorted; context keys, selected paths and JSON are sorted; no other set/dict iteration reaches results or traces. Proved by `test_identical_results_across_hash_seeds_and_binding_order`, which failed before the fix |
| CL-GD-01-002 | ACCEPTED | The fuzz found `typecheck` raising `AttributeError` on `{"interval": "x"}` (not total) | `typecheck` turns any non-PortError into EXPR_TYPE_ERROR (`c96323f`). **Sweep:** both `evaluate` paths were already total (0 escapes). The 500-case fuzz in the test did not reach this node, so `test_typecheck_is_total_on_malformed_nodes` was added. It fails with the fix reverted (checked: 2 failed) |
| CL-GD-01-003 | ACCEPTED | G7: TC-11-V5 (empty switch selection → NOT_APPLICABLE) had an empty trace | `select` and `barrier` write trace lines (`28744b3`). **Sweep:** all structural functions now trace. `test_every_constraint_result_renders_an_explanation_trace` asserts it for every non-rejected constraint result and every expected governing context |
| CL-GD-01-005 | ACCEPTED | `test_typecheck_is_total_on_malformed_nodes` found `typecheck` accepting malformed literals (`{"bool": 1}`, `{"num": true}`, a non-numeric `qty` value) that `evaluate` turns into ERROR | Literal value types are checked in `typecheck` (this commit). **Sweep:** the `evaluate` literal path (`semantics.literal`) already checked all four literal kinds. The test fails with the check removed (checked) |
| CL-GD-01-004 | ACCEPTED | CI run 47654035840 failed: the measurement imported candidate B in the main step, where the CEL extra is absent | `candidate(name)` imports one engine (`28744b3`). Checked locally with a blocking `cel` stub: without the extra the B tests skip; with `PEEP_REQUIRE_SPIKE=1` they fail |

## verification_performed

| Kind | What | Evidence reference |
|---|---|---|
| UNIT_TEST_RUN | Full suite with PostgreSQL 16 (`PEEP_REQUIRE_DB=1`) and the CEL extra installed, locally (count in the final reply) | local run on the final tree |
| UNIT_TEST_RUN | CI | Run 47655731599 (see header) |
| BUILD | `ruff check src tests migrations spikes` clean | local; CI |
| CALCULATION | Measurement runs (local, 3 full runs; CI quick) | `results.json`; `RESULTS.md` ranges |
| STATIC_REVIEW | Corpus expectations against S1 §4.8, CP §2.6/§2.9, WP4A §11.4/§12.2–12.3, AIB §12.3 text | `corpus/README.md` source map |

No conformance claim to an outside reference is made. The oracle is the author's own, independent of the candidates' code (test) but not of the author.

## Author self-check (tasks/README, mandatory 5 points)

1. **Requirements against source text.** Every packet requirement is mapped above with its clause or decision ID. AC 4's corpus pre-review could not be met as a separate step. It was put to the coordinator, who directed that it happen with the branch review. It is not a deferred gap.
2. **Claims against code and tests, line by line.**
   - Every number in `RESULTS.md` and DR-050 was taken from `results.json` (cited run), the two further local runs (ranges), or CI 47654848319.
   - SLOC: shared 598 = 414 + 184. Engines 133 and 286. 23 extension functions. 16 packages in B's dependency tree, computed from installed metadata with environment markers other than extras not evaluated.
   - TC-03 over 1,000 contexts: A 4.2 ms, B 64–67 ms across the three final local runs. I checked each item.
3. **Real public path.** Tests reach the candidates only through the I-6 methods and the shared harness. Determinism and sandbox checks run the real measurement module in fresh subprocesses. Each fix above is proved by a test that fails with the fix reverted. I re-checked this on a copy for 001, 002, 003 and 005; 004 is proved by the CI main step.
4. **Owner decisions applied word for word.**
   - Q1: three libraries screened, then one built.
   - Q2: B uses PEEP K3 functions, and the gap is reported.
   - Q3: the four gates are named exactly, and the target is not a gate.
   - Q4: structural functions on a shared FIXTURE model.
   - Q5/Q7: `spikes/gd01/`, optional extra, CI step, production dependencies unchanged; the winner seeds S2 (DR-050 consequence).
   - Q6: corpus from the original texts, with the PDFs not committed.
   - Coordinator rules: RC-070+, DR-050, approval time upper bound from the recording commit.
5. **Defect classes swept.** See each finding's sweep note.
   - Hash-order output (001): swept.
   - Non-total entry points and malformed literals (002, 005): swept for both engines and the type-check.
   - Missing trace (003): swept across all structural functions.
   - Optional-dependency import (004): swept. Only `engine_b` and `measure.candidates()` import `cel`, and the tests guard both.

## assumptions

- The relayed card labels are the owner's words (`DECISIONS.md`).
- "94 vectors" means 72 + 8 + 14, as S1 §4.8 states.
- The 3 named contexts per vector (not 12) and in-memory fixtures are acceptable for the comparison, as they are the same for both candidates.

## open_questions / human_decisions_required

| ID | Decision | Options | Recommendation | Blocking for |
|---|---|---|---|---|
| OQ-1 | OD-01b engine (DR-050) | A PEEP evaluator; B CEL + extensions; defer | A (PROPOSED) | Gate GD; S2 evaluator task |
| OQ-2 | Do the CP §2.6 human-review items (second-engineer oracle, blind readability review by two PE engineers, equal logged time budgets, 12 named contexts) need to be done before DR-050 can be approved? (RC-071) | (a) GD-01 evidence under the Q3 rule is enough; (b) do them first; (c) do them in S2 against the chosen engine only | (c): they need people, and both candidates already agree on every case | DR-050 approval |
| OQ-3 | NEW items GD01-N-01…N-13 | Approve now; settle in the S2 evaluator task | Settle in S2 (they become that task's contract) | S2 evaluator |
| OQ-4 | Governing-context field in I-6 (RC-072) | Add a field to `Evaluation`; keep it in the trace | Add a field in S2 (contract change) | S2 evaluator |
| OQ-5 | Error code for arithmetic faults and an undefined role (G-5, GD01-N-08) | New catalogue code(s); keep EXPR_TYPE_ERROR | New code `EXPR_ARITHMETIC_ERROR` in S2 | S2 evaluator |
| OQ-6 | A's median 40k/s is below the 100k/s target (a target, not a gate) | Accept as an S2 optimisation item; revisit the target | Accept as an S2 item | S2 evaluator |
| OQ-7 | Margin for RELATIVE_TO_LIMIT and set comparators (G-3) | Define in S2; leave undefined | Define in S2 with the WP5 owner | S2 constraint service |
