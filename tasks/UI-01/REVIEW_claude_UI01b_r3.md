# UI-01b: independent review, round 3 (Claude)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work. Review only: nothing in the repository was edited, committed or pushed. |
| Date | 2026-12-08 |
| Branch / commit | `task/UI-01b` @ `6b875a308ab1fca0d4d9a9158b28e989760f921a` (diff `969384e..6b875a3`, 25 files, +616/−198) |
| Inputs read | RESULT_UI01b_r3.md. The full round-3 diff: models.py `StageRecordOut`; routes/structure.py and structure.py `list_stages`; test_ui01b_api.py; Structure.tsx, Parameters.tsx, Revision.tsx, App.tsx, Packages.tsx and the other pages; styles.css; main.tsx; package.json / lock; design.test.tsx, pages.test.tsx; e2e design/workspace specs; HANDOFF.md. For context: api/routes/ui.py (CSP, asset route), packages/fixtures labels |
| **Verdict** | **ACCEPT_WITH_OBSERVATIONS** (no CRITICAL or MAJOR; 1 MINOR, 4 OBSERVATIONS) |

## Validation run

| Check | Result |
|---|---|
| `PEEP_REQUIRE_DB=1 pytest -q` (own PG 16 on 5546; `peep` imported from the clone) | **1590 passed, 267 skipped** (matches RESULT r3) |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 -m peep.api.openapi --check` | up to date (regenerated for `StageRecordOut`) |
| UI `npm ci && lint && typecheck && test && build` | all pass; **24** unit tests. The build emits the IBM Plex `.woff2` / `.woff` files into `dist/assets` (5 faces) |
| CI run 47995799190 (head 6b875a3) | **success**. `test`: 1590 passed / 267 skipped. `ui`: green. `stack`: Playwright 3 passed (workspace, full design flow, two-tab conflict) |
| Fonts vs CSP | The CSP has `font-src 'self'` and `style-src 'self'`. The @fontsource CSS is bundled into the Vite CSS file, and the fonts are served by `/assets/{name}` (no `/` in hashed names, so they pass the path guard). Python `mimetypes` gives `font/woff2` for `.woff2`. For `.woff` it gives none (served as `application/octet-stream`); I checked this on 3.13 only, the image runs 3.12. Harmless: `nosniff` does not block fonts, and browsers load the woff2 first. |

## Closure of round-2 findings

| ID | Status | Evidence |
|---|---|---|
| PR-UI01B-013 (MAJOR) | **VERIFIED_CLOSED** | Every recorded instantiation is listed with its outcome. UNDETERMINED records return `counts: null` (models.py `StageRecordOut`; routes/structure.py:64-74). The cursor key is (stage path, INSTANTIATED first, idempotency key), which is unique because it is the primary key of `structure_operation`. The page shows a "Result" column with "built" / "not built" and the finding codes, puts "—" in every count cell of a stage that was not built, and gives `data-count` only to built rows (Structure.tsx:75-95). React keys are unique. The API test covers UNDETERMINED then INSTANTIATED at the same path: order, counts null, findings present, and `limit=1` paging equal to the full list. A unit test checks the "not built" row. This matches option (b) of my round-2 report. |
| PR-UI01B-014 | **VERIFIED_CLOSED** | The kept lock stage now matches `definition_version === def.package_version` as well as the key (Parameters.tsx:108-109). |
| PR-UI01B-015 | **VERIFIED_CLOSED** | Playwright now waits for the result box `^Structure check: (no findings|\d+ findings?)` after the check (design.spec.ts:111), green in CI. |

## New findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| PR-UI01B-016 | MINOR | ui/src/pages/Revision.tsx:76-85; ui/src/App.tsx:49-50 | The new tabs only partly follow the ARIA tabs pattern: (a) no `id`/`aria-controls` on the tabs and no `aria-labelledby` on the single `role="tabpanel"`, so the panel has no accessible name; (b) no arrow-key movement and no roving `tabindex`, so every tab is a separate Tab stop; (c) the "Reload" button sits inside `role="tablist"`, which may contain only tabs. Also, the rail marks "Projects" `aria-current="page"` on every page that is not the packages page (project, variant and design pages too). The tree itself is fine: native `<details>/<summary>`, with full paths as tooltips. | Code reading | Give each tab an id and `aria-controls`, give the panel `aria-labelledby`, add Left/Right/Home/End keys with `tabindex={selected ? 0 : -1}`, and move Reload out of the tablist. Set `aria-current` only on the actual list page (or use `aria-current="location"` for section membership). |
| PR-UI01B-017 | OBSERVATION | ui/src/pages/Revision.tsx:14-17 (`shortLabel`), used by Packages.tsx and the design Lockfile tab | Cutting at the first `.`, `;` or `:` leaves half-sentences from the shipped labels: `sys.roots` → "GC-02 (APPROVED):"; `topo.cells` → "SRC WP4A §17.1, with these documented changes:"; `topo.inverters` → "…with these documented changes:". The text is real package text with the full label as tooltip, and the FIXTURE badge stays beside it. But "GC-02 (APPROVED):" on its own next to a FIXTURE package can be read as "this package is approved". | node run of `shortLabel` over packages/fixtures | Split only at a sentence end (". "), or truncate the full label at about 80 characters with "…", so that no fragment ends in a colon. |
| PR-UI01B-018 | OBSERVATION | ui/src/pages.test.tsx:35-40; ui/e2e/design.spec.ts:77 | Some assertions got weaker with the redesign. The per-package FIXTURE badge (now on the Lockfile tab) is no longer asserted: the count went from ≥2 to ≥1 (only the title-block badge), and the new check is the label tooltip, not the badge. The tree check went from `toContainText` to `toBeAttached` because `leg[C]` starts collapsed. Nothing is wrong today. | Diff | In pages.test, after opening the Lockfile tab, assert a FIXTURE badge in the package row. In Playwright, expand one node and check it is visible. |
| PR-UI01B-019 | OBSERVATION | ui/src/pages/Revision.tsx:89-110 (conditional tab rendering) | Inactive tabs are unmounted, so switching tabs drops what the user typed in the parameter form and the shown structure-check, freeze or lockfile-verify results. Nothing wrong is shown (the results come back only from a new action), but the user may lose input. | Code reading | Keep the panels mounted and hide them (`hidden`), or accept and note it. |
| PR-UI01B-020 | OBSERVATION | docs/install/WINDOWS_DOCKER_DESKTOP.md (Status line); new dependency `@fontsource/*` | (a) HANDOFF now records PT-01/PT-02 as passed on the owner's PC (owner message of 10:56 IST, quoted in RESULT r3), but the install guide still says "Not yet followed on Windows". (b) IBM Plex is OFL-1.1. The WOFF files carry the font's own metadata, but no licence text is shipped with the built page. That is normally acceptable under OFL, and PEEP has tracked licences before (OI-050). | Diff; repo grep | Update the guide's status line when the owner confirms. Optionally add the OFL notice to the image or a NOTICE file. |

## What the redesign shows: checked against round 2

| Item | Still shown? |
|---|---|
| State (+ freeze class) | Yes: title block, `StateBadge` + class |
| Version | Yes: title block, with the explanation as tooltip (asserted in Playwright via the title) |
| FIXTURE warning | Yes: title-block badge **and** the full-width banner (text shortened, meaning kept: "contain FIXTURE test data … not for real design decisions") |
| Started from (parent) | Yes: title block, link |
| Created / frozen / rejected times; content and lockfile hashes (UNKNOWN when missing) | Yes: "Revision record" card on the "Review and freeze" tab (unit test checks the two UNKNOWNs) |
| Packages pinned (with per-package FIXTURE badge and label) | Yes: Lockfile tab (label shortened, see PR-UI01B-017). The title block says "none pinned" or "N packages" |
| Conflict notice / write errors / IN_REVIEW note | Yes: above the tabs, so visible on every tab. Tab state survives the reload after a conflict (Playwright conflict test green) |
| Structure findings, stage counts, tree counts | Yes: Structure tab; tree counts text unchanged plus a key to the chips |
| Freeze result / refusal | Yes: Lifecycle unchanged |
| Statements without data | None found. "none given (provenance)" in the grid is accurate. "No structure yet. Start by adding the system root." is guidance. |

## Acceptance criteria (§4, UI-01b scope), round 3

| # | Status |
|---|---|
| 1 Real API; UNKNOWN shown; nothing invented | Met (stage-count zeros removed; hashes still shown as UNKNOWN when missing) |
| 2 Playwright full flow incl. F.11 counts | Met (CI green) |
| 3 Edit check, UI part | Met |
| 5 ROUTE_MAP + OpenAPI | Met |
| 6 Security (CSP unchanged; fonts self-hosted; passkey deferred, OI-061) | Met |
| 7 CI | Met (run 47995799190) |
| 8 Install guide | Met; status line wording, see PR-UI01B-020 |

## RESULT_UI01b_r3.md: claims vs evidence

| Claim | Verdict |
|---|---|
| 1,590 passed / 267 skipped; 24 UI tests; Playwright 3 passed | True (local and CI) |
| PR-UI01B-013 fixed, option (b), counts null, unique key, tests | True |
| PR-UI01B-014, -015 fixed | True |
| Fonts bundled, served from `/assets`, CSP `font-src 'self'` holds | True (build output, ui.py CSP and asset route) |
| Navigation rail, title block, tabs, collapsible tree, narrow-screen layout, focus ring, reduced motion, no inline styles | Present in the code (styles.css `:focus-visible`, `prefers-reduced-motion`, `@media` rail collapse). The "0 px overflow at 420 px" measurement was not re-measured by me |
| Every UI-01 list read has a unique pagination key | True for contexts, parameters, definitions, topologies, root types, stages and revisions as listed |
| PT-01/PT-02 passed on the owner's PC | Recorded from the owner's message; not verifiable by me |

## Items I could not verify

* Playwright locally (I relied on CI); the narrow-screen measurement; visual appearance.
* The owner's PT-01/PT-02 results on Windows.
* The `.woff` MIME type under the image's Python 3.12 (I checked 3.13: `.woff2` gives `font/woff2`, `.woff` gives none). It has no functional effect.

## Decisions that need the owner (plain language)

* None blocking. Optional: decide whether the shortened package labels should cut only at a full stop (PR-UI01B-017), and whether to ship the font licence text with the image (PR-UI01B-020).
