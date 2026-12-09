# Result report — S3-INT — round 1

Fields follow the EWO author-report contract (EWO design §8.2). Reports are claims; the evidence is named.

| Field | Value |
|---|---|
| Task ID | S3-INT (integration of the S3 branches; packet `tasks/S3-INT/TASK_PACKET.md`, PROPOSED) |
| Round | 1 |
| Branch / head commit | `task/S3-INT`; head: the commit that adds this file (content commit `d392ade`) |
| status | COMPLETED, with one owner question found at integration (OI-140) |
| CI result on head commit | local runs, see "verification_performed" (no CI run triggered by a pull request; none opened, as instructed) |

## summary

`task/S3-INT` started at S3-THERM a80d71b (S3-PLAN → S3-COMP old → S3-IMP → S3-LOSS → S3-THERM) and takes, by four
normal merges, `main` fb3ae3f, S3-COMP 31773e4, S3-MAG 7d8ae24 and S3-ENV 23a7d62. Every text conflict was in the
registers or in the two shared test lists; no source file conflicted. The integration commit adds the merged topology
`topo.inverters` 2.12.0 / `inv.vsi2l/3w` 1.12.0 (generated from the published 2.6.0, 2.10.0 and 2.11.0 files), the
catalogue entry `GENERATED_BINDING_UNRESOLVED`, the S3-MAG minors 010–014, a package test and one cross-feature HTTP
test. No golden or replay hash changed.

The cross-feature test found one gap no task could see alone (OI-140): the impact engine fingerprints a method per
context, but S3-MAG's `mag.core_choice_envelope` reads every context. When S3-ENV regenerates the point set, its
result and the HARD rule `mag.core_choice` at the points that keep their keys are reported current; the run is
correctly reported not current, so the freeze checks are right. The framework has no marker for such a method
(schema `axis` is const `context`), so a fix is a framework decision: recorded as OI-140 with a strict-xfail test,
not built.

## Merges and conflicts

| # | Merge (commit) | Conflicted files | Resolution |
|---|---|---|---|
| 1 | `origin/main` fb3ae3f → `f65527d` | 5: `register_data.py` (2 hunks), `ADR.csv`, `Open_issues.csv`, `T_governance.md`, `PEEP_Registers.xlsx` | `register_data.py` resolved **row by row** against the merge base: a row changed on one side takes that side, rows of both sides kept, a row changed on both sides would stop the script (none did). `main` changed DR-064 (APPROVED) and OI-068…075 (owner answers); the stack added DR-065…069, OI-076…111. The four generated files regenerated with `python3 registers/build_registers.py`. `smoke_stack.py` (d8b63bd, counts the shipped packages) merged cleanly; `HANDOFF.md`, `S2/DECISIONS.md`, `tools/dashboard/status.py` came in from `main` unchanged (not edited) |
| 2 | `task/S3-COMP` 31773e4 → `ac00bdd` | 4: `register_data.py`, `Open_issues.csv`, `T_governance.md`, `PEEP_Registers.xlsx` | Same register method (OI-095, OI-096 added). `migrations/sql/0016_s3_components.sql` merged **without a conflict** and is byte-identical to S3-COMP 31773e4 (the stack never edited 0016), so the old 0016 is replaced by the new one. `ports.curve` now raises on several matches; no caller outside `ports.py` (S3-LOSS reads curves through `curve_input`) |
| 3 | `task/S3-MAG` 7d8ae24 → `f303d19` | 8: `register_data.py`, `ADR.csv`, `Reconciliation.csv`, `T_governance.md`, `Y_appendix_A.md`, `PEEP_Registers.xlsx`, `tests/db/api_support.py` (PACKAGES), `tests/contracts/test_shipped_packages.py` (count) | Registers as above (DR-070, RC-106…110, OI-097…101). Both PACKAGES lists kept (S3-LOSS, S3-THERM, then S3-MAG); count 27 + 3 = 30. `fixture_devices.json` took S3-MAG's version without a conflict (identical on every other branch) |
| 4 | `task/S3-ENV` 23a7d62 → `d7f6ec6` | 7: `register_data.py`, `ADR.csv`, `Open_issues.csv`, `Reconciliation.csv`, `T_governance.md`, `Y_appendix_A.md`, `PEEP_Registers.xlsx` | Registers as above (DR-071, RC-130/131, OI-130…134). `runs.py`, `error_codes.json`, the OpenAPI document, `ROUTE_MAP`, the 404 sweep, `test_migration_heads.py`, `revision/service.py` merged without a conflict |

