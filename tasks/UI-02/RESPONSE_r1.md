# UI-02 — response to review round 1 (author rework and self-check)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_UI02_r1.md` (reviewed `12f89c1`, outcome REWORK_REQUIRED: PR-UI02-001…013, two MAJOR) |
| Branch | `task/UI-02`, with `origin/task/S2-ST` (`65b068a`) merged in first (merge commit `7c042c2`, no conflict). Not rebased, not force-pushed |
| Packet | `TASK_PACKET.md` rev 0.2, still **PROPOSED** (scope widened by `tasks/S2/DECISIONS.md` D-6 and S2ST-N-04 option a) |
| Python | Changed (rev 0.2): one route pair, three plain refusals in the parameter service, OpenAPI file regenerated |
| Decisions | `DECISIONS.md` (new): UI02-N-11…20 PROPOSED, UI02-N-01…10 restated, two owner questions. Nothing is approved |

Every finding is ACCEPTED. "Proved by" names the test that fails without the change; the planted-defect run in §4
checked that for each row.

## 1. Findings

Unit tests are in `ui/src/s2.test.tsx` (describe block in quotes); browser tests in `ui/e2e/design.spec.ts`
("chain" = `S2 chain through the page …`, "declared first" = `declared first: FEASIBLE at the first run …`);
Python tests in `tests/db/test_ui02_api.py`.

