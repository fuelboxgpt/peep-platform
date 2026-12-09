# Review — S3-COMP — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Claude Opus 5.5), no part in the authoring; task review per DR-061; 2026-12-09 |
| Reviewed branch / commit | `task/S3-COMP` at `33636a5` (fix commit `2892d15`, reviewed as `git diff f7f9e8b..2892d15`; merge of `task/S3-PLAN` `ef1e149`, which contains S2-ST `3e094c1`) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-COMP/REVIEW_claude_S3COMP_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (C-01…C-16), `TASK_PACKET.md` (merge diff); `docs/adr/DR-066.md`; `git diff f7f9e8b..2892d15` (all of `src/`, `migrations/`, `packages/fixtures/params.core@1.4.0.json`, `packages/components/fixture_devices.json`, `contracts/openapi`, the two S3-COMP test files); merge `33636a5` against a recomputed `git merge-tree 2892d15 ef1e149`; `docs/architecture/registers/register_data.py` (OI-063, OI-074…081 at `3e094c1`, `ef1e149`, `2892d15`, `33636a5`), `T_governance.md` OI-079, `Open_issues.csv`; `src/peep/components/{ports,service,curves,fixtures,vocabulary}.py`; `src/peep/analysis/{read_through,runs,rule_instances}.py`; `src/peep/parameters/{definitions,revision_port}.py`; `src/peep/revision/{lockfile,service}.py` (diff); `migrations/sql/0016_s3_components.sql`, `migrations/versions/0016_s3_components.py`, `0014_s2_stage_review.py` |
| Outcome | **ACCEPT** — every round-1 MAJOR finding is closed and verified through HTTP and PostgreSQL. Four new MINOR findings and two OBSERVATIONs are below (PR-S3COMP-017…022). None of them is MAJOR. |

## Summary in plain words

The three blocking problems from round 1 are fixed, and I checked each one by trying to reproduce it:

- **FIXTURE data cannot be approved.** The loader now refuses a manufacturer called `FIXTURE-MFR` that is not marked
  FIXTURE. A fully verified FIXTURE device is refused at approval.
- **Ambiguous values are no longer chosen silently.** If a part has several ESR values, the run reports
  MISSING_COMPONENT_DATA and lists all of them. A declared designator (R_th,jc MAX) is read correctly.
- **A deleted pinned component revision is now detected.** Replay gives 409 INTEGRITY_FAILURE, quarantines the revision
  and writes one security event.

Round 1 had 19 planted defects. Of these, 18 are now caught. The one that survives (M06) cannot be seen from the API,
because the new database trigger gives the same refusal. Of 21 new defects I planted against the fixes, 16 are caught.
The merge of S3-PLAN is clean: open-item numbers do not collide, and old revisions still verify and replay with the
same hashes after the upgrade to 0016.

What is left is small:

- A user with direct SQL access as the component module can still create a *non*-FIXTURE copy of a FIXTURE part and
  approve it, because the database does not make child rows inherit the FIXTURE flag (PR-S3COMP-017).
- `ports.curve`, which S3-LOSS will use, cannot choose between a TYP curve and a MAX curve and has no test
  (PR-S3COMP-018).
- One error branch in the read-through would crash instead of reporting a finding (PR-S3COMP-019).
- A few new checks have no test (PR-S3COMP-020).

## Validation runs (quoted)

All runs used `PEEP_TEST_DSN="host=/tmp/pg5554 port=5554 user=postgres dbname=postgres"`, `PEEP_REQUIRE_DB=1`, on an
exported copy of `33636a5` in `/tmp/s3comp-r2/` (the worktree itself was not touched except for this file). Each
pytest session creates its own database.

**V1. Full suite, run once at low priority** (`nice -n 10 python3 -m pytest -q -p no:cacheprovider`):

```
2616 passed, 267 skipped in 619.76s (0:10:19)
```

This is 2,615 + 1 against the author's last run: the failing S2-ST constant now passes. Nothing fails and nothing new
is skipped.

**V2. Lint and OpenAPI drift:**

```
$ ruff check src tests migrations tools spikes
All checks passed!
$ PYTHONPATH=src python3 -m peep.api.openapi --check
openapi: up to date
```

