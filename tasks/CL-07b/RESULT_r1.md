# Result report — CL-07b + DEP-01 (REST API and local stack) — round 1

Fields follow the EWO author-report contract (tasks/templates/RESULT_TEMPLATE.md). Reports are claims; the evidence is
the files, tests and CI runs named below.

| Field | Value |
|---|---|
| Task ID | CL-07b (REST API) + DEP-01 (local stack), tasks 1 and 2 of `tasks/S2-entry/S2_PLAN_AND_PACKET.md` (revision 0.2, APPROVED by the owner 2026-12-06). UI-01 is not in this task. |
| Round | 1 |
| Branch / head commit | `task/CL-07b`, stacked on `task/S2-entry` (now merged into `main`, PR #18; `main` is merged into this branch). Head of the work: `078bbe5`; this report is the next commit. |
| status | COMPLETED for the scope below, with owner questions OQ-1…OQ-9 (§6) |
| CI result on head commit | GitHub Actions run **47686538213** on `078bbe5`: success. Job `test`: ruff "All checks passed!", `python -m peep.api.openapi --check` "up to date", **832 passed**. Job `stack` (Linux runner): `docker compose up -d --build --wait db app`, smoke "PASS", bind-address check "PASS". Earlier green runs on this branch: 47654539040 (`b5ca9de`), 47655581902 (`232c7bf`). Local: 832 passed. |

## 1. Summary

A REST API v1 under `/api/v1` over the S1 services (FastAPI, R.2), a workspace service for `ws.*`, the local sign-in
the owner chose ("Install key + launcher", DR-051 item 4), the N.7 error model over HTTP, an OpenAPI 3.1 file with a
contract test, and the local stack: Dockerfile, the `app` service in `docker-compose.yml` (every published port bound to
127.0.0.1), install scripts for Windows, an install guide with the PT-01…PT-09 checklist, and a CI job that runs the
stack on a clean Linux runner.

Nothing was run on Windows. The PowerShell scripts (`tools/install/windows/*.ps1`) were written in a Linux workspace and
were **not tested on Windows**; the owner's PT checks are the only proof for them. No PT check is claimed as passed.

## 2. files_changed_claimed

| Path | Change |
|---|---|
| `src/peep/workspace/ports.py`, `service.py` | NEW. MOD-02 port and service: create/get/list projects, products, variants (role `peep_ws`; grants already in 0001, so no migration 0009 was needed); audit event per create |
| `src/peep/identity/local.py` | NEW. `LocalIdentityConfig`, `Principal`, `bootstrap` (tenant, organisation, user_account LOCAL_SINGLE_USER, idempotent, refuses re-binding), `check_installed` |
| `src/peep/api/` | NEW. `app.py` (factory, handlers, correlation id), `settings.py` (env, bind rule), `identity.py` (install-key hash, tickets, sessions, Host check), `errors.py` (N.7 Problem Details), `deps.py` (session, connection, CallContext, cursor pagination), `models.py`, `routes/{workspace,revisions,structure,parameters,system}.py`, `openapi.py` (write/check the file), `__main__.py` |
| `src/peep/db/deploy.py` | NEW. Container start: wait, `alembic upgrade head`, `ALTER ROLE peep_app LOGIN PASSWORD`, identity bootstrap |
| `src/peep/design_model/ports.py`, `src/peep/parameters/service.py` | ADDITIVE: `ParameterWrite` and `set_parameters` (batch upsert in one transaction, same `_write` as `set_parameter`). Existing operations unchanged (N-103, OQ-6) |
| `contracts/errors/error_codes.json` | 3 NEW codes (N-105); catalogue version 0.3.5-draft |
| `contracts/openapi/peep-api.v1.json` | NEW. Generated from the app (OpenAPI 3.1.0, 26 paths, 29 operations) |
| `docker-compose.yml`, `Dockerfile`, `.dockerignore`, `.gitignore` | `app` service; db and app published on 127.0.0.1 only; MinIO removed (N-108); values from `.env`, install-key hash as a Docker secret |
| `tools/install/new_env.py`, `smoke_stack.py`, `check_bind_addresses.sh`, `windows/install.ps1`, `windows/peep-launch.ps1`, `windows/pt09-listeners.ps1` | NEW. Install configuration (Linux/CI and Windows), smoke test, bind-address check, launcher, local listener check |
| `docs/install/WINDOWS_DOCKER_DESKTOP.md` | NEW. Install guide, known limits, PT-01…PT-09 checklist |
| `.github/workflows/ci.yml` | ruff also on `tools`; OpenAPI check; new job `stack` |
| `pyproject.toml`, `README.md` | `fastapi`, `uvicorn`; dev `httpx`, `pyyaml`; quick start runs `new_env.py` |
| `tests/db/test_api.py`, `tests/db/api_support.py`, `tests/api/test_api_contract.py`, `tests/contracts/test_catalogue_and_ports.py` | NEW API tests (25 + 15 functions, 52 collected test cases); workspace port added to the port/catalogue sweep |

## 3. Requirement checklist (packet §4, revision 0.2)

| # | Criterion (source text, summarised) | Implementing file(s) | Test(s) | Met? |
|---|---|---|---|---|
| 1 | Every route maps to an N.2 row or a NEW item; routes call services/ports only; a sweep fails on SQL from `peep.api` | `src/peep/api/routes/*.py` | `test_every_route_maps_to_n2_or_a_new_item` (route set from the schema = `ROUTE_MAP`, and no `include_in_schema` anywhere); `test_api_package_contains_no_sql` + `test_sql_sweep_catches_planted_sql` (5 planted samples are caught) | Yes |
| 2 | HTTP tests against PostgreSQL: project → product → variant → draft → instantiate 2L → bind → parameters → submit → WORKING freeze → lockfile verify; F.11 counts 10/56/5+12/50/8 through the API | all routes | `test_full_flow_project_to_working_freeze_and_lockfile_verify`: counts equal the oracle and (10, 56, 5, 12, 50) with 8 stage ports; read back by the idempotent replay of `POST stages` and by paging `GET elements` (11 objects incl. `sys`, 17 nets); freeze P1–P6, verify all OK, copy to a new draft | Yes |
| 3 | One negative test per route class (validation, not found, wrong state, frozen write, cross-tenant id) with the catalogue code in the N.7 body | `errors.py` | `test_validation_errors_…`, `test_not_found`, `test_wrong_state_is_illegal_transition`, `test_frozen_revision_refuses_writes`, `test_in_review_revision_refuses_content_writes`, `test_cross_tenant_ids_are_not_found`, `test_service_rule_errors_…`, `test_duplicate_code_is_resource_exists`, `test_freeze_refusal_lists_failed_preconditions`; every one asserts the Problem Details shape (`problem()` helper) | Yes |
| 4 | `contracts/openapi/peep-api.v1.json` equals the served schema | `openapi.py` | `test_openapi_file_equals_the_served_schema`; CI step `python -m peep.api.openapi --check` | Yes |
| 5 | Every published port bound to 127.0.0.1 or not published (app 127.0.0.1:8080, PostgreSQL, others; MinIO dropped or unpublished); app listens on 0.0.0.0 in its container; config test parses compose; a connection to the host's non-loopback address is refused; PT-09 stays the owner's | `docker-compose.yml`, `settings.py` | `test_compose_publishes_every_port_on_127_0_0_1_only`, `test_compose_check_rejects_exposed_publications` (6 bad forms incl. long syntax and host networking), `test_bind_host_is_loopback_only_outside_the_container`, `test_settings_from_env_…`; CI `check_bind_addresses.sh`: bindings `127.0.0.1:8080`, `127.0.0.1:5432`; gateway connection to 8080 and 5432 refused, control port on 0.0.0.0 reachable (run 47686538213) | Yes (PT-09 not run: owner) |
| 6 | Local credential (DR-051): no valid session → FORBIDDEN; one-time link works once, expires, refused on reuse; key compared in constant time, never logged or returned; cookie HttpOnly + SameSite=Strict; launcher/DPAPI documented, proved only by PT checks; passkey in UI-01 | `api/identity.py`, `routes/system.py`, `windows/*.ps1` | `test_requests_without_a_session_are_refused`, `test_one_time_link_sets_a_strict_httponly_host_only_session_cookie`, `test_ticket_is_one_time_expires_and_needs_the_install_key`, `test_session_expires`, `test_no_install_key_hash_refuses_every_sign_in`, `test_non_loopback_host_header_is_refused`, `test_install_key_hash_formula_is_pinned_across_python_and_powershell`, `test_bad_or_missing_hash_refuses_and_tickets_are_one_time`; CI smoke | Yes (Windows parts unverified) |
| 7 | UI-01 | — | — | Not in this task |
| 8 | Install guide on a clean image in CI as far as possible (compose up, health, F.11 counts through the API); Windows steps listed; PT-03 pending until S2-RUN | `docs/install/…`, `ci.yml` job `stack`, `smoke_stack.py` | CI job `stack` green (compose up with healthchecks, health 200, refusal, sign-in, create project). The F.11 counts through the API run in job `test` against PostgreSQL via the test client, not against the container (OQ-4: the container has no packages) | Partly — see OQ-4 |
| 9 | `PEEP_REQUIRE_DB=1 pytest -q` and ruff in CI | `ci.yml` | run 47686538213 | Yes (UI part: UI-01) |
| 10 | Requirement checklist and 5-point self-check | this file | — | Yes |
| 11 | N.2 conventions, each with a positive and a negative test | see §4 | see §4 | Partly — ETag/If-Match not implementable with the S1 services (OQ-1) |

### Further rules from the task instructions

| Rule | Where | Test / evidence |
|---|---|---|
| Colon action routes exactly as N.2 | `routes/revisions.py` | `test_colon_action_routes_resolve_exactly_as_n2` (`/revisions/{id}/submit` is 404) |
| One transaction per request | each route calls one service operation; services open one `unit_of_work` per call | Exceptions put to the owner: OQ-5 (create_draft pre-check; verify_lockfile's own scratch transaction) |
| Tenant from the local identity | `deps.session` → `Principal.tenant_id` from settings | `test_cross_tenant_ids_are_not_found` (two installs, one database) |
| Every PortError mapped | `errors.problem` | `test_every_emitted_code_maps_to_its_catalogue_status` (every code the code sweep finds in `src` and migrations: REQUEST codes → their status; other surfaces → 500 INTERNAL_ERROR without detail); `test_uncatalogued_code_…`; `test_unexpected_exception_is_internal_error_without_trace` |
| UNKNOWN never defaulted | parameters route passes no value; service rules | `test_unknown_value_is_written_without_a_value` (needs its reason: STATUS_NOT_PERMITTED otherwise) |
| FIXTURE data only | `tests/db/api_support.py`, fixtures from `packages/fixtures` | names, keys and passwords in tests are labelled FIXTURE |
| Never commit secrets | `.gitignore` (`.env`, `secrets/`); compose reads `.env` | `git ls-files` holds no `.env` or `secrets/`; the only password in the repository is the labelled FIXTURE password of the throwaway test database |

### N.2 rows

| N.2 row | Route(s) served | Test |
|---|---|---|
| `POST /projects`, `POST /products`, `POST /products/{id}/variants` | as N.2 | full flow; not-found; cross-tenant; RESOURCE_EXISTS |
| `POST /variants/{id}/revisions` (optional `parent_revision_id`) | as N.2 | full flow (plain and with parent) |
| `POST /revisions/{id}:submit`, `:return`, `:reject`, `:freeze` | as N.2 | full flow; `test_return_and_reject_lifecycle`; wrong state; freeze refusal |
| `GET /revisions/{id}/lockfile`, `POST /revisions/{id}/lockfile:verify` | as N.2 | full flow; header removed on return |
| `POST /revisions/{id}/stages`, `POST /revisions/{id}/port-bindings` | as N.2 (bindings take port ids, N-106) | full flow; BINDING_EXISTS; idempotency |
| `GET /revisions/{id}/elements?path=…` | as N.2; without `path` lists bindables (paged) | full flow; PATH_NOT_FOUND |
| `PUT /revisions/{id}/parameters` | as N.2, one transaction (N-103) | full flow; batch rollback with `values[1]` |
| `POST /revisions/{id}/envelopes` | as N.2 | — (route served; no test through HTTP: see self-check 3) |
| `POST /envelopes/{id}:generate` | **not served** | OQ-3 |
| Requirements, analyses, impact preview, runs, components, BOM, schematic, firmware, simulation, verification, release records, jobs, approvals | not in this packet (S2 tasks 4–7 and later) | — |

## 4. N.2 conventions (criterion 11)

| Convention (N.2) | Implemented | Positive test | Negative test |
|---|---|---|---|
| Base path `/api/v1` | Yes | every API test | `test_base_path_is_api_v1` (`/projects`, `/api/v2/projects` → 404 RESOURCE_NOT_FOUND) |
| `ETag` / `If-Match`, 409 `REVISION_CONFLICT` on revision writes | **No** — the S1 services have no revision token, and the check must happen inside each write's own transaction | — | — (OQ-1) |
| `Idempotency-Key` | On `POST …/stages` and `POST …:freeze` (required; the services store and replay); other mutations: OQ-2 | stages replay returns the stored result; freeze replay returns the same evaluation | `test_idempotency_key_reused_with_another_body_is_422`; missing header → 422 REQ_SCHEMA_INVALID; freeze key reused for RELEASE → 403 APPROVAL_POLICY_VIOLATION (GC-06 is checked before the stored result, PR-S1-006) |
| RFC 9457 Problem Details with `code`, `correlation_id`, `field_errors` | Yes, `application/problem+json`; plus `retryable`, `user_message` (catalogue template), `details`, `element_path` (N-105) | — | every negative test asserts the shape and that `X-Correlation-ID` equals the body's `correlation_id` |
| Cursor pagination (`next_cursor`), stable sort | Yes on list routes (projects, products, variants, elements) | `test_lists_page_with_cursor`; elements paged in the full flow | bad cursor and `limit=0` → 422 REQ_SCHEMA_INVALID |
| Quantities as `{"value", "unit"}` | Yes in the parameter batch (`{"form": "SCALAR", "value": 415, "unit": "V"}`, INTERVAL `lo`/`hi`) | `test_quantities_are_value_and_unit` (0.415 kV accepted) | missing unit → UNIT_DIMENSION_MISMATCH; extra member → REQ_SCHEMA_INVALID; string value → REQ_SCHEMA_INVALID |
| Async 202 + `Location` | Not applicable: no S1 route creates a job | — | — |
| RFC 3339 timestamps | No route returns a timestamp yet | — | — |

## 5. NEW items (PROPOSED; for the owner's OK)

| ID | Item |
|---|---|
| N-97 | Read routes for the workspace, not in N.2 (which lists principal routes): `GET /projects`, `/projects/{id}`, `/products[?project_id]`, `/products/{id}`, `/products/{id}/variants`, `/variants/{id}`; with the port operations get/list |
| N-98 | `POST /revisions/{id}/system-root` → `create_system_root` (N-45): instantiation needs the `sys` object and N.2 has no route for it |
| N-99 | `POST /revisions/{id}/structure:validate` → `validate_structure`: P3 needs a current report before submit (N-76, PR-S1-016) |
| N-100 | `POST /revisions/{id}/contexts` → `create_context`: the DESIGN_WIDE context (GB-03) is needed before parameters; N.2 only has envelopes |
| N-101 | `GET /api/v1/health` (no session, Host check): `{status, database, identity_installed}`, 200 or 503; used by the compose healthcheck |
| N-102 | Sign-in mechanism details implementing DR-051 item 4: `POST /session:ticket` (launcher sends the key in the body), `GET /session:login?ticket=` (one-time, 120 s; sets `peep_session`: HttpOnly, SameSite=Strict, Path=/, no Domain; redirects to `/api/v1/session` until UI-01 serves `/`), `GET /session`, `POST /session:logout`; sessions in process memory, absolute expiry 12 h (`PEEP_SESSION_HOURS`), ended by a restart; every request must carry a loopback `Host` (DNS-rebinding guard); uvicorn access log off so tickets are not logged |
| N-103 | Additive port operation `ParameterService.set_parameters` (batch in one transaction; item index in the error). It changes no existing operation, but it is a change to an S1 module, which the packet says is reported first — OQ-6 |
| N-104 | `POST /variants/{id}/revisions` checks the variant through the workspace port first (own read transaction), so an unknown or other-tenant variant is 404 RESOURCE_NOT_FOUND instead of a foreign-key error (500) |
| N-105 | Error catalogue codes `RESOURCE_NOT_FOUND` 404, `RESOURCE_EXISTS` 409, `METHOD_NOT_ALLOWED` 405 (source "CL-07b (NEW)"); Problem `type` = `urn:peep:error:<CODE>` (N.2's `errors.peep` host is illustrative); extension members `retryable`, `user_message`, `details`, `element_path`; uncatalogued or non-REQUEST codes → 500 INTERNAL_ERROR |
| N-106 | Body details not fixed by N.2: parameter items need `lock_stage` (not in the N.2 example; never defaulted), `provenance.ref` maps to `source_ref`, `status` to `epistemic_status`; port bindings take `{port_a, port_b}` port ids (from `GET elements?path=`); `GET elements` without `path` lists `{id, kind}` (the port returns no paths); stage results use `stage_instance.schema.json` (`stage_to_json`) |
| N-107 | Pagination: opaque base64 cursor over the port's stable order (code, id) / (kind, id); `limit` default 50, max 200; paged in the API over the full port result (fine for one local user; a keyset query in the port later if lists grow) |
| N-108 | Local stack: MinIO removed from `docker-compose.yml` (V.5: local stack uses the filesystem object-store adapter; DR-042 PROPOSED, adapter not built); PostgreSQL still published on `127.0.0.1:5432` for development; install-key storage on the server side = one line `peep-key-v1$<salt hex>$<HMAC-SHA-256(salt, key) hex>` as a Docker secret (PR-S2E-106). Choice justified: the key has 256 random bits, so a slow hash adds nothing; the salt keeps installs apart. This is beyond V.5 (V.5 names a DPAPI file mounted into containers, which a Linux container cannot decrypt) |
| N-109 | Container start (`python -m peep.api --prepare`): migrations with the database superuser of the `db` container, `peep_app` LOGIN password from `.env`, identity bootstrap; the app then runs as `peep_app` (module roles via SET LOCAL ROLE). The superuser password is therefore in the `app` container's environment |

## 6. Owner questions (never decided by the author)

| ID | Question | Options | Recommendation | Blocks |
|---|---|---|---|---|
| OQ-1 | N.2 `ETag`/`If-Match` with 409 REVISION_CONFLICT cannot be served: the S1 services have no revision token, and a correct check must run inside each write's transaction | (a) WP2 revision version counter bumped on every content write + an expected-token argument on every write port (S1 service change); (b) defer until multi-user mode (one local user cannot conflict with himself except in two browser tabs) | (b) for S2, (a) before multi-user | criterion 11 |
| OQ-2 | `Idempotency-Key` on the other mutations (create project/product/variant/draft, bind, transitions, contexts, envelopes, PUT parameters): no service support | (a) an idempotency table owned by WP2/MOD-15 with stored responses; (b) accept: N.2 requires the key for "job creation and retryable mutations"; PUT is idempotent by identity | (a) when jobs arrive (S2-RUN) | — |
| OQ-3 | `POST /envelopes/{id}:generate`: S1 has no context generator | (a) build with the envelope generator in S2-EVAL/S2-RUN; (b) drop from the S2 scope | (a) | — |
| OQ-4 | How do knowledge packages get into the local stack? N.2 has no publication route; the tests publish FIXTURE packages through the loader. Without packages the owner's stack cannot instantiate anything, and the CI `stack` job cannot run the F.11 flow against the container | (a) a CLI `python -m peep.knowledge.publish <file>` run with `docker compose exec`; (b) a NEW route; (c) SYSTEM packages loaded by the release process | (a) now, (c) later | criterion 8 (part), PT-03 |
| OQ-5 | "One transaction per request": `POST /variants/{id}/revisions` does a read pre-check first (N-104), and `lockfile:verify` uses the S1 service's own scratch transaction (rolled back by design) | accept, or change the S1 services | accept | — |
| OQ-6 | Approve the additive `set_parameters` port operation (N-103) | approve; or serve PUT non-atomically (violates one transaction per request) | approve | — |
| OQ-7 | Bootstrap writes no `platform.membership` row: no role codes exist yet (OI-041 deferred); V.4 says the one user holds all roles | accept until RBAC; or define role codes now | accept | — |
| OQ-8 | Refusal without a session is 403 FORBIDDEN (packet rev 0.2 says so; the catalogue has no 401 code) | keep; or add `UNAUTHENTICATED` 401 | keep | — |
| OQ-9 | UI-01 will need reads that no S1 service offers and N.2 does not list: revision state and list per variant, parameter values per context | add WP2/WP3 read port operations and NEW routes in UI-01 | yes, in UI-01 | UI-01 |

## 7. verification_performed

| Kind | What | Evidence |
|---|---|---|
| UNIT_TEST_RUN | Full suite with PostgreSQL 16 (`PEEP_REQUIRE_DB=1`) | local 832 passed; CI run 47686538213 job `test` 832 passed |
| BUILD | Docker image build and `docker compose up -d --build --wait db app` on a clean Linux runner | CI run 47686538213 job `stack` |
| UNIT_TEST_RUN | Smoke through HTTP against the running container: health, refusal, wrong key, ticket, one-time link, session, project create, link reuse refused | CI job `stack` ("smoke: PASS"); also run locally against `python -m peep.api --prepare` with PostgreSQL (no Docker images can be pulled in this workspace: Docker Hub is blocked by the proxy) |
| UNIT_TEST_RUN | Bind-address check with positive control | CI job `stack` ("bind-address check: PASS") |
| NONE | PowerShell scripts, DPAPI, Docker Desktop on Windows, PT-01…PT-09 | not executed by the author; owner's checklist in the install guide |

## 8. assumptions

- Docker Desktop's licence applies to the owner's firm only if he confirms it (install guide §0).
- `docker compose` reads single-quoted values in `.env` literally (used for `DOMAIN\user`); verified with bash sourcing and in CI only, not with Docker Desktop on Windows.

## 9. Not done

- UI-01 (separate task). PT-01…PT-09 (owner). PT-03 pending until S2-RUN. PT-05/PT-08 scripts: backup/restore and the object-store adapter do not exist yet.
- CI shows one warning: Starlette deprecates `httpx` for its test client in favour of `httpx2`; left as is (the test client still works).

## 10. Author self-check (tasks/README.md, mandatory)

1. **Requirements vs source text.** Each criterion of packet revision 0.2 §4 (criteria 1–6, 8–11) and each N.2 row of
   §3 is in the checklist above with its file and test. The ones that cannot be met are put to the owner as questions
   (OQ-1 ETag, OQ-3 generate, OQ-4 packages for criterion 8), not listed as gaps. DR-051 item 4 and PR-S2E-104/106 are
   implemented as worded in `DECISIONS.md` and the plan's §3 row.
2. **Claims vs code.** Every NEW item and route was checked against `ROUTE_MAP` (which the test compares with the served
   schema), the OpenAPI file and the code; the counts in §3 are the asserted values in `test_full_flow_…`.
3. **Tests through the real path.** API tests use the FastAPI test client, the real services and PostgreSQL as the
   `peep_app` login (the deployed role, enabled by `peep.db.deploy.enable_app_login`). Knowledge packages are published
   in the test setup through the loader (no route, OQ-4). The CI smoke runs against the built container. Fix proof: the
   P3 refusal test first passed a bound structure and was corrected after it failed (bindings refresh the report); the
   compose check is proved by six planted bad publications; the SQL sweep by five planted samples. `POST envelopes` has no
   HTTP test (the service is covered by `tests/db/test_parameters.py`) — noted here rather than claimed.
4. **Owner decisions word for word.** Q-2 colon routes (tested), Q-3 passkey left to UI-01, DR-051 item 4 (key in the
   Windows profile under DPAPI CurrentUser; shortcut opens a one-time link that sets a session; key not readable by other
   accounts on the Windows side; server keeps a hash only), RC-081 (OIDC only in OIDC mode: `PEEP_AUTH_MODE` accepts only
   LOCAL_SINGLE_USER), OD-TEN-1 licence wording, packet rev 0.2 criteria 5, 8 and 11 wording (bind-address check; F.11
   counts instead of worksheets; PT-03 pending).
5. **Sweeps.** (a) Exposed publications: every compose service checked, short and long syntax and host networking (test).
   (b) Secret material: settings and identity `repr` hide the hash; compose carries no plain key; access log off; the key
   is never returned (test asserts the ticket response does not contain it). (c) Database errors surfacing as 500 for
   unknown or other-tenant parents: create product, create variant, list variants, list products and create draft all
   check the parent through the workspace port first (tests in `test_not_found` and `test_cross_tenant_ids_are_not_found`).
   (d) Error mapping: all codes emitted anywhere in `src` and the migrations are mapped (test).
