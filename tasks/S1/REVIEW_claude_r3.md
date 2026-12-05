# Pre-review (step 6a) — S1-R — round 3 (confirmation)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (step 6a; did not see the authoring work) |
| Date | 2026-12-06 |
| Reviewed branch / commit | `task/S1-R` / **`c965ef1`** (final state), fresh clone in `/tmp/peep-r3`. Reviewed in two steps: round-2 fixes `d38c058..6afd243`, then the owner-decision commit `6afd243..c965ef1`. All results below hold at `c965ef1`. |
| Inputs read | `CLAUDE.md`; `tasks/README.md` (review process, 5-point self-check); `tasks/S1/DECISIONS.md` (incl. the "Round 2" section); `tasks/S1/REVIEW_claude_r2.md`; `tasks/S1/RESULT_r2.md` (both versions); `tasks/HANDOFF.md`; `docs/adr/DR-048.md`, `DR-049.md`; the DR-048/DR-049 rows in `register_data.py`, `T_governance.md` and `PEEP_Registers.xlsx`; `migrations/sql/0006_s1_rework.sql`, `0007_module_ports.sql`, `versions/0007_module_ports.py`; the trigger functions in `0001`; `src/peep/design_model/{structure,revision_port,validation,element_port}.py`; `src/peep/revision/{service,content,state_port}.py`; `src/peep/parameters/{service,revision_port,configuration}.py`; `src/peep/db/session.py` (`as_module`); new and changed tests in `tests/db/test_s1_rework.py`, `test_revision.py`, `test_parameters.py`, `test_structure.py` |
| Verdict | **REWORK_REQUIRED** (narrow: four MINOR findings, no MAJOR; see Outcome) |

## Validation run

- At `6afd243`: `pytest -q` (DB required) **682 passed**. At `c965ef1`: **702 passed** (60 s, PostgreSQL 16). Both match the author's claims. `ruff check src tests migrations` is clean at both commits.
- I reverted each fix in my clone, ran the test that is said to prove it, then restored the fix with `git checkout`:

| Fix reverted | Test that should fail | Result |
|---|---|---|
| PR-S1-101: markers put back into `serialise` (the `d38c058` query) | `test_d006_net_names_owners_aliases_and_hashes_do_not_depend_on_binding_order` | Fails |
| PR-S1-102: the `_refresh_connection_findings` call in `bind_ports` removed | `test_102_binding_clears_the_stored_unbound_port_findings…` | Fails |
| PR-S1-103: `_replay_only("instantiate")` removed | `test_103_pinned_ids_are_refused…` | Fails (PATH_NOT_FOUND instead of FORBIDDEN) |
| PR-S1-103: topology match check removed (back to `WHERE r.id = %s`) | `test_103_…` | Fails (DID NOT RAISE) |
| PR-S1-103/106: `_replay_only("create_system_root")`, the root-type match and the root-type pin all removed | any test | **Nothing fails** (365 DB tests at `6afd243`, **385 at `c965ef1`**). See PR-S1-203 |
| PR-S1-106: topology pin ignored in `instantiate` (`if False:`) | `test_106_verification_replays_the_pinned_topology…` | Fails |
| Obs. 107: `COPY_ATTEMPTS = 1` | `test_013_a_…` (both cases) | Both fail |
| PR-S1-104: `0007_module_ports.sql` emptied (`SELECT 1`) | `test_004_…` (18 new 0007 cases) | 18 fail |
| Gate ports (N-96): the coverage clause removed from the PORT_UNBOUND query | `test_n96_position_gate_ports…` | Fails |

## Closure of round-2 items (state at `c965ef1`)

