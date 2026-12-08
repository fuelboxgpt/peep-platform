# UI-01b — result report, round 3 (response to the independent review, round 2; visual pass)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_UI01b_r2.md` (REWORK_REQUIRED: 1 MAJOR PR-UI01B-013; 2 OBSERVATIONS) |
| Owner input | 2026-12-08 10:56 IST: install on his Windows PC healthy (log: six packages published, server up) — **PT-01 and PT-02 passed**; "The UI is seems to be very basic. continue" → visual pass in this round |
| Tests | 1,590 passed / 267 skipped; 24 UI unit tests; Playwright 3 passed (§3) |

## 1. Findings

| ID | Disposition | What changed |
|---|---|---|
| PR-UI01B-013 (MAJOR) | Fixed — option (b) of the reviewer's two acceptable choices | N-122 lists every recorded instantiation with its outcome. A stage that was not built (UNDETERMINED) has `counts: null` (new response model `StageRecordOut`; never 0) and its findings; the page shows it as "not built" with "—" in every count cell and the finding codes. Unique pagination key (stage path, INSTANTIATED first, idempotency key); unique React keys. Chosen over hiding the attempt because the finding tells the designer why the first try did not build. API test (UNDETERMINED then INSTANTIATED at the same path, `limit=1` paging) and unit test added; docstring states the rule |
| PR-UI01B-014 | Fixed | The kept lock stage matches definition key **and** package version |
| PR-UI01B-015 | Fixed | Playwright asserts the structure-check result box after the check |

## 2. Visual pass (owner remark "very basic")

Design plan (frontend-design guidance, reviewed against the brief before building): a working tool for a power-electronics
designer, drawn from engineering-drawing vernacular rather than a generic dashboard. Palette: drafting paper `#F2F4F1`,
ink `#1C2B39`, rule `#C7CFD2`, teal `#0B6E79` (actions), amber on `#FFF0D2` (FIXTURE), red `#B3261E` (refusals). Type:
IBM Plex Sans; IBM Plex Mono only for paths and identifiers; fonts bundled with the page (`@fontsource`, served from
`/assets`, so the CSP `font-src 'self'` holds). Changes:

* Navigation rail (Projects, Knowledge packages, user, sign out); collapses to a top bar on narrow screens.
* Design page header as a drawing **title block** (design, state, version, started from, data/FIXTURE).
* Design page in tabs in work order: 1 Structure, 2 Parameters, 3 Review and freeze, 4 Lockfile (+ Reload).
* Structure tree collapsible (`<details>`), nodes by last path segment with the full path as tooltip; ports solid
  chips, nets dashed chips, sorted.
* Package labels shortened to their first sentence; the full label stays as tooltip.
* Tables in horizontal scroll areas: no sideways page scroll at 420 px (measured: 0 px overflow).
* Visible keyboard focus, reduced-motion respected; no inline styles.

## 3. Tests

`PEEP_REQUIRE_DB=1 pytest -q`: **1,590 passed**, 267 skipped (GD-01 spike); ruff and `openapi --check` clean (OpenAPI
regenerated for `StageRecordOut`). UI: lint, `tsc`, **24** unit tests, build. Playwright **3 passed** locally against this
branch's API (installed Chrome).

## 4. Author self-check (5 points), round 3

1. Requirements: PR-UI01B-013 fixed by one of the two behaviours the reviewer named as acceptable; nothing new approved.
2. Claims vs code: each row checked against the diff and a test.
3. Real public path: API tests through HTTP; Playwright against the built page and this branch's API.
4. Owner input recorded (PT-01/PT-02; visual remark) in this report and the handoff.
5. Defect class swept: every list read added in UI-01 re-checked for a unique pagination key (contexts: type order +
   key + id; parameters: path + definition + context + id; definitions, topologies, root types: deduplicated keys;
   stages: + idempotency key; revisions: time + id).
