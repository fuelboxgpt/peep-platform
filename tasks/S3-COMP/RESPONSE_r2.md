# S3-COMP — response to review round 2 (`REVIEW_claude_S3COMP_r2.md`, outcome ACCEPT)

| Field | Value |
|---|---|
| Author | Claude, 2026-12-09 |
| Reviewed commit | `33636a5` (review record `4b06748`); fixes in the commit that adds this file |
| Status | Claims of the author; every decision stays PROPOSED (owner cards C-15, C-16, C-17 in `DECISIONS.md`) |
| Tests | Full `PEEP_REQUIRE_DB=1 pytest -q`: see "Suite" below. `ruff check src tests migrations tools spikes`: all checks passed. OpenAPI unchanged (no API change) |

"Fails without the fix" means the fix was removed alone, the named test was run, it failed for the stated reason,
and the source was restored (`/tmp/s3comp-a/mut.py`, 12 mutants, all caught; output quoted below).

| Finding | Severity | Response | Change (file:line) | Proving test (fails without the fix) |
|---|---|---|---|---|
| PR-S3COMP-017 | MINOR | ACCEPTED | FIXTURE inherited in the database: `UNIQUE (tenant_id, id, fixture)` on `comp.manufacturer` and `comp.component`; composite foreign keys `comp.component (tenant_id, manufacturer_id, fixture)` → manufacturer, `comp.datasheet` and `comp.component_revision (tenant_id, component_id, fixture)` → component (`migrations/sql/0016_s3_components.sql:34, 51-58, 82, 111`). `tr_guard` now runs `BEFORE INSERT OR UPDATE OR DELETE`; an INSERT must be `OPEN`, `NONE`, no hash, no lock or approval time, version 1, else STATUS_NOT_PERMITTED (`:122-131`, `:246`), so the approval check always runs on an UPDATE. 0016 edited in place (not on main), as in round 1. DR-066 item 4 extended | `tests/db/test_s3comp_api.py::test_the_database_makes_fixture_inherited_and_new_revisions_open` (as `peep_wp6`: reviewer's e1, f, a non-FIXTURE datasheet of a FIXTURE component, a FIXTURE revision of a non-FIXTURE component → ForeignKeyViolation; reviewer's g and LOCKED-at-insert, version-2-at-insert → STATUS_NOT_PERMITTED; control inserts with the inherited flag accepted). Fails without each FK (3 mutants), without the INSERT trigger event, without the version check |
| PR-S3COMP-018 | MINOR | ACCEPTED | `curve_candidates(..., designator=None)` filters on the document's designator; `curve(c, revision_id, key, conditions=None, designator=None)` returns the one match, None for no match, and raises PortError MISSING_COMPONENT_DATA with `details.candidates` (key, designator, conditions) for several (`src/peep/components/ports.py:64-90`). Positional signature of round 1 kept (designator is a new trailing argument), so S3-LOSS's own `read_through.bind_component_curves` (other branch) is unaffected; it does not call `ports.curve`. DR-066 item 8 states that curves follow the fact rule | `test_ports_curve_returns_exactly_one_and_reports_several`: 0, 1, 2 matches, selecting condition, selecting designator (keyword and positional), several → MISSING_COMPONENT_DATA with both candidates. Fails with N18 (first of several) and with the designator filter removed |
| PR-S3COMP-019 | MINOR | ACCEPTED | `found[0].unit` in the message (`src/peep/analysis/read_through.py:54`) | `tests/analysis/test_s3comp_curves.py::test_read_through_reports_a_fact_whose_unit_does_not_convert` (V vs A → `(None, "… in 'V' does not convert to 'A'")`). Fails with `found[1]` |
| PR-S3COMP-020 | MINOR | ACCEPTED | (a) N08: `test_the_approval_trigger_reads_the_latest_review` (VERIFIED then REVIEW_REQUIRED → refused; the opposite order → approved). (b) N05 and (c) N20: `test_read_through_honours_declared_conditions_and_reads_t_j_max_as_max` — a FIXTURE test PARAMETER package `test.params_rtcond@1.0.0` declares `pos.cap_bank.esr_10khz` with `conditions: f = 10 kHz`; with ESR at 100 Hz (60 mΩ) and 10 kHz (30 mΩ) and two parallel units the run binds 15 mΩ, and the undeclared `pos.cap_bank.esr` stays MISSING_COMPONENT_DATA; `t_j_max` TYP 150 °C and MAX 175 °C → 175 °C. (d) see 018. M06 and N02 need no test (equivalent / unreachable, as the reviewer says) | N05, N08, N18, N20 re-planted from `/tmp/s3comp-r2/mut/mutants2.py`: all four now caught |
| PR-S3COMP-021 | OBSERVATION | ACCEPTED | Register rows OI-095 (WP5 reads `wp4a.topology_revision` in `rule_instances._rule` and `runs.coverage`; a WP4A port is to replace both; owner WP4A, gate S3) and OI-096 (a draft run reads live library rows; optional run-time hash comparison for S3-IMP). OI-082 suggested by the reviewer was already taken (S2-ST/S3 parallel tasks), so the next free numbers given by the lead were used | `tests/contracts/test_registers_in_sync.py` |
| PR-S3COMP-022 | OBSERVATION | ACCEPTED | (a) `replay` passes `e.details["mismatches"]` through as the list when verification stops (`src/peep/revision/service.py:784-785`): the deleted-revision case now gives one item per path, starting `section D …`. Sweep: the same `f"{e.code}: {e}"` doubling in `_replay_hashes` (`service.py:935`) now uses `str(e)`. (b) OI-079 description and action reworded to the closure (no 0015 exists; 0016 down_revision 0014) | `test_replay_quarantines_a_revision_whose_pinned_component_data_changed[revision deleted]` now asserts an item starting `section D `. Fails with the old wrapping |

