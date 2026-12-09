# Review — S3-COMP — DELIVERABLES — round 3

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Claude Opus 5.5), no part in the authoring; task review per DR-061; 2026-12-09 |
| Reviewed branch / commit | `task/S3-COMP` at `e5be6d3` (fixes reviewed as `git diff 4b06748..e5be6d3`) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-COMP/REVIEW_claude_S3COMP_r2.md` (017–022), `RESPONSE_r2.md`, `DECISIONS.md` (C-15…C-17 diff); `docs/adr/DR-066.md` (diff); `register_data.py` (OI-079, OI-095, OI-096 diff); `migrations/sql/0016_s3_components.sql`; `migrations/versions/0014_*.py`, `0016_*.py`; `src/peep/components/ports.py`; `src/peep/components/service.py` (`approve`); `src/peep/analysis/read_through.py`; `src/peep/revision/service.py` (diff); `tests/db/test_s3comp_api.py`, `tests/analysis/test_s3comp_curves.py` (diff); the 0016 blob on every `task/S3*` branch and on `main` |
| Outcome | **ACCEPT** — PR-S3COMP-017…022 are closed and verified. One new OBSERVATION (PR-S3COMP-023). No MAJOR finding. |

## Summary in plain words

All six round-2 findings are fixed, and I checked each one myself through SQL as the component module role, the HTTP
API and planted defects:

- The database now makes the FIXTURE flag pass from manufacturer to component to datasheet and revision. Every way
  I tried to make a non-FIXTURE copy of FIXTURE data, or the reverse, is refused by a foreign key. A component
  revision can no longer be inserted already locked or approved.
- `ports.curve` can now pick a TYP or a MAX curve, and it raises MISSING_COMPONENT_DATA when several curves match.
  Old calls (positional arguments) still work.
- The four planted defects that survived round 2 (N05, N08, N18, N20) are now caught by tests.
- Migration 0016 was edited in place. That is acceptable: no owner database has it (`main` stops at 0013), alembic
  still has one head, and a database filled at 0014 upgrades and replays with the same hashes.

One small thing is left. A revision with no facts and no curves can be locked and approved in one SQL UPDATE by the
module role (the API refuses to lock an empty revision). This is an OBSERVATION.

## Validation runs (quoted)

All runs: `PEEP_TEST_DSN="host=/tmp/pg5554 port=5554 user=postgres dbname=postgres"`, `PEEP_REQUIRE_DB=1`, on an
exported copy of `e5be6d3` in `/tmp/rev-mag/comp/` (the worktree was not touched except for this file). Afterwards
`diff -rq` against a fresh export showed only my three probe files.

**V1. New and changed author tests:**

```
$ pytest -q tests/db/test_s3comp_api.py tests/analysis/test_s3comp_curves.py
46 passed in 53.61s
```

The full suite was not rerun (author: 2,621 passed + 267 skipped).

**V2. Round-1 and round-2 probes rerun unchanged.** `test_zz_review_probes.py`: 16 passed, 2 failed. Both failures
are the fixes working: the loader refuses a non-FIXTURE `FIXTURE-MFR` (as in round 2), and the `approval` tamper
case, which clears a revision's FIXTURE flag as superuser, now fails with `ForeignKeyViolation …
component_revision_tenant_id_component_id_fixture_fkey`. Tamper rows (unchanged except `rev_delete`):

```
TAMPER rev_delete (409, 'LOCKFILE_INTEGRITY_FAILURE', 1, ['section D sys/inverter[1]/leg[A]/S_hi: pinned component
       revision 53ae… no longer exists (content hash 96696192…)', 'section D sys/inverter[1]/leg[A]/S_lo: …'])
TAMPER curve / assign_mult / pin_mult / pin_delete / recreate / fact_insert: 409 LOCKFILE_INTEGRITY_FAILURE, 1 event
TAMPER recreate_same (201, 'REPRODUCED', 0)   TAMPER review_status (201, 'REPRODUCED', 0)   (by design)
```

`rev_delete` now gives one list item per path, with no doubled prefix (022 a closed).

`test_zz_r2_probes.py`: the round-2 SQL probe stops at e1 because the insert is now refused (the later e2–e6 steps
need that row); the `ports.curve` probe stops at `two_no_cond` because `curve()` now raises instead of returning
None. Both are the intended new behaviour; I re-ran every case in V3 and V4.

**V3. PR-S3COMP-017, probed hard as `peep_wp6` through the app login** (`tests/db/test_zz_r3_probes.py`):

```
c1_nonfix_component_under_fix_mfr        ForeignKeyViolation component_tenant_id_manufacturer_id_fix…
c2_fix_component_under_nonfix_mfr        ForeignKeyViolation
c3_control_fix_under_fix                 ALLOWED
c4_control_nonfix_under_nonfix           ALLOWED
d1_nonfix_datasheet_of_fix_component     ForeignKeyViolation datasheet_tenant_id_component_id_fixtur…
d2_fix_datasheet_of_nonfix_component     ForeignKeyViolation
d3_control_fix_datasheet_of_fix          ALLOWED
r1_nonfix_rev_of_fix_component           ForeignKeyViolation component_revision_tenant_id_c…
r2_fix_rev_of_nonfix_component           ForeignKeyViolation
r3_control_fix_rev_of_fix / r4_control_nonfix_rev   ALLOWED
i1_insert_locked                         STATUS_NOT_PERMITTED: a component revision is created OPEN and unapproved at version 1
i2_insert_locked_approved                STATUS_NOT_PERMITTED
i3_insert_version2 / i4_insert_version0  STATUS_NOT_PERMITTED
i5_insert_open_with_hash                 STATUS_NOT_PERMITTED
i6_insert_approved_at_only               STATUS_NOT_PERMITTED
u1/u2 update revision fixture flag (both directions)   COMPONENT_REVISION_LOCKED: the identity … cannot change
u3/u4/u5 update component / manufacturer / datasheet flag   InsufficientPrivilege (insert-only tables)
u6 delete manufacturer                   InsufficientPrivilege
e1 OPEN empty revision → LOCKED + APPROVED in one UPDATE    ALLOWED      (PR-S3COMP-023)
e2 the same with one fact (no review possible while OPEN)   STATUS_NOT_PERMITTED … facts or curves that are not verified
```

Legitimate paths through HTTP still work:

```
api_nonfix_lock_review_approve       (200, 'APPROVED_FOR_DESIGN')
api_new_rev_of_fixture_component     datasheet 201, revision 201, revision fixture True
api_lock_empty_revision              (422, 'REQ_SCHEMA_INVALID')   "has no facts or curves to lock"
load_api (FIXTURE loader)            loads; the author test suite (V1) passes
```

**V4. PR-S3COMP-018: `ports.curve` keeps backward compatibility.** The curves were entered through HTTP; the port
was called as `peep_wp6`:

```
round1_positional_one       ('doc', 'TYP', {'V_CE': 600 V})       curve(c, rid, "e_one")
round1_positional_cond      ('doc', 'TYP', {'V_CE': 600 V})       curve(c, rid, "e_one", {V_CE: 600 V})
round1_positional_none      None
two_no_cond                 PortError MISSING_COMPONENT_DATA, 2 candidates
typ_max_nodes               PortError MISSING_COMPONENT_DATA, 2 candidates
des_MAX                     ('doc', 'MAX', {})                     keyword designator
des_TYP                     ('doc', 'TYP', {})                     positional designator
des_MIN                     None
nodesignator_doc_as_TYP     ('doc', 'TYP', {})
curve_candidates(c, rid, "e_two", None)   2                        positional signature unchanged
```

The positional signature is unchanged. The one change of behaviour is that several matches now raise instead of
returning None. That is what round 2 asked for, and no branch calls `ports.curve` yet: `git grep` over `task/S3-LOSS`
`03dbfb5`, `task/S3-THERM` `002942f`, `task/S3-IMP` `ffacf78` and `task/S3-MAG` `c5e5614` finds no caller outside
`ports.py`.

**V5. Migration 0016 edited in place.**

- `main` holds migrations up to `0013` only; 0014 and 0016 are on task branches. No owner database has 0016.
- `alembic heads` on `e5be6d3`: `0016 (head)`; `0016` has `down_revision = "0014"`; `0014` has `"0013"`.
- A new database `peep_rv3_mig_s3comp` was filled by the S3-PLAN tree (head 0014): one S2-REL frozen revision with a
  run and one S3-PLAN frozen chain, each replayed. The `e5be6d3` tree then ran `alembic upgrade head`:

```
alembic 0016
c3e9e6bf verify True True True True True True | replay REPRODUCED | same run hashes: True
0b11ed95 verify True True True True True True | replay REPRODUCED | same run hashes: True
c3e9e6bf content_hash unchanged: True
0b11ed95 content_hash unchanged: True
insert trigger event: CREATE TRIGGER tr_guard BEFORE INSERT OR DELETE OR UPDATE ON comp.component_revi…
fixture FKs: 3
```

The S2-REL replay hash is again `d3ee9764…`, the value since round 1.

Integration note: `task/S3-LOSS`, `task/S3-THERM` and `task/S3-IMP` still carry the old 0016 (blob `e579e66`);
`task/S3-COMP` and `task/S3-MAG` carry the new one (`1f09e8f`). A developer database built from one of the three
older branches says "0016" but has none of the 017 constraints, and `alembic upgrade` will not add them. Those
branches must take the new 0016 when they merge or rebase, and scratch databases built from them must be rebuilt.
No owner database is affected.

**V6. Planted defects.** Each was planted alone in the scratch copy; then `tests/db/test_s3comp_api.py` and
`tests/analysis/test_s3comp_curves.py` were run with `-x` (`/tmp/rev-mag/mutc/run.py`):

| ID | Defect | Result | Failing test |
|---|---|---|---|
| N05 | declared `conditions` ignored in `fact_candidates` | caught | `test_read_through_honours_declared_conditions_and_reads_t_j_max_as_max` |
| N08 | approval trigger reads the oldest review | caught | `test_the_approval_trigger_reads_the_latest_review` |
| N18 | `ports.curve` returns the first of several (`if len(found) > 1:` → `if False:`; the round-2 pattern no longer exists) | caught | `test_ports_curve_returns_exactly_one_and_reports_several` |
| N20 | `pos.switch.t_j_max` reads TYP | caught | `test_read_through_honours_declared_conditions_and_reads_t_j_max_as_max` |
| R3a | curve designator filter ignored | caught | `test_ports_curve_returns_exactly_one_and_reports_several` |
| R3b | insert guard does not check `content_hash` | survives — equivalent: the CHECK `(state = 'LOCKED') = (content_hash IS NOT NULL)` refuses the same row | — |
| R3c | insert guard does not check `approved_at` | survives — an OPEN, unapproved row with only `approved_at` set is then accepted; no CHECK ties `approved_at` to the approval. Cosmetic only | — |

## Closure of the round-2 findings

| ID | Severity | Closure | Evidence |
|---|---|---|---|
| PR-S3COMP-017 | MINOR | VERIFIED_CLOSED | V3: every cross-flag insert refused by a foreign key in both directions; every non-OPEN insert refused; flags cannot be updated; legitimate API paths work; V5 upgrade clean. Residual: PR-S3COMP-023 |
| PR-S3COMP-018 | MINOR | VERIFIED_CLOSED | V4; N18 and R3a caught; DR-066 item 8 states the rule for curves |
| PR-S3COMP-019 | MINOR | VERIFIED_CLOSED | `found[0].unit`; unit test passes (V1) |
| PR-S3COMP-020 | MINOR | VERIFIED_CLOSED | V6: N05, N08, N18, N20 caught |
| PR-S3COMP-021 | OBSERVATION | VERIFIED_CLOSED | OI-095 and OI-096 in `register_data.py` and `Open_issues.csv` |
| PR-S3COMP-022 | OBSERVATION | VERIFIED_CLOSED | V2 `rev_delete` list per path; OI-079 text reworded |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3COMP-023 | OBSERVATION | `migrations/sql/0016_s3_components.sql` `tr_revision_guard` (UPDATE branch); DR-066 item 4 | A revision with no facts and no curves can go from OPEN to LOCKED and APPROVED_FOR_DESIGN in one SQL UPDATE as `peep_wp6`: the "every fact and curve verified" check is true when there are none. The API refuses to lock an empty revision (`REQ_SCHEMA_INVALID`), so this needs direct SQL as the module role, which DR-066 item 4 already trusts. The approved revision carries no data, so a read-through gives MISSING_COMPONENT_DATA; nothing wrong is computed. DR-066 item 4's sentence "locking and approval always pass the UPDATE checks above" is true, but the checks are empty in this case. Separately, the insert guard's `approved_at` test is not covered by any test (R3c); the effect is cosmetic. | V3 e1, e2; V6 R3c | Optional: in the UPDATE branch, refuse `NEW.approval = 'APPROVED_FOR_DESIGN'` when `OLD.state <> 'LOCKED'` (approval only of an already locked revision, as the service does), or refuse locking a revision without content, as the service does. Add `CHECK (approval = 'APPROVED_FOR_DESIGN' OR approved_at IS NULL)` if wanted. No change needed to accept. | (017) | NEW |

## Acceptance-criteria check (changes from round 2 only)

| AC | Status | Note |
|---|---|---|
| 3 H.3 lifecycle, never FIXTURE | MET | the database now enforces inherited FIXTURE (V3) |
| 9 Read-through | MET | conditions and t_j_max MAX tested (N05, N20 caught) |
| 12 pytest, old runs replay | MET | V1; V5 upgrade from 0014 reproduces the S2-REL and S3-PLAN hashes |

The other ACs are unchanged from round 2 (MET).

## Validation-claims check

RESPONSE_r2 says each fix fails without its proving test. My re-plants of N05, N08, N18, N20 and of the designator
filter agree. I did not re-run the author's twelve 017–022 mutants one by one; V3 shows the behaviour each guards.
The full-suite count (2,621 passed + 267 skipped) was not re-run, as instructed; the changed files pass (V1).

## Items the reviewer could not verify

- That no developer or demo database outside this machine was built from an older S3 branch with the old 0016 (V5
  integration note). Only `main` and the branch heads were checked.
- Concurrency of the new insert guard with a parallel lock (code reading only).

## Decisions the reviewer believes need the owner

- C-15, C-16 and the new C-17 as stated in `DECISIONS.md` (all PROPOSED). C-17 is built as (a) and is the cheap,
  safe choice.
- At merge time: S3-LOSS, S3-THERM and S3-IMP must take the new 0016 (V5 integration note).