| ID | Sev. | What changed | Where (file:line) | Proved by |
|---|---|---|---|---|
| PR-UI02-001 | MAJOR | A run counts for a design only when PEEP's answer is for the reference shown **and** names this design (`ownRun`). The evidence is requested only for such a run, so another design's evidence is never read; the results are not read either. The evidence panel renders nothing of an answer when no run is shown or when the answer is for another run. Answers are tied to the request they belong to (`settled`), so an earlier run's answer is never shown under a new reference while it loads | `ui/src/design/Run.tsx:34` (`ownRun`); `ui/src/pages/Revision.tsx:117,120,201`; `ui/src/design/Evidence.tsx:14`; `ui/src/common.tsx:27` | "PR-UI02-001 / -006 …": `is refused, its evidence and results are never read or shown, and this design's remembered run stays` (whole `RevisionPage`: 0 requests for `/runs/{other}/evidence` and `/results`, no hash, no view / download button), `ownRun accepts only …`, `the evidence panel shows nothing of an answer without a shown run, or of an answer for another run`, `a run PEEP gives without a design is not shown`. Browser, real API: "declared first" (the run of design 1 typed into design 2: only `GET /runs/{id}` is requested, no evidence hash on the page) |
| PR-UI02-002 | MAJOR | `task/S2-ST` merged; the browser test reworked against it. "chain": INCOMPLETE with the six `STRUCTURAL FINDING: CV-02 …` reasons and the coverage note → the six terminals declared "not connected" through the page → FEASIBLE → evidence with its links → submit, P7, release check, WORKING freeze → replay (partly replayed: the two earlier runs are not replayable, the named run reproduced). "declared first": one FEASIBLE run, replay REPRODUCED, all eight steps done after a reload | `ui/e2e/design.spec.ts:168-499` and `:501-638` | Playwright, 5 passed (§5) |
| PR-UI02-003 | MINOR | The chain gets PEEP's (or, in draft, the page's) word on whether the run still fits (`runFit`): "done" only when it does; otherwise "needs attention" with the reason, for Run and for Evidence. In review the page reads P7 once on opening. Same rule for the Replay step | `ui/src/design/Run.tsx:45` (`runFit`); `ui/src/design/Chain.tsx:32,53-65,72`; `ui/src/pages/Revision.tsx:124-128` | "PR-UI02-003 / -004 …": `current: done; edited after the run, or not known: needs attention …`, `runFit in draft compares …`, `on the page: a draft edited after its run …`, `on the page: in review the chain follows PEEP's check P7`; "design chain": `a replay that did not reproduce everything is not "done"`. Browser: "chain" (after the missing value is entered: Run and Evidence "needs attention, … design edited after this run") |
| PR-UI02-004 | MINOR | Only 404 means "the run stored none"; any other failure of the evidence read is "needs attention, could not be read". The old test that fixed the wrong behaviour is changed | `ui/src/design/Chain.tsx:29,60-65` | `only a 404 means the run stored no evidence; any other failure is "could not be read"` |
| PR-UI02-005 | MINOR | (a) Only a plain decimal number is read as a number (`isDecimal`); `0x10`, `1e`, `Infinity`, `12 V` are refused by the form. (b) A number without a unit is not sent: the engineer types the unit or ticks "No unit: the value is a pure number" (review decision 5 option a, PROPOSED as UI02-N-16). Sweep: the parameter form used the same `Number()` reading and now uses `isDecimal` | `ui/src/design/s2.tsx:65`; `ui/src/design/Requirements.tsx:23,39-46,183`; `ui/src/design/Parameters.tsx:134-137` | "PR-UI02-005 …" (5 tests, one through the form: nothing is sent for `0x10` or an empty unit). Browser: "chain" (`0x190` and the empty unit refused by the page) |
| PR-UI02-006 | MINOR | The browser memory is written only after `GET /runs/{id}` answered with this design's `revision_id`; an entry PEEP answers 404 for is removed; a foreign or unknown reference never replaces the design's own. "Show this design's last run again" brings the own run back | `ui/src/pages/Revision.tsx:136-149`; `ui/src/design/Run.tsx:26` (`forget`) | `is refused … this design's remembered run stays`, `a reference PEEP does not know leaves the design's own remembered run in place`, `each design has its own remembered run …`, "design page …": `a remembered run that PEEP does not know is not shown as a run, and its reference is removed from the browser`. Browser: "declared first" (`localStorage` of design 2 stays empty; design 1 still finds its run) |
| PR-UI02-007 | MINOR | The six uncaught planted defects are now caught: If-Match on `PUT` requirement and on both `analyses:resolve` calls; page-level foreign run; one remembered run per design; `field_errors` in `Refusal`; a requirement without value and without reason is UNKNOWN | tests only: `ui/src/s2.test.tsx` (`edits with PUT …`, `when several methods fit …`, "PR-UI02-007 …", "PR-UI02-001 / -006 …") | §4: M15, M19, M16, M9, M26, M27 each make a test fail |
| PR-UI02-008 | MINOR | The error mocks are now PEEP's real problem document: every field, the general message rendered from the real catalogue file by the catalogue's own rule ("?" for a place `details` does not fill). Page: when the general message has an unfilled place and PEEP also sent its specific sentence, that sentence is the first line and the broken one is not shown (`headline`; PROPOSED, UI02-N-17). The backend catalogue is not changed | `ui/src/s2.test.tsx:36` (`problem`, `refuse`, `apiError`); `ui/src/api.ts:15-24` | "PR-UI02-008 …" (3 tests). Browser: the refusals asserted in "chain" (RESOURCE_EXISTS, LOCK_STAGE_PASSED) are real answers |
| PR-UI02-009 | MINOR | A list of objects is a small table, keys as columns, "none" for an empty cell (`ObjectTable`; used generically in `Extras`). The evidence links are shown this way with a plain caption | `ui/src/design/s2.tsx:105,124-142`; `ui/src/design/Evidence.tsx:54-57` | `the evidence links are a table with one row per link, not raw JSON …`; "run screen": `shows fields the page does not know …`. Browser: "chain" (links table, no `{"target_kind"` on the page) |
| PR-UI02-010 | OBS. | P7 met and naming this run → current; naming another run → "another run is the design's latest run"; naming no run → "Not known: P7 is met; PEEP did not name the run" (never "another run") | `ui/src/design/Run.tsx:50-60` | "run screen": `in review: current or stale is PEEP's check P7 …` |
| PR-UI02-011 | OBS. | The green line in draft now says "This compares the design's version number only. PEEP's own check for stale results (P7) runs at the release check and at the freeze." | `ui/src/design/Run.tsx:223,244` | "run screen": `draft: says whether the design's version moved …` |
| PR-UI02-012 | MINOR | Backend (PROPOSED, UI02-N-18): `create_envelope` refuses a badly formed envelope key or point name (422 CONTEXT_UNDEFINED), a repeated envelope key or a point name already used in the design (409 RESOURCE_EXISTS; the second was a further 500 found while testing), and an envelope without points (422). Sweep: `create_context` with a key the design already has was a 500 too, now 409. **One existing S1 test changed its expectation** for that reason: `tests/db/test_parameters.py::test_r02_env_inv_001_and_design_wide` expected the raw `UniqueViolation` from the service for a second DESIGN_WIDE context; it now expects `RESOURCE_EXISTS` and checks that the database constraint is still in place | `src/peep/parameters/service.py:277-281,294-316`; `src/peep/api/models.py:304` | `test_a_badly_named_or_empty_envelope_is_refused_plainly` (6 cases), `test_a_repeated_envelope_name_is_a_conflict_not_an_internal_error`, `test_a_repeated_context_key_is_a_conflict_not_an_internal_error` |
| PR-UI02-013 | OBS. | (a) No run button when no run can be started; a sentence says why. (b) A run the page has no reference for is "not known", not "missing" (new chain state) | `ui/src/design/Run.tsx:126-130`; `ui/src/design/Chain.tsx:8-9,54` | "run screen": `shows PEEP's refusal to run …; a frozen design offers no run`; "design chain": `an empty design …`, `each step is a button …`. Browser: "chain" (first and last steps) |

