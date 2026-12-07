# UI-01a: independent review, round 2 re-check (Claude)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work. This is a review only: nothing in the repository was edited, committed or pushed. |
| Date | 2026-12-08 |
| Branch / commit | `task/UI-01a` at `2c1358390726a0c9273272c0d1aa2e9436f62877`. Diff reviewed: `2b42c72..2c13583`. Round 1 covered `d8b97bf..067788d`, plus the CI-only change in `2b42c72`. |
| Inputs read | `tasks/UI-01/RESULT_UI01a_r2.md`; `tasks/UI-01/DECISIONS.md` (second table: owner card of 2026-12-08 ~01:45 IST); `TASK_PACKET.md` rev 0.2.1; `PREREVIEW_claude_UI01a_r1.md` as committed; the full diff (`src/peep/revision/{service,state_port}.py`, `api/app.py`, `tests/db/test_ui01a_api.py`, `tests/api/test_api_contract.py`, `ui/eslint.config.js`, `ui/src/{App.tsx,lint.test.ts,pages.test.tsx,pages/Variant.tsx,styles.css}`); the freeze path in context (`request_freeze`, `_evaluate_and_store`, TR-4 in migration 0001); GitHub Actions run 47911589900 |
| Verdict | **ACCEPT_WITH_OBSERVATIONS** |

There are no CRITICAL or MAJOR findings. Nine round-1 findings are verified closed and three are accepted as recorded. There are two new OBSERVATIONs.

## Validation run

| Command | Result |
|---|---|
| `python3 -m pytest -q` with `PEEP_REQUIRE_DB=1`, own PostgreSQL 16 on port 5545, `PYTHONPATH` set to the clone | **1568 passed, 267 skipped** (148 s). This matches RESULT r2 (1,568 = 1,566 + 2 new tests). |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| UI: `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` | Lint: exit 0. `tsc`: exit 0. Tests: **16 passed** in 4 files (pages 8, api 4, lint 2, route 2). Build: OK. |
| Lint probe, run on a copy of `ui/` | Planted `d.innerHTML = s` and `dangerouslySetInnerHTML` are both reported (eslint exits 1). The computed form `d["innerHTML"]` is not reported (PR-UI01A-014). |
| CI for 2c13583: `gh api …/actions/runs?branch=task/UI-01a` → run 47911589900 | `test` success, `ui` success, `stack` success. Playwright `workspace.spec.ts`: "1 passed" on the runner's Chrome. |
| CI for 2b42c72 (run 47908591978) and 067788d (run 47907639129) | success; failure (for history, see PR-UI01A-001) |

## Closure of round-1 findings

