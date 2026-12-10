# Result report — S3-SEL — round 1

Fields follow the EWO author-report contract (EWO design §8.2). Reports are claims; the evidence is named.

| Field | Value |
|---|---|
| Task ID | S3-SEL (component selection; packet `tasks/S3-SEL/TASK_PACKET.md`, PROPOSED) |
| Round | 1 |
| Branch / head commit | `task/S3-SEL` (from `task/S3-INT` 55c4fce); code `85c7b50`, `80f6393`; merge of `task/S3-INT` a89a2ef (S3-THERM and S3-ENV round-2 fixes) `f63459d`; head: the commit that adds the post-merge test and this report's final state |
| status | COMPLETED (every packet criterion met; owner questions in `DECISIONS.md`, none blocking the build) |
| CI result on head commit | local runs, see "verification_performed" (no pull request, as instructed) |

## summary

> Round 1 review (`REVIEW_claude_S3SEL_r1.md`, REWORK_REQUIRED) is answered in `RESPONSE_r1.md`; the corrections are
> listed there. Statements below that the review corrected are marked.

MM-07.06 selection service (`src/peep/components/selection.py`) with four NEW routes. A selection request names target
positions (the six switches, or the output inductor `l_out`), optional scratch-only positions, 1–20 candidate
component revisions, hard-screen criteria (rule keys) and 1–4 objectives. Every candidate is evaluated in a **scratch
scope**: one REPEATABLE READ transaction that is always rolled back, holding a verified copy of the DRAFT design (WP2's
new `scratch_copy` port); each candidate runs in a rolled-back savepoint — assigned through WP4A's assignment port (the
pre-screen), envelopes regenerated (S3-ENV), WP5's normal run service (`scratch=True`). The **hard screen** records every
rejection (run failed, HARD rule FAIL/UNKNOWN/ERROR with code, criterion not evaluated, solver group not converged,
any method output not OK, objective unavailable); the feasible candidates form a **Pareto front** with deterministic
ties; the **selection report** is a content-addressed artefact plus insert-only RECORD rows (migration 0024). **Apply** is
a separate command (If-Match required, rationale, not stale) that writes the assignment at the target positions with the
decision record in one transaction. The S3-MAG core search runs as a selection over library cores (M-02 option b),
without deleting the candidate positions. **B-02: NFR-005 not verified (proxy
measurement)** — impact preview at 37.5 k fingerprint nodes / 55.3 k edges of a per-(binding, context) graph on the
2-level design: median 2.95 s, max 2.99 s over 5 requests (reviewer: 2.39 s / 2.47 s over 10); NFR-005 counts the
per-binding graph of an NPC + 3-stage design and names a p95 (details below). One defect of an
earlier task was found and fixed (CL-S3SEL-001: run currency of designs with curves).

## files_changed_claimed

