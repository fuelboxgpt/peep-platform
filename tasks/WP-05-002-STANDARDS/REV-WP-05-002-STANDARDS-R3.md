# REV-WP-05-002-STANDARDS-R3 — independent (I3) review of WT-2, standard packages, round 3

| Field | Value |
|---|---|
| Work package | WP-05-002-STANDARDS (WT-2 of PH-05: `iso26262` and `aspice` standard packages, loader, standards routes) |
| Pull request | #85, `task/WT-2-STANDARDS` → `dev/PH-05` |
| Branch / commit reviewed | `task/WT-2-STANDARDS` at `d59c9b1`. Fix round 2 change set: `git diff 30dc540 d59c9b1` (5 files: `.dockerignore`, `packages/standards/iso26262.v2018.json`, both WP test files, `RESPONSE_r2.md`) |
| Mode | Platform work package; the content is data for Mode B (`AUTOMOTIVE_ISO26262_ASPICE`). No Mode B database rule is built here. Mode A behaviour is not touched |
| Reviewer model | Claude Fable 5.2 (`claude-fable-5-2`); fresh session, no authoring context, did not write rounds 1 or 2. Fix round 2 was authored by Claude Sonnet 5.5 (co-author line of `d59c9b1`) |
| Round / date | R3 (the last round allowed), 2026-12-16 |

An AI review never approves (DR-061). Nothing in this report is an approval. "PASS" below means: no open Blocker or
Major finding; the owner decides and merges.

**File name.** The task named this file `REV-WP-05-002-R3.md`. Rounds 1 and 2 on this branch are
`REV-WP-05-002-STANDARDS-R<N>.md` (owner answer A-08 set the work-package ID; the orchestrator reads `REV-*-R*.md`
under `tasks/<WP_ID>/`), so this round uses the same pattern.

## 1. Inputs read

| File | Reason |
|---|---|
| `tasks/WP-05-002-STANDARDS/REV-WP-05-002-STANDARDS-R2.md` | Round 2 findings to verify |
| `git diff 30dc540 d59c9b1`; `git diff --stat origin/dev/PH-05...d59c9b1` | Fix round 2 change set; whole change set of the pull request |
| `.dockerignore`, `Dockerfile` | FND-012, FND-007 |
| `packages/standards/iso26262.v2018.json` (FMEDA rows; grep for `FIXTURE`, `CHECKED_AGAINST_TEXT`, `WT-2 brief`) | FND-013; no invented value |
| `src/peep/knowledge/standards.py`, `src/peep/api/routes/standards.py` (full) | Code under test; planted defects |
| `tests/contracts/test_wp05_002_standard_packages.py`, `tests/db/test_wp05_002_standards_api.py` (full) | Changed tests |
| `tests/db/conftest.py` (`database`, `private_database`) | FND-015 |
| `tasks/PH-05/STAGE_PLAN.md` line 32, on the branch and on `origin/dev/PH-05` | The source the ASIL D row now cites |
| `origin/dev/PH-05:tasks/PH-05/OWNER-ANSWERS-R1.md` A-07 to A-10, A-20 | Owner answers |
| `.github/workflows/*.yml`, job `stack` | What CI checks about the image |
| `tools/orchestrator/server.py` (`_verdict`, review file pattern) | Format of this file only |
| CI run `49808537900` on `d59c9b1` | Full suite under ADR-091 |
| `tasks/WP-05-002-STANDARDS/RESPONSE_r2.md` | Author's claims, checked against my runs |
| `CLAUDE.md` | Repository rules |

## 2. Runs

Own worktree `C:\PEEP\worktrees\rev-wp002-r3` (branch `rev/WP-05-002-R3`), Python of `C:\PEEP\peep-platform\.venv`,
`PYTHONPATH=src`, own throwaway `postgres:16` container on port 55463, started and removed by this review.

| # | Command | Real output | Result |
|---|---|---|---|
| 1 | `ruff check src tests migrations tools` | `All checks passed!` | pass |
| 2 | `python -m peep.api.openapi --check` | `openapi: up to date` | pass |
| 3 | `pytest -q tests/contracts/test_wp05_002_standard_packages.py tests/db/test_wp05_002_standards_api.py` | `25 passed, 1 warning in 96.22s` | pass |
| 4 | Image-content probe: `docker build` with the repository as build context (so `.dockerignore` applies) and a three-line probe Dockerfile: `COPY packages/fixtures`, `COPY packages/standards`, `ls` + `sha256sum` | `/app/packages/standards: aspice.v4_1.json (46596), iso26262.v2018.json (32461)`; sha256 `b329f29c…85d4` and `5a957a55…4f67`, equal to `sha256sum packages/standards/*.json` in the worktree | pass |
| 5 | Same probe with the `!packages/standards` line removed (negative control) | `ERROR: … "/packages/standards": not found` (the round-2 CI error, reproduced) | fails as it must |
| 6 | Full `docker build` of the real `Dockerfile`, locally | All `COPY` steps passed; `RUN pip install -e .` failed: `ReadTimeoutError: HTTPSConnectionPool(host='files.pythonhosted.org')`. A network fault of this machine, not of the change; the CI `stack` job builds the same image | not conclusive locally; see 7 |
| 7 | `gh pr checks 85` (CI run `49808537900`, head `d59c9b1`) | `scope` pass, `stack` pass (2m19s), `ui` pass, `test (1)` pass (26m13s), `test (2)` pass (13m6s), `test (3)` pass (13m41s) | pass |
| 8 | `git merge-tree --write-tree d59c9b1 origin/dev/PH-05` | one tree hash, no conflict (the branch is 10+ commits behind `dev/PH-05`, records only) | pass |
| 9 | After run 3: `select datname from pg_database where datname like 'peep_test_%'` | no rows: the private database is dropped | pass |
| 10 | Migration chain / registers | Not in the change set | n/a |

