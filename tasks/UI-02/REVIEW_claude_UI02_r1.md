# Review — UI-02 — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (did not see the authoring work), 2026-12-09 |
| Reviewed branch / commit | `task/UI-02` at `12f89c1` (9 commits on `16c6e1a`), private clone `/tmp/ui02-review`. No source, test or doc edited; nothing pushed |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/UI-02/TASK_PACKET.md`, `RESULT_r1.md`; `tasks/S2/REVIEW_claude_S2ST_r1.md` (PR-S2ST-011, D-6); `tasks/UI-01/DECISIONS.md`, `REVIEW_claude_UI01b_r4.md` (PR-UI01B-021/-022); full diff `16c6e1a..HEAD`; `ui/src/design/{s2,Run,Evidence,Requirements,Allocations,Plan,OperatingPoints,Chain,Lifecycle,Replay,Parameters,writer}.ts(x)`, `ui/src/pages/Revision.tsx`, `ui/src/{api.ts,common.tsx}`, `ui/src/s2.test.tsx`, `ui/e2e/design.spec.ts`, `ui/playwright.config.ts`; `src/peep/api/routes/{runs,requirements,methods,revisions}.py`, `src/peep/api/models.py`, parts of `src/peep/analysis/{runs,plan}.py`; path list of `contracts/openapi/peep-api.v1.json`; `/tmp/ui02-e2e/start.sh` and log tail; read-only, the API models of the S2 fix working tree `/tmp/s2st-fix` (uncommitted work in progress) |
| Outcome | **REWORK_REQUIRED** (two MAJOR findings: PR-UI02-001, PR-UI02-002) |

## Validation run (2026-12-09, reviewer's own runs)

```
$ cd /tmp/ui02-review/ui && npm ci && npx vitest run
 Test Files  6 passed (6)
      Tests  85 passed (85)          (s2.test.tsx: 55 tests)
$ npx tsc --noEmit     → exit 0
$ npx eslint .         → exit 0
$ npx vite build       → ✓ built in 1.54s
```

Browser test reproduced on the reviewer's own stack (this clone's API and built UI on 127.0.0.1:8094, new database
`peep_e2e_review` on port 5546, installed Chrome; start script `/tmp/ui02-review-e2e/start.sh`):

```
$ PEEP_E2E_BASE_URL=http://127.0.0.1:8094 PEEP_E2E_CHANNEL=chrome npx playwright test
  ✓ full design flow through the page … (5.5s)
  ✓ a second tab with an old copy gets the conflict message … (2.3s)
  ✓ S2 chain through the page: requirement, allocation, plan, operating points, run, evidence, freeze, replay (11.4s)
  ✓ workspace flow, FIXTURE badge, edit check, sign out (2.0s)
  4 passed (22.3s)
```

Same UI build against the S2 fix working tree (`/tmp/s2st-fix`, API on 8095, database `peep_e2e_review_fix`;
indicative only, that tree is uncommitted and still changing):

```
  ✘ S2 chain through the page … design.spec.ts:336
    Expected substring: "Assessment: FEASIBLE"
    Received string:    "Assessment: INCOMPLETE … Reasons: STRUCTURAL FINDING: CV-02 sys/inverter[1]/leg[A]/S_hi.TH_CASE:
                         required terminal is in no net and not declared NOT_CONNECTED …"
  1 failed, 3 passed