| Path | Change |
|---|---|
| `src/peep/components/selection.py` | NEW: request parsing, scratch scope, screen, objectives, Pareto ranking, report, apply |
| `src/peep/api/routes/selection.py`, `src/peep/api/models_components.py`, `src/peep/api/app.py` | NEW routes `POST/GET /revisions/{id}/selections`, `GET /selections/{id}`, `POST /selections/{id}:apply`; models |
| `migrations/sql/0024_s3_selection.sql`, `migrations/versions/0024_s3_selection.py` | NEW `comp.selection_report`, `comp.candidate_evaluation`, `comp.selection_decision` (insert-only, RLS, grants to `peep_wp6`) |
| `src/peep/revision/service.py` | NEW port `scratch_copy` (scratch variant + DRAFT copy, verified; refuses outside an open transaction) |
| `src/peep/revision/state_port.py` | NEW `revision_version` (read without a lock) |
| `src/peep/design_model/assignments.py` | `assign` body extracted to the port functions `editable`, `assign_position`, `assignment_infos` (rules unchanged); the service calls them |
| `src/peep/design_model/revision_port.py` | NEW `component_positions` |
| `src/peep/analysis/rule_instances.py` | NEW `instantiated` (rule key → instance paths) |
| `src/peep/analysis/runs.py` | `RunServiceImpl(…, scratch=False)`: `_uow` is a `scratch_unit_of_work` in a scratch scope (5 lines) |
| `src/peep/parameters/generation.py` | `EnvelopeGenerationImpl(…, scratch=False)`, same pattern (5 lines) |
| `src/peep/analysis/impact.py` | CL-S3SEL-001: run-level `current` hashes `runs.input_document` (1 line + comment) |
| `src/peep/components/fixtures.py`, `packages/components/fixture_selection_variants.json` | NEW FIXTURE selection candidates derived from the FIXTURE devices by stated factors (7 variants) |
| `contracts/errors/error_codes.json` | `PRECONDITION_REQUIRED` (428), `SELECTION_STALE`, `SELECTION_CANDIDATE_REJECTED`, `SELECTION_ALREADY_APPLIED` (409), `EMPTY_FEASIBLE_SET` (result status) |
| `contracts/openapi/peep-api.v1.json` | regenerated (4 routes) |
| `tests/db/test_s3sel_api.py`, `tests/analysis/test_s3sel_ranking.py`, `tests/db/test_s3sel_bench.py` | NEW tests and benchmark |
| `tests/api/test_api_contract.py`, `tests/db/test_s2st_api.py`, `tests/contracts/test_migration_heads.py` | route map, 404 sweep (`selection_id`), head 0024 |
| `docs/adr/DR-072.md`, `register_data.py` (DR-072, RC-141…144, OI-141…146; notes on RC-109 and OI-133) and the generated register files | records |
| `tasks/S3-SEL/TASK_PACKET.md`, `DECISIONS.md`, `RESULT_r1.md` | task records |

## acceptance_criteria (packet §3)

