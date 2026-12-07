# PKG-01 — Result, round 2 (rework after the independent review)

| Field | Value |
|---|---|
| Branch | `task/PKG-01` @ `a9a3402` (round 1 `ea4b139`); base `main` 67eaa02 |
| Review | `PREREVIEW_claude_r1.md`: REWORK (1 CRITICAL, 1 MAJOR, 4 MINOR, 5 OBSERVATION) — all eleven addressed below |
| Owner answers | `DECISIONS.md`: "Start, but show a warning" (start-up rule, PR-PKG01-004); **N-110 APPROVED** |
| Tests (exact CI command `pytest -q`, local PostgreSQL 16) | **1801 passed** |
| CI on `a9a3402` | run 47867272555 **success**: job `test` 1534 passed, 267 skipped (GD-01 spike tests that need the optional extra; the next step of the same job installs it and runs them: 785 passed); job `stack` success — smoke "6 knowledge packages loaded, all marked FIXTURE", "smoke: PASS"; the reload command in the container printed six `ALREADY_PUBLISHED` |

## Findings and what was done

| Finding | Done | Where / proof |
|---|---|---|
| PR-PKG01-001 CRITICAL import | `from .api_support import …`; full suite run with plain `pytest -q`; sweep: no other `from tests.` import in `tests/` | `tests/db/test_shipped.py`; CI run above |
| PR-PKG01-002 MAJOR self-check, checklist, CI id | Both sections below; CI run cited above | this file |
| PR-PKG01-003 MINOR visibility | `publish_shipped` reports each package as it is decided (`report` callback) and returns `ShippedRun(results, problems)` instead of raising; problem messages include the loader's `details.problems`; the CLI prints every line and exits 1 when incomplete; `/health` `packages_complete` and `GET /packages` `shipped_complete` + `shipped_problems` (computed from the database and the shipped files on each request, so a later reload clears them) | `shipped.py`, `catalogue.py`, `routes/packages.py`, `routes/system.py`, `models.py`; tests `test_changed_content_…`, `test_a_requirement_outside_…`, `test_start_up_reports_…` |
| PR-PKG01-004 MINOR start-up policy | Put to the owner: **"Start, but show a warning"**. Applied to every failure type: refused package (PortError), damaged file / no package-version (FILE_UNREADABLE), malformed `requires` or cycle (DEPENDENCY_ORDER), dependency failed in this run (DEPENDENCY_NOT_LOADED), any other error per package (LOAD_ERROR, transaction rolled back), and an error outside the per-package loop in `load_shipped`. Health status stays `ok` (the stack is usable), `packages_complete` is false | `shipped.py`, `deploy.py`; `test_start_up_reports_every_kind_of_failure_and_does_not_stop` |
| PR-PKG01-005 MINOR tests | Fresh tenant with an edited copy of `vocab.porttypes@1.1.0` pre-published: asserts its dependants (computed from `requires`, non-empty) are not published and every independent package is; missing-dependency case asserts PACKAGE_SCHEMA_INVALID naming `vocab.porttypes`; `load_shipped(directory=…)` replaces the monkeypatch; cycle and malformed-file cases in the no-database tests | `tests/db/test_shipped.py`, `tests/contracts/test_shipped_packages.py` |
| PR-PKG01-006 MINOR hash | Compares the stored `content_hash` with `sha256_hex(pkg)`, the value `publish_package` stores (loader `package_hashes`); no dependency reads | `shipped.py` |
| PR-PKG01-007 OBS PROPOSED marker | Owner approved N-110: route map and OpenAPI summary say "APPROVED owner 2026-12-07" | `tests/api/test_api_contract.py`, `routes/packages.py`, OpenAPI file |
| PR-PKG01-008 OBS case | `is_fixture` is case-insensitive (the safe direction); structured provenance left to the library work (OD-LIB-1) | `shipped.py`; unit test |
| PR-PKG01-009 OBS catalogue | Label read with `content->>'label'`; smoke counts TENANT rows. TENANT + SYSTEM duplicates of one id@version: **not changed** — no SYSTEM packages exist in a local install today; recorded for UI-01 / OD-LIB-1 | `catalogue.py`, `smoke_stack.py` |
| PR-PKG01-010 OBS CLI never run | CI `stack` runs `docker compose exec -T app python -m peep.knowledge.shipped` and expects six `ALREADY_PUBLISHED` (passed) | `.github/workflows/ci.yml` |
| PR-PKG01-011 OBS packet approval | Header records the owner's card as the approval | `TASK_PACKET.md` |

