# Review — S3-IMP (impact engine v1) — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus 5.5), no part in the authoring; task review, 2026-12-09 |
| Reviewed branch / commit | `task/S3-IMP`, head d6b1262, stacked on `task/S3-PLAN` ef1e149; task diff `ef1e149..d6b1262` (3 commits) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-IMP/TASK_PACKET.md` (12 acceptance criteria), `RESULT_r1.md`, `DECISIONS.md` (I-01…I-06); `docs/adr/DR-067.md`; register rows DR-033, DR-067, RC-088, RC-096, RC-097, OI-072, OI-082, OI-083; `tasks/S3-entry/S3_PLAN_AND_PACKET.md` row 8; `docs/architecture/src/P_traceability.md` P.1, P.2 (ST-1…ST-8), P.4; `migrations/sql/0020_impact_engine.sql`, `migrations/versions/0020_impact_engine.py`; `src/peep/analysis/impact.py` (all), `ports.py`, `runs.py` (diff, and `gather_inputs`, `_lookup`, `run_plan`, `check_rules`, `start`), `evaluator/values.py` (`Bindings.lookup`), `evaluator/engine.py` (`evaluate`, `_agg`), `allocations.py` (`_leaves`, DIRECT/DERIVED instance creation); `src/peep/api/routes/parameters.py`, `runs.py`, `models.py` (diff); `tests/db/test_s3imp_api.py` (all); `migrations/versions/0016_s3_components.py` and the SQL on `task/S3-COMP` 33636a5; `topo.inverters@2.5.0` TC-05; `params.core@1.3.0` definitions used |
| Outcome | **REWORK_REQUIRED** — one MAJOR finding: a rule result over the envelope that reads a value outside its aggregations (the shipped TC-05 does) is shown current when it is stale (PR-S3IMP-001). The rest is sound: the chain, operating-point, revert, UNKNOWN and plan-change cases are right, the new tables are tenant-isolated and insert-only, the preview writes nothing, replay is untouched |

Note: the lead's brief speaks of 10 acceptance criteria; the packet has 12 (11: tests/ruff/OpenAPI; 12: report and review).

## Validation runs (by the reviewer)

PostgreSQL 16 at `/tmp/pg5555`, `PEEP_REQUIRE_DB=1`, `PYTHONPATH=/tmp/wt-s3imp/src` or a scratch copy under
`/tmp/s3imp-review/`. The full suite was not rerun (instruction).

1. New and changed test files, plus the replay files, on the unmodified worktree:
   `pytest -q tests/db/test_s3imp_api.py tests/api/test_api_contract.py tests/db/test_s3plan_api.py tests/db/test_s2rel_api.py`
   → **271 passed in 150.06 s** (includes `test_openapi_file_equals_the_served_schema` and every S3-PLAN / S2-REL replay test).
2. `ruff check --no-cache src tests migrations tools spikes` → **All checks passed!**;
   `python -m peep.api.openapi --check` → **openapi: up to date**. Registers regenerate byte-identical (CSV,
   `T_governance.md`, `Y_appendix_A.md`).
3. **Staleness oracle** (my probe file, through HTTP). For every change: read the old run's stale flags, then make a
   new run of the same revision and compare every method output (value, status, unit) and rule result (result, code,
   margin, governing context) with the old run. Anything that differs must be stale in the old run — otherwise it is a
   **false current**. Results flagged stale that did not change are false stale (acceptable). Hand-derived expected sets
   are for the chain current (reads P, V_LL, PF) → modulation index (V_LL, V_dc) → ripple (I_L, m, PF) → ESR loss
   (I_C, ESR), over OP1 (PF 0.95, V_dc 750 V) and OP2 (PF 0.9, V_dc 700 V), P 100 kW, V_LL 415 V and ESR 15 mΩ DESIGN_WIDE:

   | # | Change | Expected stale (by hand) | Got | False current |
   |---|---|---|---|---|
   | C01 | P DESIGN_WIDE 100 → 90 kW | current, ripple, ESR loss in OP1 and OP2; not m | same; run not current | none |
   | C02 | V_LL DESIGN_WIDE 415 → 400 V | all four, both points | same | none |
   | C03 | PF OP2 0.9 → 0.85 | current, ripple, ESR loss in OP2 only | same | none |
   | C04 | ESR 15 → 20 mΩ | ESR loss, both points | same | none |
   | C05 | V_dc OP1 750 → 760 V | m, ripple, ESR loss in OP1 | same | none |
   | C06 | P to 90 kW and back to 100 kW | nothing; run current again | same | none |
   | C07 | ESR 15 mΩ → 0.015 Ω (same SI value) | either | ESR loss stale both points (false stale; the run snapshot stores the entered unit) | none |
   | C08 | PF OP1 known → UNKNOWN | current, ripple, ESR loss in OP1 | same | none |
   | C09 | V_LL OP1 override with the same value, then V_LL DESIGN_WIDE 400 V | all four in OP2 only | same | none |
   | C10 | P 100 kW → 100 000 W (same SI value) | either | current, ripple, ESR loss stale (false stale) | none |
   | C11 | V_dc also entered DESIGN_WIDE while both points override it | nothing | nothing | none |
   | C12 | PF OP2 UNKNOWN → 0.9 | current, ripple, ESR loss in OP2 | same | none |
   | C13 | rectifier analysis added: V_dc is now produced, not entered | m, ripple, ESR loss both points | same | none |
   | C14 | ESR analysis removed from the plan | ESR loss only ("no longer computed") | same | none |
   | C15 | a newer `params.core` (FIXTURE 1.4.0) gives `v_dc_lo` a validity range; no edit of the revision (new definition version of the same key) | the envelope rule TC-91 | TC-91 stale; new run ERROR | none |
   | C16 | FIXTURE TC-91 over the envelope, requirement on `v_dc_lo`, `v_ll_rms_required` entered DESIGN_WIDE **and** in both points; only the DESIGN_WIDE value changes | TC-91 | **nothing stale** | **TC-91** |
   | C17 | the same with the **shipped TC-05** (S2 reference design, requirement allocated DIRECT to `v_dc_lo`) | TC-05 | **nothing stale**; save summary all zeros; preview `would_stale_constraint_results` 0. Old run TC-05 **PASS, margin +39.62 V**, `calc_stale` false; new run **FAIL, margin −44.38 V** | **TC-05** |
   | C18b | FIXTURE EACH_CONTEXT rule whose body aggregates over the envelope (`min_over`); `v_dc_lo` in LOW changes so that the LOW point now decides HIGH's result | both points | LOW only | **TC-93 in HIGH** |
   | C19a/b | S2 DERIVED allocation: `v_dc_lo` OP1 changed; then headroom changed | generated rule OP1; then method both points and rule both points | same | none |
   | C20 | requirement value 415 → 440 V (read by the method and the generated rule) | method and rule, both points | same | none |
   | C21 | FIXTURE rule over the envelope reading the ripple current (a method output); P changed | the rule (upstream) | same | none |

   In every case with a stale result the run-level `current` was false (DR-067 item 3 holds in that direction).
4. **Security and integrity** (probe file, HTTP and direct SQL):
   - Second tenant: `GET /revisions/{A}/impact` and `/impact-preview` → 404 REVISION_NOT_FOUND; `GET /runs/{A-run}` and
     `/results` → 404 RESOURCE_NOT_FOUND; `PUT /revisions/{A}/parameters` → 404.
   - As the application login `peep_app`, no module role: `SELECT`/`DELETE` on `wp5.run_input` and `wp5.stale_index` →
     InsufficientPrivilege. As `peep_wp5` with tenant B: rows seen (0, 0), `DELETE` of A's cache rows deletes 0;
     inserting a row with tenant A's id → InsufficientPrivilege (RLS check); with B's id and A's run → refused by a
     row trigger (RaiseException). `peep_wp2`, `peep_wp3`, `peep_wp4a` cannot read `run_input`.
   - The author's test confirms UPDATE/DELETE → RECORD_IMMUTABLE, TRUNCATE refused, forced RLS on both tables.
   - Preview, report and results reads: an md5 of **every** application table before and after → no table changed.
   - Frozen: see PR-S3IMP-002 (cache rows left behind); report, preview and flags of a frozen revision are all current
     and computed nothing (author test passes; planted M12, M16 caught).
   - Concurrency: a save sent while a run sat between its snapshot and its fingerprints (3 s delay injected) waited
     3.2 s for the run's `FOR SHARE` lock, then committed; the run's snapshot holds the old P, its six affected outputs
     are stale and the run is not current — snapshot and fingerprints describe the same state.
5. **Cross-version** (real software, own databases): the S2 reference design frozen by S2-ST 3e094c1 (format 1) and by
   S3-PLAN ef1e149 (format 2), migrated to 0020 by d6b1262 and replayed → both **REPRODUCED** (d3ee9764…). A DRAFT run
   stored by each old version (no fingerprints): report INCOMPLETE, `fingerprinted` false; after a save every result
   of that run is stale with the NO_FINGERPRINTS reason, summary `completeness` INCOMPLETE; a new run is fingerprinted
   and current — and the report stays INCOMPLETE (PR-S3IMP-006).
6. **Migration heads**: a scratch tree with S3-IMP's migrations plus S3-COMP's 0016 (33636a5): `ScriptDirectory.get_heads()`
   → `['0016', '0020']`; `alembic upgrade head` → *CommandError: Multiple head revisions are present*. With 0020's
   `down_revision = "0016"`: heads `['0020']`, and a fresh database upgrades 0014 → 0016 → 0020 with both new tables
   created (PR-S3IMP-005).
7. Planted defects, one at a time, against `tests/db/test_s3imp_api.py`: **17 planted, 10 caught, 7 missed**:

   | # | Defect | Result |
   |---|---|---|
   | M01 | VALUE fingerprint without its source (requirement vs parameter) | **missed** |
   | M02 | PLAN row changes ignored | caught |
   | M03 | a stored row that is missing now is not a change ("no longer computed" lost) | **missed** |
   | M04 | IN_REVIEW revisions treated as never stale | **missed** |
   | M05 | preview: a DESIGN_WIDE change also reaches points that override it | **missed** (preview false stale only) |
   | M06 | rule results looked up by a non-string instance id | caught |
   | M07 | envelope rule reads only the first point | caught |
   | M08 | report without the revision check | caught |
   | M09 | format-1 runs fingerprinted too | **missed** |
   | M10 | runs without fingerprints shown current | caught |
   | M11 | run-level `current` from the plan hash only | caught |
   | M12 | cache rows allowed for a FROZEN revision (guard) | caught |
   | M13 | transitivity one level only | caught |
   | M14 | an envelope rule's upstream looked up in its own (None) context — a rule over the envelope reading a method output is never staled | **missed** (the real code is right: probe C21) |
   | M15 | `stale_runs` counts every run | **missed** (tests have one run) |
   | M16 | `run_input` without the frozen-revision trigger | caught |
   | M17 | forced RLS / policy only on `run_input` | caught |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 | MET | Rows per output × context and per rule result; insert-only, forced RLS, frozen refused, FAILED none, second tenant none (author tests and my SQL probes) |
| 2 | PARTIAL | Computed by fingerprint comparison, flags on results — but an envelope rule's DESIGN_WIDE reads are not fingerprinted (PR-S3IMP-001) |
| 3 | MET | C01, C04, unrelated input (author) |
| 4 | PARTIAL | Per point and DESIGN_WIDE overrides right for methods (C03, C05, C09, C11); a rule over the envelope misses a DESIGN_WIDE change when every point overrides it (C16, C17) |
| 5 | MET with PR-S3IMP-002 | Never staled, nothing written by reads or preview; replay unchanged (S2 and format 2, real software); cache rows written while DRAFT stay after the freeze |
| 6 | MET | Exact summary, zeros without runs (author tests); C17 shows the summary inherits PR-S3IMP-001 |
| 7 | PARTIAL | Read-only (whole-database check), transitive, per context, malformed → 422; the preview inherits PR-S3IMP-001 (C17: 0) and answers 0 for unknown names (PR-S3IMP-003) |
| 8 | MET | Run level unchanged; stale ⇒ not current in every probe; non-current with no stale result reported |
| 9 | MET | Real old runs (S2-ST, S3-PLAN software) INCOMPLETE and take the run-level answer |
| 10 | PARTIAL | Cache equals the computed staleness after a save; insert/delete only; RLS — but rows remain for FROZEN revisions (PR-S3IMP-002) |
| 11 | MET for what I ran | 271 tests, ruff, OpenAPI; full suite not rerun (author: 2,554 passed, 267 skipped) |
| 12 | MET | Report with checklist, self-check and mutation table; this is the review |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3IMP-001 | **MAJOR** | `src/peep/analysis/impact.py::fingerprint_rows` (rule rows: `for rctx in ([ck] if ck else ctx_list)`) | **A result is shown current when it is stale.** A rule over the envelope is evaluated at DESIGN_WIDE (`check_constraint(…, ck or DESIGN_WIDE)`, `Bindings.lookup(key, None)` reads the design-wide value); every parameter read **outside** an aggregation is read at DESIGN_WIDE. The fingerprint records those reads only per operating point (layer, else the design-wide value). When every point overrides the value, a DESIGN_WIDE change changes the result and no fingerprint. The shipped TC-05 reads V_LL,req, headroom and modulation outside `min_over`; headroom and modulation are DESIGN_WIDE-only, but V_LL,req may also be entered per point when the requirement is allocated to TC-05's other input. Same class: an EACH_CONTEXT rule whose body aggregates over the envelope reads every point but is fingerprinted with its own point only (FIXTURE C18b). The save summary and the preview show the same false zero. The freeze is not affected (it uses the run-level rule, I-04), but `calc_stale`, `stale_reasons`, the report, the summary and the preview are wrong — the one direction the packet forbids | Probes C16, C17 (shipped TC-05: old run PASS +39.62 V shown current, new run FAIL −44.38 V), C18b | In `fingerprint_rows`, for a rule result over the envelope read the leaves **also at DESIGN_WIDE**: `for rctx in ([ck] if ck else list(dict.fromkeys([DESIGN_WIDE, *ctx_list])))`; for an EACH_CONTEXT rule whose definition contains an envelope aggregation (`min_over`/`max_over`/… with a single lambda argument) read the leaves in **every** point: `for rctx in (ctx_list if ck and _aggregates(e.definition) else [ck] if ck else …)`. `preview` needs no change for the DESIGN_WIDE rows (a DESIGN_WIDE change reaches read context DESIGN_WIDE). Tests: C17 (shipped TC-05) through HTTP — result stale, summary 1, preview 1; C18b; and the same as preview cases. Sweep: any other place that assumes a rule reads only per point (`_flagged`, `_range_errors` use the points; check whether they must also look at DESIGN_WIDE). State in DR-067 item 2 that an envelope rule's non-aggregated reads are DESIGN_WIDE reads | — | NEW |
| PR-S3IMP-002 | MINOR | `migrations/sql/0020_impact_engine.sql` (`tr_stale_index_guard`); `impact.rebuild_cache`; RC-097, DR-067 item 4, AC 10 | Cache rows written while the revision was a DRAFT stay after submit and freeze, and can then never be deleted (the guard refuses DELETE for FROZEN). A frozen revision keeps rows that call its results stale, contrary to "DRAFT and IN_REVIEW only" (AC 10, RC-097) and ST-8. No API reads them, so no wrong answer today | Probe: after a stale save, a run, submit and freeze → `wp5.stale_index` holds METHOD 6 + RUN 1 rows for the FROZEN revision; DELETE as `peep_wp5` → REVISION_FROZEN | Delete the revision's cache rows in the freeze (or submit) transaction through a WP5 port function (`impact.drop_cache(c, revision)`, called while the state is still IN_REVIEW, which the guard allows); add a test: after freeze, zero rows for the revision. Alternatively let the guard allow DELETE (only) when FROZEN/SUPERSEDED and clean up at freeze | — | NEW |
| PR-S3IMP-003 | MINOR | `impact.parse_changes`, `impact.preview`; AC 7 | The preview answers 200 with "nothing would go stale" for a change it cannot match: a misspelt definition (`port.ac_3ph.P`), an element that does not exist (`sys/inverter[9]:AC_OUT`), an operating point that does not exist (`ENV-S3/OP9`), `design_wide` in lower case. A version that does not exist (`port.ac_3ph.p@9.9.9`) is accepted and stripped. A user checking "what would this change touch" gets a false all-clear | Probe: five requests → 200, `would_stale_outputs` 0, 0, 0, 6, 0 | Validate each change against the revision: the definition key exists (and the version, if given, is a published version of it), the path is an element of the revision, the context is DESIGN_WIDE or an operating point of the revision; otherwise 422 REQ_SCHEMA_INVALID with `field: changes[i].definition|path|context`. One negative test per field | — | NEW |
| PR-S3IMP-004 | MINOR | `tests/db/test_s3imp_api.py` | Seven planted defects pass every test (table above). The real code is right for M03, M05, M14 (my probes C14, C21 and the preview probes), so these are test gaps, not code defects; M01 and M09 are near-equivalent (a source change without a value change does not change a result; fingerprints on a format-1 run would be unused) | Planted-defect table | Add: (a) an analysis removed from the plan → only its results stale, reason "no longer computed" (kills M03); (b) a rule over the envelope reading a method output, an upstream input changed (C21, kills M14); (c) preview of a DESIGN_WIDE change with an OP1 override names only OP2 (M05); (d) an IN_REVIEW revision whose rule becomes stale when a newer definition version with a range is published (C15 in review, M04); (e) a summary with two runs, one stale (M15); (f) a format-1 run (`PLAN_VERSION` 1) stores no rows (M09) | — | NEW |
| PR-S3IMP-005 | MINOR | `migrations/versions/0020_impact_engine.py` (`down_revision = "0014"`); `task/S3-COMP` `0016_s3_components.py` (`down_revision = "0014"`) | Two heads at merge. Each branch alone has one head and passes; once both are on `main`, `alembic upgrade head` (used by `peep.db.deploy.migrate`, every DB test and the deploy) fails with "Multiple head revisions are present". The packet names the risk ("re-pointed at merge (one line)") but nothing would catch it | Run 6 | Whichever of S3-COMP and S3-IMP merges second re-points its first migration to the other's head. With S3-COMP first (it is ahead in review): in `migrations/versions/0020_impact_engine.py` set `down_revision = "0016"` and the docstring "Revises: 0016"; verified to give one head and a clean 0014 → 0016 → 0020 upgrade. If an S2-ST migration 0015 lands first, 0016 → `down_revision = "0015"` and 0020 → `"0016"`. Also add one test that `ScriptDirectory.get_heads()` has exactly one entry, so the next parallel migration fails in CI instead of on `main` | — | NEW |
| PR-S3IMP-006 | OBSERVATION | `impact.compute` (`complete = False` for any run without rows); I-05 | Once a revision has one run stored before this software, its report and every save summary say INCOMPLETE for ever, even after new, fingerprinted, current runs (run 5). P.4: "An incomplete report blocks CR closure (WF-13)" — such revisions could never close a change request later | Cross-version probe | Owner question (add to I-05): should completeness count every run of the revision, or only the runs a gate uses (the latest run)? No change needed before the owner answers | — | NEW |
| PR-S3IMP-007 | OBSERVATION | `allocations._leaves` ("with a fixed bind"), `impact.fingerprint_rows`; OI-082 | Rule reads through object sets (`objects`/`children` with `__structure__`) or non-fixed binds are not fingerprinted. Today no run supplies `__structure__` and no shipped rule has such a leaf, so these reads cannot change with values; they will when structure or component bindings reach the evaluator. Also: a design that now has two producers of one binding (the next run fails) keeps its results current when the first producer by key is unchanged | Code read; shipped-package scan | Add both to OI-082 so S3-COMP / later stages fingerprint them | — | NEW |
| PR-S3IMP-008 | OBSERVATION | DR-067 | A unit change with the same SI value (15 mΩ → 0.015 Ω, 100 kW → 100 000 W) stales the results that read it (C07, C10): false stale, consistent with the run snapshot (which stores the entered unit), allowed by the packet | Probes C07, C10 | One sentence in DR-067 so the owner is not surprised | — | NEW |

### Faithfulness of I-01…I-06, RC-096, RC-097

| Item | Reading | Departure recorded? |
|---|---|---|
| I-01 / RC-096 (live report, no stored `chg.impact_report`) | Narrowest: P.4 ties the stored report to *accepted* changes, i.e. change management, out of S3 ("computational only") | Yes (RC-096, CONFLICT open) |
| I-02 / RC-097 (table, not a materialised view; only the save event wired; never read by the API) | Faithful; a materialised view cannot carry forced RLS; never reading the cache removes the lag risk | Yes — but the "DRAFT and IN_REVIEW only" statement is not true after a freeze (PR-S3IMP-002) |
| I-03 / RC-097 (preview without the new value: upper bound) | Safe direction; P.4's example carries old/new values | Yes |
| I-04 (freeze keeps the S2 run-level rule) | Narrowest; also the reason PR-S3IMP-001 cannot cause a wrong freeze | Yes (DR-067 item 3) |
| I-05 (old runs take the run-level answer, INCOMPLETE) | Matches P.4's own example | Yes; see PR-S3IMP-006 |
| I-06 / OI-082 (ST-3, ST-4, ST-5 runtime, ST-6 not per result) | Matches S.3 "impact engine v1 (computational only)" | Yes; extend with PR-S3IMP-007 |

PR-S3IMP-001 is not a departure but an engineering error: ST-2 says a value change stales every output "whose
`wp5.run_input` contains the changed (bindable, definition, context)", and TC-05's rows do not contain the
DESIGN_WIDE read it made.

### Other checks (no finding)

- Module ownership: `wp5.run_input` and `wp5.stale_index` are written only by WP5 code (`impact.py`, called from
  `runs.py` and the parameters route through WP5's service); WP3's values are read through WP3's port.
- Replay (S2 format, format 2, S2 golden, S3-PLAN chain): unchanged; `run_input` is in no hash.
- Runs without fingerprints (I-05): real old runs behave as stated.
- OpenAPI file equals the served schema; ruff clean.

## Validation-claims check

No simulation or physical validation is claimed. The author's test result, mutation table and requirement checklist
were spot-checked: several of the author's nine mutations match defects I planted and saw caught (transitivity M13, envelope points M07, frozen M12/M16, run-level current M11). The
checklist marks ST-2 and ST-7 MET; for rules over the envelope this is not so (PR-S3IMP-001). "A run with a stale
result is never current" holds in every probe.

## Items the reviewer could not verify

- The full suite on d6b1262 (not rerun by instruction).
- CI status on GitHub.
- How S3-COMP's component read-through values enter the fingerprints (packet risk 3): S3-COMP is not merged into this
  branch.
- Behaviour under real load (each `GET /runs/{id}` and `/results` computes the staleness of every run of the revision;
  each save computes it twice).

## Decisions the reviewer believes need the owner

Plain language, for the owner:

1. **Old results and the "complete" mark (PR-S3IMP-006, with I-05).** A design that still holds a calculation made
   before this update will always show its impact report as "incomplete", even after new calculations. Later, an
   incomplete report is meant to stop a change request from being closed. Options: (a) keep it as built — every
   calculation of the design counts; (b) count only the latest calculation of the design. Impact of (b): old
   calculations no longer block anything; they are still listed as "no fingerprints".
2. The author's I-01…I-06 stand as listed in `tasks/S3-IMP/DECISIONS.md`; none of them changes because of this review.
