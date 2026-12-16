# REV-WP-05-002-STANDARDS-R2 — independent (I3) review of WT-2, standard packages, round 2

| Field | Value |
|---|---|
| Work package | WP-05-002-STANDARDS (WT-2 of PH-05: `iso26262` and `aspice` standard packages, loader, standards routes) |
| Pull request | #85, `task/WT-2-STANDARDS` → `dev/PH-05` |
| Branch / commit reviewed | `task/WT-2-STANDARDS` at `ed5f075`. Fix-round change set: `158d105`, `6a83dd5`, `ed5f075` (`git diff 13bf693 ed5f075`; `13bf693` is the merge of `origin/dev/PH-05`, whose content is not WT-2's and is not reviewed here) |
| Mode | Platform work package; the content is data for Mode B (`AUTOMOTIVE_ISO26262_ASPICE`). No Mode B database rule is built here. Mode A behaviour must stay unchanged |
| Reviewer model | Claude Opus 5.5 (`claude-opus-5-5`); fresh session, no authoring context. The owner ranks Opus and Fable as the same tier; the fix round was authored by Claude Sonnet 5.5 (co-author lines of `158d105`, `6a83dd5`, `ed5f075`), round 0 by Claude Fable 5.2 |
| Author sessions seen | `GET http://127.0.0.1:8090/api/sessions?worktree=wt-2` returned `[]`; no session list could be compared |
| Round / date | R2, 2026-12-16 |

An AI review never approves (DR-061). Nothing in this report is an approval.

**Independence (skill §0).** (1) This session did not author, plan or fix the work package and did not write round 1.
(2) Reviewer tier is not below the author's (Sonnet for the fix round; Fable for round 0, same tier as Opus per the
owner). (3) `git log a08f1d9..ed5f075` shows one human identity, `Fuelbox GPT`; no sign-off in the change set names
the author as reviewer. No independence blocker.

**File name.** The task named this file `REV-WP-05-002-R2.md`; round 1 was moved to
`REV-WP-05-002-STANDARDS-R1.md` under owner answer A-08, and the skill pattern is `REV-<WP_ID>-R<N>`, so this round
uses `REV-WP-05-002-STANDARDS-R2.md`.

## 1. Inputs read

| File | Reason |
|---|---|
| `tasks/WP-05-002-STANDARDS/REV-WP-05-002-STANDARDS-R1.md` | Round 1 findings |
| `git diff 13bf693 ed5f075` (all WT-2 files: `Dockerfile`, `packages/standards/iso26262.v2018.json`, both WP test files, `tests/api/test_api_contract.py`, records moves) | The fix-round change set |
| `src/peep/knowledge/standards.py` (lines 40–200) | Code the new tests exercise; planted defects |
| `.dockerignore` | The image build context for the new `COPY` line (FND-012) |
| `tests/db/conftest.py` (`database`, `private_database`) | Isolation of the new SYSTEM-row test (FND-015) |
| `tasks/PH-05/STAGE_PLAN.md` line 32 | The ASIL D owner statement on file (FND-013) |
| `origin/dev/PH-05:tasks/PH-05/OWNER-ANSWERS-R1.md` A-07 to A-10 | Owner answers to round 1 |
| `origin/dev/PH-05:docs/architecture/registers/register_data.py` (ADR-091 row; grep for WT2-Q / A-07 / OWNER-ANSWERS-R1) | Test policy; whether the decisions are registered (FND-014) |
| CI run `49800422872` (jobs `stack`, `test (1..3)`) | Full-suite result under ADR-091 |
| `tasks/WP-05-002-STANDARDS/RESPONSE_r1.md`, `DECISIONS.md`, `RESULT_r1.md` | Author's claims, read after my own comparisons, then checked against my runs |
| `CLAUDE.md` | Repository rules |

## 2. Runs

Windows, Python of `C:\PEEP\peep-platform\.venv`, `PYTHONPATH=src`, `PYTHONDONTWRITEBYTECODE=1`, throwaway
`postgres:16` container on port 55452 started and stopped by this review.

| # | Command | Real output | Result |
|---|---|---|---|
| 1 | `ruff check src tests migrations tools` | `All checks passed!` | pass |
| 2 | `python -m peep.api.openapi --check` | `openapi: up to date` | pass |
| 3 | `pytest -q tests/contracts/test_wp05_002_standard_packages.py tests/db/test_wp05_002_standards_api.py` | `25 passed, 1 warning in 46.96s` | pass |
| 4 | `pytest -q tests/api/test_api_contract.py` (edited `ROUTE_MAP` text) | `272 passed, 1 warning in 168.09s (0:02:48)` | pass |
| 5 | `gh pr checks 85` (CI run `49800422872` on `ed5f075`) | `test (1)` pass `1024 passed`; `test (2)` pass `1575 passed`; `test (3)` pass `1314 passed, 267 skipped` (plus the serial and contract steps, all passed); `scope` pass; `ui` pass; **`stack` fail**: `#16 ERROR: failed to calculate checksum of ref …: "/packages/standards": not found` during `docker compose up -d --build --wait db app` | **fail** (FND-012) |
| 6 | Migration chain / registers | Not in the change set | n/a |

