# UI-01a — result report, round 2 (response to the independent pre-review, round 1)

| Field | Value |
|---|---|
| Review answered | `PREREVIEW_claude_UI01a_r1.md` (ACCEPT_WITH_OBSERVATIONS; 6 MINOR, 6 OBSERVATION) |
| Owner answers | `DECISIONS.md`, card of 2026-12-08 ~01:45 IST: refused freeze does not raise the version; If-Match optional for now; the packet edit confirmed (rev 0.2.1) |
| Tests | `PEEP_REQUIRE_DB=1 pytest -q`: **1,568 passed**, 267 skipped (GD-01 spike, run in CI). UI: lint, `tsc --noEmit`, **16** unit tests (was 11), build. CI result recorded after the push. |

## Finding by finding

| ID | Disposition | What changed |
|---|---|---|
| PR-UI01A-001 | Fixed | Round-1 RESULT said "CI downloads Chromium": wrong. The first CI run (47907639129, `067788d`) failed because Playwright 1.57 cannot install Chromium on the ubuntu-26.04 runner; since `2b42c72` CI runs the browser test on the runner's installed Google Chrome (`PEEP_E2E_CHANNEL: chrome`), green in run 47908591978. Locally the test runs on the installed Chrome too. |
| PR-UI01A-002 | Fixed per owner answer | `claim_edit(..., raise_version=False)` compares If-Match and locks the row; `request_freeze` uses it, and `_evaluate_and_store` raises the version only when the freeze passes, before the state change (TR-4 makes a FROZEN row immutable). Test `test_refused_freeze_checks_but_does_not_raise_the_version`: stale tag still 409; refusal leaves the version and sends no ETag; the same tab then returns the design with its old tag. |
| PR-UI01A-003 | Closed by the owner | Owner confirmed the move of the UI's 409 handling to UI-01b; the packet is rev 0.2.1 with a note naming the change and the decision. |
| PR-UI01A-004 | Fixed | `ui/eslint.config.js`: `no-restricted-syntax` on `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `dangerouslySetInnerHTML`, `document.write`. Probe test `ui/src/lint.test.ts` plants each one and requires the rule to fire, and checks that `textContent` passes. |
| PR-UI01A-005 | Fixed | Variant page "Data" column: "no packages pinned yet" only when `packages` is empty; otherwise the package count; the FIXTURE badge separately. Unit test with a non-FIXTURE pinned package. |
| PR-UI01A-006 | Fixed | Sign-out errors are caught and shown ("Sign-out failed. You are still signed in." + the problem). Unit test with a refused logout. |
| PR-UI01A-007 | Recorded, no change | Safe in every interleaving, as the reviewer showed (TR-3/TR-4 refuse and roll back). "State errors first" holds outside a race; with a concurrent submit the writer may get REVISION_CONFLICT instead. Re-checking state inside `claim_edit` is left for UI-01b, where the UI starts writing. |
| PR-UI01A-008 | Fixed | The verification replay runs with `expected_version=None` on its scratch revision. |
| PR-UI01A-009 | Follow-up | Raising vite / vitest / typescript-eslint to patched versions makes npm 10.9.9 fail (`Cannot read properties of null (reading 'edgesOut')` while resolving jsdom's optional `@napi-rs/canvas`). Dev and test tools only; the image ships only `dist/`; runtime dependencies have 0 advisories; the dev server binds to 127.0.0.1. Planned with UI-01b (try a newer npm or an override). |
| PR-UI01A-010 | Fixed | `app.py` comment corrected; the ROUTE_MAP normaliser kept with a comment saying why (a converter route cannot slip past the map). |
| PR-UI01A-011 | Recorded as a discrepancy | N.2's example response for `PUT /parameters` carries a body field `"revision_token": "rev-13"` beside `ETag`. The implementation sends the header on every revision write and `version` / `etag` on `GET /revisions/{id}`, but no `revision_token` body field. The architecture text is an example, not a schema; adding the field on every write response is a small change offered for UI-01b if wanted. Not resolved silently: listed here for the S2 stage review. |
| PR-UI01A-012 | Fixed | When `/health` fails or reports `packages_complete: null`, the page shows a neutral "The state of the knowledge packages could not be read right now." note instead of nothing. Unit test with a 503 health answer. |

Also added: `test_failed_write_with_current_if_match_leaves_the_version` (the reviewer's "not verified" item: a failed write
rolls back the version with it).

## Author self-check (5 points), round 2

1. Requirements vs sources: owner answers applied as worded (freeze raises only on pass; If-Match optional; rev 0.2.1).
2. Claims vs code: each row above checked against the diff and a test; the round-1 CI claim corrected.
3. Real public path: new tests go through HTTP against PostgreSQL; UI tests through the rendered components and the
   real ESLint configuration.
4. Owner decisions word for word: `DECISIONS.md` second table quotes the card.
5. Defect classes swept: `claim_edit` callers re-read (14 sites; only freeze compares without raising); raw-HTML APIs
   now blocked repository-wide in `ui/` by lint; other UI statements made without data behind them searched (none
   besides PR-UI01A-005).