## 2. New scope of this round

| Item | What was built | Where | Tests |
|---|---|---|---|
| S2ST-N-04 option (a): declare a terminal "not connected" over HTTP | `POST /revisions/{id}/not-connected` `{terminal_path, reason}` → 201 with the declaration and the new `ETag`; `GET` lists the declarations sorted by path. It calls the existing `StructureServiceImpl.declare_not_connected` (WP4A owns its table; the route runs no SQL). `If-Match` as for the other content edits; tenant-scoped; refused in review (409 REVISION_NOT_EDITABLE) and when frozen (409 REVISION_FROZEN); a repeated declaration 409 RESOURCE_EXISTS and an empty reason 422 (both were database errors in the service); a terminal that does not exist 404 TERMINAL_NOT_FOUND, whose message now names the terminal. OpenAPI file regenerated; route map of the contract test extended | `src/peep/api/routes/structure.py:101-117`; `src/peep/api/models.py:259-273`; `src/peep/design_model/structure.py:821-866`; `src/peep/design_model/ports.py`; `contracts/openapi/peep-api.v1.json`; `tests/api/test_api_contract.py` | `tests/db/test_ui02_api.py`: `test_the_reference_design_reaches_feasible_through_http_only` (INCOMPLETE with six reasons → one reason fewer after each declaration → FEASIBLE → freeze PASS), `test_a_stale_if_match_is_a_conflict_and_declares_nothing`, `test_a_terminal_that_does_not_exist_is_refused` (5), `test_a_repeated_declaration_is_refused_not_an_internal_error`, `test_a_declaration_needs_a_terminal_and_a_reason` (6), `test_a_design_in_review_or_frozen_takes_no_declaration`, `test_declarations_are_tenant_scoped`, `test_declaring_needs_a_session`; `tests/api/test_api_contract.py::test_openapi_file_equals_the_served_schema` |
| UI control for it | Structure screen: the declarations PEEP holds with their reasons; in draft, the CV-02 terminals of the structure check without a declaration as check boxes (none preselected), one more terminal by its path, a required reason (never filled in by the page), one request per terminal, each with the `If-Match` of the edit before it; PEEP's refusal next to the form with what was declared before it. The run screen points to it when a reason is a structural finding | `ui/src/design/Structure.tsx:105-206`; `ui/src/design/Run.tsx:171,185-189` | "terminals declared "not connected" …" (7 tests). Browser: "chain" and "declared first" |
| Milestone control | The route `POST` / `GET /revisions/{id}/milestones` exists on `task/S2-ST`. Review screen: recorded milestones in plain words; in draft, record one after a confirmation, with `If-Match`; PEEP's refusal shown | `ui/src/design/Milestones.tsx`; `ui/src/pages/Revision.tsx:207` | "milestones (lock stages, S2-ST)" (4 tests). Browser: "chain" (recorded, listed, the repeat refused with LOCK_STAGE_PASSED) |
| S2-ST information on the screens | Run: reasons with their count; "The verdict covers allocated rules only" with the mandatory rules not evaluated, from `assessment_coverage` (a scope the page does not know is shown as given). Freeze result and release check: PEEP's `COVERAGE:` line on its own and still in its condition; the freeze line shows `assessment_basis` as before | `ui/src/design/s2.tsx:145-170`; `ui/src/design/Run.tsx:184-190`; `ui/src/design/Lifecycle.tsx:10-20,119,129` | "PR-UI02-009 and S2-ST …" (5 tests). Browser: "chain" (note on the INCOMPLETE run, on the FEASIBLE run, on the release check and on the freeze result) |

