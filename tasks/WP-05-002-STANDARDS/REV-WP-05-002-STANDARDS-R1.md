# REV-WP-05-002-R1 — independent (I3) review of WT-2, standard packages

| Field | Value |
|---|---|
| Work package | WP-05-002 (WT-2 of PH-05: `iso26262` and `aspice` standard packages, loader, standards routes) |
| Branch / commit reviewed | `task/WT-2-STANDARDS`, `26b2341`; change set `git diff 01b7597..26b2341` (9 files, +1007 / −18) |
| Mode | Platform work package. No Mode B database rule is built here; the content is data for Mode B (`AUTOMOTIVE_ISO26262_ASPICE`). Mode A behaviour must stay unchanged |
| Reviewer model | Claude Fable 5.2 (`claude-fable-5-2`), tier `fable`; fresh session, no authoring context |
| Author | Commit author `Fuelbox GPT`, co-author line `Claude Fable 5.2`. Planned tier `sonnet` (stage plan §2); the actual tier is higher, which ADR-089 §5 allows |
| Author sessions seen | `GET http://127.0.0.1:8090/api/sessions?worktree=wt-2` returned an empty list. No session list could be compared |
| Round / date | R1, 2026-12-16 |

An AI review never approves (DR-061). Nothing in this report is an approval.

