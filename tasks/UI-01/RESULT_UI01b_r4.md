# UI-01b — result report, round 4 (observations of review round 3)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_UI01b_r3.md` (ACCEPT_WITH_OBSERVATIONS: 1 MINOR, 4 OBSERVATIONS) |
| Tests | UI: lint, `tsc`, **25** unit tests, build; Playwright **3 passed** locally against this branch's API. No Python code changed since round 3 (1,590 passed, 267 skipped there) |

| ID | Disposition | What changed |
|---|---|---|
| PR-UI01B-016 | Fixed | Tabs follow the ARIA tabs pattern: ids, `aria-controls`, panels with `aria-labelledby`, roving `tabindex`, Left/Right/Home/End keys; Reload moved out of the tablist. The rail marks Projects `aria-current="page"` only on the projects list and `"location"` inside a project, product, variant or design |
| PR-UI01B-017 | Fixed | `shortLabel` keeps a first sentence only when it ends with ". "; otherwise it cuts the label at a word and adds " …"; never a fragment ending in ":" or ";". A unit test runs it over every shipped package label (real text, at most 92 characters, no trailing colon) |
| PR-UI01B-018 | Fixed | The page test asserts the package row's own FIXTURE badge on the Lockfile tab; Playwright expands `leg[C]` and checks `S_lo` is visible |
| PR-UI01B-019 | Fixed | Tab panels stay mounted (`hidden` when not selected), so typed input and shown results survive a tab switch |
| PR-UI01B-020 | Fixed | Install guide status line records PT-01/PT-02 passed on the owner's PC (2026-12-08); the IBM Plex OFL-1.1 licence texts are in `ui/licenses/` and copied into the image at `/app/licenses/ui-fonts` |
