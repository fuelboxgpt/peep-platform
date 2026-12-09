# S3-IMP — Impact engine v1 (computational staleness) — task packet

| Field | Value |
|---|---|
| Task | S3-IMP: per-result staleness by input fingerprints, the impact report, the read-only impact preview and the impact summary of a parameter save |
| Packet status | Revision 0.1 **PROPOSED** (Claude, 2026-12-09). Not approved. Built on the owner's instruction of 9 Dec to continue and collect all questions; every choice is PROPOSED (DR-067, `DECISIONS.md`) |
| Branch / base | `task/S3-IMP` on `task/S3-PLAN` (3db5e4a) |
| Author / reviewer / approver | Claude / independent Claude agent (DR-061) / Owner |
| Parallel work | S3-COMP (`task/S3-COMP`: migrations from 0016, DR-066) and a possible S2-ST fix migration 0015. This task uses **migration 0020** and **DR-067**; register rows from **RC-096** and **OI-082** (lead's numbering note: S3-COMP uses OI-076…079, RC-093…095, DR-066, migration 0016; S3-PLAN OI-080, OI-081) |

## 1. Sources

| Source | What it says (quoted or summarised) |
|---|---|
| `tasks/S3-entry/S3_PLAN_AND_PACKET.md` §3 row 8 | "`wp5.run_input`, `wp5.stale_index`; staleness by input fingerprints (DR-033); per-result `CALC_STALE` (P-21, moved from S2); impact summary on a parameter save (PR-S2ST-007)"; roadmap items MM-06.08, I-12 (impact) |
| S_roadmap S.3 "S3" | Scope "impact engine v1 (computational only)"; micro-module MM-06.08; DB changes `wp5.run_input`, `wp5.stale_index`; interface I-12 (impact) |
| P_traceability P.1 | Computational dependency: "Derived; persisted per run as `wp5.run_input` rows (RECORD)" |
| P_traceability P.2 | "A derived record R … is stale … when the inputs R was computed from differ from the inputs S would supply"; "Each derived record stores an input fingerprint …; Staleness is evaluated by comparing fingerprints. Timestamps are not used"; rules ST-1…ST-8 |
| P_traceability P.4 | "`preview_impact(revision, changes)` evaluates a hypothetical change without writing (read-only)"; report fields `computational.stale_outputs`, `stale_constraint_results`, `by_definition`; `completeness` INCOMPLETE "when a dependency cannot be traced (for example an artefact with no input fingerprint …)" |
| N_contracts N.2 | `GET /revisions/{id}/impact-preview?changes=…` "Read-only impact", MOD-06; parameter save example response `"impact": {"stale_runs": 2, "stale_constraint_results": 7, "preview": "…"}`; I-12 `preview_impact` |
| T_governance DR-033 | "Staleness by input fingerprints — Fingerprint comparison, not timestamps or flags" (PROPOSED, gate S3 entry; owner question S3-Q4, unanswered) |
| Register OI-072 (S1 T2-09 / AIB P-21) | "a changed input marks only the dependent results CALC_STALE … per-result staleness needs the dependency graph of the impact engine; the N.2 impact summary (RC-088) comes with it" (deferred to S3). Note: the lead's brief names OI-071/T2-09; T2-09 is OI-072 (OI-071 is the junction-temperature item, S3-THERM) |
| Register RC-088 (PR-S2ST-007, S2 D-5) | Parameter-save body: option (c) "add it with the impact engine" — the recommendation was "(a) now, impact with S3" |
| `tasks/S3-PLAN/RESULT_r1.md` §6, DR-065 | Extension points: `planner.Plan.edges`, `.producers`, `Node.inputs`, `Node.outputs`; evidence `plan.methods[].depends_on`; the run's plan hash covers structural findings, ranges and unevaluated rules (S2-ST) |

## 2. Scope

| In | Out (and where it goes) |
|---|---|
| `wp5.run_input` (RECORD, insert-only, forced RLS): for every method output (analysis, operating context) and every rule result (instance, context or envelope) of a completed run, one fingerprint per value read per context, per input produced by another method (with its producer), and one for the consumer's plan entry (method and kernel hash; rule definition hash, inputs, unit signature, validity ranges, operating points of an envelope rule) | Structural staleness (ST-3) and component assignments (ST-4) beyond the values they supply — "computational only" (S.3); S3-COMP's read-through values enter the fingerprints automatically through the input snapshot |
| Per-result `CALC_STALE` by fingerprint comparison with the state the DRAFT supplies now (ST-1, ST-2 transitive, ST-7 per context, ST-8 frozen never staled), with reasons | ST-5 runtime-version staleness (evaluator, planner): the run-level rule of S2 is kept (runtime pins at submit); ST-6 evidence and approval staleness (no approvals yet) |
| `wp5.stale_index`: cache of the computed staleness, keyed by the state fingerprint, rebuilt on change events (a parameter save) | Event bus (EV-ParameterValuesChanged, EV-ImpactComputed): no event infrastructure yet |
| HTTP: impact summary in the `PUT /parameters` response body (RC-088 option c); `GET /revisions/{id}/impact` (the report the summary links to); `GET /revisions/{id}/impact-preview?changes=…` (N.2, P.4; writes nothing); stale flags on `GET /runs/{id}/results` and a staleness summary on `GET /runs/{id}` | Stored `chg.impact_report`, change class proposal (P.5), cross-domain sections (P.4) — change management, later stages |
| Run-level staleness (`latest_run().current`, freeze P-checks, `stale_list`) unchanged and reconciled with per-result staleness | Child drafts inheriting records (ST-8 second sentence): runs are not copied to a child draft today |

## 3. Acceptance criteria

1. A completed run stores `wp5.run_input` rows for each method output (analysis × context) and each rule result; the table is insert-only (update and delete refused), has forced row-level security, refuses rows for a FROZEN revision, and a second tenant sees none of them. A FAILED run stores none.
2. Staleness is computed by comparing fingerprints (DR-033; P.2 ST-1), never stored as a flag on a RECORD row: `GET /runs/{id}/results` returns `calc_stale` and `stale_reasons` for every method output and rule result.
3. Multi-level chain (ST-2): in a run of `ac.three_phase_current` → `mod.index` → `ripple.dc_current_2l` → `cap.esr_loss`, changing an input of `ac.three_phase_current` (P) marks stale its output and, transitively, the ripple current and the ESR loss — not the modulation index; changing an input that no result read marks nothing stale; changing the ESR marks only the ESR loss.
4. Operating-point granularity (ST-7): changing a value in one operating point marks stale only that point's results (and a rule result taken over the envelope); the other point stays current. A DESIGN_WIDE change reaches every point that does not override it.
5. Frozen revisions are never staled (ST-8): a frozen revision reports every result current and nothing is written; replay of frozen revisions (S2 format and format 2) is unchanged.
6. The impact summary is in the parameter-save response body (N.2 example; RC-088): `stale_runs`, `stale_outputs`, `stale_constraint_results`, the counts that this save made stale, and the link to the report. A save without runs costs no impact computation and reports zeros.
7. `GET /revisions/{id}/impact-preview?changes=…` answers which current results a change of (path, definition, context) would make stale, transitively and per context, and writes nothing; malformed changes are 422.
8. Run-level staleness is unchanged (existing tests pass); reconciliation: a run with a stale result is never current; a run can be non-current with no stale result (an input no result read changed), and the report says so.
9. A run stored before this task (no `run_input` rows) is reported with completeness INCOMPLETE and its results take the run-level answer (P.4).
10. `wp5.stale_index` holds, after a parameter save, exactly the computed staleness for the current state fingerprint; it is a cache (insert and delete only, DRAFT and IN_REVIEW only, forced RLS) and the API never answers from it alone.
11. `PEEP_REQUIRE_DB=1 pytest -q` and ruff (CI scope) pass; the OpenAPI file equals the served schema.
12. RESULT report with requirement checklist, 5-point self-check and mutation check; independent review until ACCEPT (not the author's step).

## 4. Risks

- **Cost on every save.** The summary needs two staleness computations (before and after). Bounded: a revision without runs returns zeros without computing; the computation reads the same inputs a run reads.
- **Migration numbering.** 0020 revises 0014 on this branch; when 0015–0019 land first, `down_revision` of 0020 is re-pointed at merge (one line).
- **Fingerprint drift with S3-COMP.** Component read-through adds bindings and sources; both are inside the fingerprint, so a changed component value stales its readers. A new kind of input that is not a binding would need a new fingerprint row kind.
- **Two staleness answers.** Run-level (S2, whole snapshot) and per-result (this task) can differ in one direction only (criterion 8); stated in DR-067 and tested.
