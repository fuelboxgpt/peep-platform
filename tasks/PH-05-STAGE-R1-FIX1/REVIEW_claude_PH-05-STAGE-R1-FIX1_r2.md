# Review — PH-05-STAGE-R1-FIX1 — deliverables (fix round of the PH-05 stage review R1) — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061), 2026-12-18 |
| Reviewed branch / commit | `task/PH-05-STAGE-R1-FIX1` at `2d9ac9d`; base `dev/PH-05` at `c73f0bc` (diff `dev/PH-05...task/PH-05-STAGE-R1-FIX1`, 48 files, +2451 / -106). Round 2 reviews the whole change set; the changes since round 1 (`a2b2623..2d9ac9d`) were read line by line |
| Inputs read | The change set and every changed code, test, contract, migration, CI and UI file. Files the changes touch: `src/peep/workflow/review.py` in full (`SubjectState`, `subject_states`, `_rounds`, `_approvals`, `_counted`; the gate's port), `src/peep/revision/vmodel.py` `_blockers` / `_read` (the gate that `independent_now` and `counts_now` must agree with), `src/peep/revision/trace.py` `authors`, `authors_by_item`, `copy_rows` (author source for gate and list; child-draft copy), `src/peep/api/routes/compliance.py` (`_round`, approval mapping), `src/peep/api/models_ph05.py` (`VModelBoardOut`, what the page can know of the mode), `ui/src/components/ph05/shared.tsx` `rulesOf` (how the page decides Mode A/B/UNKNOWN), `ui/src/wt3.ph05.test.tsx` (round order of the PR-002 cases), `tests/db/test_wp05_001_wt1_core.py`, `tests/db/api_support.py`, `tests/db/conftest.py`, `tests/db/test_api.py::structure` (helpers my probes reuse), `tools/install/new_env.py`, `src/peep/api/settings.py`, `src/peep/api/__main__.py` (to start the local stack), the live columns of `platform.entity` and `wp2.design_revision` (whether a backfill could map a parent item to its child copy). The brief, `CLAUDE.md`, `tasks/README.md`. The r1 review (closure check only). `RESULT_r2.md` read only after my runs, probes and plants below were done. Nothing else |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** — no CRITICAL or MAJOR open; all five r1 findings closed; three new MINOR findings and two OBSERVATIONS, none of which blocks the pull request into `dev/PH-05`; one owner question (PR-006) |

Test policy (ADR-091, coordinator's instruction): the full suite was **not** run here; CI runs it on the pull request.
Targeted runs instead (below). Own PostgreSQL 16 cluster (port 55493, then 55497 after the session's server restart),
fresh detached worktrees of `2d9ac9d` and of `c73f0bc` (for the upgrade probe). Docker Hub blocked: the e2e ran against
two local API processes set up with the CI step's exact install commands.

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite | Not run (ADR-091; CI). Targeted: `pytest -n 6` over `tests/db/test_ph05_stage_r1_fix1.py tests/db/test_ph05_api.py tests/db/test_ph05_contract.py tests/db/test_wp05_001_core_fix1.py tests/db/test_wp05_001_wt1_core.py tests/db/test_wp05_002_standards_api.py tests/api/test_ph05_a1_contract.py tests/api/test_ph05_stage_r1_fix1_contract.py tests/api/test_wp05_001_core_fix1_cli.py tests/contracts tests/golden` → `1250 passed, 9 skipped, 6 warnings in 128.77s (0:02:08)` (9 skips: shallow clone, as in r1) |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (row tuples of `register_data.py`) | `rows 478 dups []`; OI-219…OI-222 once each, RC-205, RC-206, RC-207 once each; OI-223…225, RC-208/209 unused |
| 5 | migration chain, one head | `heads ['0031']` (ScriptDirectory) |
| 6 | ui `npx vitest run`, `tsc --noEmit`, `eslint .` | `Test Files 8 passed (8)`, `Tests 205 passed (205)`; `tsc=0`; `eslint=0` |
| 7 | e2e `ui/e2e/ph05.spec.ts`, Chrome channel, two local API processes on a fresh database (`administrator --account-kind PERSON`, `roles …five…`, second process `PEEP_LOCAL_USER_ID=0e2e…0002`, `account-kind … PERSON`) | `3 passed (13.9s)` (Mode A; Mode B two-person incl. the new PR-002 / N-15 steps; SEooC child) |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type (mine, alone) | Shared test caught it? |
|---|---|---|---|---|
| K1 | `test_k1_*` (3), `test_n04_*` | passed | 0031: `CREATE TRIGGER tr_change_author …` removed | Yes — `3 failed`, first `test_n04_a_child_draft_keeps_the_parents_asil_writer_as_an_author` |
| K2 | `test_k2_a_mode_b_release_is_blocked_…` | passed | `_blockers`: `for kind, n in ():` | Yes — `test_k2_…` |
| K3 | `test_k3_the_sign_in_mode_…` | passed | 0031 `tr_auth_mode_once`: `IF false THEN` | Yes — `test_k3_…` |
| K4 | `test_k4_*` (API + contract) | passed | `asil_basis`: `if asil is None:` | Yes — `2 failed`, `test_k4_asil_basis_follows_a_known_profile_only[ASIL_B]` |
| K5 | vitest K5 cases + `ph05.spec.ts` SEooC | passed | `Assumptions.tsx`: `if (!seooc) return null;` | Yes — vitest `K5: a design that is no longer SEooC shows its flagged assumptions …` |
| K6 | M02 / M03 tests | passed | M02 = my Q09 (`not a.stale` dropped), M03 = my Q07 (`approver not in self.authors` dropped) | Yes — `test_m02_a_stale_approval_never_counts`; Q07 `3 failed` incl. `test_m03_…` |

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P5 old data and upgrade | **Old code `c73f0bc`, database at 0030, all through the routes**: four Mode B designs, each with a requirement created by S, tagged ASIL_D by S and lowered to ASIL_B by T (tag-change records); one left DRAFT, one `:submit` (IN_REVIEW), one `:submit` + `:reject` (REJECTED), one with a real structure `:submit` + `:freeze WORKING` (FROZEN) and a **child draft created from it at 0030**. Then `alembic upgrade head` with the branch code | `"alembic": "0030"`, `tag_changes 8`, T author rows `0`; then `UPGRADE OK`, `alembic 0031`; authors `DRAFT … [('ASIL_CHANGED', True) …]`, `IN_REVIEW … ('ASIL_CHANGED', True)`, `REJECTED … [('CREATED', False)]`, `FROZEN … ('ASIL_CHANGED', True)`, **`FROZEN child state=DRAFT authors(basis, is_T)=[('INHERITED', False)]`**; T reviews own-ASIL item in DRAFT: `403 REVIEW_INDEPENDENCE_VIOLATION`; **T reviews the copied item in the child: `201 … independent True independent_now True`** | PR-001 closed. New: a child draft made before 0031 never learns its parent's ASIL writer — PR-006 |
| P3 change after the fact | Reviewer R (AUTHOR+REVIEWER) reviews, another person signs APPROVER (QM item); R changes the **content** and restores it; then a third reviewer records round 2 and the APPROVER signs again | before `blockers=[]`, rounds `(1, True, True)`, sign-off `('APPROVER','APPROVED',False,True)`; after `blockers=['NO_INDEPENDENT_APPROVAL']`, rounds `(1, True, False)`, sign-off `(…, False, False)`; after round 2 `blockers=[]`, rounds `[(1,True,False),(2,True,True)]`, sign-offs `[(…False),(…True)]` | No — list, sign-offs and gate agree at each step |
| P3b disagreement attempt | Mode B QM item: R reviews, R signs APPROVER, SM (AUTHOR+SAFETY_MANAGER) signs SAFETY_MANAGER, then SM changes the content and back | `blockers=[] items=['APPROVED']`, sign-offs `[('APPROVER','APPROVED',False,True), ('SAFETY_MANAGER','APPROVED',False,False)]`; the page's own function `signOffNotCountingNow` on that data (vitest probe): `marked: [ 'A' ]` | **Yes** — the board and Reviews list show "Sign-off does not count now" while the release check reports nothing — PR-007 |
| P1 UNKNOWN | Design of a **Mode A** variant made pre-0029 (profile NULL, FIXTURE, superuser); the author reviews own item, another person signs APPROVED | `201 … counts_now False`; `profile=None blockers=[] items=['APPROVED']`, rounds `(1, False, False)`; the same on a GENERAL_PE design: `201 False` | Values never null (UNKNOWN not defaulted to true). But the page treats an UNKNOWN profile as Mode B (`rulesOf`), so it would show "does not count now" where no gate applies — part of PR-007 |
| P2 invalid | An author APPROVED on that UNKNOWN/Mode A design | `403 APPROVAL_POLICY_VIOLATION` | No |
| P6 boundaries | Two rounds: round 1 (REWORK) by R1, round 2 by R2; R1 later changes the content and back | rounds `[(1,…,True,False),(2,…,True,True)]`, `blockers=['NO_SAFETY_APPROVAL']` only (the item is ASIL_B; no SM signed) | No — an earlier round's `independent_now` is information only (N-13); the gate and board use the latest |
| P7 hand re-derivation | `independent_now` / `counts_now` rule against the gate: read `SubjectState.independent_now` (→ `independent_given(self.authors)`), `_round` (→ `independent_given(authors_by_item[subject])`), `approved_by` (→ `counts`), `_counted` (→ `counts`). `trace.authors` and `authors_by_item` read the same rows (`DISTINCT … work_product_author WHERE design_revision_id` [and `entity_id`]) | one function each for gate and field; all P3 outputs above consistent | No |
| P8 cross-feature seam | Browser: the Mode B e2e with the PR-002 / N-15 steps against the real servers; two UI plants that survive vitest re-run through the e2e (rebuilt page) | normal `3 passed`; U05 `3 passed`; U03 `3 passed` | Test gaps — PR-008 |
| P4 freeze and replay | Real WORKING freeze at 0030, then upgrade adds RECORD author rows to the FROZEN design (not hashed content) | upgrade OK; FROZEN design keeps state | Not deepened (lockfile verify not re-run) — see "could not verify" |

Removing the "latest round" clause (`9b8ab1d`): `newest_by_role` is built from `resting`, the approvals whose
`review_id == rv.id`; approval ids are primary keys, so `newest.id == a.id` implies `a.review_id == rv.id`; with no
round, `rv is not None` already yields false. Behaviour-neutral (read and confirmed by plant Q08: dropping `newest.id ==
a.id` instead is KILLED).

Contract change: `contracts/openapi/peep-api.v1.json` adds `ApprovalOut.counts_now` and `ReviewRoundOut.independent_now`
(both required, response-only) and changes one description (`asil_basis`). No field removed, renamed or retyped; no
request body changed. Additive for clients that read responses; a strict client that rejects unknown response fields
would see new fields (the usual meaning of additive).

## Planted defects (reviewer's own, each alone, restored with `git checkout` after the run)

Python plants: `pytest -q -x -n 6` over `test_ph05_stage_r1_fix1.py`, `test_ph05_api.py`, `test_wp05_001_wt1_core.py`,
`test_wp05_001_core_fix1.py`. UI plants: `npx vitest run src/wt3.ph05.test.tsx`; U03 and U05 also through the e2e.

| # | Defect planted (one line) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| Q01 | 0031 backfill `NOT IN ('REJECTED','FROZEN')` | Py | KILLED | `test_p5_an_upgrade_from_0030_…` |
| Q02 | 0031 backfill `WHERE true` (r1 behaviour) | Py | KILLED | `test_p5_…` |
| Q03 | `independent_given`: `return self.independent` | Py | KILLED | `test_pr002_a_reviewer_who_writes_the_asil_…` |
| Q04 | `_round`: `independent_now=rv.independent` | Py | KILLED | `test_pr002_a_reviewer_…` |
| Q05 | `_rounds`: authors looked up by `r[2]` (kind) | Py | KILLED | `test_pr002_a_reviewer_…` |
| Q06 | `authors_by_item`: `AND basis <> 'ASIL_CHANGED'` | Py | KILLED | `test_pr002_a_reviewer_…` |
| Q07 | `counts`: without `approver not in self.authors` | Py | KILLED | `test_n15_a_safety_manager_…` (3 failed) |
| Q08 | `counts`: without `newest.id == a.id` | Py | KILLED | `test_n15_a_safety_manager_…` |
| Q09 | `counts`: without `not a.stale` | Py | KILLED | `test_m02_a_stale_approval_never_counts` |
| Q10 | `_counted`: `approved_by(role)` instead of `counts(a)` | Py | KILLED | `test_n15_a_safety_manager_…` |
| Q11 | `create_approval` returns without `_counted` | Py | KILLED | `test_n15_a_signer_…` |
| Q12 | route `_round`: `independent_now=r.independent` | Py | KILLED | `test_pr002_a_reviewer_…` |
| Q13 | `counts`: `rv.independent` instead of `self.independent_now` | Py | KILLED | `test_pr002_a_reviewer_…` |
| Q14 | `_blockers`: "now among the authors" reason `if False` | Py | KILLED | `test_p5_…` |
| U01 | ReviewPanel sign-off mark also in Mode A | vitest | KILLED | `N-15: Mode A shows no 'does not count' mark` |
| U02 | `signOffNotCountingNow`: `!a.stale` dropped | vitest | **SURVIVED** | — |
| U03 | `notIndependentNow`: first round in list order kept (`if (!seen)`) | vitest + e2e | **SURVIVED** | — (e2e `3 passed`) |
| U04 | sign-off warning back to `!latest.independent` | vitest | KILLED | `PR-002: a round whose reviewer has since become an author …` |
| U05 | `StageBoard`: sign-off mark computed in Mode A too | vitest + e2e | **SURVIVED** | — (e2e `3 passed`) |
| U06 | `signOffNotCountingNow`: records of any round, not the latest | vitest | KILLED | `N-15: no board mark when the newest sign-off …` |
| U07 | Reviews list badge `false &&` | vitest | KILLED | `PR-002: a round whose reviewer …` |

21 plants: 18 KILLED, 3 SURVIVED (all UI, PR-008). Plus the five K-type plants above, all KILLED.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| §3.3 D10 `notIndependentNow`: earliest round taken as latest (`r.round < seen.round`) KILLED | vitest `2 failed` (`PR-002: the board marks …`, `PR-002: the board shows no such mark …`) | Yes. Note: my variant U03 (first round **in list order**) survives because the vitest data list rounds newest first, the server sends them oldest first (PR-008) |
| §8.3 S1 `counts` without `newest.id == a.id` KILLED after `9ab5743` | my Q08 KILLED by `test_n15_a_safety_manager_…` | Yes |
| §3.2 P5 (old code through the routes, then upgrade; lowerer refused in DRAFT) | my P5: `UPGRADE OK`, `0031`, REJECTED design without ASIL_CHANGED row, `403 REVIEW_INDEPENDENCE_VIOLATION` | Yes |
| §8.3 S2 equivalent, clause removed | argued above from `subject_states`; nothing to re-run | Yes (by reading) |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-STAGE-R1-FIX1-001 | MAJOR (r1) | `migrations/sql/0031_ph05_stage_r1_fix1.sql` backfill | 0031 aborted on a database holding a tag change in a REJECTED design | P5 above, through the real routes of the old code: DRAFT, IN_REVIEW, REJECTED, FROZEN (+ child) → `UPGRADE OK`; Q01/Q02 killed by the extended `test_p5_…` | — | r1 PR-001 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R1-FIX1-002 | MINOR (r1) | `review.py`, `ReviewRoundOut`, UI | Review list / board said independent / APPROVED while the gate counted the round out | P3 / P3b outputs; route tests `test_pr002_*`; e2e steps; plants Q03–Q06, Q12, Q13, U04, U07 killed. RESULT_r1 §6 corrected in RESULT_r2 §1 | — | r1 PR-002 | VERIFIED_CLOSED (see PR-007, PR-008 for the new marks) |
| PR-PH-05-STAGE-R1-FIX1-003 | MINOR (r1) | `identity/local.py::bootstrap` docstring; install guide A-58 sentence | Docstring and guide said a second account is refused | Docstring now describes the behaviour; guide: "an install set up as this guide describes cannot use Mode B … (Starting a second PEEP server … does create a second …" — matches the owner's "correct the wording" | — | r1 PR-003 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R1-FIX1-004 | OBSERVATION (r1) | `DECISIONS.md` N-05 | Wording for Mode A UNKNOWN | dated correction in N-05 | — | r1 PR-004 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R1-FIX1-005 | OBSERVATION (r1) | CI `stack` job | Container path of the browser test not runnable here | still not runnable (Docker Hub blocked); local two-process run passes | Check the `stack` job result on the pull request before merge | r1 PR-005 | STILL_OPEN (observation; CI only) |
| PR-PH-05-STAGE-R1-FIX1-006 | MINOR | `migrations/sql/0031_ph05_stage_r1_fix1.sql` backfill; `trace.copy_rows` | A-53 is not applied to **child drafts made before 0031**. The backfill adds `ASIL_CHANGED` rows only where a tag-change record exists; tag-change records are not copied into a child, and a child made at 0030 received only `INHERITED` rows of the parent's then authors (without the ASIL writer). After the upgrade the parent's ASIL writer can review (and so approve) the copied item in the child as independent, while a child made after 0031 carries the writer as `ASIL_CHANGED` (`test_n04_a_child_draft_keeps_…`). N-12's "child drafts read them" holds only for children made later. Reach: databases that ran 0029/0030 with Mode B data (dev/PH-05 builds; nothing of PH-05 on `main`) | P5: `FROZEN child state=DRAFT authors=[('INHERITED', False)]`; `CHILD T reviews the copied item: 201 … independent True independent_now True` | Owner decides (question 1): (a) state it as a known limit in N-12 / OI-220 (dev data only) — recommended; (b) extend the backfill to children by lineage (`parent_revision_id`) — needs a parent-item → child-item map, which `platform.entity` does not hold (only requirements could be matched by key); (c) block the upgrade's effect by marking such children's reviews not independent | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-007 | MINOR | `ui/src/components/ph05/shared.tsx` `signOffNotCountingNow`, `StageBoard.tsx`, `Reviews.tsx`; `ApprovalOut.counts_now` description | The "Sign-off does not count now" mark can appear where the release check has **no** blocker, so screen and gate still disagree in two cases: (1) a SAFETY_MANAGER sign-off on a QM item (the gate asks for SM only for ASIL A–D) whose signer later edits the item: board "Approved" + "Sign-off does not count now", blocker list empty although the badge title says "The release-blocker list says which"; (2) a design whose profile is UNKNOWN on a variant that never was Mode B (pre-0029): the gate does not apply (`blockers=[]`), but `rulesOf(null)` is not "A", so the page shows the Mode B mark for any APPROVED sign-off with `counts_now` false. `counts_now` itself is computed for Mode A designs too (`GENERAL_PE: 201 False`) though its text speaks only of the Mode B gate | P3b: `blockers=[] … ('SAFETY_MANAGER','APPROVED',False,False)` and vitest probe `marked: [ 'A' ]`; P1: `profile=None blockers=[] … ('APPROVER','APPROVED',False,False)` | Mark only the roles the gate requires for that item (APPROVER always; SAFETY_MANAGER when the item's ASIL is A–D), and do not show it where the gate does not apply (the page can read the variant's mode, or the board could state whether the gate applies). Say in the `counts_now` description what it means outside Mode B. The server rule itself is right | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-008 | MINOR | `ui/src/wt3.ph05.test.tsx` | Three single-line UI defects survive vitest (two also the e2e): U02 (stale sign-off marked too), U03 (`notIndependentNow` keeps the first round in list order — the vitest cases list rounds newest first, the server sends them oldest first, so in production this defect would mark the board from round 1), U05 (the V-model board shows the sign-off mark in Mode A; the Mode A test covers the Reviews page only) | U02, U03, U05 `Tests 59 passed`; U03 and U05 e2e `3 passed` | Add a board case with rounds in the server's order (oldest first) where only round 1 is not independent now; a Mode A board case with a non-counting APPROVED sign-off; a stale APPROVED sign-off case | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-009 | OBSERVATION | `DECISIONS.md` N-12 … N-14 | Build choices assessed: N-12 (0031 edited in place) is sound — 0031 is unmerged, and a database that ran the round-1 0031 either upgraded (so held no REJECTED tag change) or never recorded 0031; N-13 (every round) gives one meaning to the field; N-14 (page reads the review and approval lists) avoids a board contract change, at the cost of the page re-deriving "latest round" and "newest per role" in TypeScript — which is where PR-007/PR-008 sit | reading; P6 | None required; consider PR-007 when deciding N-14 | — | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| r1 PR-001 fix + test | MET | real-route upgrade from 0030 in every reachable state (PR-006 is a separate gap for old children) |
| r1 PR-002 (a) `independent_now` + UI badge | MET | one rule for gate and field; route, vitest and e2e tests; test gaps PR-008 |
| r1 PR-003 wording | MET | |
| N-15 (a) `counts_now` + UI mark | MET, with PR-007 | server field equals the gate's rule; the page's mark over-reports in two cases |
| N-01, N-03, N-04, N-09 recorded APPROVED | MET | in their rows and the "Owner answers" table |
| Contract additive only | MET | two required response fields, one description |
| UNKNOWN never defaulted | MET | both fields are derived booleans, false when no author is recorded; `asil_basis` null for UNKNOWN (K4) |
| Brief items 1–14 (r1 AC table) | MET as in r1 | re-checked by K1–K6 plants and the targeted run |

## Validation-claims check

The claims I re-ran reproduce (D10, S1, P5, S2 by reading; ruff, openapi, register, one head, vitest count 205, e2e
`3 passed`). The report says openly that the CI container path and the full suite did not run here. RESULT_r2 §6 says
that a database that ran the round-1 0031 is unaffected; true. N-12's "child drafts read them" is true only for children
made after 0031 (PR-006).

## Items the reviewer could not verify

- The CI `stack` job (compose override, `app2`): Docker Hub blocked; only its commands against two local processes.
- The full suite (ADR-091: CI).
- `lockfile:verify` on the FROZEN design after the upgrade (the backfill writes RECORD rows, not hashed content; not re-run
  after the session restart).

## Decisions the reviewer believes need the owner

1. **Old child drafts and the ASIL-writer rule (PR-006).** If, before this update, someone wrote an item's ASIL in a
   design and a new draft was then made from that design, the new draft does not know who wrote the ASIL. After the
   update, that person can still review the item in the new draft and the review counts as independent. Drafts made
   after the update are handled correctly. This only affects databases that already ran the PH-05 test builds.
   Options: (a) write it down as a known limit and move on (recommended: no released data is affected, and a reliable
   repair needs an item mapping PEEP does not store); (b) repair requirements only, matching them by key; (c) mark every
   review in such old drafts as not independent.
2. **When the screen should say "Sign-off does not count now" (PR-007).** The mark is shown even when the release check
   does not need that sign-off: a safety-manager sign-off on a QM item, or a design whose compliance mode is unknown on a
   Mode A product. The release check then shows no problem, but the screen does.
   Options: (a) show the mark only for sign-offs the release check actually needs, and only where the check applies
   (recommended: screen and check then agree in every case); (b) keep it, and change the badge text to say the sign-off
   would not count if it were needed; (c) leave as is.