The test counts in `RESULT_r1.md` §1 (21 contract tests, 4 database tests) match run 3 (25).

## 3. Planted defects

Each defect alone in a clean `git archive` copy of `ed5f075`, against the two WP test files (with database). The
three changed files were compared with `HEAD` byte for byte afterwards.

| # | Location | Defect | Result |
|---|---|---|---|
| P01 | `src/peep/knowledge/standards.py:186` | List prefers the SYSTEM package (`IS NOT NULL`) — R1 D09 | KILLED |
| P02 | `standards.py:195` | Get prefers the SYSTEM package | KILLED |
| P03 | `standards.py:134` | Empty directory accepted — R1 D13 | KILLED |
| P04 | `packages/standards/iso26262.v2018.json` | Clause title "Overall safety management" misspelt — R1 D14 class | KILLED |
| P05 | `iso26262.v2018.json:186` | ASIL B `source_ref` says the licensed text "has been checked" | KILLED |
| P06 | `iso26262.v2018.json:187` | ASIL C `lfm_min_pct` 80 → 79 | KILLED |
| P07 | `Dockerfile:20` | `COPY packages/standards` line removed | KILLED |
| P08 | `standards.py:111` | Immutability check off | KILLED |
| P09 | `standards.py:73` | FMEDA targets allowed outside `iso26262` | KILLED |
| P10 | `standards.py:101` | Any role may publish | KILLED |
| P11 | `standards.py:126` | Only `*.v2018.json` shipped | KILLED |

11 of 11 killed. Not plantable as a single line in the tested scope, and found instead in CI: the `.dockerignore`
exclusion that makes P07's line fail the build (FND-012). The Dockerfile test pins text, not a build.

