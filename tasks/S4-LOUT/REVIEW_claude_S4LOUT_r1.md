# Review — S4-LOUT — output inductor connected into the AC path (topo.inverters 2.14.0 / inv.vsi2l/3w 1.14.0) — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-11 |
| Reviewed branch / commit | `task/S4-LOUT` head `9635bd6` (code head `6ce2904`), base `main` `2c05262`; reviewed in a `git archive` copy at `/tmp/rev-S4LOUT`, PostgreSQL socket `/tmp/pg` port 5544 (per-test databases) |
| Inputs read | The change set `git diff 2c05262..9635bd6` (20 files) and every changed file in full. The brief `tasks/S4-LOUT/TASK_BRIEF.md`, `DECISIONS.md`, `CLAUDE.md`, `tasks/README.md` §"Process from S4", `tasks/templates/REVIEW_TEMPLATE.md`, `.claude/agents/task-reviewer.md`. Files the changes touch: `src/peep/knowledge/loader.py` `_project` / `terminal_id` (publishes the new package; the N-01 / OI-155 claim); `src/peep/knowledge/shipped.py` (`read_directory`, used by the new contract test); `src/peep/components/selection.py` `screen` lines 330–345 and 634–640 (the design-finding rule the docstring describes, KB-7); `src/peep/design_model/validation.py` line 107 (the CV-02 text the tests assert); `src/peep/shared/ids.py` `_TOPOLOGY_REF` (whether a stage can be instantiated without a pinned revision); `tests/db/test_s3int_api.py`, `test_s3mag_api.py`, `test_s3plan_api.py`, `test_s2runb_api.py`, `test_s2rel_api.py`, `test_s3comp_api.py`, `test_s3env_api.py`, `test_api.py` (helpers the new tests import); `tests/db/test_knowledge.py`, `tests/db/test_s1_rework.py` (callers of `object_types[0]`, to check whether the reordered type list in 2.14.0 can break them — they use 2.3.0); `tests/db/test_ui01b_api.py` (lists `/topologies` in a Stack tenant that now also holds 2.14.0); `ui/e2e/workspace.spec.ts` line 79 (counts topo.inverters versions); `docs/architecture/src/G_methods.md` line 113 (the G-04 quotation of RC-154); `docs/architecture/registers/build_registers.py` (regenerated to check the generated files); `migrations/sql/*` only to find the column name of `wp4a.topology_revision` for a probe. The author's `RESULT_r1.md` was read only after my validation runs, probes and planted defects below were done |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1a | targeted: `nice pytest -q tests/contracts/test_s4lout_packages.py tests/contracts/test_shipped_packages.py tests/db/test_s4lout_api.py` (`PEEP_REQUIRE_DB=1`) | `24 passed in 113.09s` |
| 1b | neighbours: `nice pytest -q tests/db/test_s3int_api.py tests/db/test_s3sel_api.py tests/db/test_s3st_api.py tests/contracts tests/golden` | `510 passed in 523.47s (0:08:43)` |
| 1c | neighbours: `nice pytest -q tests/db/test_ui01b_api.py tests/db/test_knowledge.py tests/db/test_s3env_api.py tests/db/test_s2rel_api.py tests/db/test_s3mag_api.py` | `3 failed, 195 passed` — the three failures are `test_knowledge.py::test_r03…`, `::test_r04…`, `::test_r06…`, and only when `test_ui01b_api.py` runs **before** `test_knowledge.py`. Alone: `82 passed in 4.56s`. Same order on `main` `2c05262`: `3 failed, 90 passed` (same three tests). Pre-existing, order-dependent, not caused by this task (PR-S4LOUT-006). The full suite collects `test_knowledge.py` first, so it is not affected |
| 1d | full suite | not run by the reviewer (the caller allowed this); the author's run on `6ce2904`: `3169 passed, 267 skipped`. The only product-code change is a docstring (`git diff --stat 2c05262..9635bd6 -- src migrations contracts`: `src/peep/components/selection.py | 6 +++++-`), so 1a–1c cover the behaviour change (the new package file and the Stack package list) |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (script over `register_data.py`) | `RECON 116 [] / ADR 76 [] / OPEN 113 [] / ASSUMPTIONS 14 []`. `build_registers.py` re-run in a fresh copy: `recon 116 adr 76 decisions 33 issues 80`; every CSV, `T_governance.md` and `Y_appendix_A.md` byte-identical to the committed ones (xlsx not compared: binary) |
| 5 | migration chain, one head | `alembic heads` → `0025 (head)`; no migration in the change set (0026 unused, as the brief expected) |