Not run locally: `tests/api/test_api_contract.py`, `tests/db/test_ph05_api.py` (unchanged since round 2, where they
passed; in the green CI shards).

Author's claims re-run (RESPONSE_r2 "Tests run"): ruff clean, openapi up to date, 25 passed, and "with the
`.dockerignore` line removed the test fails" (my M01). All four reproduce.

## 3. Planted defects

Each defect alone in a fresh `git archive` copy of `d59c9b1`.

| # | Location | Defect | Result |
|---|---|---|---|
| M01 | `.dockerignore` | `!packages/standards` removed | KILLED |
| M02 | `.dockerignore` | `!packages/standards` moved above `packages/*` | KILLED |
| M03 | `.dockerignore` | `packages/st*` added after the exception | **SURVIVED** (real build: `"/packages/standards": not found`) |
| M04 | `.dockerignore` | `**/standards` added after the exception | **SURVIVED** (real build: `not found`) |
| M05 | `.dockerignore` | `packages/standards/*.json` added after the exception | **SURVIVED** (real build: `COPY` succeeds, `/app/packages/standards` is empty) |
| M06 | `Dockerfile` | `COPY packages/standards` line removed | KILLED |
| M07 | `Dockerfile` | destination `./packages/standard` | KILLED |
| M08 | `iso26262.v2018.json:188` | ASIL D `source_ref` back to "(WT-2 brief)" | KILLED |
| M09 | `iso26262.v2018.json:188` | ASIL D `pmhf_max_fit` 10 → 100 | KILLED |
| M10 | `iso26262.v2018.json:188` | ASIL D `verification` → `CHECKED_AGAINST_TEXT` | KILLED |
| M11 | `iso26262.v2018.json:188` | ASIL D `source_ref` text "SPFM >= 99.9 %" | KILLED |
| M12 | `standards.py:134` | empty directory accepted | KILLED |
| M13 | `standards.py:73` | FMEDA targets allowed outside `iso26262` | KILLED |
| M14 | `aspice.v4_1.json` | first `SWE.6` → `SWE.7` | KILLED |
| M15 | `standards.py:186` | list prefers the SYSTEM package (private-database test) | KILLED |
| M16 | `standards.py:195` | get prefers the SYSTEM package (private-database test) | KILLED |
| M17 | `standards.py:111` | immutability check off | KILLED |

14 of 17 killed. The three survivors are one class (FND-016). M03 and M04 would still be stopped by the CI `stack`
job (the build fails); M05 would pass every check there is.

