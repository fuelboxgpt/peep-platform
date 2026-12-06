# S2 — plan and first task packet (CL-07b API, UI-01 web UI, DEP-01 local stack)

| Field | Value |
|---|---|
| Task | S2-entry: the S2 task breakdown, and the task packet for the first S2 build (CL-07b + DEP-01, then UI-01) |
| Packet status | APPROVED (owner, 2026-12-06, question card, see `DECISIONS.md`) |
| Branch | `task/S2-entry` from `main` at `0fb19d2` (holds OD-TEN-1/2 records, the dashboard generator and this file) |
| Author / pre-reviewer / reviewer / approver | Claude / independent Claude agent (step 6a) / Codex once at the end of S2 / Owner |
| Sources | S_roadmap S.3 "S2" and S.4 (MM-06.05); N_contracts N.2 (REST API and resource catalogue), N.3 (authentication), N.7 (error model); C_architecture MOD-18 Web UI / BFF; R_deployment R.1–R.2 (stack; frontend "TypeScript + React (PROPOSED)"); V_tenancy_deployment V.4 (LOCAL_SINGLE_USER), V.6 (Windows-local-first deployment, PT-01…PT-09), V.13; tasks/README.md (owner decision of 2026-12-05: "A working web UI is built within the 30 days, from S2 on, alongside the API"); tasks/S2-entry/DECISIONS.md (OD-TEN-1 Docker Desktop, OD-TEN-2 Windows user + optional passkey); existing services `src/peep/revision/service.py`, `design_model/structure.py`, `parameters/service.py`; migrations 0001–0008 (ws.project/product/product_variant exist, no workspace service yet) |

## 1. Purpose (plain English)

S1 built the engine room: a 2-level design can be created, bound, given parameters, frozen and replayed — but only
from Python tests. S2's roadmap goal is the first real engineering chain: requirement → calculation run → evidence →
freeze (exit gate XS2). That chain needs the evaluator engine, which waits for your OD-01b decision after GD-01.

So S2 starts with what does not depend on the engine: **a REST API over the S1 services, a local stack you can run on
your PC with Docker Desktop, and a first web UI** where you can create a project, a design, see its structure, enter
parameters and freeze it. The engine-dependent S2 work follows once GD-01 is decided.

## 2. S2 task breakdown and order

| # | Task | What it delivers | Needs | Can start |
|---|---|---|---|---|
| 1 | **CL-07b** REST API | Workspace service (projects, products, variants — tables exist, no service yet), FastAPI app over the S1 services: N.2 resource catalogue rows for workspace, revisions/lifecycle, lockfile, structure (instantiate, bind, elements), parameters, contexts; OpenAPI file in `contracts/openapi/`; N.7 error model mapping from `contracts/errors/error_codes.json`; local identity (Windows user binding) | this packet | Now |
| 2 | **DEP-01** Local stack | `app` service added to `docker-compose.yml`; API and UI bound to 127.0.0.1 only; written install steps for Docker Desktop on Windows; PT-01…PT-09 scripts where scriptable; a checklist for the steps only you can do | CL-07b | With CL-07b |
| 3 | **UI-01** Web UI v1 | Project/product/variant pages, revision list and lifecycle buttons, stage instantiation and port binding forms, structure tree (objects, ports, nets), parameter grid per context, freeze with the P1–P6 result shown, lockfile view; optional passkey (WebAuthn) as second lock | CL-07b, Q-1 | After CL-07b API is merged |
| 4 | **S2-EVAL** Full evaluator | Production evaluator from the GD-01 winner (MM-06.05) | GD-01, your OD-01b decision | After OD-01b |
| 5 | **S2-METH** Method package | `dc.min_voltage_2l` (G-04) with resolution and lockfile section C; TC-05 with all five result states | S2-EVAL | After 4 |
| 6 | **S2-RUN** Run + evidence | Requirements and allocations (DIRECT, DERIVED), one CalculationRun, one evidence artefact, assessment | S2-METH | After 5 |
| 7 | **S2-REL** RELEASE + replay | RELEASE freeze policy, replay with integrity verification, interlock and transition checks; exit gate XS2 | S2-RUN, GE decisions | After 6 |
| — | UI-02… | Each of tasks 4–7 adds its screens to the UI (requirements, runs, evidence, release) | each task | With each task |

