# Review — UI-02 — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (no part in the authoring), 2026-12-09 |
| Reviewed branch / commit | `task/UI-02` at `99faab2` (author rework `ddfbc00` + lead merge of `task/S2-ST` `3e094c1`). Rework diff read: `git diff 1aab35a..ddfbc00` without the S2-ST content of merge `7c042c2` (commits `13476c8`, `cb7f791`, `95b7fe9`, `ddfbc00`). Worktree used read-only; scratch copies, probes and planted defects in `/tmp/ui02-r2-review/` |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/UI-02/REVIEW_claude_UI02_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (UI02-N-01…20), `TASK_PACKET.md` rev 0.2; `tasks/S2/DECISIONS.md` (D-6, S2ST-N-04), `tasks/S2/RESULT_r2.md` §2; `ui/src/pages/Revision.tsx`, `ui/src/common.tsx`, `ui/src/api.ts`, `ui/src/App.tsx` (routing line), `ui/src/design/{Run,Evidence,Chain,s2,Structure (NotConnectedPart),Milestones,Lifecycle,Replay,writer,Requirements (form check)}.tsx/ts`; `ui/e2e/design.spec.ts` (helpers, tests 3 and 4); `/tmp/ui02-e2e/start.sh`; `src/peep/api/routes/structure.py`, `src/peep/api/models.py` (NotConnected*, EnvelopeIn), `src/peep/design_model/structure.py` (`declare_not_connected`, `list_not_connected`, `_terminal`), `src/peep/design_model/ports.py` (docstrings), `src/peep/parameters/service.py` (`create_context`, `create_envelope`, `_human`); `migrations/sql/0003_wp4a_structure.sql` (`terminal_nc_declaration`), `0004` (`ux_one_design_wide`); `tests/db/test_ui02_api.py`; parts of `tests/db/test_s2st_api.py`, `tests/db/test_parameters.py` |
| Outcome | **ACCEPT** — no CRITICAL or MAJOR finding open. Both round-1 MAJOR findings are closed. Five new MINOR findings (PR-UI02-014…018; -016 and -017 are backend) and three OBSERVATIONS (PR-UI02-019…021); the MINOR ones are cheap and are recommended before the owner merges, but none blocks |

## Validation runs (reviewer's own, 2026-12-09)

```
$ cd /tmp/wt-ui02/ui && npm ci && npx vitest run
 Test Files  6 passed (6)
      Tests  123 passed (123)
$ npx tsc --noEmit   → exit 0
$ npx eslint .       → exit 0
$ npx vite build     → ✓ built in 3.00s
$ PYTHONPATH=/tmp/wt-ui02/src PEEP_REQUIRE_DB=1 PEEP_TEST_DSN="host=/tmp/pg5552 port=5552 …" python3 -m pytest -q \
    tests/db/test_ui02_api.py "tests/db/test_parameters.py::test_r02_env_inv_001_and_design_wide" tests/api/test_api_contract.py
200 passed in 53.26s
$ python3 -m peep.api.openapi --check
openapi: up to date
$ /tmp/ui02-e2e/start.sh 8117 peep_r2_review        (this worktree's API + ui/dist, fresh DB on 5552)
$ PEEP_E2E_INSTALL_KEY=… PEEP_E2E_BASE_URL=http://127.0.0.1:8117 PEEP_E2E_CHANNEL=chrome npx playwright test
  ✓ full design flow through the page: structure, parameters, submit, freeze, lockfile (13.9s)
  ✓ a second tab with an old copy gets the conflict message and the latest version (5.0s)
  ✓ S2 chain through the page: requirement, allocation, plan, operating points, run, evidence, freeze, replay (39.3s)
  ✓ declared first: FEASIBLE at the first run, replay reproduced, and the run is never shown under another design (26.5s)
  ✓ workspace flow, FIXTURE badge, edit check, sign out (4.8s)
  5 passed (1.5m)
```

