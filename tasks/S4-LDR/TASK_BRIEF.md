# Task brief — S4-LDR — Package loader stores a package's types in any order (OI-155, two-pass loading)

| Field | Value |
|---|---|
| Stage | S4 (task 2a of `tasks/S4-entry/S4_PLAN.md` §3: after S4-LOUT, before S4-TOPO) |
| Branch | `task/S4-LDR` from `main` at `28a630b` (merge of PR #44), or from the merge of the records PR of `task/S4-records` if that is merged first |
| Written by | stage-planner (Fable), 2026-12-13 IST, on `task/S4-records` |
| Built by / reviewed by | builder (Opus) / task-reviewer (Opus), each in its own chat or agent |
| Register ID ranges | **PROPOSED, owner question Q1:** DR-084; OI-192…193; RC-192…193; no migration (head stays 0025). `S4_PLAN.md` §4 reserved none for this task; `tasks/S4-entry/DECISIONS.md` says it "uses S4-FIX's ranges for OI-155 closure (DR-084) unless re-planned" |
| Package versions | none: no package file is added or changed |
| Brief status | **OWNER DECISIONS ANSWERED (2026-12-13 01:33 IST)**: Q1–Q3 all option (a) (`DECISIONS.md`); the builder may start |

## 1. Scope

**Why.** Open issue OI-155 (`docs/architecture/registers/register_data.py`, APPROVED by the owner 2026-12-11):

> "Package publication fails with a TypeError when a composite type is listed before a same-package type its nets or
> ports reference" … "(a) project in two passes (all types and terminals first, then slots, ports and nets) — no
> change for packages that publish today" … "(a) in a later knowledge-loader task, with a test that publishes a
> package in both orders".

Owner answer S4-TOPO Q3 (a), 2026-12-12 (`tasks/S4-TOPO/DECISIONS.md`): "separate small loader-fix task (OI-155,
two-pass loading) before S4-TOPO". The approach is decided; it is not asked again. S4-TOPO must stay "packages only"
(S_roadmap §S4: "DB changes: None structural (packages only)"; A_product NFR-010: "New topology, method, component
class, adapter or rule added as a package or plugin without core change"), so the core fix is taken here, before it.

**What the code does today** (read on `28a630b` by the planner; the builder re-checks):

- `src/peep/knowledge/loader.py` `_project` inserts every `wp4a.object_type` row of the package first (so a slot
  whose child type is listed later already works: topo.inverters 2.10.0, 2.12.0 and 2.13.0 list the stage before
  `pos.inductor` and `pos.core_candidate` and publish). Then **one loop per type** inserts that type's terminals,
  slots, ports with their members, nets with their members, switching states and transitions.
- Port and net members call `terminal_id(owner, name)` =
  `SELECT id FROM wp4a.terminal_def WHERE object_type_id=%s AND name=%s … .fetchone()[0]`. When the owner is a type
  of the same package listed later, its terminal rows do not exist yet, `fetchone()` is `None`, and publication ends
  in `TypeError`, not in a typed refusal. This is the only file-order dependence found in `_project` and
  `publish_package`: index domains, port types and their compatibility pairs, all object types, and the topology
  rows (`type_id(top["root"])`) are order-independent; terminals inside one type are already sorted by their
  `reference` / `internal_tie` dependencies.
- The package checks pass such a package. Run by the planner without a database: the 2.14.0 content with
  `object_types` reversed (stage first) gives `schema_errors == []` and `semantic_errors == []`; its
  `structure_hash` and topology hashes equal those of the shipped file, its `content_hash` differs (the file order
  is content; `_structural` sorts, `sha256_hex(pkg)` does not).
- A member that names a terminal which does not exist **is already refused** before any row is written, in either
  order: `semantic_errors` → `('$.object_types[0].nets[2].members[1]', 'terminal ZZ is not defined on l_out')`
  (planner run, stage-first copy). So the unguarded lookup can only miss a row when the stored rows of a required
  package disagree with its stored content (question Q2).
- Nothing reads these rows in insertion order. The readers found (`design_model/knowledge_view.py` `_load_parts`:
  `ORDER BY name`, `ordinal`, `d.name`, `member_role`, `name_pattern`, `ordinal`; `design_model/catalogue.py`
  `ORDER BY o.key, …`; `analysis/allocations.py` `stage_ports` into a dict; `structure.py` by id) order explicitly
  or key by id; the tables have no sequence or creation-time column that a reader uses. Row ids are random
  (`uuid.uuid4()`), so "identical rows" always means identical by natural key, never by id.
- The TypeError was **not** reproduced by the planner (no PostgreSQL in the planning environment). The builder's
  first shared test (KB-1) is the reproduction: it must fail with `TypeError` on `28a630b`.
- Today's workaround: `tools/packages/build_s4lout_packages.py` lists the stage last in topo.inverters 2.14.0;
  guard `tests/contracts/test_s4lout_packages.py::test_the_stage_type_is_listed_after_the_types_its_nets_reference`
  (S4LOUT-N-01, `tasks/S4-LOUT/DECISIONS.md`).

**Built** (to the recommended answers of §3; changes if an answer differs):

1. `_project` works in two passes over `object_types`: pass 1 inserts the terminals of every type (types are already
   inserted before it); pass 2 inserts each type's slots, ports and port members, nets and net members, switching
   states and transitions. Members on a type of a required package resolve as today. No other behaviour changes:
   same checks, same hashes, same roles (`peep_wp4a` for the projection, caller's role restored), same single
   transaction ("Validate, hash and publish `pkg` inside the caller's open transaction", loader docstring; C
   MOD-04: "published content never edited").
2. If Q2 (a): the terminal lookup never ends in an untyped error. A member whose terminal has no stored row gives
   `PACKAGE_SCHEMA_INVALID` (contracts/errors: "Package fails owner-module schema validation", 422) with the JSON
   path of the member in `details['problems']`, as `_id_of` already does for types, port types and domains.
3. Tests: the shared tests of §4, written first. Test packages are FIXTURE copies built inside the tests from the
   shipped content (reordered `object_types`), published under a second tenant or a test-only package id; **no file
   is added to `packages/fixtures`**.
4. The S4-LOUT file-order guard test (Q3): kept, with its docstring corrected to say why the published file has that
   order (the sentence "a stage first fails publication" stops being true).
5. Records: DR-084 (PROPOSED until the owner approves) "OI-155 closed by two-pass projection"; OI-155 status column
   only (title and description of the APPROVED row are not rewritten — PR-S4LOUT-003); registers build; no change to
   DR-076.

**Not built:** see §6.

## 2. Acceptance criteria

| AC | Criterion (testable) | Source |
|---|---|---|
| AC-1 | A package whose composite type is listed **before** same-package types its nets and ports reference (FIXTURE: content of topo.inverters 2.14.0 with the stage first) publishes through `publish_package` (role `peep_wp2`, `unit_of_work`) without error; the same content with the stage last publishes as today. The test fails with `TypeError` on `28a630b` | OI-155 (a); S4-TOPO Q3 (a) |
| AC-2 | The two orders give identical projected rows in every `wp4a` table of the package (`object_type`, `terminal_def` incl. reference and tie names, `slot_def`, `port_def`, `port_def_terminal`, `net_def`, `net_def_member` incl. ordinal, `switching_state_def`, `state_transition`, `topology_revision`), compared by natural keys (type key, names, roles, index expressions), not by ids; `structure_hash` and the topology hashes are equal; `content_hash` differs only because the file order differs | OI-155 "publishes a package in both orders"; loader `_structural` (PR-CL-11b-010) |
| AC-3 | A stage instantiated from the stage-first copy has the same objects, terminals, nets and memberships as one instantiated from the shipped 2.14.0 (through the HTTP API: instantiate → structure / validation); findings are identical | WP4A net rules as built in S4-LOUT AC-2 |
| AC-4 | Every package in `packages/fixtures` publishes on a fresh database through `publish_shipped` with no problem, and its projected rows are unchanged: the per-table row counts per package and `HASHES.json` equal the values recorded from `28a630b` before the change; `test_r11_fixture_projection_counts` / `_fidelity` and `test_r08_*` pass unmodified | OI-155 "no change for packages that publish today" |
| AC-5 | No file under `packages/`, `tools/packages/`, `contracts/` or `migrations/` changes (`git diff --name-only 28a630b..HEAD`); under `src/` only `src/peep/knowledge/loader.py`; migration head stays 0025; sha256 of every `packages/fixtures/*.json` equals its value on `28a630b` | MOD-04 "published content never edited"; S_roadmap §S4 "DB changes: None structural" |
| AC-6 | A design created, run and frozen on a database built with `28a630b`, then used with the branch code, reads, validates and replays unchanged (REPRODUCED, same findings); a later publication of a stage-first package does not change it | P5; S4-LOUT AC-6 |
| AC-7 | A member that names a terminal not defined on its type is refused with `PACKAGE_SCHEMA_INVALID` and the JSON path of the member, in **both** type orders, before any row is written (this holds today; the test fixes it for both orders) | `semantic_errors` `term_of`; R-07 |
| AC-8 | (only if Q2 a) When the terminal row itself is missing although the checks passed (stored content of a required package tampered by a superuser, as the replay tests tamper), publication is refused with `PACKAGE_SCHEMA_INVALID` and a path; never `TypeError`; nothing of the package is stored | Q2; `_id_of` precedent (PR-CL-11b-006) |
| AC-9 | A refusal raised after pass 1 (in pass 2 or in the topology rows) leaves no row of the package in `wp2.package_version` or any `wp4a` table, and the caller's role is restored | R-06 (`test_r06_failed_projection_leaves_nothing`); PR-CL-11b-016; N-39 |
| AC-10 | Start-up loading (`publish_shipped` on a temporary directory holding the stage-first copy and its requirements) reports PUBLISHED for it, no `LOAD_ERROR` | `knowledge/shipped.py`; PKG-01 |
| AC-11 | (Q3 a) `test_the_stage_type_is_listed_after_the_types_its_nets_reference` and `test_the_builder_reproduces_the_committed_file` still pass; the builder script and the 2.14.0 file are untouched; only the guard's docstring changes | S4LOUT-N-01; DR-076 item 8 |
| AC-12 | Records: DR and register rows within the Q1 ranges; OI-155 status "closure PROPOSED (S4-LDR)" until the owner approves; `test_registers_in_sync` green; full suite green once; every shared test of §4 fails on its planted defect | `tasks/README.md` §"Process from S4"; CLAUDE.md |

## 3. Owner decisions — asked as one question card BEFORE the task is built

Not asked again (decided): two-pass loading, and a test in both orders (OI-155 option (a), owner 2026-12-11;
S4-TOPO Q3 (a), owner 2026-12-12).

| Q | Question in plain words | Options (recommended first) | Impact of each | Owner answer (date) |
|---|---|---|---|---|
| Q1 | The stage plan reserved no record numbers for this small loader task; the entry notes say it borrows from the later "carry-over fixes" task. Which numbers should it use? | (a) take the first numbers of the carry-over task's block: decision record DR-084, open issues OI-192…193, reconciliation rows RC-192…193, no migration; the carry-over task then gets DR-086 and keeps OI-194…196, RC-194…196 and migration 0029; (b) a fresh block after the last one planned: DR-086, OI-202…203, RC-202…203; the carry-over task keeps everything it has; (c) no decision record of its own: the closure is written only on the existing open-issue row and in the task files | (a) follows the note already recorded; numbers stay in build order; the stage plan table gets one corrected row when the carry-over brief is written. (b) nothing already planned moves, but the numbers are out of build order (this early task would carry the highest numbers of the stage). (c) fewest records, but the change to the publication code of every package would have no decision record of its own to approve || **(a)** — owner, 2026-12-13 |
| Q2 | A package that names a connection point which does not exist is already refused by the package checks with the exact place in the file. Behind those checks the loader has one lookup with no safety net: if the stored data of an already published package were damaged, publishing a package that builds on it would end in a raw program error. Should this task also turn that into the normal "package invalid" refusal? | (a) yes: the normal refusal with the place in the file, and a test that damages stored data on purpose; (b) no: fix the ordering only, leave that lookup as it is | (a) about ten more lines in the same function and one more test; a raw program error can no longer come out of this lookup; start-up reports the package as refused instead of "load error". (b) smallest possible change; the raw error stays possible, but only after damaged stored data, which the database already blocks for normal users || **(a)** — owner, 2026-12-13 |
| Q3 | The published inverter file from the last task lists the stage last, and a test guards that order. After this fix the order no longer matters for new packages. What should happen to that test? | (a) keep it, with its explanation corrected, and add the new any-order test beside it; (b) retire it | (a) the published file cannot change anyway (published versions are never edited), so the test keeps documenting why that file looks the way it does and still catches an accidental re-ordering by the file's build script; one sentence of test text changes. (b) one test fewer; the build script's re-ordering line stays guarded only by the "script reproduces the file" test || **(a)** — owner, 2026-12-13 |

## 4. Known bug types — one shared test each

Written by the builder **before** the code. New DB tests: `tests/db/test_s4ldr_loader.py`; public path =
`peep.knowledge.loader.publish_package` inside `unit_of_work(conn, "peep_wp2", tenant)` (the publication service;
there is no HTTP publish route), start-up loading `publish_shipped`, or the HTTP API through
`tests/db/api_support.Stack` where stated. KB-1 and KB-6 must **fail** first; KB-2…KB-5, KB-7 and KB-8 are
"nothing else moved" guards: they pass on `28a630b` (their expected values are recorded from it) and must fail on
their planted defect. The S4-LOUT precedents are named in the third column.

| KB | Bug type (plain words) | Where it was seen before | Shared test (file::name) | Public path | What it asserts |
|---|---|---|---|---|---|
| KB-1 | Publication depends on the order of the types in the file (crash when a composite comes before a type its nets or ports use) | OI-155; S4LOUT-N-01; S4-LOUT review plant r07 (the builder's re-order line removed); S4-TOPO brief KB-6 | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | `publish_package`, two tenants (one per order), requirements published first | both orders publish; stage-first and every other permutation of the three types of the 2.14.0 content; plus a FIXTURE three-deep chain (A uses B's terminals, B uses C's) listed A, B, C. Fails with TypeError on `28a630b` |
| KB-2 | After splitting the loop, rows land on the wrong type or are lost or doubled (a loop variable read after its loop; one type's ports, nets, states or transitions skipped) | the per-type closure `owner_of(…, _tid=tid, _child=slot_child)` in `_project` exists because of this class; PR-CL-11b projection fidelity (R-11) | `::test_projected_rows_are_identical_in_both_orders` | `publish_package` twice, then `SELECT` as `peep_wp4a` | AC-2: for every table, the set of natural-key tuples (incl. owner type key, slot name, terminal name, member role, index expressions, ordinals, reference / tie terminal names) is equal for both orders and equal to the set recorded from `28a630b` for the shipped order; hashes as AC-2 |
| KB-3 | A shipped package's stored rows or hashes change although its file did not (the "no change for packages that publish today" promise broken) | S4-LOUT KB-1 (byte identity, DR-065, DR-068 item 11); `test_r11_fixture_projection_counts` | `::test_every_shipped_package_projects_as_before` | `publish_shipped` on a fresh tenant (`Stack(…, publish=False)`) | no problem reported; per package and table the row count equals the table recorded from `28a630b`; `content_hash` / `structure_hash` of every package equal `package_hashes` of its file and `HASHES.json` where listed |
| KB-4 | A package file, the 2.14.0 build script or a migration is touched to "help" the fix | S4-LOUT KB-1; S4-LOUT review plants r06, r07, r11 (killed by `test_the_builder_reproduces_the_committed_file`) | `tests/contracts/test_s4ldr_packages.py::test_no_package_file_changes_and_core_change_is_the_loader_only` | files + `git diff --name-only 28a630b..HEAD` | AC-5: sha256 of each `packages/fixtures/*.json` (recorded in the test from `28a630b`); changed paths under `src/` ⊆ {`src/peep/knowledge/loader.py`}; none under `packages/`, `tools/packages/`, `migrations/`, `contracts/`. With Q3 (a) the S4-LOUT guard and reproduce tests are run with it |
| KB-5 | Old designs behave differently after the change (findings, verdict, replay) | S4-LOUT KB-6 (`test_design_on_1_13_survives_the_upgrade`); S4-QC P5; DR-062 item 2 | `tests/db/test_s4ldr_loader.py::test_a_frozen_design_replays_after_an_any_order_publication` | HTTP API: create, run and freeze on inv.vsi2l/3w 1.14.0; publish a stage-first FIXTURE package in the same tenant (test-only package id and topology key); `POST /revisions/{id}:replay` | replay REPRODUCED, every run REPRODUCED, validation findings identical before and after |
| KB-6 | A raw program error (TypeError, KeyError) leaves the loader instead of the typed refusal with a path | OI-155 (TypeError although the checks passed); `shipped.py` `LOAD_ERROR` branch; PR-CL-11b-006 (`_id_of`) | `::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` | `publish_package`; for the Q2 (a) half the stored content of a required package is tampered by a superuser (`SET session_replication_role = replica`, as `test_s3st_api.py` does) | AC-7 in both orders: `PACKAGE_SCHEMA_INVALID`, problem path `$.object_types[i].nets[j].members[k]` (and one port member case), message names the terminal; if Q2 (a) also AC-8: the tampered case gives `PACKAGE_SCHEMA_INVALID` with a path, not TypeError. If Q2 (b) the tampered half is left out and the remaining risk is written into the result report |
| KB-7 | A refusal late in the projection leaves part of the package behind, or the role is not restored | R-06 `test_r06_failed_projection_leaves_nothing`; N-39 savepoint test; PR-CL-11b-016 | `::test_a_late_refusal_leaves_no_rows_in_either_order` | `publish_package` of a stage-first copy whose topology identity differs from the published definition (refused after both passes) | `PACKAGE_SCHEMA_INVALID`; zero rows of that version in `wp2.package_version` and in every `wp4a` table for the tenant; `current_user` is `peep_wp2` again; the next publication in the same connection works |
| KB-8 | The fix works in the service but not on the start-up path, or changes what a stage built from the package looks like | PKG-01 start-up loading (`test_shipped.py`); S4-LOUT KB-2 (terminal in exactly one net) | `::test_start_up_loads_a_stage_first_package_and_the_stage_is_the_same` | `publish_shipped` on a temporary directory, then HTTP API instantiate → validation / structure | AC-10 (PUBLISHED, no `LOAD_ERROR`) and AC-3 (same objects, terminals, nets, memberships and findings as the shipped 2.14.0 stage; each `l_out` terminal in exactly one net) |

## 5. Probe types that apply

Each through the public path, real output quoted (`tasks/README.md`).

- **P1** missing input: a port or net member removed, a type with no terminals, no ports, no nets, a package with no
  `object_types` (vocabulary), a composite with an empty `nets` list — each in both orders; expect publication or the
  stated schema refusal, never a raw error.
- **P2** invalid: member reference with bad syntax, unknown slot, unknown terminal, terminal of a type in a required
  package, index given on an un-indexed terminal, `self.` member, a type that uses its own terminals through a slot
  cycle (`test_r07_slot_cycle_detected` must still refuse), two types that reference each other's terminals (mutual
  slots) — expect `PACKAGE_SCHEMA_INVALID` with a path where the checks state it, otherwise successful publication.
- **P4** freeze and replay: a design on a stage instantiated from the stage-first package; freeze, replay
  (REPRODUCED), then tamper the stored structure hash (superuser): integrity failure as today.
- **P5** old data and upgrade: database and designs built with `28a630b` (all shipped packages, a frozen 1.13.0 and
  a frozen 1.14.0 design), then the branch code: no re-projection happens, rows byte-equal, replay REPRODUCED. There
  is no migration; the "upgrade" is code only — say so in the result.
- **P6** boundaries: wrong role (`FORBIDDEN`), republishing the same version in the other order
  (`PACKAGE_IMMUTABLE`, not a second set of rows), publication inside a savepoint (N-39), another tenant does not
  see the rows, SYSTEM publication (`peep_release`) of a stage-first package.
- **P7** hand re-derivation: count from the JSON of the stage-first copy alone the rows each table must hold
  (types, terminals, slots, ports, port members, nets, net members, states, transitions) and compare with the
  database (the S4-LOUT hand count of 2.14.0 is the pattern).
- **P8** cross-feature seam: start-up loading (KB-8), stage instantiation and validation (AC-3), the lockfile pin and
  replay of a design on the stage-first package, `list_root_types` unchanged for the shipped packages. The
  neighbour run of the S4-LOUT review (`test_ui01b_api.py` before `test_knowledge.py`: three known order-dependent
  failures, PR-S4LOUT-006) is reported as found, not fixed here.
- **P3** not applicable: a published package is immutable and publishing never recomputes or stales a result; the
  only "change after the fact" is a later publication, covered by KB-5.

Planted-bug check: at least one plant per KB row and five more in the changed loader lines (for example: pass 2
started inside pass 1's loop; terminal lookup limited to the current type; ports of the last type only; member
ordinal restarted; states inserted in pass 1 for the first type only).

## 6. Out of scope / deferred in writing

- **No package or data change**: no new or changed file in `packages/`, no change to
  `tools/packages/build_s4lout_packages.py`, no new shipped version, shipped-package count unchanged (34).
- **No migration** is expected (head stays 0025; 0029 stays with the carry-over task). If the builder finds that a
  database change is needed, the task stops and the owner is asked.
- **No `src/` change beyond `src/peep/knowledge/loader.py`** and, inside it, beyond `_project` (and the lookup of
  Q2). `semantic_errors`, `schema_errors`, the hash functions, `shipped.py` and the PARAMETER / METHOD projections
  (`parameters/definitions.py`, `analysis/methods/catalogue.py`) are not changed.
- No new refusal of any file order (OI-155 options (b) and (c) were not chosen).
- The NPC packages and S4-TOPO's own any-order test (`test_cells_publish_in_any_type_order`, S4-TOPO KB-6) — S4-TOPO.
- OI-156, OI-152, OI-153, PR-S4LOUT-006 (test-order dependence in `test_knowledge.py`), SG-7 — the carry-over task.
- The general 3-wire / 2-wire port binding rule (S4-TOPO Q8) and anything in `design_model/`.
- An HTTP route for package publication (none exists; I-1 `publish_package` stays a service call).
- Re-projecting or re-ordering rows of packages that are already published (never: published content is immutable).