## Known bug types (from the brief)

Each planted alone in a fresh copy (`git archive 9635bd6 | tar -x -C /tmp/rplant-<n>`), shared test run with `-x`.

| KB | Shared test | Result on the branch | Planted defect of this type (mine) | Shared test caught it? |
|---|---|---|---|---|
| KB-1 | `tests/contracts/test_s4lout_packages.py::test_older_inverter_versions_are_byte_identical` | pass | 2.13.0 file edited in place: `pos.inductor` label "three phases are identical" → "…are equal" | **KILLED** (`1 failed in 0.55s`) |
| KB-2 | `tests/db/test_s4lout_api.py::test_every_inductor_terminal_is_in_exactly_one_net` | pass | 2.14.0: `l_out.B[p]` removed from `OUT` | **KILLED** |
| KB-3 | `::test_values_on_the_switching_node_keep_their_net` | pass | 2.14.0: net `MID` renamed `SW` | **KILLED** |
| KB-4 | `::test_magnetics_results_equal_on_1_13_and_1_14` | pass | 2.14.0: slot `l_out` role `OUTPUT_INDUCTOR` → `OUTPUT_INDUCTOR_X` | **KILLED** (`422 COMPONENT_ROLE_MISMATCH … role OUTPUT_INDUCTOR_X` inside the test) |
| KB-5 | `::test_binding_the_ac_port_joins_the_output_net` | pass | (a) 2.14.0: `self.AC[p]` added to `MID` as well → refused at publication (`PACKAGE_SCHEMA_INVALID: 1 semantic problem(s)`, an ERROR in the fixture, not the KB assertion); (b) publishable variant: `MID` = `self.AC[p]`, `leg[p].MID`, `l_out.A[p]`, `OUT` = `l_out.B[p]` | (a) killed at publication; (b) **KILLED by the KB assertion**: `AssertionError: {'sys.AC[A]', 'sys/inverter[1].AC[A]', 'sys/inverter[1]/l_out.A[A]', 'sys/inverter[1]/leg[A].MID', …}` |
| KB-6 | `::test_design_on_1_13_survives_the_upgrade` | pass | 2.13.0 file: `pos.inductor` terminal B `"required": false` | **KILLED** |
| KB-7 | `::test_selection_design_findings_follow_the_topology_version` | pass | `selection.py`: `shared = set()` | **KILLED** |
| KB-8 | `::test_reference_design_on_1_14_is_feasible_without_inductor_reasons` | pass | 2.14.0: `l_out.A[p]` removed from `MID` | **KILLED** |

Every shared test catches its own bug type.

## Probes (P1…P8, `tasks/README.md`)

