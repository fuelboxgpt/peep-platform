# S3-ENV — Generated operating points — task packet

| Field | Value |
|---|---|
| Task | S3-ENV: envelope generators (corners, grid, named points) with stable context keys; runs over the generated set; governing context over generated points; regeneration with correct staleness; frozen content and replay |
| Packet status | Revision 0.1 **PROPOSED** (Claude, 2026-12-09). Not approved. Built on the owner's instruction of 9 Dec to continue and collect all questions; every choice is PROPOSED (DR-071, `DECISIONS.md` E-01…E-10) |
| Branch / base | `task/S3-ENV` on `task/S3-IMP` (ffacf78: S2 stage fixes → S3-PLAN → S3-COMP → S3-IMP) |
| Author / reviewer / approver | Claude / independent Claude agent (DR-061) / Owner |
| Parallel work | S3-LOSS, S3-THERM, S3-MAG on their own branches (merged later). This task uses **migration 0023** (down_revision 0020), **DR-071**, register rows from **OI-130** and **RC-130** |

## 1. Sources

| Source | What it says (quoted or summarised) |
|---|---|
| `tasks/S3-entry/S3_PLAN_AND_PACKET.md` §3 row 7 | "Envelope generators (E_parameters: corners, grid, named points) with stable context keys; runs over the generated set; governing context"; roadmap items "generated envelope points"; MM-05.06 |
| S_roadmap S.3 "S3" | Scope: "… generated envelope points; impact engine v1 (computational only)" |
| C_architecture C (MOD-05) | Internal component "MM-05.06 Context & envelope service"; S_roadmap MM-05.05 "Not responsible for … context generation (MM-05.06)" |
| E_parameters E.6 | "An envelope holds variable ranges, generators and named points. The generators are: CORNERS: the 2^n combinations of range bounds, filtered by declared exclusions …; SWEEP: a grid over selected variables; NAMED: explicit points; PROFILE: a weighted mission profile for energy efficiency." "Each generated context records its generator and parent envelope version. Re-generation with the same envelope version and generator settings gives identical context keys, so results stay comparable across runs." |
| E_parameters E.5 | "An OperatingContext of kind OPERATING_POINT is a vector of operating-variable values"; OP-001…OP-010 stay named points of ENV-INV-001 with legacy keys |
| E_parameters E.9 | Override precedence: package default, then DESIGN_WIDE, then the context-specific value (OPERATING_POINT) |
| B_concepts B.5 | "An UNKNOWN variable makes every dependent evaluation at that point UNKNOWN (AIB AP-12)"; ENVELOPE_AGGREGATE "with a pointer to the governing point" |
| D_methods_framework D.7 | "The governing context of an ENVELOPE_AGGREGATE result is the arg-max or arg-min, with ties broken by canonical context key" |
| D_methods_framework D.11.2 | `return Plan(order, contexts=generate_contexts(E), hash=H(snapshot, bindings, E))` |
| D_methods_framework D.14.1 | "A FIXTURE sweep for engineering study generates 5 load levels × 3 PF × 2 ambient = 30 contexts. `ac.three_phase_current` runs once on arrays of length 30 … I_L = 139.12 A at PF 1.00, 146.44 A at 0.95, 154.58 A at 0.90" |
| N_contracts N.2 | `POST /revisions/{id}/envelopes`, `POST /envelopes/{id}:generate` — Contexts — MOD-05 PC; N.3 I-3 "generate_contexts" |
| O_workflows WF (architecture) | "SA defines the operating envelope ENV-INV-001 (OP-001…010) and its generators (MOD-05 PC)"; event EnvelopeGenerated |
| T_governance DR-004 | "Operating contexts as key component — Per-context values and results; envelopes with generators" (PROPOSED) |
| `tasks/S3-PLAN/RESULT_r1.md` §6; DR-065 item 4; OI-064 | Extension point: "The run reads the contexts in `runs.gather_inputs` (`op_keys`) and loops `ctx_list` in `run_plan` … Stable context keys are all the run needs"; evaluator 1.1.0 records the deciding branch of the governing context |
| `tasks/S3-IMP/RESULT_r1.md`, `RESPONSE_r1.md`; DR-067 | Staleness per (result, context) by fingerprints; envelope rules fingerprint DESIGN_WIDE and every point; a removed context makes its results "no longer computed" |
| CLAUDE.md | "UNKNOWN is never defaulted; out-of-validity results are reported, never extrapolated silently"; FIXTURE labels; each module owns its tables |
| `tasks/CL-07b/RESULT_r1.md` OQ-3 | `POST /envelopes/{id}:generate` was not served in S1/S2 ("S1 has no context generator") |

## 2. Scope

