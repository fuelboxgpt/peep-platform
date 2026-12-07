# UI-01a — result report, round 1

| Field | Value |
|---|---|
| Task | UI-01a: web UI foundation and workspace pages (`TASK_PACKET.md` rev 0.2 §2 row 1; owner decisions `DECISIONS.md`, 2026-12-08) |
| Branch | `task/UI-01a`, stacked on `task/status-sync-8dec` (PR #24) |
| Status | Built; local checks pass; CI and the independent review follow |
| Tests | `PEEP_REQUIRE_DB=1 pytest -q`: **1,566 passed**, 267 skipped (the optional GD-01 spike tests; CI runs them with the extra). UI: lint, `tsc --noEmit`, 11 unit tests, production build. Browser test (Playwright) passed locally against a real API with the built UI (system Chrome; CI downloads Chromium). `tools/install/smoke_stack.py` passed against the same local API. |

## 1. What was built

| Item | Where | Notes |
|---|---|---|
| N-111 `GET /variants/{id}/revisions` | `revision/service.py` `list_revisions`; `api/routes/revisions.py` | Newest first; cursor-paged on (creation time counted down, id); unknown or other-tenant variant → 404 `RESOURCE_NOT_FOUND` through the workspace port |
| N-112 `GET /revisions/{id}` | `get_revision` | State, parent, freeze class, version (+ `etag` field and `ETag` header), times, hashes, pinned packages |
| N-115 edit check | migration 0009 (`version`, `version_tx`); `revision/state_port.claim_edit`; `CallContext.expected_version`; `api/deps.py` (`If-Match` parsing, `revision_write`, `edited`) | Every revision write (system root, stages, port bindings, structure check, contexts, envelopes, parameters, submit, return, reject, freeze) checks `If-Match` inside its own transaction and answers with the new `ETag`. Stale → 409 `REVISION_CONFLICT` with `current_version`; nothing written. Raised once per transaction (`version_tx`). State errors come first (a stale tab on a revision that left DRAFT gets `REVISION_NOT_EDITABLE`). Idempotent replays (stages, freeze) return the stored result with no version check and no `ETag`. `If-Match` absent or `*` = no check (the catalogue has no "precondition required" code; the UI always sends it once it writes, UI-01b) |
| N-116 FIXTURE flag | `RevisionInfo.fixture` | True when any package pinned in lockfile section A has a FIXTURE label (same rule as PKG-01, `knowledge.shipped.is_fixture`) |
| N-117 UI served by the API | `api/routes/ui.py`; `Settings.ui_dir` / `PEEP_UI_DIR`; Dockerfile stage `ui` | Only `GET /` and `GET /assets/{name}`; Host check; strict CSP (`script-src 'self'`, no inline script), `nosniff`, `X-Frame-Options: DENY`; no path can leave the folder (tests for `..`, encoded slashes, backslash, symlink). A missing build gives a "not built" page. Sign-in now lands on `/` instead of `/api/v1/session` |
| Web UI | `ui/` (React 19 + TypeScript 5.9 + Vite 7) | Sign-in state ("open PEEP with the shortcut"), sign-out, projects → products → variants → designs pages with create forms, design page (state, version, FIXTURE banner and badge, pinned packages, hashes; missing hash shown as UNKNOWN), knowledge packages page, "Knowledge packages incomplete" banner (owner rule from PKG-01). Hash routes (`#/…`) so the server needs no fallback path |
| CI | `.github/workflows/ci.yml` | New job `ui` (lint, type check, unit tests, build); job `stack` builds the image with the UI and runs the Playwright test against the container |
| Docs | `docs/install/WINDOWS_DOCKER_DESKTOP.md` | Section 4 and PT-02 describe the web page; no Windows screenshots claimed |

Not in UI-01a (UI-01b, as the packet now states): N-113 contexts list, N-114 parameter values per context, N-118 passkey,
the structure / parameter / lifecycle screens, and the UI's own 409 handling (UI-01a pages make no revision writes).

## 2. Route map

`tests/api/test_api_contract.py` `ROUTE_MAP` gains N-111, N-112, N-117 (`/`, `/assets/{name}`); the served routes and
the OpenAPI file (`contracts/openapi/peep-api.v1.json`, regenerated, `--check` passes) match it. `/` and
`/assets/{name}` are added to the routes that need no session (they hold no data).

## 3. Author self-check (5 points)

1. **Requirements vs sources.** Packet §1 items 1 and 6 (workspace part) and §3 N-111, N-112, N-115, N-116, N-117 are
   built; items for UI-01b are listed above, not claimed. Owner answers Q-1/Q-2/Q-3 followed (two pieces; same address,
   one container; N-items as written).
2. **Claims vs code.** Each row of §1 was checked against the code and a test: `tests/db/test_ui01a_api.py` (12 tests:
   every write route stale/current, lifecycle, replays, two tabs, once per transaction, bad `If-Match`, state before
   version, reads, paging, cross-tenant, sign-in redirect), `tests/api/test_ui_files.py` (5 tests), UI unit tests (11),
   `ui/e2e/workspace.spec.ts`.
3. **Tests through the real public path.** API tests go through HTTP against PostgreSQL as the `peep_app` login; the
   browser test drives the real page served by the real API (locally) and the container (CI).
4. **Owner decisions word for word.** `DECISIONS.md` quotes the card; the packet is rev 0.2 APPROVED.
5. **Defect classes swept codebase-wide.** Every caller of `require_draft` now also claims (5 structure sites, 5
   parameter sites, 4 lifecycle sites); `revision_state` callers that do not edit (proposals are RECORD rows) do not
   claim — stated in the docstring. Every route under `/revisions/{id}` that writes takes `RevisionWriteDep`
   (lockfile verify writes nothing and does not). No UI code uses `innerHTML` (lint rule).

## 4. Points for the reviewer's attention

* `If-Match` is optional on the API (absent = no check), because the catalogue has no 428 code; adding one would be a
  NEW item.
* A refused freeze stores its evaluation (S1 I-1) and so raises the version: the client must reload after a refusal.
* `HEAD /` answers 405 (FastAPI does not add HEAD to GET routes); browsers use GET.
* ESLint 9.39 prints an end-of-support notice; it works. Moving to ESLint 10 is a separate change.
