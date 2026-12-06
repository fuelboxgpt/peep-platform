# GD-01 — OD-01b engine comparison (OD-01c test plan)

| Field | Value |
|---|---|
| Task | GD-01: run the approved OD-01c comparison and prepare the OD-01b engine decision (gate GD) |
| Packet status | APPROVED (owner, 2026-12-06, question card, see DECISIONS.md) |
| Packet revision | 0.2 (owner approval and answers to Q1–Q7 recorded; see Revision history) |
| Branch | `task/GD-01` from `main` (at `0fb19d2`, after PR #16) |
| Author / pre-reviewer / reviewer / approver | Claude / independent Claude agent (step 6a, own worktree; the review gate for this task) / Codex (at the S2 stage review, per the 2026-12-05 review strategy) / Owner |
| Accountability | Architecture owner is accountable for OD-01, WP5 delivers, gate GD (DCP-001 §6, register D-10) |
| Baseline | OD-01a and OD-01c APPROVED (owner, 2026-12-05, DCP-001 §6/§10); DR-016, DR-018, DR-046 APPROVED; OD-01b OPEN; OD-02 APPROVED (Pint at the boundary) |
| Sources | DCP-001 §6, §8 (RC-055, RC-056), §10; `docs/adr/DR-016.md`, `DR-018.md`, `DR-046.md`; Rev 3.0 D.4, D.5, D.7 (`docs/architecture/src/D_methods_framework.md`); F.8 TC-01…TC-12 (`F_topology.md`); G-04 (`G_methods.md`); S.2 S0/S2 scope and S.4 MM-06.05 (`S_roadmap.md`); N I-6 (`N_contracts.md`); Q.1 (`Q_security_ai.md`); `contracts/schemas/domain/expression_ast.schema.json`, `constraint_definition.schema.json`, `contracts/schemas/common/quantity.schema.json`; `contracts/fixtures/k3_truth_table.json`; `contracts/fixtures/examples/expression_ast/*`, `constraint_definition/valid/tc03.json`; `contracts/errors/error_codes.json` (EXPR_*); `src/peep/analysis/ports.py` (I-6), `src/peep/analysis/evaluator_v0.py`, `tests/analysis/test_evaluator_v0.py`; `register_data.py` rows OD-01, DR-046, RC-056. S1 Rev 0.2 §4.8 and CP §2.6/§2.9 are **not in the repository** (see §4.3) |

## 1. Purpose (plain English)

Every constraint, applicability rule and interlock in PEEP is stored as a neutral JSON expression tree, the AST. That choice was approved as OD-01a. The approved form does not decide **which engine runs those trees**. There are two candidates:

- **(A)** PEEP's own evaluator, grown from today's evaluator v0.
- **(B)** An existing engine, Google's Common Expression Language (CEL), with the AST translated into CEL and PEEP extensions added.

This task runs both candidates against the same fixed test set and measures them on the seven approved criteria: K3 conformance, unit and dimension handling, error channel, determinism, performance, sandboxing and maintenance. The task ends with a results table, a recommendation, and a draft decision record (status PROPOSED).

**What the owner decides at the end:** OD-01b, the engine choice. **Why it matters for S2:** S2's first item is "Full evaluator (OD-01)" (S.2). The S2 constraint service, assessment and replay, and the TC-05 five-state demonstration, are all built on this engine. Changing the engine after S2 would mean rewriting those parts and re-running every golden vector.

## 2. Scope

| In | Out |
|---|---|
| A fixed comparison corpus derived from the in-repo restatements of S1 §4.8, D.5 and D.7, plus TC-01…TC-12 written as ASTs (FIXTURE values) | **Choosing the engine.** That is the owner's decision. This task delivers evidence and a recommendation |
| Candidate A: a spike that extends evaluator v0 to the full AST behind I-6 | Any change to the stored AST form (OD-01a), the AST schema or the K3 fixture |
| Candidate B: AST→CEL compiler plus PEEP extensions for K3/UNKNOWN, units and the error channel, behind the same I-6 port | Any change to production behaviour: `evaluator_v0.py`, `ports.py` and the instantiation code stay untouched |
| One shared harness that runs any I-6 `Evaluator` over the corpus; benchmark and sandbox scripts | Assessment aggregation (INFEASIBLE > INCOMPLETE > FEASIBLE, MM-06.07); method execution; storage |
| Results table, ADR draft DR-0xx "OD-01b engine selection" (PROPOSED), register row, result report | Turning the winning spike into the S2 production evaluator (a later S2 task) |
| Discrepancy records for conflicts found (for example §4.4 D-1) as PROPOSED RC rows | Resolving those discrepancies |

## 3. Requirement checklist

| Req | Rule | Source |
|---|---|---|
| R-01 | The corpus covers the S1 §4.8 semantics as restated in the repository: K3 truth tables, quantifiers, result mapping, vector amendments (as far as restated); each case cites its source, and derived cases are labelled DERIVED | DCP-001 §6 OD-01c; k3 fixture; D.5; D.7 |
| R-02 | Both candidates run the **same** corpus through the **same** I-6 `Evaluator` protocol (`typecheck`, `evaluate`) | DCP-001 §6 OD-01c; `ports.py` |
| R-03 | Both candidates are measured on all seven criteria by the method in §6 | DCP-001 §6 OD-01c |
| R-04 | Candidate A extends evaluator v0 behind I-6 | DCP-001 §6 OD-01b (A); DR-046 |
| R-05 | Candidate B compiles the AST to CEL and adds PEEP extensions; the AST stays the stored form | DCP-001 §6 OD-01b (B); OD-01a |
| R-06 | Evaluation is deterministic, has no I/O and is total (ERROR, never an exception escape); depth and size limits; over-limit gives E with EXPR_RESOURCE_LIMIT | S.4 MM-06.05 rows 14, 18; `ports.py` I-6 docstring (CP OD01-N3) |
| R-07 | UNKNOWN is never defaulted; a missing value gives U | CLAUDE.md; `evaluator_v0.py` (WP4A §16.5) |
| R-08 | No production behaviour change; `pytest -q` and ruff pass | CLAUDE.md; tasks/README |
| R-09 | The result goes to an ADR selecting the engine, status PROPOSED until the owner approves | DCP-001 §6 OD-01c; CLAUDE.md |
| R-10 | No invented manufacturer or standard data; numeric test values are labelled FIXTURE | CLAUDE.md |

## 4. Corpus

### 4.1 Corpus format

There is one JSON file per case group under `spikes/gd01/corpus/`. Each case holds:

- `id`;
- `ast`, or a constraint definition that validates against the contract schemas;
- `bindings` and an optional structure stub;
- `expect`: truth, value, unit, error code or result state;
- `source`: the exact file and section it comes from;
- `label`: SRC, DERIVED or FIXTURE.

The corpus is committed and reviewed (pre-reviewer checks it against its sources) **before** either candidate is built. Expected results never change after a candidate runs, except through a recorded finding.

### 4.2 Mapping of rules to corpus cases

| Group | Cases | Rule | In-repo source | Label |
|---|---|---|---|---|
| K3-NOT | 4 | NOT over T/F/U/E | `k3_truth_table.json` "not"; D.5 | SRC |
| K3-BIN | 48 | 16 (a,b) rows × and / or / implies, including all E rows ("E absorbs") | k3 fixture "binary"; D.5 table; test_catalogue_and_ports (G5, OD01-N4) | SRC |
| K3-NARY | ~8 | and/or with ≥3 arguments: same result for every argument order; any E gives E; F dominates U in `and`, T dominates U in `or` | Derived from the binary table; the n-ary fold is v0 behaviour (CL-11c) | DERIVED |
| K3-CMP | ~10 | Comparisons with a U operand give U; eq/ne on booleans with U/E; lt/gt on enums give E | `evaluator_v0.py`; tests | DERIVED (v0 behaviour, NEW CL-11c) |
| QF | 4 + ~8 | forall over an empty known set → T; exists over an empty set → F; undetermined membership → U; count over an undefined role → E. Extension: forall with an F and a U element → F, all T plus one U → U, any E element → E (exists by duality) | k3 fixture "quantifiers" (4 SRC); extension DERIVED from K3 AND/OR | SRC + DERIVED |
| RM | 8 | applicability F → NOT_APPLICABLE; U with BLOCK → UNKNOWN; U with ACTIVATE → evaluate; expression T → PASS; F → FAIL with margin < 0; U → UNKNOWN; E → ERROR; margin 0 → PASS | k3 fixture "result_mapping"; D.7; D.5 (`on_unknown`) | SRC |
| RM-X | ~4 | an upstream NOT_CONVERGED or ERROR input → ERROR; margin in the declared unit; governing context = arg-max/arg-min, ties broken by canonical context key | D.7 | SRC (Rev 3.0, PROPOSED text) |
| IV | 4 | interval with an unknown endpoint → U; lo > hi → E; `subset_of` over intervals with mixed kV/V (`tc01_subset.json`) | `expression_ast.schema.json` interval description (cites S1 §4.8); examples | SRC + FIXTURE |
| UN | ~8 | kV↔V conversion at the boundary; dimension mismatch → EXPR_DIMENSION_ERROR at `typecheck`; absolute temperature converts with an offset (°C↔K), a temperature difference does not; dimensionless `k_mod` | D.4 (CP §2.6 amendment V7, S1 §4.8); `error_codes.json` | SRC; exact outcome for affine misuse = gap G-4 |
| ER | ~10 | function outside the CP §2.6 list → EXPR_UNKNOWN_FUNCTION; type mismatch → EXPR_TYPE_ERROR; unknown enum value → ERROR (TC-05 V4); malformed node → E, never an exception; F AND E = E (no masking, G5); division by zero → E (code = gap G-5) | `error_codes.json`; G-04 row 10; D.5; `evaluator_v0.py` | SRC / gap |
| UK | 3 | absent binding → U; explicit UNKNOWN → U; no default value is ever substituted | `evaluator_v0.py`; CLAUDE.md | SRC |
| TC | 12 constraints × up to 5 states | TC-01…TC-12 written as constraint definitions from the F.8 text (only TC-01, TC-03 and TC-06 already exist as ASTs in the repo). Each is evaluated with FIXTURE bindings for the states that are meaningful: PASS / FAIL / UNKNOWN / ERROR / NOT_APPLICABLE. TC-05 must show all five (S2 scope); TC-10 uses `on_unknown: ACTIVATE`; TC-12 is PREFERENCE. Limits such as k_v and k_i, headroom and t_margin are **parameters with FIXTURE values**, never sourced numbers | F.8; G-04; `tc03.json`, `tc01_subset.json`, `tc06_forall.json`; S.2 S0 test "all TC-01…TC-12 expressible" | FIXTURE |
| SB | ~10 | depth 33 / more than 2,000 nodes → EXPR_RESOURCE_LIMIT; nested quantifiers over a large FIXTURE set exceed the 1 s CPU limit → E with EXPR_RESOURCE_LIMIT; injection attempts through param/enum strings; unknown `call` | `evaluator_v0.py` limits; `ports.py` I-6 (1 s); S.4 row 18; Q.1 | SRC + DERIVED |
| DT | corpus-wide | see §6 C4 | S.4 row 14 | — |

Structural functions (`objects`, `children`, `port`, `net`, `assigned_type`, `path_crosses_barrier`) read the design model. Both candidates use one shared in-memory **structure stub** (FIXTURE, built from `packages/fixtures/topo.inverters@2.3.0.json`), passed in through bindings. Neither candidate reads design-model tables (module-ownership rule).

### 4.3 Rules taken from restatements, and gaps

S1 Rev 0.2 §4.8 and CP §2.6/§2.9 are not in the repository. Every rule above is taken from one of these in-repo restatements:

- the k3 fixture, which is labelled "SRC (S1 Rev 0.2 §4.8; Rev 3.0 D.5)";
- D.4, D.5 and D.7, which are themselves marked PROPOSED amendments;
- the AST schema descriptions;
- the error catalogue (which cites CP OD01-N1…N3);
- the I-6 docstrings.

Gaps, each to be listed in the result report and put to the owner (Q6):

| Gap | What is missing |
|---|---|
| G-1 | "Vector amendments" (DCP-001 §6) is not defined in the repo. Only two traces exist: "CP §2.6 amendment V7" (affine units, D.4) and "TC-05 V4" (unknown enum → ERROR, G-04). The full V-list cannot be reconstructed |
| G-2 | Quantifier semantics beyond the four fixture rows. The ordering and short-circuit of forall/exists/count with U/E elements are DERIVED here, not sourced |
| G-3 | Margin computation for `RELATIVE_TO_LIMIT` and `safe_sign`: no formula in the repo |
| G-4 | The required outcome when absolute temperatures are added, or a temperature is mixed with a temperature difference: D.4 says only "prevent the classic error" |
| G-5 | No catalogue error code for an arithmetic fault (division by zero, non-finite result) inside an expression |
| G-6 | How a D.4 per-context status of OUT_OF_MODEL_RANGE feeds a constraint result: D.7 has no row for it |
| G-7 | `topo.inverters@2.3.0.json` says the WP4A TC-03/TC-05 expressions "use interval-endpoint and envelope operators the S1 AST does not define". Whether the current AST (`interval`, `min_over`/`max_over`) is sufficient for all of TC-01…TC-12 is itself a result of this task (S.2 S0 risk "OD-01 spike finds the AST insufficient"). An insufficiency is reported, not fixed (out of scope) |

### 4.4 Discrepancies to record (not resolve)

| ID | Discrepancy |
|---|---|
| D-1 | S.4 MM-06.05 row 15 lists `EXPR_UNKNOWN_OPERATOR`; the catalogue and I-6 use `EXPR_UNKNOWN_FUNCTION` |
| D-2 | S.4 row 6 cites D.6 for K3. This is already erratum RC-055 and is cited, not re-recorded |
| D-3 | D.5 lists STRUCTURE_UNDETERMINED / APPLICABILITY_UNKNOWN on UNKNOWN applicability; the k3 fixture maps it to result UNKNOWN. The relation between error code and result state is to be noted |

## 5. How each candidate is built

Both candidates live in `spikes/gd01/` and implement `peep.analysis.ports.Evaluator` exactly. Both report `error_code` values from `contracts/errors/error_codes.json`, and both fill `Evaluation.trace` (CP §2.6 G7). Unit parsing and conversion use the OD-02 unit library through the parameters module's public functions (`peep.parameters.units`), never its tables. Any PEEP code that candidate B still needs (for example a shared dimension pass) is counted against B in the maintenance criterion.

**Candidate A: PEEP evaluator.**

- Copy `evaluator_v0.py` into `spikes/gd01/engine_a/` (v0 itself stays unchanged) and extend it to the full AST: `qty`, `interval`, `var`/`lambda`, arithmetic `add`/`sub`/`mul`/`div`/`neg`, `in`, `subset_of`, and the CP §2.6 `call` list.
- Add a real `typecheck`: result types, enums, and dimension vectors from units, giving EXPR_DIMENSION_ERROR. v0's `typecheck` is a stub.
- Add a per-expression CPU budget (step counter plus 1 s wall-clock check) giving EXPR_RESOURCE_LIMIT.
- Keep recursive descent, O(nodes) (S.4 row 16).

**Candidate B: CEL with PEEP extensions.**

- (i) Half-day screening of the installable Python CEL implementations (§9; owner question Q1). Check custom-function support, the error and unknown model, cost or step limits, Windows wheels and Python 3.11–3.13 support. Record the result.
- (ii) Build an AST→CEL compiler on the chosen library. Every PEEP value is a tagged CEL value (truth T/F/U/E or value, unit or dimension, error code). Every AST operator compiles to a **PEEP extension function** (`k3_and`, `k3_or`, `k3_not`, `k3_implies`, `q_add`, `q_lt`, `forall`/`exists` over lists, and so on).
- Native CEL `&&`/`||`/`!` are **not** used for K3. The check run while drafting shows that CEL returns `false` for `false && <error>`, which breaks the E-absorbs rows. A side run "B-native", with native operators on the K3 table only, documents the size of that gap.
- (iii) Units: SI normalisation at the boundary (Pint), with dimension checking in `typecheck`, either through CEL type declarations plus a PEEP dimension pass or through tagged quantities. Record which.
- (iv) Error channel: CEL evaluation errors and PEEP errors map to `Truth.E` plus a catalogue code. Nothing escapes as an exception.
- (v) Injection safety: the compiler never splices raw strings into CEL text; identifiers and enum literals are escaped or passed as variables.
- (vi) Engine limits: use the library's cost or step limits where they exist, otherwise an outer budget, and record which.

## 6. Measurement method (scripted wherever possible)

| # | Criterion | Method | Output |
|---|---|---|---|
| C1 | K3 conformance | Harness runs groups K3-*, QF, RM, RM-X, IV, UK and TC; exact match on truth, result state and margin sign | Pass count per group; list of failing cases |
| C2 | Units and dimensions | Group UN plus the unit parts of IV and TC: conversion values compared to Pint-computed expectations; mismatch must be caught at `typecheck` (not at evaluate); affine cases | Pass count; stage at which each error is caught |
| C3 | Error channel | Group ER. Plus a **totality fuzz**: N = 10,000 seeded random ASTs, valid and malformed, from a stdlib generator (no new dependency). Count of exceptions escaping `evaluate`/`typecheck` must be 0; every E must have a catalogue code; no case where E turns into FAIL or UNKNOWN | Escape count; codes missing from the catalogue; masking count |
| C4 | Determinism | Whole corpus run 3 times in each of 2 processes with different `PYTHONHASHSEED`, plus binding-dict order permuted. Results are serialised with `peep.shared.canonical` and hashed; all hashes must be equal. A and B results are also compared case by case | Hash table; cross-candidate disagreements |
| C5 | Performance | Per TC expression: compile/prepare time, and warm evaluations per second (median of 5 runs of ≥ 10,000 evaluations, single thread). Plus an evaluation over 1,000 contexts. Machine, OS and Python version recorded. Reference target: ≥ 100k evaluations/s for typical TC expressions (S.4 row 17; Rev 3.0 text, PROPOSED). Baseline for context: v0 measured about 169k/s on a 7-node AST in the drafting sandbox | Table per expression; pass/fail against the target |
| C6 | Sandboxing | Group SB. Plus an audit-hook test: `sys.addaudithook` counts `open`, `socket.*`, `subprocess.*` and `os.system` events during corpus evaluation, and the count must be 0. Over-limit cases must return E with EXPR_RESOURCE_LIMIT within 1 s plus a stated tolerance. Compiler-injection cases (B) | Event count; limit results; time to the limit |
| C7 | Maintenance | PEEP-owned lines of code per candidate (compiler, extensions and shared passes included); number of extension functions; transitive third-party dependencies with licences and versions; wheels for Linux and Windows (Part V Windows-local path) and Python 3.11/3.12/3.13 (CI uses 3.12); release history; effort to add one new function (files and lines touched, measured by actually adding one sample function to both); effect on evaluator version pinning in lockfile E (S.4 row 10) | Table; plain-language assessment |

## 7. Deliverables

| # | Item | Path |
|---|---|---|
| 1 | Corpus (committed first, reviewed before candidates) | `spikes/gd01/corpus/*.json` with `README.md` (source map) |
| 2 | Shared harness, structure stub, fuzz generator, benchmark and sandbox scripts | `spikes/gd01/harness/` |
| 3 | Candidate A | `spikes/gd01/engine_a/` |
| 4 | Candidate B (compiler plus extensions); screening note | `spikes/gd01/engine_b/`, `spikes/gd01/engine_b/SCREENING.md` |
| 5 | Spike tests: corpus × candidate, determinism, sandbox. Skipped with a stated reason when the CEL extra is not installed, so default `pytest -q` stays green | `tests/spikes/gd01/` (or as Q5 decides) |
| 6 | Machine-readable results and the results table | `spikes/gd01/results/results.json`, `tasks/GD-01/RESULTS.md` |
| 7 | ADR draft "OD-01b engine selection": context, options, evidence table, recommendation, consequences for S2. Status **PROPOSED** | `docs/adr/DR-0xx.md`; row DR-0xx PROPOSED in `register_data.py`, registers rebuilt (DR-0xx / RC-0xx: next free numbers on main when the work is done) |
| 8 | Discrepancy rows (§4.4 D-1, D-3), PROPOSED | `register_data.py` (RC-0xx; DR-0xx / RC-0xx: next free numbers on main when the work is done) |
| 9 | Result report with requirement checklist, gaps G-1…G-7 and the 5-point author self-check | `tasks/GD-01/RESULT_r1.md` |
| 10 | Optional dependency extra for the chosen CEL library only, not in `[project].dependencies` | `pyproject.toml` `[project.optional-dependencies] spike-gd01` |

## 8. Acceptance criteria

1. Every case in the corpus validates against `expression_ast.schema.json` or `constraint_definition.schema.json`, or is in a group explicitly marked invalid-input. Every case has `source` and `label`.
2. The corpus contains all 4 NOT rows, all 48 binary rows, all 4 quantifier rows and all 8 result-mapping rows of `k3_truth_table.json`. A test asserts these counts against the fixture.
3. TC-01…TC-12 are each present as a constraint definition. Any that cannot be expressed in the current AST is listed with the missing construct (G-7). TC-05 has cases for all five result states.
4. The corpus commit comes before the first candidate commit (shown by git history), and its 6a pre-review is recorded.
5. Both candidates are imported only through `peep.analysis.ports.Evaluator` by the harness. A test checks protocol conformance.
6. `results.json` holds, for each candidate, a value for each of C1…C7 produced by a script in `spikes/gd01/harness/` that can be re-run with one command named in `RESULTS.md`.
7. C3 fuzz: escape count reported (expected 0 for a conforming candidate). C4: hash equality reported. C6: audit-event count reported. Any non-zero or unequal result is reported as such, never hidden.
8. The "B-native" K3 side run is reported, listing which truth-table rows native CEL operators violate.
9. `git diff main -- src/ contracts/ migrations/` shows no change. `pytest -q` (with PostgreSQL, `PEEP_REQUIRE_DB=1`) and `ruff check src tests migrations` pass in CI.
10. `docs/adr/DR-0xx.md` exists with status PROPOSED. It cites the results table and states the recommendation and its S2 consequences. Nothing in the task is marked APPROVED.
11. No numeric value attributed to a standard or manufacturer appears anywhere; all numeric bindings are labelled FIXTURE.
12. `RESULT_r1.md` contains the requirement checklist (R-01…R-10 → file and test), gaps G-1…G-7, discrepancies D-1…D-3, and the 5-point self-check.

## 9. Owner questions to settle before work

The owner questions Q1–Q7 are listed in the section "Owner questions (plain language)" at the end of this packet. The owner answered all seven on 2026-12-06; the answers are recorded word for word in `tasks/GD-01/DECISIONS.md` and summarised in the Revision history.

## 10. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| CEL's logic model differs from PEEP K3 + E (shown while drafting) | B becomes "CEL as a host for PEEP functions", with little CEL value left | Measured and reported explicitly (B-native side run; C7 counts PEEP-owned code in B) |
| Author bias: the author wrote v0, and A extends it | Comparison tilted toward A | Corpus and pass rules fixed and reviewed before candidates; identical harness; independent 6a review; must-pass rules set by the owner (Q3) |
| Corpus incomplete because S1 §4.8 / CP §2.6 text is absent (G-1…G-6) | The engine is chosen on a partial specification | Gaps listed; owner can supply the text (Q6); a later re-run is cheap because the harness is scripted |
| AST found insufficient for some TC (G-7) | OD-01a may need a follow-up | Reported as a finding for the owner; no schema change in this task |
| CEL Python libraries are young (`cel-expr-python` 0.1.x, wheels only, no sdist; `cel-python` metadata has no licence field; licence is in the LICENSE file) | Supply and maintenance risk | Recorded under C7 |
| Performance numbers depend on the machine | Misleading comparison | Same machine, same run, machine spec recorded; relative numbers emphasised |
| Scope creeps into the S2 full evaluator | Time lost against the 4 Jan 2027 goal | Spike folder only; productionising is a separate S2 task |

## 11. Estimated effort (author time, uncertain)

| Part | Estimate |
|---|---|
| Corpus and source map | 0.5–1 day |
| Harness, structure stub, fuzz, benchmark, sandbox scripts | 1 day |
| Candidate A | 1–1.5 days |
| Candidate B (screening 0.5 day plus build) | 2–3 days |
| Results, ADR draft, register rows, result report, self-check | 0.5–1 day |
| **Total** | **about 5–7.5 days**, plus 6a review rounds |

---

## Owner questions (plain language)

**Q1. Which CEL library should candidate B use?**
- Options:
  - (a) `cel-python` 0.5.0: pure Python, Apache-2.0 (from its LICENSE file), last release 2026-01-31; depends on google-re2, lark, pendulum, jmespath, pyyaml.
  - (b) `common-expression-language` 0.10.0: native wheels including Windows, Apache-2.0, last release 2026-09-15; its CLI pulls in typer, rich, prompt-toolkit, pygments.
  - (c) `cel-expr-python` 0.1.4: native wheels including Windows, no sdist, Apache-2.0, repository github.com/cel-expr/cel-python, last release 2026-11-06.
  - (d) A half-day screening of all three on fixed criteria, then build on one.
- Recommendation: (d).
- Impact: picking one up front saves half a day but may pick a library that cannot meet the error or limit needs.

**Q2. May candidate B differ from PEEP's truth table where CEL's logic differs (for example `false AND error` = false in CEL, ERROR in PEEP)?**
- Options:
  - (a) No: B must match the fixture exactly, using PEEP functions instead of CEL operators.
  - (b) Yes: measure CEL as-is and accept a semantic change.
- Recommendation: (a). The rule "ERROR is never masked" is approved golden data (G5).
- Impact: (b) would need a new owner decision changing S1 §4.8 semantics.

**Q3. How should the winner be judged?**
- Options:
  - (a) Must-pass gates (K3 conformance 100 %, no exception escapes, deterministic hashes, zero I/O events), then compare performance, units and maintenance.
  - (b) A weighted score across all seven criteria.
- Recommendation: (a), with the S.4 target of ≥ 100k evaluations/s as a target, not a gate.
- Impact: this decides how the ADR recommendation is reached. It must be fixed before results exist.

**Q4. Should structural functions (objects, children, port, net, assigned type, barrier crossing) be part of the comparison?**
- Options:
  - (a) Yes, through a shared in-memory FIXTURE model.
  - (b) No, pure logic and quantities only.
- Recommendation: (a). Quantifiers and TC-06, TC-07, TC-09 and TC-10 depend on them.
- Impact: (a) adds about half a day.

**Q5. Where should spike code and tests live, and does CI install CEL?**
- Options:
  - (a) `spikes/gd01/`, tests in `tests/spikes/gd01/`, CEL as optional extra `spike-gd01`, with a CI step that installs it and runs the spike tests.
  - (b) The same, but spike tests skipped in CI.
  - (c) A separate branch never merged.
- Recommendation: (a).
- Impact: (a) keeps evidence re-runnable on `main` without adding a production dependency.

**Q6. Can you supply S1 Rev 0.2 §4.8 and CP §2.6/§2.9 (amendment list V1…, OD01-N1…N4)?**
- Options:
  - (a) Supply the text (upload or point to it).
  - (b) Proceed with in-repo restatements only, gaps flagged.
- Recommendation: (a) if available quickly, otherwise (b).
- Impact: with (b) the "vector amendments" part of the approved plan cannot be fully covered (G-1).

**Q7. What happens to the winning spike?**
- Options:
  - (a) It becomes the starting point of the S2 full evaluator task, moved into `src/peep/analysis` there with its own review.
  - (b) It is thrown away and S2 rebuilds.
- Recommendation: (a).
- Impact: affects how carefully the spike code is written. The estimate above assumes (a).

---

## What I could not determine

- **The source texts.** I could not read S1 Rev 0.2 §4.8, CP §2.6/§2.9 or AIB §6.2/§16. They are not in the repo. All semantics come from restatements; gaps G-1…G-7 follow from this. The meaning of "vector amendments" is my inference from two traces ("amendment V7" in D.4, "TC-05 V4" in G-04).
- **CEL package availability (confirmed from the drafting sandbox).** `pip index versions`, `pip download --no-deps` and a venv install all succeeded for `cel-python` 0.5.0, `common-expression-language` 0.10.0 and `cel-expr-python` 0.1.4 (Python 3.13, Linux x86_64). Licence and release dates come from PyPI JSON and the wheel METADATA/LICENSE files. `celpy` on PyPI is an unrelated 2022 package. `pycel` is not available.
- **Not checked for the CEL libraries:**
  - Windows install (wheel names show win_amd64 builds for the two native packages).
  - Upstream activity, maintainers and CEL-spec conformance.
  - Whether each library supports custom functions with error results, unknowns or partial evaluation, or cost limits.
  - What language each native package wraps.
  - Whether `cel-expr-python` is Google-maintained.
- **The CEL check is a smoke test, not the comparison.** It used two libraries and four expressions; the B-native run in the task should confirm it across the full table.
- **The 169k/s v0 figure** is one sandbox run on one expression, not a benchmark.
- **ADR and RC numbers.** DR-0xx / RC-0xx: next free numbers on main when the work is done.

---

## Revision history

| Rev | Date | Change |
|---|---|---|
| 0.1 | 2026-12-06 | Author draft (commit `8c77a8c`) |
| 0.2 | 2026-12-06 | Owner approved the packet by question card (answered before 15:21 IST; recorded on task/S2-entry in 77ac217, 15:21:03; on this branch in 707779b) and answered Q1–Q7 (`DECISIONS.md`): Q1 half-day screening of all three CEL libraries; Q2 B matches PEEP's K3 + E exactly and the B-native gap is reported; Q3 must-pass gates (100 % match with the K3 fixture, no exception escapes, identical results on every run, no file/network access), then compare speed, units and upkeep, 100k evaluations/s a target and not a gate; Q4 structural functions included through a shared in-memory FIXTURE model; Q5 + Q7 spike folder `spikes/gd01/` on main, spike tests run in CI with CEL as optional extra `spike-gd01` (production dependencies unchanged), the winner seeds the S2 evaluator task; Q6 the owner gave read access to the EWO repository, so the corpus is built from the original S1 Rev 0.2 §4.8 and CP Rev 1.1 §2.6/§2.9 text (gaps closed where the text allows, remaining gaps kept). New numbers given by the coordinator: DR-050 for the ADR, RC-070 onward for reconciliation rows (may need renumbering at merge). §9 reworded |