**V3. Round-1 probes, rerun unchanged** (`tests/db/test_zz_review_probes.py`, copied from round 1): `1 failed, 17 passed
in 44.45s`. The one failure is the round-1 FIXTURE probe. It fails *because the fix works*: the loader raises
`STATUS_NOT_PERMITTED: manufacturer FIXTURE-MFR exists and is not marked FIXTURE; the FIXTURE devices are never loaded
under it`. The other outputs:

```
ISOLATION {'list_mfr': 200, 'list_comp': 200, 'find': 404, ... 'cross_assign': 404}      (unchanged; no leak)
TAMPER rev_delete (409, 'LOCKFILE_INTEGRITY_FAILURE', 1, ['... section D sys/inverter[1]/leg[A]/S_hi: pinned component
       revision ff84a56d-… no longer exists (content hash 96696192…); …'])
TAMPER curve / assign_mult / pin_mult / pin_delete / recreate / fact_insert / approval (fixture flag cleared):
       409 LOCKFILE_INTEGRITY_FAILURE, 1 SECURITY event each
TAMPER recreate_same (201, 'REPRODUCED', 0)      TAMPER review_status (201, 'REPRODUCED', 0)   (both by design)
AMBIGUOUS ESR READ {'status': 'MISSING_COMPONENT_DATA'} {... 'designator': None, 'fact': 'esr', ...}
FINDINGS ['MISSING_COMPONENT_DATA: pos.cap_bank.esr@sys/dclink[1]/cap_bank: TEST-MFR:FIXCAPAMB#A has 3 facts that match
       esr and the definition does not say which one to read: esr MAX = 0.045 ohm at f = 10000 Hz; esr TYP = 0.03 ohm at
       f = 10000 Hz; esr TYP = 0.06 ohm at f = 100 Hz', '… p_esr …: MISSING_COMPONENT_DATA (upstream …)']
ENTRY value_string (422 REQ_SCHEMA_INVALID), value_bool (422), value_huge 1e308 kV (422 REQ_SCHEMA_INVALID),
       negative_rth (422 PARAM_RANGE_VIOLATION), nan_raw / inf_raw (422)
CURVE ENTRY dup (422), bad_uncertainty "big" (422), …
EVAL extra axis T_j on a 1-axis curve → 422 "T_j is neither an axis nor a condition of the curve"
EVAL 150 A → 0.02 J OK; 250 A / −1 A → OUT_OF_MODEL_RANGE, no value; LOG 316.2 Hz → 0.0500000000005 Ω; LINEAR 250 A →
       0.04 J flagged          (hand values as in round 1 R8)
OVERFLOW 422 "value: v_block_rated is not finite in V"
SQL {... 'verified_by_sql': 'ALLOWED', 'approve_by_sql': 'ALLOWED', ...}
```

The round-1 SQL probe still shows `approve_by_sql: ALLOWED`. This is expected: the same probe first inserts a forged
VERIFIED review for the only fact, so the new trigger finds every fact verified. That the forged review is accepted is
now stated in DR-066 item 4 and RC-095. See V4 (a)–(c) for the trigger itself.

**V4. New probes as the module role `peep_wp6` through the app login** (`tests/db/test_zz_r2_probes.py`):

```
a_approve_no_review            PortError STATUS_NOT_PERMITTED: … has facts or curves that are not verified
b_latest_review_required       PortError STATUS_NOT_PERMITTED   (VERIFIED, then REVIEW_REQUIRED: the latest record counts)
c_all_verified_by_sql          ALLOWED                          (human check is service-only; as DR-066 item 4 says)
d1_clear_fixture_flag          PortError COMPONENT_REVISION_LOCKED: the identity of a component revision cannot change
d2_approve_fixture             PortError STATUS_NOT_PERMITTED   (and the fixture CHECK behind it)
e1_insert_nonfixture_rev_of_fixture_component   ALLOWED
e2_copy_fixture_fact           ALLOWED
e3_lock (arbitrary content_hash 'bbbb…')        ALLOWED
e4_review                      ALLOWED
e5_approve                     ALLOWED
e6_api_view                    (False, 'APPROVED_FOR_DESIGN', [('v_block_rated', 1200.0, 'VERIFIED_FROM_DATASHEET')])
f_nonfixture_component_under_fixture_mfr        ALLOWED
g_insert_approved_locked       ALLOWED   (INSERT of a LOCKED, APPROVED row: the approval trigger runs on UPDATE only)
```

(PR-S3COMP-017.)

FIXTURE paths through the API and the loader:

