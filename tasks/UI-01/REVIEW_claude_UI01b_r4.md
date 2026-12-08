# UI-01b: independent review, round 4 (Claude)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work. Review only: nothing in the repository was edited, committed or pushed. |
| Date | 2026-12-08 |
| Branch / commit | `task/UI-01b` @ `7d5a9beb2cec5b7af1922c1441265b22318efae5` (diff `6b875a3..7d5a9be`, 13 files, +360/−19; no Python changes) |
| Inputs read | RESULT_UI01b_r4.md; the full diff (Revision.tsx, App.tsx, styles.css, design.test.tsx, pages.test.tsx, e2e/design.spec.ts, Dockerfile, ui/licenses/*, install guide status line); `.dockerignore`; the design components, checked for element ids and data loads |
| **Verdict** | **ACCEPT_WITH_OBSERVATIONS**: every round-3 item is closed; two new OBSERVATIONS; no CRITICAL, MAJOR or MINOR |

## Validation run

| Check | Result |
|---|---|
| UI `npm ci && lint && typecheck && test && build` | all pass; **25** unit tests (matches RESULT r4) |
| Full pytest | not re-run locally (no Python changed). CI `test` job on this head: **1590 passed, 267 skipped** |
| CI run 47996873995 (head 7d5a9be) | **success**: `test`, `ui` and `stack` all green. The `stack` image build ran `COPY ui/licenses ./licenses/ui-fonts`. Playwright 3 passed (workspace, full design flow, two-tab conflict) |
| Licence texts | `ui/licenses/IBM-Plex-{Sans,Mono}-OFL-1.1.txt` match the licence files of the installed `@fontsource` packages (no difference after the header lines). `.dockerignore` does not exclude `ui/licenses`. |

## Closure of round-3 findings

| ID | Status | Evidence |
|---|---|---|
| PR-UI01B-016 | **VERIFIED_CLOSED** | Tabs have `id="tab-…"`, `aria-controls="panel-…"` and roving `tabIndex`. Left/Right/Home/End keys select the tab and move focus (Revision.tsx:69-85). Each panel has `role="tabpanel"`, `id` and `aria-labelledby`. Reload now sits outside the tablist (in `.tabbar`). The rail sets `aria-current="page"` only on the projects list, `"location"` inside the projects section, and nothing on the packages page (App.tsx:42-51). |
| PR-UI01B-017 | **VERIFIED_CLOSED** | `shortLabel` returns either a whole first sentence ending in ". " or a cut at a word with " …". On the shipped labels: "GC-02 (APPROVED): one root type sys.product_root owned by WP4A, with ports declared per …", "SRC WP4A §17.1, with these documented changes: applicability and interlocks converted …", and short sentences kept whole. No fragment ends in ":" or ";". A unit test runs it over every fixture label. |
| PR-UI01B-018 | **VERIFIED_CLOSED** | pages.test checks that the package's own row contains FIXTURE. Playwright clicks the `leg[C]` summary and checks that `S_lo` is visible (green in CI). |
| PR-UI01B-019 | **VERIFIED_CLOSED** | All four panels stay mounted and use `hidden` when not selected. No stylesheet rule overrides `[hidden]` or targets the panel divs. The Playwright role queries, which skip hidden elements, still pass. |
| PR-UI01B-020 | **VERIFIED_CLOSED** | The install guide status now reads "PT-01 (install) and PT-02 (health) passed … PT-03…PT-09 still open". The OFL texts and a README are in `ui/licenses/` and are copied to `/app/licenses/ui-fonts` (Dockerfile:20; COPY step seen in the CI log). |

## New findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| PR-UI01B-021 | OBSERVATION | ui/src/pages/Revision.tsx:89-100 (all panels mounted); Structure.tsx `els:` and Parameters.tsx `pel:` loads | Because every panel is now mounted, every load runs at page open and again after every edit. That includes the hidden Parameters tab (contexts, parameter values, definitions, elements) and the lockfile area. The element list is read twice per version: once by Structure (`els:` key) and once by the entry form (`pel:` key). Nothing wrong is shown; it costs extra requests on a local single-user install. | Code reading | Optionally share one element read between Structure and the entry form, or load a panel only after its first visit and keep it mounted afterwards. |
| PR-UI01B-022 | OBSERVATION | ui/src/styles.css:135 (`.label-short { max-width: 34ch; text-overflow: ellipsis }`); design.test.tsx "package labels" | The stylesheet clips the shortened label again, at about 34 characters, with the browser's own "…". So what the user sees is shorter than what the ≤92-character unit test checks; for example sys.roots shows roughly "GC-02 (APPROVED): one root type s…". There is no misleading fragment (an ellipsis is always visible, and the full label is the tooltip), but the test does not cover what is displayed. | Code reading | Accept, or widen `.label-short` so that the `shortLabel` text is what is visible. |

Other checks with no finding:
* **Duplicate ids:** tab and panel ids (`tab-*`, `panel-*`) do not clash with the card ids (`structure`, `parameters`, `lifecycle`, `lockfile`) or the datalist `opt-*`.
* **Nothing that should show is hidden:** the conflict notice, write errors, the IN_REVIEW note, the FIXTURE banner and the title block all sit outside the panels.
* **Keyboard handler:** it is attached to the tablist only, so it cannot catch keys typed in form inputs.

## Acceptance criteria (§4, UI-01b scope)

All met as in round 3. The round-4 changes affect only how the page is presented and its accessibility; CI is green on 7d5a9be.

## RESULT_UI01b_r4.md: claims vs evidence

| Claim | Verdict |
|---|---|
| 25 UI unit tests; lint, tsc, build; Playwright 3 passed | True (local UI checks; Playwright in CI) |
| No Python code changed (1,590 / 267 from round 3) | True (diff has no Python files); CI `test` on this head gives the same count |
| PR-UI01B-016…020 fixed as described | True (see closure table) |

## Items I could not verify

* Playwright locally (I relied on CI); how the redesign looks; screen-reader behaviour beyond reading the code.

## Decisions that need the owner (plain language)

* None. The branch is ready for the owner's merge decision. The two observations above are optional polish.