```

Real API probes (scripts in `/tmp/ui02-review-scratch/`, Python `httpx` and Playwright against 8094/8095) and 26 planted
defects in a scratch copy (`/tmp/ui02-review-scratch/mut/`, outside the clone) are quoted in the findings.

Not run by the reviewer: `pytest`, `ruff` (the diff contains no `.py` file: `git diff 16c6e1a..HEAD --stat | grep -c '\.py'` → 0),
Docker image build, CI.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-UI02-001 | MAJOR | `ui/src/pages/Revision.tsx:112,183`; `ui/src/design/Evidence.tsx:36-57` | A run reference of **another design** typed into "Open another run" is refused by the run panel, but the evidence panel below shows that other design's evidence (hash, size, view, download) under this design, with an empty run reference. The page reads `/runs/{id}/evidence` for any `runId` and `EvidencePanel` renders `ev` even when `runId` is null. RESULT §2 row 5 and self-check 3 claim "run of another design never shown" | Browser, design `eed4e580…`, opened run `95a286fe…` of design `8a36b4dd…`. Run panel: "Run 95a286fe-… belongs to another design (8a36b4dd-…). It is not shown here." Evidence panel at the same time: "No run is shown yet. … \| Stored by run : its inputs, plan and outputs as one document. \| Kind of evidence \| CALCULATION \| … Document hash (SHA-256) \| 6caf01be…a2be \| Document size \| 5193 bytes \| … View the document \| Download the document". Screenshot `/tmp/ui02-review-scratch/shots/C-foreign.png`. Unit test "a run of another design is never shown" renders `RunPanel` alone, so it cannot see this; planted defect M16 (page-level foreign check removed) → 85 passed | Do not read or pass evidence unless the run is this design's (`own`); in `EvidencePanel` render nothing of `ev` when `runId` is null. Add a page-level test (`RevisionPage`) for a foreign run: no evidence request shown, no evidence facts | — | NEW |
| PR-UI02-002 | MAJOR | `ui/e2e/design.spec.ts:336,357,396` (and the structure built at 179-197) | The packet says UI-02 merges **after** the S2 fix branch. Against that branch as it stands the browser test fails: the test design leaves required terminals unconnected, the fix makes such a run INCOMPLETE, and the spec expects `Assessment: FEASIBLE`, chain `done, Completed, FEASIBLE`, and FEASIBLE again after the freeze. Acceptance criteria 4 and 6 will not hold after the rebase. RESULT §4 says only "not tested, it was not available" | Run quoted under "Validation run". The page itself shows the new answer correctly (see PR-UI02-009 evidence): only the spec's expectations are hard-coded | After the fix branch is merged, rebase and rework test 3: either complete the structure so the run is FEASIBLE (connect or declare NOT_CONNECTED), or assert INCOMPLETE with its STRUCTURAL FINDING reasons and keep one FEASIBLE case. Re-run Playwright on the rebased branch before the owner merges | — | NEW |
| PR-UI02-003 | MINOR | `ui/src/design/Chain.tsx:43-48` | The chain shows **Run: done** and **Evidence: done** for a run that the run panel on the same page calls out of date. The chain has no input for "edited after this run". RESULT UI02-N-10(a) discloses "done means a run exists" for the verdict, not for staleness | Browser, draft `eed4e580…`: run started at version 5, parameter changed (version 6), Reload. Run panel: "The design was edited after this run (version 5 then, 6 now). The results below belong to the earlier version: run again." Chain: "5. Run: done, Completed with findings, INCOMPLETE" / "6. Evidence: done, stored" | In draft, when the remembered version differs from the design version, set the step to "needs attention" with "design edited after this run"; in review use P7. Test it | — | NEW |
| PR-UI02-004 | MINOR | `ui/src/design/Chain.tsx:24,48`; `ui/src/s2.test.tsx:823,829` | **Any** failure to read the evidence (hash mismatch `ARTIFACT_HASH_MISMATCH`, 500, network) is shown in the chain as "missing, the run stored none". Only 404 means none. The unit test fixes this behaviour in place (`evidence: failedLoad(new Error("none"))` → `"the run stored none"`). Self-check 5(d) "unread is not empty … every list" does not hold for this step | Code: `const noEvidence = d.evidence.error !== null;` … `noEvidence ? { state: "missing", detail: "the run stored none" }`. The panel (`Evidence.tsx:14,36`) does distinguish 404 from other errors | Chain: 404 `RESOURCE_NOT_FOUND` → "the run stored none"; any other error → "needs attention, could not be read". Change the test accordingly | — | NEW |
| PR-UI02-005 | MINOR | `ui/src/design/Requirements.tsx:20,36,39,169` | Two silent conversions in the requirement form. (a) `Number()` accepts non-decimal text: `0x10` is sent as 16. (b) The unit field is optional; left empty it is sent as `""`, which PEEP stores as dimensionless, so "empty" becomes a statement the engineer did not make | Browser: Value `0x10`, Unit empty → request body `…"key":"REQ-XSS-01","value":16,"unit":""`; table row "at most 16". API answered 201 | (a) Accept only a decimal number pattern (digits, sign, decimal point, exponent). (b) Require a unit for a quantified requirement or an explicit "no unit (dimensionless)" choice; put the policy to the owner if unsure | — | NEW |
| PR-UI02-006 | MINOR | `ui/src/pages/Revision.tsx:119-122`; `ui/src/design/Run.tsx:72` | Opening a foreign or unknown run by reference overwrites the remembered run of this design in local storage. After a reload the design's own run is "missing", and it cannot be found again because PEEP has no run list (UI02-N-01). A reference PEEP answers 404 for is hidden but never removed from storage (RESULT: "unknown remembered run dropped") | Browser after PR-UI02-001 step: `localStorage` = `peep.run.eed4e580… → {"id":"95a286fe…","version":null}`; after reload chain "5. Run: missing, no run known to this page" although PEEP holds runs `f197eda5…`, `5efdc7cd…` for this design | Store a reference only after `GET /runs/{id}` has answered with this design's `revision_id`; clear the entry on 404 | — | NEW |
| PR-UI02-007 | MINOR | `ui/src/s2.test.tsx` | Test gaps found by planting 26 defects, one at a time, in a scratch copy: 20 caught, **6 not caught** (85 passed each time). Acceptance criterion 2 ("every content edit carries If-Match") is therefore not proved for two edits; the API treats If-Match as optional, so the browser test cannot prove it either | Not caught: M15 `analyses:resolve` sent without If-Match; M19 requirement `PUT` without If-Match; M16 page-level foreign-run check removed; M9 local-storage key shared by all designs (`peep.run`); M26 `Refusal` drops `field_errors`; M27 a requirement with `value: null` and no reason shown as "at most 0 …". Caught examples: run button on a frozen design, FIXTURE badge removed, failed P7 shown as Current, STALE shown as current, range-violation status hidden, margin without unit, made-up operating variable, new key on retry | Add assertions: If-Match header on PUT requirement and on resolve; page-level foreign run; two designs with different remembered runs; `field_errors` in `Refusal`; `quantity()` for null value without reason | — | NEW |
| PR-UI02-008 | MINOR | `ui/src/api.ts:18`; `ui/src/common.tsx:28-30`; `ui/src/design/s2.tsx:125-127`; error mocks in `ui/src/s2.test.tsx` (lines 32, 179, 383, 401, 466, 516, 665, 726, 730) | The error mocks carry `detail` only. Every real refusal carries both `user_message` and `detail`, and `ApiError` takes `user_message` first. So what the owner really sees as the headline of many refusals is the unfilled template; the mocks never show that. The interim fix (print `detail` below) is safe and honest, but the first line stays broken until the backend is fixed (UI02-N-06) | Real answers: `"user_message": "A ? with this code already exists"`, `"detail": "requirement REQ-AC-01 already exists in this revision"`; `"user_message": "? ? not found"`; `"user_message": "Revision ? cannot move from ? to ?"`, `"detail": "release_check needs a IN_REVIEW revision (state DRAFT)"`; `"user_message": "Context ? is not defined in revision ?"` | Give the mocks the real shape (both fields). Backend task for the templates (owner decision 3). Until then the page could show `detail` first when `user_message` contains an unfilled "?" place — say so to the owner rather than decide silently | — | NEW |
| PR-UI02-009 | MINOR | `ui/src/design/Evidence.tsx:6,48`; `ui/src/design/s2.tsx:102-107` | Tolerance to the S2 fix branch, checked by running this UI against it. Shown well without rework: verdict INCOMPLETE with STRUCTURAL FINDING reasons; `assessment_coverage` as "Assessment coverage: Scope: ALLOCATED_RULES_ONLY / Unevaluated hard rules: TC-06 at sys/inverter[1]"; the NOTE finding; `PARAM_RANGE_VIOLATION` 422 at entry (code, text, field error). Not shown well: the new evidence field `links` (list of objects) appears as one raw JSON line per link | Browser on 8095, evidence panel: `Links: \| {"target_kind":"METHOD_OUTPUT","result_id":null,"binding_key":"sys/inverter[1]::DC_LINK_MIN_VOLTAGE","output":"v_dc_min",…} \| {"target_kind":"CONSTRAINT_RESULT","result_id":"23eaa27b-…",…}` | Render a list of objects as a small table (keys as columns) in `Extras`; no field-specific code needed | — | NEW |
| PR-UI02-010 | OBSERVATION | `ui/src/design/Run.tsx:159-163` | In review the page decides "Current" versus "Another run is the design's latest run" by searching P7's finding text for the run reference. Today's text fits ("run e24955d3-… is current"). If the backend rewords P7, a current run would be labelled "Another run is the design's latest run", which would be untrue | Code line 159: `p7.findings.some((f) => f.includes(run.id))`. Real answer today: "Current: PEEP check P7, No stale calculation results, is met. \| run e24955d3-6137-467a-ac99-fe8fe40d1cde is current" | Goes away with a run list that carries `current` (UI02-N-01 option a). Until then, when P7 is met and names no run, say "P7 is met; PEEP did not name the run" | — | NEW |
| PR-UI02-011 | OBSERVATION | `ui/src/design/Run.tsx:170-174` | In draft "Design unchanged since this run" (green) rests on the design's version number. PEEP's own staleness test compares input and plan hashes and also turns stale when a newer method version is published (`src/peep/analysis/runs.py:303`), which does not change the design version. The opposite case (version moved, inputs equal) errs on the safe side. Wording is literally true; the green tone can be read as "current" | Code reading; `runs.py` comment "version makes a run stale (PR-S2RUNB-008)" | Add to the green line the sentence already used in the other branch: PEEP's own check (P7) runs at the release check and at the freeze. Resolved properly by UI02-N-01 option (a) | — | NEW |
| PR-UI02-012 | MINOR | Backend, `src/peep/parameters/service.py:248` (`create_envelope`); page guard `ui/src/design/OperatingPoints.tsx:9,81,98-103` | UI02-N-07 is real and wider than reported. `POST /revisions/{id}/envelopes`: badly formed key → 500; existing key → 500; **no points at all → 201**; point `op1` → 201; point `OP 1` (with a space) → 201 (context `ENV-SP/OP 1`). The page's own checks cover what the page sends; its repetition check reads envelope names from the contexts, so an envelope without points (creatable through the API) is not seen and the page would then pass the name on to a 500 | Probes on 8094: `{"key":"env lower",…}` → `500 INTERNAL_ERROR` (log: `CheckViolation … "operating_envelope_key_check"`); `{"key":"ENV-RUN",…}` again → 500; `{"key":"ENV-E","named_points":{}}` → `201 {"contexts": []}`; `"OP 1"` → 201; while `POST …/contexts` with `op1` → `422 CONTEXT_UNDEFINED "bad context key 'op1'"` | Backend task before the owner uses the screen with real data: validate key and point names as `create_context` does (422), answer 409 for a repeated key, refuse an envelope without points. Not part of UI-02 (packet rule 2) | — | NEW |
| PR-UI02-013 | OBSERVATION | `ui/src/design/Run.tsx:66-67`; `ui/src/design/Chain.tsx:43` | Two wording points. (a) On a frozen design the disabled button reads "Run again". (b) In a browser that did not start the run, a draft with runs in PEEP shows "5. Run: missing, no run known to this page"; the detail is honest, the state word "missing" is not what PEEP holds | Browser: frozen `8a36b4dd…` → "Run again \| A frozen design takes no new run"; fresh browser on draft `eed4e580…` with two runs in PEEP → "5. Run: missing, no run known to this page" | (a) Hide the button when no run can be started. (b) Resolved by UI02-N-01 option (a) | — | NEW |

Severity: CRITICAL = acceptance criterion failed or engineering error; MAJOR = material gap or inconsistency; MINOR = local defect; OBSERVATION = no change required.

## What was checked and found in order

- **API contract.** Every path the new panels call exists in `contracts/openapi/peep-api.v1.json` with the method used. Request bodies match `RequirementIn`, `AllocationIn`, `AnalysesIn`, `ResolveIn`, `EnvelopeIn` (all `extra="forbid"`; the browser test passing against the real API confirms no extra field). Fields read match `RunOut`, `RunOutputOut`, `ConstraintResultOut`, `EvidenceOut`, `AllocationOut`, `AnalysisOut`, `MethodOut`, `ContextOut`, `FreezeOut`, `ReleaseCheckOut`, `ReplayOut`. A run sends `Idempotency-Key` and no `If-Match`; observed in the browser: `POST …/runs if-match=- idem=yes`, `POST …/requirements if-match="rev-6"`, `POST …:submit if-match="rev-7"`. Success mocks in `s2.test.tsx` match the real shapes (compared field by field with real answers); the error mocks do not (PR-UI02-008).
- **Honesty.** No engineering value is calculated in the page (display rounding to 6 digits with the full value as tooltip only). Real range-violation run: value cell "no value", status badge `PARAM_RANGE_VIOLATION`, reasons and findings listed. Real UNKNOWN: rule result UNKNOWN, "no margin", trace line "= UNKNOWN". FIXTURE banner and badge, DRAFT method badge present. Exceptions: PR-UI02-001, -003, -004, -005.
- **State and safety.** Not-draft designs: no edit control in Requirements, Allocations, Plan, Operating points (browser, IN_REVIEW: 0 edit buttons). Double click on "Start a calculation run": 1 `POST /runs`. Local storage holds only `{id, version}` per design reference; a run PEEP does not return for the signed-in user is not shown; nothing sensitive is stored. Exceptions: PR-UI02-001, -006.
- **XSS.** No `dangerouslySetInnerHTML` / `innerHTML` in `ui/src` (lint test in place). A requirement with `<img src=x onerror=…>` and `<script>` text is shown as text (`window.__xss` undefined, 0 `img` elements). The evidence document is rendered as text in `<pre>`; the download is a local Blob of `application/json`. Links are built from identifiers through `href.*` only.
- **Hard-coded strings.** No package or method version in `ui/src` outside tests. Verdict words: only FEASIBLE / INFEASIBLE choose a colour, any other word is shown as given. P-conditions are listed as the API sends them; a condition without a label is still shown. Fragile points: PR-UI02-002 (spec), PR-UI02-010 (P7 text).
- **Accessibility and layout.** Every input has a label; chain steps and tabs are buttons with full accessible names; ArrowRight moves the tab; Enter on a chain step opens it; focus ring 2 px solid. No clipped label at 1280 px or 900 px and no horizontal page overflow at 900 px (`scrollWidth 900 = innerWidth 900`); screenshots in `/tmp/ui02-review-scratch/shots/`.

## Acceptance-criteria check (packet §4)

| AC | Status | Note |
|---|---|---|
| 1 Each screen works against the real API; UNKNOWN shown; statuses shown; no blank cell; no default | PARTIAL | All eight screens work (browser test reproduced). Not met in: PR-UI02-001 (foreign evidence, blank run reference), PR-UI02-005 (empty unit sent as dimensionless) |
| 2 Every content edit carries If-Match; a run carries Idempotency-Key and no If-Match | MET in code / PARTIAL in proof | Code reading and observed requests agree. Not proved by a test for requirement PUT and resolve (PR-UI02-007) |
| 3 Unit tests for every new panel incl. error and UNKNOWN path | PARTIAL | Present for every panel; 20 of 26 planted defects caught (PR-UI02-007); chain evidence-error test asserts the wrong behaviour (PR-UI02-004) |
| 4 Playwright full chain through the page | MET on this branch / NOT_MET after the fix branch | 4 passed on `16c6e1a`-based backend; test 3 fails against the S2 fix working tree (PR-UI02-002) |
| 5 Labels not clipped; forms labelled; chain and tabs from the keyboard | MET | Checked at 1280 and 900 px |
| 6 vitest, tsc, eslint pass; pytest and ruff unchanged | MET for the UI commands | pytest and ruff not re-run; no Python file in the diff |

## Verdict on the author's NEW items

| Item | Real? | Described correctly? | Interim behaviour safe? |
|---|---|---|---|
| UI02-N-01 no run list, no "current" in draft | Yes: `GET /revisions/{id}/runs` → 405; release check in draft → 409 | Yes | Mostly. The browser memory never shows another design's run as current, but see PR-UI02-001, -003, -006, -010, -011, -013. A run list from PEEP removes all six |
| UI02-N-02 no list of rules | Yes (no such path in the contract) | Yes | Yes; a wrong rule reference is refused by PEEP |
| UI02-N-03 points only as a new envelope | Yes (only `POST …/envelopes`) | Yes | Yes |
| UI02-N-04 download hash differs | Yes (`EvidenceOut.document` is parsed JSON) | Yes; the page says so | Yes |
| UI02-N-05 keys, not names | Yes | Yes | Yes |
| UI02-N-06 unfilled places | Yes, reproduced for RESOURCE_EXISTS, RESOURCE_NOT_FOUND, ILLEGAL_TRANSITION; also CONTEXT_UNDEFINED ("Context ? is not defined in revision ?") | Yes, one more code affected than listed | Safe; the broken sentence is still the headline (PR-UI02-008) |
| UI02-N-07 500 on envelope names | Yes, reproduced twice (bad key, repeated key) | Understated: an envelope with no points and a point name with a space are also accepted (PR-UI02-012) | Safe for what the page sends |
| UI02-N-08 chain order | Yes | Yes | Yes; the form links to the plan |
| UI02-N-09 word lists in the page | Yes; lists equal `RELATIONS`, `VERIFICATION` (`requirements.py:35-36`), GE/LE, HARD/SOFT (`allocations.py:225-227`) | Yes | Yes; a new backend word would be missing from the form until the page is updated |
| UI02-N-10 display choices | Yes | (a) is incomplete: "done" is also shown for a stale run (PR-UI02-003) | (b), (c), (d) fine |

Backend defects worth fixing before the owner uses the screens: PR-UI02-012 (envelope validation, 500s) and the message templates of UI02-N-06. Neither blocks UI-02 itself.

## Validation-claims check

- "85 unit tests (55 new)": confirmed (85 passed; `s2.test.tsx` 55).
- "Playwright: 4 passed locally": confirmed on the reviewer's own stack.
- "pytest 2278 passed, 267 skipped", "ruff": not re-run; no Python changed.
- "Ten defects planted, each caught": not verifiable (no record). The reviewer's own 26: 20 caught.
- "run of another design never shown": true for the run panel, false for the evidence panel (PR-UI02-001).
- Self-check 5(d) "unread is not empty" for every list and the chain: false for the Evidence step (PR-UI02-004).
- "unknown remembered run dropped": hidden, not removed from storage (PR-UI02-006).
- Self-check 1: the packet is PROPOSED, not approved; work started ahead of the owner's answer to D-6. Disclosed by the author.

## Items the reviewer could not verify

- CI and the Docker image with the new UI (not run by the author either).
- Behaviour against the **merged** S2 fix branch: only its uncommitted working tree was available; results are indicative.
- A real `ARTIFACT_HASH_MISMATCH` and a FAILED run in the browser (code reading and unit tests only).
- The author's ten planted defects.
- Narrow screens below 900 px; screen-reader behaviour beyond roles and names.

Left behind by this review: databases `peep_e2e_review` and `peep_e2e_review_fix` on port 5546, API processes on 127.0.0.1:8094 and :8095 (stopping them was not permitted in this session), scratch files in `/tmp/ui02-review-scratch` and `/tmp/ui02-review-e2e`. Nothing in `/tmp/s2st-fix`, `/tmp/ui02` or `/tmp/ui02-e2e` was changed.

## Decisions the reviewer believes need the owner

1. **Packet and timing (D-6).** UI-02 was built on a PROPOSED packet. Options: (a) approve the packet now and take UI-02 after the S2 fixes, once PR-UI02-001 and -002 are corrected (recommended); (b) hold UI-02 until S3.
2. **Run list from PEEP (UI02-N-01).** Options: (a) add a read-only list of a design's runs with "current" and the stale reasons, and drop the browser memory (recommended: it removes six findings of this review); (b) keep the browser memory with the corrections of PR-UI02-003 and -006.
3. **Backend corrections before you use the screens.** (i) Envelope names: refuse bad or repeated names and empty envelopes with a plain message instead of "internal error" (PR-UI02-012). (ii) Fill the "?" places in refusal messages (UI02-N-06). Options: (a) one small backend task now (recommended); (b) later, and the page shows PEEP's specific sentence first in the meantime.
4. **What "done" means in the chain (UI02-N-10a, PR-UI02-003).** Options: (a) "done" only for a run that still fits the design, otherwise "needs attention" (recommended); (b) keep "done = a run exists" with the verdict beside it.
5. **Requirement without a unit (PR-UI02-005).** Options: (a) the unit is compulsory, with an explicit "no unit" choice for pure numbers (recommended); (b) empty stays allowed and means "no unit".
6. **Evidence download with the displayed hash (UI02-N-04), rule list (N-02), plain names (N-05), chain order (N-08), enumerations (N-09):** the author's options stand as written; none is urgent for a trial with FIXTURE data. N-04 option (a) is needed before evidence goes to anyone outside.