Register IDs after the merges: 0 duplicates (`/tmp`-free check: every list of `register_data.py` imported, IDs
counted). New number used: **OI-140** only (no RC or DR needed).

## Version map

| Package | Versions shipped on `task/S3-INT` | From | Note |
|---|---|---|---|
| `topo.inverters` (topology `inv.vsi2l/3w`) | 2.3.0 … 2.7.0, **2.10.0** (1.10.0), **2.11.0** (1.11.0), **2.12.0 (1.12.0)** | S1/S2/S3-COMP/S3-LOSS, S3-MAG, S3-THERM, S3-INT | 2.12.0 = 2.11.0 + exactly what 2.10.0 added to 2.6.0; pos.inductor A/B required (PR-S3MAG-011); 2.8.x/2.9.x left to test fixtures; 2.10.0 and 2.11.0 stay as published history |
| `params.core` | 1.0.0 … 1.4.0, 1.5.0, 1.6.0 | … S3-COMP, S3-LOSS, S3-THERM | each a superset of the previous, no definition changed (test) |
| `params.magnetics` | 1.0.0 | S3-MAG | no key and no (applies_to, quantity identity) shared with `params.core` 1.6.0 (test) |
| `methods.losses` | 1.0.0, 1.1.0 | S3-LOSS (re-pinned by S3-THERM, DR-068 item 11), S3-THERM | 1.1.0's implementation blocks equal 1.0.0's (test) |
| `methods.dclink` | 1.0.0 | S3-METH-A, re-pinned by S3-THERM | the stack's re-pinned file is kept (S3-MAG/ENV/COMP carry the older pin; their trees never changed it, so the merge kept the re-pin) |
| `methods.thermal` | 1.0.0 | S3-THERM | |
| `methods.magnetics` | 1.0.0 | S3-MAG | |
| other method packages | unchanged | | every method's `source_sha256` equals its kernel file (test, 25 methods) |
| Shipped package files | 31 | | `test_shipped_packages.py`, `smoke_stack.py` counts the files |

## Migration map

`0013` (main) → `0014` (S3-PLAN) → `0016` (S3-COMP 31773e4, new: FIXTURE inheritance, insert guard) → `0020` (S3-IMP,
down_revision 0016) → `0023` (S3-ENV, down_revision 0020). One head, `0023`;
`tests/contracts/test_migration_heads.py` asserts the head and the chain `0023, 0020, 0016, 0014`.

## files_changed_claimed (integration commits only; the merges bring the branches' own files)

| Path | Change |
|---|---|
| `tools/packages/build_s3int_packages.py` | NEW generator of `topo.inverters@2.12.0` |
| `packages/fixtures/topo.inverters@2.12.0.json` | NEW, generated |
| `tests/contracts/test_s3int_packages.py` | NEW package tests (lineage, params, kernels) |
| `tests/db/test_s3int_api.py` | NEW cross-feature HTTP tests (+ the OI-140 strict xfail) |
| `tests/db/api_support.py`, `tests/contracts/test_shipped_packages.py` | 2.12.0 added; count 31 |
| `contracts/errors/error_codes.json` | `GENERATED_BINDING_UNRESOLVED` (FINDING) |
| `tests/contracts/test_code_sweep.py` | coded run findings (`"CODE: …"`) are swept too |
| `docs/adr/DR-070.md`, `register_data.py` (DR-070, OI-097, OI-101, OI-111, OI-140) | PR-S3MAG-010/011/012 text; OI-097 and OI-111 CLOSED — PROPOSED; OI-140 NEW |
| `tasks/S3-MAG/DECISIONS.md` | M-04 note (012), M-11 row formatting (014) |
| generated register files | regenerated (CSV, `T_governance.md`, `Y_appendix_A.md`, xlsx) |
| `tasks/S3-INT/TASK_PACKET.md`, `RESULT_r1.md` | NEW |