```
R2FIX approve_fully_verified_fixture (422, 'STATUS_NOT_PERMITTED')   every fact and curve VERIFIED first
R2FIX api_new_rev_of_fixture_component_flag True                       a new revision of a FIXTURE component stays FIXTURE
R2FIX loader_twice ('PortError', 'RESOURCE_EXISTS: FIXTURE-MFR FIX-IGBTMOD-1200-300 … exists')
```

**V5. `ports.curve`: exactly one match** (the curves were entered through HTTP; the port was called as `peep_wp6`; each
result is shown as (conditions of the returned curve, number of candidates)):

```
none                       (None, 0)
one                        ({'V_CE': 600 V}, 1)
one_cond_match             ({'V_CE': 600 V}, 1)
one_cond_other (300 V)     (None, 0)
two_no_cond                (None, 2)        two curves at V_CE 600 V and 300 V, no condition asked: no choice made
two_cond_600               ({'V_CE': 600 V}, 1)
typ_max_same_cond          (None, 2)        a TYP and a MAX curve of one key: never selectable (no designator argument)
k_entered_query_degC_125   ({'T_j': 125 degC}, 1)   398.15 K at entry matches 125 °C exactly after conversion
curve_signature            (c, revision_id, key, conditions=None) -> dict | None
```

The exactly-one rule holds. The gap is the missing designator argument (PR-S3COMP-018).

**V6. Read-through unit branch** (direct call, no database):

```
_value({'fact':'v_block_rated'}, info(fact 1200 V), 1, 'V') -> (1200.0, None)
_value({'fact':'v_block_rated'}, info(fact 1200 V), 1, 'A') -> RAISES IndexError list index out of range
```

(PR-S3COMP-019.)

**V7. Migration 0016 on 0014 data written by the S3-PLAN tip, and replay after the merge.** A new database was
filled by the code of `ef1e149` (head 0014): one S2-REL frozen revision with a run and one S3-PLAN frozen chain, each
replayed (REPRODUCED; S2-REL replay output hash `d3ee9764…`, the same value as the round-1 seed made by `0c9d556`).
The merged tree then ran `alembic upgrade head` and verified and replayed both revisions through
`RevisionServiceImpl`:

```
alembic 0016
ci origins [('ALLOCATION', 1)]
d131a384 verify True True True True True True | replay REPRODUCED | same run hashes: True
86aa30fd verify True True True True True True | replay REPRODUCED | same run hashes: True
d131a384 content_hash unchanged: True
86aa30fd content_hash unchanged: True
comp approval trigger present: True
```

The S2 golden hash and the S3-PLAN chain replay are unchanged. Migration chain: `0014` (down 0013) → `0016` (down
0014); no `0015` file exists.

**V8. Planted defects.** Each defect was planted alone in the scratch copy, then `tests/db/test_s3comp_api.py` and
`tests/analysis/test_s3comp_curves.py` were run with `-x`. Afterwards `diff -rq` against a pristine copy showed no
difference.

Round-1 set, re-planted with the same patterns. Every pattern is still unique.

| ID | Defect | Result | Failing test |
|---|---|---|---|
| M01 | LOG axis interpolated in x | caught | `test_log_axis_interpolates_in_log_coordinates` |
| M02 | duplicate axis points accepted | caught (was missed) | `test_malformed_curves_are_refused[…1]` |
| M03 | CLAMP extrapolates | caught | curve API test |
| M04 | below-grid point not out of range | caught | `test_outside_the_grid…[point1]` |
| M05 | CHARACTERIZED without evidence | caught | lifecycle test |
| M06 | service approves without verified facts | **survives: equivalent at the API** — the new trigger raises the same STATUS_NOT_PERMITTED | — |
| M07 | component If-Match ignored | caught | immutability/ETag test |
| M08 | no lock trigger on `comp.curve` | caught (was missed) | curve API test |
| M09 | SUM ignored | caught | read-through test |
| M10 | section D multiplicity 1 | caught | assignment test |
| M12 | curves outside the content hash | caught (was missed) | `test_replay_quarantines…[curve]` |
| M13 | P1 ignores D multiplicity | caught | section D test |
| M14 | OPEN revision assignable | caught | assignment test |
| M15 | switch role accepts DIODE | caught (was missed) | assignment test |
| M16 | rule-instance If-Match ignored | caught (was missed) | six-switch test |
| M17 | unassign leaves D pin | caught (was missed) | assignment test |
| M18 | SERVICE actor may review | caught (was missed) | lifecycle test |
| M19 | service approves FIXTURE | caught | lifecycle test |
| M20 | missing fact UNKNOWN | caught | read-through test |

