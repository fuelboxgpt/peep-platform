# PKG-01 — Result, round 4 (round-3 re-check findings)

| Field | Value |
|---|---|
| Branch | `task/PKG-01` (round 3 `43e8796`) |
| Review | `PREREVIEW_claude_r3.md`: REWORK — 017 MAJOR (regression), 018 MAJOR, 019–020 OBSERVATION; 004 partly closed |
| Tests (`pytest -q`, local PostgreSQL 16) | **1810 passed** (+2 restored, +1 new DB test) |

| Finding | Done | Proof |
|---|---|---|
| PR-PKG01-017 dependants of a rejected file | A file rejected by `read_directory` with a known id@version (`FILE_UNREADABLE`, `DUPLICATE_VERSION`) seeds the `failed` set, so its dependants are `DEPENDENCY_NOT_LOADED` (or `ALREADY_PUBLISHED` when already published with the same content, rule 015) and never published against an older copy | `test_dependants_of_a_rejected_file_are_not_published_against_an_older_copy` (duplicate and non-canonical `vocab.porttypes` with an older copy pre-published; dependants asserted unpublished). Run against the round-3 `shipped.py`: **fails**; on this round: passes |
| PR-PKG01-018 deleted tests | `test_api_lists_the_packages_with_their_fixture_flag` and `test_another_tenant_does_not_see_the_packages` restored unchanged from `8b99746` (they were cut by an over-wide edit of the test file in round 3). RESULT_r3 counts corrected in place | both pass |
| PR-PKG01-019 wording | RESULT_r3 self-check point 3 corrected in place | — |
| PR-PKG01-020 unguarded read | The dependency-missing branch now reads inside the per-package `try` / unit of work, so a database error there is a `LOAD_ERROR` for that package, not an escape | code review; covered by the same path as `test_an_unexpected_error_…` |
| PR-PKG01-004 | ~~Closed with 017~~ *Corrected in round 5:* not closed here — a file whose content cannot be read was still not marked failed (PR-PKG01-021); see `RESULT_r5.md` | above |

Self-check (round 4): (1) packet unchanged; (2) every row checked against `git diff 43e8796..HEAD`; (3) the 017 test was run
against the round-3 code and fails there; (4) owner rule unchanged; (5) sweep — *corrected in round 5: this was wrong for files whose content cannot be read (PR-PKG01-021)* — every path that rejects a package (read
step, ordering, per-package refusal, unexpected error, failed dependency) now marks it failed before any dependant is
considered; the test file was compared with `8b99746` to confirm no other test was lost (15 DB tests, all present).