## acceptance_criteria (packet §Acceptance criteria)

| AC | Met? | Evidence |
|---|---|---|
| 1 merge `main` | MET | `f65527d`; conflicts above |
| 2 merge S3-COMP, new 0016 | MET | `ac00bdd`; `git diff 31773e4 HEAD -- migrations/sql/0016_s3_components.sql` empty; `test_s3comp_api.py` + `test_s3comp_curves.py` 46 passed after the merge |
| 3 merge S3-MAG | MET | `f303d19` |
| 4 merge S3-ENV | MET | `d7f6ec6`; head 0023 |
| 5 merged topology 2.12.0 / 1.12.0 | MET | `build_s3int_packages.py`; `test_s3int_packages.py::test_the_builder_reproduces_the_committed_file`, `::test_topology_1_12_keeps_every_binding_of_1_11_and_1_10`, `::test_topology_1_12_keeps_every_constraint_slot_and_object_type` (TC-03 and the T_j rules equal, `derived_inputs` present) |
| 6 parameter packages | MET | `::test_params_core_versions_are_supersets_and_params_magnetics_shares_no_key` (supersets, no shared key, no shared quantity identity per applies_to; validity ranges of shared keys equal because the definitions are equal) |
| 7 kernel hashes | MET | `::test_exactly_one_version_of_each_method_package_and_its_kernels_match` (11 packages), `::test_the_coupled_loss_methods_use_the_kernels_of_1_0_0` |
| 8 FIXTURE components | MET | file equals S3-MAG 7d8ae24; the users of the file (`test_s3loss_methods.py`, `test_s3mag_methods.py`, `test_s3comp_api.py`, `test_s3loss_api.py`, `test_s3mag_api.py`, `test_s3therm_api.py` through `load_api`) pass in the full suite; no test pins a core's designator except S3-MAG's own MAX check |
| 9 single alembic head | MET | `test_migration_heads.py` |
| 10 registers | MET | row-by-row resolution at each merge; `build_registers.py` after each; 0 duplicate IDs; `test_registers_in_sync.py` passes; only OI-140 added |
| 11 API and shared files | MET | `python -m peep.api.openapi --check` → up to date (no change was needed: the merge already gave the served schema); `ROUTE_MAP` and the 404 sweep carry the S3-IMP and S3-ENV routes (`test_api_contract.py` passes); `error_codes.json` 101 codes, no duplicate, `SOLVER_DIVERGED`, `ENVELOPE_RANGE_UNKNOWN`, `GENERATED_POINT_IN_USE`, `GENERATED_VALUE_CONFLICT`, `GENERATOR_POINT_LIMIT`, `GENERATED_BINDING_UNRESOLVED` |
| 12 runtime merges | MET, with OI-140 | `gather_inputs` (ENV block before the read-through and curve binding; findings merged); `impact.py` unchanged by ENV/MAG — THERM `_closure`, LOSS curve VALUE rows present, ENV values reach it through `gather_inputs` layers (explicit `None` for UNKNOWN is kept by `_lookup`); `canonical_path` present. Proven through HTTP in `test_s3int_api.py` (T_amb, curve, range). Gap found: OI-140 (cross-context method) |
| 13 S3-MAG minors | MET | 010: OI-097, DR-070 (register and ADR) name 2.12.0 / 1.12.0; 011: `pos.inductor` A/B `required: true` in 2.12.0 (2.10.0 stays as published), candidate terminal not required, CV-02 asserted for `l_out.A`/`.B` and absent for `l_core_k` in the cross-feature test; 012: M-04 and OI-101 notes; 013: package assertion on `lhs.param` and HTTP test `test_the_core_choice_rule_reads_the_envelope_result_on_the_merged_topology`; 014: blank line removed, pipes written `abs(…)`; 015: re-seed note below |
| 14 cross-feature check | MET | `tests/db/test_s3int_api.py::test_the_merged_reference_inverter_runs_every_s3_feature_together_and_replays`, `::test_a_tampered_loop_output_of_the_merged_design_is_an_integrity_failure` |
| 15 earlier designs | MET | full suite (3014 passed): `test_s2runb_api`/`test_s3plan_api` S2_GOLDEN, S3-PLAN chain, `test_s3comp_api`, `test_s3imp_api`, `test_s3loss_api`, `test_s3therm_api` (TV-G08-001), `test_s3mag_api` (worksheet values, older revision undisturbed), `test_s3env_api` (D.14.1, 0020 → 0023 replay), `tests/golden/`. **No golden or replay hash changed**; no test expectation was edited except the package count and PACKAGES |
| 16 finish | MET | this file; runs below |

