# S6-SCH — result report, round 2 (fix round 1; builder claims, not approval)

Branch `task/S6-SCH`. Review answered: `REV-S6-SCH-R1.md` (REWORK_REQUIRED, 3 MAJOR). Code commits of this round:
`1ee3daf` (fixes), `fa52112` (NUL sweep, lead notes), `302801d` (barrier-unit edit); records in the commit that adds
this file. Owner answers applied: A-87, A-88 (18 Dec 2026, ~23:30 IST); A-80 is the lead's (nothing here).

## 1. Per-finding table

| Finding | Severity | What was done | Proof (test; plant) | Status |
|---|---|---|---|---|
| PR-S6-SCH-001 | MAJOR | `checks.sc03`: a part whose nets lie in more than one power domain (a net without a domain counts as its own domain) and any of those nets has no isolation group is an SC-03 **UNKNOWN** finding. Covers both-UNKNOWN (reviewer P1), mixed known/UNKNOWN, domain/no-domain; one domain without group is no crossing | `test_sc03_crossing_with_unknown_isolation_groups_is_unknown` (failed before the fix); plants K3-R16 (`> 1` → `> 2`), K3-old-sc03 (round-1 condition) KILLED. Probe P1: `FINDINGS [('SC-03', 'UNKNOWN', 'R1 spans 2 power domains; the isolation group of net NA, NB is UNKNOWN: the crossing cannot be checked')]` | FIXED |
| PR-S6-SCH-002 | MAJOR | Serialisation: native project artefact by **sha256** (read through WP2's `read_artifact`, re-hashed); **current sync snapshot** by its two hashes; block-instance realisation currency; barrier rows by refdes **and unit**. KB-2 shared test made field-complete: it lists every column of every CONTENT table (`information_schema`), and each column is either in `CONTENT_EDITS` (one SQL edit, alone, must change `content.serialise`) or in `CONTENT_LEFT_OUT` with the reason; a new column fails the test until classified. Child copy checked on a design with nested blocks, sheet, DNP, domains, boundaries+barriers, native artefact, two snapshots, EDA mapping | `test_schematic_edit_changes_hash_and_copies` (failed before the fix: `KeyError: 'native_project_sha256'`). Plants R13b, R19, native, snapshot, block-currency, barrier-unit KILLED. Probe P4: `native_artifact_change_visible True` | FIXED |
| PR-S6-SCH-003 | MAJOR | ERC parser moved to `src/peep/schematic/erc_parse.py`, **stdlib only** and bounded on its own (lead note): 10 MiB, depth 32 by a non-recursive pre-scan, 2000 sheets, 20 000 violations, 200 items each, text caps, the type of every field read, NaN/±Infinity refused, NUL and unpaired surrogates refused; `erc.py` maps `ErcReportInvalid` to ERC_REPORT_INVALID; uploader `source_name` / `ruleset_version` checked too. No silent truncation any more (round 1 cut long text) | `test_erc_hostile_reports_are_catalogued_refusals` — 20 hostile reports (the reviewer's 10 plus lone surrogate, lists/numbers/objects where strings, too long, too many items, NaN in an unread field, -Infinity, BOM) all `422 ERC_REPORT_INVALID`; failed before the fix with `RecursionError`. Plants E-depth, E-nul, E-sevtype, E-nan, E-items, E-cap, E-srcname KILLED. Probe P2 quoted in §3 | FIXED |
| PR-S6-SCH-004 | MINOR | Chose **make the routes work** (not refuse "/"), recorded as S6SCH-N-20 with the reason: Part I names SchNets "after hierarchy resolution" (KiCad `/Sheet/NET`) and I.10 scaffolds use topology net names (`sys/inverter[1]#MID[A]`). Routes take `{name:path}`; members routes registered first; `//`, final `/`, final `/members` refused (service and DB CHECK) | `test_net_names_with_slash_are_addressable` (failed before). Plants N-members, N-route, N-dbcheck KILLED. Probe P6: `[201, 200, 204, 'REQ_SCHEMA_INVALID']` | FIXED (owner may prefer option b, N-20) |
| PR-S6-SCH-005 | MINOR | Test added | `test_erc_warning_only_report_is_violations`; plant E-R10 (= reviewer R10) KILLED | FIXED |
| PR-S6-SCH-006 | MINOR | Test at both layers (API and direct insert as `peep_sch`) | `test_units_of_one_part_refdes_rule_at_both_layers`; plant S-R15 KILLED | FIXED |
| PR-S6-SCH-007 | MINOR | Tests added | `test_dnp_part_is_not_sc08_and_unbound_symbol_on_assigned_position_is_sc05`; plants S-R14, S-R20 KILLED | FIXED |
| PR-S6-SCH-008 | MINOR | RESULT_r1 KB-6 row corrected in place (struck through, first failing test `test_refdes_units_and_conflicts`) | — | FIXED |
| PR-S6-SCH-009 | MINOR | Test of blocks, nested instances, orphan parent 404, unknown block 404, bad path 422, duplicate 409, unknown design object 404, symbol in a block, child copy equal | `test_hierarchy_blocks_instances_and_symbols_in_blocks`; plant S-hier-parent (parent lookup skipped) KILLED. `sch.sheet` still has no write path (S6-KICAD writes it); its columns are covered by the KB-2 test by direct SQL | FIXED |
| PR-S6-SCH-010 | OBS | Accepted; backlog item for S6-KICAD import scale (paged read / narrower write response). No change | — | NOTED |
| PR-S6-SCH-011 | OBS | Accepted as the reviewer states (R17 equivalent at the public path) | — | NOTED |
| PR-S6-SCH-012 | OBS → owner | Owner A-87: keep as built (report at WORKING, block at RELEASE), N-07 APPROVED, missing PROTOTYPE freeze class = **OI-261** (register, S9). Owner A-88: XG-1 scope rebuilt (below) | §2 | DONE |

## 2. Owner answers A-87 / A-88 (XG-1)

`checks.xg1_findings` now: SC-04 findings of every design; HV-domain nets realising nothing; **every POWER topology net
realised by a current schematic net of some electrical design of the revision**; a topology net of UNKNOWN nature (no
member terminal) is a finding "not passed"; each electrical design that realises no topology net fails. "Power net" =
active topology net with a member terminal of nature POWER (F.2 TerminalDef), read through the new WP4A port function
`design_model.revision_port.net_natures` (S6SCH-N-21). On the reference revision the required set is exactly F.6's five
power nets: `sys#neg[dclink-1-DC_2W]`, `sys#pos[dclink-1-DC_2W]`, `sys/inverter[1]#MID[A..C]` (P and N merged with the
DC link by the binding); the 12 gate nets are SIGNAL and not required.

Tests: `test_xg1_power_nets_must_all_be_realised` (empty design fails naming all five and "realises no topology net";
four realised → exactly the missing one named; all five → `{"passed": true, "findings": []}`; a second empty design
fails on its own), `test_xg1_topology_net_of_unknown_nature_is_not_passed`. Both failed before the change. Existing
`test_xg1_is_reported_at_working_freeze_and_blocks_release` unchanged and passing (A-87).

## 3. Pre-hand-over checks

### Author self-check (tasks/README.md items 1–5)

1. Requirements checked against sources: each finding against REV-S6-SCH-R1; A-87/A-88 word for word (P_traceability
   XG-1 row, F.2 TerminalDef nature, F.6 power-net counts); I.3/I.10 text quoted for N-20.
2. Every claim in this file was checked against a run quoted here (test names, plant results, probe outputs).
3. Every new test goes through the API or the database as the owning role; the 6 tests for MAJOR fixes and XG-1 and the
   `/` routes were run against the round-1 code first: `6 failed, 24 passed` (KB-2, two XG-1, SC-03, hostile ERC, slash).
   The 4 MINOR tests (005/006/007/009) pass on round-1 code by design: they pin behaviour that existed untested; each kills
   its plant.
4. Owner answers applied word for word: A-87 (no change to freeze behaviour; OI-261), A-88 ("every POWER topology net",
   "an electrical design that realises none fails", UNKNOWN → not passed). One interpretation recorded: "realises none" is
   applied per electrical design (S6SCH-N-21).
5. Sweep: (a) the NUL/surrogate class of PR-003 exists in every schematic request body — probe before the fix:
   `no-connects`/`net-classes`/`symbols`/`nets`/`electrical-designs` raised `DataError` / `UntranslatableCharacter` /
   `UnicodeEncodeError` (500). Fixed for all S6-SCH routes by `SchIn` (models_schematic.py: no NUL / unpaired surrogate
   anywhere in a body → 422 REQ_SCHEMA_INVALID); test `test_text_with_nul_or_lone_surrogate_is_refused_on_every_write`;
   plants SW-nul, SW-sur KILLED. **The same class very likely exists in other modules' routes** (shared `Strict` base in
   `peep/api/models.py` has no such check) — not changed here (outside owned paths); for the lead. (b) UNKNOWN-group use:
   `Model.group` is read by SC-03 and SC-06 only; SC-06 already reports UNKNOWN. (c) hash field omission: the KB-2 test now
   enumerates every sch CONTENT column.

### Probes (real public path; quoted output)

| Probe | Input | Output | Defect |
|---|---|---|---|
| P1 | two domains LV/HV, no groups, R1 across | `FINDINGS [('SC-03','UNKNOWN','R1 spans 2 power domains; …UNKNOWN…')]` | no |
| P2 | deep `[`×200000, severity list, NUL desc, lone surrogate, NaN, version int | `{'deep': (422,'ERC_REPORT_INVALID'), 'sev_list': (422,…), 'nul_desc': (422,…), 'surrogate': (422,…), 'nan': (422,…), 'ver_int': (422,…)}` | no |
| P2 (sweep) | NUL / `\ud800` / NUL key in other schematic bodies | before: 500s (above); after: all `422 REQ_SCHEMA_INVALID` | found and fixed |
| P4 | re-point `native_project_artifact_id` to another artefact | `native_artifact_change_visible True` | no |
| P6 | `DC/P` connect / patch / delete via `%2F`; create `Z/members` | `[201, 200, 204, 'REQ_SCHEMA_INVALID']` | no |
| P8 | XG-1 on design(s) with R1 + N1, nothing realised | `False ['XG-1 GD_BOARD: the electrical design realises no topology net', 'XG-1: power net sys#neg[dclink-1-DC_2W] is realised by no schematic net', … MID[A], MID[B], MID[C]]` | no |
| P3, P5, P7 | P3 covered by `test_realisation_goes_stale_when_the_topology_net_is_merged` (passes); P5 no data migration of existing rows (0042 not merged yet); P7 not applicable | — | — |

### Planted defects (each alone in a fresh `git archive <head> | tar -x` copy; whole task file run with `-x`)

Run 1 on `1ee3daf`, run 2 on `fa52112`, run 3 on `302801d`.

| # | Defect (one line) | Result | First failing test |
|---|---|---|---|
| K1-R01 | connect pre-check `if on is not None` → `if False` | KILLED | test_pin_cannot_join_two_nets |
| K2-R13b | power-domain v_nom, class, group → NULL in serialisation | KILLED (run 1, 3) | test_schematic_edit_changes_hash_and_copies |
| K2-R19 | symbol block-instance path → NULL | KILLED (run 1, 3) | same |
| K2-native | native sha256 → constant | KILLED | same |
| K2-snapshot | current snapshot → boolean | KILLED | same |
| K2-blockcur | block-instance `design_object_id IS NOT NULL` → `true` | KILLED | same |
| K2-barrierunit | barrier `refdes/unit` → `refdes/` | SURVIVED run 1 and 2 → test edit moved a barrier between units of one part → **KILLED run 3** | same |
| K3-R16 | SC-03 `len(domains) > 1` → `> 2` | KILLED | test_sc03_crossing_with_unknown_isolation_groups_is_unknown |
| K3-old-sc03 | round-1 condition `len(known) >= 1` | KILLED | same |
| K3-R05 | SC-06 `elif gg != rg` → `elif False` | KILLED | test_gate_net_reference_other_isolation_group_is_sc06 |
| K4-R06 | EVIDENCED_BY out of the citation trigger | KILLED | test_scaffold_cannot_be_cited |
| K5-R07 | RLS policy `USING (true)` on every sch table | KILLED | test_second_tenant_cannot_read_design |
| K6-R08 | `claim_edit` only when If-Match given | KILLED | test_concurrent_refdes_allocation_unique |
| K7-R09 | SC-10 UNKNOWN voltage-class branch `and False` | KILLED | test_hv_net_without_class_is_sc10 |
| X-power | XG-1 `elif POWER in kinds` → `elif False` | KILLED | test_xg1_power_nets_must_all_be_realised |
| X-unknown | XG-1 UNKNOWN-nature branch off | KILLED | test_xg1_topology_net_of_unknown_nature_is_not_passed |
| X-own | XG-1 "design realises nothing" off | KILLED | test_xg1_power_nets_must_all_be_realised |
| X-merged | `net_natures` without `merged_into IS NULL` | KILLED | same |
| X-stale | stale realisation counted as realised | SURVIVED — **equivalent**: a stale realisation points at a merged (non-active) net, which is never in the required set (`net_natures` lists active nets only), so the output is identical; the stale case is still failed by SC-04 inside XG-1 | — |
| E-depth | `MAX_DEPTH = 10**9` | SURVIVED run 1 (json's own RecursionError is also caught) → test now asserts the reason "nested deeper than 32 levels" → **KILLED run 2** | test_erc_hostile_reports_are_catalogued_refusals |
| E-nul | `_clean` NUL check off | KILLED | same |
| E-sevtype | severity read without type check | KILLED | same |
| E-nan | `parse_constant` removed | SURVIVED run 1 (NaN case hit a type check) → NaN / -Infinity in unread fields added → **KILLED run 2** | same |
| E-items | item count cap off | KILLED | same |
| E-cap | text length caps off | KILLED | same |
| E-srcname | `source_name` NUL check off | KILLED | same |
| E-R10 | ERC status ignores warnings (reviewer R10) | KILLED | test_erc_warning_only_report_is_violations |
| N-members | `/members` lookahead off | KILLED | test_net_names_with_slash_are_addressable |
| N-route | POST members route `{name}` | KILLED | same |
| N-dbcheck | DB CHECK on `/` forms off | KILLED | same |
| S-R14 | SC-08 DNP exclusion off (reviewer R14) | KILLED | test_dnp_part_is_not_sc08_and_unbound_symbol_on_assigned_position_is_sc05 |
| S-R15 | trigger `n > 1` → `n > 2` (reviewer R15) | KILLED | test_units_of_one_part_refdes_rule_at_both_layers |
| S-R20 | SC-05 skips unbound symbol (reviewer R20) | KILLED | test_dnp_part_is_not_sc08_and_unbound_symbol_on_assigned_position_is_sc05 |
| S-hier-parent | block-instance parent lookup skipped | KILLED | test_hierarchy_blocks_instances_and_symbols_in_blocks |
| SW-nul | `SchIn` check off | KILLED (run 2) | test_text_with_nul_or_lone_surrogate_is_refused_on_every_write |
| SW-sur | `SchIn` surrogate check off | KILLED (run 2) | same |

Reviewer's 7 survivors: R10, R13b, R14, R15, R16, R19, R20 all KILLED; R17 stays an accepted equivalent (PR-011). Totals
over 36 plants: 35 KILLED at the end, 1 equivalent (X-stale).

### Test runs (final commit; full suite not run locally — 2 shared cores, CI runs it on the PR per ADR-091)

| Command | Result |
|---|---|
| `pytest -q tests/db/test_s6sch_api.py tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id "tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_…"` | `33 passed in 61.27s` |
| `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py tests/db/test_revision.py --deselect …test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` | `1477 passed, 1 skipped, 1 deselected` (the deselected test is the known base failure, reviewer run 1b) |
| `ruff check src tests migrations tools` (0.17.8) | `All checks passed!` |
| OpenAPI / migration heads / register IDs | in `tests/api/test_api_contract.py`, `tests/contracts/test_migration_heads.py`, `test_registers_in_sync.py` — passed above; route paths unchanged (`{name:path}` is written `{name}`) |

### LESSONS checked

LS-02 (UNKNOWN in isolation crossing), LS-03 (every content field hashed — column inventory test), LS-04 (second tenant:
unchanged, K5 plant killed), LS-10 (UNKNOWN never a pass: SC-03, XG-1 UNKNOWN nature), LS-11 (RESULT_r1 KB-6 row
corrected; every claim here from a run), LS-12 (hostile ERC, NUL sweep), LS-13 (refdes lock plant killed), LS-14 (refdes
units rule and net-name rule at service and DB layers).

## 4. Shared-file edits added this round (merge planning)

- `src/peep/design_model/revision_port.py` — one function appended (`net_natures`, WP4A read port).
- `src/peep/api/models_schematic.py` — new base `SchIn` (own file; `peep/api/models.py` untouched).
- `tests/db/test_s2st_api.py` — three lines in the 404 sweep (`{design_id}`, `{symbol_ref}`, cross-probe `?refdes=R1`),
  after the name loop, where S7-CAT also adds its `{device_key}` lines: keep both on merge.
- `tests/db/test_ph05_stage_r1_fix1.py` — alembic head read from `ScriptDirectory`, identical to task/S7-CAT `9e36d1a`.
- `migrations/sql/0042_s6sch_schematic.sql` (own, unmerged) — `sch.net.name` CHECK.
- Register: ADR-110 item 5 text and status (A-87/A-88), new **OI-261**; regenerated CSV/xlsx/T_governance.md;
  `docs/adr/ADR-110-…md` header. No change to error_codes.json, openapi, app.py, api.ts, App.tsx, ROUTE_MAP.

## 5. Hook-up note for S6-INTEG (N-09 / N-22; lead notes 18 Dec 2026)

When both packages are on dev/S6: the ERC upload is read only through `peep.integration.ports.parse_sandboxed(file,
parser=erc_parse.parse_report, …)`; the parser is registered as the S6-INTEG operation `kicad.erc_report` via
`peep.integration.sdk.register_operation(ImportOperation(...))` and runs unchanged (stdlib only) in the sandbox worker;
`AcceptedFile.scan_status` is carried into the ERC result — SCAN_NOT_CONFIGURED is not a pass and must be carried forward.
Nothing is imported from task/S6-INTEG in this branch.

## 6. Open items / not tested

- No new owner question. N-20 (allow "/" in net names) and N-21 (power-net definition, per-design "realises none") are
  PROPOSED for the end-of-task card.
- Other modules' request bodies with NUL (sweep note above) — not in this package.
- Full suite, UI (no UI file changed this round), 20 000-pin scale (PR-010).
