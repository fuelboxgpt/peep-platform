# Review — S4-LDR — package loader projects a package's types in any order (OI-155, DR-084) — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (task-reviewer, Opus), no part in the authoring (DR-061, DR-074), 2026-12-13 |
| Reviewed branch / commit | `task/S4-LDR` head `10fba82`, worktree `/tmp/wt-S4-LDR`; change set `d7890aa..10fba82` (d7890aa = owner card answers on `task/S4-records` 20b5768); AC-5 also checked on `28a630b..HEAD` |
| Inputs read | The change set (`git diff d7890aa..10fba82`, 13 files) and each changed file in full: `src/peep/knowledge/loader.py` (all of `publish_package`, `_id_of`, `_project`; also `Index`, `semantic_errors`, `topology_hashes`, `package_hashes`, `required_contents`, to judge whether anything else depends on type order), `tests/db/test_s4ldr_loader.py`, `tests/contracts/test_s4ldr_packages.py`, `tests/contracts/test_s4lout_packages.py` (changed docstring), `docs/adr/DR-084.md`, `register_data.py` / CSV / `T_governance.md` (word diff), `tasks/S4-entry/S4_PLAN.md` (one row), `tasks/S4-LDR/DECISIONS.md`. Files the change touches: `src/peep/knowledge/shipped.py` (caller of `publish_package`, start-up path, LOAD_ERROR branch); `src/peep/db/session.py` (`unit_of_work`, `release_unit_of_work`: the caller transaction the refusal relies on); `migrations/sql/0002_wp4a_knowledge.sql` `terminal_def` DDL (UNIQUE (object_type_id, name): can the new lookup see more than one row); `src/peep/design_model/structure.py` `_resolve_topology` and the pinned-revision query (readers of the topology rows, for KB-5); `tests/db/test_knowledge.py` r06 / N-39 / pr002 (precedents named by the brief); `tests/db/conftest.py` (session database), `tests/db/test_s3st_api.py` (tamper pattern), helpers `test_s3plan_api.design`, `test_s3int_api.reference`, `test_s4lout_api.memberships`, `api_support.Stack` (used by the new tests). Brief `tasks/S4-LDR/TASK_BRIEF.md`, `CLAUDE.md`, `tasks/README.md` (process, probe types), `tasks/templates/REVIEW_TEMPLATE.md`. `RESULT_r1.md` read only after my runs and probes below were recorded. Nothing else. |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** |

## Validation runs (quoted)

All runs: `PYTHONPATH=/tmp/wt-S4-LDR/src`, `PEEP_TEST_DSN="host=/tmp/pg port=5544 …"`, `PEEP_REQUIRE_DB=1`, from `/tmp/wt-S4-LDR` (`peep` resolves to `/tmp/wt-S4-LDR/src/peep/__init__.py`).