## Cross-feature test: what it runs

Reference inverter on 1.12.0: FIXTURE IGBT module at the six switches, CORE-A/B/C at `l_core_1…3`, CORE-C at
`l_out`; DESIGN_WIDE 100 kW, 415 V, 50 Hz, SPWM, 16 kHz, V_dc 750 V (ASSUMED), R_th,ha 0.015 K/W, margin 10 K, the
G-09…G-11 worksheet values; OP1 PF 0.95 / T_amb 40 °C; CORNERS over PF 0.95…1.0 × T_amb 25…40 °C (bound to
`port.ac_3ph.pf` and `inv.vsi2l.stage.t_amb`): 5 contexts. Checked:

- 12 analyses OK in all 5 contexts; SG-ET a solver group of the four loop analyses; loss methods 1.1.0;
- SG-ET CONVERGED in every context; OP1 = TV-G08-001 (11 iterations, T_j,T 118.3 °C, T_j,D 101.4 °C, P_T 325.4 W,
  T_h 76.75 °C); the generated point with OP1's coordinates gives every output of OP1 to 1e-12;
- G-10 rejections [1, 1, 0], envelope choice 3 in every context, f_r 1299.5 Hz, P_cu 134.4 W;
- 60 T_j-limit results PASS; `mag.core_choice` PASS in every context and reads the envelope definition;
- CV-02 for `l_out.A` and `l_out.B`, none for the candidate positions;
- impact: T_amb at OP1 → exactly the loop outputs and the T_j results at OP1; back → nothing; a variant part with one
  E_sw grid value changed at one switch → exactly the loop outputs and the T_j results in every context (line current,
  modulation index, waveforms, magnetics current); back → nothing; T_amb range 25…35 °C → the 40 °C points' results
  "no longer computed", the 25 °C points and OP1 per-point results current (envelope choice excepted: OI-140); back →
  nothing;
- a new run has the first run's plan and output hashes; freeze; lockfile pins 2.12.0, `methods.losses` 1.1.0,
  `methods.thermal`, `methods.magnetics`, `params.magnetics` and ten section D parts; replay REPRODUCED; a tampered
  generated coordinate → 409 `LOCKFILE_INTEGRITY_FAILURE` (`GENERATED_POINTS`), then quarantined; a tampered T_j
  output (second test) → `method_outputs` mismatch, quarantined.

## finding_responses (S3-MAG round 2 minors handed to the integration)

| Finding ID | Response | Justification | Action / commit |
|---|---|---|---|
| PR-S3MAG-010 | ACCEPTED | OI-097's number collided with S3-THERM's 2.11.0 | OI-097, DR-070 (row and ADR) name 2.12.0 / 1.12.0; `d392ade` |
| PR-S3MAG-011 | ACCEPTED | CV-02 must see the floating series part | `required: true` on A/B **in 2.12.0**; 2.10.0 left as published (a frozen design may pin it; editing a version that is now history was not done); OI-101 states the finding stays until L is in the AC path; asserted in the cross-feature test; `d392ade` |
| PR-S3MAG-012 | ACCEPTED (text) | the gap is real; closing it is a design choice (owner question 3 of the r2 review) | M-04 and OI-101 notes; `d392ade` |
| PR-S3MAG-013 | ACCEPTED | | package assertion and HTTP test; `d392ade` |
| PR-S3MAG-014 | ACCEPTED | | `DECISIONS.md` M-11 row; `d392ade` |
| PR-S3MAG-015 | ACCEPTED (note) | no code change asked | Re-seed note: any persistent database (dev, demo) that loaded the FIXTURE cores before S3-MAG a9c8048 keeps TYP-labelled `r_th_sa`; the MAX read-through then gives MISSING_COMPONENT_DATA there. Re-seed such a tenant; test databases are dropped after each run |
| PR-S3THERM-007 / OI-111 | ACCEPTED | | merged topology built on both lines; OI-111 CLOSED — PROPOSED. **Release note:** designs on `topo.inverters` 2.7.0 (`^1.0`) now resolve the loss methods to the coupled `methods.losses` 1.1.0 (same kernels, new plan hash): their draft runs go stale and need one re-run; frozen revisions keep 1.0.0 |

