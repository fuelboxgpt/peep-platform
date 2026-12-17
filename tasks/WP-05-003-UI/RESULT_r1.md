# WT-3 result — PH-05 UI (dual mode, V-model board, trace links, I3 review and sign-off)

Branch `task/WT-3-UI` (worktree `C:\PEEP\worktrees\wt-3`), based on `dev/PH-05` at `01b7597`. Author: Claude
(model tier fable, as the stage plan assigns). Date: 2026-12-16. Status: **built, handed over for independent review;
not reviewed, not approved, not pushed.**

Authority: `tasks/PH-05/STAGE_PLAN.md` §2 (WT-3 column), ADR-089 §2a / §4 / §8, ADR-090, and the locked bodies in
`src/peep/api/models_ph05.py`. Nothing outside `ui/` and this file was changed; `tools/orchestrator/`, `src/`,
`migrations/`, `packages/` and `contracts/` are untouched.

## 1. What was built

| # | Asked | Where | What it does |
|---|---|---|---|
| 1 | Dual-mode switcher and badge | `ui/src/components/ph05/ModeSwitcher.tsx`, `shared.tsx` (`ModeBadge`); used in `ui/src/pages/Variant.tsx` | Badge "Mode A · GENERAL_PE" or "Mode B · AUTOMOTIVE_ISO26262_ASPICE" plus the ASIL level. Switcher: two modes; Mode B needs an ASIL level chosen from QM, ASIL A–D, SEooC (none pre-chosen); leaving Mode B needs a decision record `ADR-nnn` / `DR-nnn`. Writes `PUT /variants/{id}/compliance-profile` (`CompliancePolicyIn`). |
| 2a | V-model stage board | `ui/src/pages/VModel.tsx`, `components/ph05/StageBoard.tsx` | Address `#/revisions/{id}/vmodel`. The seven stages of `VModelBoardOut` drawn as a V (pairing taken from the board's `verified_by`); per work product: process group, ASIL, suspect-in / suspect-out badges, review state, latest round, link to its review. Mode B release blockers are listed as PEEP sends them. |
| 2b | Required standard work products | `components/ph05/StandardProducts.tsx` | Lists the work products of every loaded standard package (`GET /standards`, `GET /standards/{id}/{version}`): id, name, clauses, process group. See open question Q-1. |
| 2c | Trace-link matrix, suspect badges, confirm/clear | `components/ph05/TraceMatrix.tsx` | One row per link (source → link type → target), names resolved from the board. Suspect links carry a warning badge; "Confirm and clear" posts `TraceConfirmationIn` (`change_id` = the link's `suspect_change_id`, rationale required), then reads the board and links again. Filter "suspect only". |
| 2d | I3 review / sign-off panel | `ui/src/pages/Reviews.tsx`, `components/ph05/ReviewPanel.tsx` | Address `#/revisions/{id}/reviews[/{work product}]`. Review rounds with findings and an "Independent (I3)" / "Not independent" badge; form posts `ReviewRoundIn`; sign-off form posts `ApprovalIn` on the latest round. 403 `APPROVAL_POLICY_VIOLATION` is shown with PEEP's text and a plain explanation. |
| – | API types and calls | `ui/src/api.ts` (PH-05 block only; `Variant` gained the three optional profile fields) | Types mirror `models_ph05.py`; calls in `ph05.*`. |
| – | Styles | `ui/src/components/ph05/ph05.css` | New file; `styles.css` unchanged. |
| – | Tests (written, **not run** — see §3) | `ui/src/wt3.ph05.test.tsx` | 10 vitest cases against mocked locked bodies, FIXTURE data only. |

Rules kept: UNKNOWN is never defaulted (a variant without a stated profile shows "Mode UNKNOWN", a Mode B work product
without ASIL shows "ASIL not set"; author, verdict, severity, role and decision start empty). No standard clause, name
or value is written in the UI; standard content is shown only as the packages give it. While WT-1 / WT-2 routes
answer 501 the pages say "Not built yet" instead of failing.

## 2. Mode rules as shown in the UI

- **Mode A:** suspect links and reviews are information only; `SELF_APPROVED` is offered; a self-review is recorded
  with a note that it never satisfies an independent-review gate.
- **Mode B:** `SELF_APPROVED` is disabled in the sign-off form; naming yourself as author raises a warning before the
  post; the server and database (migration 0028) remain the authority and every refusal is shown as given. The UI
  does not enforce independence by itself and must not be read as doing so.

## 3. Commands run and real output

Owner speed rule for this task: only `npm run build` in `ui/`; no backend suite, no push, no merge.

| Command | Result |
|---|---|
| `npm ci --no-audit --no-fund` in `ui/` | exit 0 (the worktree had no `node_modules`; needed before any build) |
| `npm run build` (1st) | **failed**: `src/components/ph05/ReviewPanel.tsx(128,19): error TS2367` (a redundant comparison). Fixed. |
| `npm run build` (2nd) | **passed**: `tsc --noEmit` clean, `vite build` "67 modules transformed … ✓ built in 9.95s"; `dist/assets/index-*.js` 351.04 kB (gzip 102.32 kB), `index-*.css` 14.96 kB |

Notes on the run:
- Wall time of the passing build was about 55 s on this machine (type check plus bundle), not under 15 s; the Vite
  step alone took 9.95 s.
- Vite printed: "You are using Node.js 20.11.0. Vite requires Node.js version 20.19+ or 22.12+." The build still
  completed. Not changed here (machine setup).

**Not run** (by the speed rule): `npm test` (vitest, including the new `wt3.ph05.test.tsx` and the existing page
tests that render `VariantPage`), `npm run lint`, `npm run e2e`, `pytest`, `ruff`. The new test file is type-checked
by the build but has never been executed, so treat it as unproven. CLAUDE.md / DR-087 asks for the full suite before
a commit outside the records list; this commit departs from that on the owner's instruction for this task and says so
in its message. The suite must run before this branch merges.

### 3a. Follow-up run of the UI checks (owner asked, 2026-12-16)

| Command | Result |
|---|---|
| `npx eslint .` in `ui/` | **passed**: exit 0, no findings |
| `npm test` (vitest) | **could not run**: no test file starts. Vitest reports `Error: require() of ES Module …/@csstools/css-calc/dist/index.mjs not supported` (`ERR_REQUIRE_ESM`, from jsdom 27's dependencies) and then hangs; the run was stopped after more than 6 minutes. |

Cause: this machine has Node.js 20.11.0 only; jsdom 27 and Vite 7 need 20.19+ or 22.12+. The same error stops the
existing `src/route.test.ts`, so it is the machine, not the WT-3 change. All UI unit tests, old and new, remain
**unrun on this machine**; Q-3 (update Node) now blocks Q-2.

## 4. Departures from the stage plan's "owns" list (PROPOSED, for the reviewer)

| ID | Departure | Why |
|---|---|---|
| N-01 | `ui/src/route.ts` and `ui/src/App.tsx` edited (two routes, two imports, two `case` lines) | The two new pages are unreachable without a route; the plan's list names the pages but not the router. |
| N-02 | `ui/src/pages/Variant.tsx`: besides the mode selector, the designs table gained a "V-model" column with links to the board and reviews | Entry point to the new pages without touching `Revision.tsx`. |
| N-03 | Trace "matrix" is a link table (one row per link), not a source × target grid | A grid grows with sources × targets and hides the confirm form; the table carries the same information. Say if a grid is wanted. |
| N-04 | The review form blocks an accepting verdict with a Blocker / Major finding before posting | Same rule as `REVIEW_VERDICT_INCONSISTENT`; saves a round trip. The server stays the authority. |
| N-05 | No `ui/e2e/ph05*` yet | The plan runs e2e once WT-1 merges; the routes answer 501 until then. |

## 5. Open questions (owner)

| ID | Question | Options (recommended first) | Impact |
|---|---|---|---|
| Q-1 | The locked `StandardWorkProductOut` has a process group but no V-model stage, so "required work products per stage" cannot be shown without inventing a mapping. | (a) Keep the list grouped by standard, as built. (b) Contract amendment on `main`: add `v_stage` to the standard work product (WT-2 fills it from the licensed text), then the board shows them per stage with a "missing" mark. | (b) is what the request literally asks; it needs an owner-approved amendment and a WT-2 change. |
| Q-2 | Run the skipped checks (`npm test`, `npm run lint`) now, in this worktree? | (a) Yes, before the review. (b) Leave to the reviewer. | About a minute; finds any fault in the unrun tests early. |
| Q-3 | Node 20.11.0 is below what Vite 7 asks for. | (a) Update Node on this machine to 20.19+ / 22.12+. (b) Leave. | Warning only today. |

## 6. Trace (Mode B work)

No `REQ-*` / `TC-*` IDs were given to WT-3 in the stage plan, so none is cited; this is a gap for the reviewer to
judge, not something to fill by inventing IDs. Design elements → tests: mode switcher → "mode switcher" cases; board
and suspect badges → "V-model board" cases; I3 forms and 403 → "review and sign-off" cases (all in
`ui/src/wt3.ph05.test.tsx`, unrun).

## 7. Hand-over

Independent review by a fresh session with skill `peep-i3-reviewer`. Push, pull request and merge wait for the owner.