| # | Command | Real output |
|---|---|---|
| 0 | targeted: `nice pytest -q -n 2 tests/db/test_s4ldr_loader.py tests/contracts/test_s4ldr_packages.py tests/contracts/test_s4lout_packages.py` | `18 passed in 20.09s` (nothing skipped: 28a630b and the `S4-LDR:` commits are in this checkout) |
| 1 | full suite once: `nice pytest -q -n 2 -p no:cacheprovider` | `3181 passed, 267 skipped, 1 error in 1360.66s (0:22:40)`; the error: `ERROR tests/db/test_s2meth_api.py::test_method_catalogue_lists_the_shipped_method_with_fidelity_and_status` at **set-up**, `psycopg.errors.InternalError_: tuple concurrently updated` (a PostgreSQL catalogue race while my planted copies created their own session databases on the same cluster in parallel). Re-run alone: `tests/db/test_s2meth_api.py` → `26 passed in 73.67s`. Counted as environment, not a defect (3181 + 1 = the author's 3182) |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (every list in `register_data.py`) | `ADR 77 dups: []`, `OPEN 114 dups: []`, `RECON 116 dups: []` (and ASSUMPTIONS, INTERFACES, MODEL_VAL, MODULES, QUALITY, RISKS, RTM, VERIF: no duplicates) |
| 5 | migration chain, one head | `revision = "0025"` is the last file; every `down_revision` value appears once, one `None`; no migration in the change set |
| 6 | brief's literal AC-5 check: `git diff --name-only 28a630b..HEAD -- src packages tools/packages migrations contracts` | `src/peep/knowledge/loader.py` (only) |
| 7 | old loader under the new tests (copy of HEAD with `loader.py` from `d7890aa`): `pytest -n 2 tests/db/test_s4ldr_loader.py` | `7 failed, 3 passed`; errors: 6 × `TypeError: 'NoneType' object is not subscriptable`, 1 × `ShippedProblem(… code='LOAD_ERROR', message="TypeError: 'NoneType' object is not subscriptable")`. Passed on the old loader: KB-3, `test_publication_boundaries_in_the_other_order`, `test_hashes_of_both_orders_from_the_files_alone` |

## Known bug types (from the brief)

Each plant alone in a copy (`git archive HEAD | tar -x -C /tmp/plant-r-<n>`), run against the KB's own test alone (and, first, the whole S4-LDR file set).

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-1 | `test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | passed | the whole unchanged loader of `d7890aa` (the defect itself) | yes — `TypeError: 'NoneType' object is not subscriptable` |
| KB-2 | `::test_projected_rows_are_identical_in_both_orders` | passed | pass 2 lost its `tid = type_ids[t["key"]]` line (rows of every type land on the last type of pass 1) | yes (alone: `1 failed`) |
| KB-3 | `::test_every_shipped_package_projects_as_before` | passed | net member ordinal restarted (`enumerate(…, start=0)`) | yes (alone: `1 failed`) |
| KB-4 | `tests/contracts/test_s4ldr_packages.py::test_no_package_file_changes_and_core_change_is_the_loader_only` (+ `::test_s4ldr_commits_touch_only_the_loader_under_src`) | passed (both ran) | (a) one space inside `topo.inverters@2.14.0.json`; (b) comment on `migrations/versions/0025_s3st_approval_time.py`; (c) in a `--depth 30` clone, a commit `S4-LDR: helper in shipped` appending a line to `src/peep/knowledge/shipped.py` | (a) yes, (b) yes, (c) yes: `Extra items in the left set: 'src/peep/knowledge/shipped.py'`. Same change under subject `S4-TOPO: …` passes (by design, S4LDR-N-01) |
| KB-5 | `::test_a_frozen_design_replays_after_an_any_order_publication` | passed | topology-definition lookup ignores the key (`WHERE (key = %s OR TRUE) AND tenant_id …`) | yes (alone: `1 failed`) — but by `PortError: PACKAGE_SCHEMA_INVALID: topology dcl identity differs` during the Stack's own publication, not by the replay comparison (PR-S4LDR-003) |
| KB-6 | `::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` | passed | Q2 guard removed (`if len(rows) != 1:` → `if False:`) | yes (`1 failed`) |
| KB-7 | `::test_a_late_refusal_leaves_no_rows_in_either_order` | passed | caller's role not restored on refusal (`role(caller)` in the `except` branch → `pass`) | yes (`1 failed`) |
| KB-8 | `::test_start_up_loads_a_stage_first_package_and_the_stage_is_the_same` | passed | `shipped.py`: `elif stored is None and (pkg.get("object_types") or [{}])[0].get("kind") != "COMPOSITE":` (start-up path refuses a composite-first package; service path untouched) | yes (alone: `1 failed`) |

Every shared test catches a defect of its own type.

## Probes (P1…P8, `tasks/README.md`)

Own probe file in a separate copy (`/tmp/plant-r-probe`, deleted afterwards), session database of its own; inputs differ from the author's (a FIXTURE three-type chain package and topo.cells reversed, instead of 2.14.0 variants). Public path `publish_package` in `unit_of_work(conn, "peep_wp2", t)` / `release_unit_of_work`, `publish_shipped`, HTTP API through `Stack`.

| Probe type | What was tried | Real output | Defect? |
|---|---|---|---|
| P1 | FIXTURE chain (A slots B, B slots C) listed A-first and C-first: B with `nets: []`; A's net with one member; port member `ref` removed; C with `terminals: []`; vocabulary package (no `object_types`) | `B composite with empty nets: A-first=('PUBLISHED', {… 'net_def': 1, 'net_def_member': 2}) \| C-first=('PUBLISHED', same)`; `A net with one member only: PUBLISHED … 'net_def_member': 3` (both); `A port member removed (ref): ('PACKAGE_SCHEMA_INVALID', [('$.object_types[0].ports[0].members', "missing roles ['ref'] of GATE_DRIVE")])` / C-first `$.object_types[2]…`; `C with no terminals: ('$.object_types[2].terminals', '[] should be non-empty')` / C-first `[0]`; `P1 vocabulary (no object_types): ('PUBLISHED', {'port_type': 4, 'port_type_compatibility': 6})` | no |
| P2 | chain both orders: unknown slot `z.X`; undefined terminal on a later same-package type `b.NOPE`; index on un-indexed terminal `b.X[1]`; bad syntax `b..X`; `self.T` as port member; mutual slots A↔B; wrong-domain terminal `b.GX` in a SWITCHING_NODE net; 2.14.0 both orders with `self.NOPE` | `slot z is not defined on fx.ldr.a` at `$.object_types[0].nets[0].members[1]` / C-first `[2]`; `terminal NOPE is not defined on b`; `terminal X is not indexed`; `'b..X' does not match '^((self)\|…'`; `slot self is not defined on fx.ldr.a` (path `….ports[0].members.ref`); `('$.object_types', 'slot cycle: fx.ldr.a -> fx.ldr.b -> fx.ldr.a'), ('$.object_types', 'slot cycle: fx.ldr.b -> fx.ldr.a -> fx.ldr.b')`; `terminal GX has domain GATE_DRIVE, expected SWITCHING_NODE`; 2.14.0: `('$.object_types[2].nets[0].members[0]', 'terminal NOPE is not defined on inv.vsi2l.stage')` / stage-first `[0]`. Never a raw error | no |
| P4 | start-up from a directory holding the stage-first 2.14.0, reference design of S3-INT on `inv.vsi2l/3w@1.14.0`, run, submit, freeze, replay; then superuser sets `topology_revision.structure_hash` to 64 zeros, replay again | `P4 replay: REPRODUCED ['REPRODUCED']`; `P4 tampered topology_revision rows: 1`; `P4 replay after tamper: 409 STRUCTURE_HASH_MISMATCH … 'Recomputed structure hash differs; revision quarantined for replay'` | no |
| P5 | old code on new data built here differently from the author: the `d7890aa` loader imported as a second module and patched into `shipped.publish_package`; `publish_shipped` of all 34 packages with it; reference design on 1.14.0 run and frozen; then the branch loader: `publish_shipped` again, rows compared by natural key, replay | `P5 old loader start-up: 34 results, problems []`; `P5 new loader start-up on old data: ['ALREADY_PUBLISHED'] []`; `P5 rows unchanged: True 34`; `P5 replay with new code: REPRODUCED ['REPRODUCED'] run FEASIBLE`. No migration: the upgrade is code only | no |
| P6 | (a) Q2 refusal inside the caller's unit: role, transaction state, rows after the caller's rollback, next publication (point 5 of the lead); (b) same refusal with a caller that swallows it and commits; (c) stage-first publication after `SAVEPOINT` (N-39); (d) SYSTEM publication (`peep_release`) of vocab, cells and stage-first 2.14.0, then the shipped order of the same version | (a) `PACKAGE_SCHEMA_INVALID terminal QQ of cell.halfbridge resolved to 0 stored rows {'problems': [('$.object_types[0].nets[2].members[2]', 'terminal QQ of cell.halfbridge has no stored row')]}`; `current_user = peep_wp2 \| tx status = INTRANS`; `after caller rollback: rows equal before = True`; `next publication on the same connection: True`. (b) `a caller that swallows the refusal and commits keeps: {… 'object_type': 6, 'terminal_def': 20, … 'package_version': 3}` (PR-S4LDR-005). (c) `PACKAGE_IMMUTABLE package … is published; its projection is closed`; `rows unchanged: True`. (d) `SYSTEM stage-first: published, counts = {'object_type': 3, 'terminal_def': 6, 'slot_def': 5, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 4, 'net_def_member': 8, 'topology_definition': 1, 'topology_variant': 1, 'topology_revision': 1}`; `SYSTEM shipped order after stage-first: PACKAGE_IMMUTABLE`; `row scope: [('SYSTEM', True, 6)]` | no (b is pre-existing contract) |
| P7 | topo.cells 1.4.0 (with switching states and transitions) with its three types reversed, counted from the JSON alone, published in one tenant, the shipped order in another | `hand count: {'object_type': 3, 'terminal_def': 14, 'slot_def': 4, 'net_def_member': 19, 'switching_state_def': 4, 'state_transition': 4} \| db: {same}`; `snapshot equal to shipped order: True \| structure_hash equal: True` | no |
| P8 | stage-first tenant: validation, run, lockfile pin (with P4) | `validate on stage-first stage: findings 11 [('CV-03','INFO'), ('CV-05','INFO'), ('CV-09','INFO'), ('PORT_UNBOUND','WARNING')]`; `run assessment: FEASIBLE []`; `lockfile pin topo.inverters: [('2.14.0', '120d3a2874be')]` (= content hash of the stage-first copy, as the author reports) | no |
| P3 | not applicable (brief §5) | — | — |

## Planted defects (reviewer's own, at least 10)

Tests run: `tests/db/test_s4ldr_loader.py tests/contracts/test_s4ldr_packages.py`, `-n 2 -x` (first failure shown).

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| r01 | pass 2 over the first type only (`enumerate(types[:1])`) | S4-LDR set | KILLED | `test_a_package_publishes_in_either_type_order` |
| r02 | pass 1 skips the first type (`for t in types[1:]`) | S4-LDR set | KILLED | `test_a_package_publishes_in_either_type_order` |
| r03 | net member path `members[{o}]` (off by one) | S4-LDR set | KILLED | `test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` |
| r04 | type path fixed `tp = "$.object_types[0]"` | S4-LDR set | KILLED | `test_a_missing_terminal_is_refused_…` |
| r05 | guard `len(rows) != 1` → `> 1` | S4-LDR set | KILLED | `test_a_missing_terminal_is_refused_…` |
| r06 | owner name of a required type = `str(tid)` instead of its key | S4-LDR set | KILLED | `test_a_missing_terminal_is_refused_…` |
| r07 | port member terminal looked up on the port's own type (`terminal_id(tid, …)`) | S4-LDR set | KILLED | `test_a_package_publishes_in_either_type_order` |
| r08 | `owner_of` default `_tid` = first listed type | S4-LDR set | KILLED | `test_a_package_publishes_in_either_type_order` |
| r09 | switching states only for `ti == 0` | S4-LDR set; KB-1 alone | KILLED | `test_a_package_publishes_in_either_type_order` (topo.cells requirement fails) |
| r10 | refusal code `PACKAGE_INVALID` | S4-LDR set | KILLED | `test_a_missing_terminal_is_refused_…` |
| r11 | refusal path `"$"` instead of the member path | S4-LDR set | KILLED | `test_a_missing_terminal_is_refused_…` |
| r12 | transitions truncated to the first one | S4-LDR set | KILLED | `test_every_shipped_package_projects_as_before` |
| r13 | port member path without the role (`….members`) | S4-LDR set | KILLED | `test_a_missing_terminal_is_refused_…` |
| r14 | `type_keys = {}` (owner name of a same-package type no longer taken from the package) | S4-LDR set | SURVIVED | — equivalent mutant: the fallback query returns the same key, and a same-package type always has its rows after pass 1 (PR-S4LDR-006) |
| r15 | terminal lookup `… LIMIT 0` (never finds the row) | S4-LDR set | KILLED | `test_a_package_publishes_in_either_type_order` |

14 KILLED, 1 SURVIVED (equivalent). With the 8 KB plants above (+ KB-4 commit plant): 24 planted, 23 KILLED, 1 SURVIVED.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| p12 (KB-5): topology root = first listed type; "KB's own test fails: yes" | `type_id(pkg["object_types"][0]["key"])` against KB-5 alone: `1 failed` — `GET /revisions/…/elements: 404 … PATH_NOT_FOUND` in the reference design set-up (shipped 2.14.0 gets a wrong root) | yes (killed in set-up, not by the replay assertions; see PR-S4LDR-003) |
| p16 (KB-8): nets of the first listed type skipped (`if ti else []`) | against KB-8 alone: `1 failed` — `assert ([('DESIGN_OBJ…didate'), …] == …)` (objects differ between the stage-first and shipped tenants) | yes |
| P8 neighbour run `pytest -p no:xdist tests/db/test_ui01b_api.py tests/db/test_knowledge.py` → `3 failed, 90 passed` (r03, r04, r06) | `FAILED …test_r03_scope_comes_from_the_package_not_the_writer`, `…test_r04_a_tenant_cannot_require_another_tenants_package`, `…test_r06_failed_projection_leaves_nothing`; `3 failed, 90 passed in 55.46s` | yes (PR-S4LOUT-006, known, S4-FIX) |
| (additional) "on the unchanged loader 8 of 10 DB tests failed — KB-1, KB-2, KB-5, KB-7, P6, P7 … KB-6 … KB-8" | validation run 7: `7 failed, 3 passed`; `test_publication_boundaries_in_the_other_order` (P6) **passes** on the old loader (both its refusals, PACKAGE_IMMUTABLE and FORBIDDEN, come before the projection) | no — PR-S4LDR-001 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4LDR-001 | MINOR | `RESULT_r1.md` §Author self-check item 3 | The before-fix claim "8 of 10 DB tests failed — KB-1, KB-2, KB-5, KB-7, **P6**, P7 with TypeError" does not reproduce with the committed tests: 7 of 10 fail; the P6 boundaries test passes on the old loader. (Probably true of the draft that still published SYSTEM packages, before `9088924`.) | validation run 7: `7 failed, 3 passed`; passed: KB-3, `test_publication_boundaries_in_the_other_order`, `test_hashes_of_both_orders_from_the_files_alone` | Correct the count and the list in the response report (7 of 10; P6 boundaries passes on the old loader, as its refusals precede the projection) | — | NEW |
| PR-S4LDR-002 | OBSERVATION | `tests/contracts/test_s4ldr_packages.py::test_s4ldr_commits_touch_only_the_loader_under_src` (S4LDR-N-01) | The commit half skips on **any** git failure (`except (OSError, CalledProcessError): pytest.skip("no git history here")`), not only on a shallow checkout. A clone where `git log` cannot walk the history skips silently: in a plain local clone of the worktree `git log … HEAD` exited 128 (`Could not read 54751f1…`) and the test reported `1 skipped`. It also only sees commits whose subject starts with `S4-LDR:`; a non-loader `src/` change under another subject passes (shown with `S4-TOPO: helper in shipped`). Both are within what N-01 option (a) proposes; the guard that lasts is the byte check | plant KB-4 (c); skip reason quoted: `no git history here: Command '['git', … 'log', '--format=%H', '--grep=^S4-LDR:', 'HEAD']' returned non-zero exit status 128` | Optional: skip only when `git rev-parse --is-shallow-repository` says `true` or git is absent, fail otherwise. Owner to answer N-01 (below) | — | NEW |
| PR-S4LDR-003 | OBSERVATION | `test_s4ldr_loader.py::test_a_frozen_design_replays_after_an_any_order_publication` (KB-5) | No loader defect can make the replay comparison itself fail without first breaking the test's set-up: published rows are immutable and the later package has its own id and topology key. Both the reviewer's KB-5 plant and the author's p12 are killed in set-up (`identity differs` during `Stack` publication; `PATH_NOT_FOUND` in the reference design). The test is still a valid "nothing else moved" guard, and P5 (both author's and reviewer's) adds the old-code-database case | KB table row KB-5; author entry p12 re-run | None required; say in the response that KB-5 catches loader defects through its set-up | — | NEW |
| PR-S4LDR-004 | OBSERVATION | `test_s4ldr_loader.py` KB-6 (`assert rows_of_tenant(database, t) == before`) | The "nothing is stored" assertions of AC-7 / AC-8 cannot fail: `publish()` runs inside `unit_of_work`, which rolls back on the PortError, so rows written before the refusal would also be gone. "Before any row is written" (AC-7) holds by code (checks precede the `package_version` insert), not by this assertion. KB-7 does it the stronger way (looks inside the unit before the rollback) | code reading; P6 (a) shows `2.14.0 rows visible = 1` inside the unit at the Q2 refusal (expected: the Q2 refusal comes after pass 1) | Optional: for AC-7 assert inside the unit that no `package_version` row of the version exists, as KB-7 does | — | NEW |
| PR-S4LDR-005 | OBSERVATION | `loader.publish_package` contract (not changed by this task) | The Q2 refusal, like every other late refusal (R-06), relies on the caller rolling back: a caller that catches the PortError and commits keeps the half-projected package. Both callers in the code (`unit_of_work` users: `shipped.py`, tests) roll back. Pre-existing and documented ("inside the caller's open transaction"); recorded because the lead asked whether the Q2 path leaves the transaction clean: it does (role `peep_wp2`, transaction `INTRANS`, not failed, next publication works) | P6 (a), (b) | None for this task | — | NEW |
| PR-S4LDR-006 | OBSERVATION | `loader._project` `terminal_id`, `type_keys` | `type_keys` (owner name for a same-package type) is unreachable for its purpose: after pass 1 every same-package type has its terminal rows, so a missing row can only belong to a required package, whose key the fallback query reads. Plant r14 (`type_keys = {}`) survives as an equivalent mutant. The message "has no stored row" is also used for `len(rows) > 1`, which UNIQUE (object_type_id, name) makes impossible | plant r14; `0002_wp4a_knowledge.sql` `UNIQUE (object_type_id, name)` | None required (harmless, defensive) | — | NEW |

No CRITICAL or MAJOR finding.

## Points the lead asked to judge

1. **KB-2, KB-5, KB-7, KB-8 "cannot pass on the old code".** Sound. The brief is internally inconsistent: §4 says these
   pass on `28a630b`, but its own assertions require publishing a stage-first copy (AC-2 "the two orders", AC-6 "a later
   publication of a stage-first package", KB-7 "publish_package of a stage-first copy", AC-10 "the stage-first copy").
   On the old loader they fail with TypeError (validation run 7). Their expected values are recorded from `28a630b`
   (`RECORDED_214`, `RECORDED_SHIPPED`) and asserted for the shipped order, so they still guard what the brief means;
   each fails on its planted defect (KB table). Caveat PR-S4LDR-003 for KB-5.
2. **S4LDR-N-01 vs the brief's `git diff 28a630b..HEAD`.** The literal diff is satisfied today (validation run 6). A
   test on it would break on the first later task that changes `src/` and cannot run in a two-commit CI checkout, so
   the brief's form is not a lasting test. The built form keeps the byte check (strong, runs everywhere, killed both
   plants) and a scoped commit check (killed a non-loader `src/` change in a clone with history). Recommend option (a),
   with PR-S4LDR-002 as an optional tightening.
3. **SYSTEM publication and savepoint as probes.** Acceptable. The SYSTEM path shares `_project` unchanged (only the
   role switch differs, and it is order-independent); a SYSTEM test would leave immutable SYSTEM rows in the session
   database and break `test_r03_*` (PR-S4LOUT-006 class). The savepoint refusal (N-39) comes from the trigger on the
   first wp4a insert, before pass 1, so type order cannot matter; `test_n39_…` already covers it. My probes reproduce
   both (P6 c, d).
4. **Other code paths that depend on type order.** None found. `semantic_errors` checks each type against the full
   `Index` (all types known before any check); slot-cycle detection walks `idx.types`; `topology_hashes` and the
   structure hash sort types by key; the topology rows run after both passes; `type_id` / `port_type_id` / `domain_id`
   go through `_id_of` and their rows exist before use. Only `content_hash` (and therefore the lockfile pin) depends on
   the file order, by design. Also, per table, the insertion order of a shipped file's rows is unchanged by the split
   (each table is still filled type by type in file order), so even a reader that relied on heap order would see no
   change for packages that publish today (P5: rows equal, replay REPRODUCED).
5. **Q2 (a) refusal: transaction and role.** Clean. The refusal is a Python `PortError` raised before any failing SQL,
   so the transaction is not in error, the `except` branch restores the caller's role, the caller's rollback removes the
   pass-1 rows, and the next publication on the same connection works (P6 a). The only way to keep partial rows is a
   caller that swallows the error and commits, which is the pre-existing contract (PR-S4LDR-005).

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| AC-1 | MET | KB-1 (6 permutations + chain both ways); fails with TypeError on the old loader (validation run 7) |
| AC-2 | MET | KB-2 snapshot by natural key equals `RECORDED_214`; hashes; my P7 on topo.cells reversed: snapshot equal, structure hash equal |
| AC-3 | MET | KB-8 (elements, memberships, findings equal; l_out terminals in one net each); P8 |
| AC-4 | MET | KB-3 (34 packages, counts, digests, hashes, HASHES.json); P5 |
| AC-5 | MET | validation run 6; KB-4 byte check; commit check (N-01) |
| AC-6 | MET | KB-5; reviewer P5 (old-loader database, replay REPRODUCED with the branch code) |
| AC-7 | MET | KB-6 first half, both orders; probes P2 (PR-S4LDR-004 on the strength of the "no rows" assertion) |
| AC-8 | MET | KB-6 second half; P6 (a) with another tampered terminal (`QQ`) |
| AC-9 | MET | KB-7; P6 (a) for the Q2 refusal |
| AC-10 | MET | KB-8; P4/P8 start-up from a directory with the stage-first copy: `problems []` |
| AC-11 | MET | both S4-LOUT tests pass; only the docstring changed |
| AC-12 | MET | DR-084 PROPOSED; OI-155 status column only (word diff); S4-FIX row moved to DR-086; registers in sync (full suite); every shared test fails on its plant |

## Validation-claims check

Claims of tests and runs are backed: the targeted tests, ruff, openapi, register duplicates, migration head and the
literal AC-5 diff reproduce; three author planted / probe entries reproduce. One numeric claim does not (PR-S4LDR-001).
No physical or simulation validation is claimed. The author's full-suite count (3182 passed, 267 skipped on `f92c15f`)
was not re-derived exactly; my own full run is row 1.

## Items the reviewer could not verify

- The author's P5 run on a database migrated and filled by a `git archive 28a630b` checkout (separate scratch
  databases): not re-run that way; my P5 used the `d7890aa` loader (identical `src/` to `28a630b`) inside one process.
- GitHub CI behaviour of the commit half of KB-4 (shallow checkout): reasoned from the code, not observed.

## Decisions the reviewer believes need the owner

- **S4LDR-N-01** (already on the author's card): how the "only the loader changed" check stays true after merge.
  Options: (a) as built — byte check of package files, migrations and the S4-LOUT build script everywhere, plus a check
  of the `S4-LDR:` commits where the history is present (recommended; optionally skip only on a shallow checkout,
  PR-S4LDR-002); (b) a test on the literal `28a630b..HEAD` diff — breaks on the first later task that changes `src/`
  and cannot run in CI; (c) the byte check only — a stray `src/` change outside the loader would be seen only in review.
- DR-084 (PROPOSED → APPROVED?) and the OI-155 closure, as listed by the author.