Gate GE (S2 exit decisions: source of v_dc, method package ID, writes during IN_REVIEW, runtime pins) is prepared
during task 5 and put to you by question card.

## 3. Scope of this packet (tasks 1–3)

| In | Out |
|---|---|
| Workspace service module `src/peep/workspace` (owns `ws.*`; other modules use its port) | Requirements, analyses, runs, evidence, BOM and later N.2 rows (tasks 4–7 and later stages) |
| FastAPI app `src/peep/api` calling only module services/ports (never tables), one DB transaction per request, tenant from the local identity | Multi-user, roles beyond the single local user, cloud deployment (V: later) |
| OpenAPI 3.1 file generated from the app and checked in; a contract test that the served schema equals the file | Changing S1 service behaviour (any change found necessary is reported to you first) |
| Error responses per N.7; every refusal carries its catalogue code | Public internet exposure (never: 127.0.0.1 only) |
| Local identity: the Windows user running the stack is the one user (V.4 LOCAL_SINGLE_USER); optional passkey (WebAuthn) for the web UI | Password login (not chosen in OD-TEN-2) |
| `docker-compose.yml` `app` service; install guide; PT scripts | Your PC itself: PT-01…PT-09 are run by you, with my checklist |
| UI-01 pages listed in §2 row 3 | Envelope grid editing beyond a simple table (later UI task) |

## 4. Acceptance criteria

1. Every API route maps to an N.2 catalogue row or is listed as a NEW item for your OK; routes call services/ports only (a sweep test fails on any SQL against another module's schema from `peep.api`).
2. API tests go through HTTP (FastAPI test client) against PostgreSQL: create project → product → variant → draft → instantiate 2L → bind → parameters → submit → WORKING freeze → lockfile verify, and the F.11 counts (10/56/5+12/50/8) read back through the API.
3. One negative test per route class (validation error, not found, wrong state, frozen write, cross-tenant id) with the catalogue error code in the N.7 error response.
4. `contracts/openapi/peep-api.v1.json` equals the served schema (contract test).
5. API and UI listen on 127.0.0.1 only (config test; PT-09 script checks from the container network).
6. Local identity: requests without the local identity are refused; the Windows-user binding is configured at install; passkey optional and off by default; tests for both paths.
7. UI-01: each page in §2 row 3 works against the API; end-to-end browser test (Playwright, headless in CI) for the main flow in criterion 2; no data invented in the UI (UNKNOWN shown as UNKNOWN).
8. Install guide followed on a clean machine image in CI as far as possible (Linux runner: `docker compose up`, health endpoints, golden worksheets through the API); Windows-only steps listed for you.
9. `PEEP_REQUIRE_DB=1 pytest -q` and ruff pass in CI; UI lint and tests pass in CI.
10. RESULT reports the requirement checklist and the 5-point self-check.

## 5. Owner questions before work

**Q-1. Web UI technology.** R.2 proposes TypeScript + React (PROPOSED, not approved).
- (a) **TypeScript + React (Recommended)** — matches R.2; the later envelope grids and topology graphs need its component ecosystem.
- (b) Server-rendered pages from the Python app (Jinja + htmx) — fewer moving parts now; graphs and grids harder later.
Impact: (a) adds a Node build to CI and the Docker image; (b) may need a rewrite at S3/S6.

**Q-2. API style details.** N.2 uses action routes like `POST /revisions/{id}:submit`.
- (a) **Follow N.2 exactly (Recommended)**.
- (b) Adjust where FastAPI/OpenAPI tooling makes the colon form awkward (e.g. `/revisions/{id}/submit`), recorded as a NEW item.

**Q-3. Passkey.** OD-TEN-2 makes it optional.
- (a) **Build it in UI-01, off by default (Recommended)**.
- (b) Defer the passkey to a later UI task; Windows-user binding only for now.

## 6. Risks

- Windows-specific behaviour (Docker Desktop with WSL2, sleep/resume, file sharing) cannot be tested in CI; PT checks on your PC are the only proof (listed as real-world input on the dashboard).
- The UI adds a second language and toolchain (if Q-1 a).
- Scope: the N.2 catalogue is large; only the S1 rows are in this packet.

## 7. Estimated effort

CL-07b about 1.5–2 days; DEP-01 about 0.5 day (+ your PT run); UI-01 about 2–3 days; plus review rounds.
