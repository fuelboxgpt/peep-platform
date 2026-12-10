# UI-02 — Screens for the S2 engineering chain (task packet, rev 0.2)

| Field | Value |
|---|---|
| Stage | S2 |
| Origin | Stage review finding PR-S2ST-011 (`tasks/S2/REVIEW_claude_S2ST_r1.md`): "The web UI has no screen for requirements, allocations, the analysis plan, a run, its results or its evidence, so the S2 chain cannot be done from the UI". Owner answers that moved these screens to UI-02: DR-055 item 4, S2-RUN packet §3 ("UI screens (UI-02)"), `tasks/UI-01/DECISIONS.md` 2026-12-08 ("Envelope / operating-point screens with the S2 run work (UI-02)") |
| Needs | UI-01 (merged), S2-RUN-a/-b, S2-METH, S2-REL (merged). To be merged AFTER the S2 stage-review fix branch, which changes some run and assessment answers |
| Author / review | Claude; independent Claude review (step 6a) before the owner merges |
| Status | **PROPOSED** — built ahead of the owner's answer to stage-review question D-6 (UI-02 before the S2 exit, first task of S3, or later). Nothing here is approved |

**Revision history.** rev 0.1 (2026-12-09): first packet, UI only. rev 0.2 (2026-12-09, rework after review round 1):
built on top of the S2 stage-fix branch `task/S2-ST`; scope widened by that branch's decisions for the owner
(`tasks/S2/DECISIONS.md` D-6: "It should also add a way to declare a terminal 'not connected' … and to record a
milestone"; S2ST-N-04 option (a): "add `POST /revisions/{id}/not-connected` with UI-02") and by review finding
PR-UI02-012. Changes are marked "rev 0.2". Still PROPOSED.

## 1. What the owner gets

In the design page, without any command line, the chain requirement → run → evidence → freeze:

1. **Requirements**: list, create, edit, delete while the design is in draft; read-only otherwise. A value is a number
   with its unit, or explicitly UNKNOWN with a reason. Never a default.
2. **Allocations**: tie a requirement to a rule input of a stage (DIRECT) or to a method input whose result becomes a
   checked limit (DERIVED); list; remove. PEEP's refusals are shown with code and plain text.
3. **Analysis plan**: the analyses each stage's topology offers; add to or remove from the plan; resolve the method
   (how it was chosen, version, fidelity, DRAFT and FIXTURE flags); select when several methods fit.
4. **Operating points**: list and create operating points (as an envelope); values per point in the existing
   Parameters panel, extended, not duplicated.
5. **Run**: start a calculation run; status; method outputs per operating point with units and status; rule results
   with margin and governing point; assessment with reasons and findings; whether the run is current or stale.
6. **Evidence**: the artefact's hash and size; view and download the document.
7. **Release check**: P1…P9 with met / NOT met and the message; the freeze result and the replay link to the run.
8. **Chain navigation**: Requirements → Allocations → Plan → Operating points → Run → Evidence → Freeze / release
   check → Replay, each step with its state (done / missing / needs attention).
9. **rev 0.2 — Not connected**: on the structure screen, the terminals declared "not connected" with their reasons; in
   draft, declare the unconnected required terminals the structure check lists, with a typed reason (never a default).
10. **rev 0.2 — Milestones**: on the review screen, the recorded lock-stage milestones; in draft, record the next one
    after a confirmation.
11. **rev 0.2 — What the verdict covers**: the run, the freeze result and the release check show PEEP's statement that
    the verdict covers allocated rules only, with the mandatory rules that were not evaluated.

## 2. Sources

PR-S2ST-011; OD-12 (first user: PE designer) and WF-05 / WF-06 (`docs/architecture/src/O_workflows.md`); owner UI
decisions N-111…N-117 and the UI-01 conventions (`tasks/UI-01/TASK_PACKET.md`, `DECISIONS.md`); carry-overs
PR-UI01B-021, PR-UI01B-022, PR-UI01A-013; the API as built: `src/peep/api/routes/requirements.py`, `methods.py`,
`runs.py`, `revisions.py`, `parameters.py` and `contracts/openapi/peep-api.v1.json`; `CLAUDE.md` ("UNKNOWN is never
defaulted; out-of-validity results are reported"; "Never invent manufacturer data").

## 3. Rules for the build

1. The page invents nothing and calculates no engineering value: everything shown is an API answer.
2. No change to backend behaviour. A screen that needs a route that does not exist lists it as a NEW item
   (UI02-N-…) with options for the owner. **rev 0.2 — two exceptions**, both PROPOSED in `DECISIONS.md`:
   `POST` / `GET /revisions/{id}/not-connected` (S2ST-N-04 option a; it reuses the structure service's
   `declare_not_connected`, S1 §7.2 I-8) and plain refusals for badly named, repeated or empty operating envelopes
   (PR-UI02-012).
3. Run and assessment answers are read through a tolerant layer: `reasons`, `findings` and any field the page does not
   know (for example a coverage note or a list of unevaluated rules) are shown generically.
4. UI-01 patterns: `api.ts` client, `If-Match` / `ETag` edit check, conflict message, text-only rendering (lint rule).

## 4. Acceptance criteria

1. Each screen in §1 works against the real API; UNKNOWN is shown as UNKNOWN; statuses such as
   PARAM_RANGE_VIOLATION are shown; no cell is blank; no value is defaulted.
2. Every content edit carries `If-Match`; a run carries an `Idempotency-Key` and no `If-Match`.
3. Unit tests for every new panel, including its error path and its UNKNOWN path.
4. Playwright: requirement → allocate → plan and resolve → operating point → run → result and assessment →
   evidence → submit → WORKING freeze → replay, through the page. **rev 0.2:** against the stage-fix code: INCOMPLETE
   with its STRUCTURAL FINDING reasons, then the terminals declared "not connected" through the page, then FEASIBLE,
   freeze, replay; and a run of another design typed by hand is never shown.
5. Labels are not clipped; forms have labels; the chain and tabs work from the keyboard.
6. `npx vitest run`, `npx tsc --noEmit`, `npx eslint .` pass; `pytest` and `ruff` unchanged if Python is untouched.
   **rev 0.2:** Python is touched: `pytest` and `ruff` pass, the new route is tested through HTTP, and the OpenAPI
   file equals the served schema.

## 5. Not in scope

New API routes other than the rev 0.2 pair above (listed as NEW items instead: a list of a design's runs, a list of
rules, routes for single operating points, the stored evidence bytes, withdrawing a "not connected" declaration); RELEASE freeze by a second person; switching checks screen
(`GET /revisions/{id}/switching`, API only by S2REL-N-11); PR-UI01A-013 (degraded health hint).