## verification_performed

| Kind | What | Evidence reference |
|---|---|---|
| UNIT_TEST_RUN | after merge 2: `test_s3comp_api.py`, `test_s3comp_curves.py` | 46 passed |
| UNIT_TEST_RUN | after merge 4: `tests/contracts tests/analysis tests/parameters tests/api` | 1534 passed |
| UNIT_TEST_RUN | full suite on `d392ade` (the last commit that changes code, tests, packages or registers; the head adds only `tasks/S3-INT/*.md`), `PEEP_REQUIRE_DB=1`, PostgreSQL 16, `nice -n 10` | **3014 passed, 267 skipped, 1 xfailed** (the OI-140 strict xfail) in 2174 s; exit 0. Run once, at the end of the code work; not repeated for the documentation-only head commit (CPU shared with other agents) |
| UNIT_TEST_RUN | on the head: `tests/contracts` (registers in sync, code sweep, packages, migration head) | 383 passed; ruff clean; OpenAPI up to date |
| STATIC_REVIEW | `ruff check src tests migrations tools` (CI scope) | All checks passed |
| BUILD | `python -m peep.api.openapi --check` | up to date |
| BUILD | `tools/install/smoke_stack.py` — no Docker daemon here, so the stack was started without Docker: `python -m peep.api --prepare` on 127.0.0.1:8080 against a scratch database `peep_smoke_s3int` on the test PostgreSQL (admin = postgres over the socket; `.env` and `secrets/` from `tools/install/new_env.py`, deleted afterwards with the database) | **smoke: PASS** — health, 401 without session, ticket, login link → web UI, session, project, `GET /packages`: 31 knowledge packages loaded, all FIXTURE, `shipped_complete` true (d8b63bd's count); link refused twice. The Docker build and `docker compose` steps of the CI `stack` job were not exercised |
| CALCULATION | register duplicate-ID check over every list of `register_data.py` after each merge | 0 duplicates (407 rows at the end) |

## assumptions

- The branch heads named by the lead are the ones merged (local remote-tracking refs were stale and were refreshed
  with an explicit fetch refspec before merging; `git ls-remote` confirmed 7d8ae24, 23a7d62, 31773e4, fb3ae3f).
- 2.10.0 is not edited in place for PR-S3MAG-011: the instruction keeps 2.10.0 and 2.11.0 as published history.

## open_questions

- OI-140 (below).

## human_decisions_required

| ID | Decision | Options | Recommendation | Blocking for |
|---|---|---|---|---|
| OI-140 | How should a method that reads every operating context (`mag.core_choice_envelope`) be fingerprinted per result? | (a) manifest marker (e.g. `axis: ENVELOPE`) and the impact engine reads every context and the point list for it, as for envelope rules; schema change + new `methods.magnetics` version; (b) make the envelope choice a rule aggregating over the envelope; (c) accept and document | (a) | S3 stage review (per-result staleness display only; run-level staleness and the freeze checks are right) |

## Author self-check (tasks/README.md, mandatory)

1. **Every requirement checked against its source.** Each acceptance criterion above quotes its source (lead
   instruction; PR-S3MAG-010…015 rows of `REVIEW_claude_S3MAG_r2.md`; PR-S3THERM-007 / OI-111; S3-COMP r3 V5 on 0016;
   S3-ENV r1 §7). The one requirement that is not fully met by the code — per-result staleness of the envelope method —
   is put to the owner as OI-140 with a strict xfail, not hidden under a scope note.
2. **Every claim checked against code and tests.** The version map was read from `packages/fixtures/*.json` (script
   output in the session), the migration map from `migrations/versions`, the conflict lists from `git merge` output,
   the test names from the files; every number in "Cross-feature test" is an assertion of `test_s3int_api.py`.
3. **Public path.** The cross-feature test goes through HTTP and PostgreSQL only (parameters, assignments, envelope
   generation, runs, results, freeze, replay); tampering uses SQL as the existing replay tests do. The OI-140 gap was
   found by an HTTP probe (envelope outputs at kept points: `calc_stale` false; run `current` false) and is pinned by a
   strict xfail that fails as soon as it is fixed. The package test calls the builder and compares with the committed
   file, and is exercised against real lineage (it would fail if any 1.10.0/1.11.0 binding were dropped).
4. **Owner decisions word for word.** No owner decision is changed. DR-064 APPROVED comes from `main` unchanged; every
   S3 row stays PROPOSED; OI-097 and OI-111 are "CLOSED — PROPOSED", never APPROVED.
5. **Defect classes swept.** (a) Register rows changed on both sides: swept at all four merges by the row-merge script
   (none). (b) Package versions in two files or with a stale kernel pin: swept across all 11 method packages by test.
   (c) Topology bindings lost in a rebuild: guarded for 1.12.0 against both parents by test. (d) Run findings with a
   code that is not catalogued: swept by the new `test_every_coded_run_finding_is_catalogued` (one found:
   `GENERATED_BINDING_UNRESOLVED`, now catalogued). (e) Methods that read across contexts: swept by reading every
   method manifest and kernel docstring — `mag.core_choice_envelope` is the only one (OI-140).

## Round 2: merges of the accepted THERM/ENV fixes

Heads checked with `git ls-remote` after an explicit fetch: `task/S3-THERM` ce0c018 (review round 2 ACCEPT),
`task/S3-ENV` fd55121 (review round 3 ACCEPT; fixes 36d4a17 round 1, f7476f5 round 2).

| # | Merge (commit) | Conflicted files | Resolution |
|---|---|---|---|
| 5 | `task/S3-THERM` ce0c018 → `bd2c0f3` | 0 | adds only `REVIEW_claude_S3THERM_r2.md`; its fixes (a80d71b) were already this branch's base |
| 6 | `task/S3-ENV` fd55121 → `088651f` | 5: `register_data.py`, `ADR.csv`, `T_governance.md`, `PEEP_Registers.xlsx`, `src/peep/analysis/runs.py` | Registers row by row (DR-071 text changed on ENV only), regenerated with `build_registers.py`, 407 rows, 0 duplicates. `runs.gather_inputs`: ENV's block for unresolved generated bindings (`generated_bindings` now returns `(bindings, findings, unresolved)`) placed right after `read_through.bind_component_data(...)`, then S3-LOSS's `bind_component_curves`; both blocks unchanged. `service.py` (`move_net_parameters` → `merge_clash`, `_definition` → `version_form_error`), `definitions.py`, `element_port.py` (`resolve_bindable`, `canonical_path`) merged without a conflict |

Integration commit `18cfa9d`: the coded-run-finding sweep caught `GENERATED_BINDING_DUPLICATE` (S3-ENV round 2) uncatalogued; added to
`error_codes.json` (FINDING). `GENERATED_VALUE_CONFLICT` and `DUPLICATE_QUANTITY_BINDING` were already catalogued. The
cross-feature test now also asserts that the merged reference inverter (entered values at `l_out`, read-through core
facts at `l_out` and `l_core_1…3`, generated PF and T_amb) gives no `DUPLICATE_QUANTITY_BINDING`, `GENERATED_BINDING_*`
or `GENERATED_VALUE_CONFLICT` finding. ENV's merge refusal (`merge_clash`) applies only when two nets merge; the
inductor and candidate positions are design objects and never merge, and the entered-value duplicate check compares
other bindable kinds at overlapping locations, which these objects do not share.

Checks on the round-2 head: ruff (CI scope) clean; OpenAPI up to date (no change needed); `tests/contracts` +
`test_s3int_api.py` 386 passed, 1 xfailed; full suite on `18cfa9d` (nice): **3025 passed, 267 skipped, 1 xfailed** (OI-140) in 1600 s, exit 0. No golden or replay hash changed; no test
expectation of an earlier task was edited.