| In | Out (and where it goes) |
|---|---|
| A generation specification on an envelope: variable **ranges** (lo, hi, unit; optional binding of the variable to one parameter definition at one element), **generators** CORNERS, SWEEP, NAMED, an optional point limit | PROFILE (weighted mission profile, E.6): needs weights and an energy-efficiency aggregation; refused with a clear message (OI-130) |
| `POST /envelopes/{id}:generate` (N.2): stores the specification and (re)generates the envelope's OPERATING_POINT contexts; `GET /envelopes/{id}`; the context list shows each point's generation record | ENUM ranges and the "mode BATTERY ⇒ V_in irrelevant" collapse rule of E.6 (numeric ranges and point exclusions only; OI-131) |
| Stable, deterministic keys from the generator key and the point's coordinates (in SI), independent of order and units; per-point provenance (generator, kind, envelope version, generator software version, coordinates) | Binding the variables of hand-made named points (`POST /revisions/{id}/envelopes`) to parameters (OI-132) |
| A limit on generated points with a clear refusal; UNKNOWN bounds never defaulted (corner → UNKNOWN coordinate; sweep refused) | Variables as parameter definitions of bindable type `context` (E.5 text): the S1 model names operating variables per parameter package; the binding added here is the bridge (RC-130) |
| Runs read the bound values of each generated point in its context layer (UNKNOWN stays UNKNOWN, never the DESIGN_WIDE value); methods, rules, `max_over`/`min_over` and the governing context (with the deciding branch, OI-064) work over the generated set | Asynchronous generation, events (EnvelopeGenerated): no event infrastructure yet |
| Regeneration: disappeared points deleted (refused while they carry entered values), kept points keep their key, the reason of every change recorded; the impact engine stales the right results; the generate response carries the impact summary | UI screens (the API is ready for them) |
| Frozen designs: specification and generated contexts are content (content hash, copy); generation refused unless DRAFT; lockfile verification / replay regenerate from the stored specification and compare; tampering detected | Monte Carlo / tolerance corners of E.4 (method-level `uncertainty: CORNERS`): a different mechanism |

## 3. Acceptance criteria

1. **Generators (E.6).** `POST /envelopes/{id}:generate` with CORNERS (the 2^n combinations of the bounds of the selected variables, minus declared exclusions), SWEEP (a grid of `steps` evenly spaced values or explicit `values` per selected variable, minus exclusions) and NAMED (explicit points) creates OPERATING_POINT contexts of the envelope; each records generator, kind, envelope version, generator software version and coordinates.
2. **Stable keys (E.6 second paragraph).** The same specification gives identical keys (a second generate changes nothing); keys do not depend on the order of ranges, generators or values, nor on the unit a range is entered in (kV vs V); adding a range or a generator does not rename existing points; a change of a generator's range keeps the keys of the points whose coordinates are unchanged; every added or removed point has a recorded reason.
3. **Limit.** An envelope generates at most 1,000 points (a lower `max_points` may be set); a larger set is refused with `GENERATOR_POINT_LIMIT` naming the count and the limit, and nothing is written.
4. **UNKNOWN bounds (B.5, CLAUDE.md).** A corner at an UNKNOWN bound has that variable UNKNOWN; a method reading it gives UNKNOWN_INPUT at that point even when a DESIGN_WIDE value of the same binding exists. A SWEEP over a range with an UNKNOWN bound is refused with `ENVELOPE_RANGE_UNKNOWN`.
5. **Validation.** Range variables must be operating variables; a binding must name an INPUT definition that accepts OPERATING_POINT contexts and an element it applies to; the unit must have the definition's dimension; every generated value must lie inside the definition's validity range (`PARAM_RANGE_VIOLATION`); a malformed specification is 422 naming the field.
6. **Runs over the generated set (D.14.1).** A run evaluates methods at every generated point with that point's bound values: 5 loads × 3 PF × 2 ambient = 30 contexts; at 100 kW, 415 V: 139.12 A (PF 1.00), 146.44 A (0.95), 154.58 A (0.90). The plan document lists the generated points.
7. **Governing context.** A rule with `min_over` / `max_over` over generated points names a generated point as the governing context and records the deciding branch (OI-064).
8. **Regeneration and staleness.** After a range change and a regeneration, results at points that disappeared are CALC_STALE ("no longer computed"), results at unchanged points stay current, a rule over the envelope is stale; no result is falsely current (including when the DESIGN_WIDE value equals the old point value). The generate response carries the impact summary.
9. **Entered values protected.** A parameter write to a generator-bound binding at a generated point is refused (`GENERATED_VALUE_CONFLICT`); a regeneration that would delete a point carrying entered values is refused (`GENERATED_POINT_IN_USE`).
10. **Frozen designs.** Generation is refused on a FROZEN revision (`REVISION_FROZEN`) and on IN_REVIEW; the specification and generated contexts are part of the content hash and of the child-draft copy; replay of a frozen revision with generated points gives identical output hashes; lockfile verification regenerates the points from the stored specification; a tampered generated point is detected and the replay quarantined.
11. **Earlier designs.** A revision without a generation specification serialises, hashes and replays exactly as before (S2 golden hashes and the S3-PLAN replay tests pass unchanged).
12. **HTTP.** Tenant-scoped (another tenant gets 404), If-Match / ETag on generate, `GET /envelopes/{id}`; the OpenAPI file equals the served schema; `PEEP_REQUIRE_DB=1 pytest -q` and ruff pass.
13. **Report.** RESULT with requirement checklist, the 5-point self-check and a mutation check; independent review until ACCEPT (not the author's step).

## 4. Risks

| Risk | Mitigation |
|---|---|
| Changing serialisation or the run's input snapshot changes the hashes of frozen revisions | New fields are written only when a generation specification exists; S2 golden-hash and S3-PLAN replay tests unchanged (criterion 11) |
| A generated point UNKNOWN falls back to the DESIGN_WIDE value (silent default) | Explicit UNKNOWN in the context layer; test with a DESIGN_WIDE value present (criterion 4) |
| A removed point's result looks current because its context no longer exists | Impact engine: a result whose context is gone has no current rows → "no longer computed"; tested with an equal DESIGN_WIDE value (criterion 8) |
| Merge with S3-LOSS / S3-THERM / UI-02 | Changes to `runs.py` limited to one block in `gather_inputs`; no change to `planner.py` or `impact.py`; generator code in new files; `create_envelope` (changed by UI-02) not touched |
| Large envelopes slow runs | Limit of 1,000 points; enumeration bound before materialising |
