# PKG-01 — Result, round 1

| Field | Value |
|---|---|
| Branch | `task/PKG-01` (from `main` 67eaa02) |
| Packet | `tasks/PKG-01/TASK_PACKET.md` |
| Owner answers | `tasks/PKG-01/DECISIONS.md` |
| Tests | `pytest -q` with PostgreSQL 16: **1799 passed** (new: `tests/db/test_shipped.py` 8, `tests/contracts/test_shipped_packages.py` 4; route map +1) |
| Not run by the author | The Docker image build and the CI `stack` job (no Docker daemon in the author's workspace): CI runs them |

## What changed

| Area | Change | Files |
|---|---|---|
| Publish step | `publish_shipped` (dependency order; ALREADY_PUBLISHED on same hash; PACKAGE_IMMUTABLE on other content); CLI `python -m peep.knowledge.shipped` | `src/peep/knowledge/shipped.py` |
| Install | `prepare` → `load_shipped` after the bootstrap; a refusal is logged (`packages: NOT LOADED …`) and the API still starts | `src/peep/db/deploy.py` |
| Image | packages copied into the image | `Dockerfile`, `.dockerignore` |
| Read route | `GET /api/v1/packages` (NEW N-110, PROPOSED) with `label` and `fixture`; service in the knowledge module (routes run no SQL) | `src/peep/knowledge/catalogue.py`, `src/peep/api/routes/packages.py`, `src/peep/api/models.py`, `src/peep/api/app.py`, `contracts/openapi/peep-api.v1.json` |
| Tests | fresh / rerun / pre-published / changed content / prepare twice / API flag and paging / other tenant / start-up refusal; order, cycle and flag rule without a database; route map | `tests/db/test_shipped.py`, `tests/contracts/test_shipped_packages.py`, `tests/api/test_api_contract.py` |
| CI smoke | six packages loaded, all `fixture: true` | `tools/install/smoke_stack.py` |
| Guide | FIXTURE note, log lines, reload command, start-up refusal | `docs/install/WINDOWS_DOCKER_DESKTOP.md` |

## NEW item

| ID | Item | Status |
|---|---|---|
| N-110 | `GET /api/v1/packages`: list of the knowledge packages the tenant can use (tenant's own and SYSTEM), each with `package_id`, `version`, `package_type`, `scope`, `content_hash`, `label`, `fixture`, `published_at`; cursor-paged (N.2 Pagination). N.2 has no package route; the UI needs it to show what is loaded and that it is FIXTURE. | PROPOSED (owner approval asked with the PR) |

## Facts and limits stated plainly

* All six shipped packages say FIXTURE in their label, so all are flagged `fixture: true`. The flag reads the label; it
  does not judge content.
* The packages are published as TENANT packages of the local tenant (as the S1 tests did), not as SYSTEM packages.
* The design-level FIXTURE flag is not built here (UI-01).
* `HASHES.json` in `packages/fixtures/` is not a package and is not loaded.