Scratch test file in my copy only (`tests/db/test_zz_reviewer_probes.py`), HTTP API through `api_support.Stack` and
PostgreSQL; superuser SQL only for membership counts and the tamper. Inputs differ from the author's where stated.

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P1 | Reference design (`reference`, TH_CASE declared NC) on 1.13.0 and 1.14.0: (i) `pos.inductor.n_turns` at `l_out` set `UNKNOWN` with a `missing_data_reason`, run; (ii) n_turns restored to 29, then `DELETE …/component-assignments?path=…/l_out` alone, run | both versions identical: (i) `"OUTPUT_INDUCTOR_CORE_LOSS": ["UNKNOWN_INPUT"], "OUTPUT_INDUCTOR_DESIGN": ["OK"], "OUTPUT_INDUCTOR_WINDING_LOSS": ["UNKNOWN_INPUT"]`, assessment `INCOMPLETE`, reasons `METHOD RESULT NOT OK: sys/inverter[1]::OUTPUT_INDUCTOR_CORE_LOSS (di_pp, b_ripple_pk, p_core, p_core_sine, b_pk) in … UNKNOWN_INPUT`; (ii) delete `204`, the same statuses and `INCOMPLETE`. 1.13.0 additionally carries the two `CV-02 …/l_out.A`, `…/l_out.B` reasons, 1.14.0 none. Never a default. The brief's expectation "MISSING_COMPONENT_DATA" for a missing part is not what either version reports (UNKNOWN_INPUT); unchanged behaviour, as the author also states | no (behaviour equal on both versions) |
| P3 | After a run on each version: `n_turns` 29 → **31** (author: 30), then back; then bind AC_OUT outward after the run, then a new run | n_turns: `[35, ["OUTPUT_INDUCTOR_CORE_LOSS", "OUTPUT_INDUCTOR_WINDING_LOSS"], 0, []]` on **both** versions (35 stale outputs, no stale rule: my design has no `mag.flux_limit` instance); back to 29: `(set(), set())`; bind after run: `[0, [], 0]` both; new run: 1.13.0 `INCOMPLETE` (two CV-02 at l_out), 1.14.0 `FEASIBLE, []` | no |
| P4 | 1.14.0 reference design: run, submit, freeze, lockfile, replay; superuser tamper of the pinned `wp4a.topology_revision.structure_hash` | `[[["topo.inverters", "2.14.0"]], "FEASIBLE", "REPRODUCED"]`; tamper of the row with `semver` `1.14.0`: `STRUCTURE_HASH_MISMATCH ["sys/inverter[1]: pinned structure_hash differs from the topology revision's", "sys/inverter[1]: structure_hash differs from a recomputation of the published package"]` | no |
| P5 | Tenant with the pre-task package list (no 2.14.0); reference design on **1.12.0**, run, submit, freeze; then 2.14.0 published; replay. (Product code differs from `main` only by a docstring, so branch code stands in for `main` code here; the author ran `main` code itself) | `["REPRODUCED", true, [["CV-02", "sys/inverter[1]/l_out.A"], ["CV-02", "sys/inverter[1]/l_out.B"]], "INCOMPLETE", ["STRUCTURAL FINDING: CV-02 sys/inverter[1]/l_out.A: …", "…l_out.B: …", "…leg[A]/S_hi.TH_CASE: …", …]]` | no |
| P6 | 1.14.0: `POST /not-connected` on `l_out.A[D]`, `l_out.B[a]`, `l_out.C[A]`, `l_out.A[]`; instantiate `inv.vsi2l/3w@1.14.1`; bind AC_OUT twice; 1.13.0: declare `l_out.A`, `l_out.B`; control on 1.13.0: `sys/inverter[1].AC[D]`, `…/S_hi.TH_CASE[D]` | `l_out.A[D]` → **201**, `l_out.B[a]` → **201** (both then listed by `GET /not-connected`: `["sys/inverter[1]/l_out.A[D]", "sys/inverter[1]/l_out.B[a]"]`); `l_out.C[A]` → `404 TERMINAL_NOT_FOUND`; `l_out.A[]` → `422 PATH_SYNTAX`; `@1.14.1` → `422 PATH_SYNTAX` (stage path `sys/inverter[1]X` is the cause, recorded only); bind twice → `409 BINDING_EXISTS`; 1.13.0 declarations `201` and then no CV-02 at l_out. Control: 1.13.0 `sys/inverter[1].AC[D]` → **201** too; `TH_CASE[D]` → `404` | **yes, pre-existing** (PR-S4LOUT-001): an index value outside the PHASE domain is accepted and stored; the same on 1.13.0 for the stage's AC terminal, so not caused by this task |
| P7 | Hand count from the package JSON vs stored structure (`GET /elements?kind=NET_INSTANCE`, membership SQL) on a design with the DC link bound (author: bare stage) | 1.13.0: stage nets `#MID[A..C], #N, #P` (5), `l_out` terminals in nets `[]`; 1.14.0: 8 nets (+`#OUT[A..C]`), six `l_out.{A,B}[A..C]` in nets, `MID[p]` 4 members, `OUT[p]` 2. Hand: P, N, MID[A..C], OUT[A..C] = 8; 2 terminals × 3 phases = 6. Live memberships 54 → 60 (+6), required-in-no-net CV-02 8 → 6 (−2) | no |
| P8 | Lockfile A of the frozen 1.14.0 design (P4); impact after binding AC_OUT post-run (P3); CV-03 on both versions; N-01 loader order (below); selection seam covered by the KB-7 run | lockfile A `topo.inverters 2.14.0` only; CV-03 1.13.0 `[["INFO", "30 net members have no stated domain; …"]]`, 1.14.0 `[["INFO", "36 net members have no stated domain; …"]]` (matches DR-076 item 3) | no |
| N-01 | 2.14.0 copied as 2.14.1 with the stage type listed **first**: schema/semantic checks, then `publish_package`; control: 2.13.0 copied as 2.13.9 (stage first, as in its file) | `N-01 checks: [[], []]`; publish: `["TypeError", "'NoneType' object is not subscriptable"]`; control: `published`. Sweep of the 35 files in `packages/fixtures` for a composite whose net or port member names a later same-package type: `hits: []` | defect real and correctly recorded (OI-155); option (a) is safe (see below) |

