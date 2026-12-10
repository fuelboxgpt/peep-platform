# UI-02 — result, round 1 (author self-check)

| Field | Value |
|---|---|
| Branch | `task/UI-02` (from `16c6e1a`, the S2 stage review). Local commits only, not pushed |
| Commits | e07bbea, 02c229f, c179cc7, 8642f00, bf467fc, 544ce54, 2707605, f200cb6, and this report |
| Packet | `TASK_PACKET.md` rev 0.1, **PROPOSED** (built ahead of the owner's answer to stage-review question D-6) |
| Python | Not changed. No route, model, migration or OpenAPI change |
| Tests | UI: 85 unit tests (55 new), `tsc`, `eslint` clean. Playwright: 4 passed locally (1 new). `pytest`: 2278 passed, 267 skipped (unchanged baseline). CI: not run (branch not pushed) |

## 1. What was built (plain words)

The design page now carries the S2 chain. Above the tabs a strip shows the eight steps in order, each with its state
(done, missing, needs attention) and a count; a click opens the step. Tabs: Structure, Requirements, Allocations,
Analysis plan, Parameters and operating points, Run and evidence, Review and freeze, Lockfile.

Everything shown is an API answer. The page calculates no engineering value. Numbers are shown as PEEP gives them,
shortened to 6 significant digits for reading with the full value as the tooltip.

## 2. Screens, files and tests

Unit tests are in `ui/src/s2.test.tsx` (describe block named per row). The browser test is the third test of
`ui/e2e/design.spec.ts`.

| # | Screen | Files | Unit tests | In the browser test |
|---|---|---|---|---|
| 1 | Requirements | `design/Requirements.tsx` | "requirements screen" (7): list with UNKNOWN and reason; read-only outside draft; empty value never sent as a default; create with If-Match; API refusal with code, text, details; edit by PUT and delete after confirmation; unread list is an error, not "none" | create, page refuses an empty value, create UNKNOWN, edit 400 → 415, delete |
| 2 | Allocations | `design/Allocations.tsx` | "allocations screen" (6): list with blocking / note findings; DIRECT body; DERIVED body from the method's inputs, no default comparator or severity; unresolved analysis hint; refusal (REQUIREMENT_CONFLICT) with details; remove with If-Match | DIRECT to TC-05; same again refused (RESOURCE_EXISTS shown); DERIVED through `dc.min_voltage_2l` |
| 3 | Analysis plan | `design/Plan.tsx` | "analysis plan screen" (6): method, how chosen, fidelity, DRAFT, FIXTURE; method not listed → nothing made up; add / remove sends the whole plan; several candidates → engineer selects from PEEP's list; no candidate → refusal; read-only | add, resolve, row shows `dc.min_voltage_2l@1.0.0`, "fixed by the topology", L1, DRAFT, FIXTURE |
| 4 | Operating points | `design/OperatingPoints.tsx`; `design/Parameters.tsx` extended (takes the page's context and element lists) | "operating points screen" (3): value / UNKNOWN / not entered are three different cells; envelope body with no variable and no value; name checks; refusal | envelope ENV-RUN with OP1, OP2; values per point; "not entered" for OP2 |
| 5 | Run | `design/Run.tsx` | "run screen" (12): Idempotency-Key, no If-Match; same key on retry after a lost answer; refusal; outputs with units; UNKNOWN_INPUT → UNKNOWN, PARAM_RANGE_VIOLATION shown, nothing blank; INFEASIBLE reasons; FAILED run has no assessment; unknown fields shown (coverage note, unevaluated rules, new columns); current / edited / not known in draft; P7 in review; freeze result when frozen; run of another design never shown; unreadable run | run with one value missing → INCOMPLETE with UNKNOWN; enter it → "edited after this run"; run again → FEASIBLE, outputs per point, TC-05 PASS, governing ENV-RUN/OP2, margin with unit |
| 6 | Evidence | `design/Evidence.tsx` | "evidence screen" (3): hash, size, type, fidelity; view; download as a file; missing fields UNKNOWN; no evidence; hash mismatch | metadata (64-hex hash, bytes), view, download event with file name |
| 7 | Release check, links to the run | `design/Lifecycle.tsx`, `design/Replay.tsx`, `api.ts` (`FreezeResult` gains `run_id`, `run_current`, `assessment`, `assessment_basis`) | "freeze, release check and replay link to the run" (4): freeze names the run, current or STALE, opens it; no run; P1…P9 each met / NOT met with message; replay row opens the run | P1…P9 lines; P7 met; freeze says "current"; replay REPRODUCED; replayed run opens the run screen |
| 8 | Chain navigation | `design/Chain.tsx`, `pages/Revision.tsx`, `styles.css` | "design chain" (4) and "design page with the S2 chain" (4): order; all missing; all done; attention states; unread ≠ empty; each list read once; panel built on first visit; run found again after reload; unknown remembered run dropped; keyboard | step states asserted after every step; all eight "done" after a reload |
| — | Tolerant reading layer | `design/s2.tsx` | "tolerant reading of run answers" (4) | — |

Carry-overs:

| Finding | Status | Evidence |
|---|---|---|
| PR-UI01B-021 shared element read / lazy panels | Done | The page reads elements, requirements, allocations, analyses and contexts once per design version and hands them to the panels; a panel is built on its first visit. Test "shows the chain … reads each list once, and builds a panel on its first visit only" |
| PR-UI01B-022 label clipping | Done | `.label-short` no longer clips; the ≤ 92-character text of `shortLabel` is what is shown. Test "carry-over PR-UI01B-022" |
| PR-UI01A-013 degraded health hint | Still open | Not touched |

## 3. NEW items (need the owner's word; nothing is approved)

**UI02-N-01 — PEEP cannot list a design's runs or say in draft whether a run is current.**
There is no `GET /revisions/{id}/runs` (probe: 405). "Current or stale" exists only in check P7 (release check, which
answers only in review: probe in draft → 409 ILLEGAL_TRANSITION) and in the freeze result.
What the page does today: it keeps the reference of the last run it started in the browser's local storage, with the
design version at that moment. In draft it says "Design unchanged since this run" or "The design was edited after this
run" from the version number. In review it reads P7 and shows PEEP's own words. For a frozen design it shows what the
freeze result said, if the freeze was made in this page session; otherwise it says PEEP does not offer it afterwards.
A run started through the API or in another browser is not found until it is opened by its reference, named by a
freeze, or named by a replay.
Options: (a) add a read-only route that lists a design's runs, newest first, each with `current` and the stale
reasons (Recommended); (b) keep the browser memory.

**UI02-N-02 — No list of the rules a stage's topology offers.**
For a DIRECT allocation the engineer types the rule reference (for example TC-05). The place and the quantity are
chosen from lists, but the rule cannot be, because no route lists a topology's rules or their inputs.
Options: (a) add a read-only list of rules per stage with their inputs (Recommended); (b) keep the typed field.

**UI02-N-03 — Operating points can only be created together, as a new envelope.**
No route adds a point to an existing envelope, renames or deletes one. The page also sets no operating variables,
because no route says which variables are allowed.
Options: (a) add those routes in S3 with the envelope generator; (b) keep as is for S2.

**UI02-N-04 — The downloaded evidence file does not have the displayed hash.**
The API returns the document as parsed JSON, not the stored bytes. The download is the same content laid out for
reading, and the page says so.
Options: (a) add a route that returns the stored bytes, so the file's SHA-256 equals the displayed one (Recommended
before evidence is handed to anyone outside); (b) keep.

**UI02-N-05 — Knowledge packages carry keys, not plain names.**
Rules (`TC-05`), analyses (`DC_LINK_MIN_VOLTAGE`), parameter definitions (`port.ac_3ph.v_ll_rms_required`) and
methods have no display name in the API. The page shows the keys with plain column headings and plain sentences
around them. The owner asked for plain labels, not codes.
Options: (a) add a display name to these package items and to the API answers; (b) accept keys for now.

**UI02-N-06 — The general message of many refusals has unfilled places.**
Probes: `RESOURCE_EXISTS` → "A ? with this code already exists"; `RESOURCE_NOT_FOUND` → "? ? not found";
`ILLEGAL_TRANSITION` → "Revision ? cannot move from ? to ?". The specific text is in `detail`. Fixed on the page side:
every error box now also shows `detail` when it differs. The backend message templates are not changed.
Option: fill the placeholders in the error catalogue (backend task).

**UI02-N-07 — A badly formed or repeated envelope name gives "internal error" (500).**
Probes on `POST /revisions/{id}/envelopes`: key `env lower` → 500 (database check constraint); an existing key → 500
(unique constraint). A lower-case point name (`op1`) is accepted, although `POST …/contexts` refuses such a key.
The page checks the name form and repetition itself, so the engineer gets a plain message. The backend defect stays.
Option: validate in `create_envelope` as `create_context` does and answer 422 / 409 (backend task).

**UI02-N-08 — Order of the chain.**
The chain shows Allocations before Analysis plan, as the task asked. A DERIVED allocation needs its analysis resolved
first; the allocation form says so and links to the plan. Options: (a) keep; (b) put Analysis plan before Allocations.

**UI02-N-09 — Word lists written into the page.**
The API declares these fields as plain text, so the page carries the lists itself: requirement relation (MIN, MAX,
NOMINAL, RANGE, NONE), verification method (5 values), allocation kind, comparator (GE, LE), severity (HARD, SOFT),
and the plain words for them. The API still validates every value. Option: declare them as enumerations in the
OpenAPI file so the page can read them.

**UI02-N-10 — Display choices.**
(a) "Run: done" means a run exists; its verdict is shown beside it (an INCOMPLETE run is "done, …, INCOMPLETE").
(b) Numbers are shortened to 6 significant digits, full value as tooltip. (c) In review, opening the run screen calls
the release check once to read P7 (nothing is stored, S2REL-N-10). (d) Removing an allocation or taking an analysis
out of the plan asks no confirmation; deleting a requirement does. Say if any should differ.

Observation for the stage-review fix branch (not a UI item): with one operating value missing, the run's reason reads
"UNKNOWN: TC-05 at sys/inverter[1]" and the run has no finding naming the missing value. The page shows what it gets.

## 4. What was not done or not run

- **CI** not run: nothing was pushed.
- **Playwright** ran locally, not in Docker: this clone's API with the built UI on 127.0.0.1:8093, PostgreSQL 16 on
  port 5546, installed Chrome. Final runs: 4 passed, three times in a row. One earlier run had 1 failure (the UI-01
  flow test) while `pytest` was running on the same machine; it passed alone and in every later run. Likely load, not
  proved.
- **Docker image build** with the new UI not run (no Docker here).
- **Dashboard and handoff** (`tools/dashboard/status.py`, `tasks/HANDOFF.md`) not updated with UI-02; PR-S2ST-011
  recommends it.
- **Install guide** not updated. No DR or register entry written (no decision was taken).
- **Against the stage-review fix branch**: not tested, it was not available. Unknown-field handling is covered by unit
  tests with invented field names (`coverage`, `unevaluated_rules`), which may differ from the real ones.
- **Not built**: DESIGN_WIDE-only limits stay as in UI-01; switching checks screen; RELEASE freeze by a second person.
- **PR-UI01A-013** still open.

## 5. Author self-check (tasks/README.md, 5 points)

1. **Requirements against their source.** Packet §1 items 1–8 are the task's scope list; each maps to a row in §2
   with files and tests. PR-S2ST-011 ("no screen for requirements, allocations, the analysis plan, a run, its results
   or its evidence"): all six have a screen. `CLAUDE.md` "UNKNOWN is never defaulted": tests "a value left empty is
   never sent as a default" and "an unknown output is UNKNOWN … never a number". Two requirements cannot be met in
   full without a new route and are put as questions, not as gaps: current / stale in draft (UI02-N-01) and a
   download with the displayed hash (UI02-N-04).
2. **Claims checked against code and tests.** Counts: `npx vitest run` → 85 tests in 6 files; 30 before; the 55 new
   ones are all in `s2.test.tsx` (per group: 4, 7, 6, 6, 3, 12, 3, 4, 4, 4, 1, 1, counted from the verbose run). One
   assertion in `pages.test.tsx` was narrowed to the title block, because the tab numbers now include "7". Probes for
   UI02-N-01, -06, -07 were executed against the local API on 2026-12-09 and their answers are quoted. The test
   names in §2 are summaries of the test titles, not the titles word for word.
3. **Real public path; a fix proved by a failing test.** The browser test drives the built page against the real API
   and database. Ten defects were planted one at a time; each made at least one unit test fail: empty value sent as
   0; unknown output shown as 0; run without Idempotency-Key; unknown assessment fields dropped; refusal details
   dropped; default comparator and severity; no If-Match on delete; unread list counted as empty; stale shown as
   unchanged; run of another design shown. Unit tests use a stubbed `fetch`, as the UI-01 tests do.
4. **Owner decisions word for word.** "Envelope / operating-point screens with the S2 run work (UI-02)": built in the
   Parameters tab. N-115 edit check: every content edit sends `If-Match`; a run sends none (S2RB-N-10). "API only,
   owner-approved (S2REL-N-11)": no switching screen. FIXTURE flag shown, never hidden (N-116): FIXTURE badge on the
   resolved method. No backend behaviour changed.
5. **Defect classes swept.**
   (a) Refusal text hiding the specific reason: found on allocations, swept to `ErrorBox`, used by every panel.
   (b) Cut-off labels: `.label-short`, table buttons, numeric cells, the allocation choices; screenshots of all eight
   steps checked at 1280 px. Narrower widths not checked.
   (c) Async controls that show server state: the plan used a checkbox that could not change at once; replaced by
   buttons. No other such control exists in the new panels.
   (d) "Unread is not empty": every list panel shows a load error instead of "none yet"; the chain says "could not be
   read".

## 6. Test output (2026-12-09, final state of the branch)

```
$ cd ui && npx vitest run
 Test Files  6 passed (6)
      Tests  85 passed (85)
$ npx tsc --noEmit          → exit 0, no output
$ npx eslint .              → exit 0, no output
$ PEEP_E2E_BASE_URL=http://127.0.0.1:8093 PEEP_E2E_CHANNEL=chrome npx playwright test
  ✓  1 [chromium] › e2e/design.spec.ts:52:1 › full design flow through the page: structure, parameters, submit, freeze, lockfile (5.9s)
  ✓  2 [chromium] › e2e/design.spec.ts:134:1 › a second tab with an old copy gets the conflict message and the latest version (2.1s)
  ✓  3 [chromium] › e2e/design.spec.ts:168:1 › S2 chain through the page: requirement, allocation, plan, operating points, run, evidence, freeze, replay (14.0s)
  ✓  4 [chromium] › e2e/workspace.spec.ts:18:1 › workspace flow, FIXTURE badge, edit check, sign out (2.8s)
  4 passed (25.8s)
$ PEEP_REQUIRE_DB=1 python3 -m pytest -q -p no:cacheprovider     (at commit 2707605; no Python changed since)
2278 passed, 267 skipped in 407.27s (0:06:47)
$ ruff check src tests migrations
All checks passed!
```
