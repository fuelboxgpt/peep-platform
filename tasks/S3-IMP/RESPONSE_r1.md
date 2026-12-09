# S3-IMP — response to the deliverable review, round 1

| Field | Value |
|---|---|
| Review answered | `tasks/S3-IMP/REVIEW_claude_S3IMP_r1.md` (outcome REWORK_REQUIRED; one MAJOR, four MINOR, three observations) |
| Author | Claude, 2026-12-09 |
| Branch | `task/S3-IMP` (review head b768c60) |
| Status | Claims of the author. Every choice is PROPOSED (DR-067, `DECISIONS.md` I-01…I-07) |

## 1. Merges (on the lead's instruction, normal merges)

| Step | Resolution |
|---|---|
| `task/S3-PLAN` 7f18ce6 into S3-PLAN's own line first: `origin/task/S2-ST` fe4e7d1 (round-3 answers) merged into `task/S3-PLAN` without conflict; DR-065 gained the observation-010 sentence ("methods.ac/dclink/rectifier 1.0.0 gained vectors before first owner publication; any later change is 1.0.1"); S2/S3-PLAN test files 1,494 passed; pushed 7f18ce6 | — |
| `task/S3-PLAN` 7f18ce6 into `task/S3-IMP` | No conflict |
| `origin/task/S3-COMP` 33636a5 into `task/S3-IMP` (d84ca4e) | Register rows: S3-COMP's RC-093…095 and DR-066 kept beside S3-IMP's RC-096, RC-097 and DR-067; OI-076…079 (S3-COMP) and OI-080…083 (S3-PLAN, S3-IMP) merged without clash; registers and the OpenAPI file regenerated from the merged sources (not hand-merged) |
| Migration chain (PR-S3IMP-005) | `migrations/versions/0020_impact_engine.py`: `down_revision = "0016"`, docstring "Revises: 0016"; the chain is S3-PLAN 0014 → S3-COMP 0016 → S3-IMP 0020. New test `tests/contracts/test_migration_heads.py::test_the_migration_chain_has_exactly_one_head` (heads == ["0020"], walk 0020 → 0016 → 0014) |

## 2. Findings

