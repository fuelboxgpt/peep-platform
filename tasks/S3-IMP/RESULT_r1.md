# S3-IMP — result report, round 1

| Field | Value |
|---|---|
| Task | S3-IMP: impact engine v1 (computational staleness) |
| Packet | `tasks/S3-IMP/TASK_PACKET.md` revision 0.1, **PROPOSED** (not approved; built on the owner's instruction of 9 Dec to continue and collect all questions) |
| Branch / base | `task/S3-IMP` on `task/S3-PLAN` (ef1e149) |
| Author | Claude, 2026-12-09 |
| Status | Claims of the author. Every choice is PROPOSED (DR-067, `DECISIONS.md` I-01…I-06). DR-033 itself waits for the owner (S3-Q4) |
| Numbers | Migration **0020** (down_revision 0014; to be re-pointed at merge when 0015…0019 land first). **DR-067**, **RC-096, RC-097**, **OI-082, OI-083** (lead's numbering note: S3-COMP uses OI-076…079, RC-093…095, DR-066, 0016; S3-PLAN's rows are OI-080, OI-081). OI-072 CLOSED — PROPOSED, RC-088 updated |
| Test result | `PEEP_REQUIRE_DB=1 pytest -q`: **2554 passed, 267 skipped, 0 failed** (base S3-PLAN ef1e149: 2526 passed, 267 skipped); ruff (CI scope) clean; OpenAPI file regenerated and equal to the served schema |

## 1. What was built

- `migrations/sql/0020_impact_engine.sql`: `wp5.run_input` (RECORD: tr3 RECORD, no rows for a FROZEN revision, TRUNCATE
  refused, forced RLS, SELECT/INSERT for `peep_wp5`) and `wp5.stale_index` (cache: insert and delete only, DRAFT and
  IN_REVIEW only, forced RLS, `tr_stale_index_guard` owned by `peep_integrity`).
- `src/peep/analysis/impact.py` (WP5, MM-06.08): `fingerprint_rows` (VALUE / PRODUCED / PLAN rows per result and
  context), `record_run_inputs` (called by the run, format 2 only, completed runs only), `compute` (CALC_STALE per result,
  transitive, per context; frozen never staled; INCOMPLETE without fingerprints), `preview` (read-only what-if),
  `rebuild_cache`, `ImpactServiceImpl`. Port protocol `ImpactService` in `src/peep/analysis/ports.py` (I-12).
- `src/peep/analysis/runs.py`: one call in `RunServiceImpl.start` after the results are stored.
- HTTP (`src/peep/api/routes/runs.py`, `parameters.py`, `models.py`; OpenAPI file regenerated): `impact` in the
  `PUT /parameters` body; `GET /revisions/{id}/impact`; `GET /revisions/{id}/impact-preview?changes=…`; `calc_stale` and
  `stale_reasons` on `GET /runs/{id}/results`; `staleness` on `GET /runs/{id}`. Route map entries in
  `tests/api/test_api_contract.py` (impact-preview = N.2 row; impact = NEW, RC-096).
- Registers and records: DR-067 (`docs/adr/DR-067.md`), RC-096, RC-097, OI-082, OI-083, OI-072 closed — PROPOSED, RC-088
  extended; `tasks/S3-IMP/DECISIONS.md`.

Reconciliation with S2-ST run-level staleness: unchanged code path (`latest_run`, freeze, `stale_list`); a run with a
stale result is never current (every fingerprinted value is in the input snapshot, every plan entry in the plan
document); a run can be non-current with no stale result — reported, tested. Replay of frozen revisions is untouched
(replay writes nothing; `run_input` is not part of any hash) — S2-format and format-2 replay tests pass unchanged.

## 2. Acceptance criteria → tests (all in `tests/db/test_s3imp_api.py`, through HTTP and PostgreSQL)

| # | Criterion | Status | Test |
|---|---|---|---|
| 1 | `run_input` rows per result; insert-only; forced RLS; none for FROZEN; tenant isolation; none for a FAILED run | MET | `test_a_run_stores_an_input_fingerprint_for_every_result_and_the_table_is_an_insert_only_record`, `test_a_failed_run_stores_no_fingerprints`, `test_a_frozen_revision_is_never_staled_and_nothing_is_written` (insert refused) |
| 2 | Computed by fingerprint comparison; `calc_stale` + reasons on results | MET | `test_a_changed_input_of_the_line_current_stales_it_and_everything_downstream_only` (also: back to the run's value → current again, no timestamps) |
| 3 | Chain: input of `ac.three_phase_current` stales it, ripple, ESR loss, not `mod.index`; unrelated input → nothing; ESR → only ESR loss | MET | `…line_current_stales_it_and_everything_downstream_only`, `test_a_changed_input_that_no_result_read_stales_nothing_but_the_run_is_no_longer_current`, `test_a_changed_esr_stales_only_the_esr_loss` |
| 4 | Operating-point granularity; DESIGN_WIDE reaches points without override; envelope rule | MET | `test_a_change_in_one_operating_point_stales_only_that_point`, `test_a_design_wide_change_reaches_every_point_that_does_not_override_it`, `test_a_rule_over_the_envelope_is_stale_when_any_point_it_read_changes`, `test_a_new_operating_point_stales_the_rule_over_the_envelope_but_no_result_of_the_other_points` |
| 5 | Frozen never staled, nothing written; replay unchanged | MET | `test_a_frozen_revision_is_never_staled_and_nothing_is_written` (and the unchanged S2-REL/S3-PLAN replay tests) |
| 6 | Save summary in the body; no computation without runs | MET | `…line_current_stales…` (exact summary, newly stale 6 then 0 on an equal save), `test_a_rule_over_the_envelope…` (rule counts), `test_a_save_on_a_revision_without_runs_reports_zeros_without_computing` |
| 7 | Preview: transitive, per context, read-only, malformed → 422 | MET | `test_the_impact_preview_names_what_a_change_would_stale_and_writes_nothing`, `test_the_preview_does_not_reach_a_value_that_a_requirement_replaces`, `test_a_malformed_preview_request_is_refused` (5 cases), `test_the_impact_of_an_unknown_revision_is_not_found` |
| 8 | Run level unchanged and reconciled | MET | `test_a_changed_input_that_no_result_read…` (current → not current with 0 stale; stale ⇒ not current); `test_a_new_run_is_current_and_the_older_run_stays_stale_and_readable`; all existing run/freeze tests |
| 9 | Runs without fingerprints: run-level answer, INCOMPLETE | MET | `test_a_run_without_fingerprints_takes_the_run_level_answer_and_the_report_is_incomplete` |
| 10 | Cache equals the computed staleness after a save; insert/delete only; RLS | MET | `test_the_cache_holds_the_computed_staleness_of_the_current_state_after_a_save` (rows of the old state deleted, UPDATE refused, other tenant sees none) |
| 11 | pytest, ruff, OpenAPI | MET | §6; `tests/api/test_api_contract.py::test_openapi_file_equals_the_served_schema` |
| 12 | Report; independent review | Report: this file. Review: **not done** (not the author's step) | — |

## 3. Requirement checklist (source rule → code → test)

| Source rule (quoted) | Code | Test | Status |
|---|---|---|---|
| P.1 "persisted per run as `wp5.run_input` rows (RECORD)" | 0020; `impact.record_run_inputs` | criterion 1 tests | MET |
| P.2 "Each derived record stores an input fingerprint: the hashes of the parameter snapshot subset it read, the structure hash scope (DR-020), the lockfile entries of the methods and components used, and the plan hash" | `fingerprint_rows`: values read (VALUE), method key@version + kernel (PLAN), rule plan entry | criterion 2–4 tests | PARTLY: structure hash scope not fingerprinted (ST-3, OI-082); component entries come through values once S3-COMP adds them |
| P.2 "Staleness is evaluated by comparing fingerprints. Timestamps are not used" | `compute`, `_propagate` | back-to-original-value assertion | MET |
| ST-1 "computed, never stored as a mutable flag on RECORD rows. A materialised view `wp5.stale_index` caches it and is rebuilt on change events" | `compute` on every read; `rebuild_cache` on a save | cache test | MET with RC-097 (table, not a materialised view; only the save event wired) |
| ST-2 "marks stale every run output whose `wp5.run_input` contains the changed (bindable, definition, context) … transitively, every downstream output in the same plan" | PRODUCED rows, `_propagate` | chain tests | MET |
| ST-3 structural, ST-4 component, ST-5 runtime, ST-6 evidence/approvals | — | — | OUT OF SCOPE ("impact engine v1 (computational only)", S.3); OI-082. ST-5 method/kernel part MET (PLAN row) |
| ST-7 "Staleness is per context" | rows per consumer context; DESIGN_WIDE override logic in `preview` | criterion 4 tests | MET |
| ST-8 "Frozen and released revisions are never staled by DRAFT edits" | `compute` state check; guard trigger; `tr_no_result_when_frozen` on `run_input` | frozen test | MET (child-draft inheritance: runs are not copied to a child today) |
| P.2 "Invalidation is not deletion" | records untouched; old runs readable | `test_a_new_run_is_current_and_the_older_run_stays_stale_and_readable` | MET |
| P.4 "`preview_impact(revision, changes)` … without writing (read-only)" | `impact.preview`, route | preview test (counts, ETag, nothing stale afterwards) | MET (upper bound, RC-097) |
| P.4 `computational.stale_outputs`, `stale_constraint_results`, `by_definition`; `completeness` INCOMPLETE "artefact with no input fingerprint" | `ImpactReportOut`, `compute` | chain test (by_definition), no-fingerprint test | MET; stored `chg.impact_report`, cross-domain, approvals: out of scope (RC-096) |
| N.2 `GET /revisions/{id}/impact-preview?changes=…` | route | preview tests | MET (changes = JSON array, RC-097) |
| N.2 save example `"impact": {"stale_runs", "stale_constraint_results", "preview"}` | `ParametersOut.impact`, `ImpactServiceImpl.after_save` | chain test | MET (RC-088 c, RC-096: preview links to the live report) |
| OI-072 / T2-09 "a changed input marks only the dependent results CALC_STALE" | all of the above | chain and context tests | MET (OI-072 CLOSED — PROPOSED) |
| CLAUDE.md "Each module owns its tables" | `wp5.*` written only by WP5 code (`impact.py`, `runs.py`); the parameters route composes WP3's and WP5's services | — | MET |

## 4. Author self-check (tasks/README.md)

1. **Requirements against source text.** §3 quotes each clause. Where the build differs from the text (materialised
   view, stored report, preview format) there is an RC row and an owner question (I-01…I-03), not a gap. Not met by the
   author: the independent review (criterion 12).
2. **Claims against code and tests.** Every test named in §2 exists under that name (checked with grep on the final
   tree); every file named exists; the numbers (migration 0020, DR-067, RC-096/097, OI-082/083) match the registers.
3. **Real public path.** All acceptance tests are HTTP requests against PostgreSQL as `peep_app`; database statements are
   used only for the record/guard/RLS negatives (as tampering would) and to read rows. Two FIXTUREs: a FAILED run by a
   kernel-check monkeypatch (as in S2 tests), a run "stored before S3-IMP" by disabling `record_run_inputs`. Each
   mechanism is proved by a test that fails without it (§5).
4. **Owner decisions word for word.** DR-058 item 3 (no records for frozen revisions): `run_input` refuses them in the
   database. DR-062 item 2 / replay: untouched. DR-033 is not approved: built to its recommended option and stated.
   RC-088: the owner's D-5 answer is pending; built to (a) for the token and (c) for the impact, as recommended.
5. **Sweeps.** *Staleness consumers*: `grep -rn "current\b\|stale" src/peep/revision src/peep/analysis` — freeze
   (P-checks), `stale_list`, release check use the run-level rule only, unchanged by design (I-04). *Writers of what a run
   reads* (would need a change event for the cache): parameters (wired), requirements, allocations, analysis plan,
   contexts (not wired; the API never reads the cache, so no wrong answer — RC-097). *Frozen writes*: both new tables
   refuse rows for FROZEN/SUPERSEDED revisions.

## 5. Mutation check (each change made alone in a scratch copy of the final tree, the named tests run)

| Mutation | Result |
|---|---|
| no transitive propagation (PRODUCED rows ignored) | chain test failed |
| VALUE fingerprint read in DESIGN_WIDE instead of the row's context | 3 failed (point, design-wide override, envelope rule) |
| frozen revision computed like a draft | frozen test failed |
| run does not record fingerprints | 2 failed |
| preview ignores the context of a change | preview test failed |
| "newly stale" counts every stale result | chain test failed (equal save must give 0) |
| preview reaches a requirement-replaced value | requirement preview test failed |
| "now also reads" detection removed | new-operating-point test failed |
| operating points left out of the envelope rule's plan entry | new-operating-point test failed |

## 6. Test result

`PEEP_REQUIRE_DB=1 python3 -m pytest -q` on the final tree (PostgreSQL 16): **2554 passed, 267 skipped, 0 failed** in 447 s (the skips are those of the base). A first full run found one failure, `test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id` (the preview answered 422 for a missing `changes` before checking the revision); fixed (404 before 422) and tested in `test_the_impact_of_an_unknown_revision_is_not_found`. `ruff check src tests migrations tools spikes`: All checks passed. `python -m peep.api.openapi --check`: up to date.
