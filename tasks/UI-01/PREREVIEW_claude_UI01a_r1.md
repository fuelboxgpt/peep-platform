# UI-01a: independent pre-review, round 1 (Claude)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work. This is a review only: nothing in the repository was edited, committed or pushed. |
| Date | 2026-12-08 |
| Branch / commit | `task/UI-01a` at `067788dcf50e8f7d90f0afd35ebbf247b2a8533b`. The diff reviewed is `d8b97bf..067788d`. While the review was running, the author pushed one more commit, `2b42c72` (a CI-only change to `.github/workflows/ci.yml`). I read it and checked its CI run; see PR-UI01A-001. |
| Inputs read | CLAUDE.md; tasks/UI-01/TASK_PACKET.md (rev 0.2, with the diff to it), DECISIONS.md, RESULT_UI01a_r1.md; tasks/CL-07b/DECISIONS.md (OQ-1, OQ-9); tasks/PKG-01/DECISIONS.md; docs/architecture/src/N_contracts.md §N.2 conventions and examples, N.7 table; docs/adr/DR-051.md; contracts/errors/error_codes.json (REVISION_CONFLICT); migrations/sql/0001 (TR-3 `tr3_mutability`, TR-4 `tr4_lifecycle`, grants), 0007, 0008, 0009; the full diff (53 files); the code it touches: src/peep/revision/{service,state_port,ports,lockfile}.py, design_model/structure.py, parameters/{service,configuration}.py, db/session.py, shared/context.py, api/{app,deps,models,settings}.py, api/routes/*, knowledge/{shipped,catalogue}.py; all ui/ sources and tests; ci.yml; Dockerfile; .dockerignore; install guide; smoke script; GitHub Actions runs 47907639129 (067788d) and 47908591978 (2b42c72) |
| Verdict | **ACCEPT_WITH_OBSERVATIONS** (no CRITICAL or MAJOR finding in the code. At 067788d the CI `stack` job was red; `2b42c72` fixes it and CI is now green, see PR-UI01A-001) |

## Validation run

| Command | Result |
|---|---|
| `find /tmp -maxdepth 1 -name '*:*'` | Printed nothing |
| `python3 -c "import peep; print(peep.__file__)"` with `PYTHONPATH=/tmp/rev-ui01a/src` | `/tmp/rev-ui01a/src/peep/__init__.py` (the clone is the code under test) |
| `PEEP_TEST_DSN=… PEEP_REQUIRE_DB=1 python3 -m pytest -q` (own PG 16 on port 5545) | **1566 passed, 267 skipped** in 140 s. Same as RESULT. |
| `PEEP_REQUIRE_DB=1 pytest -q tests/db/test_ui01a_api.py tests/api/test_ui_files.py` | 17 passed |
| The same two files, plain `pytest -q` (no DB) | 5 passed, 12 skipped. As intended: the DB tests skip without a DSN; CI's `test` job sets one. |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| `cd ui && npm ci && npm run lint && npm run typecheck && npm test && npm run build` | All pass: 11 unit tests (3 files); the build gives `index.html`, one JS file and one CSS file |
| Built `ui/dist/index.html` checked against the CSP | Only an external `<script type="module" src="/assets/…">` and a `<link rel=stylesheet>`; no inline script or style; favicon `data:,` is allowed by `img-src 'self' data:`; no `style=` props in `ui/src` |
| Lint probe: planted `d.innerHTML = s` and `dangerouslySetInnerHTML` in a copy of `ui/` | **eslint exit 0**: the lint rule does not catch either (PR-UI01A-004) |
| `npm audit` | Runtime dependencies: 0 advisories. Dev dependencies: 10 (vitest critical, vite high, typescript-eslint/minimatch moderate). See PR-UI01A-009. |
| GitHub Actions at 067788d (run 47907639129) | `test` passed, `ui` passed, **`stack` failed**: `npx playwright install --with-deps chromium` stops with "Playwright does not support chromium on ubuntu26.04-x64" |
| GitHub Actions at 2b42c72 (run 47908591978) | `test`, `ui` and `stack` all passed; Playwright `workspace.spec.ts` "1 passed" on the runner's Google Chrome 158 |
| Playwright locally | Not run: CI on 2b42c72 covers it |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| PR-UI01A-001 | MINOR | `.github/workflows/ci.yml:80` (at 067788d); `tasks/UI-01/RESULT_UI01a_r1.md:8` | At the reviewed commit the browser test never ran in CI: the `stack` job failed while installing Chromium. RESULT still says "CI downloads Chromium". `2b42c72` switches to the runner's Google Chrome (`PEEP_E2E_CHANNEL: chrome`) and CI is green, but RESULT now describes CI wrongly. Packet §4.2 says "headless Chromium in CI"; Chrome is Chromium-based and runs headless, so I count this as met. | Job 146936307316 log: "ERROR: Playwright does not support chromium on ubuntu26.04-x64". Run 47908591978: `stack` success, "1 passed". | Correct RESULT: CI uses the runner's Chrome as of `2b42c72`, and the first CI run failed. Optionally pin `runs-on` or note that Playwright 1.57 does not support ubuntu-26.04. |
| PR-UI01A-002 | MINOR | `src/peep/revision/service.py:276-280` | A **refused** freeze raises the revision version, but the error response carries no ETag. A refusal stores only RECORD rows (the freeze evaluation). It changes no content and no lifecycle state; the revision stays IN_REVIEW, and N-115 says the version moves with content writes. The tab that asked for the freeze is now stale without knowing it. Its next action (for example `:return` after a refusal) gets 409 REVISION_CONFLICT. The UI-01b UI would have to reload after every refusal. RESULT §4 discloses this, but no test covers it. | `claim_edit` runs before `_evaluate_and_store`; the unit of work commits; then `raise refusal`. In `deps.edited` the exception skips setting the header. | Either (a) only compare `If-Match` on freeze and raise the version only when the freeze passes (the row is already locked by `_lock`), or (b) send the new ETag with the refusal problem response. Add a test for the chosen behaviour. |
| PR-UI01A-003 | MINOR | `tasks/UI-01/TASK_PACKET.md:29-30` | The author edited §2 of the APPROVED packet on this branch, and the packet still says "rev 0.2, APPROVED". The edit (a) replaces "the read routes below; edit check" with N-item numbers and (b) **moves "the UI's own conflict handling (409 → message and reload)" into UI-01b**. Before the edit, acceptance §4.3 ("the UI tells the user and reloads") sat with no branch named, and UI-01a held the edit check. Moving it is sensible, because UI-01a pages make no revision writes, but it changes the scope of an approved document without the owner. | `git diff d8b97bf..HEAD -- tasks/UI-01/TASK_PACKET.md` | Ask the owner to confirm, or record the change as a clarification with a revision note (rev 0.2.1, "editorial, owner to confirm"). Do not leave approved text silently changed. |
| PR-UI01A-004 | MINOR | `ui/eslint.config.js:16` | The lint rule meant to keep API values as text only is ineffective. `no-restricted-properties` with `object: "element"` matches only a variable literally named `element`. RESULT §3.5 says "No UI code uses `innerHTML` (lint rule)". That is true today (checked with grep), but the rule would not stop a future use. | Probe: `d.innerHTML = s` and `<div dangerouslySetInnerHTML=…>` both pass `eslint`, exit 0. | Use `no-restricted-syntax` with selectors for `MemberExpression[property.name='innerHTML']`, `outerHTML`, `insertAdjacentHTML`, and `JSXAttribute[name.name='dangerouslySetInnerHTML']`. Add a planted-probe test, as the SQL sweep already has. |
| PR-UI01A-005 | MINOR | `ui/src/pages/Variant.tsx:55` | The "Data" column shows "no packages pinned yet" for **any** revision whose `fixture` is false. A revision that pins only packages that are not FIXTURE would be described wrongly. Today every shipped package is FIXTURE, so this does not show yet, but it is a statement the UI makes without data behind it. | `{r.fixture ? <FixtureBadge/> : "no packages pinned yet"}` | Base the text on `r.packages.length === 0`, and show the FIXTURE badge separately. |
| PR-UI01A-006 | MINOR | `ui/src/App.tsx:22` | If sign-out fails (network error, 5xx, Origin refusal), the async handler throws an unhandled promise rejection. Nothing is shown, and the user stays signed in without being told. | `onSignOut={async () => { await send("POST", "/session:logout"); setSignedOut(true); }}`, with no catch | Catch the error and show it with `ErrorBox`. |
| PR-UI01A-007 | OBSERVATION | `src/peep/revision/state_port.py:38-62`; `structure.py:322-327`; `parameters/service.py:89-92` | The DRAFT state is checked with an unlocked read (`require_draft`). `claim_edit` then locks the row FOR UPDATE but does not check the state again. In a race with a concurrent `:submit` or `:reject`, the result is still safe. With `If-Match`, the writer gets REVISION_CONFLICT. Without `If-Match`, the version UPDATE on an IN_REVIEW row goes through, and then TR-3 refuses the content insert (REVISION_NOT_EDITABLE) and everything rolls back; on a REJECTED row TR-4 refuses the version UPDATE itself. So nothing wrong is ever stored. The RESULT statement "state errors come first" holds only when there is no race. I found **no lock-upgrade deadlock**: on every write path the FOR UPDATE in `claim_edit` (or `_lock` in the lifecycle methods) is taken before any content insert, so TR-3's FOR SHARE always comes after it in the same transaction. | Code reading of all 14 claim sites plus TR-3 and TR-4 in 0001 (lines 366-470) | Optional: return `state` from the `claim_edit` SELECT and check it there, so the state check and the version check use one locked read. |
| PR-UI01A-008 | OBSERVATION | `src/peep/revision/service.py:512-517` | The scratch verification replay passes the caller's `ctx`, including `expected_version`, into `StructureServiceImpl`. That service calls `claim_edit` on the scratch revision. Today this is harmless because `lockfile:verify` uses `SessionDep` (`expected_version` is None) and no capture context is active. If a future route that takes `If-Match` runs a verification, the replay would compare that value with the scratch revision's version 1 and fail with a false REVISION_CONFLICT. | `svc.create_system_root(ctx, scratch_rev, …)` | Pass `dataclasses.replace(ctx, expected_version=None)` into the replay. |
| PR-UI01A-009 | OBSERVATION | `ui/package.json` | Exact-pinned dev tools have known advisories: vitest 4.0.14 (critical), vite 7.2.4 (high), typescript-eslint/minimatch (moderate). They affect only the dev server and the test runner, never the shipped image (only `dist/` is copied), and runtime dependencies have 0 advisories. | `npm audit` | Raise vite and vitest to fixed patch versions in a follow-up. Never expose `npm run dev` or `vitest --ui` beyond 127.0.0.1 (vite.config already binds to 127.0.0.1). |
| PR-UI01A-010 | OBSERVATION | `src/peep/api/app.py:81`; `tests/api/test_api_contract.py:87` | Leftovers from an earlier design. The comment mentions a "catch-all path" that does not exist; the router has only `/` and `/assets/{name}`. The ROUTE_MAP normaliser handles a `{x:path}` that no route uses. | Code | Correct the comment. Keep or drop the regex, but say why. |
| PR-UI01A-011 | OBSERVATION | `src/peep/api/routes/parameters.py` vs N.2 example | The N.2 example response for `PUT /parameters` has a body field `"revision_token": "rev-13"` next to the `ETag` header. The implementation sends only the header (plus `etag` and `version` on `GET /revisions/{id}`). Under CLAUDE.md, a gap between the architecture and the contracts is a discrepancy to record, not to resolve silently. | `N_contracts.md:83-86`; `ParametersOut` | Record it in RESULT, or add the optional field. |
| PR-UI01A-012 | OBSERVATION | `ui/src/App.tsx:62` | The banner shows only when `packages_complete === false` or `shipped_complete === false`. When `/health` returns 503 or `packages_complete: null` (database or identity check failed), the banner is hidden, so "unknown" is treated like "complete" for this one signal. In practice, the other pages show errors in that state anyway. | Code; `system.py` health sets `complete = None` on failure | Optional: show a neutral "package status unknown" note when health fails or returns null. |

## Specific questions from the brief

* **Edit check (N-115).** The version is raised once per transaction (`version_tx = pg_current_xact_id()`, xid8, which is never reused). The rise happens inside the same transaction as the write, and the ETag header is set only after the service's unit of work has committed (`db/session.py:42-58`). Every revision write path calls `claim_edit`:
  * structure: create_system_root, instantiate (after the replay lookup), bind_ports, validate_structure, declare_not_connected (no route yet);
  * parameters: create_context, create_envelope, set_parameter, set_parameters, adopt (no route yet);
  * lifecycle: submit, return, reject, freeze.
  * Stage configuration (`parameters/configuration.py`) and lockfile pins (`lockfile.pin_*`) are written inside `instantiate`, after the claim.
  * `propose` writes RECORD rows and correctly does not claim.
  * `create_draft` and its copy create a new row with version 1 (the column default; `copy_table` does not copy `design_revision`).

  All 12 revision write routes take `RevisionWriteDep`. A stale `If-Match` cannot succeed: the row is locked FOR UPDATE, and under READ COMMITTED a waiting writer reads the committed version again. A current `If-Match` cannot fail, except after a refused freeze (PR-UI01A-002). Replays (stage, freeze) skip the comparison and send no ETag; this is consistent and tested.
* **ContextVar.** It is correct for sync routes. `edited()` and the service call run in the same worker thread, inside the same copied context. Each request gets its own copy, and `capture_versions` resets in `finally`. The ETag can only name the version that this request's committed transaction produced: on an exception it is not set.
* **Migration 0009.** Forward-only; downgrade raises. ADD COLUMN with a constant default rewrites no rows and fires no TR-4. Existing rows start at version 1, `version_tx` NULL. `peep_wp2` already holds table-level UPDATE (`0001:725`). Other roles keep table-level SELECT. TR-4's `NEW IS DISTINCT FROM OLD` makes the version immutable for FROZEN, SUPERSEDED and REJECTED rows, so the database itself backs the "state first" order.
* **Module ownership.** WP3 and WP4A reach `wp2.design_revision` only through `state_port` under `as_module(c, "peep_wp2")`. The N-111/N-112 reads use WP2's own tables. `list_revisions` checks the variant through `WorkspaceServiceImpl.get_variant`, a service and not a table. `revision/service.py` imports `knowledge.shipped.is_fixture`, a pure function that the catalogue also uses. That is acceptable; strictly it is not a port, while the packet says "through the knowledge port". Routes contain no SQL (the existing sweep).
* **Reads.** Row-level security yields 404 REVISION_NOT_FOUND for another tenant's revision, and the variant check yields RESOURCE_NOT_FOUND; both are tested. The order (created_at DESC, id) matches the cursor key (countdown in microseconds, id string; uuid string order equals PostgreSQL uuid order). `paginate` sorts by the key, so the cursor stays stable. The FIXTURE rule is the same function and label source as PKG-01 (`catalogue.py:49-51`). Pins are written when the structure is built (`lockfile.pin_packages`), so the UI text "pinned when the structure is built" is true.
* **N-117.** Only `GET /` and `GET /assets/{name}`, both behind the Host check; tested. `resolve(strict=True)` plus a containment check rejects `..`, encoded `/` and `\`, and symlinks; tested. The routes are mounted at root, so they cannot shadow `/api/v1`. Unknown paths still answer FastAPI's 404. No data is sent without a session. Caching: `no-cache` for the page, `immutable` for the hashed assets. The CSP has no `unsafe-inline`; `frame-ancestors 'none'`, `base-uri 'none'` and `object-src 'none'` are set; it works with the built page. `Referrer-Policy: no-referrer` keeps the one-time ticket from leaking.

## Acceptance criteria (TASK_PACKET §4)

| # | Criterion | UI-01a status |
|---|---|---|
| 1 | Pages work against the real API; UNKNOWN shown; nothing invented | Met for the workspace pages: real API, the UNKNOWN component, no defaults. PR-UI01A-005 is one wrong label. Structure and parameter pages: out of scope (UI-01b). |
| 2 | Playwright against the Docker stack | Workspace part: met at `2b42c72` (CI green); not met at `067788d` (PR-UI01A-001). The full criterion-2 flow: out of scope (UI-01b). |
| 3 | Stale `If-Match` → 409; a test for every revision write route (positive and stale); UI tells and reloads | API part: met (`test_every_content_write…` covers 8 content writes; `test_lifecycle…` and `test_reject…` cover submit, return, reject and freeze). The UI's 409 handling was moved to UI-01b by the packet edit (PR-UI01A-003). |
| 4 | Banner when `packages_complete` is false (test with one package refused); FIXTURE badge | Banner: met, tested with a mocked API response. The real refused-package path is tested at API level by PKG-01; no browser test with a refused package. FIXTURE badge and banner: met (unit test and e2e). |
| 5 | ROUTE_MAP plus OpenAPI `--check`; routes call ports only | Met |
| 6 | 127.0.0.1 only; CSP; no token in URLs except the ticket; cookie unchanged; passkey off by default | Met for UI-01a (cookie test unchanged apart from the redirect target). Passkey: out of scope (UI-01b, N-118). |
| 7 | pytest, ruff, UI lint, tsc, unit tests and Playwright in CI | Met at `2b42c72`; Playwright failed at `067788d` |
| 8 | Install guide; no Windows screenshots claimed | Met (section 4 and PT-02 updated; the "no screenshots" sentence added) |

## Claims vs evidence (RESULT_UI01a_r1.md)

| Claim | Evidence |
|---|---|
| 1,566 passed, 267 skipped | Confirmed |
| 12 API tests, 5 file tests, 11 UI unit tests | Confirmed |
| Every revision write checks `If-Match` in its own transaction; raised once per transaction; state errors first; replays skip the check | Confirmed. The state-first order holds outside a race (PR-UI01A-007). |
| "5 structure sites, 5 parameter sites, 4 lifecycle sites" | Confirmed by grep |
| N-116 uses the PKG-01 rule | Confirmed |
| N-117 path tests; strict CSP; "not built" page | Confirmed |
| "CI downloads Chromium" | **False at 067788d** (that CI step failed). Replaced by runner Chrome in `2b42c72` (PR-UI01A-001). |
| "No UI code uses innerHTML (lint rule)" | No current use, but the rule does not enforce it (PR-UI01A-004) |
| A refused freeze raises the version | True (as disclosed); untested (PR-UI01A-002) |
| The packet "now states" the UI-01a/UI-01b split | True, but only because the author edited the approved packet (PR-UI01A-003) |

## Not verified

* Two truly concurrent HTTP writers (two database connections at once). Serialisation and the absence of deadlock were checked by reading the code and the triggers, not by running them.
* Playwright locally. I relied on the CI run of `2b42c72`.
* The Windows Docker Desktop install steps (owner PT checks).
* That a failed write sent with a current `If-Match` leaves the version unchanged. This follows from the transaction rollback; no test asserts it.

## Decisions that need the owner

1. **Is `If-Match` required or optional?** Today a write without the header is not checked: the "two tabs" protection works only if the client sends it. The UI will always send it in UI-01b. Requiring it would need a new error code ("precondition required", 428), which is a NEW item, and existing API callers and tests would have to send the header. Choose: keep it optional (current), or make it required later with a new code.
2. **The packet edit (PR-UI01A-003).** Confirm that "the UI's own conflict handling (409 → message and reload)" belongs to UI-01b, where the write screens are, and that the edited §2 row is the approved text.
3. **Refused freeze and the version (PR-UI01A-002).** Should a refused freeze count as an "edit" that makes other tabs stale? The recommendation is no: it changes neither the design nor its state. If you agree, the author changes it to compare only and adds a test.