| AC | Met? | Evidence |
|---|---|---|
| 1 request, idempotency | MET | `test_the_request_is_checked_against_the_revision_and_is_idempotent` (unknown position, two roles, overlap, duplicate/unknown candidate, criterion and margin rule not instantiated, duplicate objective, bad kind, wrong field; no key; 404; same key 200 same id; other body `IDEMPOTENCY_KEY_REUSED`; named and unknown objective context); `test_s3sel_ranking.py::test_malformed_requests_name_the_field` (10 cases) |
| 2 pre-screen | MET | `test_the_switch_selection_screens_ranks_and_records_every_candidate`: core at a switch → `ASSIGNMENT_REFUSED`/`COMPONENT_ROLE_MISMATCH`, OPEN revision → `COMPONENT_REVISION_OPEN`, stage PRE_SCREEN, no run hashes |
| 3 evaluation screen | MET | `test_an_entered_junction_temperature_without_the_thermal_analysis_rejects_with_the_rule_status` (after the merge: entered T_j, no thermal analysis → T_j rules UNKNOWN at OP1 → `HARD_RULE_UNKNOWN`, rejected, EMPTY_FEASIBLE_SET); switch test: 650 V → `HARD_RULE_FAIL` TC-03 at all six switches, margin 650·0.8 − 900 = −380 V, and `MISSING_COMPONENT_DATA`; T_j,max 125 °C → `HARD_RULE_FAIL` `thermal.tj_limit_t`, −3.3 K at OP1 (118.3 °C, TV-G08-001); R_th × 4 → `SOLVER_NOT_CONVERGED`; `test_s3sel_ranking.py::test_the_screen_rejects_every_listed_status_and_keeps_soft_failures_as_warnings` (UNKNOWN code, criterion, OUT_OF_MODEL_RANGE, divergence, SOFT as warning, run FAILED) |
| 4 design never mutated | MET | `test_the_scratch_scope_never_changes_the_design_and_results_are_deterministic`: revision (version, ETag, hashes), lockfile, assignments, rule instances, parameters, envelopes, impact report, variant's revisions and product's variants equal before/after; row counts of 13 tables (runs, outputs, run inputs, results, evidence, assessments, assignments, section D pins, contexts, entity registry, audit events, revisions, variants) equal; the design run stays current; the release check after the selection equals the one before (ids masked) and names no candidate; `test_the_core_search…` (empty positions stay empty) |
| 5 envelopes regenerated | MET | same test: each candidate's objective covers every context of the design run (OP1 + 4 generated) |
| 6 Pareto, determinism | MET | switch test: front LSW150 (1), LSW (2), LSW-TWIN (3, equal vector, by reference); base dominated by LSW and twin; HRTH by base, LSW, twin, not LSW150; scratch test: reversed request order → same front, objectives, result digests and output hashes; the base part's scratch objective equals the design run's sum per context and its output hash; `test_s3sel_ranking.py` (dominance, ties, order in both senses, three objectives) |
| 7 empty set | MET | `test_no_feasible_candidate_gives_an_empty_set_with_the_binding_constraints` |
| 8 report as evidence | MET | switch test (artefact: request, design snapshot and version, software versions, rule results, solver groups, own outputs, run hashes with note, flags, every rejection > 100 while the row keeps 100 + TRUNCATED); `test_selection_records_are_insert_only_and_the_artefact_is_verified_on_read` (no UPDATE/DELETE privilege; owner meets `RECORD_IMMUTABLE`; tampered artefact → 409 `ARTIFACT_HASH_MISMATCH`) |
| 9 apply | MET | `test_apply_is_a_separate_command_with_if_match_and_the_decision_record`: nothing assigned by the selection; 428 without If-Match and with `*`; rejected candidate 409; non-candidate 422; blank rationale 422; stale If-Match 409; unknown selection 404; refusals leave the ETag; success → six switches, other positions unchanged, new ETag, decision (`on_front`, SELECTED, rationale); second apply 409; the design run after apply equals the reported objectives (loss per context, minimum T_j margin); changed design → `SELECTION_STALE`, `current` false; dominated candidate applied with `on_front` false; frozen revision → `REVISION_FROZEN` (frozen test) |
| 10 cores (M-02 b) | MET | `test_the_core_search_runs_as_a_selection_over_library_cores`: candidate positions emptied in the design; CORE-A, CORE-B rejected (`mag.core_choice` FAIL, `b_pk` OUT_OF_MODEL_RANGE at `l_out`); CORE-C and FIXTURE CORE-C-L on the front (flux vs loss); CORE-C copper loss 134.4 W at OP1 (G-10 worksheet); apply writes `l_out` only |
| 11 frozen, tenant, AI, replay | MET | `test_frozen_revisions_tenants_and_ai_actors_are_refused_and_replay_is_untouched` (another tenant 404 ×4; AI start/apply `STATUS_NOT_PERMITTED` through the service — the HTTP API has no AI login; IN_REVIEW `REVISION_NOT_EDITABLE`; FROZEN `REVISION_FROZEN` for start and apply; section D without the candidate; replay REPRODUCED) |
| 12 B-02 | MET as worded; **NFR-005 not verified (proxy measurement)** | `tests/db/test_s3sel_bench.py` with `PEEP_BENCH=1` |
| 13 HTTP and contracts | MET | OpenAPI `--check` up to date; `test_api_contract.py` (route map), `test_s2st_api.py` 404 sweep, `test_code_sweep.py`; full suite and ruff below |
| 14 records | MET | DR-072, RC-141…144, OI-141…146, `DECISIONS.md` SEL-01…12, this report |

## Benchmark B-02 (NFR-005)

Source: A_product NFR-005 "Impact preview ≤ 3 s at 10,000 instance nodes / 50,000 edges (PROPOSED). Instance graphs are
derived per method-binding, not per (method, context)"; R.5 "Benchmark B-02 on a synthetic NPC + 3-stage design". B-02
is an impact-preview benchmark (RC-143). Measured with `PEEP_BENCH=1 pytest tests/db/test_s3sel_bench.py -s`
(`nice -n 10`), through HTTP (`GET /revisions/{id}/impact-preview?changes=[r_th_ha DESIGN_WIDE]`, round trip included):