New defects against the fixes:

| ID | Defect | Result | Failing test |
|---|---|---|---|
| N01 | loader keeps a non-FIXTURE manufacturer (001) | caught | `test_the_fixture_loader_refuses_a_manufacturer_not_marked_fixture` |
| N02 | loader's post-lock FIXTURE assertion removed | survives — unreachable while N01's check stands (defence in depth) | — |
| N03 | several matching facts: first read (002) | caught | `test_read_through_reads_the_declared_designator…` |
| N04 | declared designator ignored | caught | same |
| N05 | declared `conditions` ignored in `fact_candidates` | **missed** | — |
| N06 | deleted pinned revision → 404 again (003) | caught | `test_replay_quarantines…[revision deleted]` |
| N07 | approval trigger removed (006) | caught | lifecycle test |
| N08 | approval trigger reads the *oldest* review instead of the latest | **missed** | — |
| N09 | condition/axis finiteness after conversion removed (005) | caught | facts test |
| N10 | fact finiteness after conversion removed (005) | caught | facts test |
| N11 | curve-value finiteness after conversion removed (005) | caught | curve API test |
| N12 | uncertainty not validated (011) | caught | `test_malformed_curves_are_refused[…2]` |
| N13 | unknown point coordinate accepted (011) | caught | curve API test |
| N14 | other value of a recorded condition answered (011) | caught | curve API test |
| N15 | `parent` / `net:` binds not refused (010) | caught | `test_binds_that_runs_do_not_resolve_fail_the_run[parent]` |
| N16 | `FactIn.value: float` again (013) | caught | facts test |
| N17 | negative ratings accepted (013) | caught | facts test |
| N18 | `ports.curve` returns the first of several | **missed** (no test of `ports.curve`) | — |
| N19 | `pos.switch.r_th_jc` designator MAX removed | caught | `test_read_through_reads_the_declared_designator…` |
| N20 | `pos.switch.t_j_max` reads TYP instead of MAX | **missed** (the T_j,max case expects MISSING, which TYP also gives) | — |
| N21 | `pos.switch.v_block_rated` reads MIN | caught | six-switch test |

Result: 18 of 19 round-1 defects caught, and the survivor M06 is equivalent at the API. 16 of 21 new defects caught.
N02 is unreachable. N05, N08, N18 and N20 are real test gaps (PR-S3COMP-020).

## Closure of the round-1 findings

