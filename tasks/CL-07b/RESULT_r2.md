# Result report — CL-07b + DEP-01 — round 2 (answer to `PREREVIEW_claude_r1.md` and the owner's answers)

| Field | Value |
|---|---|
| Author | Claude (Opus 5.5), 2026-12-07 |
| Branch / commit | `task/CL-07b` / `f8c4f07` (fixes); this report is the next commit. `main` is unchanged since `cf877d9`, which is already merged into the branch. |
| Pre-review r1 verdict | ACCEPT_WITH_OBSERVATIONS (4 MINOR, 8 OBSERVATION); committed verbatim as `PREREVIEW_claude_r1.md` |
| Owner answers | `tasks/CL-07b/DECISIONS.md` (question cards, 2026-12-07): OQ-1 in UI-01; OQ-4 a small task before UI-01; **OQ-8 add 401 UNAUTHENTICATED** (done here); **N-97…N-109 APPROVED** (owner, 2026-12-07; this covers OQ-6 / N-103); OQ-2/3/5/7/9 "Accept the agent's handling" |
| CI | GitHub Actions run **47689610007** on `f8c4f07`: success. Job `test`: ruff "All checks passed!", `openapi: up to date`, **913 passed**. Job `stack`: compose up with healthchecks, smoke "PASS" (401 without a session, 401 with a wrong key, ticket 201, sign-in, project create, reused link 401, ticket shown as `<redacted>`), bind-address check "PASS". Local: 913 passed; local smoke against `python -m peep.api --prepare` passed, and `/api/v1/docs` gives 404. |

## 1. Owner answers applied

| Answer | What changed | Evidence |
|---|---|---|
| OQ-8 "Add 401 UNAUTHENTICATED" | New catalogue code `UNAUTHENTICATED` (401, MOD-01, source "CL-07b r2 (NEW, APPROVED owner 2026-12-07, OQ-8)"). Raised for a missing, unknown or expired session; a missing, unknown, reused or expired ticket; a wrong install key; no hash configured. `FORBIDDEN` (403) stays for requests that are not allowed at all: a Host that is not loopback, or a write from another origin. Catalogue 0.3.6-draft. | `src/peep/api/identity.py`; `tests/db/test_api.py` (session, ticket, expiry, no-hash tests now assert 401); `test_every_guarded_route_is_unauthenticated_without_a_session`; smoke script; install guide §4; OpenAPI file regenerated |
| N-97…N-109 "Approve all 13" | Recorded APPROVED in `DECISIONS.md`. The `source` of the three N-105 catalogue codes now reads "CL-07b (NEW, APPROVED owner 2026-12-07, N-105)" (`http_mapping` stays `NEW`, as the catalogue schema requires). The app's description no longer says the routes await approval. | `contracts/errors/error_codes.json`; `src/peep/api/app.py` |
| OQ-1, OQ-4, OQ-2/3/5/7/9 | Recorded only; no code change in this branch (OQ-1, OQ-2 and OQ-9 in UI-01; OQ-4 a task before UI-01; OQ-3 in S3; OQ-5 exceptions accepted; OQ-7 with OI-041) | `DECISIONS.md` |

## 2. Responses to the pre-review findings