**Independence (skill §0).** (1) This session did not author, plan or fix the work package. (2) Reviewer tier `fable` is
not below the author's. (3) `git log 01b7597..HEAD` shows one author identity, `Fuelbox GPT`; no human reviewer is
recorded for this round and no sign-off in the change set names the author as reviewer. No independence blocker.
One deviation from the skill, stated openly: I read the author's result report after my source comparisons, `ruff` and
the OpenAPI check, but before my test runs had finished (the skill says after all runs). The planted defects and the
test commands were chosen before I read it.

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff 01b7597..26b2341`, all nine files in full | The change set |
| `CLAUDE.md` | Repository rules (no invented clause values, FIXTURE labels, DR-087, decisions are recorded) |
| `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md` | §2 IDs, §4 standard packages, §5 tiers, Q-5 (ASPICE 4.1 against the PAM) |
| `docs/adr/ADR-090-PH05-CONTRACT-LOCK.md` | Items 6, 7, 8 and the lock rules |
| `tasks/PH-05/STAGE_PLAN.md` | WT-2 scope, write list, "done when", the owner-stated ASIL D values |
| `contracts/schemas/domain/standard_package.schema.json` | Locked file format |
| `contracts/fixtures/examples/standard_package/` | Examples the new tests use |
| `src/peep/api/models_ph05.py` lines 264–311 | Locked response bodies of the two routes |
| `src/peep/revision/lockfile.py` `pin_packages` | Called by the new pinning test |
| `tools/orchestrator/server.py` lines 658, 818, 955 | Where review and result files are looked for |
| `Dockerfile` line 18 | Whether the package files reach an install |
| `tasks/README.md` | Task record layout (`TASK_BRIEF.md`, `DECISIONS.md`) |
| `tasks/PH-05/WT-2-RESULT.md` | Author's claims, checked against my own runs |
| Public sources cited by the packages (fetched 2026-12-16) | Section 2.2 |

There is no `TASK_BRIEF.md` and no `DECISIONS.md` for this work package (FND-003).

## 2. Runs

All runs used a clean copy of `26b2341` (`git archive HEAD`, outside the repository), the Python of
`C:\PEEP\peep-platform\.venv` (3.15.2), `PYTHONPATH=src`, `PYTHONDONTWRITEBYTECODE=1`, and for database tests a
throwaway `postgres:16` container on port 55442 that this review started.

### 2.1 Checks and tests

| # | Command | Real output | Result |
|---|---|---|---|
| 1 | `ruff check src tests migrations tools` | `All checks passed!` | pass |
| 2 | `python -m peep.api.openapi --check` | `openapi: up to date` | pass |
| 3 | `pytest -q tests/contracts/test_wp05_002_standard_packages.py tests/db/test_wp05_002_standards_api.py tests/db/test_ph05_api.py tests/api/test_api_contract.py` | `300 passed, 1 warning in 628.14s (0:10:28)` | pass |
| 4 | `pytest -q tests/db/test_s2st_api.py -k test_every_get_route_answers_404_for_an_unknown_id` | `1 passed, 50 deselected, 1 warning in 109.26s` | pass |
| 5 | `pytest -q tests/contracts tests/golden --deselect tests/contracts/test_orchestrator.py` | `2 failed, 943 passed, 11 skipped, 77 deselected in 785.67s (0:13:05)`; both failures are `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging` (`[None]` and `[2]`) | **2 failed.** The change set touches neither this test nor `tools/ci` nor the pytest settings, and the failure text is about how a hung test process ends on Windows. I did not run the two cases on the base commit, so I do not claim they fail there too; CI must show them green (FND-002) |
| 5a | `pytest -q tests/contracts/test_orchestrator.py` (in the worktree, with this review file present) | `77 passed, 1 warning in 218.83s (0:03:38)` | pass |
| 5b | `python tools/dashboard/status.py <tmp-dir>` (in the worktree, with this review file present) | exit code 0, dashboard files written | pass |
| 6 | Full suite (`pytest -q` or `bash tools/ci/run_tests.sh`) | **Not run.** Not practical on this computer; no pull request exists, so CI has not run it either | not run (FND-002) |
| 7 | Migration chain | No file under `migrations/` is in the change set (ADR-090 item 8 kept) | n/a |
| 8 | Registers | `docs/architecture/registers/` is not in the change set | n/a |

Run 3 includes the two edited test files and the three new database tests on the final commit, which the author had
not run after the last correction. Run 4 is the unknown-id sweep the author listed as not run.

### 2.2 Clause values against the cited sources

| Package content | Cited source | How compared | Result |
|---|---|---|---|
| `aspice`: 167 identifiers and titles (20 processes, 120 base practices, 3 levels, 5 process attributes, 19 generic practices) | Automotive SPICE PAM 4.1, VDA QMC, dated 2026-08-24, at the URL in `licence_note` (HTTP 200, 159 pages, title page says Version 4.1, Released) | Script: every `<id>: <title>` searched in the fetched text | 167 of 167 found, 0 missing |
| `aspice`: 49 work products and their 123 process links | Same text, "Output Information Items" table of each of the 20 processes | Script: set of item IDs and names per process | 0 differences; `process_group` on work products consistent |
| `aspice` `source_ref` section numbers (4.3.x, 4.4.x, 4.7.x, 4.8.x, 4.9.1, 5.2–5.4.2) | Same text, headings | Read | match |
| `iso26262` Part 8: 62 clauses | ANSI webstore public preview of ISO 26262-8:2018, Contents | Script, both directions, with the rule stated in `licence_note` | 0 differences, none missing, none extra |
| `iso26262` Parts 2, 3, 4, 5, 6, 9: 109 clauses | ANSI webstore public previews, Contents | Read entry by entry | match; no entry invented (Parts 4 and 5 clause 5 have no 5.5 in the Contents and none in the package) |
| `iso26262` FMEDA targets ASIL D (99 / 90 / 10) | Owner statement, `tasks/PH-05/STAGE_PLAN.md` line 32 | Read | match, `OWNER_STATED` |
| `iso26262` FMEDA targets ASIL B and C | "Owner statement of 2026-12-16 (WT-2 brief)" | Searched `tasks/`, `docs/`, `tools/orchestrator/` | **No record found** (FND-001) |

I did not have the licensed ISO 26262 text. No FMEDA value was checked against it, and none claims to be
(`verification` is `OWNER_STATED` on all three rows). There is no safety arithmetic in this change to recompute.

No clause title, identifier or work product was found to be invented. No row is labelled FIXTURE, and none needs to
be: the content is sourced. Test copies with changes are labelled FIXTURE.

## 3. Planted defects

Each defect alone, in the clean copy, against `tests/contracts/test_wp05_002_standard_packages.py` (D01–D04,
D13–D17) or that file plus `tests/db/test_wp05_002_standards_api.py` (D05–D12). The copy was restored and compared
with `HEAD` afterwards.

| # | Location | Defect | Result |
|---|---|---|---|
| D01 | `src/peep/knowledge/standards.py:50` | Duplicate `clause_id` check switched off | KILLED |
| D02 | `standards.py:63` | Tailoring row with unknown `clause_id` accepted | KILLED |
| D03 | `standards.py:73` | FMEDA targets accepted in a package other than `iso26262` | KILLED |
| D04 | `standards.py:80` | Schema check skipped, semantic check only | KILLED |
| D05 | `standards.py:164` | `work_products_of` looks at the first clause reference only | KILLED |
| D06 | `standards.py:111` | Same version with other content accepted (immutability off) | KILLED |
| D07 | `standards.py:101` | Any database role may publish | KILLED |
| D08 | `standards.py:186` | `package_type` filter of the list removed | Not counted: the changed SQL raised a parameter-type error, so the kill proves nothing |
| D09 | `standards.py:195` | SYSTEM package preferred over the tenant's own (`IS NOT NULL`) | **SURVIVED** |
| D10 | `standards.py:178` | `title` and `edition` swapped in the summary | KILLED |
| D11 | `src/peep/api/routes/standards.py:56` | `pmhf_max_fit` filled from `lfm_min_pct` | KILLED |
| D12 | `routes/standards.py:52` | Work-product `process_group` always null | KILLED |
| D13 | `standards.py:134` | Empty package directory no longer an error | **SURVIVED** |
| D14 | `packages/standards/iso26262.v2018.json:13` | Clause title changed ("Safety culture" → "Safety management") | **SURVIVED** |
| D15 | `packages/standards/aspice.v4_1.json:217` | `SWE.6` removed from the clause references of item 15-52 | **SURVIVED** |
| D16 | `iso26262.v2018.json:187` | ASIL C `spfm_min_pct` 97 → 96 | KILLED |
| D17 | `iso26262.v2018.json:88` | `source_ref` of clause 5:8 replaced by `x` | **SURVIVED** |

16 valid defects: 11 killed, 5 survived (FND-005, FND-006).

## 4. Findings

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Major | `packages/standards/iso26262.v2018.json:186-187` | The ASIL B and ASIL C FMEDA targets (90 / 60 / 100 and 97 / 80 / 100) name as their source an "Owner statement of 2026-12-16 (WT-2 brief)". No such brief or decision is on file. The only owner-stated values on file are ASIL D. The stated source of six clause values cannot be checked from the repository | `tasks/PH-05/STAGE_PLAN.md:32` states ASIL D only; search of `tasks/`, `docs/` for the B and C values finds only the author's own result report (`tasks/PH-05/WT-2-RESULT.md:26-27`); no `TASK_BRIEF.md`, no `DECISIONS.md` | Record the owner's statement of the ASIL B and C values where it can be read (task `DECISIONS.md` or a register row) and point `source_ref` at that record; or remove the two rows until the owner states them. No value may be changed without the owner | Open |
| FND-002 | Major | commit `26b2341` (message); `tasks/PH-05/WT-2-RESULT.md:67-79` | The code commit was made without the full suite (DR-087, CLAUDE.md). The author says so and names an owner instruction, which is not recorded. Two existing test files were edited and not run by the author afterwards. The branch is not pushed, so CI has not run the suite either | Commit message: "The full suite (DR-087) was NOT run"; my runs 3 and 4 passed for the edited files and the sweep, run 6 not run | The full suite must pass in CI on the pull request before the merge into `dev/PH-05`, with the result recorded in the task records. Record the owner rule that allows CI in place of the local run | Open |
| FND-003 | Major | `tasks/PH-05/WT-2-RESULT.md:30-40`; `packages/standards/iso26262.v2018.json:9` | The work package has no brief and no decision record. Three owner decisions exist only in the author's result report: WT2-Q1 (sourced content only), WT2-Q2 (no SEooC column) and the test "speed rule". The package's `licence_note` and two test docstrings cite them as authority. CLAUDE.md: new decisions go into `register_data.py` and `docs/adr/` | No `tasks/WP-05-002/` or brief file before this review; `grep` for "sourced content only" finds only the result report and the changed files; result report line 39 says "Not yet in `register_data.py`" | Owner confirms the three decisions; they are recorded (task `DECISIONS.md`, and the register / ADR on `dev/PH-05`) before or with the merge | Open |
| FND-004 | Minor | `packages/standards/iso26262.v2018.json:54-111`; `tests/contracts/test_wp05_002_standard_packages.py:53-54` | 58 ISO 26262 clauses of Parts 4, 5, 6 carry `process_group` SYS / HWE / SWE. These are Automotive SPICE group names set by the author from the part titles; the row's `source_ref` (a Contents entry) does not support the value, and a test pins it. The author lists it as an interpretation to confirm (OP-3 a) | `licence_note` line 9: "set for Parts 4 / 5 / 6 from the part title" | Owner confirms the mapping and it is recorded, or the field is removed from the ISO clauses | Open |
| FND-005 | Minor | `tests/contracts/test_wp05_002_standard_packages.py` (whole file) | No test pins the content of the two shipped packages. A changed clause title, a removed clause reference and a `source_ref` replaced by `x` all pass (D14, D15, D17). Sourced clause values can change by accident without a failing test | Section 3 | Pin the content hash of each shipped file in the contract test, so a content change needs a deliberate update and a new package version | Open |
| FND-006 | Minor | `src/peep/knowledge/standards.py:195`, `:134` | Two behaviours are stated in the code and not tested: the tenant's own package wins over a SYSTEM package of the same id and version, and an empty package directory is an error | D09 and D13 survived | Add one test for each | Open |
| FND-007 | Minor | `Dockerfile:18`; `tasks/PH-05/WT-2-RESULT.md:60-61` | `packages/standards/` is not copied into the image and is not part of the shipped-package step. In a container install `python -m peep.knowledge.standards` finds no files and `GET /standards` stays empty. The files are outside WT-2's write list; the author reports it (OP-5) | `Dockerfile:18` copies `packages/fixtures` only | Open a follow-up item for the install step; no change in WT-2's files | Open |
| FND-008 | Minor | `tasks/PH-05/WT-2-RESULT.md`; this file's name | The work package ID `WP-05-002` has no `<TOPIC>` part (ADR-089 §2 pattern `WP-<NN>-<NNN>-<TOPIC>`), and the records are not under `tasks/<WP_ID>/` (`RESULT_r1.md`, `TASK_BRIEF.md`, `DECISIONS.md`), where the orchestrator looks. This review is filed under the ID it was given, so its name does not match the ADR-089 review pattern either | `tools/orchestrator/server.py:818`, `:955` | Lead or owner fixes the full work package ID; the records are moved or named to match | Open |
| FND-009 | Minor | `src/peep/api/models_ph05.py:277-287`; `src/peep/api/routes/standards.py:49-52` | Discrepancy to record, not for WT-2 to resolve: ADR-090 item 6 says every clause and work product carries `source_ref`, but the locked response bodies have no `source_ref` on clauses and work products, no clause `process_group` and no `licence_note`. A reader of the API cannot see where a clause comes from. The route follows the locked body correctly | Locked models | None in WT-2. Record the discrepancy; a contract amendment on `main` if the UI needs the provenance | Open |
| FND-010 | Minor | `tasks/PH-05/WT-2-RESULT.md:16` | The result report counts 18 tests in the new contract file; 17 are collected | `17 passed` in the planted-defect runs | Correct the count | Open |
| FND-011 | Minor | `tests/db/test_ph05_api.py:56-58` | The file is outside WT-2's write list (stage plan §2); the stage plan names only `ROUTE_MAP` as the follow-up of a built route. The edit is needed (the two routes no longer answer 501) and is reported | Diff; run 3 passed | None. Note for the stage plan: a built route also leaves the 501 test | Open |

Checked and found in order: both files validate against the locked schema; every clause, work product and target has
`source_ref`; the locked schema, OpenAPI document, models, paths and parameters are unchanged; no migration; raw
`psycopg` 3 SQL only; WT-2 writes only `wp2.package_version` through the role `peep_wp2` and reads the lockfile only
through `peep.revision.lockfile.pin_packages`; row-level security isolates tenants (tested); no UNKNOWN is defaulted;
nothing was pushed or merged; Mode A behaviour is untouched (no existing code path changed apart from the two 501
bodies).

## 5. Gate status

Gate status: REWORK_REQUIRED

Open: Blocker 0, Major 3, Minor 8.

## 6. Decisions the reviewer believes need the owner

1. **ASIL B and C FMEDA targets (FND-001).** Did you state these values: ASIL B SPFM ≥ 90 %, LFM ≥ 60 %, PMHF < 100 FIT;
   ASIL C SPFM ≥ 97 %, LFM ≥ 80 %, PMHF < 100 FIT?
   (a) Recommended: yes, and it is written into a decision record that the package points to; the rows stay
   `OWNER_STATED`. (b) No or not sure: the two rows are removed until you state them.
   Impact: with (b) the package has a target for ASIL D only until the licensed ISO 26262-5 text is checked.
2. **Decisions WT2-Q1 and WT2-Q2 (FND-003).** Confirm "sourced content only" (no ISO 26262 work products or tailoring
   tables until the licensed text is available) and "no SEooC column".
   (a) Recommended: confirm both as recorded by the author. (b) Change one of them.
   Impact: (a) leaves Mode B checks that need required work products and independence degrees without data until the
   licensed text is entered.
3. **Tests before commit (FND-002).** Is the full suite in CI on the pull request enough for this work package in
   place of a local full run?
   (a) Recommended: yes, CI must be green before the merge into `dev/PH-05`, and the rule is recorded.
   (b) A full local run is required first. Impact: (b) costs about an hour or more on this computer.
4. **`process_group` on ISO 26262 Parts 4, 5, 6 (FND-004).**
   (a) Recommended: keep SYS / HWE / SWE as a recorded owner mapping. (b) Remove it from the ISO clauses.
   Impact: (b) means the V-model tags of WT-1 cannot filter ISO clauses by group.
5. **Work package ID (FND-008).** Which topic completes `WP-05-002` (for example `WP-05-002-STANDARDS`)?
   Impact: file names of the records and of this review.
