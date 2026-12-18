# REV-PH-05-STAGE-R2 — PH-05 stage review, round 2 (DR-061)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`stage-reviewer`, Fable 5.2, model id `claude-fable-5-2`), no part in building or reviewing any PH-05 task or the fix round `PH-05-STAGE-R1-FIX1`; 2026-12-18 |
| Reviewed branch / commit | `dev/PH-05` at `1694618` (merge of PR #101, `PH-05-STAGE-R1-FIX1`); stage start `main` `01b7597`; change set `git diff 01b7597..1694618` (171 files, 23748 insertions, 1027 deletions). The fix round alone: `git diff 52fc5d0..1694618` |
| Worktree / database | Cloud workspace. Detached worktree `/home/claude/wt-stage-r2`; own PostgreSQL 16 clusters under `/tmp` (ports 55462 tests, 55463 browser test). Probes and planted defects ran in copies under `/tmp` (`git archive` of `01b7597`, `52fc5d0`, `1694618`), never in the worktree. Nothing committed or pushed; this file is the only file written |
| Inputs read | `CLAUDE.md`; `.claude/agents/stage-reviewer.md`; `tasks/PH-05/STAGE-REVIEW-R1.md`; `tasks/PH-05/OWNER-ANSWERS-R1.md` (A-01 … A-59); `tasks/PH-05-STAGE-R1-FIX1/` TASK_BRIEF, DECISIONS, STATUS, RESULT_r2 (set-up part); `tasks/PH-05/STAGE_PLAN.md`; migration 0031 (whole) and the parts of 0029 it rests on; `src/peep/workflow/review.py` and `src/peep/revision/vmodel.py` (whole); the fix round's diff of `trace.py`, `rbac.py`, `local.py`, `standards.py`, `models_ph05.py`, `routes/compliance.py`, the `ui/src` PH-05 files, `ui/e2e/ph05.spec.ts` (whole), `ci.yml` (`stack` job), `tools/ci/e2e-second-person.compose.yml`; the register rows the fix round added or changed; ADR-091, ADR-092, ADR-095 changes; install guide changes. After the reviewer's own runs: the findings tables and the SURVIVED rows of the fix round's three `REVIEW_claude_*` files and of `RESULT_r1…r3` |
| Verdict | **PASS with Minors** — no Blocker, no Major. All 17 round-1 findings are closed or closed by an owner decision except one records item (FND-013 a, part). 7 new Minor findings (FND-018 … FND-024). Open owner questions in section 9 |

File name and ids as the lead asked (same as round 1): `tasks/PH-05/STAGE-REVIEW-R2.md`, findings `FND-nnn` continuing at
FND-018. An AI review never approves; the owner decides.

**Environment note.** The cloud workspace restarted once during this review (13:46 IST): every background process and
the first database cluster were lost, the files under `/tmp` and this worktree were kept. Runs that had finished are
quoted as they were; runs that were cut are marked "cut by the restart" and were started again.

## 1. Summary in plain words

- The Blocker of round 1 is closed: the PH-05 pages now have a browser test against the real server
  (`ui/e2e/ph05.spec.ts`, three tests: Mode A, Mode B with a second FIXTURE person, former SEooC). The reviewer ran it
  here against two real API processes on a fresh install: all 8 browser tests passed. The second person is created by
  the product's own start step and added through the members route; no row is written by hand (owner N-01 approved).
- The three Majors are closed as the owner answered: the ASIL writer counts as an author (migration 0031, with the
  backfill skipping REJECTED designs); every Mode B release is blocked while content of any of the 14 untracked kinds
  exists; the standard-package pin is recorded for the next phase (OI-219) and the wrong sentence is corrected.
- The upgrade works with real data: a database built with `main` (`01b7597`), then used with the round-1 code (0030,
  including a review written by an ASIL writer and a rejected design), upgrades to 0031; old frozen designs verify and
  replay `REPRODUCED`; the old review by the ASIL writer no longer counts, and the screen fields say so.
- The release check, the two new "now" fields and the new "needed" field use one shared rule; in every case probed
  the marks the page would show agree with the release-blocker list.
- New Minor findings: one wording question on A-53 (only a change of the ASIL makes the tag writer an author, not a
  change of the tag's other fields), test gaps found by planted defects, and stale status words in records. No RELEASE
  freeze can pass today in either mode (P9 is not built), as in round 1.

## 2. Validation runs (real output)

| # | Command | Real output |
|---|---|---|
| 1 | Full suite `bash tools/ci/run_tests.sh 2` | Not completed; see the end of this section |
| 2 | `ruff check src tests migrations tools` (CI scope) | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | Register duplicates (script over every row table of `register_data.py`) | 12 tables, 513 rows, `dups []` in each (ADR 94, OPEN 158, RECON 122, LEGACY_MAP 10 …). `build_registers.py` in a copy: `recon 122 adr 94 decisions 33 issues 125`; the CSV files it writes are identical to the committed ones |
| 5 | Migration chain | Alembic heads `['0031']`; chain 0031 → 0030 → 0029 → 0028. `git diff 52fc5d0..1694618 --name-status -- migrations/`: two added files (`0031_*.sql`, `0031_*.py`), nothing modified: 0001 … 0030 untouched by the fix round. `git diff 01b7597..1694618 -- migrations/`: six added files (0029, 0030, 0031) |
| 6 | PH-05 test files: `pytest -q -n 2 -m "not serial"` over `tests/db/test_ph05_stage_r1_fix1.py`, `test_wp05_001_wt1_core.py`, `test_wp05_001_core_fix1.py`, `test_ph05_api.py`, `test_ph05_contract.py`, `test_wp05_002_standards_api.py`, `tests/api/test_wp05_001_core_fix1_cli.py`, `test_ph05_a1_contract.py`, `test_api_contract.py`, `test_ph05_stage_r1_fix1_contract.py` | `451 passed, 2 warnings in 81.40s (0:01:21)` |
| 7 | Golden vectors | `git diff 01b7597..1694618 --name-only -- worksheets tests/golden packages/fixtures`: no file |
| 8 | UI (`/tmp` copy, Node 22.23): `npx tsc --noEmit`, `npx eslint .`, `npx vitest run`, `npm run build` | tsc exit 0; eslint exit 0, no output; vitest `Test Files 8 passed (8)`, `Tests 216 passed (216)` in four of five runs; the first run, made while the Python suite used both cores, ended `1 failed | 215 passed (216)` (test name not captured; not seen again in four more runs under the same load, nor in the 13 plant runs). Build: `✓ built in 3.74s` |
| 9 | Browser tests, all specs: fresh database, two API processes of `1694618` (`python -m peep.api --prepare`, ports 8080 and 8081, second identity `0e2e…0002`), set up with the CI step's install commands (`administrator --account-kind PERSON`, `roles --roles AUTHOR,REVIEWER,SAFETY_MANAGER,APPROVER,ADMINISTRATOR`, `account-kind` for the second account); `PEEP_E2E_CHANNEL=chrome npx playwright test` | `8 passed (2.5m)`: design 4, ph05 3 (`Mode A: board with suspect badges, author's own review and self-approval as built`; `Mode B: mode selector, roles, independence refusals, review and sign-off by a second person`; `Mode B SEooC: a child draft of a former SEooC shows its flagged assumptions of use, for deletion only (A-32)`), workspace 1 |
| 10 | Upgrade from `main` with real data (probe U, section 4) | passed |
| 11 | CI on PR #101 | The coordinator states that CI was green on PR #101 on all jobs including the container job `stack`. Cited, **not verified** by the reviewer (the `stack` job cannot run here: no Docker) |

Full suite (run 1): **not completed here**. Three attempts, no failure seen in any:

| Attempt | Result |
|---|---|
| 1 | stopped by the reviewer at `[ 64%]` (a misjudged time budget); only passes up to there |
| 2 | cut by the workspace restart at `[ 60%]`; only passes up to there |
| 3 | `[ 65%]` after 40 minutes (about 2950 tests, every one a pass; no `F` or `E` in the log), then stopped by the reviewer: the rest is the slow API part and ran at about 1 % in 5 minutes on two cores shared with the plant runs |

In its place, as the lead allowed: runs 2 … 6 above and

| # | Command | Real output |
|---|---|---|
| 12 | `pytest -q -n 2 -m "not serial" tests/contracts tests/golden` | `1094 passed, 2 warnings in 97.87s (0:01:37)`; `-m serial` over the same folders: `1094 deselected` (no serial test there) |

So the full suite at `1694618` rests on CI (ADR-091), as stated by the coordinator; not verified here.

## 3. Stage exit criteria (`STAGE_PLAN.md` §2 "Done when", §3)

| Criterion | Round 1 | Round 2 | Note |
|---|---|---|---|
| WT-1: every route returns its locked body | MET | MET | run 6 |
| WT-1: a changed requirement marks downstream links suspect | MET | MET | run 6; browser test (Mode A: "⚠ 1 suspect out / in") |
| WT-1: Mode B RELEASE freeze refused while a link is suspect or a work product lacks an accepted latest review and an independent approval | MET for requirements and tagged items | MET, and for all 14 untracked kinds (A-54) | probe U (13 kinds present in one design, each with its line, also under P1 of the release check); FND-020 (test pins one kind only) |
| WT-1: Mode A golden vectors unchanged | MET | MET | run 7 |
| WT-1: profile written into the lockfile; child draft copies links and tags | MET | MET | probe U (0.3 header on a real freeze after the upgrade) |
| WT-2: files validate, loader, both routes | MET | MET | install guide now names the load step (FND-013 d closed) |
| WT-3: pages, vitest against mocked bodies | MET per CI | MET, run here | run 8 |
| WT-3: **end-to-end once WT-1 merges** | **NOT MET** | **MET** | run 9; container path in CI cited, not verified |
| Standard packages pinned in lockfile section A (ADR-089 §4) | NOT MET, not recorded | NOT MET, **recorded as open by owner decision** (A-55, OI-219) | docstring corrected |
| Stage review after the merges | R1 | this file | |

## 4. Cross-task probes (real output; FIXTURE data; scratch copies)

| # | Probe type | What was tried | Real output | Defect? |
|---|---|---|---|---|
| U | P5 old data, P4 freeze and replay, P8 | Three steps on one database, each with that commit's own code and API. **(1) `01b7597` (0028):** FA = Mode A design with a run, WORKING-frozen; FB = the same on a Mode B / ASIL D variant, frozen; RC = Mode B design left IN_REVIEW; RD0 = Mode B draft with a structure; RD = draft on a SEooC variant. **(2) `52fc5d0` (0030):** install commands, two more FIXTURE people; on RD0: profile set, requirement tagged ASIL_D by its author, X (AUTHOR, REVIEWER, APPROVER, SAFETY_MANAGER) lowers it to QM, **reviews and approves it** (allowed at 0030, round-1 probe S1); a second requirement reviewed and signed by Y; a new Mode B design RJ with two tag changes, submitted and **rejected**. **(3) `1694618`:** `alembic upgrade head`, then the head API | (1) `version ('0028',)`, three `peep-lockfile/0.2`. (2) `version ('0030',)`; `roles` before `administrator`: `refused: ROLE_CHANGE_REFUSED … the tenant has 0, not including this one` (the 0030 text, FND-008); `X (the ASIL writer) reviews at 0030: 201 True`; `X approves at 0030: 201`; tag changes `DRAFT ASIL_D`, `DRAFT QM (X)`, `DRAFT ASIL_B`, `IN_REVIEW ASIL_C`, `IN_REVIEW ASIL_A (X)`; author rows `CREATED 3`. (3) `version ('0031',)`; author rows `DRAFT ASIL_CHANGED 3`, `DRAFT CREATED 2`, `REJECTED CREATED 1` (none written into the rejected design); FA and FB `lockfile:verify`: all six `…_ok: True`, `mismatches: []`; `:replay` FA, FB: `201 … 'outcome': 'REPRODUCED'`; FA board `None None []`; FB board `None None [CHANGE_TRACKING_MISSING, NOT_REVIEWED, PROFILE_UNKNOWN, UNTAGGED]`. Child of FA: run 201, submit 200, WORKING freeze `200 True`, header `peep-lockfile/0.3 … GENERAL_PE … asil_level None`, verify `[]`, replay `REPRODUCED` | No |
| U-A53 | P5, P8 seam 0031 × review list × gate | The round X wrote at 0030 on the item whose ASIL X had lowered, read with the head API | round `(independent, independent_now) = (True, False)`, 1 stored author; X's sign-off `('APPROVER','APPROVED', stale False, counts_now False, needed_for_release True)`; Y's two sign-offs on the other item `counts_now True, needed True`; blocker `NO_INDEPENDENT_APPROVAL: V-REQ REQ-U-001: the reviewer of round 1 is now among the authors (A-53)`; board item still `APPROVED`. X reviews again: `REVIEW_INDEPENDENCE_VIOLATION`; Y reviews round 2: `201 True True`, 2 authors; X approves round 2: `REVIEW_INDEPENDENCE_VIOLATION`; Y approves: 201; the blocker line is gone | No (N-03 as the owner approved) |
| U-A54 | P8 seam structure × gate × release check | RD0 (Mode B, a real structure, nothing of it tagged) on the board; RC after profile set, return and re-submit, in `GET /release-check`; a child of FB | 13 lines `CHANGE_TRACKING_MISSING: <KIND> (n in this design) has no change producer …` for ANALYSIS_REQUEST 1, CONSTRAINT_INSTANCE 1, DESIGN_OBJECT 13, METHOD_RESOLUTION 1, NET_INSTANCE 19, OPERATING_CONTEXT 3, OPERATING_ENVELOPE 1, PARAMETER_INSTANCE 6, PORT_BINDING 1, PORT_INSTANCE 16, REQUIREMENT_ALLOCATION 1, STAGE_CONFIGURATION 3, TERMINAL_NC_DECLARATION 6 (the registry rows of that design: these 13 kinds plus REQUIREMENT_REVISION). The same 13 lines as `MODE_B_GATE: …` under P1 of the release check; before the re-submit also `a peep-lockfile/0.2 lockfile carries no compliance pin … return and re-submit` (A-29); after it the header is `peep-lockfile/0.3 … AUTOMOTIVE_ISO26262_ASPICE … ASIL_D`. `platform.entity_kind`: 16 CONTENT kinds, 2 tracked (`REQUIREMENT_REVISION`, `ASSUMPTION_OF_USE`) = 14 untracked; the 14th, COMPONENT_ASSIGNMENT, registers its entity too (`design_model/assignments.py:111`) | No. A-54 covers all 14 kinds from the registry |
| U-A56 | P6 authority | As module role `peep_identity`: `UPDATE platform.user_account SET auth_mode = 'OIDC'` | `RECORD_IMMUTABLE: user account …: auth_mode LOCAL_SINGLE_USER is recorded once (A-56)`. `peep_identity` has no DELETE on `platform.user_account` (0001:717 grants SELECT, INSERT, UPDATE), so the record cannot be replaced either | No |
| Q1 | P8 seam A-53 × tag fields | Mode B, ASIL_D requirement of another author. X (AUTHOR, REVIEWER, APPROVER, SAFETY_MANAGER) rewrites its tag: stage V-REQ → V-SYS, process group, base practice; **same ASIL**. Then X reviews and signs both roles. Also: X writes the first tag without an ASIL, the author sets QM, X reviews | `Q1 X rewrote tag (same ASIL): V-SYS SWE FIXTURE.BP9`; authors of the item: only its creator (`CREATED`, `ASIL_CHANGED`); `X reviews: 201 True True`; `X approves: 201 201`; `blockers: []`. First tagger without ASIL: `201 True` | **FND-018** (owner wording question) |
| Q4 | P7 hand check, P8 seam `counts_now` × `needed_for_release` × gate | One Mode B design, seven states in sequence: QM item with a SAFETY_MANAGER sign-off; an untagged requirement approved, then its approver changes it and back; APPROVER approved then REJECTED; a safety manager writes the ASIL and back; round 2 without and with sign-offs; the reviewer writes the ASIL and back. After each: for every sign-off, "needed, APPROVED, not stale, not counting" (what the page marks) against a `NO_INDEPENDENT_APPROVAL` / `NO_SAFETY_APPROVAL` line for that subject | In all seven states every marked sign-off has its blocker line and no counting, needed sign-off has one. Examples: QM item's SAFETY_MANAGER record `counts_now True, needed False`, no line; replaced APPROVER record `needed False`; after round 2 all round-1 records `counts False, needed False`; after the reviewer's ASIL write `rounds (1, True, False), (2, True, False)`, both round-2 sign-offs `counts False, needed True`, blockers `NO_INDEPENDENT_APPROVAL`, `NO_SAFETY_APPROVAL`. (The script's own "disagreement" for the untagged requirement was a label lookup miss in the script: the line `NO_INDEPENDENT_APPROVAL` for it is in the list) | No: one rule (`vmodel._needed`, `SubjectState.reads` / `counts`) |
| Q6 | P1 UNKNOWN × the new fields | A reviewed and signed design made UNKNOWN (FIXTURE, as a pre-0029 row), once on a Mode B variant, once on a variant that never was Mode B; then the signer writes the ASIL and back | Mode B variant: `needed True` on both, blockers `[PROFILE_UNKNOWN]`; after: round `(True, False)`, `counts False, needed True`, blockers `PROFILE_UNKNOWN, NO_INDEPENDENT_APPROVAL, NO_SAFETY_APPROVAL`. Never-Mode-B variant: `needed False` throughout, blockers `[]`. `asil_basis while UNKNOWN: ASIL_B None` in both | No (FND-011 closed) |
| Q7 | P8 seam A-53 × other kinds × modes | X writes the ASIL of an assumption of use (tracked kind, SEooC design), then reviews it. Mode A: the ASIL writer reviews | `X (ASIL writer of the assumption) reviews it: 403 REVIEW_INDEPENDENCE_VIOLATION`; basis on SEooC `ASSUMED`. Mode A: `201 False False`, blockers `[]` (allowed, never independent) | No |
| T | P4 | Replay and verify of the 0.3 child frozen after the upgrade | verify `[]`, replay `REPRODUCED` (tamper of a 0.3 pin was probed in round 1; the lockfile code is unchanged by the fix round) | No |
| E | P8 UI × API | Browser run 9; pagination of the two lists the board now reads | `ph05.reviews` / `ph05.approvals` use `getAll` (`ui/src/api.ts:267,270`, pages of 200 until `next_cursor` is null), so a board with more than one page of rounds still gets every mark | No |
| F | P2 | `0031` replaces `wp2.tr_review_check`: its text against the 0029 version | The only difference is the N-04 condition and its message (`cardinality(authors) = 0` → `NOT EXISTS … basis <> 'ASIL_CHANGED'`); nothing else of the 0029 function was lost; 0030 does not touch it | No |

## 5. Known bug types and planted defects

Known bug types of the fix round (brief K1 … K6): their shared tests are in run 6 and passed. Planted again on the merged
code: K1 = K1b, N01, N02, N19, N34; K2 = N07, N08, N23; K3 = N04; K4 = N20; K5 = UB, UC, UF, E1, E4; K6 = M02, M03, M14,
M18, M21, M23. Bug types of the earlier work packages were planted in round 1 (M01 … M25, M36); the six that survived
then are planted again here.

Method. Each defect is one text replacement that matched exactly once, alone in a copy of `1694618` under `/tmp`.
Python plants: `pytest -q -x -n 2` over `tests/db/test_ph05_stage_r1_fix1.py`, `test_wp05_001_wt1_core.py`,
`test_wp05_001_core_fix1.py`, `test_ph05_contract.py`, `test_ph05_api.py`, `tests/api/test_wp05_001_core_fix1_cli.py`,
`test_ph05_a1_contract.py`, `test_ph05_stage_r1_fix1_contract.py`, `tests/contracts/test_schemas.py`; control without a
defect: `308 passed, 2 warnings in 143.36s`. UI plants: `npx tsc --noEmit && npx vitest run` in a full copy; control
`Tests 216 passed (216)`. Browser plants: fresh database, both API processes started from the planted copy (or the
planted page build), `npx playwright test e2e/ph05.spec.ts`; control run 9.

### 5.1 The six survivors of round 1 (FND-014 … FND-017)

| # | Planted defect (one line) | R1 | R2 | First failing test |
|---|---|---|---|---|
| M02 | `review.py` `counts`: a stale approval still counts (`and not a.stale` removed) | SURVIVED | **KILLED** | `test_m02_a_stale_approval_never_counts` |
| M03 | `review.py` `counts`: the approver may be among the item's authors now | SURVIVED | **KILLED** | `test_n15_a_signer_who_writes_the_asil_after_signing_no_longer_counts_now` |
| M14 | 0029 `revision_variant_ever_mode_b`: a variant that left Mode B with a decision reference no longer counts | SURVIVED | **KILLED** | `test_m14_a_variant_that_left_mode_b_keeps_the_mode_b_rules_for_its_unknown_revisions` |
| M18 | 0029 `account_is_person`: every kind except SERVICE is a person | SURVIVED | **KILLED** | `test_m18_an_ai_account_is_never_a_person` |
| M21 | `rbac.install_roles`: the service refuses only above one account | SURVIVED | **KILLED** | `test_m21_and_fnd_008_roles_before_administrator_on_an_account_without_tenant_says_what_to_run` |
| M23 | `state_port.require_author`: AUTHOR asked only for a known Mode B profile, not for UNKNOWN on a Mode B variant | SURVIVED | **KILLED** | `test_m23_other_modules_ask_author_on_an_unknown_revision_of_a_mode_b_variant` |

### 5.2 Survivors named in the fix round's own records (planted again on the merged code)

| # | Planted defect (one line) | Result | First failing test |
|---|---|---|---|
| K1b | `trace.authors` leaves out `ASIL_CHANGED` rows (service) | KILLED | `test_k1_the_writer_of_an_asil_change_is_an_author_and_never_its_reviewer_or_approver` |
| P01 | `independent_given` without the reviewer-is-now-author check | KILLED | `test_pr002_a_reviewer_who_writes_the_asil_after_reviewing_is_shown_not_independent_now` |
| P02 | `content_author_known`: `basis IS NOT NULL` | KILLED | `test_n04_an_asil_writer_alone_does_not_make_an_untracked_item_reviewable` |
| S1 | `SubjectState.reads` without `newest.id == a.id` (a replaced record counts) | KILLED | `test_n15_a_safety_manager_who_changes_the_content_and_back_alone_stops_counting` |
| U02 | `signOffNotCounting`: `!a.stale` dropped | KILLED | vitest "PR-008 (i): a stale sign-off gets the stale mark, not 'does not count now', in either list" |
| U03 | `notIndependentNow`: first round in list order kept | KILLED | vitest "PR-008 (ii): the board takes the latest round, with rounds in PEEP's order (oldest first)" |
| U8 | `ReviewPanel`: wording decided from the open work product's sign-offs only | KILLED | vitest "PR-010: the review panel takes its wording from the whole design's sign-offs, not only the open work product's" |

Not planted again: fix-round r2 U2, U7, U8 (author's) and review r2 U05. Their lines (a board helper that worked out the
latest round and the newest record per role in the page) no longer exist: the page takes `needed_for_release` from the
server since PR-007. UA below is the nearest plant on the present code.

### 5.3 New single-line cross-feature defects (36)

| # | Seam | Planted defect (one line) | Result | Caught by / note |
|---|---|---|---|---|
| N01 | 0031 × tag-change record | trigger `tr_change_author` on `work_product_tag_change` fires `AFTER UPDATE` (never) | KILLED | `test_k1_the_writer_…` |
| N02 | 0031 review check | `IF NEW.reviewer_id = ANY (authors)` → `IF false` (database independence check off) | KILLED | `test_k1_the_database_counts_the_asil_writer_among_the_authors` |
| N03 | 0031 N-04 | review check: an ASIL writer alone makes the item reviewable | KILLED | `test_n04_an_asil_writer_alone_…` |
| N04 | 0031 A-56 × 0030 INSTALL_ROLES | `auth_mode` trigger accepts a change **to** `LOCAL_SINGLE_USER` | **SURVIVED** | FND-019: `test_k3_…` tries only LOCAL → OIDC |
| N05 | 0031 backfill × lifecycle | backfill skips `IN_REVIEW` designs too | **SURVIVED** | FND-019: the upgrade test holds DRAFT, REJECTED and FROZEN designs, none IN_REVIEW |
| N07 | A-54 × registry | `_untracked_content` leaves out one kind (`NET_INSTANCE`) | **SURVIVED** | FND-020: `test_k2_…` names `DESIGN_OBJECT` only |
| N08 | A-54 × tags | the per-kind lines are reported only when the design has a tag | **SURVIVED** | FND-020: the test's design has a tagged requirement |
| N09 | `needed_for_release` × Mode A | `_needed` ignores `mode_b` | KILLED | `test_pr007_no_sign_off_is_needed_where_the_release_check_does_not_apply` |
| N10 | gate × untagged requirement | `_needed` covers tagged items only | KILLED | `test_pr007_the_sign_off_roles_the_release_gate_needs` |
| N11 | `needed_for_release` × replaced record | `_counted` without `st.reads(a)` | KILLED | `test_pr007_a_safety_manager_sign_off_the_release_check_does_not_need_…` |
| N12 | `counts_now` × gate | field computed as "APPROVED and not stale" instead of the gate's rule | KILLED | `test_n15_a_signer_who_writes_the_asil_…` |
| N14 | gate × review list | `subject_states`: the gate gets no authors (`frozenset()`), the list still does | KILLED | `test_pr002_a_reviewer_who_writes_the_asil_…` |
| N17 | child draft × N-04 | `copy_rows`: an ASIL-only writer copied as `INHERITED` | KILLED | `test_n04_a_child_draft_keeps_the_parents_asil_writer_as_an_author` |
| N18 | child draft × A-02 | `copy_rows`: `bool_or` (a creator who also wrote the ASIL copied as ASIL writer only) | KILLED | `test_tc_plt_545_a_child_draft_copies_links_tags_authors_and_suspect_marks` |
| N19 | A-53 "sets" | `put_tag`: the first ASIL of an item writes no tag-change record | KILLED | `test_k1_the_database_counts_…`, `test_tc_plt_535_…` |
| N20 | K4 | `asil_basis`: UNKNOWN profile reports ASSIGNED again | KILLED | `test_k4_asil_basis_is_not_reported_while_the_asil_level_is_unknown` |
| N21 | FND-012 | `install_administrator` writes no audit event | KILLED | `test_fnd_012_…`, `test_the_roles_command_replaces_the_role_set_…` |
| N22 | FND-008 | the "run `administrator` first" refusal inverted | KILLED | `test_m21_and_fnd_008_…` |
| N23 | A-54 × release check | the freeze check drops `CHANGE_TRACKING_MISSING` lines (board still shows them) | KILLED | `test_k2_a_mode_b_release_is_blocked_while_untracked_content_exists` |
| N28 | A-18 × A-53 | `independent_given` without `self.independent` (a declared-author round counts when the reviewer is not an author now) | KILLED | `test_tc_plt_523_a_round_with_a_declared_author_is_never_independent` |
| N30 | A-53 service × database | `create_approval`: the service checks the round's stored authors only, not the subject's authors now | **SURVIVED** | FND-021: the database rule still refuses with the same code; the approval half of `test_k1_…` asserts the code only (the review half asserts the service's `details`) |
| N32 | gate | `sign_off_roles`: a QM item needs a SAFETY_MANAGER | KILLED | `test_tc_plt_531_…`, `test_pr007_…` |
| N33 | `needed_for_release` × untagged requirement | `sign_offs_needed` passes no requirements (an untagged requirement's sign-off "not needed" while the gate needs it) | **SURVIVED** | FND-021 (the built code is right: probe Q4) |
| N34 | 0031 N-02 | the tag-change trigger writes basis `CHANGED` | KILLED | `test_k1_the_database_counts_…`, `test_tc_plt_536_…` |
| UA | page × `needed_for_release` | `signOffNotCounting` ignores `needed_for_release` | KILLED | vitest "N-15: Mode A shows no 'does not count' mark", "PR-007: a sign-off the release check does not need gets no mark …" (5 failed) |
| UB | K5 | assumptions card hidden unless SEooC | KILLED | vitest "K5: a design that is no longer SEooC shows its flagged assumptions of use, for deletion only" |
| UC | K5 | "Flagged for review" mark never shown | KILLED | vitest "K5: …" (2 failed) |
| UD | V-model page × approvals list | board gets no approvals | KILLED | vitest "N-15: the board marks an Approved work product whose current sign-off the gate no longer counts" |
| UE | N-17 wording | `gateWords` inverted | KILLED | vitest "A-18: a round with a declared author …" (4 failed) |
| UF | K5 | Edit offered on a flagged assumption | KILLED | vitest "K5: on a SEooC design a flagged assumption of use is marked and offered for deletion only" |
| UG | page × `independent` | `notIndependentNow` marks every round with `independent_now` false, also one that never was independent | **SURVIVED** | FND-021 |
| UH | N-17 | `releaseCheckKnown` asks `needed_for_release && counts_now` | KILLED | vitest "N-17: an UNKNOWN design says 'would not count' until PEEP says a sign-off is needed for release". (A first form, `return rules === "B"`, failed the type check only — unused parameter — and is not counted) |
| UI | Reviews page × approvals list | work-product list gets no sign-off marks | KILLED | vitest "N-15: Mode B, a sign-off the gate no longer counts is marked …", "PR-007: an UNKNOWN design marks a sign-off only when PEEP says the release check needs it" |
| E1 | browser, K5 | UB in the built page | KILLED | SEooC test: `expect(locator).toBeVisible() failed … element(s) not found` (the card) |
| E3 | browser, server × page | server: `counts_now` true for every sign-off | KILLED | Mode B test: `Expected substring: "Sign-off does not count now"`, received `"REQ-E2E-B1 REQUIREMENT_REVISIONASIL DApprovedNot independent nowround 1Review and sign-off"` |
| E4 | browser, A-32 | server: a child draft does not flag the copied assumptions | KILLED | SEooC test: the child draft is not created (`expect(page).toHaveURL(/#\/revisions\/…/)` failed; the page stays on the variant) |

**49 valid plants: 42 KILLED, 7 SURVIVED.** By group: round-1 survivors 6 of 6 KILLED; fix-round survivors 7 of 7 KILLED;
new defects 36: 29 KILLED, 7 SURVIVED (N04, N05, N07, N08, N30, N33, UG). In every surviving case the built code is
right; the tests would not notice a later change (FND-019 … FND-021).

## 6. Findings

Severity (ADR-089 §2): Blocker = acceptance criterion failed, engineering error, or a Mode B independence / trace rule
broken; Major = material gap or inconsistency; Minor = local defect or record error.

### 6.1 Round-1 findings: closure

| R1 finding | Severity then | Owner answer | Status | Evidence |
|---|---|---|---|---|
| FND-001 no browser test of the PH-05 pages | Blocker | A-52 "Build it" | **CLOSED** | `ui/e2e/ph05.spec.ts` (three tests. Mode A: board, suspect badges, own review, `APPROVED` refused with `SELF_APPROVED` named, self-approval. Mode B: `MODE_B_NEEDS_TWO_MEMBERS`, roles on the Members page, author refused as reviewer and approver with PEEP's texts, the second person reviews and signs both roles in a session of their own, "no Mode B release blockers", then the A-53 marks. Former SEooC: flagged assumptions, delete only). Run 9 here: `8 passed`; plants E1, E3, E4 KILLED. Set-up through `python -m peep.api --prepare` (the install bootstrap), the install commands and `PUT /memberships/{id}/roles`: no SQL, no test-only route (N-01 APPROVED (a), owner 2026-12-18). `ci.yml` `stack` job runs it; the CI result is cited, not verified |
| FND-002 ASIL writer not an author | Major | A-53 | **CLOSED** (one wording question: FND-018) | `migrations/sql/0031_ph05_stage_r1_fix1.sql`: basis `ASIL_CHANGED`, trigger on `wp2.work_product_tag_change`, backfill `WHERE d.state <> 'REJECTED'`; `review.py:306-314, 347-362`; `trace.py` `authors`, `content_author_known`; tests `test_k1_*` (3), `test_p5_an_upgrade_from_0030_…`; probes U, U-A53, Q7; plants K1b, N01, N02, N19, N34 KILLED. "One person may hold several roles" kept: `test_k1_one_person_may_still_review_and_sign_both_roles_…`, probe U (Y signs review and both roles) |
| FND-003 untracked kinds do not block | Major | A-54 | **CLOSED** | `vmodel.py:126-132, 190-194` (one line per kind, from the registry); `test_k2_…`; probe U-A54 (13 kinds in one design, each blocks, also in the release check; the registry holds all 14); plant N23 KILLED. Tests pin one kind and a tagged design only: FND-020 |
| FND-004 standard packages not pinned | Major | A-55: next phase, record now | **CLOSED by owner decision** | register `OI-219` (OPEN, next-phase package, names the pin and the `base_practice` check); `src/peep/knowledge/standards.py:10-16` ("**That pin is not built** …") |
| FND-005 page ignores `flagged_for_review` | Minor | A-59 | **CLOSED** | `ui/src/api.ts` (`flagged_for_review`), `ui/src/pages/VModel.tsx` (card on every design that holds assumptions), `Assumptions.tsx:25,51,57`; vitest "K5: …" (2 cases); browser test 3; plants UB, UC, UF, E1 KILLED |
| FND-006 N-06 rationale, missing test | Minor | A-57, A-59 | **CLOSED** | `test_fnd_006_install_roles_refuses_signing_roles_for_an_account_not_recorded_as_a_person`; `tasks/WP-05-001-CORE-FIX1/DECISIONS.md` N-06 (reason corrected; stays PROPOSED, Q-2); ADR-095 §4 note |
| FND-007 `auth_mode` can be changed | Minor | A-56 | **CLOSED** | 0031 `platform.tr_auth_mode_once`; `test_k3_the_sign_in_mode_of_an_account_is_recorded_once`; probe U-A56. Direction "to LOCAL" not tested: FND-019 |
| FND-008 message of `roles` before `administrator` | Minor | A-59 | **CLOSED** | `rbac.py:193-198`; `test_m21_and_fnd_008_…`; install guide sentence on the order; plant N22 KILLED |
| FND-009 ADR-092 stale sentences | Minor | A-59 | **CLOSED** | ADR-092: two notes dated 2026-12-18, the old sentences kept |
| FND-010 stale `source_ref` line number | Minor | N-09 (a): leave the published file | **CLOSED by owner decision** | `packages/standards/iso26262.v2018.json` unchanged (hash-pinned). The correction waits for the next package version; no register row carries that reminder (FND-022 c) |
| FND-011 `asil_basis` while UNKNOWN | Minor | A-59 | **CLOSED** | `vmodel.py:102-109`; `test_k4_…`; `tests/api/test_ph05_stage_r1_fix1_contract.py`; probe Q6 (`None`); plant N20 KILLED. The contract wording (N-05, RC-205) is still PROPOSED (Q-2) |
| FND-012 `administrator` wrote no audit event | Minor | A-59 | **CLOSED** | `rbac.py:162-164`; `test_fnd_012_the_administrator_command_writes_its_audit_event`; guide "by both commands"; plant N21 KILLED |
| FND-013 records: (a) review files, (b) ADR-091, (c) PROPOSED rows, (d) guide | Minor | A-57, A-59 | **PARTLY** | (a) `tasks/WP-05-001-CORE-FIX1/REV-WP-05-001-CORE-FIX1-R1.md` is in the branch now; `tasks/PH-05-TESTGAP/` still holds only `RESULT_r1.md` (FND-022 a). (b) ADR-091 status and its register row carry the A-13 confirmation. (c) A-57 statuses set in both `DECISIONS.md` files. (d) guide §3b names `python -m peep.knowledge.standards` |
| FND-014 M03 test gap | Minor | A-59 | **CLOSED** | plant M03 KILLED |
| FND-015 M18 (AI account) | Minor | A-59 | **CLOSED** | `test_m18_an_ai_account_is_never_a_person`; plant M18 KILLED |
| FND-016 M14, M23 | Minor | A-59 | **CLOSED** | plants M14, M23 KILLED (`test_m14_…`, `test_m23_…`) |
| FND-017 M21, M02 | Minor | A-59 | **CLOSED** | plants M21, M02 KILLED (`test_m21_and_fnd_008_…`, `test_m02_a_stale_approval_never_counts`); the clause is kept (N-07, PROPOSED, Q-2) |

Count: 14 CLOSED, 2 CLOSED by owner decision (FND-004, FND-010), 1 PARTLY (FND-013), 0 OPEN.

### 6.2 New findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| FND-018 | Minor (owner wording; A-53) | `src/peep/revision/vmodel.py:327` (`if old_asil != asil:` — only then a tag-change record is written); `migrations/sql/0031_ph05_stage_r1_fix1.sql` (author row only from a tag-change record); `OWNER-ANSWERS-R1.md` A-53 ("The tag writer counts as an author") | A-53 as recorded says "the tag writer". Built: the writer of a **change of the ASIL**. Someone who rewrites the tag's other fields (V-model stage, process group, base practice) with the same ASIL, or writes the first tag without an ASIL, is not an author and may review and sign the item alone. These fields do not decide which sign-offs the release check needs, and changing them makes no review stale. The stage-review question the owner answered (R1 Q-2 a) spoke of "whoever wrote the item's ASIL", which is what was built; the record's wording is wider | Probe Q1: `X rewrote tag (same ASIL): V-SYS SWE FIXTURE.BP9`, `X reviews: 201 True True`, `X approves: 201 201`, `blockers: []` | Owner question Q-1. If "as built": one sentence in ADR-092 and in row A-53. If "every tag write": the tag row's writer recorded on every write (a forward migration 0032 and the service), with a test |
| FND-019 | Minor (test gaps on migration 0031) | `tests/db/test_ph05_stage_r1_fix1.py` `test_k3_…`, `test_p5_an_upgrade_from_0030_…` | Two planted defects in 0031 survive: (N04) the `auth_mode` trigger accepting a change **to** `LOCAL_SINGLE_USER` — the direction the INSTALL_ROLES rule of 0030 depends on (round-1 probe S6 flipped an account to OIDC **and back**); (N05) the backfill skipping `IN_REVIEW` designs, where reviews are still written. The built 0031 is right in both | section 5.3 | `test_k3`: also start from an account stored with another mode (FIXTURE row) and try to set `LOCAL_SINGLE_USER`. Upgrade test: add an IN_REVIEW design with a tag change |
| FND-020 | Minor (test gap on A-54, a Mode B release rule) | `tests/db/test_ph05_stage_r1_fix1.py` `test_k2_…`; `ui/e2e/ph05.spec.ts` | "Every Mode B release is blocked while such content exists" is pinned for one kind (`DESIGN_OBJECT`) in a design that has a tagged requirement. Planted: one kind left out of the query (N07), and lines only when the design has a tag (N08) — both survive. The browser test's Mode B design has no structure, so the page never showed a per-kind line from the real server (vitest covers the blocker list in general) | section 5.3; probe U-A54 shows the built code reports 13 kinds | `test_k2`: compare the reported kinds with the design's registry kinds (CONTENT, not tracked), and add a Mode B design with a structure and no tag and no requirement |
| FND-021 | Minor (test gaps on the new response fields and marks) | `tests/db/test_ph05_stage_r1_fix1.py`; `ui/src/wt3.ph05.test.tsx` | Three plants survive: (N33) `needed_for_release` false for the sign-off of an **untagged requirement** although the release check needs it; (N30) the service-side "approver is an author now" check of `create_approval` removed — the database refuses with the same code, the test cannot tell them apart (the kind of gap FND-017 closed for the review half); (UG) the board and Reviews page marking "Not independent now" on a round that never was independent | section 5.3; probe Q4 state b shows the built code gives `needed True` for the untagged requirement | One case each: `needed_for_release` on an untagged requirement; `details` asserted on the approval refusal of `test_k1_…`; a vitest case with `independent: false, independent_now: false` and no mark |
| FND-022 | Minor (records) | as listed | (a) `tasks/PH-05-TESTGAP/` has no review file (left from FND-013 a). (b) Stale status words after the owner's answers of 2026-12-18 — each says PROPOSED where the owner has approved, none says APPROVED without an answer: register `OI-222` ("set-up shape N-01 PROPOSED"), `OI-220` ("shape choices N-02 … N-04 PROPOSED"; N-03, N-04 are approved), `RC-208` ("field name and wording PROPOSED (N-16)"; N-16 is approved); `.github/workflows/ci.yml:132` and `tools/ci/e2e-second-person.compose.yml:1` ("N-01 PROPOSED"); ADR-095 status line ("builder choices N-01...N-06 PROPOSED"; its §4 note says N-01 … N-05 are approved). (c) N-09 (correct the `source_ref` in the next package version) is in no register row. (d) The head comment of migration 0031 says a child draft copies the ASIL writer's rows "as INHERITED like every other author row"; `trace.copy_rows` keeps an ASIL-only writer as `ASIL_CHANGED` (N-04). (e) The owner's answers of 2026-12-18 after A-52 (N-01, N-03, N-04, N-09, N-15, N-16, N-17; review answers PR-001, PR-002, PR-006 … PR-008, PR-010) are recorded in `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md` only; `OWNER-ANSWERS-R1.md` ends at A-59. (f) `tasks/PH-05-STAGE-R1-FIX1/STATUS.md` still says the pull request is open | `grep` of the named files at `1694618` | One records task: update the words; a register row (or a line in OI-219) for (c); a dated note in ADR-092 for (d) (the migration file itself is merged and stays); rows A-60 … or a pointer line in `OWNER-ANSWERS-R1.md` for (e) |
| FND-023 | Minor (status words at stage exit) | `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md` N-02, N-05, N-06, N-07, N-08, N-10, N-11, N-12, N-13, N-14; `tasks/WP-05-001-CORE-FIX1/DECISIONS.md` N-06; `tasks/WP-05-003-UI/DECISIONS.md` N-05 | Ten author decisions of the fix round, built and merged, are still PROPOSED at stage exit (the same class as R1 FND-013 c); two older rows wait for the same card. Two of them touch the contract text or a response field (N-05 `asil_basis` wording, N-13 `independent_now` on every round). The reviewer found each consistent with the owner's answers; none contradicts one | the files as cited | Owner question Q-2 |
| FND-024 | Minor (observation, test stability) | `ui/src` vitest suite | One of five full vitest runs here ended `1 failed | 215 passed (216)`; it was the run made while the Python suite used both cores. The failing test's name was not captured; four runs under the same load and all plant controls passed. Probably a time limit under load; not shown to be a defect | run 8 | If CI ever shows it: note the test name and raise its time limit; nothing to do now |

## 7. DRs and register rows against the code

| Record | Check | Result |
|---|---|---|
| ADR-089 … ADR-095 status words | ADR file against `register_data.ADR` | Agree (all APPROVED with an owner answer named). ADR-091: A-13 confirmation added. ADR-095 status line stale on N-01 … N-05 (FND-022 b) |
| ADR-092 notes of 2026-12-18 (A-53, A-56, `independent_now`, `counts_now`, `needed_for_release`) | against 0031, `review.py`, `vmodel.py`, OpenAPI | As built; `openapi --check` up to date |
| A-53 word for word | 0031, service, probes U, U-A53, Q1, Q7 | Built for the writer of an ASIL change; record says "tag writer" (FND-018). Migration 0031 with the backfill skipping REJECTED: as N-12; upgrade with a rejected design passes (probe U) |
| A-54 word for word | `_untracked_content`, `_blockers`, release check | As answered: every Mode B design holding content of any of the 14 kinds is blocked (probe U-A54) |
| A-55 | `OI-219`, `standards.py` docstring | As answered |
| A-56 | 0031 trigger, grants | As answered: recorded once; no DELETE for the module role |
| A-52 | `ui/e2e/ph05.spec.ts`, `ci.yml`, compose override, `local.py::bootstrap` docstring, install guide | As answered; second person through real public paths (N-01 approved) |
| A-57, A-58, A-59 | both `DECISIONS.md` files; install guide A-58 sentence; `tasks/HANDOFF.md:69` | Applied |
| OI-219 … OI-223; RC-205 … RC-208 | status words against the owner answers on record | No row says APPROVED without an owner answer on record. Three rows understate (FND-022 b). OI-223 (child drafts made before 0031) is a known limit by owner answer; it concerns only databases that ran PH-05 test builds |
| Fix-round `DECISIONS.md`: N-01, N-03, N-04, N-09, N-15, N-16, N-17 APPROVED | against the three "Owner answers" tables in the same file | Each has its answer on record, dated 2026-12-18 |
| Register tables | duplicates, CSV rebuild | No duplicate; committed CSV equals a rebuild |
| Fix round's review items | `REVIEW_claude_PH-05-STAGE-R1-FIX1_r1…r3` findings tables (read after the reviewer's own runs) | PR-001 … PR-004, PR-006 … PR-008, PR-010 closed in the merged code (PR-010's test kills plant U8 here). PR-005 (container path only in CI) stays an observation; PR-011, PR-012 observations |

## 8. Items the reviewer could not verify

- The full suite to its end (three attempts, section 2) and the CI jobs, among them the container job `stack` with the
  compose override for the second person. The coordinator states CI was green on PR #101 on all jobs; cited only.
- The Windows / Docker Desktop install path of the guide; the checks here ran on Linux processes without containers.
- The owner's chat answers themselves; the records in `OWNER-ANSWERS-R1.md` and the fix round's `DECISIONS.md` were
  taken as given.
- Standard package content against the licensed ISO 26262 text or the published PAM (values stay `OWNER_STATED` where
  the owner stated them; nothing was added or changed in this stage's fix round).
- A real multi-user install: none can exist yet (A-58); every two-person run uses FIXTURE accounts.
- Which vitest case failed once under load (FND-024).
- OI-223 was not reproduced here (a known limit by owner answer).

## 9. Owner card (plain words; recommended answer first)

| # | Question | Options | Impact |
|---|---|---|---|
| Q-1 (FND-018) | Your answer A-53 is recorded as "the tag writer counts as an author". What was built: the person who **changes the ASIL** of a work product counts as an author. A person who only changes the tag's stage, process group or base practice (same ASIL) does not, and may still review and sign that item. Is that what you meant? | **(a) Yes, as built**: only an ASIL change makes the writer an author; say so in ADR-092 and row A-53. (b) No: every tag write makes the writer an author | (a) records only. Those other tag fields do not change which sign-offs a release needs. (b) a small forward migration 0032 and a service change, with tests; more people count as authors, so Mode B needs more distinct people per item |
| Q-2 (FND-023) | Approve as built the fix round's remaining author decisions: N-02 (basis `ASIL_CHANGED`), N-05 (`asil_basis` empty while UNKNOWN, contract wording), N-06 (audit event for `administrator`), N-07 (stale-approval clause kept), N-08 (UI N-05 closed), N-10 (message text), N-11 (one line per kind), N-12 (0031 corrected before merge), N-13 (`independent_now` on every round), N-14 (board takes the mark from the review list); and WP-05-001-CORE-FIX1 N-06? | **(a) Approve as built**; (b) name the ones to change | (a) records only; the reviewer found none against your answers. (b) a change task per row named |
| Q-3 | PH-05 has no Blocker or Major left. The seven Minors are missing tests and stale words in records; the code behaves as you decided. When are they done? | **(a) Merge `dev/PH-05` into `main` now; the Minors as one small follow-up task** (tests for FND-019 … FND-021, records FND-022). (b) Do that small task first, then merge | (a) PH-05 reaches `main` today; no Mode B release can pass yet in any case (verification plan P9 not built; A-54 blocks). (b) about one short session more before the merge; the same work |

## 10. What closes this round

The owner's answers Q-1 … Q-3. With Q-1 (a) and Q-2 (a) nothing in the product changes: one small task (ADR-094 name
`PH-05-STAGE-R2-FIX1`) adds the tests of FND-019 … FND-021 and corrects the records of FND-022, with a task review; no
third stage-review round is needed for that. With Q-1 (b) the same task also carries migration 0032, and its task review
should re-run probe Q1 and plants K1b, N01, N19. The full suite at the merge commit rests on CI (ADR-091). An AI review
never approves; the owner decides and merges.
