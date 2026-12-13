# Result report — S4-LDR — round 1

Fields follow the EWO author-report contract (EWO design §8.2).

| Field | Value |
|---|---|
| Task ID | S4-LDR — package loader stores a package's types in any order (OI-155, two-pass loading) |
| Round | 1 |
| Branch / head commit | `task/S4-LDR` (stacked on `task/S4-records`, PR #45); code head `f92c15f` (full suite run on it); this report is committed on top of it |
| status | COMPLETED |
| CI result on head commit | local full suite on `f92c15f`: 3182 passed, 267 skipped, 0 failed (quoted under "Final runs"); GitHub CI runs on push |

## summary

`knowledge.loader._project` now projects a package in two passes (OI-155 option (a), owner 2026-12-11; S4-TOPO Q3 (a)):
after the object types, pass 1 stores the terminals of every type (inside a type, referenced terminals first, as
before); pass 2 stores, per type, its slots, ports and port members, nets and net members, switching states and
transitions. A package whose composite is listed before a same-package type its nets or ports use now publishes;
before the change it ended in `TypeError: 'NoneType' object is not subscriptable` (KB-1 reproduced it on the
unchanged loader, and start-up loading reported it as `LOAD_ERROR`).

Owner answers Q1–Q3 (a) of 2026-12-13 applied: Q1 — DR-084 (PROPOSED), no OI/RC row needed from OI-192…193 /
RC-192…193, no migration; S4-FIX moved to DR-086, OI-194…196, RC-194…196, migration 0029 (`S4_PLAN.md` §4 row
corrected). Q2 — the terminal lookup is guarded: a member whose terminal has no stored row (stored content of a required
package tampered) gives `PACKAGE_SCHEMA_INVALID` with the member's JSON path and a message naming terminal and type,
never a raw error. Q3 — the S4-LOUT order guard test stays; only its docstring changed.

Nothing else moved: every shipped package projects the same rows (natural keys, row counts) and hashes as recorded from
`28a630b`; the two type orders of 2.14.0 give identical rows, structure hash and topology hashes (content hash differs
only because the file order is content); frozen designs replay REPRODUCED. The only `src/` change is
`src/peep/knowledge/loader.py`.

## files_changed_claimed

Changes of this task (`git diff --name-only d7890aa..HEAD`; the other paths in `28a630b..HEAD` — `tasks/HANDOFF.md`,
`tasks/OPS-CI-FAST/`, `tasks/S4-NP/`, `tasks/S4-entry/DECISIONS.md`, `T2_N1_PROPOSAL.md`, `tools/dashboard/status.py`,
`tasks/S4-LDR/TASK_BRIEF.md`, `DECISIONS.md` — come from the stacked records branch `task/S4-records`, PR #45):

| Path | Change |
|---|---|
| `src/peep/knowledge/loader.py` | `_project`: two passes; `terminal_id(tid, name, path)` refuses a missing row with `PACKAGE_SCHEMA_INVALID` and the member path |
| `tests/db/test_s4ldr_loader.py` | NEW: shared tests KB-1, KB-2, KB-3, KB-5…KB-8; P6 boundaries; P7 hand count; hash check from files |
| `tests/contracts/test_s4ldr_packages.py` | NEW: KB-4 (package files, migrations, S4-LOUT builder byte-identical; S4-LDR commits touch only the loader under `src/`) |
| `tests/contracts/test_s4lout_packages.py` | docstring of `test_the_stage_type_is_listed_after_the_types_its_nets_reference` corrected (Q3 a) |
| `docs/adr/DR-084.md` | NEW (PROPOSED) |
| `docs/architecture/registers/register_data.py` (+ generated `T_governance.md`, CSV, xlsx) | DR-084 row; OI-155 status column only |
| `tasks/S4-entry/S4_PLAN.md` | §4 S4-FIX row: DR-086, OI-194…196, RC-194…196, 0029 |
| `tasks/S4-LDR/DECISIONS.md` | proposal S4LDR-N-01 |
| `tasks/S4-LDR/RESULT_r1.md` | this report |

No package file, no build script, no contract, no migration (head 0025).

## acceptance_criteria

| AC | Met? | Evidence |
|---|---|---|
| AC-1 | Yes | `test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` (all 6 permutations of the three 2.14.0 types, one tenant each, requirements first; FIXTURE chain A→B→C in both directions); failed with TypeError on the unchanged loader |
| AC-2 | Yes | `::test_projected_rows_are_identical_in_both_orders` (15 wp4a tables by natural key; equal to the digest recorded from `28a630b`; structure / topology hashes equal; content hash = `sha256_hex` of the file order); `::test_hashes_of_both_orders_from_the_files_alone` |
| AC-3 | Yes | `::test_start_up_loads_a_stage_first_package_and_the_stage_is_the_same` (elements, memberships, validation findings equal to the shipped 2.14.0 tenant; each `l_out` terminal in one net); P8 below (run assessment equal) |
| AC-4 | Yes | `::test_every_shipped_package_projects_as_before` (`publish_shipped`, 34 packages; per package counts, natural-key digest, content / structure hash equal to `RECORDED_SHIPPED` from `28a630b`; `HASHES.json` where listed); `test_knowledge.py` r08 / r11 unmodified and green in the full suite |
| AC-5 | Yes | `tests/contracts/test_s4ldr_packages.py` (both tests); `git diff --name-only 28a630b..HEAD -- src packages tools/packages migrations contracts` = `src/peep/knowledge/loader.py` only (quoted below); head 0025 |
| AC-6 | Yes | `::test_a_frozen_design_replays_after_an_any_order_publication`; P5 (database and frozen designs built with `28a630b` code) |
| AC-7 | Yes | `::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` first half (net and port member, both orders, nothing stored) |
| AC-8 | Yes | same test, second half (stored `topo.cells@1.4.0` content tampered as superuser; net and port member; both orders; one problem with the member path; nothing stored); failed with TypeError on the unchanged loader |
| AC-9 | Yes | `::test_a_late_refusal_leaves_no_rows_in_either_order` (topology identity clash refused after both passes; zero rows; `current_user` back to `peep_wp2` before the caller's rollback; next publication works) |
| AC-10 | Yes | KB-8 test (`publish_shipped` on a directory with the stage-first 2.14.0: no problem, PUBLISHED) |
| AC-11 | Yes | the two S4-LOUT tests pass; builder and 2.14.0 file byte-identical (KB-4) |
| AC-12 | Yes | records below; `test_registers_in_sync` green; full suite green; planted-bug table |

## finding_responses

None (round 1).

## Pre-hand-over checks (mandatory before the task goes to the reviewer; DR-074)

### Author self-check (`tasks/README.md` items 1–5)

1. **Every requirement checked against its source.** OI-155 (register row, APPROVED 2026-12-11): "(a) project in two
   passes (all types and terminals first, then slots, ports and nets) — no change for packages that publish today" →
   `_project` pass 1 / pass 2 (types are inserted before pass 1, as before); "(a) … with a test that publishes a package
   in both orders" → KB-1 (all six permutations) and KB-2. S4-TOPO Q3 (a): "separate small loader-fix task (OI-155,
   two-pass loading) before S4-TOPO" → this task. Loader docstring "Validate, hash and publish `pkg` inside the
   caller's open transaction" → unchanged; KB-7 shows nothing stays after the caller's rollback. C MOD-04 "published
   content never edited" → KB-3, KB-4, P5. S_roadmap §S4 "DB changes: None structural" → no migration, head 0025.
   AC-1…AC-12 checked one by one in the table above. No requirement was found that cannot be met.
2. **Every claim checked against code and tests.** Each AC row names the test that proves it; each number in this
   report is quoted from a run below (before-fix run, probes, planted-bug runs, final runs).
3. **Real public path.** Every DB test publishes through `peep.knowledge.loader.publish_package` inside
   `unit_of_work(conn, "peep_wp2", tenant)`, through start-up loading `publish_shipped`, or acts through the HTTP API
   (`api_support.Stack`: instantiate, validate, run, submit, freeze, replay, lockfile). Rows are read back from the
   database (superuser read, natural keys only). The fix is proved by tests that failed without it: on the unchanged
   loader (`d7890aa`, `src/` = `28a630b`) 7 of 10 DB tests failed (corrected in round 1,
   PR-S4LDR-001; the first count of 8 came from a draft whose P6 test still published SYSTEM packages) — KB-1, KB-2,
   KB-5, KB-7, P7 with `TypeError: 'NoneType' object is not subscriptable` (`src/peep/knowledge/loader.py:666`), KB-6
   in its tamper half with the same TypeError (its AC-7 half passed), KB-8 as
   `ShippedProblem(file='topo.inverters@2.14.0.json', …, code='LOAD_ERROR', message="TypeError: 'NoneType' object is
   not subscriptable")`; KB-3, the P6 boundaries test (both its refusals, PACKAGE_IMMUTABLE and FORBIDDEN, come before
   the projection), the file-hash test and KB-4 passed (guards whose values were recorded from that code).
4. **Owner decisions word for word.** Q1 (a): "S4-LDR uses DR-084, OI-192…193, RC-192…193, no migration; S4-FIX gets
   DR-086 and keeps OI-194…196, RC-194…196, migration 0029" → DR-084 used; no OI/RC row was needed (none created);
   `S4_PLAN.md` §4 S4-FIX row now reads DR-086 / OI-194…196 / RC-194…196 / 0029. Q2 (a): "a member terminal with no
   stored row is refused with PACKAGE_SCHEMA_INVALID and a JSON path, never a TypeError; one test with tampered stored
   content" → `terminal_id(tid, name, path)`; KB-6 second half. Q3 (a): "the S4-LOUT file-order guard test stays,
   docstring corrected; the any-order test is added beside it" → only the docstring changed; KB-1. OI-155: status
   column only ("…; closure PROPOSED (S4-LDR, DR-084: two-pass projection, built 2026-12-13)"); title and description
   untouched. DR-076 unchanged.
5. **Defect class swept.** Class: a projection step that looks up a row written by an earlier step of the same package
   and fails raw (unguarded `.fetchone()[0]`) or depends on file order. Sweep: `src/peep/knowledge/loader.py` — the
   only other `.fetchone()[0]` is `SELECT current_user` (always one row); `type_id` / `domain_id` / `port_type_id` go
   through `_id_of` (typed refusal, PR-CL-11b-006) and all their rows are inserted before any use; topology rows use
   `type_id(top["root"])` after both passes. `parameters/definitions.py::project` and
   `analysis/methods/catalogue.py::project` insert independent rows with no lookup of rows of the same package (the
   methods clash check is `fetchone()` tested for `None`). `knowledge/shipped.py` reads rows only. No other instance.

### Owner decisions

Q1–Q3 (a), 2026-12-13 (`DECISIONS.md`), applied as above. New proposal for the end-of-task card: **S4LDR-N-01**
(`DECISIONS.md`): the KB-4 commit check reads the `S4-LDR:` commits and is skipped where the history is missing (CI
checks out two commits); the byte check of package files, migrations and the S4-LOUT builder runs everywhere.

### Known bug types — shared tests (written before the code)

| KB | Shared test | On unchanged loader | On the branch |
|---|---|---|---|
| KB-1 | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | FAILED (TypeError) | passed |
| KB-2 | `::test_projected_rows_are_identical_in_both_orders` | FAILED (TypeError, stage-first) | passed |
| KB-3 | `::test_every_shipped_package_projects_as_before` | passed (values recorded there) | passed |
| KB-4 | `tests/contracts/test_s4ldr_packages.py::test_no_package_file_changes_and_core_change_is_the_loader_only` (+ `::test_s4ldr_commits_touch_only_the_loader_under_src`) | passed | passed |
| KB-5 | `::test_a_frozen_design_replays_after_an_any_order_publication` | FAILED (TypeError when the stage-first copy is published) | passed |
| KB-6 | `::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` | FAILED (tamper half: TypeError) | passed |
| KB-7 | `::test_a_late_refusal_leaves_no_rows_in_either_order` | FAILED (stage-first half: TypeError) | passed |
| KB-8 | `::test_start_up_loads_a_stage_first_package_and_the_stage_is_the_same` | FAILED (`LOAD_ERROR` TypeError) | passed |

The brief expected KB-2, KB-5, KB-7 and KB-8 to pass on `28a630b`; they cannot, because each publishes a stage-first
copy (the brief's own AC-2, AC-6, AC-9, AC-10); their shipped-order halves pass there and their expected values
(`RECORDED_214`, `RECORDED_SHIPPED`) were recorded with that code. KB-6's first half (AC-7) passed there, as the brief
says.

### Probes run (P1…P8, `tasks/README.md`)

Scratch database `ldr_scratch` (migrated to 0025), service path `publish_package` in `unit_of_work(…, "peep_wp2", …)`,
each case in both type orders (2.14.0 content stage-last and stage-first, FIXTURE copies in memory). Scripts in the
author's scratch area; output quoted.

**P1 missing input** — no raw error in any case:

```
P1 net member removed (OUT keeps self.AC[p] only) [stage-last]: PUBLISHED rows={... 'net_def': 4, 'net_def_member': 7, ...}
P1 net member removed (OUT keeps self.AC[p] only) [stage-first]: PUBLISHED rows={... 'net_def': 4, 'net_def_member': 7, ...}
P1 port member removed (GATE_HI ref) [stage-last]: PACKAGE_SCHEMA_INVALID [('$.object_types[2].ports[2].members', "missing roles ['ref'] of GATE_DRIVE")]
P1 port member removed (GATE_HI ref) [stage-first]: PACKAGE_SCHEMA_INVALID [('$.object_types[0].ports[2].members', "missing roles ['ref'] of GATE_DRIVE")]
P1 type with no terminals (pos.core_candidate) [stage-last]: PACKAGE_SCHEMA_INVALID [('$.object_types[1].terminals', '[] should be non-empty')]
P1 type with no terminals (pos.core_candidate) [stage-first]: PACKAGE_SCHEMA_INVALID [('$.object_types[2].terminals', '[] should be non-empty')]
P1 composite with no ports [stage-last|stage-first]: PACKAGE_SCHEMA_INVALID [('$.topologies[0].operating_modes[0].flow', 'DC_IN is not a port of inv.vsi2l.stage'), ... (4 problems)]
P1 composite with empty nets list [stage-last|stage-first]: PUBLISHED rows={'object_type': 3, 'terminal_def': 6, 'slot_def': 5, 'port_def': 4, 'port_def_terminal': 9, 'topology_definition': 1, 'topology_variant': 1, 'topology_revision': 1}
P1 no nets key [stage-last|stage-first]: PUBLISHED (same rows)
P1 package with no object_types and no topologies [stage-last|stage-first]: PUBLISHED rows={}
```

**P2 invalid** — the checks refuse with a path in both orders; the cross-reference case that the old loader could not
store publishes:

```
P2 bad member syntax [stage-last]: PACKAGE_SCHEMA_INVALID [('$.object_types[2].nets[2].members[1]', "'l_out..A' does not match '^((self)|...'")]  (stage-first: $.object_types[0]...)
P2 unknown slot [stage-last]: PACKAGE_SCHEMA_INVALID [('$.object_types[2].nets[2].members[1]', 'slot l_zz is not defined on inv.vsi2l.stage')]  (stage-first: [0])
P2 unknown terminal on same-package type [stage-first]: PACKAGE_SCHEMA_INVALID [('$.object_types[0].nets[2].members[1]', 'terminal ZZ is not defined on l_out')]  (stage-last: [2])
P2 unknown terminal on required-package type [stage-first]: PACKAGE_SCHEMA_INVALID [('$.object_types[0].nets[2].members[0]', 'terminal NOPE is not defined on leg')]
P2 index on un-indexed terminal [stage-first]: PACKAGE_SCHEMA_INVALID [('$.object_types[0].nets[2].members[0]', 'terminal MID is not indexed')]
P2 self member with index [stage-first]: PACKAGE_SCHEMA_INVALID [('$.object_types[0].nets[3].members[0]', 'slot self is not defined on inv.vsi2l.stage')]
P2 missing index on indexed terminal [stage-first]: PACKAGE_SCHEMA_INVALID [('$.object_types[0].nets[3].members[1]', 'terminal B is indexed by PHASE; give an index')]
P2 slot cycle through a same-package type [stage-last]: PACKAGE_SCHEMA_INVALID [('$.object_types', 'slot cycle: pos.inductor -> inv.vsi2l.stage -> pos.inductor'), ('$.object_types', 'slot cycle: inv.vsi2l.stage -> pos.inductor -> inv.vsi2l.stage')]
P2 two types slotting each other (mutual) [both]: PACKAGE_SCHEMA_INVALID [('$.object_types', 'slot cycle: pos.inductor -> pos.core_candidate -> pos.inductor'), ... (6 problems)]
P2 inductor (listed before core) nets a core terminal [stage-last]: PUBLISHED rows={... 'slot_def': 6, ... 'net_def': 5, 'net_def_member': 9, ...}  (stage-first: same)
```

`test_r07_slot_cycle_detected` passes in the full suite. Seen, not changed (outside this task's scope, `semantic_errors`
is not touched): `self[p].AC[p]` is reported as "slot self is not defined" rather than "self takes no index", and the
mutual-slot case reports some cycles more than once. Both are typed refusals with a path; noted for the reviewer, no OI
proposed.

**P4 freeze and replay** (HTTP API; tenant loaded by `publish_shipped` from a directory holding the stage-first 2.14.0;
reference design of S3-INT on inv.vsi2l/3w 1.14.0):

```
P8 start-up [stage-first]: problems=[] published=34
P4 [stage-first]: run assessment=FEASIBLE replay=REPRODUCED runs=['REPRODUCED']
P4 tamper structure_hash -> STRUCTURE_HASH_MISMATCH ["sys/inverter[1]: pinned structure_hash differs from the topology revision's"]
P4 [shipped]: run assessment=FEASIBLE replay=REPRODUCED runs=['REPRODUCED']
```

**P5 old data and upgrade** — there is no migration; the upgrade is code only. Database `ldr_p5` migrated and filled
with the code of `28a630b` (`git archive 28a630b`, `peep from /tmp/plant-base/src/peep/__init__.py`): all test-stack
packages, the reference design frozen on 1.13.0 and on 1.14.0. Then the branch code
(`peep from /tmp/wt-S4-LDR/src/peep/__init__.py`), same tenant, same install key:

```
old [inv.vsi2l/3w@1.13.0]: run INCOMPLETE frozen
old [inv.vsi2l/3w@1.14.0]: run FEASIBLE frozen
new: rows of every package byte-equal by natural key before any publication: True
new [inv.vsi2l/3w@1.13.0]: replay=REPRODUCED runs=['REPRODUCED'] stages/lockfile/assessment same=(True, True, True)
new [inv.vsi2l/3w@1.14.0]: replay=REPRODUCED runs=['REPRODUCED'] stages/lockfile/assessment same=(True, True, True)
new: stage-first package published; old packages' rows unchanged: True new refs: ['fx.s4ldr.p5@1.0.0']
new after publication [inv.vsi2l/3w@1.13.0]: replay=REPRODUCED runs=['REPRODUCED']
new after publication [inv.vsi2l/3w@1.14.0]: replay=REPRODUCED runs=['REPRODUCED']
```

**P6 boundaries** — kept as `::test_publication_boundaries_in_the_other_order` (same version again in the other order →
`PACKAGE_IMMUTABLE`, no second set of rows; role `peep_wp4a` → `FORBIDDEN`; another tenant sees 0 rows). Savepoint
(N-39) and SYSTEM publication run as probes:

```
P6 savepoint as N-39 (stage-first): PortError PACKAGE_IMMUTABLE
P6 rows of tenant after: {... 'package_version': 2}          # the two requirements only
P6 SYSTEM stage-first (peep_release): PUBLISHED rows = {'object_type': 3, 'terminal_def': 6, 'slot_def': 5, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 4, 'net_def_member': 8, 'topology_definition': 1, 'topology_variant': 1, 'topology_revision': 1} | rows equal RECORDED_214 counts: True
    scope of its rows: [('SYSTEM', None)]
```

Caught inside the unit (before `unit_of_work` maps it), the savepoint refusal is the database's `RaiseException
PACKAGE_IMMUTABLE: … its projection is closed` (trigger `wp4a.tr_scope_from_package`, PR-CL-11b-002), the same as for
a stage-last package; `current_user` is `peep_wp2` afterwards. The SYSTEM case is a probe, not a kept test: the
session database keeps SYSTEM rows, and `test_knowledge.py::test_r03_scope_comes_from_the_package_not_the_writer`
fails whenever any SYSTEM terminal row exists — seen when the first draft of the P6 test published SYSTEM packages and
ran before it (`assert [('SYSTEM', None), ('TENANT', …)] == [('TENANT', …)]`); that draft was changed before commit
`9088924`. Same class as PR-S4LOUT-006 (S4-FIX).

**P7 hand re-derivation** — kept as `::test_rows_counted_by_hand_from_the_stage_first_json`: from the stage-first JSON
alone 3 types, 6 terminals (2 + 1 + 3), 5 slots, 4 ports, 9 port members (2 + 3 + 2 + 2), 4 nets, 8 net members
(2 + 2 + 2 + 2), 1 definition, 1 variant, 1 revision; the database holds exactly these (passes).

**P8 cross-feature seam** — start-up loading (KB-8 and above: `problems=[] published=34` for both directories);
`GET /topologies` (catalogue, `list_root_types`) on the stage-first tenant vs the shipped tenant:
`P8 GET /topologies equal (items, system_root_types): True True count 12 1`; lockfile pin of the design on the
stage-first tenant: `content_hash=120d3a28…7751` = `sha256_hex(stage-first copy)`, shipped tenant `70ea5890…1159`
(the content hash of the shipped file, as in `RECORDED_SHIPPED`); run assessment and reasons equal on both tenants:
`True`. Neighbour run of PR-S4LOUT-006, reported as found, not fixed here:
`pytest -p no:xdist tests/db/test_ui01b_api.py tests/db/test_knowledge.py` → `3 failed, 90 passed`
(`test_r03_scope_comes_from_the_package_not_the_writer`, `test_r04_a_tenant_cannot_require_another_tenants_package`,
`test_r06_failed_projection_leaves_nothing`); the same three fail with the code of `28a630b` (`3 failed, 90 passed`).
`tests/db/test_s4ldr_loader.py` run before `test_knowledge.py`: `109 passed` (with `test_shipped.py`).

P3 not applicable (brief §5).

### Planted-bug check

Each defect alone in a fresh copy of the branch (`git archive HEAD | tar -x -C /tmp/plant-<n>`), one line changed, run:
`pytest -q -n 2 tests/db/test_s4ldr_loader.py tests/contracts/test_s4ldr_packages.py tests/contracts/test_s4lout_packages.py`
(the commit half of KB-4 skips in a copy without git: "1 skipped").

| # | KB | Planted defect (one line) | File | Result | First failure listed by pytest | KB's own test fails | Failed / run |
|---|---|---|---|---|---|---|---|
| p01 | KB-1 | pass 1 skips the last listed type (`for t in types[:-1]`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | yes | 9 failed, 8 passed, 1 skipped |
| p02 | KB-1 | terminal lookup limited to the current type (`type_ids.get(t["key"])` instead of the owner) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | yes | 9 failed, 8 passed, 1 skipped |
| p03 | KB-2 | net member ordinal restarted at 0 (`start=0`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_projected_rows_are_identical_in_both_orders` | yes | 3 failed, 14 passed, 1 skipped |
| p04 | KB-2 | port member `owner_type_id` = member owner instead of the port's type | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | yes | 9 failed, 8 passed, 1 skipped |
| p05 | KB-2 | port member slot lost (`slot_ids.get(None)`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | yes | 9 failed, 8 passed, 1 skipped |
| p06 | KB-3 | switching state `output_connection` takes `hazard` | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | yes | 9 failed, 8 passed, 1 skipped |
| p07 | KB-3 | switching states stored for the first type only (`if ti == 0`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | yes | 9 failed, 8 passed, 1 skipped |
| p08 | KB-3 | transition `from` / `to` swapped | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_every_shipped_package_projects_as_before` | yes | 1 failed, 16 passed, 1 skipped |
| p09 | KB-3 | terminal `reference` takes the `internal_tie` target | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_every_shipped_package_projects_as_before` | yes | 1 failed, 16 passed, 1 skipped |
| p10 | KB-4 | 2.14.0 package file: one byte added (whitespace inside the JSON) | `packages/fixtures/topo.inverters@2.14.0.json` | KILLED | `tests/contracts/test_s4ldr_packages.py::test_no_package_file_changes_and_core_change_is_the_loader_only` | yes | 1 failed, 16 passed, 1 skipped |
| p11 | KB-4 | `tools/packages/build_s4lout_packages.py`: one comment line added | `tools/packages/build_s4lout_packages.py` | KILLED | `tests/contracts/test_s4ldr_packages.py::test_no_package_file_changes_and_core_change_is_the_loader_only` | yes | 1 failed, 16 passed, 1 skipped |
| p12 | KB-5 | topology root = first listed type instead of `top["root"]` | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_projected_rows_are_identical_in_both_orders` | yes | 4 failed, 13 passed, 1 skipped |
| p13 | KB-6 | missing-row guard `len(rows) != 1` → `> 1` (empty result falls through to `rows[0][0]`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` | yes | 1 failed, 16 passed, 1 skipped |
| p14 | KB-6 | net member path index off by one (`members[{o}]`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` | yes | 1 failed, 16 passed, 1 skipped |
| p15 | KB-7 | caller's role not restored after a refusal (`role(caller)` → `pass`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_late_refusal_leaves_no_rows_in_either_order` | yes | 1 failed, 16 passed, 1 skipped |
| p16 | KB-8 | nets of the first listed type skipped (`if ti else []`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | yes | 7 failed, 10 passed, 1 skipped |
| p17 | more | indexed net name pattern `[q]` instead of `[p]` | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_projected_rows_are_identical_in_both_orders` | — | 4 failed, 13 passed, 1 skipped |
| p18 | more | port member path without the role (`.members`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` | — | 1 failed, 16 passed, 1 skipped |
| p19 | more | pass 2 skips the second listed type (`types[:1] + types[2:]`) | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | — | 5 failed, 12 passed, 1 skipped |
| p20 | more | type path fixed to `$.object_types[0]` | `loader.py` | KILLED | `tests/db/test_s4ldr_loader.py::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` | — | 1 failed, 16 passed, 1 skipped |

**20 of 20 KILLED, 0 SURVIVED.** One plant per known bug type (KB-1 p01, KB-2 p03, KB-3 p06, KB-4 p10, KB-5 p12, KB-6 p13, KB-7 p15, KB-8 p16) and twelve more (p02, p04, p05, p07–p09, p11, p14, p17–p20), all but p10/p11 in the changed loader lines or the lines they feed; on every plant labelled with a KB, that KB's own shared test fails.


A full revert of the fix (the unchanged loader) is the multi-line form of the KB-1 defect; it is the before-fix run
above (8 DB tests failed with TypeError).

### Final runs (quoted)

Code head `f92c15f` (records commit on top of the last code change `9088924`; `src/` and `tests/` identical):

```
$ nice pytest -q -n 2          # PYTHONPATH=/tmp/wt-S4-LDR/src, PEEP_TEST_DSN=<own cluster :5544>, PEEP_REQUIRE_DB=1
3182 passed, 267 skipped in 1498.56s (0:24:58)
$ ruff check src tests migrations tools
All checks passed!
$ python -m peep.api.openapi --check
openapi: up to date
$ alembic heads
0025 (head)
$ register ID duplicate check (register_data.py)
RECON 116 duplicates: []
ADR 77 duplicates: []
OPEN 114 duplicates: []
$ python3 registers/build_registers.py     # from docs/architecture
recon 116 adr 77 decisions 33 issues 81
$ git diff --name-only 28a630b..HEAD -- src packages tools/packages migrations contracts
src/peep/knowledge/loader.py
```

The 267 skips are the existing optional / spike skips (S4-LOUT: 3169 passed, 267 skipped); none of the S4-LDR tests
skips here (`tests/contracts/test_s4ldr_packages.py` + `test_registers_in_sync.py`: 105 passed).

## verification_performed

Before-fix run of the shared tests on the unchanged loader; the fix; shared tests green; probes P1, P2, P4–P8 with
output quoted above; 20 planted defects; full suite once on `f92c15f`; ruff, openapi check, migration head, register
duplicate check, register build.

## assumptions

- Natural-key comparison (AC-2, KB-2, KB-3): type, port-type and index-domain references are written as
  `package@version:key`, terminals / slots / nets / ports by owner and name; JSON columns compared canonically. Row ids
  are random (`uuid4`) and never compared.
- KB-3's expected values (`RECORDED_SHIPPED`, `RECORDED_214`) were recorded with the loader of `28a630b` on a scratch
  database before any change, and re-recorded once after a refactor of the reading helper with identical results.

## open_questions

None for the owner beyond S4LDR-N-01.

## human_decisions_required

- End-of-task card: DR-084 (PROPOSED → APPROVED?), OI-155 closure, S4LDR-N-01 (`DECISIONS.md`).