| ID | Response | Change | Where | Proving test (fails with the fix removed: §3) |
|---|---|---|---|---|
| PR-S3IMP-001 (MAJOR) | ACCEPTED | Rule reads are fingerprinted in the contexts the evaluator reads them: a result over the envelope at DESIGN_WIDE **and** every point (its leaves outside an aggregation are DESIGN_WIDE reads); a per-context rule that contains `max_over`/`min_over` in its own context **and** every point, and its plan entry then carries the operating points. The preview needs no change (a DESIGN_WIDE change reaches read context DESIGN_WIDE). DR-067 item 2 states it | `src/peep/analysis/impact.py:146` (`aggregates_over_envelope`), `:155` (`rule_read_contexts`), `fingerprint_rows` | `tests/db/test_s3imp_api.py::test_the_shipped_tc05_is_stale_when_a_design_wide_value_it_reads_outside_the_aggregation_changes` (shipped TC-05: old run PASS +39.62 V now `calc_stale` with the DESIGN_WIDE reason, preview 1, save summary 1 / newly 1, new run FAIL −44.38 V as oracle); `::test_an_each_context_rule_with_an_envelope_aggregation_is_stale_in_every_point` (C18b) |
| PR-S3IMP-002 | ACCEPTED | The freeze deletes the revision's cache rows in its transaction while the state is still IN_REVIEW, through WP5's port `revision_port.drop_stale_cache` (WP2 calls it as `peep_wp5`); DR-067 item 4 | `src/peep/analysis/revision_port.py:133`; `src/peep/revision/service.py:385` | `::test_freezing_deletes_the_cache_rows_of_the_revision` (7 rows in DRAFT and IN_REVIEW, 0 after freeze) |
| PR-S3IMP-003 | ACCEPTED | Each change must name a visible parameter definition (and, with `@version`, a published version of it), an element of the revision (object, port or net, WP4A's port) and DESIGN_WIDE or an operating context of the revision (WP3's port); otherwise 422 REQ_SCHEMA_INVALID with `details.field = changes[i].definition|path|context`. Validated after the revision is found (404 before 422 kept) | `src/peep/analysis/impact.py:382` (`validate_changes`) | `::test_the_preview_validates_every_field_of_a_change` (the reviewer's five cases, as the second change of a request, so the index is checked too) |
| PR-S3IMP-004 | ACCEPTED | Tests for the six gaps: (a) `::test_an_analysis_removed_from_the_plan_stales_only_its_results` (M03); (b) `::test_a_rule_over_the_envelope_reading_a_method_output_is_stale_when_its_producer_is` (M14); (c) `::test_the_preview_of_a_design_wide_change_skips_a_point_that_overrides_it` (M05); (d) `::test_an_in_review_revision_is_stale_when_a_newer_definition_brings_a_range` (M04; FIXTURE params.core 1.9.0, as 1.4.0 is S3-COMP's); (e) `::test_the_summary_counts_only_the_runs_with_a_stale_result` (M15); (f) `::test_a_format_1_run_stores_no_fingerprints` (M09). M01 (source without value change) is not covered by a test: the allocation routes do not let a test swap an entered value for a requirement of the same raw value without also changing the value read; the reviewer rates M01 near-equivalent | test file | §3 |
| PR-S3IMP-005 | ACCEPTED | See §1 (migration chain and one-head test) | `migrations/versions/0020_impact_engine.py` | `tests/contracts/test_migration_heads.py` |
| PR-S3IMP-006 (obs.) | ACCEPTED as owner question | `DECISIONS.md` I-07 (count every run vs only the latest for completeness) | `tasks/S3-IMP/DECISIONS.md` | — |
| PR-S3IMP-007 (obs.) | ACCEPTED | Added to OI-082: object-set / non-fixed-bind / `assigned_type` reads not fingerprinted (no run supplies them yet); two producers with the first unchanged keep results current until the next run fails | register OI-082 | — |
| PR-S3IMP-008 (obs.) | ACCEPTED | DR-067 item 2: a unit change with the same SI value is a false stale, consistent with the run snapshot | `docs/adr/DR-067.md` | — |

**Sweep for the PR-S3IMP-001 class** (a fingerprint context that differs from the context the evaluator reads):
method inputs — `run_plan` reads `_lookup(inputs, key, ck)` per context, the same as the fingerprint; requirement
values — top-level binding, read through the same lookup, source in the fingerprint; component read-through values —
DESIGN_WIDE layer, read through the same lookup; rule leaves — fixed now; `_flagged` and `_range_errors` in `runs.py` —
they read the points only for an envelope rule (not DESIGN_WIDE). They decide warnings and range ERRORs, not
fingerprints, and the fingerprint now reads a superset, so no false current follows. The DESIGN_WIDE value is not
range-checked a second time in the run for an envelope rule. Every value is already range-checked at entry (S2-ST), so
this is a missing defence-in-depth check, not a wrong result. It is not changed here: changing it would change the run's
output hashes. It is stated for the S3 stage review. Structure and `assigned_type` reads: not supplied by runs (OI-082).

## 3. Component data and staleness (lead's step 6)

S3-COMP's read-through (`analysis/read_through.py`) puts each assigned component's facts into the run's DESIGN_WIDE
bindings with source `{"provenance": "DATASHEET", component revision reference, content hash (section D), fact,
multiplicity}`. VALUE fingerprints hash value and source. So a re-assignment, a removed or added assignment, a changed
multiplicity or a different pinned content changes the fingerprint of exactly the results that read that binding.
This is per-result tracking, so the run-level fallback was not needed. Run-level staleness also changes, because the
bindings and sources are in the input snapshot. Test:
`::test_a_changed_component_assignment_stales_only_the_results_that_read_its_data` (TC-03 on six switch positions:
re-assigning S_hi of leg B and unassigning S_lo of leg C stales those two TC-03 results only; reasons name
`pos.switch.v_block_rated@<position>`; the run is not current). Recorded in DR-067 item 2 and OI-082.

## 4. Fix verification (each fix or mechanism removed in a scratch copy of the final tree)

| Mutation | Result |
|---|---|
| rule reads back to "own point, or every point for an envelope rule" (PR-S3IMP-001 removed) | 2 failed (TC-05, C18b) |
| `drop_stale_cache` deletes nothing (002 removed) | 1 failed |
| `validate_changes` not called (003 removed) | 1 failed |
| M03 "no longer computed" lost | 1 failed |
| M04 IN_REVIEW never stale | 1 failed |
| M05 preview DESIGN_WIDE reaches overriding points | 1 failed |
| M09 format-1 runs fingerprinted | 1 failed |
| M14 envelope rule's upstream looked up in its own context | 1 failed |
| M15 `stale_runs` counts every run | 1 failed |
| DATASHEET-sourced values not fingerprinted (component tracking removed) | 1 failed |

## 5. Author self-check (tasks/README.md)

1. **Requirements against source text.** Each correction follows the reviewer's recommendation; ST-2's "whose
   `wp5.run_input` contains the changed (bindable, definition, context)" now holds for DESIGN_WIDE reads of rules.
   The lead's step 6 is answered against S.3 ("computational only") with per-result tracking, no departure.
2. **Claims against code and tests.** Every file:line and test name above was checked with grep on the final tree.
3. **Real public path.** All new tests run through HTTP against PostgreSQL. The exceptions are counting cache and
   fingerprint rows by SQL and publishing a FIXTURE package through the loader, as in earlier tasks. Each fix fails its
   test when removed (§4).
4. **Owner decisions word for word.** DR-058 item 3 (no records for frozen revisions) now also holds for the cache.
   DR-062 item 2 (replay) is untouched. DR-033 is still not approved and is built to its recommended option.
5. **Sweeps.** The PR-S3IMP-001 class is in §2. For the frozen-cache class (002), the other revision-scoped WP5 writes
   (`run_input`, runs, outputs, results) are records that the database refuses for frozen revisions. For unvalidated
   names (003), the other new input is `GET /revisions/{id}/impact`, which takes only the revision id (404 tested).

## 6. Test result

`PEEP_REQUIRE_DB=1 python3 -m pytest -q` on 1b53b53 (the final code; this commit adds only this report): **2658 passed, 267 skipped, 0 failed** (842 s, CPUs shared). `ruff check src tests migrations tools spikes`: All checks passed. `python -m peep.api.openapi --check`: up to date.