| ID | Closure | Evidence |
|---|---|---|
| PR-S1-101 (MAJOR) | **CLOSED** (N-95 is now APPROVED by the owner) | `revision_port.py:138-143` leaves out markers. Marker ids are still in the id→path map, so a lookup of a marker id cannot fail. No CONTENT row refers to a marker: memberships never do, aliases and parameter values move to the kept net, and proposals are RECORD rows. Probe: in all 6 TRIANGLE orders, every marker path is an alias of its target net. The D-006 test fails when the fix is reverted. Remaining: the test comment "markers incl." (`test_revision.py:480`) is wrong (PR-S1-206). Copy verification no longer sees markers (PR-S1-204). Conflicting bindings are still order-dependent (PR-S1-202, which existed before). |
| PR-S1-102 (MINOR) | **PARTIALLY CLOSED** | Bound ports are no longer stored as PORT_UNBOUND, and the freeze P5 is clean (`test_102`, proved by revert). But the round-2 refresh brought in a new order dependence of stored CV-02 findings (PR-S1-201; it still reproduces at `c965ef1`). |
| PR-S1-103 (MINOR) | **PARTIALLY CLOSED** | `instantiate`: the guard and the key/variant/semver match are proved by `test_103`. `create_system_root`: the guard and the match are in the code but have no test (PR-S1-203). |
| PR-S1-104 (MINOR) | **CLOSED** (owner: "Fix now in S1"; one grant left over: PR-S1-208) | Code sweep at `c965ef1` (grep of `wpN.<table>` over `src/peep`): WP4A instance tables appear only in `design_model/*`, WP3 instance tables only in `parameters/*`, and `wp2.design_revision`/`lockfile*`/`freeze*` only in `revision/*`. WP3 uses `element_port` (`find_bindable`, `describe_bindable`, `location`, `element_paths`) and `state_port` under `as_module`. WP4A uses `state_port` (`structure.py` `_revision_state`). The only cross-module reads left are knowledge tables (`wp2.package_version`, `wp4a.*_def`, `topology_*`, `wp3.parameter_definition_version`), which DR-049 item 1 keeps. Grant inventory on a fresh database migrated to head (scratch DB, dropped afterwards): WP2/WP3/WP4A/WP5 hold SELECT on other modules' knowledge tables only, **except `peep_wp5` on `wp2.design_revision`** (PR-S1-208). 0007 breaks nothing that I could find: FK checks run with the owner's rights, and the trigger functions that read `wp2.design_revision` (`platform.tr6_tenant_consistency`, `platform.tr3_mutability`) are SECURITY DEFINER. RLS is keyed on the transaction's tenant setting, which a role switch does not change. Nested `as_module` (WP2→WP3→WP4A in `content.serialise`/`p4_findings`, and WP4A→WP3→WP4A in `recheck_quantity_overlaps`→`_location`) restores each previous role, and the freeze, verification replay and copy tests all pass with 0007 applied. |
| PR-S1-105 (MINOR) | **CLOSED** | See the status check below. |
| PR-S1-106 (MINOR) | **PARTIALLY CLOSED** | The topology pin is proved by `test_106` (public path `submit` → `verify_lockfile`, SYSTEM topology plus a tenant shadow). The root-type pin is not proved (PR-S1-203). |
| Obs. 107 | **CLOSED** (note: the conflict is simulated by monkeypatching `_copy` to raise `SerializationFailure`, which is enough to prove the loop) | `test_013_a` fails when the retry is removed. |
| Obs. 108 | **CLOSED** (documented) | 0006 header `:19-20`; HANDOFF §10. |
| Obs. 109 (E.8) | **CLOSED** (owner: "Yes, record refinement") | DR-049 item 3; register row. |
| Obs. 110 (decision times, GC-07) | **OPEN — waiting for the owner** (recorded honestly) | RESULT_r2 "Still waiting for the owner"; HANDOFF §4. The round-2 card in DECISIONS.md also says "time to be confirmed by the owner". |
| Obs. 111 | **ACCEPTED as is** | Reason given. At `c965ef1` each `_location` call also switches role twice, which makes the cost a little higher. |

## New findings

