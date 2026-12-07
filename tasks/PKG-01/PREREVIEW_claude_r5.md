# Pre-review PKG-01, round 5 (independent Claude reviewer)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work and only reviewed it. I edited, committed and pushed nothing in the repository; the working tree is still clean at `3146ef3`. I ran the probes in a throw-away clone, `/tmp/pkg01r5`, which I have deleted. |
| Date | 2026-12-07 |
| Branch / commit | `task/PKG-01` @ `3146ef3` (round 4 was `9525e75`). The diff `9525e75..3146ef3` has 5 files, +113/−7: `shipped.py`, `tests/db/test_shipped.py`, `RESULT_r4.md` (corrected in place), the new `RESULT_r5.md`, and the committed `PREREVIEW_claude_r4.md`. |
| Inputs read | CLAUDE.md; tasks/PKG-01/PREREVIEW_claude_r4.md and RESULT_r5.md; the full diff `9525e75..3146ef3`; `shipped.py` at head; the `wp2.package_version` CHECK patterns in `migrations/sql/0001_platform_ws_wp2_baseline.sql`; CI run 47874926774 (REST API and job logs). |
| Verdict | **ACCEPT_WITH_OBSERVATIONS**. 021 is closed: an unreadable file is now named from its file name, and a file whose name gives no id@version sets a guard. In the normal case the guard withholds nothing. One narrow case is left (022, OBS): a damaged file whose name is valid but wrong. It behaves the same as the designed case "requirement missing from the directory". |

## Validation run

| Check | Result |
|---|---|
| `pytest -q`, PostgreSQL 16, `PEEP_REQUIRE_DB=1` | **1812 passed** in 97 s. This matches RESULT_r5 (+2). |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| CI run 47874926774 | head_sha `3146ef3…`, completed, **success**. Job `test` (146823940282): "1545 passed, 267 skipped" (= 1812), then "785 passed". Job `stack` (146823940537): "6 knowledge packages loaded, all marked FIXTURE", "smoke: PASS", and 6 `ALREADY_PUBLISHED` lines on reload. |
| New tests against round-4 `shipped.py` | I put the `9525e75` `shipped.py` in place under the head tests. `test_dependants_of_an_unreadable_file_…` and `test_a_damaged_file_with_an_unreadable_name_…` both **fail**. So does the edited log assertion in `test_start_up_with_a_damaged_file_…`, as expected, because the message format changed (3 failed, 14 passed). With head code all pass. The RESULT_r5 claim holds. |
| `FILE_REF` pattern | It is identical to the `package_id` / `version` CHECK patterns of `wp2.package_version` (migration 0001, lines 131–132). |
| Probe: normal case, all six shipped files good | First run: 6 `PUBLISHED`, no problems, `shipped_status` empty, so the set is complete. Rerun: 6 `ALREADY_PUBLISHED`, `shipped_status` empty. The guard is off (`unidentified=False`), so behaviour is unchanged. |
| Probe: an extra damaged file `junk@x.json` (no id@version in the name) beside the six good files | All 6 are `PUBLISHED`. The only problem is `(None, FILE_UNREADABLE)`. `shipped_status` reports 1 problem, so the set is incomplete. Nothing is withheld wrongly, because every requirement is readable. |
| Probe: an older `vocab.porttypes@1.1.0` is already published, and the shipped file is replaced by each of the following | (a) A directory named `vocab.porttypes@1.1.0.json` (`OSError` path): named from the file name, and the 4 dependants are withheld. (b) A damaged file `vocab.porttypes@1.1.0-copy.json` (name does not match `FILE_REF`): the guard fires and the 4 dependants are withheld. (c) A damaged file `vocab.porttypes@1.2.0.json` (name valid but wrong): `failed={vocab.porttypes@1.2.0}`, and the 4 dependants are **published** against the older 1.1.0 copy (see 022). |

## Status of earlier findings

| ID | Status | Evidence |
|---|---|---|
| PR-PKG01-021 MINOR | VERIFIED_CLOSED | Both `package=None` `FILE_UNREADABLE` branches now carry `_name_ref(f)`, so that ref goes into `failed`. If the name does not match `FILE_REF`, `unidentified` withholds every package with a requirement outside the readable set. The reviewer's 4 damage kinds are tested, and the tests fail on round 4. RESULT_r4 row 004 and self-check point 5 are corrected in place and marked "corrected in round 5". The only `package=None` problems left are `NO_SHIPPED_PACKAGES` (no packages to publish) and `DEPENDENCY_ORDER` (it returns before anything is published). |
| PR-PKG01-004 MINOR | VERIFIED_CLOSED | Every rejection path probed in rounds 3–5 now withholds dependants of a rejected id@version, or sets the guard when the id@version is unknown. One residual case, a damaged file that is wrongly named, matches the designed behaviour for a requirement missing from the directory (022, OBS). It does not reopen 004. |

## New findings

| ID | Severity | Location | Finding | Correction |
|---|---|---|---|---|
| PR-PKG01-022 | OBSERVATION | `shipped._name_ref` / the `unidentified` guard in `publish_shipped` | The file name is trusted only when the content cannot be read. Readable files are never checked against their names. So a damaged file with a well-formed but wrong name (`vocab.porttypes@1.2.0.json` where the real `vocab.porttypes@1.1.0` file is missing) marks only `@1.2.0` failed. The guard stays off, and the dependants of 1.1.0 are published against the older copy that is already published (probe c). The result cannot be told apart from "1.1.0 not shipped, plus an unrelated damaged file", which the design already allows to resolve from the database (`test_a_requirement_outside_the_directory_is_reported_by_name`). It is therefore not a breach of the round-4 scope. | Optional, and on the safe side: set the guard for every `FILE_UNREADABLE` whose content could not be read, whether or not the name parses. Alternatively, reject readable files whose name differs from their content's id@version, so that the name becomes authoritative. Owner's choice; I do not require it for acceptance. |