| ID | Severity | Closure | Evidence |
|---|---|---|---|
| PR-S3COMP-001 | MAJOR | VERIFIED_CLOSED | V3: the loader refuses a non-FIXTURE `FIXTURE-MFR`; V4: a fully verified FIXTURE device → 422; clearing the revision's fixture flag by SQL → refused; a new revision of a FIXTURE component through the API stays FIXTURE; N01 caught. Residual database-level gap (a new non-FIXTURE row under a FIXTURE parent, by direct SQL only): PR-S3COMP-017 |
| PR-S3COMP-002 | MAJOR | VERIFIED_CLOSED | V3: three ESR facts → MISSING_COMPONENT_DATA, finding lists all three with conditions; designator MAX read when TYP and MAX exist (author test, N04 and N19 caught); DR-066 item 8 states the rule. Test gaps on `conditions` and on t_j_max: PR-S3COMP-020 |
| PR-S3COMP-003 | MAJOR | VERIFIED_CLOSED | V3 `rev_delete`: 409 LOCKFILE_INTEGRITY_FAILURE, 1 SECURITY event; author test asserts the INTEGRITY_FAILURE report and quarantine; N06 caught. Message formatting: PR-S3COMP-022 |
| PR-S3COMP-004 | MINOR | VERIFIED_CLOSED | V8: all seven round-1 survivors (M02, M08, M12, M15, M16, M17, M18) are now caught |
| PR-S3COMP-005 | MINOR | VERIFIED_CLOSED | V3: 1e308 kV → 422; N09, N10, N11 caught |
| PR-S3COMP-006 | MINOR | VERIFIED_CLOSED | V4 (a), (b): trigger refuses approval with an unverified fact, and reads the latest review; (c) a forged VERIFIED record is still accepted, which DR-066 item 4 / RC-095 now state. N07 caught; N08 missed (PR-S3COMP-020). INSERT of an already approved row bypasses the trigger (PR-S3COMP-017) |
| PR-S3COMP-007 | MINOR | VERIFIED_CLOSED | every author-chosen rating now says "FIXTURE, author-chosen: …" with its reason. `c_tolerance` and `t_op_max` say only "FIXTURE, author-chosen" (no reason; acceptable) |
| PR-S3COMP-008 | MINOR | VERIFIED_CLOSED | OI-063 row names `inv.vsi2l.stage.k_v_block` (params.core 1.4.0, 0 < k_v ≤ 1, C-12) and what remains (`rules.derating`, TC-04) |
| PR-S3COMP-009 | MINOR | VERIFIED_CLOSED | DR-066 item 7 records the section A side effect and why unassign leaves it |
| PR-S3COMP-010 | MINOR | VERIFIED_CLOSED | `_bad_port` refuses anything but `self`, `port:`, `child:`; N15 caught; no shipped method package uses another bind (census: 31 `port`, 36 `self`; the 3 `stage` binds are TC-03 rule expressions, not method manifests) |
| PR-S3COMP-011 | MINOR | VERIFIED_CLOSED | V3: uncertainty "big" → 422; T_j on a curve without that axis → 422; N12–N14 caught |
| PR-S3COMP-012 | OBSERVATION | VERIFIED_CLOSED | owner card C-16 |
| PR-S3COMP-013 | OBSERVATION | VERIFIED_CLOSED | V3: "1", true → 422; R_th,jc −0.1 → PARAM_RANGE_VIOLATION; N16, N17 caught |
| PR-S3COMP-014 | OBSERVATION | DEFERRED (accepted) | the deferral is fair, but it is recorded only in RESPONSE_r1 (PR-S3COMP-021) |
| PR-S3COMP-015 | OBSERVATION | DEFERRED (accepted) | fair: a LOCKED library row cannot change without bypassing triggers, and P1 and replay recompute the hash (V3 tamper rows) |
| PR-S3COMP-016 | OBSERVATION | no change (agreed) | V3 `review_status` REPRODUCED, consistent with RC-095 |

## Merge of `task/S3-PLAN` into `task/S3-COMP`

- **Conflict resolution.** I recomputed the merge with `git merge-tree --write-tree 2892d15 ef1e149`. Git reports
  conflicts only in the registers (`register_data.py`, the three CSVs, the XLSX, `T_governance.md`,
  `Y_appendix_A.md`) and in `src/peep/parameters/revision_port.py`. The merged `revision_port.py` keeps both appended
  functions: S2-ST/S3-PLAN `lock_stages` and S3-COMP `read_through_definitions`. Comparing the auto-merge tree with
  `33636a5` shows only these other edits beyond the conflicts: the `ports.curve` exactly-one change, the
  `NEWEST_CORE = "1.4.0"` constant in `tests/db/test_s2st_api.py` (needed now that 1.4.0 is published), and text in
  `DECISIONS.md` C-09, `TASK_PACKET.md` and `RESPONSE_r1.md`. All are stated in the merge commit message. Nothing was
  dropped from the auto-merged files `analysis/runs.py`, `analysis/revision_port.py`, `revision/lockfile.py` and
  `revision/service.py`: they equal the auto-merge.
- **OI numbering.** At `33636a5`: OI-074 and OI-075 have the S2-ST text, identical to `3e094c1`; OI-076…079 are
  S3-COMP's; OI-080 and OI-081 are S3-PLAN's, identical to `ef1e149`. No duplicate OI, RC or DR ids. The only leftover
  old reference (C-09) now names OI-080. The OI-079 row is CLOSED in its status column, but its description and action
  columns still describe the reserved 0015 (PR-S3COMP-022).
- **Hashes and replay.** V7: the S2-REL replay hash is unchanged since `0c9d556`, and both the S2-REL revision and the
  S3-PLAN chain verify and replay with the same run and content hashes after the upgrade.
- **Migration.** `0016` has down_revision `0014`; there is no `0015`. The header and OI-079 say so.

## `ports.curve` (for S3-LOSS)

V5 shows that `curve()` returns a document only when exactly one curve matches, never the first of several. Three
gaps for its first caller (PR-S3COMP-018):

