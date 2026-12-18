# PH-05-STAGE-R1-FIX1 — result, round 1

| Field | Value |
|---|---|
| Task | Fix round of the PH-05 stage review R1 (`tasks/PH-05/STAGE-REVIEW-R1.md` FND-001 … FND-017; owner answers A-52 … A-59) |
| Author | Claude (builder), cloud session, 2026-12-18 |
| Branch / commits | `task/PH-05-STAGE-R1-FIX1` from `dev/PH-05` `c73f0bc`: `bd1f2fb` shared tests (before the fix), `2514c81` build and records, `306d5c1` tests for three surviving planted defects, then this report (records only) |
| Pull request | Not opened (coordinator opens it after the independent review) |
| Status | Claims, not approval. N-01 … N-11 are PROPOSED; **N-01 and N-09 need the owner** (section 7) |

## 1. What was built (requirement checklist, brief §"Scope")

| Item | Finding / answer | Built in | Test |
|---|---|---|---|
| 1 | FND-001, A-52 "Build it" | `ui/e2e/ph05.spec.ts` (3 tests: Mode A board, suspect badges, author's own review, refused APPROVED, SELF_APPROVED; Mode B mode selector with `MODE_B_NEEDS_TWO_MEMBERS`, Members page, independence refusals of review and sign-off, second person's review and both sign-offs, gate clear; SEooC child with flagged assumptions). CI set-up: `.github/workflows/ci.yml` stack job step, `tools/ci/e2e-second-person.compose.yml` (N-01). WP-05-003-UI N-05 proposed closed (N-08) | the spec itself; `tests/api/test_ph05_stage_r1_fix1_contract.py::test_the_second_person_…` (loopback-only publication, order of the CI steps) |
| 2 | FND-002, A-53 | `migrations/sql/0031_ph05_stage_r1_fix1.sql` part 1 (author row basis `ASIL_CHANGED` per tag-change record, backfill; review check replaced, N-04); `review.py` (`SubjectState.independent_now`, N-03; `create_review` asks for an author of the content, N-04); `trace.py` (`content_author_known`; child copy keeps `ASIL_CHANGED`); `vmodel.py` (`NO_INDEPENDENT_APPROVAL` names the reason); "one person may hold several roles" unchanged | `test_k1_…` (3), `test_n04_…` (2), `test_p5_…`; `_535` updated to A-53 (the approver who lowered the ASIL is now refused; a second approver signs) |
| 3 | FND-003, A-54 | `vmodel.py` `_untracked_content` and one `CHANGE_TRACKING_MISSING` line per CONTENT kind without producer (N-11) | `test_k2_…`; `_536` updated (one more line) |
| 4 | FND-004, A-55 | Not built (next phase): register row **OI-219**; `src/peep/knowledge/standards.py` docstring corrected ("WT-1 calls it at freeze" removed; says the pin is not built) | — (records) |
| 5 | FND-007, A-56 | 0031 part 2: `platform.tr_auth_mode_once` (BEFORE UPDATE OF `auth_mode`, `RECORD_IMMUTABLE`) | `test_k3_…` |
| 6 | FND-005 | `ui/src/api.ts` (`flagged_for_review`), `ui/src/pages/VModel.tsx` (card shown on any design that holds assumptions), `Assumptions.tsx` (flag badge, no Edit and no Add for flagged / non-SEooC, Delete kept) | `ui/src/wt3.ph05.test.tsx` two K5 cases; e2e SEooC test |
| 7 | FND-006 | FIX1 N-06 reason corrected (struck through, dated); ADR-095 §4 note | `test_fnd_006_…` (0028 database with a Mode B variant, upgraded; the service's A-26 message) |
| 8 | FND-008 | `rbac.install_roles`: own message "the account has no recorded tenant and is not a member yet …; run `python -m peep.identity.install administrator` first" (N-10); one guide sentence | `test_m21_and_fnd_008_…` |
| 9 | FND-009 | ADR-092: two dated notes (lines kept as written), plus a note on 0031 | — (records) |
| 10 | FND-010 | Not changed (published, hash-pinned bytes): N-09 with options, owner to choose | — |
| 11 | FND-011 | `vmodel.asil_basis(asil, level, profile)`: None while profile and level are UNKNOWN; Mode A stays ASSIGNED; field text amended in `models_ph05.py`, `contracts/openapi/peep-api.v1.json` regenerated (description only); RC-205; N-05 | `test_k4_…` (API) and `tests/api/test_ph05_stage_r1_fix1_contract.py` (function, contract text) |
| 12 | FND-012 | `rbac.install_administrator` writes its SET_MEMBERSHIP_ROLES audit event (N-06); FIX1 test now expects two events | `test_fnd_012_…`; `test_wp05_001_core_fix1.py` updated |
| 13 | FND-013 | ADR-091 status note and register row (A-13); install guide §3b (standards step) and the A-58 sentence; A-52 in `OWNER-ANSWERS-R1.md`; A-57 statuses in both `DECISIONS.md` files. Not done (not in the brief's list): FND-013 (a), carrying the FIX1 / TESTGAP review files | — (records) |
| 14 | FND-014 … FND-017 | Tests for M02 (N-07), M03, M14, M18, M21, M23 | `test_m02_…`, `test_m03_…`, `test_m14_…`, `test_m18_…`, `test_m21_and_fnd_008_…`, `test_m23_…` |

Migration `0031` revises `0030`; one head (`tests/contracts/test_migration_heads.py` updated). Register rows used:
OI-219 … OI-222, RC-205 (inside the brief's ranges). No new ADR.

## 2. Shared tests before the fix (brief "Known bug types")

| # | Shared test | Before the fix (commit `bd1f2fb`, migration 0031 not present) |
|---|---|---|
| K1 | `tests/db/test_ph05_stage_r1_fix1.py::test_k1_the_writer_…`, `::test_k1_the_database_counts_…` | FAILED (both); `::test_k1_one_person_may_still_…` passed (as built, A-53 second half) |
| K2 | `::test_k2_a_mode_b_release_is_blocked_…` | FAILED |
| K3 | `::test_k3_the_sign_in_mode_…` | FAILED |
| K4 | `::test_k4_asil_basis_…` (API) and `tests/api/test_ph05_stage_r1_fix1_contract.py` (6 cases) | FAILED |
| K5 | `ui/src/wt3.ph05.test.tsx` two K5 cases; `ui/e2e/ph05.spec.ts` SEooC test | vitest `2 failed \| 48 passed`; e2e on a local stack of the old code: `1 failed, 2 passed` — the SEooC test failed at `getByRole('group', { name: 'Assumptions of use' })` "element(s) not found" |
| K6 | the six M-tests | passed on the correct code (they are tests for planted defects); each killed its plant (section 5) |

Quoted run before the fix: `13 failed, 8 passed, 2 warnings in 12.30s` (`pytest -n 2 tests/db/test_ph05_stage_r1_fix1.py
tests/api/test_ph05_stage_r1_fix1_contract.py`).

## 3. Pre-hand-over checks

### 3.1 Author self-check (`tasks/README.md` items 1–5)

1. **Every requirement against its source.** Each brief item was read against its finding row in `STAGE-REVIEW-R1.md`
   and the owner answer (A-52 … A-59); section 1 maps each to code and test. Nothing is listed as a gap except what the
   owner put in the next phase (A-55, item 4) and FND-010 (owner choice, N-09).
2. **Claims checked against code and tests.** Every row of section 1 and every probe of 3.2 was re-read against the
   diff `c73f0bc..HEAD` and the test output quoted here. One slip found: the message of commit `306d5c1` says
   "25 passed"; the run printed `24 passed, 2 warnings in 12.61s`. History is not rewritten; this line corrects it.
3. **Real public path.** The tests go through the HTTP API (FastAPI app per user, as the PH-05 tests before them), the
   install command (`install.main`), and the database as the module roles. Exceptions, each stated in its test: M02
   asks the gate's port function (`vmodel._read`), because no route can show the clause alone (N-07); the upgrade test
   asks MOD-14's gate port `vmodel.release_blockers` on a database built at 0030. The browser test runs against the
   built server.
4. **Owner decisions word for word.** A-53 (tag writer counts as author; one person may still hold several roles —
   test `test_k1_one_person_…`), A-54 (every Mode B release blocked while such content exists), A-55 (record now,
   docstring now), A-56 (trigger in 0031 plus test), A-57 (statuses set; FIX1 N-06 reason corrected, status left
   PROPOSED as A-57 did not approve N-06), A-58 (one sentence in the install guide), A-59 (all Minors), A-52 (built).
5. **Sweep of each defect class.**
   - "A writer changes what a review judged without being an author" (FND-002): the review judges content
     (fingerprint) and ASIL; content writes record CHANGED, ASIL writes now record ASIL_CHANGED; tag `v_stage`,
     `process_group`, `base_practice` changes are not judged by a round (not in the fingerprint, not in `subject_asil`).
     No other case found.
   - "UNKNOWN defaulted" (FND-011): `grep -rn ASSIGNED src ui/src` — only `asil_basis`; no other value is derived from
     the revision's level for display.
   - "A service check hidden behind the database check" (FND-017 M21; found again as K1b and P02 in section 5): the new
     tests assert the service's own message or `details` for every refusal that both layers give (K1, N-04, M21 /
     FND-008).
   - "Records stale after a later migration" (FND-009): `grep -rn "basis = INSTALL\|NULL only" docs/adr` — only
     ADR-092 line 234, now with a dated note.

### 3.2 Probes (real output; local stack, see section 6)

| Probe | What | Real output | Defect? |
|---|---|---|---|
| P1 UNKNOWN | Mode B SEooC variant, design made pre-0029 (superuser, FIXTURE), tag ASIL_B through the API | `tag on an UNKNOWN revision of a SEooC variant: [200, "ASIL_B", null]`; `board: [null, null, [["ASIL_B", null]], ["PROFILE_UNKNOWN", "NOT_REVIEWED"]]` | No |
| P2 invalid | tag `ASIL_E`; `auth_mode` LOCAL_SINGLE_USER → OIDC as `peep_identity` and as superuser; `roles --roles AUTHOR,author` | `422`; `ERROR:  RECORD_IMMUTABLE: user account 9f89…: auth_mode LOCAL_SINGLE_USER is recorded once (A-56)` (both roles); `[1, "refused: REQ_SCHEMA_INVALID: roles are distinct values of …"]` | No |
| P3 change after the fact | Mode B ASIL_D design, requirement ASIL_B reviewed and signed (APPROVER, SAFETY_MANAGER) by the second person; then a structure is added; then the second person raises the ASIL to ASIL_C | `after review and both sign-offs …: []`; after the structure four lines `CHANGE_TRACKING_MISSING: DESIGN_OBJECT (13 in this design) …`, `NET_INSTANCE (19 …)`, `PORT_INSTANCE (16 …)`, `STAGE_CONFIGURATION (3 …)`; after the raise `… "REVIEW_STALE"`; `the raiser reviews round 2: 403`; `the author reviews round 2: 403`; authors `…\|ASIL_CHANGED`, `0e2e…02\|ASIL_CHANGED`, `…\|CREATED` | No |
| P4 freeze and replay | Mode B design whose requirement's ASIL was lowered by the second person, with structure and parameters; WORKING freeze, verify, replay; child draft | `WORKING freeze: [200, true]`; `lockfile:verify … "mismatches": []`; `replay: [201, "NOTHING_TO_REPLAY"]`; `child draft: the parent's ASIL writer reviews the copy: [403, "REVIEW_INDEPENDENCE_VIOLATION"]`; child board seven `CHANGE_TRACKING_MISSING` kinds and `NOT_REVIEWED` | No (tamper not re-run: the change touches no lockfile or hash content) |
| P5 old data | Stack of the old code (`c73f0bc` + brief, database at 0030), the S1 path of the stage review: the ASIL lowerer reviews and approves; then the task's code started on the same database (upgrade to 0031) | old: `[201, true, ["9f89…"]]`, `[201, "APPROVED"]`, `d1 release blockers: []`; new: `0031`, `ASIL_CHANGED\|4`, `CREATED\|2`, `d1 release blockers: ["NO_INDEPENDENT_APPROVAL: V-REQ REQ-P5-001: the reviewer of round 1 is now among the authors (A-53)"]`, `the ASIL lowerer reviews d2: [403, … "REVIEW_INDEPENDENCE_VIOLATION" …]` | No; limit: the stored round still says `"independent": true` in `GET /reviews` (and its page badge), only the gate counts it out (N-03) |
| P6 boundaries | `administrator` a second time; `roles` with two accounts | `[1, "refused: ROLE_CHANGE_REFUSED: … only while the tenant has no APPROVER or ADMINISTRATOR"]`; `[1, "refused: ROLE_CHANGE_REFUSED: … exactly one user account …; the tenant has 2"]` | No |
| P7 hand re-derivation | Per-kind counts of the gate against an independent SQL count of CONTENT registry entities minus the two tracked kinds | `gate: {"DESIGN_OBJECT": 13, "NET_INSTANCE": 19, "PORT_INSTANCE": 16, "STAGE_CONFIGURATION": 3}`; `independent SQL: {… same …}`; `equal: true` (the same counts as probe S3 of the stage review) | No |
| P8 seam | Release check after submit (gate under P1); child-draft author copy (P4); the stack's other e2e specs with the new set-up | `release-check P1 MODE_B_GATE lines: ["CHANGE_TRACKING_MISSING: DESIGN_OBJECT (13 …", …, "REVIEW_STALE: V-REQ REQ-PR-003 …"]`; all 8 e2e tests pass (section 4) | One found while building: A-53 made an untracked item reviewable once tagged (existing test `_536` failed) — fixed by N-04, tests `test_n04_…` |

### 3.3 Planted defects (each alone in `git archive HEAD | tar -x -C /tmp/plant-<n>`)

Python plants ran `pytest -q -x -n 2 -m "not serial"` over the eight PH-05 test files (the six of the stage review's
list plus this task's two); UI plants ran `npx vitest run`; K5e ran the e2e SEooC test on a local stack with the planted
page. Plants K1a … P10 ran on `2514c81`; K1b, P01, P02 survived there, got tests in `306d5c1`, and were planted again on
`306d5c1`.

| # | Planted defect (one line) | Result | First failing test |
|---|---|---|---|
| K1a | 0031: the author trigger fires `AFTER UPDATE` instead of `AFTER INSERT` | KILLED | `test_k1_the_writer_of_an_asil_change_is_an_author_…` |
| K1b | `trace.authors` leaves out `ASIL_CHANGED` rows (service) | SURVIVED on `2514c81` (the database refused with the same code); KILLED on `306d5c1` | `test_k1_the_writer_…` (service `details`) |
| K2 | `vmodel`: the per-kind loop reads `g.untracked[:0]` | KILLED | `test_k2_…` |
| K3 | 0031: the auth-mode trigger on `UPDATE OF display_name` | KILLED | `test_k3_…` |
| K4 | `asil_basis`: `if asil is None:` (UNKNOWN profile ignored) | KILLED | `test_k4_asil_basis_follows_a_known_profile_only[ASIL_B]` |
| K5a | `Assumptions.tsx`: `if (!seooc) return null;` | KILLED | vitest "K5: a design that is no longer SEooC …" |
| K5b | `Assumptions.tsx`: flag badge `false &&` | KILLED | vitest "K5: a design that is no longer SEooC …" |
| K5e | K5a in the built page, e2e | KILLED | `ph05.spec.ts` SEooC test: `getByRole('group', { name: 'Assumptions of use' })` not visible |
| M02 | `approved_by` without `and not a.stale` | KILLED | `test_m02_a_stale_approval_never_counts` |
| M03 | `approved_by` without `a.approver_id not in self.authors` | KILLED | `test_m03_…` |
| M14 | 0029 `revision_variant_ever_mode_b` without `OR v.profile_decision_ref IS NOT NULL` | KILLED | `test_m14_…` |
| M18 | 0029 `account_is_person`: `account_kind <> 'SERVICE'` | KILLED | `test_m18_an_ai_account_is_never_a_person` |
| M21 | `install_roles`: `if len(accounts) > 1:` | KILLED | `test_m21_and_fnd_008_…` |
| M23 | `state_port.require_author`: Mode B only for a known Mode B profile | KILLED | `test_m23_…` |
| P01 | `independent_now` without the reviewer-is-now-author check | SURVIVED on `2514c81`; KILLED on `306d5c1` | `test_p5_an_upgrade_from_0030_…` (gate port) |
| P02 | `content_author_known`: `basis IS NOT NULL` (service) | SURVIVED on `2514c81` (database refused, same code); KILLED on `306d5c1` | `test_n04_an_asil_writer_alone_…` (service `details`) |
| P03 | 0031 review check: any author row counts | KILLED | `test_n04_an_asil_writer_alone_…` |
| P04 | child copy: always `INHERITED` | KILLED | `test_n04_a_child_draft_keeps_…` |
| P05 | 0031 backfill `WHERE false AND …` | KILLED | `test_p5_…` |
| P06 | `install_administrator` writes no audit event | KILLED | `test_fnd_012_…` |
| P07 | FND-008 branch disabled | KILLED | `test_m21_and_fnd_008_…` |
| P08 | `_untracked_content` reads `RECORD` kinds | KILLED | `test_k2_…` |
| P09 | auth-mode trigger compares `NEW` with `NEW` | KILLED | `test_k3_…` |
| P10 | `Assumptions.tsx`: Edit offered for a flagged row on a SEooC design | KILLED | vitest "K5: on a SEooC design a flagged assumption …" |

26 plants, all KILLED at the end (3 after a new test). M02, M03, M14, M18, M21, M23 re-planted: all KILLED.

## 4. Test runs on the final code (`306d5c1`)

| Run | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| PH-05 DB/API files (this task's two, `test_wp05_001_wt1_core`, `test_wp05_001_core_fix1`, `test_ph05_api`, `test_ph05_contract`, `test_wp05_002_standards_api`, `tests/api/test_wp05_001_core_fix1_cli`, `test_ph05_a1_contract`, `test_api_contract`), `-n 2 -m "not serial"`, then `-m serial` | `443 passed, 2 warnings in 68.58s`; `443 deselected` (no serial test among them) |
| `tests/contracts tests/golden`, `-n 2 -m "not serial"`, then `-m serial` | `1085 passed, 9 skipped, 2 warnings in 49.88s`; `1094 deselected`. The 9 skips: "shallow checkout without the complete S4-… history" (this clone is shallow; CI checks out full history) |
| Migration chain | `test_the_migration_chain_has_exactly_one_head` passed (head `0031`) |
| Register | `python3 registers/build_registers.py`: `recon 119 adr 94 decisions 33 issues 124`; duplicate check over all 12 tables: `duplicates: []` for each |
| `ui`: lint, typecheck, `npm test`, build | lint ok, typecheck ok, `Tests 194 passed (194)`, `built` |
| e2e, all specs (`npx playwright test`, Chrome channel), fresh local stack | `8 passed (1.1m)` (design 4, ph05 3, workspace 1) |
| Full suite | Not run here (ADR-091: CI on the pull request) |

## 5. What could not run here

- **Docker images**: the Docker daemon starts, but Docker Hub (`registry-1.docker.io`) is refused by this workspace's
  network policy, so `docker compose up` (image `postgres:16`, the app image) cannot run. The CI `stack` job steps —
  the install commands in the container, `app2` from `tools/ci/e2e-second-person.compose.yml`, the browser test in the
  container stack — are therefore **not run here**; CI runs them. Checked here: `docker compose -f docker-compose.yml -f
  tools/ci/e2e-second-person.compose.yml config` lists `db app app2`, `app2` published on `127.0.0.1:8081`, waits for
  `app` healthy.
- In their place the stack ran as two local API processes on PostgreSQL 16 (`python -m peep.api --prepare` with the
  install's `.env`, the same migrations, bootstrap and shipped packages, the built page served by the API; the second
  with the FIXTURE identity of `app2`), and the same set-up commands (`python -m peep.identity.install …`). The scripts
  are outside the repository (`/tmp/e2e`).
- The full suite and the GD-01 spike (CI).

## 6. Notes for the reviewer

- N-03 counts a round out of the gate when its reviewer is now an author, but `GET /reviews` still reports the stored
  `independent` of that round (probe P5); only rounds stored before 0031 can show the difference.
- `docker compose ... down -v` and `logs` in `ci.yml` now name both compose files, so `app2` is removed and logged too.
- FIX1 N-06 keeps status PROPOSED (A-57 approved N-01 … N-05 only and asked for its reason to be corrected).

## 7. Decisions for the owner (plain words; `DECISIONS.md`)

- **N-01** — The browser test needs a second person, which no install the product makes can have (A-58). It starts a
  second copy of the PEEP server on the CI machine with a second test identity, against the same database; that copy's
  normal start records the second account, the test makes it a member through the normal members route. No product
  code and no hand-written database rows. Options: (a) this, recommended; (b) insert the second account with SQL as
  the database superuser; (c) test only what one person can do in the browser. **Is (a) acceptable?**
- **N-09** — The ISO 26262 package's ASIL D row points at `STAGE_PLAN.md:32`; the owner's values are now on line 34. The
  file is published and hash-pinned. Options: (a) leave it and fix the pointer in the next package version, citing the
  section instead of a line number (recommended); (b) publish a corrected version 1.0.1 now.
- N-02 … N-08, N-10, N-11 are the author's build choices (PROPOSED), each with its options in `DECISIONS.md`.