## 4. Findings

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Major | `packages/standards/iso26262.v2018.json:186-187` | R1: ASIL B and C FMEDA targets cited an unrecorded source. Now owner-stated in OWNER-ANSWERS-R1 A-07; both rows stay `OWNER_STATED`, `source_ref` points at A-07 and says "The licensed text of ISO 26262-5:2018, clauses 8 and 9, has not been checked". Values unchanged (90/60/100, 97/80/100), equal to A-07 | Diff; A-07; P05, P06 killed | — | Closed |
| FND-002 | Major | commit messages; PR #85 | R1: full suite not run. ADR-091 (owner, 2026-12-16) makes CI on the pull request the full-suite run. CI on `ed5f075` ran the suite: all three test shards green | Run 5 | — (the red `stack` job is a new defect, FND-012) | Closed |
| FND-003 | Major | `tasks/WP-05-002-STANDARDS/DECISIONS.md`; package `licence_note` | R1: WT2-Q1, WT2-Q2 unrecorded. Owner confirmed both (A-09); recorded in the task's `DECISIONS.md`, cited in `licence_note`. Register entry: see FND-014 | A-09; `DECISIONS.md` | — | Closed |
| FND-004 | Minor | `iso26262.v2018.json:9` | R1: `process_group` on Parts 4–6. Owner keeps it as the owner's mapping (A-10); `licence_note` says "it is not ISO text" | A-10; diff | — | Closed |
| FND-005 | Minor | `tests/contracts/test_wp05_002_standard_packages.py:33-44` | R1: no content pin. `SHIPPED_CONTENT_HASH` pins both files at version 1.0.0 | P04, P05, P06 killed | — | Closed |
| FND-006 | Minor | contract test; `tests/db/test_wp05_002_standards_api.py:101` | R1: tenant-wins and empty-directory untested. Both now tested | P01, P02, P03 killed | — (test hygiene: FND-015) | Closed |
| FND-007 | Minor | `Dockerfile:19-20` | R1: standard files missing from the image. The added `COPY` line does not achieve it: the build fails (FND-012), so the image still has no standard files | Run 5 | Fixed together with FND-012 | Open |
| FND-008 | Minor | `tasks/WP-05-002-STANDARDS/` | R1: work-package ID. Owner set `WP-05-002-STANDARDS` (A-08); records moved, references updated | Diff | — | Closed |
| FND-009 | Minor | `src/peep/api/models_ph05.py:277-287` | R1: locked bodies lack `source_ref`. Recorded as a discrepancy in `RESULT_r1.md` §7; a contract amendment is the owner's decision | `RESULT_r1.md` §7 | — | Closed |
| FND-010 | Minor | `RESULT_r1.md:16` | R1: test count. Corrected (17 at `26b2341`; 21 + 4 now, matches run 3) | Run 3 | — | Closed |
| FND-011 | Minor | `RESULT_r1.md:17` | R1: edit outside the write list. Recorded with reason and stage-plan note | `RESULT_r1.md` §1 | — | Closed |
| FND-012 | Blocker | `Dockerfile:20`; `.dockerignore:11-12` | New. `.dockerignore` excludes `packages/*` except `!packages/fixtures`, so `COPY packages/standards ./packages/standards` has no source in the build context and the image build fails. CI `stack` job on PR #85 is red; merged as is, the container build of `dev/PH-05` breaks. The new test reads the Dockerfile text only and passes | CI run `49800422872`, job `stack`: `"/packages/standards": not found`, `failed to solve`, exit code 1; `.dockerignore` lines 11–12 | Make the build context include `packages/standards` (e.g. `!packages/standards` in `.dockerignore` — outside WT-2's write list, so the lead or owner allows it), or remove the `COPY` line and keep FND-007 as a follow-up. Extend the test to cover `.dockerignore` too. CI `stack` must be green | Open |
| FND-013 | Minor | `packages/standards/iso26262.v2018.json:188` | New, left over from FND-001: the ASIL D row's `source_ref` still names "Owner statement of 2026-12-16 (WT-2 brief)", a document that is not on file. The ASIL D values are on file in `tasks/PH-05/STAGE_PLAN.md:32` (match: 99 / 90 / 10, `OWNER_STATED`). The row's wording also differs from B and C ("Not yet checked" vs "has not been checked"; both say the licensed text was not checked, which is correct) | `grep "WT-2 brief" packages/standards/*.json` → line 188 only | Point `source_ref` at `tasks/PH-05/STAGE_PLAN.md` (Done-when, WT-2); value unchanged; update the pinned hash in the same commit (version 1.0.0 is not published on `dev/PH-05` yet) | Open |
| FND-014 | Minor | `origin/dev/PH-05:docs/architecture/registers/register_data.py`; `origin/dev/PH-05:tasks/PH-05/OWNER-ANSWERS-R1.md:7` | New, for the coordinating records session, not WT-2: the owner decisions WT2-Q1, WT2-Q2 and A-07 to A-10 are in OWNER-ANSWERS-R1 and the task's `DECISIONS.md` but not in `register_data.py` (CLAUDE.md: new decisions go into the register). OWNER-ANSWERS-R1 line 7 still cites the round-1 review by its old path `tasks/WP-05-002/REV-WP-05-002-R1.md`. OWNER-ANSWERS-R1 is not on `task/WT-2-STANDARDS` (`dev/PH-05` is ahead), so the package `source_ref` resolves only after the merge | grep of `register_data.py` on `origin/dev/PH-05`: no WT2-Q / A-07 / OWNER-ANSWERS-R1 row | Register row (and DR/ADR if the lead judges it needed) on `dev/PH-05`; fix the stale path | Open |
| FND-015 | Minor | `tests/db/test_wp05_002_standards_api.py:120-124` | New. Cleanup of the SYSTEM row disables all user triggers on `wp2.package_version` in the session-shared database (autocommit), deletes, re-enables. If the `DELETE` raises, the triggers stay disabled for every later test in that worker, so immutability / append-only tests could pass against an unguarded table. `tests/db/conftest.py` provides `private_database` for exactly this case (S4-FIX, OI-202) | Code; `conftest.py:109-112` docstring | Use `private_database` (fresh database, dropped after the test) and drop the trigger toggling | Open |

Checked and found in order: no clause value was changed in the fix round other than `source_ref` and `licence_note`
text; no value invented; all FMEDA rows stay `OWNER_STATED` and none claims a check against the licensed ISO 26262-5
text; the new tests use FIXTURE copies only; no migration, contract, OpenAPI or locked model change; Mode A untouched.

## 5. Gate status

Gate status: REWORK_REQUIRED

Open: Blocker 1 (FND-012), Major 0, Minor 4 (FND-007, FND-013, FND-014, FND-015). Closed: FND-001 to FND-006,
FND-008 to FND-011.

## 6. Decisions the reviewer believes need the owner

1. **Image build (FND-012 / FND-007).** The fix needs a change to `.dockerignore`, outside WT-2's write list.
   (a) Recommended: allow WT-2 to add `!packages/standards` to `.dockerignore` in fix round 2, with a test.
   (b) Revert the `COPY` line and keep the install step as a follow-up item (R1's original suggestion).
   Impact: (b) leaves a container install without standard packages (`GET /standards` empty) until the follow-up.