1. Entry accepts a TYP curve and a MAX curve under one key and conditions, because the conditions hash includes the
   designator. `curve()` has no designator argument, so it can never select either of them.
2. `None` means both "no curve" and "several curves"; the caller must call `curve_candidates` again to tell which.
3. Nothing tests it. N18 (return the first of several) survives the whole suite.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3COMP-017 | MINOR | `migrations/sql/0016_s3_components.sql` (`comp.component`, `comp.datasheet`, `comp.component_revision` FKs; `tr_guard` is `BEFORE UPDATE OR DELETE` only) | The FIXTURE flag is inherited by the service, not by the database. As `peep_wp6`, the app login can: insert a non-FIXTURE component under the FIXTURE manufacturer; insert a non-FIXTURE revision of a FIXTURE component; copy FIXTURE facts into it; lock it with any content hash; verify and approve it. The API then shows `fixture: false, APPROVED_FOR_DESIGN`. Separately, an INSERT of a row that is already LOCKED and APPROVED never runs the approval trigger, so "approval is refused by a database trigger" (DR-066 item 4) holds for UPDATE only. Not MAJOR: it needs direct SQL as the module role, which DR-066 item 4 already says the database trusts. The same values can also be typed through the API under a manufacturer that is not FIXTURE. | V4 e1–e6, f, g | (1) Make the flag part of the keys. Add `UNIQUE (tenant_id, id, fixture)` on `comp.manufacturer` and `comp.component`. Make `comp.component (tenant_id, manufacturer_id, fixture)` reference the manufacturer, and `comp.datasheet` / `comp.component_revision (tenant_id, component_id, fixture)` reference the component. (2) Add `BEFORE INSERT` to the revision guard: a new row must have `state = 'OPEN'`, `approval = 'NONE'`, `content_hash IS NULL`, `version = 1`. (0016 is not yet on main, so edit it in place, as round 1 did.) (3) Add a DB test as `peep_wp6` for each refused insert (e1, f, g). (4) Extend DR-066 item 4 to say that FIXTURE inheritance and the OPEN-at-insert rule are enforced in the database. | (001, 006) | NEW |
| PR-S3COMP-018 | MINOR | `src/peep/components/ports.py` `curve_candidates`, `curve` | The exactly-one rule holds (V5), but the port cannot serve its intended caller fully. A TYP and a MAX curve of one key and conditions are both accepted at entry and can never be selected (no designator argument). `None` does not distinguish missing from ambiguous. The port has no test (N18 missed). | V5 `typ_max_same_cond (None, 2)`; V8 N18 | Add `designator: str \| None = None` to both functions, filtering on `document["designator"]`. Have `curve()` return the single document or report why not, for example by raising a PortError MISSING_COMPONENT_DATA whose details list the candidates, so S3-LOSS can write the finding. Add a DB test for 0, 1 and 2 matches, a selecting condition and a selecting designator. State in DR-066 item 8 that curves follow the same rule as facts. | (002 sweep) | NEW |
| PR-S3COMP-019 | MINOR | `src/peep/analysis/read_through.py` `_value`, `except UnitError` branch | Left over from the 002 change: `found` is now a list of facts, but the message still uses `found[1]`. With one matching fact whose unit does not convert, the run crashes with IndexError instead of binding MISSING_COMPONENT_DATA. Today publication checks the dimension of each read-through definition (`definitions.py`), so the branch is reached only if a stored fact's unit and a definition's unit drift apart. | V6 | Use `found[0].unit` in the message. Add a unit test that calls `_value` with a definition unit of another dimension and expects `(None, "… does not convert …")`. | (002) | NEW |
| PR-S3COMP-020 | MINOR | `tests/db/test_s3comp_api.py` | Four planted defects against the fixes survive: N05 (declared `conditions` ignored), N08 (trigger reads the oldest review), N18 (`ports.curve` first of several, see 018), N20 (`t_j_max` read as TYP). The author's T_j,max case expects MISSING, which TYP also gives, so it does not prove that MAX is read. | V8 | (a) SQL test as `peep_wp6`: VERIFIED, then REVIEW_REQUIRED on one fact → approval UPDATE refused (V4 b). (b) Read-through test with a test PARAMETER package declaring `conditions` (for example ESR at f = 10 kHz): with ESR at 100 Hz and 10 kHz, the 10 kHz value is read. (c) Positive T_j,max test: TYP 150 °C and MAX 175 °C → 175 °C read. (d) The `ports.curve` test of 018. M06 and N02 need no test: they are equivalent or unreachable. | (004) | NEW |
| PR-S3COMP-021 | OBSERVATION | `RESPONSE_r1.md` rows 014, 015; `register_data.py` | The two deferrals are fair, but they are recorded only in the response. 014 is a standing departure from the CLAUDE.md module rule (WP5 reads `wp4a.topology_revision` in `rule_instances._rule` and `runs.coverage`). A deferral that lives only in a review response is easily lost. | grep of the register: no row | Add one open item (for example OI-082) for "WP5 reads WP4A topology constraints directly; a WP4A port is to replace both reads", with owner WP4A and gate S3. Optionally add a note on 015 to OI-076's neighbourhood or to the S3-IMP packet. | (014, 015) | NEW |
| PR-S3COMP-022 | OBSERVATION | `revision/lockfile.py` `section_d`; register OI-079 | (a) For a deleted pinned revision, `details.mismatches` is one string with a doubled prefix: `"LOCKFILE_INTEGRITY_FAILURE: LOCKFILE_INTEGRITY_FAILURE: section D …; section D …"`. The other tamper cases give one list item per path. (b) The OI-079 row is CLOSED, but its description and action columns still say "0015 is reserved … set 0016's down_revision to 0015". | V3 `rev_delete`; register row | (a) Where `verify_lockfile` / `replay` re-wrap the PortError, pass `e.details["mismatches"]` through as the list. (b) Reword the OI-079 description to match the closure. Optional. | — | NEW |

