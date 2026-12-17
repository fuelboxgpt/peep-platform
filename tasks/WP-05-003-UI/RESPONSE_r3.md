# WP-05-003-UI — author's response, fix round 3 (review REV-WP-05-003-UI-R2)

Author: Claude (Sonnet 5.5 session, started by the coordinating session; not a reviewer). Date: 2026-12-17.
Branch `task/WT-3-UI`, worktree `C:\PEEP\worktrees\wt-3`; start `803c5bf` (review R2 commit on `a7fafc9`, PR #83).
Not pushed by the author (the coordinator pushes). Last fix round allowed.
Sources: `REV-WP-05-003-UI-R2.md` (REWORK_REQUIRED: FND-011 Major, FND-012 and FND-013 Minor); `RESPONSE_r2.md`;
`DECISIONS.md`; the owner's answers D-6 and D-7 (chat 2026-12-17, passed on by the lead).
**No product code changed** in this round: `git diff 803c5bf -- ui/src ':!ui/src/wt3.ph05.test.tsx'` is empty.

## 1. Commits

| Commit | What |
|---|---|
| `461bd61` | Seven screen cases in `ui/src/wt3.ph05.test.tsx` for R-04, R-05, R-07, R-09, R-13, R-14, R-16 (FND-011). Tests only |
| (records commit, this file) | `TASK_BRIEF.md` §3 trace corrected (FND-012); `DECISIONS.md` N-09 owner-confirmed, D-6 and D-7 recorded (FND-013); this response |

## 2. Finding by finding

### FND-011 (Major) — seven single-line defects not caught by the screen tests

Added one case per item of the review's "Required fix", each through the rendered page against contract bodies
(FIXTURE data), titles as in the file:

| Review item | Survivor | New case (`ui/src/wt3.ph05.test.tsx`) | What it pins |
|---|---|---|---|
| (1) | R-13 | "a Mode B variant without an ASIL level reads ASIL UNKNOWN, never an ASIL value (FND-011, R-13)" | Variant page: the mode card and the page heading show "ASIL UNKNOWN" and no text `QM`, `ASIL A…D` or `SEooC` |
| (1) | R-13 | "a Mode B design without an ASIL level reads ASIL UNKNOWN, never an ASIL value (FND-011, R-13)" | V-model page: the same on the design's profile card and the heading |
| (2) | R-14 | "an UNKNOWN board says 'ASIL not set' for a work product without an ASIL (FND-011, R-14)" | UNKNOWN board: the V-DESIGN item without ASIL shows "ASIL not set" and no ASIL value |
| (3) | R-04 | "Mode B: a latest round PEEP derived as not independent is said not to count (FND-011, R-04)" | Sign-off form, Mode B, latest round `DERIVED`, `independent: false`, caller not an author: "The latest round is not independent. An approval resting on it does not count for the Mode B release gate", without the "declared" wording and without the "you are among the authors" warning |
| (4) | R-05 | "the next review round follows the highest recorded round, whatever order PEEP lists them in (FND-011, R-05)" | Rounds 2 and 1 listed in that order: heading "Record review round 3", body posts `round: 3` |
| (5) | R-07 | "a malformed owner decision record keeps 'Set profile' disabled (FND-011, R-07)" | Variant Mode B, Mode A chosen for an UNKNOWN design: `adr-092`, `ADR-92`, `DR-`, `ADR-092a`, `OWNER-ANSWERS-R1 A-23`, `FIXTURE` keep "Set profile" disabled; `DR-0611` enables it |
| (6) | R-09 | "SEooC: a design that is not in draft offers no assumption write (FND-011, R-09)" | `FROZEN` SEooC design: the read-only note, no button and no form in the assumptions card |
| (7) | R-16 | "SEooC: editing and deleting an assumption of use send If-Match (FND-011, R-16)" | Edit → `PUT …/assumptions-of-use/{id}` with `If-Match: "FIXTURE-ETAG-3"` and the full body; Delete → `DELETE …` with the same `If-Match` (the edit path had no case before) |

**Re-plant.** The jsdom cases need Node 22, which this computer lacks (Node `v20.11.0`; a local
`npx vitest run src/wt3.ph05.test.tsx` stops at `ERR_REQUIRE_ESM` before any test). The plants ran in CI instead:
scratch branch `scratch/WP-05-003-UI-R3-plants` off `461bd61` with one extra commit (`6fdc2ae`: a workflow `r3-plants`
and `.github/plants/apply.py`); the workflow ran on the push to that branch only (no pull request was needed: `ci.yml`
runs only on pull requests and on `main`). One job per plant on a clean checkout: the plant is one exact text
replacement that must match exactly once (an unapplied plant fails the job), then `npm run typecheck` (reported) and
`npx vitest run` on Node 22. Run **49999965806**, 13 jobs. The scratch branch was deleted from `origin` and locally
afterwards; it was never merged and never had a pull request. Each defect is written so that every name stays used, so
the type check passes and only the tests can catch it (the review's remark on R-07 and R-16).

| Plant | Defect (one line, alone) | Type check | Result (real output) | First failing case |
|---|---|---|---|---|
| CONTROL | nothing planted | passed | `Tests 192 passed (192)`; `✓ src/wt3.ph05.test.tsx (48 tests)` | — |
| R-04 | `ReviewPanel.tsx`: `notIndependent` also requires `latest.author_basis === "DECLARED"` | passed | KILLED, `1 failed \| 191 passed (192)` | "Mode B: a latest round PEEP derived as not independent is said not to count (FND-011, R-04)" |
| R-05 | `ReviewPanel.tsx`: `nextRound={1}` | passed | KILLED, `1 failed \| 191 passed` | "the next review round follows the highest recorded round, …(FND-011, R-05)" |
| R-05b | `ReviewPanel.tsx`: rounds no longer sorted (latest = last listed) | passed | KILLED, `1 failed \| 191 passed` | same as R-05 |
| R-07 | `RevisionProfile.tsx`: `refOk = … DECISION_REF.test(ref) \|\| ref.length > 0` (any text accepted) | passed | KILLED, `1 failed \| 191 passed` | "a malformed owner decision record keeps 'Set profile' disabled (FND-011, R-07)" |
| R-07b | `RevisionProfile.tsx`: `DECISION_REF` with flag `i` | passed | KILLED, `1 failed \| 191 passed` | same as R-07 |
| R-07c | `RevisionProfile.tsx`: `DECISION_REF` digits `{2,}` instead of `{3,}` | passed | KILLED, `1 failed \| 191 passed` | same as R-07 |
| R-09 | `Assumptions.tsx`: `editable = rev.state === "DRAFT" \|\| rev.state === "FROZEN"` | passed | KILLED, `1 failed \| 191 passed` | "SEooC: a design that is not in draft offers no assumption write (FND-011, R-09)" |
| R-09b | `Assumptions.tsx`: the add button shown when `editable \|\| rev.state !== "DRAFT"` | passed | KILLED, `1 failed \| 191 passed` | same as R-09 |
| R-13 | `shared.tsx` `ModeBadge`: Mode B without ASIL shows a badge `QM` | passed | KILLED, `2 failed \| 190 passed` | "a Mode B variant without an ASIL level reads ASIL UNKNOWN, …(FND-011, R-13)"; also the design case |
| R-14 | `StageBoard.tsx`: `modeB = rulesOf(…) === "B"` (UNKNOWN no longer says "ASIL not set") | passed | KILLED, `1 failed \| 191 passed` | "an UNKNOWN board says 'ASIL not set' for a work product without an ASIL (FND-011, R-14)" |
| R-16 | `api.ts` `deleteAssumption`: `ifMatch: ifMatch.length < 0 ? ifMatch : undefined` (no If-Match sent) | passed | KILLED, `1 failed \| 191 passed` | "SEooC: editing and deleting an assumption of use send If-Match (FND-011, R-16)" |
| R-16b | `api.ts` `saveAssumption`: the same on the edit path | passed | KILLED, `1 failed \| 191 passed` | same as R-16 |

12 planted, 12 killed, 0 survived; the control run passes with the 48 screen cases (40 before + 8 new: the R-13 item
has two cases, one per page). Full log kept outside the repository only (scratchpad of this session).

Status: fixed (for the reviewer to verify).

### FND-012 (Minor) — the trace in `TASK_BRIEF.md` §3 named cases that no longer exist

§3 rewritten: the four missing titles replaced by the cases that exist ("A-02: posts ReviewRoundIn without an author …",
"Mode A: the review form says a self-review never satisfies …", and the sign-off case that shows the 403
`APPROVAL_POLICY_VIOLATION`); the row on migration 0028's AUTHOR rule and the two author-picker rows dropped (A-02 and
A-24 replaced that requirement; said in a note above the table); the untraced cases "shows REVIEW_AUTHOR_UNKNOWN with its
meaning (A-02)", "Mode A: the review form says …", "parses the members address" and "ASIL levels equal
RevisionComplianceIn …" now traced; the eight new cases traced in §3 and §4. Checked by a script over every quoted title
of §3 and §4 against the `it(...)` titles of `wt3.ph05.test.tsx` and `wt3.a1.contract.test.ts` (a title ending in " …"
counts as a prefix):

```
quoted 65 NO SUCH CASE: []
titles 61 not traced: []
```

(The first run, with a looser pattern, listed a parse artefact — the text `"|"` inside `split("|")` — and one real gap,
the ASIL-levels contract case, which was then added; the run quoted is the final one, pattern anchored to `it("`.) Status: fixed.

### FND-013 (Minor) — an UNKNOWN design on a single-user install leaves no action on the page

Owner answer D-6 (chat 2026-12-17): **keep as built (N-09)**: an UNKNOWN design gets the Mode B forms until an APPROVER
sets its profile. Recorded in `DECISIONS.md` (N-09 owner-confirmed; new section "Owner answers from review round 2" with
D-6 and D-7 and the accepted impact). No code change. N-11 stays as built and PROPOSED as written. Status: closed by
the owner's answer.

## 3. Observations of the review

O-1 … O-5, O-7: no change in this round (the review asks for none). O-6: `RESPONSE_r2.md` is left as written (a record of
its round); its "Not pushed" and "FND-001 open until CI's `ui` job runs" are overtaken by CI run 49924192635. O-7: the
reviewer's scratch branch `rev/WP-05-003-UI-R2-plants` is no longer on `origin` (`git ls-remote` shows no such branch);
its local worktree `C:\PEEP\worktrees\rev-wp003-r2-plants` still exists and is the lead's to remove.

## 4. Pre-hand-over checks

### Author self-check (`tasks/README.md` items 1–5)

1. Scope: only `ui/src/wt3.ph05.test.tsx` and records under `tasks/WP-05-003-UI/`. No product file, no contract, no
   migration, no register row.
2. Owner decisions: D-6 and D-7 answered before building; nothing built to a guessed answer; no new N-row needed.
3. Data: every value in the new cases is FIXTURE (ids, labels, statements, ETag); `ADR-092`, `DR-0611` and the malformed
   strings are sample inputs to a format check, under the file's "FIXTURE data only" header. No standard value written.
4. UNKNOWN: the new cases assert that UNKNOWN is said and that no ASIL value is shown in its place (R-13, R-14).
5. Tests ran and were recorded before each commit (below); the shared tests of the bug types named by the review fail
   with the defect planted (table above).

### Probe types P1 … P8

No product behaviour changed, so no new probe of the product was due; the reviewer's probes P1–P7 (review §4) stand. The
eight new cases are those probes made permanent, through the rendered pages: P1 missing / UNKNOWN (R-13 ×2, R-14),
P2 boundary (round numbering out of order, R-05), P3 inconsistent input (`DERIVED` round not independent, R-04), P4 format
(decision record, R-07), P5 / P6 state and writes (frozen design, If-Match on edit and delete, R-09, R-16). Real output:
CONTROL job of run 49999965806, `✓ src/wt3.ph05.test.tsx (48 tests)`, `Tests 192 passed (192)`. P7 (authority) and P8
(single-user) are unchanged and settled by D-6.

### Commands

| Command | Real output |
|---|---|
| `npx eslint .` (in `ui/`) | no output, `eslint exit=0` |
| `npx tsc --noEmit` | no output, `tsc exit=0` |
| `npm run build` | `✓ built in 4.34s`, `build exit=0` |
| `npx vitest run --environment node src/wt3.a1.contract.test.ts src/route.test.ts` | `Test Files 2 passed (2)`, `Tests 15 passed (15)` |
| `npx vitest run src/wt3.ph05.test.tsx` (local, Node 20.11) | `ERR_REQUIRE_ESM` before any test — expected; the screen cases run in CI (A-12) |
| CI run 49999965806, job CONTROL (Node 22, `npx vitest run`, all UI tests) | `Test Files 8 passed (8)`, `Tests 192 passed (192)` |
| `python -m ruff check src tests migrations tools` | `All checks passed!` |
| `PYTHONPATH=src python -m peep.api.openapi --check` | `openapi: up to date` |
| Records commit: `pytest -q tests/contracts tests/golden`; `python tools/dashboard/status.py <tmp>` | `2 failed, 1085 passed, 1 skipped, 1 warning in 1656.92s (0:27:36)`; failed: `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]` — the two Windows-only failures the owner accepted (as in the review, run 13); outside the change set. `status.py` exit 0 |
| Leftover test processes (`node.exe` with `vitest` in the command line) | none (`Get-CimInstance Win32_Process`, after all local runs) |

Not run: the full `pytest -q` (ADR-091: CI on the pull request runs it once the coordinator pushes); register duplicate
check and migration chain (no register row, no migration in the change set); e2e (waits for WP-05-001-CORE, N-05).

## 5. Open points (for the lead and the coordinator)

1. **For the coordinator to copy into `tasks/PH-05/OWNER-ANSWERS-R1.md`** (not edited here: another session edits that
   file): D-6 (FND-013 of `REV-WP-05-003-UI-R2`) — "Keep as built (N-09): an UNKNOWN design gets the Mode B forms until an
   APPROVER sets its profile"; D-7 (FND-011) — "Add the missing cases now". Both chat 2026-12-17.
2. Push `task/WT-3-UI` (head after the records commit) so that CI runs the full suite and the `ui` job on PR #83.
3. Still open for the owner, unchanged: N-03 … N-07, N-10 … N-15 (PROPOSED), Q-3, Q-4.
4. The e2e round after WP-05-001-CORE merges should show what a single-user install can do with an UNKNOWN design (the
   accepted impact of D-6).