## 3. Author self-check (tasks/README.md, 5 points)

1. **Requirements against their source.**
   - Review table: every row PR-UI02-001…013 has a row in §1 built to its "Recommended correction".
   - `tasks/S2/DECISIONS.md` S2ST-N-04: "(a) add `POST /revisions/{id}/not-connected` with UI-02" — built; D-6: "It should
     also add a way to declare a terminal "not connected" … and to record a milestone" — both built; D-6 screens list
     "run with results and assessment (including the reasons and the "covers allocated rules only" note); evidence with
     its links" — built (§2 last row, PR-UI02-009).
   - D-2: "Declaring them "not connected" makes it FEASIBLE (tested)" — repeated through HTTP only
     (`test_the_reference_design_reaches_feasible_through_http_only`) and through the page (both browser tests).
   - S1 §7.2 I-8 `declare_not_connected` errors "TERMINAL_NOT_FOUND, REVISION_NOT_EDITABLE": both tested over HTTP.
   - `CLAUDE.md` "UNKNOWN is never defaulted": the declaration's reason and a requirement's unit are never filled in by
     the page (tests `nothing is sent without a terminal or without a reason …`, `a number without a unit is refused …`);
     "Each module owns its tables": the new route calls WP4A's service; WP3's checks are inside WP3's service.
   - Not met, put to the owner instead of listed as a gap: a list of a design's runs (UI02-N-01), withdrawing a
     declaration (UI02-N-11 b), the message catalogue (UI02-N-17 a).
2. **Claims checked against code and tests.** The file:line references of §1 and §2 were taken from the final tree
   with `grep -n`. Counts in §5 are copied from the final runs. The test names in §1 are the test titles, shortened
   with "…" where long.
3. **Real public path; a fix proved by a failing test.** Python: every new test goes through `TestClient` and
   PostgreSQL as `peep_app`; none calls the service. UI: unit tests use a stubbed `fetch` with PEEP's real answer
   shapes (PR-UI02-008); the two MAJOR findings are also proved in the browser against the real API and database.
   Planted defects: §4.
4. **Owner decisions word for word.** N-115 edit check: the new edits (declaration, milestone) send `If-Match`; a
   stale one is 409 REVISION_CONFLICT and goes to the page's conflict message. N-116 FIXTURE: unchanged, shown.
   S2REL-N-10 (release check stores nothing): the page's extra read stores nothing (UI02-N-19). DR-061 review
   strategy: this file answers the independent Claude review; nothing is marked approved. No handoff or dashboard
   file was touched.
5. **Defect classes swept.**
   - *Another reference's answer shown* (001): every `useLoad` whose key can change to another object was checked.
     Fixed: run, evidence, release check (page), run results (`Run.tsx:165`), parameter rows of a newly selected
     context (`Parameters.tsx:38`). Lists keyed by the design version keep the earlier rows while reloading; they are
     the same design's.
   - *Unread shown as empty or as done* (003, 004): chain steps Run, Evidence, Replay; the two new lists
     (declarations, milestones) show an error, not "none"; no milestone can be recorded on an unread list.
   - *Silent number or unit conversion* (005): `grep Number(` in `ui/src`: requirement form and parameter form were
     the two readers of typed numbers; both now use `isDecimal`. The other uses read an ETag or a select index.
   - *Edit without the edit check* (007): every non-GET call in `ui/src/design` was listed; each has a test asserting
     `If-Match` except the UI-01 ones (system root, stage, binding, structure check, DESIGN_WIDE context, parameter
     save, submit, return, reject, freeze), which go through the same writer and are covered by
     `design.test.tsx` (`a 409 REVISION_CONFLICT … the call carried If-Match`) and by the two-tab browser test, not one
     by one. **Not swept further:** a per-call assertion for those ten UI-01 calls.
   - *Database error instead of a refusal* (012): `create_envelope` (3 cases), `create_context` (1), the declaration
     (2). Requirements, allocations, milestones and workspace codes already answered plainly.
   - *Mock that hides the real shape* (008): every error mock of `s2.test.tsx` now comes from `problem()`. The older
     `design.test.tsx` and `pages.test.tsx` (UI-01) still use short mocks: **not changed**.