| ID | Severity | Location | Finding | Concrete failure scenario | Recommended correction |
|---|---|---|---|---|---|
| PR-S1-201 | MINOR | `structure.py` `bind_ports` → `_refresh_connection_findings`; `declare_not_connected` (refreshes no findings); `validate_structure` (refreshes only `sys`); `revision_port.open_findings` (P5 lists every stored ERROR/WARNING) | **The round-2 refresh makes stored stage-scope CV-02 findings depend on the order of NC declarations and bindings.** Instantiation stores 6 stage-scope CV-02 ERRORs for the inverter's `TH_CASE` terminals. They are recomputed only when a binding touches the stage, never by `declare_not_connected` or `validate_structure`. This is the same class as PR-S1-102. The sweep ("only CV-02, PORT_UNBOUND") missed `declare_not_connected`, the other writer that clears CV-02. | Probe (temporary test, removed; run at `6afd243` and at `c965ef1`). Same calls in two revisions: inverter + DC link, 6 `TH_CASE` NC declarations, binding `dclink[1]:DC_2W`–`inverter[1]:DC_IN`, `validate_structure`. **NC then bind** → 0 stored CV-02. **Bind then NC** → 6 stored CV-02 ERRORs ("…not declared NOT_CONNECTED") for terminals that are declared NC. The WP4A serialisations differ, so `content_hash` differs. The stale ERRORs go into the freeze P5 record. P3 passes, because only the `sys` scope is compared. | Refresh the affected stage in `declare_not_connected`, or recompute all stage scopes in `validate_structure`. Or store connection findings only in the `sys` scope. Add a test: the same final structure built in either order gives equal findings and an equal `serialise`. |
| PR-S1-202 | MINOR (existed before round 2; found while checking the claim "the whole serialisation does not depend on binding order") | `structure.py` `_unify` (kept net = smaller current path, and it keeps its own `domain_kind`/`expected_potential`/`isolation_group`; CV-03/CV-04 go to the `bind:` scope of whichever binding first joins the conflicting nets) | **When bindings join nets with conflicting domains or potentials, the content still depends on binding order.** The D-006 test fixture has no conflict. P1–P5 do not block on CV-03/CV-04, so a WORKING freeze of such a revision is possible. | Probe (FIXTURE packages already in the suite; run at both commits). `dclink[1]` = `dcl/2w_swapped`, `dclink[2]` = `dcl/2w_dual`, `dclink[3]` = `dcl/2w`. Bindings b1 = `dclink[2]:DC_2W`–`dclink[3]:DC_2W` and b2 = `dclink[2]:DC_2W_B`–`dclink[1]:DC_2W`. Order b1,b2: net `sys#pos[dclink-1-DC_2W]` is `DC_RAIL_POS`/`P`, and `bind:` findings exist for b2 only. Order b2,b1: the same net is `DC_RAIL_NEG`/`N`, and `bind:` findings exist for b1 and b2. `serialise` differs in `nets` and `structure_findings`. | Get a unified net's attributes from the set of its members by a deterministic rule (or mark them as conflicting). Leave the binding-time CV-03/CV-04 out of the content, or make them depend on the final binding set (the `sys` run already reports them without depending on order). Add a conflicting case to D-006. Or the owner rules that defective structures need not hash the same. |
| PR-S1-203 | MINOR | `structure.py` `create_system_root(_pinned_object_type_id=…)`; `tests/db/test_s1_rework.py` (`test_103`, `test_106`); self-check rule 3 | **The `create_system_root` half of the PR-S1-103 and PR-S1-106 fixes has no test.** Removing its FORBIDDEN guard, its key/package/version match and the use of the pinned root id in the replay leaves the whole DB suite green (385 at `c965ef1`). RESULT_r2 says the fixes were "checked by reverting" and lists "(key, variant, version / key, package, version)". | Without the guard, a normal caller can create the `sys` root from any visible object type id under another package's name. Without the pin, a tenant shadow of `sys.roots@1.0.0` would be replayed. No test catches either. | Extend `test_103` to `create_system_root` (FORBIDDEN on a normal service; PATH_NOT_FOUND on the replay for a mismatched or unknown id). Extend `test_106` with a tenant shadow of the root package. |
| PR-S1-207 | MINOR | `src/peep/design_model/validation.py` (PORT_UNBOUND query, N-96 clause); DR-049 item 4 | **The N-96 rule hides a required port when the enclosing port that "covers" it is itself `optional`.** The rule exempts a port when each of its terminals is a terminal of *any* port of an enclosing object, or on one net with one. It does not require that enclosing port to be required, that is, to be reported when unbound. The owner's choice was "per-position gate ports become optional, **no duplicate warnings**". That assumes the stage-level port is still reported. When the stage port is optional, the position warning is not a duplicate, and nothing is reported. | Probe (temporary test, removed). FIXTURE copy of `topo.inverters` (2.3.1, topology 1.2.1) whose only change is `optional: true` on the stage ports `GATE_HI` and `GATE_LO`. Instantiate with `F_S1`, then `validate_structure`. PORT_UNBOUND = `{sys/inverter[1]:AC_OUT, sys/inverter[1]:DC_IN, sys:AC_OUT}`, while all 6 position GATE ports (`…/leg[A..C]/S_hi:GATE`, `S_lo:GATE`) are required, unbound and connected to nothing outside the stage. No gate warning of any kind is left, so a RELEASE freeze's P6 would not list the unconnected gates. Before `c965ef1` the 6 position ports were reported. | Count only coverage by an enclosing port that is required (`NOT d.optional`), so an optional or missing stage port lets the position port be reported again. Add this case to `test_n96`. Put the refined wording to the owner with N-96 (still PROPOSED). |
| PR-S1-204 | OBSERVATION | `revision/service.py` copy verification (`path_sets` and `content_mod.serialise`) | Since N-95 neither check sees merged markers. A copy that lost or changed markers would pass. The copy code copies them, so this is a lost safety net, not a defect today. | Code reading. | Optionally compare the marker set (path → target path) in the copy verification. |
| PR-S1-205 | OBSERVATION — **resolved at `c965ef1`** | `DR-048.md` item 3 | At `6afd243`, DR-048 called the approved per-port `optional` flag a proposal. At `c965ef1`, N-90 is APPROVED and item 3 is accurate. | — | — |
| PR-S1-206 | OBSERVATION | `tests/db/test_revision.py:480`; `migrations/sql/0006_s1_rework.sql:44` | Two comments are out of date. The D-006 test says "the whole serialisation, markers incl." (markers are left out). 0006 still says "the details are proposal N-90, awaiting the owner", but N-90 is APPROVED at `c965ef1`. | Text cited. | Correct both comments (the 0006 change is comment-only). |
| PR-S1-208 | OBSERVATION | Grants at head (fresh database) | `peep_wp5` still holds SELECT on `wp2.design_revision`, an instance table. No WP5 code exists in `src/peep`. 0007 revoked the `lockfile*` grants from WP5 but not this one, so the 0007 sweep is one grant short. | `information_schema.role_table_grants` on a scratch database migrated to `0007` (dropped). | Revoke it in the next migration, or record WP5's planned consumer. Add it to `test_004`. |