| Item | Value |
|---|---|
| Design | S3-INT 2-level reference inverter + TC-03, OP1 + SWEEP 14 × 13 (PF 0.95…1.0, T_amb 25…40 °C) = 183 operating points; FIXTURE data |
| Graph of one run (`wp5.run_input`) | 4,581 result nodes + 32,950 input nodes = **37,531 nodes**; **55,296 edges** (15,372 between results) |
| Impact preview (5 requests) | **median 2.946 s, max 2.988 s, min 2.715 s**; 11,346 outputs would go stale |
| Impact report (5 requests) | median 2.272 s, max 2.313 s |
| One run of the design | 145.5 s (≈ 0.8 s per operating point; OI-133) |
| Selection, 2 candidates | 290.8 s (144.3 s and 144.8 s per candidate) |
| Machine | 2 CPUs shared with other agents (load average 2.1–2.3 during the run), Python 3.13.18, PostgreSQL 16 |

Reading (corrected after review PR-S3SEL-008): **NFR-005 not verified (proxy measurement).** The five requests stayed
under 3 s by 0.01–0.29 s on a loaded machine (the reviewer's 10 requests: median 2.39 s, max 2.47 s), but five or ten
requests give no p95, and the graph is not the one NFR-005 counts. Three caveats: (1) the design is the 2-level reference, not the NPC + 3-stage design R.5 names (OI-145);
(2) this engine's graph is per (method binding, context), i.e. larger than the per-binding graph NFR-005 assumes for the
same design, while the result nodes alone (4,581) are below 10,000; (3) NFR-005 itself is PROPOSED. On the 5-context
reference design a selection takes about 4–7 s per candidate on this machine (`test_s3sel_api.py` durations; small
bench: 7.1 s and 6.5 s under load).

## Mutation check

Each mutation applied alone in a copy of the tree (`/tmp/s3sel_scratch/mut.py`), the named tests run, the copy discarded.

| Mutation | Result |
|---|---|
| M1 equal objectives count as dominating | KILLED (`test_s3sel_ranking.py`) |
| M2 MAX sense not inverted in the order | KILLED (ranking) |
| M3 HARD UNKNOWN/ERROR not rejected | KILLED (screen) |
| M4 solver groups not screened | KILLED (screen) |
| M5 non-OK outputs not screened | KILLED (screen) |
| M6 worst context replaced by best | KILLED (objectives) |
| M7 rule margins taken from every position | KILLED (objectives) |
| M8 named criteria not checked | KILLED (screen) |
| M9 scratch transaction committed instead of rolled back | KILLED (`test_the_scratch_scope…`) |
| M10 apply skips the staleness check | KILLED (`test_apply…`) |
| M11 apply also writes the scratch positions | KILLED (`test_the_core_search…`) |
| M12 CL-S3SEL-001 reverted | KILLED (`test_the_scratch_scope…`: the design run reported not current) |
| M13 an empty front reported COMPLETED | KILLED (`test_no_feasible_candidate…`) |
| M14 envelopes not regenerated in the copy | SURVIVED at first: on every reachable state the copy already carries the points its specification gives (S3-ENV stable keys), so skipping the regeneration changed no result (an equivalent mutant). The regeneration outcome is now recorded per candidate (`run.envelopes_regenerated`: envelope, added, removed, kept) and asserted; **KILLED** after that (`test_the_scratch_scope…`) |
| M15 a pre-screen refusal not recorded (candidate evaluated anyway) | KILLED (`test_the_switch_selection…`) |
| M16 If-Match not required on apply | KILLED (`test_apply…`) |

## finding_responses

| Finding ID | Response | Justification | Action / commit |
|---|---|---|---|
| CL-S3SEL-001 (self-finding) | ACCEPTED, fixed | `impact.compute` hashed `{"bindings", "sources"}` for the run-level `current` while a run with component curves stores `runs.input_document` (with `curves`, S3-LOSS DR-068): every run of a design with curves was reported not current right after it ran (`GET /runs/{id}` staleness, impact report). Found when the S3-SEL test asserted the design run stays current | `impact.py` hashes `R.input_document(inputs)`; proved by `test_the_scratch_scope…` (fails without it: M12); swept below |

## verification_performed

| Kind | What | Evidence reference |
|---|---|---|
| UNIT_TEST_RUN | `tests/db/test_s3sel_api.py` (8 tests) | 8 passed in 244 s before the merge |
| UNIT_TEST_RUN | after merging `task/S3-INT` a89a2ef: `tests/db/test_s3sel_api.py` (9 tests) + `tests/analysis/test_s3sel_ranking.py` | 25 passed (the new test was corrected once: T_j takes OPERATING_POINT contexts only) |
| UNIT_TEST_RUN | `tests/analysis/test_s3sel_ranking.py` | 16 passed |
| UNIT_TEST_RUN | targeted: `test_s3imp_api`, `test_s3int_api`, `test_s3comp_api`, `test_s3env_api`, `test_s2st_api`, `tests/contracts`, `tests/api`, `tests/analysis` after the code changes | 1709 passed, 1 xfailed (the OI-140 strict xfail) in 548 s |
| CALCULATION | B-02 full size (`PEEP_BENCH=1`) | above; JSON in the session (`b02.json`) |
| UNIT_TEST_RUN | full suite after the merge (tree of the head commit except this report line), `PEEP_REQUIRE_DB=1`, PostgreSQL 16, `nice -n 10` | **3060 passed, 267 skipped, 1 xfailed** (the OI-140 strict xfail) in 2201 s, exit 0 (baseline after the merge 3025 passed). A first full run before the merge was stopped at 62 % without a failure when the merge instruction arrived |
| STATIC_REVIEW | `ruff check src tests migrations tools` | All checks passed |
| BUILD | `python -m peep.api.openapi --check` | up to date |
| STATIC_REVIEW | services reached inside the scratch scope write no audit event (no audit trigger on the touched tables; `audits_frozen_writes` skips scratch services), so the tenant's audit-chain head is never held by a selection (confirmed by the reviewer: the audit sequence did not move). **Corrected (PR-S3SEL-002):** the claim that the scratch scope blocks no one was wrong for component reviews and approvals (FK locks); fixed and tested in round 1 | `grep` of `audit_event` writers in `src` and `migrations/sql`; `tasks/S3-SEL/RESPONSE_r1.md` |

## merge of task/S3-INT a89a2ef (lead instruction)

Normal merge (`f63459d`). Conflicts: `register_data.py` (two hunks, resolved row by row: DR-071 and OI-134 from S3-INT's
round 2, DR-072 and the OI-133 measurement note from S3-SEL; registers regenerated with `build_registers.py`, the
generated CSV/xlsx/T_governance taken from S3-INT and rebuilt), `generation.py` (imports: `scratch_unit_of_work` and
`resolve_bindable` both kept). `error_codes.json` merged without conflict: 107 codes, no duplicate, S3-SEL's five and
the round-2 codes (e.g. `DUPLICATE_QUANTITY_BINDING`) present. After the merge every S3-SEL test passes unchanged; the
behaviour changes named by the lead (a non-converged or unstable group makes the assessment INCOMPLETE; an entered T_j
without the thermal analysis gives UNKNOWN on the T_j rules) both reach the selection as rejections with a reason
(`SOLVER_NOT_CONVERGED` for the R_th × 4 candidate; `HARD_RULE_UNKNOWN` in the new test), never a ranking. The B-02
figures and the mutation check were measured before the merge (code of `80f6393`); the merge changes `runs.py` (13 lines, convergence-record
checks), `generation.py` and other WP3 files, not `impact.py` nor the selection service; B-02 and the mutations were not
re-run after the merge (CPU budget), the full suite was.

## assumptions

- The S3-INT reference design with TC-03 values DESIGN_WIDE (V_dc,hi 800 V, k_v 0.8, overshoot 100 V: the H.5 worked
  example; FIXTURE) is a fair test design. With V_dc,hi entered at OP1 only (the S3-COMP helper) TC-03 is UNKNOWN at the
  generated points and every candidate is rejected (`HARD_RULE_UNKNOWN`) — correct behaviour, seen while building.
- "Every candidate's results" is met by the rule results, solver-group records, own-position outputs, every non-OK output
  and the result digest of all outputs (SEL-10), not by every output of every scratch run.

## open_questions

The owner questions SEL-01…SEL-12 in `DECISIONS.md` (all built to the recommended option), and M-02 (S3-MAG), which this
task does not answer: option (b) is now available; the positions stay.

## human_decisions_required

| ID | Decision | Recommendation | Blocking for |
|---|---|---|---|
| SEL-01…12 | see `DECISIONS.md` | as built | S3 exit |
| M-02 (S3-MAG) / OI-144 | remove the candidate-core positions now that (b) exists? | (b): remove in a later topology version | S3 exit |
| OI-145 / RC-143 | accept the B-02 measurement on the 2-level design for S3, re-measure on NPC in S4 | yes | S3 exit |

## Author self-check (tasks/README.md, mandatory)

1. **Every requirement checked against its source.** Each packet criterion quotes its source (§1 of the packet): H.5
   ("Candidate evaluation never mutates the design revision"; "record rejected (C0 - C1) with violated rule IDs";
   "F = all HARD PASS in all required contexts"; "Selecting a candidate is a command that creates a component
   assignment in DRAFT, with the decision record attached"), O.7 failures ("empty set with the binding constraints
   listed"), D.13 ("Every candidate, including the rejected ones … is recorded"), S3-THERM §5 ("rejected with that
   reason, never ranked"), NFR-005/R.5 for B-02. The requirements that cannot be met as written are put to the owner,
   not hidden: approval as a screen (RC-141, SEL-05), weights (RC-142, SEL-06), cost (OI-141), the B-02 design (RC-143,
   OI-145), run ids as candidate evidence (RC-144, SEL-10), the derating pre-screen (OI-146).
2. **Every claim checked against code and tests.** The acceptance table names the asserting test for each claim; the
   B-02 table is the benchmark's JSON output; the mutation table is the script's output; the file list is `git diff
   55c4fce --stat`.
3. **Public path.** The selection tests go through HTTP and PostgreSQL only (library entry, design, rule instances,
   selections, apply, runs, freeze, replay); SQL is used only to tamper (artefact), to count rows across tenants and to
   prove the database refuses record changes. The AI-actor refusal goes through the service (no AI login exists in the
   HTTP API, as in S3-COMP). The pure ranking tests are in addition, not instead. Every fix is proved by a test that fails
   without it (mutation table: M9–M16 and M12 for CL-S3SEL-001).
4. **Owner decisions word for word.** S3-Q2 (a): FIXTURE devices only — the new candidates are FIXTURE variants derived by
   stated factors. S3-Q3 (a): multiplicity on the assignment — candidates keep the position's multiplicity. N-01: an AI
   actor neither starts nor applies a selection. N-115: apply carries If-Match (here required). DR-061: no review is
   claimed. M-02 unanswered: positions kept. Nothing is marked APPROVED; every row is PROPOSED.
5. **Defect classes swept.** (a) CL-S3SEL-001 — an input hash computed differently from the run's: every place that
   hashes bindings and sources was searched (`grep '"bindings": inputs.raw'`): only `impact.compute` (fixed) and
   `runs.input_document` itself; the freeze link and `latest_run` use `runs.snapshot`, which already hashes
   `input_document`. (b) Services that cannot run inside a scratch transaction (`unit_of_work` needs an idle connection):
   every service the selection calls was given the existing `scratch_unit_of_work` pattern of S1 (runs, envelope
   generation) or is called as a port function inside the open transaction (copy, assignment); no other service is
   reached. (c) Assignment rules duplicated: none — the service and the selection call the same `assign_position`.
   (d) Writes that would outlive or block the scratch scope: audit events (none, static review above), artefacts (the
   scratch runs' artefacts are rolled back with the transaction; only the report's artefact is stored, after it).
