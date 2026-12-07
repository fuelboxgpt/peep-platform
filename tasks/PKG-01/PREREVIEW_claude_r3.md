# Pre-review PKG-01, round 3 (independent Claude reviewer)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work. I only reviewed it and edited, committed and pushed nothing in the repository. I ran the probes in a throw-away clone under /tmp (`/tmp/pkg01r3`), which I have deleted. |
| Date | 2026-12-07 |
| Branch / commit | `task/PKG-01` @ `43e8796`. Round 2 was `8b99746`. The diff `8b99746..43e8796` has 9 files, +220/−51. |
| Inputs read | CLAUDE.md; tasks/PKG-01/PREREVIEW_claude_r2.md, RESULT_r3.md, TASK_PACKET.md (acceptance section); the full diff (shipped.py, catalogue.py, models.py, the OpenAPI file, RESULT_r2.md, tests/db/test_shipped.py, tests/contracts/test_shipped_packages.py); the dependency graph of `packages/fixtures/`; CI run 47870626368 (REST API and job logs). |
| Verdict | **REWORK**. 012, 013, 015 and 016 are closed as described. The fix for 013 and 012 brings back the main hazard of the dependency rule: the dependants of a duplicate file or a non-canonical file are now published against an older copy of the package (017, MAJOR). Separately, the diff deletes the only tests for the `GET /packages` acceptance criteria (018, MAJOR). |

## Validation run

| Check | Result |
|---|---|
| `pytest -q`, PostgreSQL 16, `PEEP_REQUIRE_DB=1` | **1807 passed** in 103 s. This matches RESULT_r3. |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| CI run 47870626368 | head_sha `43e8796…`, conclusion **success**. Job `test` (146808775765): "1540 passed, 267 skipped", then the spike step "785 passed". Job `stack` (146808775439): "6 knowledge packages loaded, all marked FIXTURE", "smoke: PASS", and six `ALREADY_PUBLISHED` lines on reload. |
| Probe: the new tests against round-2 `src` + `contracts` | 5 fail: the 012 DB test, the 015 DB test, and the 3 contract tests (012, 013, 016). Each test that is said to fail on round-2 code does fail. The 012 DB test fails on round 2 with `assert True is False`, not with the claimed 500. The reason is that the round-2 catalogue bound `SHIPPED_DIR` at import time, so the monkeypatch did not reach it. |
| Probe 012 direct (round 2 / head) | Round 2: `GET /packages` raises `CanonicalJsonError`, `/health` gives `packages_complete: null`, and `shipped_status` raises. Head: the list shows `FILE_UNREADABLE params.core@1.0.0`, health is `false`, and the status returns the problem. |
| Probe 013 DB level (round 2 / head) | Round 2: the run reports complete with no problems, but the status shows `PACKAGE_IMMUTABLE`. Head: the run and the status both report 2× `DUPLICATE_VERSION`, and the run is incomplete. |
| Probe 017 (head vs round 2) | An older copy of `vocab.porttypes@1.1.0` is pre-published. The shipped copy is then either duplicated or made non-canonical. Round 2: `PACKAGE_IMMUTABLE` or `LOAD_ERROR`, plus 4 `DEPENDENCY_NOT_LOADED`; only `params.core` is published. Head: only `DUPLICATE_VERSION` or `FILE_UNREADABLE` is reported, and `topo.cells`, `topo.dclinks`, `topo.inverters` and `sys.roots` are **PUBLISHED** against the old `vocab.porttypes`. |

## Status of earlier findings