**N-01 / OI-155 assessment.** The defect is real: `loader._project` inserts all `object_type` rows first, then per type
its terminals, slots, ports and nets; `terminal_id` (line 665–666) selects the terminal row of a member's owner type and
indexes `fetchone()[0]`, which is `None` when that type comes later in the file → unhandled `TypeError`, while
`schema_errors` and `semantic_errors` return `[]`. Slots are not affected (they use `type_ids`, filled in the first pass).
Option (a) is safe: it changes no code path, the 2.14.0 order is guarded by
`test_the_stage_type_is_listed_after_the_types_its_nets_reference` and by every DB test (publication would fail), no
shipped package is in the bad order (my sweep), the older packages keep their order and publish (control), and the
only callers of `object_types[0]` (`test_knowledge.py`, `test_s1_rework.py`) use 2.3.0. Scope wording: see PR-S4LOUT-002.

**Net and terminal check against the brief (item 3, AC-2).** Independent diff of 2.14.0 against 2.13.0: top-level
differences `version`, `label`, `object_types`, `topologies` (revision only); type order
`['pos.inductor', 'pos.core_candidate', 'inv.vsi2l.stage']` (was stage first); `pos.inductor` changes only its label and
`"index": "PHASE"` on A and B (both still `required: true`); the stage changes only `nets`: `MID` = `leg[p].MID`,
`l_out.A[p]` (SWITCHING_NODE), new `OUT` = `self.AC[p]`, `l_out.B[p]` (AC_PHASE); terminals, ports (DC_IN, AC_OUT,
GATE_HI[p], GATE_LO[p]), slots (`l_out` un-indexed, role OUTPUT_INDUCTOR, ordinal 2), constraints and method bindings
unchanged. 2.12.0 / 2.13.0 sha256 equal to `git show 2c05262:…` (`ac9a3cc2…`, `98632523…`). Matches the brief.

## Planted defects (reviewer's own, at least 10)

Each alone in a fresh copy; data defects in the 2.14.0 file were run against the **DB** file only (the contract file
kills every edit of that file by exact comparison, which would hide whether the behaviour tests see it); builder
defects against the contract file without regenerating the JSON.

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| r01 | 2.14.0: `OUT` domain `AC_PHASE` → `SWITCHING_NODE` | DB file | KILLED | `test_every_inductor_terminal_is_in_exactly_one_net` |
| r02 | 2.14.0: `pos.inductor` terminal B `required: false` | DB file | SURVIVED (`8 passed`) | — no behaviour differs while B is connected; contract file: KILLED (`test_topology_1_14_0_is_1_13_0_plus_the_inductor_in_the_ac_path`, `test_the_builder_reproduces_the_committed_file`) |
| r03 | 2.14.0: `MID` member `l_out.A[p]` → `l_out.B[p]` (B in two nets) | DB file | KILLED | fixture ERROR: `PACKAGE_SCHEMA_INVALID: 1 semantic problem(s)` |
| r04 | 2.14.0: slot `l_out` gets `"index": "PHASE"` | DB file | KILLED | fixture ERROR: `PACKAGE_SCHEMA_INVALID: 2 semantic problem(s)` |
| r05 | 2.14.0: topology revision `1.14.0` → `1.13.1` | DB file | KILLED | `test_every_inductor_terminal_is_in_exactly_one_net` |
| r06 | builder: `OUT_NET` domain → `SWITCHING_NODE` | contract file | KILLED | `test_the_builder_reproduces_the_committed_file` |
| r07 | builder: the stage reorder line replaced by `pass` (N-01) | contract file | KILLED | `test_the_builder_reproduces_the_committed_file` |
| r08 | 2.14.0: `MID` domain `SWITCHING_NODE` → `AC_PHASE` | DB file | KILLED | `test_every_inductor_terminal_is_in_exactly_one_net` |
| r09 | 2.14.0: `leg[p].MID` added to `OUT` | DB file | KILLED | fixture ERROR: `PACKAGE_SCHEMA_INVALID` |
| r10 | 2.14.0: `"potential": "N"` added to `OUT` | DB file | SURVIVED (`8 passed`) | — no validation reads an expected potential on this net (pre-existing); contract file: KILLED (same two tests as r02) |
| r11 | builder: `mid["members"]` back to the 1.13.0 members | contract file | KILLED | `test_the_builder_reproduces_the_committed_file` |
| r12 | 2.14.0: `"index": "PHASE"` dropped from terminal A only | DB file | KILLED | fixture ERROR: `PACKAGE_SCHEMA_INVALID` |
| r13 | `api_support.PACKAGES` without `topo.inverters@2.14.0` | contract files: SURVIVED (they do not use the Stack); DB file | KILLED | `test_every_inductor_terminal_is_in_exactly_one_net` |

