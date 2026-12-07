# PKG-01 — Result, round 3 (round-2 re-check findings)

| Field | Value |
|---|---|
| Branch | `task/PKG-01` (round 2 `8b99746`) |
| Review | `PREREVIEW_claude_r2.md`: REWORK (small) — 004 partly closed; new 012–014 MINOR, 015–016 OBSERVATION |
| Tests (`pytest -q`, local PostgreSQL 16) | 1807 passed at `43e8796` (*corrected in round 4:* net +3 DB tests — 5 new, 2 removed by mistake — and +3 no-database tests; see `RESULT_r4.md`) |
| CI | cited in the PR description once green (this file is committed with the code it describes) |

## What was done

| Finding | Done | Test |
|---|---|---|
| PR-PKG01-012 status path | Content that is not canonical JSON is caught where files are read (`read_directory`), so the load, the CLI, `GET /packages` and `/health` all report it as `FILE_UNREADABLE` naming the package; `packages_complete: null` now means only "database or identity not readable" (model description corrected) | `test_a_non_canonical_changed_file_is_reported_by_the_list_and_health`; `test_non_canonical_content_is_reported_as_unreadable` |
| PR-PKG01-013 duplicates | Two files with the same id@version → `DUPLICATE_VERSION` for each file, none loaded; the status reports the same | `test_duplicate_versions_are_reported_and_none_is_used` |
| PR-PKG01-014 coverage and wording | One negative test per code: `FILE_UNREADABLE` + `PACKAGE_IMMUTABLE` + `DEPENDENCY_NOT_LOADED` at start-up (with dependants of `topo.cells`, asserted unpublished and logged), `LOAD_ERROR` with a write before the error (rollback proven: the package is absent), `DEPENDENCY_ORDER` through `load_shipped`, the outer error in `load_shipped`, `NO_SHIPPED_PACKAGES`. RESULT_r2 self-check point 5 corrected in place with a pointer here | `test_start_up_with_a_damaged_file_…`, `test_an_unexpected_error_…`, `test_a_dependency_cycle_at_start_up_…`, `test_an_error_outside_the_package_loop_…`, `test_a_missing_or_empty_directory_…` |
| PR-PKG01-015 misleading dependants | A dependant of a failed package that is already published with the same content is `ALREADY_PUBLISHED`; otherwise `DEPENDENCY_NOT_LOADED` "not checked or published: requires …". Log and API now agree | `test_an_already_published_dependant_of_a_refused_package_…` |
| PR-PKG01-016 empty directory | Missing or empty shipped directory → `NO_SHIPPED_PACKAGES`, so `packages_complete` is false | `test_a_missing_or_empty_directory_is_a_problem` |
| PR-PKG01-004 | Closed by 012 and 013: every failure type found so far follows the owner rule | above |

## Self-check (round 3)

1. Requirements: unchanged packet rev 0.2; the owner rule is applied to the two further failure types.
2. Claims: each row checked against the diff and the test names above; the coverage wording no longer says "every".
3. Real paths: the new tests go through `load_shipped`, `publish_shipped`, the API (`GET /packages`, `/health`) and
   PostgreSQL. 012 fails on round-2 code (*corrected in round 4:* the test fails there because `shipped_complete` stays true — the round-2 catalogue did not see the test's directory; the 500 itself was shown by the reviewer's direct probe); 013 fails (one file published, run complete);
   015 fails (dependants reported missing); 016 fails (empty directory reported complete).
4. Owner decisions: "Start, but show a warning" — start, load the others, list and health say incomplete.
5. Sweep: every `sha256_hex` call on shipped content now runs on content already accepted by `read_directory`; every
   reader of the shipped directory goes through `read_directory`.