| ID | Status | Evidence |
|---|---|---|
| PR-PKG01-004 MINOR | PARTLY_CLOSED | Both failure types are now reported, and start-up continues as the owner rule says: the list and health show the package list as incomplete. But the rule "never published against older content" now fails for these two failure types (017). |
| PR-PKG01-012 MINOR | VERIFIED_CLOSED (reporting) | `read_directory` hashes each file and turns a `ValueError` into `FILE_UNREADABLE` (`CanonicalJsonError` is a subclass of `ValueError`). The load, the CLI, `GET /packages` and `/health` agree (probe). The model and OpenAPI descriptions are corrected. The way the defect was fixed causes 017. |
| PR-PKG01-013 MINOR | VERIFIED_CLOSED (reporting) | Every file of a duplicate gets `DUPLICATE_VERSION` and none of them is loaded. The run and the status agree (probe and unit test). Same caveat as 012: see 017. |
| PR-PKG01-014 MINOR | VERIFIED_CLOSED | New negative tests through `load_shipped`/`publish_shipped`: `LOAD_ERROR` with a rollback after a write, `DEPENDENCY_ORDER`, the outer exception, dependants asserted unpublished and logged, and the flags. The RESULT_r2 point 5 wording is corrected in place. One detail of the "fails on round 2" claim is inaccurate (see the validation table and 019). No test covers dependants of a `FILE_UNREADABLE` or `DUPLICATE_VERSION` package, which is why 017 was missed. |
| PR-PKG01-015 OBS | VERIFIED_CLOSED | A dependant already published with the same hash is reported `ALREADY_PUBLISHED`. Otherwise the message is reworded to "not checked or published: requires …". The test fails on round 2 and passes on head. |
| PR-PKG01-016 OBS | VERIFIED_CLOSED | A missing or empty directory gives `NO_SHIPPED_PACKAGES`, so the status is not complete. Unit test passes. |

## New findings

| ID | Severity | Location | Finding | Correction |
|---|---|---|---|---|
| PR-PKG01-017 | MAJOR (regression) | `shipped.read_directory` / `publish_shipped` (the `failed` set) | A file that `read_directory` rejects with a known id@version (`FILE_UNREADABLE` for non-canonical content, or `DUPLICATE_VERSION`) is dropped before `_ordered`, and its ref is never added to `failed`. `_ordered` ignores requirements that are not in the directory, so its dependants are published normally. If an older copy of the package is already published, they are published against that older content. This breaks the rule in the module docstring. The probe on head published 4 dependants of `vocab.porttypes`; round 2 withheld them (via `LOAD_ERROR` or `PACKAGE_IMMUTABLE`). | Return the refs of rejected files that have a known id@version, and seed `failed` with them before the loop. The dependants are then `DEPENDENCY_NOT_LOADED` (or `ALREADY_PUBLISHED` under the 015 rule). Add DB tests for a duplicate and a non-canonical `vocab.porttypes` with an older copy pre-published, and assert that the dependants are unpublished. |
| PR-PKG01-018 | MAJOR | `tests/db/test_shipped.py` | The diff deletes `test_api_lists_the_packages_with_their_fixture_flag` and `test_another_tenant_does_not_see_the_packages`, and RESULT_r3 does not mention it. No other test calls `GET /packages` for its items. The packet acceptance line "lists them with label and `fixture: true`; another tenant does not see them; pages are stable" is now covered only in part, by the CI smoke count. Tenant isolation, page stability and `shipped_complete: true` have no test. The test count "+6 DB" is also wrong: the net change is +3 DB tests (5 new, 2 removed) and +3 no-database tests. | Restore both tests and correct the RESULT counts. |
| PR-PKG01-019 | OBSERVATION | RESULT_r3, self-check point 3; `test_a_non_canonical_changed_file_…` | The claim "012 fails on round-2 code (500 from GET /packages)" is wrong about why it fails. On round 2 the test fails because `shipped_complete` is True: its `SHIPPED_DIR` monkeypatch only takes effect through the new catalogue default. The 500 itself is real (direct probe). | Reword the claim. |
| PR-PKG01-020 | OBSERVATION | `publish_shipped`, the 015 branch | The new `_published_hash` read in the dependency-missing branch is outside the per-package `try`. A database error there escapes `publish_shipped`. `load_shipped`'s outer handler catches it, but the CLI would stop with a traceback and lose the per-package reports. | Move the read inside the guarded block. |
