# PKG-01 — Result, round 5 (round-4 re-check finding)

| Field | Value |
|---|---|
| Branch | `task/PKG-01` (round 4 `9525e75`) |
| Review | `PREREVIEW_claude_r4.md`: REWORK (small) — PR-PKG01-021 MINOR; 004 partly closed |
| Tests (`pytest -q`, local PostgreSQL 16) | **1812 passed** (+2 DB tests) |

| Finding | Done | Proof |
|---|---|---|
| PR-PKG01-021 unreadable content | A file whose content cannot be read, is not an object, or lacks `package`/`version` strings is now named by the id@version in its file name (`vocab.porttypes@1.1.0.json` → `vocab.porttypes@1.1.0`, same patterns as `wp2.package_version`) and marked failed, so its dependants are withheld. If the file name gives no id@version, the damaged file could be any package: every package that requires something not among the readable shipped files is withheld | `test_dependants_of_an_unreadable_file_are_not_published_against_an_older_copy` (the reviewer's four cases: not JSON, no `package`, not an object, non-string `version`, each with an older `vocab.porttypes` pre-published); `test_a_damaged_file_with_an_unreadable_name_withholds_…`. Both fail on the round-4 `shipped.py` and pass now |
| PR-PKG01-004 | Every rejection path the reviewers probed (read step: unreadable, malformed, non-canonical, duplicate, unidentified name; ordering: cycle, malformed `requires`; per package: refusal, unexpected error, failed dependency) now withholds dependants | the DB tests listed in RESULT_r3–r5 |
| RESULT_r4 wording | Rows 004 and self-check point 5 corrected in place | — |

Self-check (round 5): (1) packet unchanged; (2) rows checked against `git diff 9525e75..HEAD`; (3) both new tests run
against the round-4 code and fail there; (4) owner rule unchanged; (5) sweep — every `ShippedProblem` that `read_directory`
creates now carries an id@version (from content or file name) or sets the "unidentified" guard; the start-up log line for a
damaged file now names the package from its file name (test updated).

## Round-5 re-check (`PREREVIEW_claude_r5.md`)

Verdict **ACCEPT_WITH_OBSERVATIONS**: 021 and 004 VERIFIED_CLOSED; CI run 47874926774 success (test 1545 passed + 267
spike tests skipped then 785 passed; stack smoke PASS, reload six `ALREADY_PUBLISHED`). PR-PKG01-022 (OBSERVATION, a
damaged file with a valid but wrong file name) is not changed in this task: it behaves like the designed case "a
requirement not shipped in the directory", and the reviewer does not require it. It is listed in the PR for the owner;
a stricter rule (file name must match content) can be added with the library work (OD-LIB-1).