13 planted, 13 killed by the task's tests (r02 and r10 only by the contract file's exact comparison; neither has a
behavioural effect a DB test could observe, so no finding).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| Planted #12 (builder: `pos.inductor` label not updated → test added in `6ce2904`) | Copy with the label line replaced by `pass`, builder run (`wrote topo.inverters@2.14.0`), contract file: `FAILED …::test_topology_1_14_0_is_1_13_0_plus_the_inductor_in_the_ac_path`, `1 failed, 5 passed` | yes |
| Planted #4 (slot role changed → KB-4 killed by `422 COMPONENT_ROLE_MISMATCH`) | My KB-4 plant (role `OUTPUT_INDUCTOR_X`): `422 … "code":"COMPONENT_ROLE_MISMATCH" … role OUTPUT_INDUCTOR_X of sys/inve…` inside `test_magnetics_results_equal_on_1_13_and_1_14` | yes |
| P7 stored counts (memberships 50 → 56, power nets 5 → 8, terminals in no net 11 → 9) | On a design with the DC link bound: memberships 54 → 60 (+6), stage nets 5 → 8, required terminals in no net 8 → 6 (−2, the two `l_out` terminals). Absolute numbers differ because my design has the DC link stage; every delta agrees. Also re-checked the author's CV-03 claim (30 / 36 INFO): reproduces exactly | yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4LOUT-001 | MINOR | `POST /revisions/{id}/not-connected` (structure service; pre-existing, not in the change set) | A NOT_CONNECTED declaration is accepted and stored for an index value outside the terminal's index domain: `l_out.A[D]` and `l_out.B[a]` on 1.14.0 → 201 and listed by `GET /not-connected`. The new per-phase `l_out` terminals inherit this; the same happens on 1.13.0 for `sys/inverter[1].AC[D]`, so the task did not cause it. A declaration for a terminal that does not exist would be carried into the design record | P6 row (quoted) | Not a fix in this task. Record it as an open issue in the reserved range (OI-156): refuse an index value that is not in the terminal's index domain (TERMINAL_NOT_FOUND), with a test; optionally pin today's behaviour in `test_api_boundaries_on_the_connected_topology` until then | — | NEW |
| PR-S4LOUT-002 | OBSERVATION | `register_data.py` OI-155 title and description; DR-076 item 8 | The loader defect is described as a composite listed before "a same-package **leaf** type". The code path (`terminal_id` for net and port members) fails for any later same-package type a member names, composite or leaf | `loader.py` lines 665–666, 712, 728 | When the loader task is planned, word OI-155 as "a same-package type" (no change needed now) | — | NEW |
| PR-S4LOUT-003 | OBSERVATION | `register_data.py` OI-101 (title, description, status) | The title and description of an owner-APPROVED row were rewritten to state that the output inductor "is connected from topology 1.14.0", while DR-076 is PROPOSED. The status column says so ("inductor half closed for new designs by S4-LOUT (DR-076, PROPOSED)"), and the brief asked for this update, so the record is consistent | diff of `Open_issues.csv` / `register_data.py` | None; the owner confirms the rewording together with DR-076 | — | NEW |
| PR-S4LOUT-004 | OBSERVATION | RC-154; DR-076 item 4 | Size of the effect RC-154 leaves out, at the reference point (FIXTURE values: 100 kW, 415 V, 50 Hz, L = 300 µH, V_dc = 750 V, SPWM), worked out by the reviewer: I = 100 kW/(√3·415 V·0.95) = 146.4 A, X_L = 0.0942 Ω, V_L = 13.8 V; bridge phase voltage \|V + jX_L·I\| = 244.3 V against 239.6 V at PF 0.95 lagging (+2.0 %), 240.0 V at PF 1 (+0.2 %); m = √2·V_ph/(V_dc/2) goes from 0.904 to 0.921. The reference design stays feasible, but with a larger L or less V_dc headroom the missing term could hide a modulation-limit violation. G-04 lists device drops, dead time, ripple and regulation reserve, not the filter inductor; RC-154 reads G-04 as covering it, which is reasonable and is marked PROPOSED | hand calculation above | None in this task; keep RC-154 on the S4 stage-review list as the brief intends | — | NEW |
| PR-S4LOUT-005 | OBSERVATION | brief §5 P1 | The brief expects MISSING_COMPONENT_DATA when the inductor part is removed; both topology versions report UNKNOWN_INPUT (the part's data are read as inputs). The author reported this too | P1 row | None for this task; the stage planner may correct the expectation in later briefs | — | NEW |
| PR-S4LOUT-006 | OBSERVATION | `tests/db/test_knowledge.py` r03, r04, r06 (outside the change set) | These three tests fail when `test_ui01b_api.py` runs before them in one session; they pass alone and in the default collection order. Same result on `main` `2c05262` | validation run 1c | Outside this task; worth an open issue for test isolation if the lead agrees | — | NEW |

No CRITICAL or MAJOR finding.

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| AC-1 | MET | publishes through `publish_package` in every DB test; schema/semantic checks `[]`; 2.12.0 / 2.13.0 sha256 and loader hashes unchanged (KB-1 and my `git show` comparison) |
| AC-2 | MET | KB-2 test; my P7 (8 stage nets, six `l_out` terminals each in one net) |
| AC-3 | MET | KB-2 / KB-8 tests; my P4 run `FEASIBLE`; P1/P3 show no `l_out` reason on 1.14.0 |
| AC-4 | MET | KB-4 asserts every method output and rule result equal (not only magnetics); my P1 / P3 statuses and stale sets equal on both versions |
| AC-5 | MET | KB-5 and KB-3 tests; KB-5 plant (b) killed by the assertion itself |
| AC-6 | MET | KB-6 test; my P5 with a frozen 1.12.0 design; product code differs from `main` only by a docstring |
| AC-7 | MET | KB-7 test (kills `shared = set()`) |
| AC-8 | MET | author's full suite (not re-run by me; targeted and neighbour runs above green apart from the pre-existing order effect PR-S4LOUT-006); every shared test fails on its planted defect |

## Validation-claims check

The result report claims only test runs, probes and a hand count, each with quoted output. The three entries I re-ran
reproduce, and so do the CV-03 counts, the "no shipped package in the bad order" sweep and the byte-identity of the
older files. No simulation or physical validation is claimed.

## Items the reviewer could not verify

- The full suite on `9635bd6` (not run, as the caller allowed); the xlsx register file (binary, not compared).
- P5 with `main`'s own code on a persistent database (the author's method). I used branch code with the pre-task package
  list instead; the product code differs only by a docstring.

## Decisions the reviewer believes need the owner

1. **S4LOUT-N-01 — order of types in the 2.14.0 file.** The loader crashes when the stage is listed before the inductor
   (confirmed: `TypeError`, although the package checks pass). (a) Keep the stage listed last in this file and fix the
   loader later under OI-155. Recommended: no code change, guarded by a test, no shipped package affected. (b) Change
   the loader in this task. This fixes the cause now but changes the publication code for every package, outside the
   brief.
2. **DR-076, RC-154, OI-154, OI-155 and the OI-101 rewording.** Approve as built, or change. Recommended: approve. RC-154
   (inductor drop not in the modulation index) stays visible to the S4 stage review; at the reference point its effect is
   about 2 % of the bridge voltage (PR-S4LOUT-004).
3. **New open issue for PR-S4LOUT-001.** A "not connected" declaration accepts a phase letter that does not exist
   (`l_out.A[D]`). (a) Record it as OI-156 and fix it in a later structure task. Recommended: small, and the behaviour
   is older than this task. (b) Fix it in this task. That widens the task into the structure service.