## 4. Status of the round-2 findings

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Major | `iso26262.v2018.json:186-187` | ASIL B and C rows: owner-stated (A-07), `OWNER_STATED`, unchanged in fix round 2 | diff `30dc540..d59c9b1` touches line 188 only | — | Closed |
| FND-002 | Major | PR #85 CI | Full suite runs in CI (ADR-091); all shards green on `d59c9b1` | Run 7 | — | Closed |
| FND-003 | Major | `DECISIONS.md` | Closed in round 2; unchanged | — | — | Closed |
| FND-004 | Minor | `iso26262.v2018.json:9` | Closed in round 2; unchanged | — | — | Closed |
| FND-005 | Minor | contract test | Content pin; hash updated with the ASIL D text | M08–M11, M14 killed | — | Closed |
| FND-006 | Minor | contract and database tests | Tenant-wins and empty directory tested | M12, M15, M16 killed | — | Closed |
| FND-007 | Minor | `Dockerfile:19-20` | The standard files are in the image: the build context now holds the folder and the image holds both files with the worktree's hashes | Runs 4, 5, 7 | — | Closed |
| FND-008 | Minor | `tasks/WP-05-002-STANDARDS/` | Closed in round 2 | — | — | Closed |
| FND-009 | Minor | `src/peep/api/models_ph05.py` | Closed in round 2 (recorded discrepancy; contract amendment is the owner's) | — | — | Closed |
| FND-010 | Minor | `RESULT_r1.md` | Closed in round 2 | — | — | Closed |
| FND-011 | Minor | `RESULT_r1.md` | Closed in round 2 | — | — | Closed |
| FND-012 | Blocker | `.dockerignore:13`; `Dockerfile:20` | `!packages/standards` after `packages/*` (allowed by owner answer A-20). The round-2 CI error is gone: `stack` is green, and it comes back when the line is removed | Runs 4, 5, 7; M01, M02 killed | — (strength of the check: FND-016) | Closed |
| FND-013 | Minor | `iso26262.v2018.json:188` | ASIL D `source_ref` now names `tasks/PH-05/STAGE_PLAN.md:32`, a document on file; line 32 is the "Done when" row and states ASIL D SPFM ≥ 99 %, LFM ≥ 90 %, PMHF < 10 FIT on the branch and on `dev/PH-05`. Values and `OWNER_STATED` unchanged; wording equal to rows B and C; hash pin updated; version stays 1.0.0 (not published on `dev/PH-05`) | diff; `sed -n 32p`; M08–M11 killed | — (line-number citation: FND-017) | Closed |
| FND-014 | Minor | `origin/dev/PH-05:docs/architecture/registers/register_data.py`; `OWNER-ANSWERS-R1.md:7` | Not WT-2's to fix (coordinating records session). Not touched by fix round 2, correctly. It was Minor in round 2 and stays Minor: a records gap, no effect on code, data or the image. OWNER-ANSWERS-R1 (A-07, A-20) is still not on this branch; it is on `dev/PH-05`, so the package's `source_ref` resolves after the merge (run 8: no conflict) | `RESPONSE_r2.md`; run 8 | Register rows on `dev/PH-05`; fix the stale path | Open |
| FND-015 | Minor | `tests/db/test_wp05_002_standards_api.py:101-120` | The SYSTEM-row test uses `private_database`; no `DISABLE TRIGGER`, no cleanup code; the database is dropped after the test. The test still kills both tenant-wins defects | Code; run 9; M15, M16 killed | — | Closed |

Round-2 findings not touched by fix round 2: FND-014 only. It was not Blocker or Major.

## 5. New findings

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-016 | Minor | `tests/contracts/test_wp05_002_standard_packages.py:46-59`; `.github/workflows` job `stack` | Owner answer A-20 allows the `.dockerignore` exception "with a check that it is in the image". What exists: (a) a test that reads the text of `Dockerfile` and `.dockerignore` and knows four literal exclude lines; (b) the CI `stack` build, which fails when the folder is missing from the build context. Nothing looks inside the image. Any other ignore pattern passes the test (M03, M04, M05), and `packages/standards/*.json` also passes the CI build with an empty `/app/packages/standards`. At `d59c9b1` the files are in the image (run 4), so this is a gap in protection against a later change, not a defect of the present state | M03–M05; run 4 and its variants | One line in the `stack` job after the build, e.g. `docker compose exec -T app python -c "from peep.knowledge import standards as s; assert len(s.shipped_files()) == 2"` (or a count against `ls packages/standards/*.json`). The workflow file is outside WT-2's write list: the lead or owner allows it or takes it as a follow-up | Open |
| FND-017 | Minor | `packages/standards/iso26262.v2018.json:188` | The ASIL D `source_ref` cites a line number (`STAGE_PLAN.md:32`) of a records file that is still edited, inside a package whose content is hash-pinned and immutable once published. A row added to that table moves the line; the reference then points at another row and cannot be corrected without a new package version. Round 2 suggested naming the place ("Done-when, WT-2") | `sed -n 32p tasks/PH-05/STAGE_PLAN.md` is right today, on the branch and on `dev/PH-05` | Before version 1.0.0 is first published on an install: name the row (e.g. "tasks/PH-05/STAGE_PLAN.md, row 'Done when', WT-2 column") and update the pinned hash; or accept as is | Open |

Checked and found in order: fix round 2 changed no clause value (line 188 `source_ref` text only); no value was
invented; all three FMEDA rows stay `OWNER_STATED` and none claims a check against the licensed ISO 26262-5 text;
neither shipped file contains `FIXTURE` or `CHECKED_AGAINST_TEXT`; every changed copy in the tests is labelled FIXTURE;
no migration, contract, OpenAPI or locked-model change; no edit outside the write list other than `.dockerignore`
(A-20) and the `Dockerfile` line of fix round 1.

## 6. Gate status

Gate status: PASS

Open: Blocker 0, Major 0, Minor 3 (FND-014 for the records session; FND-016, FND-017 new). Closed: FND-001 to
FND-013, FND-015. CI on `d59c9b1`: all six jobs green.

## 7. Decisions the reviewer believes need the owner

1. **Is the A-20 condition met (FND-016)?** A-20 asks for "a check that it is in the image". Today that is the image
   build succeeding in CI plus a text test.
   (a) Recommended: accept the merge and add the one-line image check to the CI `stack` job as a follow-up.
   (b) Require the image check before the merge (a fourth author round, which DR-061 does not provide for; the lead
   would make the workflow edit).
   (c) Accept the build plus the text test as the check.
2. **Line-number source reference (FND-017).** (a) Recommended: reword before the package is first published
   anywhere. (b) Accept as is.
3. **Standards are not published by `--prepare`** (author's open point OP-5, repeated in RESPONSE_r2): a container
   install has the files but `GET /standards` stays empty until someone runs `python -m peep.knowledge.standards`.
   Not a finding of this round; it needs an owner for the install step.