## 4. Planted defects (2026-12-09, `/tmp/ui02-e2e/mutate.py`, one at a time, `npx vitest run` each)

29 planted, 29 caught: the reviewer's six (M9, M15, M16, M19, M26, M27) and 23 more: evidence read for any run;
`ownRun` ignoring the design; evidence panel showing an answer without a run; foreign reference stored at once; gone
reference not removed; stale run "done"; any evidence error "none"; `Number()` reading; empty unit sent; broken
general message first; links as JSON; P7 without a named run read as "another run"; run button on a frozen design;
unknown run "missing"; declaration without `If-Match`; second declaration with the first `If-Match`; a default reason;
declared terminals offered again; milestone without confirmation; milestone without `If-Match`; coverage note dropped
on the run; dropped on freeze / release; partly replayed "done"; green line without the P7 sentence.

## 5. Test output (2026-12-09, final state of the branch)

```
$ PEEP_REQUIRE_DB=1 PEEP_TEST_DSN="host=/tmp/pg5552 port=5552 …" python3 -m pytest -q -p no:cacheprovider
2352 passed, 267 skipped in 574.17s (0:09:34)        (task/S2-ST baseline: 2323 passed, 267 skipped; 29 new)
$ ruff check src tests migrations
All checks passed!
$ python3 -m peep.api.openapi --check
openapi: up to date
$ cd ui && npx vitest run
 Test Files  6 passed (6)
      Tests  123 passed (123)                         (round 1: 85; s2.test.tsx now 92)
$ npx tsc --noEmit      → exit 0, no output
$ npx eslint .          → exit 0, no output
$ npx vite build        → ✓ built
$ /tmp/ui02-e2e/start.sh 8110          (this worktree's API and built UI, fresh database peep_e2e_ui02 on port 5552)
$ PEEP_E2E_INSTALL_KEY=$(cat /tmp/ui02-e2e/install_key) PEEP_E2E_BASE_URL=http://127.0.0.1:8110 PEEP_E2E_CHANNEL=chrome npx playwright test
  ✓ full design flow through the page: structure, parameters, submit, freeze, lockfile
  ✓ a second tab with an old copy gets the conflict message and the latest version
  ✓ S2 chain through the page: requirement, allocation, plan, operating points, run, evidence, freeze, replay
  ✓ declared first: FEASIBLE at the first run, replay reproduced, and the run is never shown under another design
  ✓ workspace flow, FIXTURE badge, edit check, sign out
  5 passed (46.6s)                                    (twice in a row after the Python suite had finished)
```

Earlier runs of the same day, for the record: one full `pytest` run had 2 failures, both caused by this rework and
fixed before the run quoted above (`tests/contracts/test_catalogue_and_ports.py` read words of a new port docstring as
error codes; `tests/db/test_parameters.py::test_r02_env_inv_001_and_design_wide`, see PR-UI02-012). One Playwright run
had 2 failures with INTERNAL_ERROR while the Python suite was running on the same PostgreSQL cluster (§6).

## 6. What was not done or not run

- **No run list from PEEP** (UI02-N-01 option a, the reviewer's decision 2): owner's choice; the browser memory was
  corrected instead.
- **Message catalogue** (UI02-N-06): not changed; page-side rule only.
- **Withdrawing a declaration**: no route exists; the page says so.
- **Registers / DR**: none written; the new items are PROPOSED choices in `DECISIONS.md`.
- **CI, Docker image**: not run here (no Docker). The browser tests ran locally with the installed Chrome against this
  worktree's API and a fresh database on port 5552 (`/tmp/ui02-e2e/start.sh`).
- **Browser tests and `pytest` at the same time on one PostgreSQL cluster**: do not. A test of the Python suite
  switches the shared `peep_app` login off and on; the browser stack then answers INTERNAL_ERROR. One browser run
  failed for this reason while the Python suite was running; it passed before and after.
- **Dashboard, handoff, install guide**: not touched.
- **PR-UI01A-013** (degraded health hint): still open.
