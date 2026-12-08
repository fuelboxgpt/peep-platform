# UI-01 — First web UI for the PE designer (task packet, rev 0.3.1)

| Field | Value |
|---|---|
| Stage | S2 |
| Origin | S2 plan rev 0.2 §2 row 3 (`tasks/S2-entry/S2_PLAN_AND_PACKET.md`); DR-051 (React + TypeScript, N.2 routes, passkey in UI-01 off by default); OD-12 (first user: PE designer, WF-05/06); owner answers in `tasks/CL-07b/DECISIONS.md` (OQ-1 edit check "Add it in S2 with the UI", OQ-2/OQ-9 reads in UI-01) and `tasks/PKG-01/DECISIONS.md` (packages-incomplete warning banner and design-level FIXTURE flag in UI-01) |
| Needs | CL-07b (PR #21, merged), PKG-01 (PR #23, merged) |
| Author | Claude |
| Review | Independent Claude review per branch (one reviewer at a time); Codex at the S2 stage review |
| Status | **APPROVED** by the owner's question card of 2026-12-08 (`DECISIONS.md`): two pieces UI-01a then UI-01b; UI served by the API on 127.0.0.1:8080; N-111…N-118 approved as written. Rev 0.2.1: §2 rows name the N-items per branch and move the UI's own 409 handling to UI-01b, confirmed by the owner on 2026-12-08 (`DECISIONS.md`, PR-UI01A-003). Rev 0.3 (owner, 2026-12-08, `DECISIONS.md`): N-119, N-120, N-121 added and APPROVED; passkey deferred (DR-052), N-118 withdrawn. Rev 0.3.1 (owner, 2026-12-08 ~03:00 IST, `DECISIONS.md`): N-122 added and APPROVED; inferred system-root types accepted; DESIGN_WIDE-only context creation accepted for UI-01b (operating points with UI-02) |

## 1. What the owner gets

A browser page at `http://127.0.0.1:8080/` (opened by the "PEEP" shortcut, which already signs you in) where a power
electronics designer can, without any command line:

1. create a project, a product and a variant, and start a design (a draft revision);
2. build the 2-level inverter structure: add the system root, instantiate the stages, bind ports, run the structure check;
3. see the structure as a tree (objects, ports, nets) with the counts;
4. create operating contexts and enter parameters in a grid per context, with units; UNKNOWN stays UNKNOWN;
5. submit, return or reject, and freeze (WORKING) with the P1–P6 result shown; read and verify the lockfile;
6. see a warning banner when the shipped knowledge packages are incomplete, and a FIXTURE badge on every design built
   on FIXTURE packages (all six shipped packages are FIXTURE today).

## 2. Proposed split into two branches (owner question Q-1)

| Branch | Delivers | Size |
|---|---|---|
| **UI-01a** Foundation and workspace | Front-end project (`ui/`: React + TypeScript + Vite), built into the app image and served by the API; sign-in state and sign-out; projects / products / variants / revisions pages; N-111, N-112, N-115, N-116, N-117; packages banner and FIXTURE badge; CI: UI lint, type check, unit tests, Playwright smoke | about 1–1.5 days + review |
| **UI-01b** Engineering pages | Structure builder and tree, contexts and parameter grid (N-113, N-114), structure tree (N-119), topology and parameter-definition choices (N-120, N-121), lifecycle buttons, freeze with P1–P6, lockfile view and verify; the UI's own conflict handling (409 → message and reload); Playwright end-to-end test of the full S2 criterion-2 flow | about 1.5–2 days + review |

Reason: two smaller reviews find more per round, and you can open and try the workspace pages after UI-01a while
UI-01b is built.

## 3. API additions (APPROVED by the owner 2026-12-08; numbers continue after N-110)

| Item | Route / change | Why | Owner module |
|---|---|---|---|
| N-111 | `GET /api/v1/variants/{id}/revisions` (cursor-paged) | List of designs per variant (OQ-9) | WP2 revision |
| N-112 | `GET /api/v1/revisions/{id}` → state, parent, author, version, `fixture` flag, `packages` pinned | Revision page header (OQ-9) | WP2 revision |
| N-113 | `GET /api/v1/revisions/{id}/contexts` | Context picker for the grid (OQ-9) | WP3 parameters |
| N-114 | `GET /api/v1/revisions/{id}/parameters?context=…` (cursor-paged) | Parameter grid values per context (OQ-9) | WP3 parameters |
| N-115 | Revision `version` (migration 0009, bumped by every content write in the same transaction); every revision write route takes `If-Match` and returns `ETag`; stale → 409 `REVISION_CONFLICT` (N.2) | Your answer to OQ-1: two browser tabs must not overwrite each other | WP2 revision (port gains an expected-version argument) |
| N-116 | Design-level FIXTURE flag: `true` when any package pinned by the revision's lockfile is FIXTURE-labelled; shown on the page, never hidden | Your PKG-01 answer | WP2 reads WP4 package labels through the knowledge port |
| N-117 | The API serves the built UI at `/` (static files, `Content-Security-Policy: default-src 'self'`, no inline script); API stays under `/api/v1` | Same address, same session cookie (SameSite=Strict), no extra port | API |
| ~~N-118~~ | ~~Passkey (WebAuthn) routes~~ — **withdrawn, rev 0.3**: passkey deferred to the named-address step (DR-052, owner 2026-12-08) | — | — |
| N-119 | `GET /revisions/{id}/elements` list items carry `path`, `type_key`, `topology` (stage roots), `merged_into` (nets) | Structure tree | WP4A |
| N-120 | `GET /api/v1/topologies`: published topology revisions with root type, index domains (package defaults) and the `config.*` options their applicability reads (with the literals named there); plus `system_root_types` | Add-stage and system-root forms, package content only | WP4A |
| N-122 | `GET /api/v1/revisions/{id}/stages`: the revision's stages as recorded at instantiation, with the F.11 counts | Stage counts on the structure page (§4 criterion 2) | WP4A |
| N-121 | `GET /api/v1/parameter-definitions`: definitions of the loaded packages (applies to, unit, value forms, contexts, behaviour, configurability) | Parameter grid offers only valid entries | WP3 |

Stated non-additions: no `Idempotency-Key` on more routes (OQ-2 waits for S2-RUN jobs); no envelope generator (S3);
no multi-user (OI-041).

## 4. Acceptance

1. Every page in §1 works against the real API (no mocked data in the shipped build); UNKNOWN is shown as UNKNOWN; no
   value is invented or defaulted by the UI.
2. Playwright (headless Chromium in CI, against the Docker stack): sign in by one-time link → project → product →
   variant → draft → 2L structure → bind → structure check → contexts → parameters → submit → WORKING freeze →
   lockfile verify; F.11 counts (10/56/5+12/50/8) read on the structure page. UI-01a covers the workspace part.
3. Edit check: a write with a stale `If-Match` returns 409 `REVISION_CONFLICT`; the UI tells the user and reloads; a
   test for every revision write route (positive and stale).
4. Banner shows when `/health.packages_complete` is false (test with one package refused); FIXTURE badge on every
   revision whose lockfile pins a FIXTURE package.
5. Each new route listed in `ROUTE_MAP` and the OpenAPI file (`--check` passes); routes call ports only (sweep test).
6. Security: UI served only on 127.0.0.1 (existing bind check); CSP header present; no token in URLs except the
   one-time login ticket; session cookie unchanged (HttpOnly, SameSite=Strict). The passkey part of this criterion is deferred with the
   passkey (DR-052, rev 0.3).
7. `PEEP_REQUIRE_DB=1 pytest -q`, ruff, UI lint, `tsc --noEmit`, UI unit tests and Playwright pass in CI.
8. Install guide updated (screenshots not claimed for Windows; PT checks stay yours).

## 5. Owner questions

* **Q-1 Split** into UI-01a and UI-01b (Recommended) or one branch.
* **Q-2 Serving**: the API serves the built UI on the same address (Recommended; one container, one port, the
  launcher keeps working) or a separate UI container.
* **Q-3 New items N-111…N-118**: approve as listed (Recommended) or discuss one by one.

## 6. Risks

* Node.js enters the build (multi-stage Dockerfile: Node builds `ui/`, the Python image copies the built files); the
  image stays one container. CI gets a Node job.
* S2 plan end 16 Dec: UI-01a + UI-01b (≈3 days) and S2-EVAL → S2-REL must both fit; UI-02… screens follow each later
  task. If UI-01b slips, S2-EVAL can start in parallel (it does not depend on the UI).