## Requirement checklist (packet rev 0.2)

| Packet item | File | Test |
|---|---|---|
| Scope 1 publish step, order, ALREADY_PUBLISHED / PACKAGE_IMMUTABLE, CLI | `src/peep/knowledge/shipped.py` | `test_fresh_install_…`, `test_rerun_…`, `test_packages_published_by_the_old_test_setup_…`, `test_changed_content_…`; CI reload step |
| Scope 2 prepare loads; owner start-up rule | `src/peep/db/deploy.py` | `test_prepare_publishes_…` (twice), `test_start_up_reports_every_kind_of_failure_…`; CI smoke |
| Scope 3 image | `Dockerfile`, `.dockerignore` | CI `stack` (COPY step, six packages) |
| Scope 4 `GET /packages` N-110 with label, fixture, incomplete flag | `catalogue.py`, `routes/packages.py`, `models.py`, OpenAPI | `test_api_lists_…`, `test_another_tenant_…`, `test_changed_content_…`; route map |
| Scope 5 guide, CI smoke | `docs/install/WINDOWS_DOCKER_DESKTOP.md`, `tools/install/smoke_stack.py` | CI `stack` |
| Acceptance: damaged file and outside dependency reported by name | `shipped.py` | `test_unreadable_files_…`, `test_a_requirement_outside_…`, `test_start_up_…` |
| Gaps | none in scope. Out of scope and stated: UI warning banner and design-level FIXTURE flag (UI-01); SYSTEM-scope loading (OD-LIB-1) | — |

## Author self-check (owner decision 2026-12-05, mandatory)

1. **Requirements against source.** Each packet item traces to CL-07b OQ-4 ("The installer publishes the packages shipped
   with PEEP; a command-line tool reloads them after updates") and the PKG-01 cards ("Each package keeps its FIXTURE label,
   the API and UI show it…"; "PEEP starts with the packages that did load. The health check and the package list say
   'packages incomplete'…"). The one requirement that could not be decided by the author (start-up policy) was put to
   the owner before this round. "The UI shows it / warning banner" is UI-01 work; the API fields it needs are here.
2. **Claims checked line by line.** Every row above was re-read against the diff `ea4b139..a9a3402`; the test count is
   from plain `pytest -q`; the CI facts are from the job logs of run 47867272555.
3. **Real public paths.** The tests use `publish_shipped` and `deploy.prepare` / `load_shipped` against PostgreSQL and the
   API through the TestClient with a real session; CI runs the container. The rework tests fail on the round-1 code:
   round-1 `publish_shipped` raised on the first refusal (so `test_changed_content_…` and `test_start_up_…` fail), had no
   `shipped_complete` / `packages_complete` fields, and printed only the message count for a missing dependency.
4. **Owner decisions word for word.** "Start, but show a warning" — start with what loaded; health check and package list
   say incomplete (`packages_complete`, `shipped_complete`); UI banner in UI-01. N-110 recorded APPROVED in DECISIONS,
   route map and OpenAPI summary. FIXTURE: each package keeps its label; nothing in any package file was changed.
5. **Sweep per defect class.** Absolute `tests.` imports: none left. Failures that escape the start-up rule: the load path
   catches and reports the types listed under 004. *Corrected in round 3:* this did not hold for the status path or for
   duplicate files (PR-PKG01-012, -013); see `RESULT_r3.md`. Other callers of the old
   `publish_shipped` list return / `is_fixture(dict)`: only `deploy.py`, `catalogue.py` and tests — all updated.

## NEW item

| ID | Item | Status |
|---|---|---|
| N-110 | `GET /api/v1/packages`: packages the tenant can use with `label`, `fixture`; plus `shipped_complete` and `shipped_problems` (owner rule "Start, but show a warning"). `/health` gains `packages_complete` (extends N-101). | **APPROVED** (owner, 2026-12-07) |
