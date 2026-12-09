# Review — S3-IMP (impact engine v1) — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus 5.5), no part in the authoring; task review, 2026-12-09 |
| Reviewed branch / commit | `task/S3-IMP`, head 3981c0e; fixes `b768c60..3981c0e` (merges of S3-PLAN 7f18ce6 and S3-COMP 33636a5; migration 0020 re-pointed to 0016) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-IMP/REVIEW_claude_S3IMP_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (I-01…I-07); `docs/adr/DR-067.md` (diff); register row OI-082; `git diff b768c60..3981c0e` for `src/peep/analysis/impact.py`, `runs.py`, `revision_port.py`, `read_through.py`, `src/peep/revision/service.py`, `tests/db/test_s3imp_api.py`, `tests/contracts/test_migration_heads.py`; `src/peep/analysis/evaluator/engine.py` (`_call`, `_agg`, `_lambda`), `evaluator/values.py` (`Bindings.lookup`); `runs.py` (`check_rules`, `_range_errors`, `_flagged`, `_reader`, `_validity`); `contracts/schemas/domain/expression_ast.schema.json` (function list), `constraint_definition.schema.json` (context modes); the round-1 probes and mutation runner in `/tmp/s3imp-review/` |
| Outcome | **ACCEPT** — every round-1 finding is closed and verified through HTTP; no false current in any probe, old or new. One new MINOR finding (PR-S3IMP-009: the author's statement that the envelope range check "is not a wrong result" is not right — a new run can give PASS on an out-of-range value; pre-existing S2-ST code, one-line fix recommended) and one observation for the S3-LOSS merge (PR-S3IMP-010) |

## Validation runs (by the reviewer)

PostgreSQL 16 at `/tmp/pg5555`, `PEEP_REQUIRE_DB=1`, on scratch copies of 3981c0e under `/tmp/rev-loss-imp/`
(`imp_copy` for probes, `imp_mut` for planted defects). The full suite was not rerun (instruction; author: 2,658 passed,
267 skipped).

1. New and changed test files:
   `pytest -q tests/db/test_s3imp_api.py tests/contracts/test_migration_heads.py tests/api/test_api_contract.py tests/contracts/test_shipped_packages.py tests/db/test_parameters.py`
   → **319 passed in 86.98 s**.
2. `ruff check` (src, the changed tests, contracts, migrations) → **All checks passed!**; `python -m peep.api.openapi --check`
   → **openapi: up to date**; `python docs/architecture/registers/build_registers.py` → every CSV, `T_governance.md` and
   `Y_appendix_A.md` byte-identical to the branch.
3. **Round-1 probe file rerun** (`test_zz_review_imp.py`, same oracle: after each change, every output or rule result that
   differs in a new run must be stale in the old run) → **37 passed, 1 failed**. The failure is the probe C15 itself: it
   publishes a FIXTURE `params.core` 1.4.0, which S3-COMP now ships (`PACKAGE_IMMUTABLE`); the case is covered by the
   author's new test (d) with 1.9.0 and by my probe RANGE2 below (old run stale on the new range). Results:

   | Probe | Round 1 | Round 2 |
   |---|---|---|
   | C01–C14, C19–C21 (chain, points, revert, UNKNOWN, producers, plan, DERIVED, requirement, envelope rule over a method output) | no false current | **no false current**, same stale sets |
   | C16 FIXTURE TC-91, DESIGN_WIDE read, every point overrides | TC-91 false current | **TC-91 stale** |
   | C17 shipped TC-05 (old run PASS +39.62 V, new run FAIL −44.38 V) | not stale; summary 0; preview 0 | **`calc_stale` true**; save summary `stale_constraint_results` 1, `newly_stale_constraint_results` 1; preview before the save `would_stale_constraint_results` **1** (my r2 probe); new run FAIL −44.38 V |
   | C18b EACH_CONTEXT + `min_over`, LOW decides HIGH | HIGH false current | **HIGH and LOW stale** |
   | Preview with a misspelt definition, missing element, missing point, unpublished version, lower-case `design_wide` | 200, "nothing" | **422 REQ_SCHEMA_INVALID** (all five) |
   | Cache rows after freeze | METHOD 6 + RUN 1 left | **none** |
   | Tenant isolation, roles, RLS, insert-only, preview writes nothing (md5 of every table), concurrent save | as round 1 | **unchanged** (all pass) |

4. **Further variants of the PR-S3IMP-001 class** (`test_zz_review_imp_r2.py`, HTTP, FIXTURE rules):

   | # | Rule | Change | Result |
   |---|---|---|---|
   | V1 | EACH_CONTEXT, `min_over` nested inside `abs()` | `v_dc_lo` LOW 500 → 650 V (both results FAIL → PASS) | HIGH and LOW stale; no false current |
   | V2 | EACH_CONTEXT, `min_over` inside a `(set, lambda)` `max_over` over objects | same | the rule evaluates to EXPR_TYPE_ERROR (object lambda); both stale (false stale only) |
   | V3 | EACH_CONTEXT, `max_over` of the ripple current (a method output) ≤ `i_dc` | PF OP2 0.9 → 0.6 | OP1 and OP2 stale, OP1 with reason "upstream …DC_LINK_RIPPLE_CURRENT in ENV-S3/OP2 is stale"; no false current |

   Only `max_over` and `min_over` aggregate over the envelope (`expression_ast.schema.json` function list; `engine._agg`
   with one argument), so `ENVELOPE_AGGREGATIONS` is complete; the detection is recursive and also fires for the
   two-argument object form (a superset, so only false stale).
5. **Item 2 — the envelope range check** (probe RANGE2, HTTP). FIXTURE rule TC-84 WORST_CASE_OVER_ENVELOPE:
   `v_dc_hi ≥ max_over(v_dc_lo)`, so `v_dc_hi` is read outside the aggregation, at DESIGN_WIDE. `v_dc_hi` entered
   DESIGN_WIDE 900 V and 800 V in both points; the pinned `params.core` gives it no range. Then a FIXTURE `params.core`
   1.9.8 gives it the range 0…850 V (a DRAFT reads it, PR-S2ST-013). Results: old run **stale** ("rule definition,
   inputs, units, validity ranges or operating points changed") — no false current. **New run: TC-84 PASS**, trace
   `port.dc_bus.v_dc_hi@…:DC_IN = 900 V` — evaluated on a value outside its declared range. Control: with the two point
   values set UNKNOWN (DESIGN_WIDE 900 V only), the same run gives **ERROR PARAM_RANGE_VIOLATION**. Entering 900 V now
   is refused (422), so the gap is reachable only for values entered before a range is published — the PR-S2ST-013
   path. See PR-S3IMP-009.
6. **Item 3 — component data** (TC-03 on six switch positions, FIXTURE IGBT, HTTP):

   | Change | Stale TC-03 results | Run `current` |
   |---|---|---|
   | multiplicity 1 → 3 at `leg[A]/S_lo` | that position only | false |
   | re-assign `leg[A]/S_hi` to the 650 V part, then back | 1, then 0 | true again |
   | unassign one position (oracle) | stale; no false current | false |
   | locked revision's `v_block_rated` changed in the database (1200 → 1000 V) | 6 of 6; oracle: no false current | false |
   | a fact that no rule reads changed in the database (`k_v_err`) | 0 | true |

   The claim holds. The staleness of a pinned-content change comes from the value read, not from the content hash in the
   source (that is the section D pin, unchanged by a tamper); a content change that no rule reads stales nothing, which
   is correct.
7. **Item 4 — merge resolution.** Register IDs: no duplicate; OI-070…083, RC-090…097, DR-060…067 each once (S2-ST
   OI-074/075; COMP OI-076…079, RC-093…095, DR-066; PLAN OI-080/081, RC-090…092, DR-065; IMP OI-082/083, RC-096/097,
   DR-067). `ScriptDirectory.get_heads()` → `['0020']`, chain 0020 → 0016 → 0014 (author test, passes). Clean upgrade
   with data: a database built and migrated to **0014** by the S3-PLAN software (S2 reference design run, submitted,
   frozen, replayed; plus a DRAFT run), then `migrate()` by 3981c0e → alembic **0020**, `wp2.lockfile_component_pin`,
   `comp.curve`, `wp5.run_input`, `wp5.stale_index` present; replay **REPRODUCED**, output hash d3ee97649aba,
   `component_hashes_ok` true; the old DRAFT run reads INCOMPLETE / NO_FINGERPRINTS and goes stale on a save, a new run
   is fingerprinted and current (I-05, I-07 behaviour as described).
8. **Item 5 — planted defects**, one at a time, against `tests/db/test_s3imp_api.py` + `test_migration_heads.py`
   (`/tmp/rev-loss-imp/mut_imp_r2.py`): **23 planted, 22 caught, 1 missed.**

   | # | Defect | Round 1 | Round 2 |
   |---|---|---|---|
   | M01 | VALUE fingerprint without its source | missed | **missed** (accepted by the author as near-equivalent; see note) |
   | M02 | PLAN row changes ignored | caught | caught |
   | M03 | a row missing now is not a change | missed | **caught** |
   | M04 | IN_REVIEW treated as never stale | missed | **caught** |
   | M05 | preview: DESIGN_WIDE change reaches overriding points | missed | **caught** |
   | M06 | rule results looked up by a non-string id | caught | caught |
   | M07 | envelope rule reads only the first point | caught | caught (re-planted in `rule_read_contexts`) |
   | M08 | report without the revision check | caught | caught |
   | M09 | format-1 runs fingerprinted | missed | **caught** |
   | M10 | runs without fingerprints shown current | caught | caught |
   | M11 | run-level `current` from the plan hash only | caught | caught |
   | M12 | cache guard allows FROZEN | caught | caught |
   | M13 | transitivity one level only | caught | caught |
   | M14 | envelope rule's upstream looked up in its own context | missed | **caught** |
   | M15 | `stale_runs` counts every run | missed | **caught** |
   | M16 | `run_input` without the frozen-revision trigger | caught | caught |
   | M17 | forced RLS / policy only on `run_input` | caught | caught |
   | N1 | envelope rule not read at DESIGN_WIDE (001 part 1 reverted) | — | caught |
   | N2 | EACH_CONTEXT aggregation ignored (001 part 2 reverted) | — | caught |
   | N3 | `drop_stale_cache` deletes nothing (002) | — | caught |
   | N4 | preview accepts an unpublished version (003) | — | caught |
   | N5 | preview context not validated (003) | — | caught |
   | N6 | preview path not validated (003) | — | caught |

   Note on M01: a change of source with the same raw value (an entered value replaced by a requirement of the same
   number) does not change any result, so a missed M01 can only lose a false stale. No change asked.

## Closure of round-1 findings

| ID | Severity | Author response | Verification | Closure |
|---|---|---|---|---|
| PR-S3IMP-001 | MAJOR | ACCEPTED: `rule_read_contexts` (DESIGN_WIDE + every point for an envelope result; own point + every point for an aggregating EACH_CONTEXT rule) | C16, C17, C18b now stale; save summary and preview 1; V1, V3 variants right; N1, N2 caught by the new tests | **VERIFIED_CLOSED** |
| PR-S3IMP-002 | MINOR | ACCEPTED: freeze deletes the cache rows through `revision_port.drop_stale_cache` while IN_REVIEW | probe: 0 rows after freeze; N3 caught | **VERIFIED_CLOSED** |
| PR-S3IMP-003 | MINOR | ACCEPTED: `validate_changes` (definition and version, element, context) → 422 with `changes[i].<field>` | five probe cases 422; N4–N6 caught | **VERIFIED_CLOSED** |
| PR-S3IMP-004 | MINOR | ACCEPTED: six gap tests | M03, M04, M05, M09, M14, M15 now caught; M01 stays (near-equivalent, agreed) | **VERIFIED_CLOSED** |
| PR-S3IMP-005 | MINOR | ACCEPTED: 0020 revises 0016; one-head test | heads `['0020']`; clean 0014 → 0016 → 0020 upgrade with data and replay | **VERIFIED_CLOSED** |
| PR-S3IMP-006 | OBS | owner question I-07 | present in `DECISIONS.md` | **VERIFIED_CLOSED** (owner question open) |
| PR-S3IMP-007 | OBS | added to OI-082 | register row read | **VERIFIED_CLOSED** |
| PR-S3IMP-008 | OBS | sentence in DR-067 item 2 | DR-067 diff read | **VERIFIED_CLOSED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3IMP-009 | MINOR | `src/peep/analysis/runs.py::check_rules` (`_range_errors(…, [ck] if ck else op_keys)` and `_flagged(…, [ck] if ck else op_keys)`); `tasks/S3-IMP/RESPONSE_r1.md` §2 sweep paragraph | **A new run can PASS a rule on a value outside its declared validity range.** The range check (PR-S2ST-003) and the OUT_OF_MODEL_RANGE warnings of a rule look only at the operating points for a rule over the envelope, and only at its own point for an EACH_CONTEXT rule that aggregates. The evaluator reads the DESIGN_WIDE value for every leaf outside an aggregation (and every point inside one). The response says this "is a missing defence-in-depth check, not a wrong result" because values are range-checked at entry; that is not so on the PR-S2ST-013 path: a value entered before a newer definition version declares a range is never checked again. Staleness is right (the old run goes stale through the validity entry of the plan fingerprint), so no result is shown current wrongly; the defect is in the verdict of the next run. Not introduced by S3-IMP (S2-ST code), but it is the same class as PR-S3IMP-001 (evaluation contexts vs checked contexts) and the response's claim is wrong | Probe RANGE2: TC-84 new run **PASS** with `v_dc_hi = 900 V` against the range 0…850 V; control with the points UNKNOWN → **ERROR PARAM_RANGE_VIOLATION** | In `check_rules`, check the contexts the evaluator reads: `read_ctx = ([DESIGN_WIDE, *pts] if ck is None else [ck, *pts] if aggregates_over_envelope(definition) else [ck])` with `pts = inputs.op_keys or [DESIGN_WIDE]`, and pass `read_ctx` to both `_range_errors` and `_flagged` (move `aggregates_over_envelope` / `rule_read_contexts` from `impact.py` to `runs.py`, which `impact` already imports, so both use one function). Test through HTTP: RANGE2 → ERROR PARAM_RANGE_VIOLATION naming context DESIGN_WIDE; an aggregating EACH_CONTEXT rule whose other point is out of range → ERROR in every point. Replay: frozen revisions read pinned definitions and entry-checked values, so stored hashes do not change; a frozen run that did evaluate an out-of-range value would no longer reproduce, which is the right answer — say so in DR-067. If the owner prefers, take it as an S3 stage-review item instead; either way correct the sentence in the response | — | NEW |
| PR-S3IMP-010 | OBSERVATION | `src/peep/analysis/impact.py::fingerprint_rows` (`keys = … for i in n.manifest.get("inputs", []) if i.get("definition")`) | **Merge risk with S3-LOSS.** S3-LOSS adds component-curve method inputs that have no definition (binding key `curve:<key>:<designator>@<position>`). After the merge they would get no fingerprint row, so a curve whose content changes while the facts at the position do not (a tamper of a locked revision) would leave the loss outputs current per result, while the run-level answer is not current. A re-assignment is still seen, through the read-through `n_parallel` and `k_v` sources | Code read of both branches; S3-LOSS `read_through.bind_component_curves` puts `curve_sha256` in `inputs.sources[curve:…]` | At the S3-LOSS merge, fingerprint curve inputs too: drop the `if i.get("definition")` filter for `source: component_curve` inputs (`_value_fp` already hashes `inputs.sources[key]`, which carries the curve digest). Test: a tampered curve in a DRAFT stales the loss outputs that read it | — | NEW |

## Acceptance-criteria check (changes since round 1)

| AC | Status | Note |
|---|---|---|
| 2 | MET | DESIGN_WIDE and cross-point rule reads fingerprinted (C16, C17, C18b, V1, V3) |
| 4 | MET | DESIGN_WIDE overrides right for methods and rules |
| 5 | MET | frozen revisions keep no cache rows |
| 7 | MET | preview validates its input; inherits nothing of PR-S3IMP-001 any more |
| 10 | MET | DRAFT and IN_REVIEW only, now also after a freeze |
| 11 | MET for what I ran | 319 tests, ruff, OpenAPI; full suite not rerun |
| 1, 3, 6, 8, 9, 12 | MET | unchanged from round 1 and re-probed |

## Validation-claims check

The response's claims were checked against the code and by probes: the fix locations (`impact.py` `aggregates_over_envelope`,
`rule_read_contexts`, `validate_changes`; `revision_port.drop_stale_cache`; `service.py` freeze) and every named test
exist and pass; the author's §4 mutation table matches my N1–N6 and M03…M15 results. One claim is wrong: the sweep
sentence on the envelope range check (PR-S3IMP-009).

## Items the reviewer could not verify

- The full suite on 3981c0e (not rerun by instruction) and CI on GitHub.
- Behaviour under load (each save computes staleness twice; each results read computes it for every run).
- Rule reads through object sets / `assigned_type` (OI-082): no run supplies them yet.

## Decisions the reviewer believes need the owner

Plain language:

1. **Out-of-range values in design checks (PR-S3IMP-009).** When a newer parameter package adds a validity limit, an old
   value that is now outside the limit is still used by checks that look at the whole operating range, and such a check
   can pass. Options: (a) fix it now in S3-IMP (one line, a test); (b) leave it for the S3 stage review. The reviewer
   recommends (a).
2. I-07 (which calculations count for the "complete" mark) is still open, as the author lists it.