Not re-run: full `pytest`, `ruff` (per brief; the lead's run after the merge is 2,369 passed + 267 skipped, ruff clean).
Python probes and browser probes were never run at the same time on port 5552 (other agents' suites use 5551 and 5555).
The API server started for this review (PID 24270) was stopped.

Reviewer probes (scratch, not in the repository): HTTP `/tmp/ui02-r2-review/py/tests/db/test_r2_probes.py` (two tenants,
TestClient + PostgreSQL); browser `/tmp/ui02-r2-review/ui/probe/{p001,p001b,pc,pc2,pc3,pc4,pc5}.spec.ts`; curl against
the real server on 8117. Designs used in the browser database: A `8877894b…` (test 3, frozen, three runs), B `72065382…`
(test 4, frozen), C `08b58406…` (draft child of B made by the reviewer; FIXTURE headroom set to −0.1 in the database to
reproduce "value stored before the range", as `test_s2st_api.py::_stored_before_the_range` does).

## Closure of round-1 findings

| ID | Sev. r1 | Re-probe in round 2 | Closure |
|---|---|---|---|
| PR-UI02-001 | MAJOR | Round-1 probe repeated (design C, foreign run of A typed by hand) and extended: foreign / own / foreign references opened in fast succession without waiting, reload with a foreign reference shown, then back / forward, then four fast C↔A address switches; every `/runs/{id}/evidence` and `/results` request logged with the address at request time, and a DOM observer recording every appearance of any run's evidence hash with the title block shown. Within one design: **no** evidence or results of a foreign run were requested or shown in any order; run panel shows "belongs to another design … neither is its evidence"; the evidence panel shows nothing; `localStorage peep.run.C` kept C's own run. Planted defects U1, U12, U13, U15 (evidence read for any reference, evidence of another run shown, `ownRun` ignoring the id, no foreign message) each make a unit test fail. One residual of the same class across two designs: PR-UI02-014 | VERIFIED_CLOSED (residual → PR-UI02-014, MINOR) |
| PR-UI02-002 | MAJOR | Playwright on the merged `99faab2` (S2-ST round 2 included): 5 passed. Test 3 asserts INCOMPLETE with the six STRUCTURAL FINDING reasons, declaration through the page, then FEASIBLE, freeze, replay | VERIFIED_CLOSED |
| PR-UI02-003 | MINOR | Chain uses `runFit`; browser: frozen C after replay "Run: done …", draft run after an edit "needs attention" (author's test 3, passed); U7 caught | VERIFIED_CLOSED |
| PR-UI02-004 | MINOR | `Chain.tsx` only 404 → "the run stored none"; other errors "could not be read"; test changed | VERIFIED_CLOSED |
| PR-UI02-005 | MINOR | `isDecimal`; unit compulsory or "no unit" ticked (single value and range). U14, U18 caught | VERIFIED_CLOSED |
| PR-UI02-006 | MINOR | After a foreign reference and reload, `peep.run.C` = C's own run; R9 (one key for all designs) caught | VERIFIED_CLOSED |
| PR-UI02-007 | MINOR | The six round-1 escapes re-planted (R15 resolve without If-Match, R19 requirement PUT without If-Match, M16 page-level foreign check = U1, R9, R26 `field_errors` dropped, R27 null value as number): all caught | VERIFIED_CLOSED |
| PR-UI02-008 | MINOR | Mocks are real problem documents; `headline()` puts `detail` first when the general message has a "?" place (U11 caught: 4 tests). Not covered: a place filled with `None` (PR-UI02-020) | VERIFIED_CLOSED |
| PR-UI02-009 | MINOR | Evidence links as a table (author test 3 asserts no `{"target_kind"` on the page) | VERIFIED_CLOSED |
| PR-UI02-010 | OBS | `runFit` in review: named run → current; other UUID → "another run"; none → "P7 is met; PEEP did not name the run" | VERIFIED_CLOSED |
| PR-UI02-011 | OBS | Browser, draft C: "Design unchanged since this run (version 1). This compares the design's version number only. PEEP's own check for stale results (P7) runs at the release check and at the freeze." | VERIFIED_CLOSED |
| PR-UI02-012 | MINOR | All round-1 cases now plain (6 bad/empty cases 422, repeated envelope 409, repeated point name 409, repeated context key 409). One combination still 500: PR-UI02-017 | VERIFIED_CLOSED (residual → PR-UI02-017, MINOR) |
| PR-UI02-013 | OBS | Frozen C: no run button, "A frozen design takes no new run; it can be replayed"; chain "not known, no run known to this page" (author test 4) | VERIFIED_CLOSED |

## New route `POST` / `GET /revisions/{id}/not-connected` (check 2)

| Check | Result | Evidence |
|---|---|---|
| Tenant isolation (two tenants) | Holds | A declaring on B's revision → `404 REVISION_NOT_FOUND`; B listing A's revision → 404; B's own declaration does not appear in A's list (`[]`). Also `test_declarations_are_tenant_scoped` |
| If-Match | Holds | stale → 409 REVISION_CONFLICT, nothing declared (test); `W/"rev-1"` → 422 "If-Match must be one revision ETag"; `*` accepted (same as other edits); none → no check (N-115) |
| Refused in review / frozen | Holds | probe: IN_REVIEW → `409 REVISION_NOT_EDITABLE`; test: frozen → 409 REVISION_FROZEN. Planted B5 (state check skipped) caught |
| Repeat 409 / empty reason 422 | Holds | tests; probe: reason `"\t\n"` → 422 (`pattern '\S'`); `"  padded  "` stored as `padded` |
| AI actor (DECISIONS C.2) | Not refused, as disclosed | No `_human` check in `StructureServiceImpl` at all (also stages, bindings, validate); WP3, requirements, allocations refuse AI (N-01). The owner question should cover the whole structure module, not only declarations (PR-UI02-021) |
| OpenAPI equals served schema | Holds | `openapi: up to date`; path present with `If-Match` on POST, 201/4XX/5XX; contract test passes |
| FEASIBLE only after all six | Holds | `test_the_reference_design_reaches_feasible_through_http_only` (one reason fewer per declaration); browser test 3 |
| Partial failure (UI02-N-12) | Handled in the form, but the page banner says the opposite | PR-UI02-015 |
| Declaring a terminal that is in a net | Accepted, then permanently INCOMPLETE | PR-UI02-016 |
| Reason length | 100 000 characters accepted (201) | PR-UI02-021 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-UI02-014 | MINOR | `ui/src/App.tsx:102` (`<RevisionPage id={r.id} />`, no key); `ui/src/pages/Revision.tsx:40-46` (revision, variant, product loads not `settled`) | Same defect class as PR-UI02-001, at the page level, missed by the author's sweep ("every `useLoad` whose key can change"). When the address changes from one design to another (link "Started from", back / forward, typed address), the **previous** design stays on screen under the new address until the new one has loaded — title block, chain, run and its evidence, and its edit buttons (which act on the previous design). Everything shown is consistently the previous design (its title and run reference), so nothing is attributed to the wrong design on screen; only the address disagrees | Probe `p001b` (revision read delayed 2 s): address `#/revisions/08b58406…` (C) while title "INV V1 8877894b" (A) and A's evidence hash on the page: `true`; after load title C, hash gone. Probe `p001` (fast address switching C↔A): `evidence of run 4375b2be… (design 8877894b…) requested while on 08b58406…` (3×) — A's newly mounted workspace asking for A's evidence after the address had moved to C. Screenshot `/tmp/ui02-r2-review/window-after-nav.png` | `case "revision": return <RevisionPage key={r.id} id={r.id} />` (or `settled(useLoad(…), "revision:" + id)` and the same for variant and product), so nothing of the earlier design is shown or requested once the address names another. Page-level test: render with id 1, change to id 2 with a pending read, assert no title / run / evidence of design 1 | 001 | NEW |
| PR-UI02-015 | MINOR | `ui/src/design/Structure.tsx:121-140` with `ui/src/design/writer.ts:29` | When a declaration in the middle is refused, the callback returns the list of those declared before it; the writer treats any non-undefined result as success and shows the page banner "**7 not-connected declarations: done.**" — although one was refused and only six were declared. The form's own text below is right; the banner at the top contradicts it (a refusal read as success) | Probe `pc`: six CV-02 terminals ticked + "Another terminal" `sys/nowhere[1]/X.Y` → banner "7 not-connected declarations: done."; form: "Terminal sys/nowhere[1]/X.Y was not declared. TERMINAL_NOT_FOUND … Declared before the refusal (6): …". Screenshot `/tmp/ui02-r2-review/partial-failure.png`. No unit test asserts the banner on a partial failure | On a refusal return `undefined` from the `w.run` callback (the writer reloads in `finally` anyway, so the six stay listed), or name the count actually declared ("6 of 7 declared; 1 refused"). Add a unit test: partial failure → no "done" banner, refusal and declared list shown | — | NEW |
| PR-UI02-016 | MINOR | Backend `src/peep/design_model/structure.py:822-849` (`declare_not_connected`); UI free field `Structure.tsx:180-181`; run hint `Run.tsx:185-188` | A terminal that **is a member of a net** can be declared NOT_CONNECTED (201). The structure check then reports a new CV-02 "declared NOT_CONNECTED but is a member of a net", the verdict stays INCOMPLETE, and because no route withdraws a declaration (UI02-N-11 b) the draft can never become FEASIBLE again. The service was always like this, but this task makes it reachable from the web and offers a free path field for it. The run screen's hint ("connect the terminal, or declare it 'not connected'") is wrong advice for this reason | HTTP probe: `sys/dclink[1].N` (in a net) → 201; next run `INCOMPLETE`, reason `STRUCTURAL FINDING: CV-02 sys/dclink[1].N: terminal is declared NOT_CONNECTED but is a member of a net`. Browser `pc`/`pc2`: same through the page ("Not-connected declaration: done.", then the reason). F_topology T-3: "exactly one net **or** a NOT_CONNECTED declaration" | Refuse a declaration for a terminal that is in a net, before the insert, with a catalogued code (an existing one with `details`, or a new code by owner decision — not invented here), and test it over HTTP. Independently, UI02-N-11 option (b) (withdraw while in draft) removes the dead end; put both to the owner | — | NEW |
| PR-UI02-017 | MINOR | Backend `src/peep/parameters/service.py:290-327` (`create_envelope`) | Residual of PR-UI02-012: an envelope whose point key `ENV/OP` already exists as a context created through `POST …/contexts` (which stores no `legacy_key`) passes both new checks (envelope key, legacy key) and hits the unique constraint → 500 | Real server on 8117: `POST /revisions/a60ab1cc…/contexts {"context_type":"OPERATING_POINT","key":"ENV-Z/OP1"}` → 201; `POST …/envelopes {"key":"ENV-Z","named_points":{"OP1":{}}}` → `500 INTERNAL_ERROR` (correlation `40921c49-324c-46d0-a0ce-534bcf8db5bf`); TestClient: `UniqueViolation … operating_context_design_revision_id_key_key` | Also check `key = ANY([f"{key}/{n}" for n in named_points])` in `wp3.operating_context` → 409 RESOURCE_EXISTS; add this case to `test_a_repeated_envelope_name_is_a_conflict_not_an_internal_error` | 012 | NEW |
| PR-UI02-018 | MINOR | `ui/src/design/Lifecycle.tsx:113-117, 142-151` | A WORKING freeze of an INCOMPLETE design shows a green "**Freeze passed.**" with the coverage note under it; the recorded assessment "UNKNOWN (run … assessment INCOMPLETE …)" appears only in the last line, after every condition and finding (about 80 lines in the probe). The freeze did pass (WORKING rules), but the screen invites reading it as "the design is good" | Probe `pc4`, design C (INCOMPLETE, one CV-02 ERROR): "Freeze passed." green; last line "Calculation run at the freeze: 6d5d71dc, current; recorded assessment UNKNOWN (run … assessment INCOMPLETE (current); covers allocated rules only …)". Screenshot `/tmp/ui02-r2-review/freeze-incomplete.png` | Put the recorded assessment in the headline ("Frozen as WORKING; recorded assessment UNKNOWN — the run is INCOMPLETE") and use the neutral/amber tone unless the recorded assessment is PASS; keep the conditions below. Unit test with an INCOMPLETE basis | — | NEW |
| PR-UI02-019 | OBSERVATION | `ui/src/design/Run.tsx:134`, `ui/src/pages/Revision.tsx:198` | Typing the design's **own** run reference into "Open another run" replaces the remembered version with null; the chain then says "needs attention … not known whether it is current (this page did not start it)" for a run this page did start. Errs on the safe side | Probe `p001`: after foreign/own/foreign sequence and reload, `peep.run.C = {"id":"1e27b969…","version":null}`; chain "5. Run: needs attention, Completed, FEASIBLE; not known whether it is current" | Pass the form's reference through `openRun` (which keeps the version for the same id) | 006 | NEW |
| PR-UI02-020 | OBSERVATION | `ui/src/api.ts:15-24` (`headline`); backend catalogue | The page rule catches only a lone "?". A template filled with Python `None` stays the headline: "BINDING_EXISTS: Port None is already bound" for "sys/dclink[1] is already instantiated" (adding a stage to a slot that exists — UI-01 path; the code itself is also odd) | Browser `pc`, error context of the first run | Part of UI02-N-17 (a): fix the catalogue; optionally treat "None" like "?" | 008 | NEW |
| PR-UI02-021 | OBSERVATION | tests; `src/peep/api/models.py:259-263`; `src/peep/design_model/structure.py` | (a) Planted defects not caught: U2 (run answer not `settled`; masked by `ownRun`, harmless), U17 (P7 read not renewed on version change; masked by the state in the key), B4 (route stores the unstripped reason). (b) No test for PR-UI02-014, -015, -016. (c) `reason` has no length limit (100 000 characters → 201). (d) Owner question C.2 on AI actors: the whole structure service has no AI check, unlike WP3 / requirements / allocations | §Planted defects; HTTP probe | (b) add the tests with the fixes above; (c) a `max_length` by owner choice; (d) widen question C.2 to the structure module | — | NEW |

Severity: CRITICAL = acceptance criterion failed or engineering error; MAJOR = material gap or inconsistency; MINOR = local defect; OBSERVATION = no change required.

## S2-ST round-2 behaviours as reached from the UI (check 3)

Browser, design C with the FIXTURE out-of-range headroom (probe `pc`):

- Assessment block "Assessment: INCOMPLETE", counts "ERROR 1", **Reasons (3)**: `ERROR PARAM_RANGE_VIOLATION: TC-05 at sys/inverter[1]` and two `METHOD INPUT OUT OF RANGE: … v_dc_min in ENV-RUN/OP1|OP2 …`; amber, not green. Method outputs: value "no value", status badge `PARAM_RANGE_VIOLATION` (red). Rule TC-05: `ERROR PARAM_RANGE_VIOLATION`, "no margin". "The verdict covers allocated rules only … (1): TC-06 at sys/inverter[1]". Findings of the run listed verbatim (the NOTE channel; the adopted-range NOTE uses the same list — not produced in the browser, see below).
- With a structural reason the hint "connect the terminal, or declare it 'not connected' … (open the structure)" appears (wrong only for PR-UI02-016's case).
- Milestones: "Configuration locked", "Requirements baselined" recorded after the confirmation, listed with time; repeating → "The milestone was not recorded. LOCK_STAGE_PASSED: … a change request is needed" with details, no "done" banner.
- Freeze result: coverage note on its own (yellow) — but see PR-UI02-018. Replay of C: "Partly replayed", chain "Replay: needs attention, 1 replay, latest PARTLY_REPLAYED" (UI02-N-15 as built).
- Chain: "Run: done, Completed with findings, INCOMPLETE" in green for a current INCOMPLETE run. This is UI02-N-14 as built (done = the run fits the design); the verdict word is beside it. The owner may want "done" reserved for FEASIBLE; recorded here, not a finding.

## Envelope / context backend (check 4)

All PR-UI02-012 cases behave as claimed through HTTP (tests reproduced, 200 passed). `create_context` repeated key → 409 including the second DESIGN_WIDE; the S1 test `test_r02_env_inv_001_and_design_wide` passes and still checks the constraint. Residual 500: PR-UI02-017.

## Plain language, UNKNOWN, FIXTURE (check 5)

FIXTURE banner and badge present on every design page seen. UNKNOWN shown as words ("no value", "no margin", "Not known", "UNKNOWN"); no defaulted number seen; the declaration reason and the requirement unit are never filled in by the page. Wording is plain; exceptions: PR-UI02-015 (false "done"), -018 (headline), -020 (`None` in a message).

## Planted defects (check 6)

UI: scratch copy `/tmp/ui02-r2-review/ui` (siblings `contracts/`, `packages/` linked), one at a time, `npx vitest run` (baseline 123 passed); script `/tmp/ui02-r2-review/mut/ui_mut.py`, `ui_mut2.py`. Backend: scratch copy `/tmp/ui02-r2-review/py`, `tests/db/test_ui02_api.py` + the S1 test; script `py_mut.py`.

| # | Defect | Caught |
|---|---|---|
| U1 | evidence read for any shown reference (round-1 M16) | yes (2 tests) |
| U2 | run answer not `settled` to its key | **no** (masked by `ownRun`) |
| U3 | every declaration sends the first If-Match | yes |
| U4 | already declared terminals offered again | yes |
| U5 | milestone recorded without confirmation | yes |
| U6 | milestone form shown in review | yes |
| U7 | chain: run of unknown currency is "done" | yes |
| U8 | P7 not met ignored | yes |
| U9 | coverage note hides the unevaluated rules | yes |
| U10 | coverage dropped from the freeze result | yes |
| U11 | unfilled general message never detected | yes (4) |
| U12 | evidence answer for another run shown | yes |
| U13 | `ownRun` ignores the run id | yes |
| U14 | `0x10` / garbage read as a decimal | yes (5) |
| U15 | no foreign-run message | yes (3) |
| U16 | FAILED run not flagged in the chain | yes |
| U17 | P7 read not renewed on a version change | **no** (masked by the state in the key) |
| U18 | range requirement without unit sent | yes |
| U19 | partial failure hides what was declared | yes |
| U20 | PARTLY_REPLAYED counts as done | yes |
| R15, R19, R9, R26, R27 | round-1 escapes re-planted | yes, all five |
| B1 | repeated-declaration pre-check removed | yes |
| B2 | declaration list not sorted | yes |
| B3 | repeated context key check removed | yes |
| B4 | route stores the unstripped reason | **no** |
| B5 | declaration allowed in review | yes |

30 planted, 27 caught. The three escapes are low-impact (two masked by a second guard). The defects found by probing
(PR-UI02-014…017) have no test at all.

## Acceptance-criteria check (packet §4, rev 0.2)

| AC | Status | Note |
|---|---|---|
| 1 Each screen works against the real API; UNKNOWN shown; statuses shown; no blank cell; no default | MET | Exceptions are MINOR wording/state issues (PR-UI02-015, -018) and one backend 500 (PR-UI02-017) |
| 2 If-Match on every content edit; run with Idempotency-Key, no If-Match | MET | Declarations chain If-Match (U3 caught); milestones send If-Match; R15/R19 caught |
| 3 Unit tests for every new panel incl. error and UNKNOWN path | MET | 27/30 planted defects caught; gaps in PR-UI02-021 |
| 4 Playwright full chain against the stage-fix code, incl. a foreign run never shown | MET | 5 passed on `99faab2`; cross-address residual PR-UI02-014 |
| 5 Labels, forms, keyboard | MET (not re-measured) | Round-1 check stands; new forms are labelled (`getByLabel` works in the probes) |
| 6 vitest, tsc, eslint; pytest and ruff; new route tested over HTTP; OpenAPI equals served schema | MET | Targeted pytest 200 passed; OpenAPI up to date; full pytest and ruff per the lead's run |

## Validation-claims check

- "123 unit tests", "Playwright 5 passed", "openapi up to date": confirmed by own runs.
- "pytest 2352 passed" (author) / 2,369 (lead after merge): not re-run in full; targeted files pass.
- "29 planted, 29 caught": not re-run as such; the reviewer's own 30: 27 caught.
- "A run of another design … nothing of it is read or shown": true within a design page; across an address change see PR-UI02-014.
- "the page says which were declared and that the rest was not sent" (UI02-N-12): true in the form, contradicted by the page banner (PR-UI02-015).
- "an envelope … repeated name … refused" (UI02-N-18): true for the cases listed; one more combination is a 500 (PR-UI02-017).

## Items the reviewer could not verify

- The adopted-range NOTE finding in the browser (needs a design pinned to `params.core` 1.1.0 before 1.2.0 is published; the e2e install loads 1.2.0). Code reading: run findings are listed verbatim in "Findings of the run", the same list where the COVERAGE NOTE appeared.
- The release-check screen of an INCOMPLETE design (the probe missed the button; the author's test 3 asserts the coverage line on the release check of a FEASIBLE design).
- CI and the Docker image; screen readers; widths below 900 px.
- The AI-actor behaviour over HTTP (no AI actor can reach the API).

Left behind: database `peep_r2_review` on port 5552 (draft C frozen by the probes), test databases created by the pytest fixtures, scratch files under `/tmp/ui02-r2-review/`. API server PID 24270 stopped.

## Decisions the reviewer believes need the owner

1. **Merge.** Recommended: the author fixes PR-UI02-014…018 (each a few lines plus a test) and the owner merges after a short re-check; or merge now and carry them as one follow-up task. The packet (rev 0.2) and UI02-N-11…20 are still PROPOSED.
2. **A mistaken "not connected" declaration** (PR-UI02-016, UI02-N-11 b). Options: (a) PEEP refuses a declaration for a terminal that is already connected, and adds a "withdraw while in draft" route (recommended); (b) refuse only; (c) leave (a wrong declaration then forces a new design).
3. **What "done" means for a run that is INCOMPLETE or INFEASIBLE** (chain step 5). Options: (a) keep "done = the run fits the design", verdict beside it (as built); (b) "done" only for FEASIBLE, otherwise "needs attention".
4. **AI actors** (DECISIONS C.2): the question applies to the whole structure module (stages, bindings, check, declarations), which today refuses no AI actor, unlike parameters, requirements and allocations.
5. **Limit on free texts** such as the declaration reason (100 000 characters accepted): choose a maximum, or none.
