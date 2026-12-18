# PH-05-STAGE-R1-FIX1 — result, round 2 (fix round r1 after task review r1)

| Field | Value |
|---|---|
| Task | Fix round r1 of PH-05-STAGE-R1-FIX1 after `REVIEW_claude_PH-05-STAGE-R1-FIX1_r1.md` (REWORK_REQUIRED; PR-001 … PR-005) and the owner's answers of 2026-12-18 (`DECISIONS.md`, section "Owner answers, 2026-12-18") |
| Author | Claude (builder), cloud session, 2026-12-18 |
| Branch / commits | `task/PH-05-STAGE-R1-FIX1`: `d395171` review r1 and owner answers (records), `56422cf` the fix (code, tests, records), `a231de9` this report (records); N-15 (section 8): `f216abf` build, `9ab5743` tests for surviving plants, `9b8ab1d` redundant clause removed, then the section 8 records |
| Pull request | Not opened (the coordinator opens it after the independent review r2) |
| Status | Claims, not approval. N-12 … N-14 are new and PROPOSED; N-15 was answered by the owner (option a, 2026-12-18) and is built (section 8) |

## 1. Response to review r1 (each finding)

| Finding | Owner answer | What was done | Test |
|---|---|---|---|
| PR-001 (MAJOR) 0031 backfill aborts on a REJECTED design | Fix now and re-review | `migrations/sql/0031_ph05_stage_r1_fix1.sql`: the backfill joins `wp2.design_revision` and skips `state = 'REJECTED'`. Checked which states refuse RECORD inserts: only REJECTED (`platform.tr3_mutability`, baseline 0001 lines 390-395); DRAFT, IN_REVIEW, FROZEN and SUPERSEDED accept them, and REJECTED is final (`tr4_lifecycle`: no transition out; `create_draft`: a child copies FROZEN or SUPERSEDED only). 0031 is edited in place: it is on this branch only (N-12) | `test_p5_an_upgrade_from_0030_…` now also holds a REJECTED and a FROZEN design with tag changes: the upgrade completes (`0031`), the FROZEN design gets its `ASIL_CHANGED` row, the REJECTED one none. Before the fix: `psycopg.errors.RaiseException: REVISION_NOT_EDITABLE: revision is REJECTED` at `command.upgrade(cfg, "head")` |
| PR-002 (MINOR) review list / board say independent / APPROVED while the gate counts the round out | (a) keep the stored value; add an "independent now" field and a UI badge | `ReviewRoundOut.independent_now` (`models_ph05.py`, `routes/compliance.py`); `ReviewRound.independent_given(authors_now)` is the one rule for the field and for the gate's `SubjectState.independent_now`; `trace.authors_by_item` (one read per list). OpenAPI regenerated; register **RC-206**; ADR-092 dated note; N-13, N-14. UI: `notIndependentNow` + `NotIndependentNowBadge` (`shared.tsx`); "Not independent now" on the V-model board (the page now reads the review list) and in the Reviews page's work-product list; a round shows "Independent when recorded" + "Not independent now" and a policy note; the sign-off warning reads `independent_now` | DB/API: `test_pr002_a_reviewer_who_writes_the_asil_after_reviewing_…` (the reviewer's P3 sequence through the routes: review, two sign-offs by another person, raise and lower back; board `APPROVED` with `NO_INDEPENDENT_APPROVAL`, `NO_SAFETY_APPROVAL`; list and per-subject list `(True, False)`), `test_pr002_independent_now_is_never_true_…` (Mode A own review `(False, False)`; another person's round `(True, True)` until they change the content). vitest: 4 PR-002 cases + contract case. e2e: the Mode B test continues with the second person lowering and raising the ASIL; board and review page show "Not independent now", "Independent (I3)" gone |
| PR-002 (a) RESULT_r1 §6 claim | — | **Correction:** RESULT_r1 §3.2 P5 and §6 say "only rounds stored before 0031 can show the difference". That is wrong: after 0031 a reviewer who holds AUTHOR (and APPROVER to lower) can write the subject's ASIL or content after reviewing and change it back, so the round stays current; before this fix `GET /reviews` then said `independent: true` and the board `APPROVED` while the gate reported `NO_INDEPENDENT_APPROVAL` (review r1 probe P3; this report's probe P3). RESULT_r1 is kept as written | — |
| PR-002 (b) R10 killed only by the upgrade test | — | The route test above kills it too (plant D15 below) | — |
| PR-003 (MINOR) bootstrap creates a second account in an existing tenant; docstring and guide said otherwise | Correct the wording; no product change | `src/peep/identity/local.py::bootstrap` docstring: a different user id for an existing tenant creates a second account (no membership); possible but not supported in PH-05; used by the browser test on CI only (N-01). `docs/install/WINDOWS_DOCKER_DESKTOP.md`: the A-58 sentence now says PEEP offers no supported way to add a second person, so an install set up as the guide describes cannot use Mode B, and that a second server with another `PEEP_LOCAL_USER_ID` does create a second account — possible, not supported, test machine only. N-01 row says it is the path used | — (wording; behaviour unchanged, still exercised by the e2e set-up and by every DB test's `User`) |
| PR-004 (OBSERVATION) N-05 wording | — | N-05: "a design with a known Mode A profile stays ASSIGNED; a Mode A variant's design made before 0029 (profile UNKNOWN) reports null too" (dated correction in the row) | — |
| PR-005 (OBSERVATION) CI container path not run here | — | Unchanged: Docker Hub is still blocked here. The coordinator should check the PR's `stack` job | — |
| Owner: N-01, N-03, N-04, N-09 | APPROVED | Set **APPROVED (owner, 2026-12-18)** in their own rows of `DECISIONS.md` | — |

## 2. Tests written before the fix (fail first)

| Test | Before the fix (same working tree, code not yet changed) |
|---|---|
| `tests/db/test_ph05_stage_r1_fix1.py::test_p5_…` (REJECTED + FROZEN added) | FAILED: `psycopg.errors.RaiseException: REVISION_NOT_EDITABLE: revision is REJECTED` (`1 failed, 16 deselected`) |
| `::test_pr002_…` (2) | FAILED: `KeyError: 'independent_now'` (`2 failed, 17 deselected`) |
| `ui/src/wt3.ph05.test.tsx` PR-002 cases | `3 failed` (the fourth, "independent now → no mark", passed before as expected; it guards against a badge everywhere) |
| `ui/e2e/ph05.spec.ts` new steps | not run before (no field); killed by plants D6 (server) and D11 (page), section 3.3 |

The fix and its tests are in one commit (`56422cf`); the before-runs above are quoted in its message.

## 3. Pre-hand-over checks

### 3.1 Author self-check (`tasks/README.md` items 1–5)

1. **Every requirement against its source.** Each review finding PR-001 … PR-005 and each owner answer of 2026-12-18
   was read against the change (section 1). The coordinator's five items are all covered: PR-001 fix in 0031 with N-12,
   reproduction in the upgrade test failing first; PR-002 field, contract, UI badge on the Reviews page and the board,
   route test of the reviewer's probe, RESULT §6 corrected (section 1); PR-003 wording; PR-004 N-05; N-01, N-03, N-04,
   N-09 APPROVED.
2. **Claims checked against code and tests.** Every row of sections 1 and 3 was re-read against `git diff d395171..56422cf`
   and the quoted output. RESULT_r1 §6 was wrong (PR-002); corrected in section 1, not rewritten.
3. **Real public path.** DB/API tests through the HTTP API (one FastAPI app per user, as the PH-05 tests); the upgrade
   test through `alembic upgrade` on a database at 0030 holding FIXTURE rows as 0030 stored them; probe P5 through the
   routes of the old code, then the new code's start step (`--prepare`); the UI through vitest page tests and the e2e
   against two real API processes.
4. **Owner decisions word for word.** PR-002 (a): the stored `independent` is unchanged (its description and value), one
   new response field, a UI badge on the Reviews page and the V-model board; the board body is not changed (N-14).
   PR-003: wording only, `bootstrap` behaviour unchanged. PR-001: fix and re-review.
5. **Sweep of each defect class.**
   - "A migration backfill writes RECORD rows into a final design" (PR-001): `grep -n "INSERT INTO" migrations/sql/0027*
     0028* 0029* 0030*` — the only other insert into a revision-scoped RECORD table is inside the 0029 trigger function
     (`tr_change_author`), which runs on a live write that is itself refused in a REJECTED design. No other backfill.
   - "The screen shows a stored judgement while the gate decides on a live one" (PR-002): the gate's `approved_by` also
     drops an **approval** whose approver is now an author (`a.approver_id not in self.authors`). Probe (temporary DB
     test through the routes, not committed): reviewer R, signer S with AUTHOR, APPROVER, SAFETY_MANAGER; S signs both
     roles, then lowers and raises the ASIL: board `APPROVED`, round `(independent, independent_now) = (True, True)`,
     approvals `[('APPROVER', 'APPROVED', False), ('SAFETY_MANAGER', 'APPROVED', False)]` (stale false), gate
     `NO_INDEPENDENT_APPROVAL: … no current APPROVED sign-off by an APPROVER who is not an author on review round 1`,
     `NO_SAFETY_APPROVAL: …`. So the screen still disagrees with the gate for an **approver** who later becomes an
     author; only the blocker list says why. Not built: it needs a second contract field (on `ApprovalOut`), beyond the
     owner's answer — **N-15, owner question** (section 7).
   - "Wording that says a path is refused while the code allows it" (PR-003): `grep -rn "refused" src/peep/identity/local.py`
     — the remaining sentence (user id bound to another account is refused) matches the code (`FORBIDDEN`).

### 3.2 Probes (real output)

Local stack: PostgreSQL 16 (port 55432), two API processes (`python -m peep.api --prepare`, second FIXTURE identity
`0e2e…0002`), set up with the CI step's install commands (`/tmp/e2e/reset.sh`); scripts `/tmp/e2e/probe_r2_p5_before.py`,
`/tmp/e2e/probe_r2.py` (outside the repository).

| Probe | What | Real output | Defect? |
|---|---|---|---|
| P5 old data and upgrade | Old code (`c73f0bc`, database at 0030), **through the routes**: Mode B design, A tags ASIL_D, B lowers to ASIL_B, `:submit`, `:reject`; a second design left DRAFT. Then (i) the round-1 0031 (`a2b2623`) upgrade on a copy of that database, (ii) this fix's code started on the database itself | before: `submit: [200, … "IN_REVIEW"]`, `reject: [200, … "REJECTED"]`, `0030`, tag changes `DRAFT\|ASIL_D\|9f89…`, `DRAFT\|ASIL_B\|0e2e…`, `REJECTED\|ASIL_D\|9f89…`, `REJECTED\|ASIL_B\|0e2e…`; (i) `psycopg.errors.RaiseException: REVISION_NOT_EDITABLE: revision is REJECTED`; (ii) health `{"status":"ok","database":true,…}`, `0031`, author rows `DRAFT\|ASIL_CHANGED\|0e2e…`, `DRAFT\|ASIL_CHANGED\|9f89…`, `DRAFT\|CREATED\|9f89…`, `REJECTED\|CREATED\|9f89…`; board of the REJECTED design `[200, [["ASIL_B", "NOT_REVIEWED"]]]`; the ASIL lowerer reviews the DRAFT design `[403, … "REVIEW_INDEPENDENCE_VIOLATION" …]` | (i) the review's defect reproduced through the routes; (ii) fixed |
| P3 change after the fact | Variation of the reviewer's probe: the reviewer (AUTHOR, REVIEWER, APPROVER, SAFETY_MANAGER) reviews and signs both roles, then changes the requirement's **content** and changes it back | before `[[[1, true, true]], [["APPROVED"], []]]`; after the change `[[[1, true, false]], [["STALE"], ["REVIEW_STALE: …"]]]`; after changing back `[[[1, true, false]], [["APPROVED"], ["NO_INDEPENDENT_APPROVAL: V-REQ REQ-P3-001: the reviewer of round 1 is now among the authors (A-53)", "NO_SAFETY_APPROVAL: …"]]]`; the reviewer's own round 2: `403` | No (list and gate agree; board shows the mark, e2e) |
| P1 UNKNOWN | Mode A design, system root (a kind without change producer, no recorded author) reviewed by another person | `[201, [], false, false]` — no author recorded: neither independent nor independent now (not defaulted to true) | No |
| P2 / P6 invalid, boundaries | `GET /reviews?subject_id=x`; unknown revision; a subject without rounds | `422`; `"REVISION_NOT_FOUND"`; `[]` | No |
| P7 hand re-derivation | `independent_now` of every round in the database against an independent SQL derivation (author_ids not empty, reviewer not in them, reviewer not in `wp2.work_product_author` of the subject now), on the stack after the full e2e run and the probes | `rounds compared: 5`, `API equals SQL: true`, `rounds not independent now: 4` (one independent now) | No |
| P8 cross-feature seam | The board, the Reviews page and the release-blocker list together in the browser (e2e Mode B test, end); approvals of an approver who later became an author (section 3.1 item 5) | e2e `3 passed`; approval case: screen and gate disagree | N-15 (owner) |
| P4 freeze and replay | Not applicable: the change writes no lockfile or hashed content; the e2e SEooC test's WORKING freeze and the design spec's freeze / replay pass (section 4) | `8 passed` | No |

### 3.3 Planted defects (each alone in `git archive HEAD | tar -x -C /tmp/plant-<id>`, HEAD = `56422cf`)

Python plants ran `python -m pytest -q -x -n 4` with `PYTHONPATH=/tmp/plant-<id>/src` over this task's two files,
`test_wp05_001_wt1_core.py`, `test_wp05_001_core_fix1.py`, `test_ph05_api.py` (driver `/tmp/plantdrv/plant.py`). UI plants
ran `npx vitest run src/wt3.ph05.test.tsx`. E2E plants: the copy's page built and served, both API processes started from
the copy on a fresh database (`PEEP_SRC`), then `npx playwright test e2e/ph05.spec.ts`.

| # | Item | Planted defect (one line) | Result | First failing test |
|---|---|---|---|---|
| D1 | PR-001 | 0031 backfill `WHERE d.state <> 'SUPERSEDED'` (wrong state skipped) | KILLED | `test_p5_an_upgrade_from_0030_…` |
| D2 | PR-001 | 0031 backfill `WHERE true` (no skip) | KILLED | `test_p5_…` |
| D3 | PR-001 | 0031 backfill `NOT IN ('REJECTED','FROZEN')` (skips too much) | KILLED | `test_p5_…` |
| D4 | PR-002 | `independent_given`: `return self.independent` | KILLED | `test_p5_…`, `test_pr002_a_reviewer_…` |
| D5 | PR-002 | `_round`: `independent_now=rv.independent` (list wrong, gate right) | KILLED | `test_pr002_a_reviewer_…` |
| D6 | PR-002 | route: `independent_now=r.independent` | KILLED | `test_pr002_a_reviewer_…` |
| D6e | PR-002 | D6 on a running server, e2e | KILLED | Mode B e2e: `Expected substring: "Not independent now"`, received `"REQ-E2E-B1 REQUIREMENT_REVISIONASIL DApprovedround 1Review and sign-off"` |
| D7 | PR-002 | `_rounds`: authors looked up by round id instead of subject | KILLED | `test_pr002_a_reviewer_…` |
| D8 | PR-002 | `authors_by_item` leaves out `ASIL_CHANGED` rows | KILLED | `test_pr002_a_reviewer_…` |
| D15 | PR-002 (review R10) | `SubjectState.independent_now`: `rv.independent` only | KILLED | `test_p5_…`, `test_pr002_a_reviewer_…` |
| D9 | PR-002 UI | `notIndependentNow`: `r.independent && r.independent_now` | KILLED | vitest `Tests 4 failed` (PR-002 Reviews cases) |
| D10 | PR-002 UI | `notIndependentNow`: earliest round taken as latest | KILLED | vitest `Tests 2 failed` (PR-002 board cases) |
| D11 | PR-002 UI | `StageBoard`: badge `false &&` | KILLED | vitest "the board marks an Approved work product …" |
| D11e | PR-002 UI | D11 in the built page, e2e | KILLED | Mode B e2e: `Expected substring: "Not independent now"` (same received text) |
| D12 | PR-002 UI | sign-off warning back to `!latest.independent` | KILLED | vitest "a round whose reviewer has since become an author …" |
| D13 | PR-002 UI | Reviews list badge `false &&` | KILLED | vitest same case |
| D14 | PR-002 UI | `Round`: `r.independent` instead of `r.independent_now` | KILLED | vitest same case |

17 plants (15 single-line plants, two of them also run through the e2e), all KILLED; none survived.

## 4. Test runs on the final code (`56422cf`)

| Run | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| PH-05 DB/API files (this task's two, `test_ph05_api`, `test_ph05_contract`, `test_wp05_001_core_fix1`, `test_wp05_001_wt1_core`, `test_wp05_002_standards_api`, `tests/api/test_ph05_a1_contract`, `test_wp05_001_core_fix1_cli`, `test_api_contract`) + `tests/contracts` + `tests/golden`, `-n 6 -m "not serial"` | `1530 passed, 9 skipped, 6 warnings in 140.92s` (the 9 skips: shallow clone, as in r1); `-m serial` over the PH-05 DB files: none selected |
| Other readers of reviews: `tests/db/test_hardening.py tests/db/test_s1_rework.py` | `105 passed in 23.81s` |
| Migration chain | ScriptDirectory `heads ['0031']`; `test_the_migration_chain_has_exactly_one_head` passed (in `tests/contracts`) |
| Register | `python3 registers/build_registers.py`: `recon 120 adr 94 decisions 33 issues 124`; duplicate check over every row table of `register_data.py`: `rows 510 duplicates {}` (RC-206 once) |
| `ui`: `tsc --noEmit`, `eslint .`, `vitest run`, build | tsc exit 0; eslint exit 0, no output; `Test Files 8 passed (8)`, `Tests 199 passed (199)`; `✓ built` |
| e2e, all specs, fresh local stack (two API processes), Chrome channel | `8 passed (1.1m)` (design 4, ph05 3, workspace 1) |
| Full suite | Not run here (ADR-091: CI on the pull request) |

## 5. What could not run here

- Docker Hub is still blocked: the CI `stack` job (compose override, `app2`) runs only in CI (review r1 PR-005).
- The full suite (CI).

## 6. Notes for the reviewer

- 0031 was changed after round 1. A database that ran the round-1 0031 either upgraded (so it held no tag change in a
  REJECTED design, and the changed backfill would have written the same rows) or stopped before 0031 was recorded (and
  now upgrades). The file has no checksum in a lock.
- The V-model page now reads `GET /revisions/{id}/reviews` too (N-14); its error, if any, is shown above the board.
- `independent_now` is given for every round; only the latest round's value matters for the gate (N-13).

## 7. Decisions for the owner (plain words; `DECISIONS.md`)

- **N-15 (asked; answered (a) by the owner on 2026-12-18 and built, section 8).** As asked: The fix makes the screen agree with the release check when the **reviewer** later
  becomes an author. The same can happen to the person who **signed** (approver or safety manager): if they later change
  the item or its ASIL and change it back, the release check no longer counts their sign-off, but the sign-off list still
  says "Approved" and the board "Approved" with no mark; only the release-blocker list says why. Options: (a) add one
  more field to the sign-off answer ("counts now") and the same kind of mark on the sign-off list and the board — a
  second small contract change (recommended: the screen then agrees with the release check in both cases); (b) leave it
  and rely on the release-blocker text; (c) one combined "counts for release now" mark per work product on the board
  only (a board contract change instead). Impact: (a) about the size of this fix (one field, a badge, tests); (b) none;
  (c) a field on the board body, sign-off list unchanged.
- N-12 (0031 edited in place, REJECTED skipped), N-13 (`independent_now` on every round), N-14 (the board takes the mark
  from the review list) are build choices, PROPOSED, each with options in `DECISIONS.md`.

## 8. N-15 — "counts now" for a sign-off (owner answer (a), 2026-12-18)

### 8.1 What was built

| Part | Built in | Test |
|---|---|---|
| Server: `ApprovalOut.counts_now`, the gate's own rule for one sign-off | `SubjectState.counts(approval)` in `src/peep/workflow/review.py` (newest record of its role on the latest round, `APPROVED`, not stale, the round independent now, the approver not among the round's authors nor the subject's authors now); `approved_by` now calls it, so gate and field share one function; `_counted` sets the field on the sign-off list and the create response; `decision` and `stale` unchanged. `models_ph05.py` field text; OpenAPI regenerated (`openapi: up to date`); register **RC-207**; ADR-092 dated note after the N-13 note; N-15 APPROVED in `DECISIONS.md` | `test_n15_a_signer_who_writes_the_asil_after_signing_no_longer_counts_now` (signer with AUTHOR, APPROVER, SAFETY_MANAGER signs both roles, lowers the ASIL and sets it back: both `counts_now` false, `stale` false, round `(True, True)`, board `APPROVED`, gate `NO_INDEPENDENT_APPROVAL`, `NO_SAFETY_APPROVAL`); `test_n15_a_safety_manager_who_changes_the_content_and_back_alone_stops_counting` (only that sign-off stops counting, the APPROVER's still counts, gate `NO_SAFETY_APPROVAL` only; a REJECTED record and a superseded APPROVED record never count) |
| UI | `signOffNotCountingNow` + `SignOffNotCountingBadge` ("Sign-off does not count now", `shared.tsx`): on the sign-off list (rows `APPROVED`, not stale, `counts_now` false; Mode B and UNKNOWN only), on the Reviews page's work-product list, and on the V-model board (the page now also reads `GET …/approvals`; from the existing lists, as N-14 — no board contract change). The board marks an item when the newest record of a role on the latest round is `APPROVED`, not stale and does not count; a stale or REJECTED record is left to the review state | vitest: 5 N-15 cases (Mode B lists, Mode A none, board mark, no mark with a superseded record and an earlier-round sign-off listed newest first, no mark for REJECTED) + contract case (`ApprovalOut` requires `counts_now`); e2e Mode B test: after the ASIL write the board item and the work-product row show "Sign-off does not count now", and both sign-off rows do |

Before the change: `test_n15_*` `2 failed` (`KeyError: 'counts_now'`); vitest `3 failed`.

### 8.2 Probe (the r2 sweep probe, now as a test)

The temporary probe of section 3.1 item 5 is now `test_n15_a_signer_…`; the same sequence through the routes gives
board `APPROVED`, gate `NO_INDEPENDENT_APPROVAL` + `NO_SAFETY_APPROVAL`, sign-offs `counts_now` false, and in the
browser the "Sign-off does not count now" mark (e2e, both stacks).

### 8.3 Planted defects (each alone in a fresh `git archive HEAD` copy; same driver and test sets as section 3.3)

| # | Planted defect (one line) | Result | First failing test |
|---|---|---|---|
| S1 | `counts`: without `newest.id == a.id` (a superseded record counts) | SURVIVED on `f216abf`; KILLED on `9ab5743` / `9b8ab1d` | `test_n15_a_safety_manager_…` (newer APPROVER record added) |
| S2 | `counts`: without `a.review_id == rv.id` | SURVIVED on `f216abf`: **equivalent** — `newest_by_role` holds only records resting on the latest round, so `newest.id == a.id` implies it. The clause was removed (`9b8ab1d`), so there is no untestable line left | — |
| S3 | `counts`: without `self.independent_now` | KILLED | `test_p5_…`, `test_pr002_a_reviewer_…` |
| S4 | `counts`: without `a.approver_id not in self.authors` | KILLED | `test_n15_a_signer_…`, `test_m03_…` |
| S5 | `_counted`: `counts_now=True` | KILLED | `test_n15_a_signer_…` |
| S5e | S5 on a running server, e2e | KILLED | Mode B e2e: `Expected substring: "Sign-off does not count now"`, received `"REQ-E2E-B1 REQUIREMENT_REVISIONASIL DApprovedNot independent nowround 1Review and sign-off"` |
| S6 | `counts`: without `not a.stale` | KILLED | `test_m02_a_stale_approval_never_counts` |
| S7 | `counts`: without `a.decision == "APPROVED"` | KILLED | `test_wp05_001_wt1_core.py::test_tc_plt_533_…` |
| U1 | board helper: `a.counts_now` for `!a.counts_now` | KILLED | vitest "no board mark when the newest sign-off …" |
| U2 | board helper: any round, not only the latest | SURVIVED; KILLED after `9ab5743` | vitest "no board mark …" (earlier-round SAFETY_MANAGER sign-off) |
| U3 | board helper: newest per subject, not per role | KILLED | vitest "Mode B, a sign-off the gate no longer counts …" |
| U4 | sign-off list: mark in Mode A instead of Mode B | KILLED | vitest Mode B and Mode A cases |
| U5 | board: badge `false &&` | KILLED | vitest "the board marks an Approved work product …" |
| U5e | U5 in the built page, e2e | KILLED | Mode B e2e, same expected / received as S5e |
| U6 | Reviews work-product list: badge `false &&` | KILLED | vitest "Mode B, a sign-off …" |
| U7 | board helper: records not ordered by time | SURVIVED; KILLED after `9ab5743` | vitest "no board mark …" (list given newest first) |
| U8 | board helper: REJECTED records marked too | SURVIVED; KILLED after `9ab5743` | vitest "a REJECTED sign-off gets no … mark" |

17 plants: 16 KILLED at the end (4 after new tests), 1 equivalent (S2), whose line was then removed.

### 8.4 Test runs on the final code (`9b8ab1d`)

| Run | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| PH-05 DB/API files, `tests/contracts`, `tests/golden`, `test_hardening`, `test_s1_rework`, `-n 6 -m "not serial"` | `1637 passed, 9 skipped, 6 warnings in 168.53s` |
| Migration chain | `heads ['0031']` |
| Register | `recon 121 adr 94 decisions 33 issues 124`; `rows 511 duplicates {}` (RC-207 once) |
| `ui`: tsc, eslint, vitest, build | tsc exit 0; eslint exit 0; `Test Files 8 passed (8)`, `Tests 205 passed (205)`; `✓ built` |
| e2e, all specs, fresh local stack (two API processes) | `8 passed (1.2m)` |
| Full suite / CI `stack` job | Not run here (ADR-091; Docker Hub blocked) |