## Status wording check (CLAUDE.md "nothing is APPROVED unless the owner approved it")

The owner's round-2 card, as transcribed in `tasks/S1/DECISIONS.md`, says: N-90…N-95 "Approve all"; gate ports "Stage level only"; PR-S1-104 "Fix now in S1"; E.8 "Yes, record refinement". The records match it:

- DR-048 marks items 1–6 and N-90…N-95 APPROVED (with the round-2 date and source). The register row, `T_governance.md` and `PEEP_Registers.xlsx` (checked with openpyxl) agree.
- DR-049 marks items 1–3 (module ports, stage-level gate ports, E.8 refinement) APPROVED. Item 4, **N-96** (the general coverage rule the author chose to apply "stage level only"), is PROPOSED. The register, RESULT_r2 ("Still waiting for the owner") and HANDOFF §4 all say the same. Marking it PROPOSED is correct, because the rule is wider than the owner's wording (it applies to any port) and its effect differs in the PR-S1-207 case.
- Nothing else is marked APPROVED without an owner answer. The only stale wording is the 0006 comment, which still calls N-90 pending (PR-S1-206).
- I cannot check that the card answers are transcribed correctly. I saw only the transcription, and the time is "to be confirmed".

## Checks on the `_pinned_*` guard (round-2 diff)

