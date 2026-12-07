# Pre-review PKG-01, round 4 (independent Claude reviewer)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work. I only reviewed it and edited, committed and pushed nothing in the repository; the working tree is still clean at `9525e75`. I ran the probes in a throw-away clone under /tmp (`/tmp/pkg01r4`), which I have deleted. |
| Date | 2026-12-07 |
| Branch / commit | `task/PKG-01` @ `9525e75`. Round 3 was `43e8796`. The diff `43e8796..9525e75` has 5 files, +138/−15: `shipped.py`, `tests/db/test_shipped.py`, `RESULT_r3.md`, the new `RESULT_r4.md`, and the committed `PREREVIEW_claude_r3.md`. |
| Inputs read | CLAUDE.md; tasks/PKG-01/PREREVIEW_claude_r3.md and RESULT_r4.md; the full diff `43e8796..9525e75`; `shipped.py` at head and `read_directory` at `8b99746`; the test file at `8b99746`, `43e8796` and `9525e75`; CI run 47873104828 (REST API and job logs). |
| Verdict | **REWORK** (small). 017, 018, 019 and 020 are closed as described. But the round-4 claim that every read-step rejection now marks the package failed is not true. A shipped file that cannot be parsed, or that has no `package`/`version` strings, has no known id@version. Its dependants are still published against an older copy that is already published (021). So the owner rule "never published against older content" still fails for this one path, and 004 stays partly closed. |

## Validation run

| Check | Result |
|---|---|
| `pytest -q`, PostgreSQL 16, `PEEP_REQUIRE_DB=1` | **1810 passed** in 102 s. This matches RESULT_r4. |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| CI run 47873104828 | head_sha `9525e75…`, status completed, conclusion **success**. Job `test` (146817592992): "1543 passed, 267 skipped" (1543 + 267 = 1810), then "785 passed". Job `stack` (146817592544): "6 knowledge packages loaded, all marked FIXTURE", "smoke: PASS", and 6 `ALREADY_PUBLISHED` lines on reload. |
| The new 017 test against round-3 `shipped.py` | Fails on `43e8796` (1 failed, 14 passed). Passes on head (15 passed). The RESULT_r4 claim holds. |
| Restored tests | `test_api_lists_the_packages_with_their_fixture_flag` (23 lines) and `test_another_tenant_does_not_see_the_packages` (5 lines) are identical to `8b99746`: I compared the function source extracted with the AST. The `is_fixture` import is restored with them. |
| Missing tests | No test from `43e8796` is missing; head adds 3 (429 → 435 → 438 test functions across `tests/`). The only name in `8b99746` that is not at head is `test_start_up_reports_every_kind_of_failure_and_does_not_stop`. It was renamed and rewritten in round 3 as `test_start_up_with_a_damaged_file_and_a_changed_package_reports_both_and_flags_incomplete` and still checks the same failure kinds, so no test was lost. |
| Probe: every rejection path, with an older copy of `vocab.porttypes@1.1.0` already published | **Duplicate file** and **non-canonical file** (both have a known ref): the dependants get `DEPENDENCY_NOT_LOADED`, as the new test shows. **Cycle** and **malformed `requires`**: only `DEPENDENCY_ORDER` is reported and nothing is published. **PortError** (`topo.cells` with other content): its dependants are not published. **Database error in the dependency-missing branch** (monkeypatched `_published_hash`): `LOAD_ERROR` for that package and its dependants are not published. **File that cannot be parsed (`{not json`)**, **`package` key missing**, **content not an object (`[1]`)**, **`version` not a string**: each gives `FILE_UNREADABLE` with `package=None`. `topo.cells`, `topo.dclinks`, `topo.inverters` and `sys.roots` are then **PUBLISHED** against the old `vocab.porttypes`. These 4 cases fail (see 021). |

## Status of earlier findings

| ID | Status | Evidence |
|---|---|---|
| PR-PKG01-004 MINOR | PARTLY_CLOSED | Every failure with a known id@version now follows the owner rule (probes above). A read-step rejection without an id@version still lets dependants be published against older content (021). The RESULT_r4 row "Closed with 017 … none publishes against older content" is therefore not correct. |
| PR-PKG01-017 MAJOR | VERIFIED_CLOSED (for its stated scope) | `failed` now starts with `{p.package for p in unreadable if p.package}` before `_ordered`, and dependants are checked against it in dependency order. Duplicate and non-canonical cases are tested, and the test fails on round 3. Side effect, not a defect: if one shipped copy of a version is non-canonical and another copy is good, the good copy is published but its dependants are withheld. That errs on the safe side. |
| PR-PKG01-018 MAJOR | VERIFIED_CLOSED | Both tests are restored unchanged. The RESULT_r3 counts are corrected in place: "net +3 DB tests — 5 new, 2 removed by mistake — and +3 no-database tests", which matches what round 3 found. |
| PR-PKG01-019 OBS | VERIFIED_CLOSED | RESULT_r3 self-check point 3 is corrected in place and now gives the real reason: `shipped_complete` stays true because the round-2 catalogue did not see the test's directory, and the 500 came from the reviewer's direct probe. It is marked "corrected in round 4". |
| PR-PKG01-020 OBS | VERIFIED_CLOSED | The `_published_hash` read and the decision for a missing dependency now run inside the per-package `try` and unit of work. Probe: a database error there becomes `LOAD_ERROR`, the package is added to `failed`, and the run goes on. The `continue` inside the `with` block leaves the read-only transaction cleanly. |

## New findings

| ID | Severity | Location | Finding | Correction |
|---|---|---|---|---|
| PR-PKG01-021 | MINOR (wrong claim added by this diff; the defect underneath it dates from round 2 or earlier, same hazard as 017) | `shipped.read_directory` (the two branches that report `FILE_UNREADABLE` with `package=None`) / `publish_shipped` (the `failed` seed); RESULT_r4 rows 004 and self-check 5 | RESULT_r4 says that "every path that rejects a package (read step, …) now marks it failed before any dependant is considered", and closes 004. But a file that `load_file` cannot read, or whose content has no `package`/`version` strings, is reported with `package=None`, so nothing goes into `failed`. If an older copy of that version is already published, the dependants are published against it. Probe: when `vocab.porttypes@1.1.0.json` is unparseable JSON, missing `package`, not an object, or has a non-string `version`, 4 dependants are published. `read_directory` had the same `None` branches at `8b99746`. | For these two branches, take the id@version from the file name (the stem matched by `*@*.json`) and add it to `failed`. If the stem cannot be read as id@version, treat the run as unable to decide dependants. Add a DB test that damages `vocab.porttypes` this way with an older copy already published, and assert that its dependants are not published. Correct the RESULT_r4 004 row and self-check point 5. |