| Finding | Response | Fix / justification |
|---|---|---|
| PR-CL07B-001 MINOR (built-in docs and openapi routes open; CDN script) | ACCEPTED | FastAPI's `openapi_url`, `docs_url`, `redoc_url` and the OAuth redirect are off. The CDN page is gone and is not self-hosted (coordinator's preference). The schema is served by `GET /api/v1/openapi.json` behind Host + session, listed in `ROUTE_MAP`. The route test now walks `app.routes`, including FastAPI's included-router wrappers, and compares that set with `ROUTE_MAP` and with the schema. `test_builtin_docs_routes_are_off` checks `/api/v1/docs`, `/docs`, `/redoc`, `/docs/oauth2-redirect` and `/openapi.json` give 404, and the guarded schema refuses a foreign Host. The guide points to the repository's OpenAPI file. |
| PR-CL07B-002 MINOR (loose Host parser) | ACCEPTED | `is_loopback_host`: `^(127\.0\.0\.1\|localhost\|\[::1\])(:\d{1,5})?$`, case-insensitive, port 1–65535. `test_loopback_host_is_parsed_strictly` has 20 cases, including the reviewer's `127.0.0.1:8080@evil`, `[::1]evil` and `127.0.0.1:99999` (all refused), plus `:0`, an empty port, two ports and bare `::1`. |
| PR-CL07B-003 MINOR (no-session test covers 3 routes) | ACCEPTED | `test_every_guarded_route_is_unauthenticated_without_a_session` covers every route in `ROUTE_MAP` except health, ticket and login: 26 routes, with no cookie and with a forged cookie (52 cases). Each must answer 401 UNAUTHENTICATED with an invalid body, so identity is checked before validation. A route added later without the session dependency fails this test, because `ROUTE_MAP` must equal the routes the app serves. |
| PR-CL07B-004 MINOR (`-Force` reinstall vs. existing volume) | ACCEPTED (refuse) | `install.ps1` refuses while `<folder>_pgdata` exists. Its message tells the owner to back up first and says `docker compose down -v` deletes all PEEP data. `new_env.py --force` prints the same warning. Guide §2 explains why. The PowerShell part is not run on Windows. |
| PR-CL07B-005 OBSERVATION (CSRF from another 127.0.0.1 port) | ACCEPTED (fixed) | Middleware: for every method other than GET, HEAD or OPTIONS, refuse with 403 FORBIDDEN when `Origin` is present and is not `http://<the request's Host>`, or, when there is no Origin, when `Sec-Fetch-Site` is present and is neither `same-origin` nor `none`. Clients that send neither header (launcher, smoke script, curl) pass. `test_unsafe_methods_need_this_origin` has 10 cases: 6 refused, 4 passed, and safe methods are not checked. |
| PR-CL07B-006 OBSERVATION (superuser DSN in the app's environment, N-109) | DEFERRED (follow-up) | Proposed follow-up: a one-shot `migrate` service in compose runs `--prepare`, so `app` gets only the `peep_app` DSN. Owner: decides when; suggested gate: before UI-01 is merged. N-109 is approved as disclosed. |
| PR-CL07B-007 OBSERVATION (launcher) | ACCEPTED | `peep-launch.ps1` refuses a `-BaseUrl` that is not `http` to 127.0.0.1, localhost or [::1]; shows a message box (`WScript.Shell.Popup`) on any error, also with the hidden window; and carries a logging note. The guide's "Known limits" names PowerShell module or script-block logging. Not run on Windows. |
| PR-CL07B-008 OBSERVATION (ticket in the CI log) | ACCEPTED | The smoke script prints `ticket=<redacted>` (visible in run 47689610007). |
| PR-CL07B-009 OBSERVATION (can uid 10001 read the secret on Docker Desktop?) | ACCEPTED (documented) | PT-01 and PT-02 now name "the launcher signs in" as the proof. Guide §4 gives the symptoms ("401 … no install key is configured" = the container cannot read the hash file; "does not match" = key and hash come from different installs) and says to check `docker compose logs app`. |
| PR-CL07B-010 OBSERVATION (56/50 counts from the instantiate result only) | NOTED | As the reviewer says, RESULT_r1 states this. A separate count of terminals and memberships needs the read operations that come in UI-01 (OQ-9). |
| PR-CL07B-011 OBSERVATION (workspace reads `platform.organisation`, writes `platform.audit_event`) | NOTED | Allowed by the 0001 grants and follows `peep.revision`. To be put in the module-boundary register when an identity port exists (with multi-user mode, OI-041). |
| PR-CL07B-012 OBSERVATION (override compose files) | ACCEPTED | The compose test checks every `docker-compose*.yml`/`.yaml` and `compose*.yml`/`.yaml` in the repository root. The guide's "Known limits" says a local override file must also publish on 127.0.0.1, and that `check_bind_addresses.sh` checks the running stack. |

## 3. Follow-ups (not in this branch)

- OQ-4: an install step publishes the knowledge packages shipped with PEEP, plus a command-line tool to reload them. Small task before UI-01. It also lets PT-03 and the CI stack job run the F.11 flow against the container.
- OQ-1 (revision version + If-Match) and OQ-2/OQ-9 (idempotency on the other writes; revision and parameter reads): UI-01.
- PR-CL07B-006: one-shot `migrate` service, so the superuser DSN leaves the app container.

## 4. Author self-check (tasks/README.md)

1. **Requirements vs source text.** Each finding was traced to its location and fixed as the reviewer or coordinator
   proposed (§2). The owner's answers are quoted word for word in `DECISIONS.md` and applied as worded (§1). Nothing
   that cannot be met was turned into a gap: 006, 010 and 011 are a deferred follow-up and notes, as the coordinator
   asked.
2. **Claims vs code.** The counts in §2 were checked against the test files: 27 guarded routes × 2 = 54 cases; 20 Host
   cases; 10 origin cases. The run id, 913 and the smoke lines were read from the CI job logs.
3. **Tests through the real path.** The new tests use the FastAPI test client on the real app. Sign-in in the
   no-database tests uses the real ticket flow (the identity is in memory). The DB tests use PostgreSQL as `peep_app`.
   Each fix has a test that fails without it: before the fix, the reviewer's three Host strings were accepted, 401 was
   403, the docs routes answered 200, and a foreign Origin passed.
4. **Owner decisions word for word.** OQ-8 (401 = sign in again, 403 = not allowed, one new code), N-97…N-109
   approved, the deferrals of OQ-1/2/3/4/5/7/9 as quoted.
5. **Sweeps.** (a) 403 → 401: every `FORBIDDEN` in `src/peep/api`, the tests, the smoke script and the guide was
   reviewed. The ones left in `src/peep/api` and `peep.identity` are deliberate: Host check, origin check, and identity bootstrap re-binding; the S1 uses in `structure.py` and `loader.py` are authorisation refusals and stay 403 (`grep -rn
   FORBIDDEN src tests tools docs/install`). (b) Unguarded routes: the route walk covers every route the app serves,
   including built-ins and any future `include_in_schema=False` route. (c) Exposed publications: every compose file in
   the repository root. (d) Secrets in logs: the ticket is redacted in the smoke output; the access log was already off.