## Owner cards (reviewer's wording added)

- **C-15:** the consequence of (a) is added: a datasheet that gives R_th,jc only as TYP gives MISSING_COMPONENT_DATA
  until a MAX value is entered or the owner chooses otherwise.
- **C-16:** states that (a) is optimistic, not conservative.
- **C-17 (new, the round-1 Q4 narrowed):** should FIXTURE be enforced as an inherited property in the database? Built
  to (a) yes, PROPOSED.

## Mutation check (each fix removed alone; `/tmp/s3comp-a/mut.py`)

```
017a FK inheritance removed (revision)  CAUGHT  DID NOT RAISE ForeignKeyViolation
017b component FK removed               CAUGHT  DID NOT RAISE ForeignKeyViolation
017c datasheet FK removed               CAUGHT  DID NOT RAISE ForeignKeyViolation
017d guard not on INSERT                CAUGHT  DID NOT RAISE PortError
017e version check at insert removed    CAUGHT  DID NOT RAISE PortError
018/N18 several -> first                CAUGHT  DID NOT RAISE PortError
018 designator ignored                  CAUGHT  MISSING_COMPONENT_DATA: 2 curves e_des MAX match …
019 found[1]                            CAUGHT  (IndexError while formatting the reason)
N05 conditions ignored                  CAUGHT  {'status': 'MISSING_COMPONENT_DATA'} != {'qty': …}
N08 oldest review                       CAUGHT  DID NOT RAISE PortError
N20 t_j_max TYP                         CAUGHT  150 != 175
022 doubled prefix                      CAUGHT  ['LOCKFILE_INTEGRITY_FAILURE: LOCKFILE_INTEGRITY_FAILURE: section D …']
```

## Self-check (tasks/README.md, five points)

1. Every finding was checked against the review text and its recommended correction; 017–022 are implemented as
   recommended (the OI number differs from the reviewer's example because OI-082 is taken).
2. Every claim in this response was checked against the code and tests at the lines named above.
3. The new tests go through the real paths: SQL as the module role `peep_wp6` through `unit_of_work` (017, 020 a), the
   HTTP API and a real run (020 b, c; 022), MOD-07's port inside a real transaction (018); 019 is a unit test of the
   branch, as the reviewer recommended, because publication refuses a mismatched dimension before a run can reach it.
   Each fails without its fix (mutation check above).
4. No owner decision changed; C-15/C-16 wording follows the reviewer's suggestion; C-17 is new and PROPOSED.
5. Sweeps: FIXTURE inheritance — every table with a `fixture` column (manufacturer, component, datasheet, component
   revision) is now covered; spec facts, curves and reviews inherit through their revision. First-of-several — `grep`
   for `[0] if … else None` over `src/peep`: the only selection among candidates in the component path is
   `ports.curve` (fixed); the others pick a single row by key. Doubled `f"{e.code}: {e}"` — two places in
   `revision/service.py`, both fixed. `found[1]` — no other instance.

## Suite

Full `PEEP_REQUIRE_DB=1 pytest -q` on the fix tree: **2621 passed, 267 skipped** in 891 s (base 2,616 passed + 267 skipped; +5 new tests: four DB tests in `tests/db/test_s3comp_api.py` and one unit test in `tests/analysis/test_s3comp_curves.py`). `ruff check src tests migrations tools spikes`: all checks passed. `python3 -m peep.api.openapi --check`: up to date.
