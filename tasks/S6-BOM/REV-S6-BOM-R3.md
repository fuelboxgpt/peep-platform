# Review — S6-BOM — BOM module (MOD-08), fix round 2 — round 3 (narrow)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061), 2026-12-18 |
| Reviewed branch / commit | `task/S6-BOM` @ `add28fc`, diff `5810d44..add28fc` (round-2 review commit to the fix-round head; 22 files) |
| Inputs read | The change set and every changed code file (`migrations/sql/0038_s6bom_bom.sql`, `src/peep/bom/revision_port.py`, `service.py`, `rules.py`, `api/routes/bom.py`, `src/peep/revision/content.py`, `src/peep/revision/service.py`, `ui/src/pages/Bom.tsx`, `ui/src/api.ts`, `tests/db/test_s6bom_api.py`, `tests/db/test_s2st_api.py`, `tests/db/test_ph05_stage_r1_fix1.py`); records diff (DR-023, register rows OI-251/ADR-107, DECISIONS N-19..N-21). Touched files: `src/peep/db/copying.py` (`copy_table`, called with the new `rewrite`), `src/peep/parameters/revision_port.py` (another module's copy, used for the LS-03 plant), `migrations/sql/0029_ph05_a1_core.sql` l. 316-325 (`platform.revision_mode_b`, called by the trigger and the copy), `tests/db/test_revision.py` (the platform copy-verification tests), `tests/db/api_support.py` (`two_people`), `tasks/LESSONS.md`, `tasks/S6-BOM/REV-S6-BOM-R2.md` (the findings to verify), `tasks/S6-BOM/RESULT_r3.md` (read only after my runs and probes below were written down) |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** (0 CRITICAL, 0 MAJOR, 2 MINOR, 2 OBSERVATION). The round-2 MAJOR PR-S6-BOM-019 is closed on every path through the service. Under the speed rules the builder fixes the two MINOR findings and lists them in the PR; no round 4 |

Work copies: `git archive add28fc` into `/tmp/rev-S6-BOM-r3` (runs and probes), and one fresh copy per planted defect
(`/tmp/rev-S6-BOM-r3-P<n>`, deleted after each run). Every DB run had `PEEP_TEST_DSN` set; the conftest makes a fresh
database per session. I dropped nothing and stopped no process I did not start.

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/db/test_revision.py tests/db/test_s6bom_api.py tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id "tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_names_the_asil_writers_of_existing_tag_changes_as_authors"` (as the coordinator asked; full suite left to CI, review rules) | `71 passed in 234.22s (0:03:54)` |
| 1b | `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` (archive copy) | `2 failed, 1413 passed, 10 skipped in 138.83s`: the known `test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases`, and `test_the_real_decision_register_is_summarised` (`the file is not on any branch`: the archive copy has no `.git`). Re-run in the git worktree: `1 failed, 1 passed` (only the known one) |
| 2 | `ruff check src tests migrations tools` (ruff 0.17.8 = pin) | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates in `ADR` / `OPEN` / `RECON` | `ADR []` `OPEN []` `RECON []` |
| 5 | migration chain | `ScriptDirectory.get_heads()` → `['0039']` (one head); 0038 is edited in place (unmerged branch, N-15); the 0030 → head upgrade runs inside the p5 test of run 1 |

## Round-2 findings verified

| R2 finding | Author's status (RESULT_r3 §2) | Reviewer's check | Closure |
|---|---|---|---|
| PR-019 MAJOR copied approvals bypass A-84 | FIXED (A-91) | Copy: `copy_rows` lapses every APPROVED alternate whose record fails `bom.alternate_approval_problem` when the target is Mode B; the BEFORE INSERT trigger refuses any copy or direct INSERT that would not (plants P2, P7 KILLED). Probe P7b: Mode B child → grandchild after the approver lost APPROVER: `grandchild alternates: [('UNAPPROVED', True), ('UNAPPROVED', True)]`. Probe P4f: a Mode A draft whose variant then turns Mode B stays Mode A (`revision_mode_b(draft): (False,)`), so no in-place path. Direct-SQL neighbours remain, see PR-028 | VERIFIED_CLOSED (service and copy path); DB neighbour → PR-028 |
| PR-020 DR-023 gate | FIXED | `[DR-023]` register test passes in run 1b; the "only the known failure" claim reproduces in the git worktree | VERIFIED_CLOSED |
| PR-021 REVIEW_INDEPENDENCE_VIOLATION | FIXED | service and trigger raise it for the adder; plants P16, P20 KILLED | VERIFIED_CLOSED |
| PR-022 three survivors | FIXED | new cost test for side-B U and E lines; vitest not re-run by me (UI untouched beyond labels) | VERIFIED_CLOSED (DB part); UI part by author's claim |
| PR-023 stale cost | FIXED | `complete` false when either side stale (P14 KILLED); but `stale_b` wiring is untested (P15 SURVIVED) → PR-029 | VERIFIED_CLOSED with PR-029 |
| PR-024 OBS whitespace | FIXED | `lstrip()` of all Unicode white space; P12 KILLED. Remaining non-white-space look-alikes → PR-031 | VERIFIED_CLOSED |
| PR-025 OBS trigger holes | FIXED | record must match the line's main part and the alternate (P3 KILLED); `added_by` immutable (P6 KILLED). (c) "A-86 lapse lives only in the service" is not addressed, and a status-preserving UPDATE of the alternate's part or line is not checked → PR-028. Record swap on an already APPROVED row is checked but untested (P1 SURVIVED) → PR-029 | PARTIAL → PR-028, PR-029 |
| PR-026 OBS function owner | FIXED | ownership test passes; three functions owned by `peep_integrity` | VERIFIED_CLOSED |
| PR-027 OBS own main part as alternate | RECORDED (N-17) | unchanged, as recorded | VERIFIED_CLOSED (recorded) |

## Known bug types (from the brief) — the ones this round touches

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-1 (BOM is content: hash and child copy) | `test_bom_change_changes_revision_hash_and_copies_to_child` | pass | P19: `_lapsing` lapses in every copy, Mode A too; P11 (LS-03): WP3's copy doubles every `num` | yes (P19 KILLED); yes (P11: `500 … COPY_VERIFICATION_FAILED … the copy's content by path or key differs from the parent's`) |
| KB A-84 Mode B independence | `test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it`, `test_an_approval_copied_into_a_mode_b_child_…[True/False]` | pass | P2, P3, P5, P6, P7, P8, P9, P10, P18, P20 | yes |

LS-03 check on the shared revision change: `copied_to` is passed only to `bom_port.serialise`; WP4A, WP3, WP5, requirements and
lockfile serialisations are unchanged, so a copy defect in another module still gives COPY_VERIFICATION_FAILED (P11). Inside
the BOM the expected-copy view is computed independently of `copy_rows` (P10: copy lapses too much → caught; P8/P9: view
not applied → caught). `content_hash` calls `serialise` without `copied_to`, so hashes are unchanged.

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P4 DB round the service | A-91 world (Mode B child, A2 APPROVED by an independent APPROVER); as `peep_bom`, each in its own rolled-back transaction: (a) `UPDATE bom_alternate SET alternate_component_revision_id = <fresh part>`; (b) `SET bom_line_id = <switch line>`; (c) `UPDATE bom_line SET component_revision_id = <fresh part>` on A2's line; (d) `SET status='APPROVED'` no-op; (e) `SET design_revision_id = <frozen parent>` | (a) `ACCEPTED rows=1`; (b) `ACCEPTED rows=1`; (c) `ACCEPTED rows=1`; (d) `ACCEPTED rows=1` (fine); (e) `REFUSED REVISION_NOT_EDITABLE` | yes, PR-028 |
| P4 effect at release | (a) committed, then the release check | alternates `[('TEST-MFR:FIXR3FRESH#A', 'APPROVED'), ('TEST-MFR:FIXA911#A', 'UNAPPROVED')]`; findings hold one `ALTERNATE_UNAPPROVED` (A1 only); the rule function itself says `('APPROVED', 'OTHER_ALTERNATE')` | yes, PR-028 |
| P7 Mode B → Mode B copy, role removed later | child (Mode B, A2 approved by APPROVER `other`) submitted and frozen; `other` reduced to AUTHOR; grandchild | `grandchild alternates: [('UNAPPROVED', True), ('UNAPPROVED', True)]` — the frozen child still shows A2 APPROVED | as designed (N-19) → owner question 1, OBS PR-030 |
| P7 in-place mode change | Mode A draft, adder approves own alternate, variant set to Mode B while the draft is open | `profile change with an open draft: 200`; `revision_mode_b(draft): (False,)`; no ALTERNATE_UNAPPROVED | no (draft keeps its own profile) |
| P2/LS-19 CSV | `_safe_cell` via `export_csv` (mpn column) with `'\x0b=1+1'`, `'\x1f=1+1'`, `'\u2028=1+1'`, `'\xa0+1'`, `'\t'`, `'\r'`, `'-'`, `'\ufeff=1+1'`, `'\u200b=1+1'`, `'＝1+1'` | prefixed: `"'\x0b=1+1"`, `"'\x1f=1+1"`, `"'\u2028=1+1"`, `"'\xa0+1"`, `"'\t"`, `"'\r"`, `"'-"`; not prefixed: `'\ufeff=1+1'`, `'\u200b=1+1'`, `'＝1+1'` | OBS PR-031 |
| P2 CSV byte-order mark | read the route and the test | one `b"\xef\xbb\xbf"` before the UTF-8 text, `text/csv; charset=utf-8`; two exports byte-identical (author test) | no |

## Planted defects (reviewer's own; each alone in a fresh copy)

| # | Defect planted | Tests run | Result | First failing test |
|---|---|---|---|---|
| P1 | trigger: drop `OR NEW.approval_record_id IS DISTINCT FROM OLD.approval_record_id` | `-k copied_into_a_mode_b` | **SURVIVED** | — (PR-029) |
| P2 | trigger `BEFORE UPDATE` only (no INSERT) | same | KILLED | `test_an_approval_copied_into_a_mode_b_child…` |
| P3 | rule: drop the main-part match | same | KILLED | same |
| P4 | rule: drop the PERSON check | `-k 'mode_b or service_actor'` | **SURVIVED** | — (PR-029) |
| P5 | rule: drop the ROLE check | `-k copied_into_a_mode_b` | KILLED | same `[False]` |
| P6 | trigger: `added_by` change allowed | same | KILLED | same |
| P7 | `copy_rows`: `if mode_b:` → `if False:` | same | KILLED | same |
| P8 | `serialise`: lapsing not shown | same | KILLED | same (COPY_VERIFICATION_FAILED) |
| P9 | `_verify_copy`: `copied_to=target` dropped | same | KILLED | same |
| P10 | `copy_rows`: lapses every APPROVED alternate in Mode B | same | KILLED | same |
| P11 | LS-03: WP3 `copy_rows` doubles `num` (another module) | `-k copies_to_child`, `test_revision.py -k 'r06 or copy'` | KILLED | `test_bom_change_changes_revision_hash_and_copies_to_child` (COPY_VERIFICATION_FAILED) |
| P12 | `_safe_cell`: `lstrip(" ")` | `-k export` | KILLED | `test_export_csv_is_injection_safe_and_marks_unknown` |
| P13 | route: no byte-order mark | `-k export` | KILLED | same |
| P14 | cost: stale not in `complete` | `-k 'cost or stale'` | KILLED | `test_the_cost_of_a_stale_bom_says_so_and_is_not_complete` |
| P15 | cost: `"stale_b": a.stale` | `-k 'cost or stale or diff'` | **SURVIVED** | — (PR-029) |
| P16 | service: adder code back to APPROVAL_POLICY_VIOLATION | `-k mode_b` | KILLED | `test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it` |
| P17 | migration: drop `GRANT EXECUTE … alternate_approval_problem … TO peep_bom` | `-k copied_into_a_mode_b` | SURVIVED — equivalent (functions are executable by PUBLIC by default; no REVOKE in 0038) | — |
| P18 | `copy_rows`: `approval_record_id` kept on a lapsed row | same | KILLED | same |
| P19 | `_lapsing`: Mode check off (lapses in Mode A copies) | `-k 'copies_to_child or copied_into'` | KILLED | `test_bom_change_changes_revision_hash_and_copies_to_child` |
| P20 | trigger: adder code APPROVAL_POLICY_VIOLATION | `-k mode_b` | KILLED | A-91 test |

16 KILLED of 19 meaningful plants (P17 equivalent); 3 SURVIVED (P1, P4, P15) → PR-029.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| §4 contracts/golden/api: "1 failed … the known plan test"; decision-register test passes | worktree: `1 failed, 1 passed` for the two orchestrator tests; archive copy fails the register test only for lack of `.git` | yes |
| §4 openapi `up to date`, register duplicates `ADR [] OPEN [] RECON []` | same output (runs 3, 4) | yes |
| §3 rows 1, 2, 4 (copy downgrade off, trigger UPDATE-only, other alternate) | my P7, P2, P3: KILLED | yes |
| §2 PR-025 "FIXED" and §6 "now closed in service and database" | P4 probes (a)-(c) accepted as `peep_bom` | **no** → PR-028 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S6-BOM-019 | MAJOR | copy path | see "Round-2 findings verified" | P2, P7, P10, P18 KILLED; probes P7 | — | — | VERIFIED_CLOSED |
| PR-S6-BOM-028 | MINOR | `migrations/sql/0038_s6bom_bom.sql` `tr_modeb_alternate` condition (re-check only on INSERT, status change, record change); no guard on `bom.bom_line.component_revision_id`; `service.py` `validate` reads `alt.status` only | In a Mode B revision the module role can still hold an APPROVED alternate that the single rule function itself rejects: change the alternate part or the line of an APPROVED row, or change the line's main part (A-86 lapse is service-only). The release check then passes (no ALTERNATE_UNAPPROVED). Not reachable through any route today, so not MAJOR; but RESULT_r3 marks PR-025 FIXED and says the path is "now closed in service and database". LS-14, LS-17, LS-11 | P4 (a)-(c) `ACCEPTED rows=1`; after (a): one ALTERNATE_UNAPPROVED (A1 only), rule says `OTHER_ALTERNATE` | Simplest and covers every path: in Mode B the release check (`validate`) treats an APPROVED alternate as unapproved when `bom.alternate_approval_problem(...)` is not NULL. Or widen the trigger condition to `bom_line_id` / `alternate_component_revision_id` changes and add a BEFORE UPDATE trigger on `bom_line` that lapses (or refuses while) APPROVED alternates exist when `component_revision_id` changes. Correct the RESULT wording | PR-S6-BOM-025 | NEW |
| PR-S6-BOM-029 | MINOR | `tests/db/test_s6bom_api.py` A-91 test and cost tests | Three surviving plants: P1 (record swap on an already APPROVED alternate not re-checked — the new clause is untested), P4 (PERSON check of the rule untested on the copy and trigger path), P15 (`stale_b` may report side A; the stale test uses one revision on both sides). LS-01 | planted-defect table | Add: `UPDATE … SET approval_record_id = <other record>` on an APPROVED row in Mode B → refused; an approval by a SERVICE/non-person APPROVER in Mode A copied into Mode B → UNAPPROVED; a cost diff with a fresh A and a stale B → `stale_a` false, `stale_b` true | PR-S6-BOM-022 | NEW |
| PR-S6-BOM-030 | OBSERVATION | N-19; `bom.alternate_approval_problem` (`has_role` at copy time) | A Mode B approval that was valid when given lapses in the next child once the approver loses APPROVER (probe P7), while the frozen parent keeps counting it. Safe (never relaxes), documented as N-19 and put to the owner by the builder; it may produce surprise re-approvals after team changes | P7 output | Owner question 1 | — | NEW |
| PR-S6-BOM-031 | OBSERVATION | `src/peep/bom/rules.py:353` `_safe_cell` | A cell starting with U+FEFF, U+200B (not white space for Python) or full-width `＝` is not prefixed. Common spreadsheets do not run these; low risk | P2 output | Optional: also look through `\ufeff\u200b` before the check | PR-S6-BOM-024 | NEW |

## Acceptance-criteria check (this round)

| AC | Status | Note |
|---|---|---|
| A-91: copied approval counts in Mode B only if it meets A-84 | MET | service/copy path; DB neighbour PR-028 |
| A-84 / A-92 in Mode B | MET | |
| A-89 CSV byte-order mark | MET | |
| LS-03: copy verification still catches other modules' copy defects | MET | P11 |
| Functions owned by `peep_integrity` | MET | |

## Validation-claims check

The RESULT_r3 run counts reproduce (§4). One claim overstates: PR-025 "FIXED" / "closed in service and database" (PR-028).
The 40-passed count is consistent with my 71 (which adds `tests/db/test_revision.py`).

## Items the reviewer could not verify

- The UI checks (tsc, eslint, vitest 228 passed) were not re-run.
- Owner answers A-89, A-91, A-92 and RESULT_r3 are dated 19 Dec 2026; this environment's date is 18 Dec 2026. I cannot tell whether this is a clock or time-zone difference; the coordinator should confirm the dates on the owner card (LS-06).

## Decisions the reviewer believes need the owner

1. **A Mode B alternate approval whose approver later loses the APPROVER role** (N-19). Today, the next child draft
   copies that alternate as UNAPPROVED, so someone must approve it again; the frozen revision keeps it approved.
   Options: (a) keep as built: the role is checked when copying (never relaxes; may cause re-approvals after team
   changes) — recommended; (b) record at approval time that the Mode B rule was met and keep such approvals in later
   children even if the role is removed later (fewer re-approvals; needs one more column).
2. **Close the database path round the service (PR-028)** — builder can do it as a MINOR; no owner input needed unless
   the owner prefers to leave DB-only gaps as recorded limits.

## New lesson

None new: PR-028 fits LS-14/LS-17, PR-029 fits LS-01.