## Acceptance-criteria check (changes from round 1 only)

| AC | Status | Note |
|---|---|---|
| 3 H.3 lifecycle, never FIXTURE | MET | every API and loader path refused (V3, V4); database-level inheritance: PR-S3COMP-017 (MINOR) |
| 8 Replay verifies D | MET | deletion of the pinned revision now quarantines with a security event |
| 9 Read-through | MET | no silent choice; declared designators read; test gaps PR-S3COMP-020 |
| 11 FIXTURE devices | MET | author choices labelled |
| 12 pytest, ruff, OpenAPI, old runs replay | MET | V1, V2, V7 |

The other ACs are unchanged from round 1 (MET).

## Owner questions C-15, C-16 and the deferred observations: are they fairly stated?

- **C-15 (which value is read).** Fair. The options, the built choice and the risk of option (b) are stated
  correctly, and ESR is honestly left open. One consequence is missing and should be added: with (a), a datasheet that
  gives R_th,jc only as TYP (common) gives MISSING_COMPONENT_DATA until someone enters a MAX value or the owner
  chooses otherwise.
- **C-16 (summed parallel current ratings).** Fair. It says "perfect sharing" and names `rules.derating` as the place
  for a paralleling derating. It could say plainly that (a) is optimistic, that is, not conservative.
- **014 / 015.** The reasons for deferring are accurate (V3; code reading). They should be put in the register
  (PR-S3COMP-021).

## Validation-claims check

RESPONSE_r1 states that each new test fails without its fix. My re-plants agree for every fix I mutated (N01, N03,
N04, N06, N07, N09–N17, N19). The claim "the reviewer's seven missed mutants now fail" is confirmed (V8). The author's
full-suite figure for the merged tree, 2615 passed / 1 failed (constant since fixed) / 267 skipped, is consistent
with V1 (2616 passed / 267 skipped).

## Items the reviewer could not verify

- An AI actor over HTTP (the local API has one human user): checked at the service and the database CHECK only, as
  in round 1.
- Concurrency (a fact entered while another session locks the revision, or a review while approving): code reading
  only (`FOR UPDATE` / `FOR SHARE`).
- `ports.curve` with a real S3-LOSS caller: no caller exists yet. Only the port itself was exercised (V5).

## Decisions the reviewer believes need the owner

- **C-15** (with the TYP-only R_th,jc consequence added) and **C-16**, as stated in `DECISIONS.md`.
- **Q4 of round 1, narrowed (PR-S3COMP-017):** should "FIXTURE" be enforced as an inherited property in the database
  (recommended, cheap), or is the service and loader check enough?
- C-01…C-14 remain open as listed in `DECISIONS.md`.
