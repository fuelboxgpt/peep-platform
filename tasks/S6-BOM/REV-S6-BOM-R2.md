# Review — S6-BOM — BOM module (MOD-08), fix round 1 — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061), 2026-12-18 |
| Reviewed branch / commit | `task/S6-BOM` @ `82e363f`, diff `d0310df..82e363f` (the round-1 review commit to the fix-round head; 22 files) |
| Inputs read | The change set and every changed file in full where it carries code (`migrations/sql/0038_s6bom_bom.sql`, `src/peep/bom/service.py`, `rules.py`, `api/routes/bom.py`, `ui/src/pages/Bom.tsx`, `ui/src/bom.test.tsx`, `ui/src/api.ts`, `route.ts`, `App.tsx`, `tests/db/test_s6bom_api.py`, `DECISIONS.md`, `RESULT_r2.md`, `docs/adr/DR-023.md`, ADR-107, register rows). Touched files: `migrations/sql/0026_ph05_profile_rbac.sql` (`platform.has_role`, called by the new triggers), `migrations/sql/0029_ph05_a1_core.sql` (`revision_mode_b`, `require_person`, and `wp2.tr_approval_check`, the existing Mode B approval-policy code the new triggers must be consistent with), `src/peep/identity/rbac.py` (`require_role`, `require_person`, called by `_mode_b_approver`), `src/peep/revision/state_port.py` (`require_author`, `claim_edit`, called by the gate), `src/peep/revision/trace.py` (`revision_mode_b`), `src/peep/bom/revision_port.py` (child copy of `bom_alternate`, which now carries `added_by`), `src/peep/revision/service.py` (`WP2_COPY_TABLES`: to see whether the platform's other approvals are copied to a child), `contracts/errors/error_codes.json` (`REVIEW_INDEPENDENCE_VIOLATION`), `src/peep/api/models_bom.py` (`DiffOut.cost` type), `tests/db/api_support.py` (`two_people`), `tests/db/conftest.py` (database set-up, used for the migration check), `tests/contracts/test_registers_in_sync.py` (newly failing test); `REV-S6-BOM-R1.md`; `tasks/LESSONS.md`. `RESULT_r2.md` read only after my own runs and probes below were done |
| Outcome | **REWORK_REQUIRED** (1 MAJOR, 4 MINOR, 4 OBSERVATION). The rework is narrow (one copy rule); a short round 3 for PR-S6-BOM-019 only |

Work copies: `git archive 82e363f` into `/tmp/rev-S6-BOM-r2` (runs, probes) and one fresh copy per planted defect
(`/tmp/rev-S6-BOM-m-<id>`, deleted after each run). Every DB run had `PEEP_TEST_DSN` set; the conftest makes a fresh
database per session. My own migration database `rev_s6bom_r2_mig` was created and dropped by me; nothing else dropped.

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `PEEP_TEST_DSN=… pytest -q tests/db/test_s6bom_api.py` (task tests; full suite left to CI, review rules) | `32 passed in 297.15s (0:04:57)` |
| 1b | `pytest -q tests/contracts tests/golden` | `3 failed, 1084 passed, 10 skipped in 129.03s`: `test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` (known, base), `test_the_real_decision_register_is_summarised` (fails on the base in this environment, R1 PR-018), and **new**: `test_registers_in_sync.py::test_adr_file_status_and_gate_match_the_register[DR-023]` — `AssertionError: DR-023: closure gate 'S6-BOM' in the ADR file, 'S6 entry' in the register` → PR-S6-BOM-020 |
| 1c | `cd ui && npx vitest run src/bom.test.tsx` | `Test Files 1 passed (1)` / `Tests 8 passed (8)` |
| 2 | `ruff check src tests migrations tools` (ruff 0.17.8 = pin) | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates in `ADR` / `OPEN` / `RECON` | `ADR [] OPEN [] RECON []` |
| 5 | migration chain: fresh DB, `alembic upgrade 0031`, then `upgrade head` twice | `at ('0031',)` → `at ('0039',)` (second upgrade a no-op). New functions: `('tr_modeb_approver', 'peep_owner', True)`, `('tr_modeb_alternate_independence', 'peep_owner', True)`; `has_function_privilege` of `peep_owner` and `peep_bom` on `has_role`, `revision_mode_b`, `require_person`: `(True, True)` each; triggers on `bom.alternate_approval`, `bom.lifecycle_waiver`, `bom.bom_alternate`. 0038 still revises 0031, one head |

## Round-1 findings verified

| R1 finding | Author's status (RESULT_r2 §2) | Reviewer's check | Closure |
|---|---|---|---|
| PR-001 KB-6 test red | FIXED | test passes with the DSN set (run 1); compares `(change, path)`, adds the p/f leftover-pairing case | VERIFIED_CLOSED |
| PR-002 waiver role | FIXED (A-85) | planted D6, D7 KILLED; service and trigger both refuse a non-APPROVER in Mode B; Mode A open (A19 re-run) | VERIFIED_CLOSED |
| PR-003 approval outlives its subject | FIXED (A-86) | D1, D2, D3 KILLED; P5 parallel approve + part edit ends consistent. Neighbour path open: the child copy (PR-019) | VERIFIED_CLOSED (regenerate, manual edit); see PR-019 |
| PR-004 BOM page | FIXED (A-68) | page, route, link, 8 vitest tests; U1, U4 KILLED, U2 SURVIVED (PR-022) | VERIFIED_CLOSED |
| PR-005 snapshot race | FIXED | D12 KILLED; `ON CONFLICT … DO NOTHING RETURNING` | VERIFIED_CLOSED |
| PR-006 five survivors | FIXED | A16 re-run KILLED; M02 now covered by `serialise(parent) == serialise(child)` | VERIFIED_CLOSED |
| PR-007 U lines in cost | FIXED | P1: `{'complete': False, 'total_a': '100', 'not_evaluated_a': [...], 'delta': None}`; A08 KILLED. Side-b and E lines untested (PR-022) | VERIFIED_CLOSED |
| PR-008 impact COMPLETE | FIXED | D11b KILLED (D11 is an equivalent mutant: the dict literal already holds `"PARTIAL"`) | VERIFIED_CLOSED |
| PR-009 T-BOM numbering | FIXED | comments follow H.11; `test_same_snapshot_attributes_the_whole_delta_to_the_design` added | VERIFIED_CLOSED |
| PR-010 Mode B tests | FIXED | three `test_mode_b_*` tests; D4–D8, D14 KILLED | VERIFIED_CLOSED |
| PR-011 tests after code | ACCEPTED | known; the planted-defect tables stand in | VERIFIED_CLOSED (known) |
| PR-012 OI-251 rationale | FIXED | register OI-251 text rewritten for A-84 | VERIFIED_CLOSED |
| PR-013 `\u00a7` | FIXED | diff against `d0310df` is the one `§` line | VERIFIED_CLOSED |
| PR-014 CSV BOM / spaces | PARTLY | spaces fixed (D13 KILLED); byte-order mark left open (RESULT §6) — fine as an open point; see OBS PR-024 | VERIFIED_CLOSED (spaces); BOM open |
| PR-015 / PR-016 copy and FROZEN records | RECORDED | ADR-107 §1 states both | VERIFIED_CLOSED |
| PR-017 DR-023.md | FIXED | file added, but its closure gate disagrees with the register: a contracts test turns red (PR-020) | STILL_OPEN as PR-020 |
| PR-018 env failure | n/a | still fails in this environment, also on base | n/a |

## Known bug types (from the brief)

The seven shared tests (KB-1…KB-7) were all checked in round 1; round 2 changed KB-1 and KB-6. Run here: all pass (run 1).

| KB | Shared test | Result on the branch | Planted defect of this type | Caught? |
|---|---|---|---|---|
| KB-1 | `test_bom_change_changes_revision_hash_and_copies_to_child` | pass | author's M02 (effectivity not copied) and A16 (`added_by` random) — A16 re-run below | yes (A16 KILLED by the Mode B test; M02 by KB-1 per RESULT §3, consistent with the new `serialise` equality) |
| KB-6 | `test_diff_is_order_independent` | pass (with DSN) | author's #1 positional pairing; the new p/f case asserts exactly one PART_CHANGED c1→c3 | yes (the assertion now discriminates; I did not re-plant) |
| KB-2…5, 7 | unchanged since round 1 | pass | round-1 plants M03…M08 | yes (round 1) |

## Probes (P1…P8)

| Probe | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P4/P7 Mode B, copy path | Mode A revision: the local user adds alternate `FIX-RP-ALT` and approves it himself; submit, freeze; variant re-profiled to `AUTOMOTIVE_ISO26262_ASPICE` (ASIL D); child draft | `Mode A: adder approves own alternate: APPROVED` / `Mode B child alternates: [('APPROVED', True)]` (status, same approval record as parent) / `Mode B child findings: ['LIFECYCLE_UNKNOWN', 'PART_NOT_APPROVED_FOR_DESIGN']` (no ALTERNATE_UNAPPROVED) / `child added_by == approver: [(True,)]` | **yes, PR-S6-BOM-019** |
| P3 A-86 neighbour | manual line main=M, alternate X approved; PATCH main → X; then PATCH back → M | `PATCH main -> its own alternate: 200 … "component":"TEST-MFR:FIXRPALT2#A"` (alternate X stays on a line whose main is X); `PATCH back: 200 ['UNAPPROVED']` (approval stays lapsed) | OBS PR-S6-BOM-027 (N-17 documents it) |
| P5 two callers | parallel `:approve` and PATCH of the main part of the same line | `parallel approve/patch: [200, 200]`; `final: True [('UNAPPROVED', None)]` (`claim_edit` serialises them; the approval for the old part lapses) | no |
| P1 UNKNOWN cost | predicate on a non-existent option `config.no_such_option` | `truth U`; `cost with E/U line: {'complete': False, 'total_a': '100', 'not_evaluated_a': ['sys/dclink[1]/cap_bank FIXTURE-MFR:FIXCAPFILM1000U900V#A'], 'delta': None}` | no |
| P1 stale BOM cost | assignment count 2 → 5 after generate, then the page's own cost query (`revision_a = revision_b`, one snapshot) | `stale BOM: True cost: {'complete': True, 'total_a': '120', 'delta': '0'}`; keys of `cost` have no stale flag | yes, PR-S6-BOM-023 |
| P2/LS-19 CSV | `_safe_cell` via `rules.export_csv` with `' =1+1'`, `'  \t=1'`, `'\xa0=1+1'`, `'\u3000=1+1'`, `'\n=1+1'`, `'＝1+1'`, `' -2'`, `"'=x"`, `'\r\n=1'` | prefixed: `"' =1+1"`, `"'  \t=1"`, `"' -2"`, `"'\r\n=1"`; not prefixed: `'\xa0=1+1'`, `'\u3000=1+1'`, `'\n=1+1'`, `'＝1+1'` | OBS PR-S6-BOM-024 |
| P4 Mode B rule vs existing policy code | compared `bom.tr_modeb_*` with `wp2.tr_approval_check` (0029 l. 695-750) | existing: approver among authors → `REVIEW_INDEPENDENCE_VIOLATION` (catalogue: "Mode B: the reviewer or approver is among the authors…"), functions owned by `peep_integrity`; new: `APPROVAL_POLICY_VIOLATION`, owned by `peep_owner` | yes, PR-S6-BOM-021 (MINOR), PR-S6-BOM-026 (OBS) |
| P4 DB path round the service | read the independence trigger: it compares `added_by` with the approver of whatever `approval_record_id` the row names | an `UPDATE … SET status='APPROVED', approval_record_id = <another alternate's record by someone else>` passes; `added_by` itself is updatable; A-86 lapse has no DB guard | OBS PR-S6-BOM-025 |
| P8 impact | `completeness` / `analysis_completeness` | `completeness` PARTIAL whenever `not_covered` is non-empty (always, today) | no |
| P6 tenant | not re-probed: no new route; RLS unchanged; the triggers take `NEW.tenant_id` and `has_role` compares the tenant | — | no |

## Planted defects (reviewer's own, one line each, alone in a fresh `git archive` copy)

| # | Defect planted | Tests run (`-k`) | Result | First failing test |
|---|---|---|---|---|
| D1 | regenerate: `if old_comp != …:` → `if False:` (no A-86 lapse) | changed_main_part | KILLED | test_a_changed_main_part_returns_approved_alternates_to_unapproved |
| D2 | manual PATCH: `if new != old_comp:` → `if False:` | manual_line_part_edit | KILLED | test_a_manual_line_part_edit_returns_its_alternates_to_unapproved |
| D3 | `_unapprove_alternates` WHERE `status = 'UNAPPROVED'` | both A-86 tests | KILLED | test_a_changed_main_part_… |
| D4 | service adder check `if mode_b and r[7] == …` → `if False:` | mode_b_alternate | KILLED | test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it |
| D5 | trigger: `IF who IS NOT DISTINCT FROM NEW.added_by` → `IF false` | mode_b_alternate | KILLED | same |
| D6 | trigger: `has_role(…, 'APPROVER')` → `'AUTHOR'` | mode_b | KILLED | same |
| D7 | waiver: `_mode_b_approver(...)` call → `pass` | mode_b_waiver | KILLED | test_mode_b_waiver_needs_an_approver_and_mode_a_stays_open |
| D8 | `require_role(… ("APPROVER",) …)` → `("APPROVER", "AUTHOR")` | mode_b | KILLED | test_mode_b_alternate_… |
| D9 | cost `complete` drops `or ne_b` | cost / snapshot / same_snapshot | **SURVIVED** | — |
| D10 | cost: undecided only for `== "U"` (E lines silently left out) | cost / snapshot / same_snapshot / unknown | **SURVIVED** | — |
| D11 | impact override line → `pass` | impact | SURVIVED (equivalent: the literal already holds `"PARTIAL"`) | — |
| D11b | impact: `completeness = analysis_completeness` | impact | KILLED | test_part_changed_impact_is_partial_… |
| D12 | snapshot insert without `ON CONFLICT … DO NOTHING` | concurrent_snapshot | KILLED | test_concurrent_snapshot_imports_… |
| D13 | `_safe_cell`: `text.lstrip(" ")[:1]` → `text[:1]` | export | KILLED | test_export_csv_is_injection_safe_and_marks_unknown |
| D14 | `_gate`: `if author:` → `if True:` (approve needs AUTHOR) | mode_b | KILLED | test_mode_b_alternate_… |
| U1 | `CostView`: `{cost.complete ?` → `{true ?` | vitest bom | KILLED | "shows a total only when the cost is complete…" |
| U2 | `effectivityText`: E → "in this variant" | vitest bom | **SURVIVED** | — |
| U3 | `<KindView key=…>` key removed | vitest bom | SURVIVED (probably equivalent: `useLoad` keys by id and kind) | — |
| U4 | validation: `{val.data.blocks_release` → `{false` | vitest bom | KILLED | "states the validation result and what blocks a release" |

13 KILLED of 16 meaningful plants (D11, U3 equivalent); 3 SURVIVED (D9, D10, U2) → PR-S6-BOM-022.

## Author's pre-hand-over check re-run (RESULT_r2 §3, §4)

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| §3 #16 "`added_by` stored as a random id — KILLED" | `added_by` → `uuid.uuid4()`: `1 failed … test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it` | Yes |
| §3 #19 "Mode A closed (`mode_b = True`) — KILLED" | `1 failed … test_alternates_proposal_approval_and_ai_limits` | Yes |
| §3 #8 "`complete` ignores not-evaluated lines — KILLED" | drop `or ne_a or ne_b`: `1 failed … test_cost_names_the_lines_it_could_not_decide_and_is_not_complete` | Yes |
| §4 "`tests/contracts tests/golden …` 1 failed (only the known plan test)"; commit `82e363f` "1 failure, also on base" | at HEAD: `3 failed`; the DR-023 failure is new and caused by `docs/adr/DR-023.md` (commit `6d97d31`, whose message lists no contracts run) | **No** → PR-S6-BOM-020 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S6-BOM-019 | MAJOR | `src/peep/bom/revision_port.py` `COPY_TABLES` (`bom.bom_alternate` copied with `status`, `approval_record_id`, `added_by`); `migrations/sql/0038_s6bom_bom.sql:221-236` (independence trigger on UPDATE only) | A-84 is bypassed through the child copy. An alternate approved in a Mode A revision by the member who added it (allowed in Mode A), or by a member without APPROVER, stays APPROVED in a child draft after the variant becomes Mode B. ALTERNATE_UNAPPROVED is gone, so the Mode B release check passes on an approval that A-84 forbids. The copy is an INSERT, so neither trigger sees it. The platform's other approvals (`wp2.approval`) are not copied into a child at all (`WP2_COPY_TABLES` holds only lockfile pins), so the BOM is the one place where a Mode A approval counts in Mode B. LS-14 ("an old record"), LS-17 (neighbour of the PR-003 fix) | P4/P7: `Mode B child alternates: [('APPROVED', True)]`, findings without ALTERNATE_UNAPPROVED, `child added_by == approver: [(True,)]` | In `copy_rows` (or a BEFORE INSERT trigger on `bom.bom_alternate`): when the target revision applies Mode B, copy an alternate as UNAPPROVED (`approval_record_id` NULL) unless its approval record meets A-84 (approver holds APPROVER, is a person, is not `added_by`). Add the P4 scenario as a test. The owner may prefer a simpler rule (question 1) | — | NEW |
| PR-S6-BOM-020 | MINOR | `docs/adr/DR-023.md:8` (Closure gate `S6-BOM`; register row: `S6 entry`); `RESULT_r2.md` §4; commit `82e363f` message | The DR-023 file added for R1 PR-017 disagrees with the register, so `test_adr_file_status_and_gate_match_the_register[DR-023]` fails: the contracts suite is red on the PR into dev/S6. RESULT_r2 and the last commit message say only the known plan test fails; that run was not on the final tree. LS-11, LS-07 | run 1b | Set the Closure gate to the register's value (`S6 entry`), re-run `pytest -q tests/contracts tests/golden` and quote the count | PR-S6-BOM-017 | NEW |
| PR-S6-BOM-021 | MINOR | `migrations/sql/0038_s6bom_bom.sql:227-229`; `src/peep/bom/service.py:760-762` | A-84 says to reuse the existing Mode B independence path. The existing rule (`wp2.tr_approval_check`, 0029) answers an approver who authored the subject with `REVIEW_INDEPENDENCE_VIOLATION`, the catalogued code for exactly this ("the reviewer or approver is among the authors…"). The BOM answers the same case with `APPROVAL_POLICY_VIOLATION`, so a client cannot tell "missing role" from "not independent" the way it can for other approvals. The role and person checks are reused (N-16); the independence check is a parallel one. LS-05 | P4 comparison | Raise `REVIEW_INDEPENDENCE_VIOLATION` in the service and the trigger for the adder case; keep `APPROVAL_POLICY_VIOLATION` for the role. Update the two test assertions | — | NEW |
| PR-S6-BOM-022 | MINOR | `tests/db/test_s6bom_api.py` cost tests; `ui/src/bom.test.tsx`; `ui/src/pages/Bom.tsx:182` | Surviving plants: D9 (an undecided line on side B does not make the cost incomplete), D10 (a line with effectivity E silently left out of the cost, i.e. ERROR read as F; LS-10), U2 (E shown as "in this variant"). The page also labels the `not_evaluated_a` list "Effectivity UNKNOWN, left out" although it holds E lines too. LS-01 | planted-defect table | Add a cost case with the U/E line on revision B, and one with an E line (any predicate the evaluator cannot evaluate); a vitest case for E; label the list "Effectivity UNKNOWN or in error, left out" | PR-S6-BOM-007 | NEW |
| PR-S6-BOM-023 | MINOR | `src/peep/bom/service.py` `diff` (cost block, ~l. 925-960); `ui/src/pages/Bom.tsx` `CostView` | The cost of a stale BOM reports `complete: true` with a total, and `cost` carries no stale flag. The page shows a stale banner further up, but the cost box itself says "Every line is priced" for a BOM that no longer matches the design (count 2 instead of 5 in P1). Cost/diff via the API has no hint at all. LS-15, honesty of completeness | P1: `stale BOM: True cost: {'complete': True, 'total_a': '120', 'delta': '0'}` | Add `stale_a` / `stale_b` to `cost` (and to the diff), and have the page say "from an out-of-date BOM" next to the total; or set `complete: false` when either BOM is stale | — | NEW |
| PR-S6-BOM-024 | OBSERVATION | `src/peep/bom/rules.py:352` `_safe_cell` | Only ASCII spaces are looked through. A cell starting with NBSP, U+3000 or a newline before `=` is not prefixed. Common spreadsheets do not run these, so the risk is low; the UTF-8 byte-order mark is still open (RESULT §6) | P2 output | Optionally `text.lstrip()` (all whitespace) or strip `\s` and U+00A0/U+3000; decide the byte-order mark with S6-INTEG | PR-S6-BOM-014 | NEW |
| PR-S6-BOM-025 | OBSERVATION | `0038_s6bom_bom.sql:219-236` | Paths round the service that the triggers do not close: (a) an UPDATE may point `approval_record_id` at another alternate's approval by someone else, and the trigger checks only that approver against `added_by`; (b) `added_by` can be updated in the same statement; (c) A-86 lapse lives only in the service. Not reachable through the API | trigger text | In `tr_modeb_alternate_independence` also check that the record's `alternate_component_revision_id`, `component_revision_id` (= the line's) and revision match; make `added_by` immutable (`OLD.added_by IS DISTINCT FROM NEW.added_by` → refuse) | — | NEW |
| PR-S6-BOM-026 | OBSERVATION | `0038_s6bom_bom.sql:207, 220` | The two SECURITY DEFINER trigger functions are owned by `peep_owner` (the table owner); the 0026/0029 convention puts integrity functions under `peep_integrity`. It works (privileges checked, run 5) and RLS still applies (FORCE), but it differs from the existing Mode B code | run 5 | `ALTER FUNCTION … OWNER TO peep_integrity` with the grants 0029 uses, or state the reason in N-15 | — | NEW |
| PR-S6-BOM-027 | OBSERVATION | `service.py:595-603`; N-17 | After A-86, a line may hold its own main part as an (UNAPPROVED) alternate; `add_alternate` refuses that state, PATCH and regenerate create it. ALTERNATE_UNAPPROVED still blocks release, so nothing unsafe; the finding message does not say why | P3 | Optional: a specific finding text ("alternate equals the main part; delete it") | — | NEW |

## Builder decisions N-14…N-18 against owner answers

| N | Conflict with an owner answer? |
|---|---|
| N-14 approve needs APPROVER, not AUTHOR | Not with A-84. It touches A-30/A-38 ("in Mode B every content write … needs AUTHOR"): the approval changes `bom_alternate.status`, a CONTENT row, by a member who may hold no AUTHOR. The builder raised it (RESULT §6). Owner question 2 |
| N-15 `added_by` + triggers, 0038 edited in place | No conflict; the upgrade from 0031 works (run 5). Code and owner observations in PR-021, PR-025, PR-026 |
| N-16 reuse of rbac | Partly: role and person checks reused, the independence code is not (PR-021) |
| N-17 alternate equal to the new main part kept, unapproved | Consistent with A-86 ("kept") |
| N-18 rule instance id instead of the TC-03 name | No owner answer touches it; H.11 T-BOM-03 asks for names — an open point, correctly recorded |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1. T-BOM-03…10 each have a passing API test | MET | T-BOM-08 added; T-BOM-03 with a stored run (`would_stale_rules` non-empty; ids, not names, N-18) |
| 2. Shared tests pass; planted defects KILLED | PARTIAL | all pass with the DSN; three survivors in the new cost/UI code (PR-022) |
| 3. DR-023 status; RESULT checklist over H.7-H.10 | PARTIAL | DR-023 APPROVED correct; its file breaks a contracts test (PR-020) |
| A-68 page | MET | read-only page, stale/empty/refused/other-design cases tested |
| A-84 / A-85 / A-86 | PARTIAL | service and DB rules for direct approval and waivers hold; A-84 is bypassed by the child copy (PR-019) |

## Validation-claims check

All claims reproduce except the contracts count (PR-020): `32 passed` (mine: `32 passed in 297.15s`), ruff, openapi,
register duplicates, migration head, vitest, and three planted-defect entries. No physical validation is claimed;
all data is FIXTURE.

## Decisions the reviewer believes need the owner

1. **An alternate approved in a normal-mode (Mode A) design, when the design moves to automotive mode (Mode B): does the approval still count?** Today it is copied into the new draft as approved, even when the person who added it approved it alone.
   (a) *Recommended:* it counts only if it already meets the Mode B rule (an APPROVER who did not add it); otherwise it goes back to "not approved" in the new draft. (b) Every copied approval goes back to "not approved" when the new draft is in Mode B. (c) Keep it as built (the copy counts).
2. **In Mode B, may a member with only the APPROVER role (no AUTHOR) approve an alternate?** Approving changes the BOM, and your earlier answers A-30/A-38 say every BOM change in Mode B needs AUTHOR.
   (a) *Recommended:* yes, APPROVER alone is enough for this one action (as built, N-14); every other BOM change still needs AUTHOR. (b) The approver needs both APPROVER and AUTHOR.

## New lesson

LS-23 (extends the round-1 proposal): a record copied into a child draft carries its approval only if it meets the rules of the child's mode; re-check copied approvals whenever the mode can change between parent and child (PR-S6-BOM-019).