- I found no case where the guard breaks a legitimate replay. The replay builds the topology text and the root package reference from the database. The match queries have no tenant filter and no state filter, so pinned SYSTEM rows, tenant rows and withdrawn rows all match. Pinned refusals are `PortError`, and `_replay_hashes` reports them as `__error__`.
- On a normal service, an idempotent repeat returns the stored result before the guard runs. Nothing is written, so this bypasses nothing.

## Items the reviewer could not verify

- Whether the stage-scope refresh misses other codes a binding can change (CV-05, CV-10, CV-11, net paths renamed by a binding). On the bound R fixture, the stored stage-scope findings equal a fresh `run_checks` (probe), so I make no claim.
- Whether the N-96 rule can hide a port in other ways than PR-S1-207 (for example a nested non-gate port sharing a power net with a stage port). The fixture packages have no such port, so I could not build a case.
- A real SERIALIZABLE conflict between two connections.
- S1 Rev 0.2 §4.6/§4.9 (not in the repository). PR-S1-201 and PR-S1-202 are judged by the same order-independence standard that round 2 applied to PR-S1-101.
- The owner's question cards themselves; GitHub CI runs. 0006/0007 on a database that holds data, or under a non-superuser migration login (0007 changes grants only).

## Questions for the owner

1. **N-96 (PR-S1-207)**: should a position port be exempt only when the stage port that covers it is required? Without that, marking a stage's gate ports optional silences every gate warning.
2. **Content identity of defective structures (PR-S1-202)**: must the same conflicting bindings (rail short, domain clash) hash the same whatever the binding order?
3. **Stored stage-scope findings (PR-S1-201)**: should connection findings (CV-02, PORT_UNBOUND) be stored only in the `sys` scope? That removes the stale-finding class.
4. **WP5 grant (PR-S1-208)**: should `peep_wp5`'s SELECT on `wp2.design_revision` be revoked now, or is a WP5 consumer planned?
5. Still open: the decision times in DECISIONS.md and DCP-001, and the GC-07 record in `tasks/CL-03-06/DECISIONS.md`.

## Outcome

**REWORK_REQUIRED (narrow).** At `c965ef1` the round-2 MAJOR finding (PR-S1-101) is closed and N-95 is approved. PR-S1-104 is fixed as the owner chose: the code sweep finds no instance table read outside its owner module, 0007 is proved by 18 tests, and the freeze, copy and replay paths work through nested ports. PR-S1-105, the E.8 refinement and observations 107 and 108 are closed. The statuses match DECISIONS.md, and N-96 is correctly PROPOSED. Four MINOR defects remain, all small to fix:

- PR-S1-201: the round-2 refresh makes stored CV-02 findings and the content depend on operation order.
- PR-S1-202: conflicting bindings still make the content order-dependent (existed before round 2).
- PR-S1-203: the `create_system_root` half of the PR-S1-103/106 fixes is unproved.
- PR-S1-207: the N-96 rule silences required gate ports when the stage gate ports are optional.

This is round 3, the last under `tasks/README.md` step 9. The owner decides between a short fix pass and merging with these four items recorded as known issues.

## Reviewer housekeeping

- Temporary probe files (`tests/db/test_zz_probe_r3*.py`) were deleted. Every revert was restored with `git checkout`. At `c965ef1` the clone's working tree is clean apart from this file.
- The probes used the per-session test databases of `tests/db/conftest.py`, which are dropped at teardown. I created one scratch database for the grant inventory (`r3_grants_*`) and dropped it. The other `peep_test_*`, `peep_try` and `peep_entity_check` databases on the server existed before this review, and I left them alone.
- I did not commit or push anything, and did not touch `/home/claude/peep-platform`. No manufacturer data or standard values were used. The probe packages are FIXTURE copies of the suite's own fixtures.