| ID | Status | Evidence |
|---|---|---|
| PR-UI01A-001 | VERIFIED_CLOSED | RESULT r2 corrects the wrong round-1 claim ("CI downloads Chromium") and names the failed run. Since `2b42c72`, CI runs the browser test on the runner's Chrome. It is green on 2b42c72 and on 2c13583 (run 47911589900, Playwright 1 passed). |
| PR-UI01A-002 | VERIFIED_CLOSED | Fixed as the owner answered ("A refused freeze checks the version but does not raise it; only a passed freeze does"). The new `claim_edit(..., raise_version=False)` (`state_port.py:59-60`) locks the row FOR UPDATE and compares `If-Match`. It then returns before the version UPDATE and before writing to `_CLAIMED`, so a refusal sends no ETag. `request_freeze` uses it (`service.py:279`). `_evaluate_and_store` raises the version only on the pass branch (`service.py:304`): `claim_edit(c, revision, None)` runs before `_transition` and before the FROZEN UPDATE. At that point the row is IN_REVIEW and the state is unchanged, so TR-4 allows it. The FROZEN UPDATE that follows changes state, freeze fields and hashes but not `version`, and TR-4 allows IN_REVIEW→FROZEN. `_evaluate_and_store` has one caller only (`service.py:280`). New test `test_refused_freeze_checks_but_does_not_raise_the_version` checks four things: a stale tag still gets 409; a refusal gets 409 FREEZE_POLICY_UNMET with no ETag and the version unchanged; the same tab can then `:return` with its old tag; the ETag is rev+1. The round-1 test `test_lifecycle_writes_check_if_match` still passes, which confirms a passed freeze answers with ETag `rev-(v+4)`. |
| PR-UI01A-003 | ACCEPTED_AS_RECORDED | The owner confirmed the move ("Confirm the move"). The packet is rev 0.2.1, and its Status row names the change and the decision. |
| PR-UI01A-004 | VERIFIED_CLOSED | `no-restricted-syntax` now reports `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `dangerouslySetInnerHTML` and `document.write`. My own planted probe confirms the first and fourth. The probe test `ui/src/lint.test.ts` runs the real ESLint configuration and fails if the rule is removed, because it expects one finding per planted line. One residual gap is recorded as PR-UI01A-014. |
| PR-UI01A-005 | VERIFIED_CLOSED | `Variant.tsx:55-59`: the text "no packages pinned yet" now depends on `packages.length === 0`. Otherwise the cell shows the package count, with the FIXTURE badge shown separately. A unit test covers a pinned package that is not FIXTURE. |
| PR-UI01A-006 | VERIFIED_CLOSED | `App.tsx`: a failed sign-out is caught and shown as "Sign-out failed. You are still signed in." with the problem details. A unit test covers a refused logout (403). |
| PR-UI01A-007 | ACCEPTED_AS_RECORDED | Recorded with no change; the author defers re-checking the state inside `claim_edit` to UI-01b. That is acceptable: as analysed in round 1, every interleaving is safe. |
| PR-UI01A-008 | VERIFIED_CLOSED | `service.py:514`: the verification replay uses `dataclasses.replace(ctx, expected_version=None)` before its first structure call. |
| PR-UI01A-009 | ACCEPTED_AS_RECORDED | Recorded as a follow-up for UI-01b, with the reason that upgrading failed with an npm resolver error (I did not reproduce it). The finding was an OBSERVATION; the affected packages are dev tools only, and runtime dependencies have 0 advisories. |
| PR-UI01A-010 | VERIFIED_CLOSED | The `app.py:81` comment is corrected. The normaliser in `test_api_contract.py:87` is kept, with a comment saying why. |
| PR-UI01A-011 | VERIFIED_CLOSED (recorded as a discrepancy) | RESULT r2 records the missing `revision_token` body field against the N.2 example and flags it for the S2 stage review. This is what CLAUDE.md requires: record, don't resolve silently. |
| PR-UI01A-012 | VERIFIED_CLOSED | When `/health` fails or reports `packages_complete: null`, the page now shows a neutral note ("could not be read right now", `role="status"`). A unit test covers a 503 health answer. The note is suppressed when `/packages` says `shipped_complete: true` (see PR-UI01A-013). |

## New findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| PR-UI01A-013 | OBSERVATION | `ui/src/App.tsx` (`PackagesBanner`, the `unknown` expression) | The "unknown" note is hidden whenever `/packages` reports `shipped_complete: true`, even if `/health` failed. This is reasonable, because the package list is an equally authoritative source for this signal. But it means a degraded health answer, for example a database problem seen by the health probe only, gives no hint on the page. Other pages would show their own errors in that state. | Code reading | None needed. Optionally, show health `status: "degraded"` separately in UI-01b. |
| PR-UI01A-014 | OBSERVATION | `ui/eslint.config.js` | The raw-HTML rule matches only dotted access (`property.name`). Computed access such as `d["innerHTML"] = s` and `document.writeln` pass the lint. Writing either one is unlikely to happen by accident. | Probe: `d["innerHTML"]` is not reported, while the dotted form is | Optionally add `MemberExpression[property.value=/^(innerHTML\|outerHTML\|insertAdjacentHTML)$/]` and `writeln` to the rule and the probe. |

New defects in the freeze path: none found. Points checked:
* The compare-only claim takes no part in `version_tx`, so the raise on pass correctly sees `mine = false` and adds exactly one to the version.
* The raise happens before the FROZEN update, as TR-4 requires.
* The idempotent replay of a stored freeze (passed or refused) still returns before any claim, with no ETag.
* The row is already locked by `_lock(...) FOR UPDATE`, so the two `claim_edit` calls add no new lock ordering.
* The ETag after a passed freeze comes from the second claim, inside the committed transaction.

## Acceptance criteria (TASK_PACKET §4, UI-01a scope)

The status from round 1 is unchanged, except as follows:
* Criterion 2 (workspace Playwright in CI) and criterion 7 (all checks in CI): now **met** at 2c13583.
* Criterion 3, the UI's own 409 handling: confirmed by the owner as UI-01b scope.
* Out of scope, as before (UI-01b): N-113, N-114, N-118, the engineering pages, the full criterion-2 flow.

## Claims vs evidence (RESULT_UI01a_r2.md)

| Claim | Evidence |
|---|---|
| 1,568 passed, 267 skipped; 16 UI unit tests | Confirmed |
| "14 sites; only freeze compares without raising" | Confirmed. Only freeze compares without raising; there is now one extra raise-only call on the freeze pass branch (`service.py:304`, expected `None`). |
| Each finding's disposition | Confirmed as tabled above |
| "CI result recorded after the push" | CI on 2c13583 is green (run 47911589900) |

## Not verified

* The npm resolver failure given as the reason to defer PR-UI01A-009. I did not reproduce it.
* Concurrent HTTP writers were again checked by reading the code, not by running two connections at once.
* The Windows install steps (owner PT checks).

## Decisions that need the owner

None new. The three round-1 questions are answered in `DECISIONS.md` (2026-12-08 ~01:45 IST), and the code follows those answers word for word.
