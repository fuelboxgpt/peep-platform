# UI-01b: independent review, round 2 (Claude)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work. Review only: nothing in the repository was edited, committed or pushed. |
| Date | 2026-12-08 |
| Branch / commit | `task/UI-01b` @ `969384e9b5dc43bd8b6fd30d3ccd6797bb9953f0` (diff `03a405e..969384e`, 27 files, +484/−44) |
| Inputs read | RESULT_UI01b_r2.md; the new DECISIONS.md table (~03:00 IST: N-122 approved; inferred root types accepted; DESIGN_WIDE-only accepted for UI-01b); TASK_PACKET rev 0.3.1; the full round-2 diff (registers, catalogue.py, structure.py `list_stages`, parameters/service.py `list_definitions`, routes/structure.py, Structure.tsx, Parameters.tsx, Lifecycle.tsx, tests, e2e, HANDOFF, dashboard); for context: migration 0003 `wp4a.structure_operation`, structure.py `instantiate` / `_store_operation` / `_revision_state`, `ParameterServiceImpl._definition`, api.ts `send`, deps.py `edited` |
| **Verdict** | **REWORK_REQUIRED**: 1 new MAJOR (PR-UI01B-013), introduced by the N-122 fix |

## Validation run

| Check | Result |
|---|---|
| `peep.__file__` | the clone's `src/peep/__init__.py` |
| `PEEP_REQUIRE_DB=1 pytest -q` (own PG 16 on 5546) | **1589 passed, 267 skipped** (matches RESULT r2) |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 -m peep.api.openapi --check` | up to date |
| UI `npm ci && lint && typecheck && test && build` | all pass; **23** unit tests (matches RESULT r2) |
| CI run 47922211039 (head 969384e) | **success**. `test`: 1589 passed / 267 skipped. `ui`: green. `stack`: Playwright 3 passed (workspace, full design flow incl. stage counts, two-tab conflict) |
| Ad-hoc repro (temporary test file, deleted afterwards; the clone is clean) | Through the API: add the system root, then `POST /stages` for `sys/inverter[1]` with `reverse_path_impl` left out, then again with it set. Result: first call 201 UNDETERMINED with all counts 0; second call 201 INSTANTIATED. `GET /stages` returns **two** records for `sys/inverter[1]`: (UNDETERMINED, 0 objects) and (INSTANTIATED, 10 objects). Paging with `limit=1` returns **1 of 2** |

## Closure of round-1 findings

| ID | Status | Evidence |
|---|---|---|
| PR-UI01B-001 (MAJOR) | **VERIFIED_CLOSED** (with a new defect, PR-UI01B-013) | N-122 `GET /revisions/{id}/stages` (routes/structure.py:59-65; structure.py:907-919). The owner approved it (~03:00 table); ROUTE_MAP and OpenAPI updated. The "Stage counts" table (Structure.tsx:71-89) shows all seven F.11 counts. Playwright checks 10/56/5/12/50/6/8 per cell (`data-count`) for `sys/inverter[1]`, green in CI. The API test compares with the oracle `counts` and checks that a child revision carries them. Criterion 2 is met for the normal path. |
| PR-UI01B-002 | **VERIFIED_CLOSED** | Topologies (catalogue.py:137-146), root types (156-167) and definitions (service.py:615-622) are each listed once, with the tenant copy first (`ORDER BY … (tenant_id IS NULL)`). This matches `_resolve_topology`, `create_system_root` and `_definition` (N-30). The pagination keys are now unique. The new test publishes SYSTEM copies and pages with `limit=1`; it passes. |
| PR-UI01B-003 | **VERIFIED_CLOSED** | Definitions are filtered on `d.contexts.includes(contextType)` (Parameters.tsx:97-98). `needsOverride = !unknown && configurability === "NOT_SETTABLE"`, and an override reason is sent exactly then. This matches service.py:327 (`NOT_SETTABLE and has_value and not override_reason`) and still covers DERIVED, which is always NOT_SETTABLE in E.8. Unit test added. |
| PR-UI01B-004 | **VERIFIED_CLOSED** (one residual observation, PR-UI01B-014) | (a) Interval ends are trimmed and refused when blank (Parameters.tsx:124). (b) The lock stage of a stored value is kept, and provenance USER_ENTRY and the lock stage are shown before saving (Parameters.tsx:107-108, 209-210). (c) The ASSUMED field label now says that it is saved as the source reference. |
| PR-UI01B-005 | **VERIFIED_CLOSED** | Index-domain inputs are `required` with a pattern that needs at least one character; the value is always sent; the comment is corrected (Structure.tsx:131, 162-163). |
| PR-UI01B-006 | **VERIFIED_CLOSED** | The check result is stored with the version from the response ETag and shown only while `checked.version === version` (Structure.tsx:14-15, 23-24). `structure:validate` raises the version (`_revision_state` → `claim_edit`, structure.py:332-339) and `edited` sends the ETag, so the result is shown after the writer reloads. (It is not asserted in any test; see PR-UI01B-015.) |
| PR-UI01B-007 | **VERIFIED_CLOSED** | HANDOFF, dashboard and the `api/identity.py` docstring are updated. OD-TEN-2 notes the deferral, and **OI-061** was added; register_data.py, the CSVs, T_governance.md and the xlsx were regenerated, and the register sync tests pass. |
| PR-UI01B-008 | **ACCEPTED_AS_RECORDED** | Owner answer ~03:00 ("Accept the rule"); documented as PEEP's inference in the catalogue.py docstring. |
| PR-UI01B-009 | **ACCEPTED_AS_RECORDED** | Recorded as a known limit in RESULT r2. No shipped package is affected. |
| PR-UI01B-010 | **ACCEPTED_AS_RECORDED** | The 404 change and the WP4A-table read are stated in RESULT r2. |
| PR-UI01B-011 | **ACCEPTED_AS_RECORDED** | Left for the S2 stage review, as recorded. |
| PR-UI01B-012 | **VERIFIED_CLOSED / ACCEPTED_AS_RECORDED** | `loadCatalogue` follows `next_cursor` (Structure.tsx:55-67). DESIGN_WIDE-only accepted by the owner (~03:00). |
| Freeze-replay item (round 1, "could not verify") | Closed | Lifecycle.tsx:70-71 now checks `freeze.passed`. |

## New findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| PR-UI01B-013 | **MAJOR** | src/peep/design_model/structure.py:907-919 (`list_stages`); src/peep/api/routes/structure.py:63; ui/src/design/Structure.tsx:74-89 | N-122 lists every row of `wp4a.structure_operation`. That table is the idempotency record of *each instantiate call*, not one row per stage. An UNDETERMINED attempt is stored too (structure.py:513; its counts are hard-coded zeros, and no structure rows are created). Retrying the same stage path then succeeds with a new idempotency key. The page itself invites this path: options say "Leave empty if not decided", and with the shipped inverter that gives UNDETERMINED. Consequences: (a) the "Stage counts" table shows **two rows for `sys/inverter[1]`, one with 0 objects / 0 terminals / 0 nets** and no outcome column. Zero counts for a stage that was never built turn "not determined" into numbers (CLAUDE.md: UNKNOWN is never defaulted). (b) The pagination key (stage_path, topology) is not unique, so cursor paging drops records (1 of 2 in the repro), which repeats the PR-UI01B-002 defect class. (c) The React key `st.stage_path` is duplicated. (d) The child revision copies the UNDETERMINED records as well. | Repro above: STAGES `[('sys/inverter[1]','UNDETERMINED',0), ('sys/inverter[1]','INSTANTIATED',10)]`, PAGED 1 of 2. | List one entry per stage: either only INSTANTIATED records (stages that exist), or show UNDETERMINED attempts as such, with the outcome column and their findings and counts shown as "—", never 0. Make the pagination key unique (e.g. add outcome + idempotency key, or keep only the latest attempt per path). Add an API test (UNDETERMINED then INSTANTIATED at the same path) and a unit test for the table. State the rule in the N-122 docstring and the packet row. |
| PR-UI01B-014 | OBSERVATION | ui/src/design/Parameters.tsx:107 | The kept lock stage is found by `p.definition === def.key`, ignoring the package version (`definition_version`). If two package versions of a definition are visible, the lock stage of the other version's value could be shown and sent. Not reachable with the shipped packages. | Code reading | Also match `p.definition_version === def.package_version`. |
| PR-UI01B-015 | OBSERVATION | ui/e2e/design.spec.ts (structure check); ui/src/design.test.tsx | The ETag-versioned check result (the PR-UI01B-006 fix) is tested nowhere. Playwright waits only for "Structure check: done." and never for the "no findings" box. If the ETag were ever missing, the result would silently never show. | Code reading | Assert the result box in Playwright, or in a unit test that returns an ETag. |

## Acceptance criteria (§4, UI-01b scope), round 2

| # | Status |
|---|---|
| 1 Real API; UNKNOWN shown; nothing invented | Met for the parameter and stage forms. **Not met** for the stage-count table after an UNDETERMINED attempt (PR-UI01B-013). |
| 2 Playwright full flow with F.11 counts | Met (CI green; counts checked cell by cell). |
| 3 Edit check, UI part | Met. Every new write still goes through `useWriter` with If-Match; N-122 is a read. |
| 5 ROUTE_MAP + OpenAPI; ports only | Met (N-122 in ROUTE_MAP; `--check` passes; SQL sweep passes). |
| 6 Security (passkey deferred) | Met; OI-061 tracks it. |
| 7 CI | Met (run 47922211039). |
| 8 Install guide | Met (unchanged from round 1). |

## RESULT_UI01b_r2.md: claims vs evidence

| Claim | Verdict |
|---|---|
| 1,589 passed / 267 skipped; 23 UI tests; Playwright 3 passed | True (local and CI) |
| N-122 "from the instantiation records … criterion 2 met as written" | True for the normal path. The records include UNDETERMINED attempts, so the list is not "the revision's stages" (PR-UI01B-013) |
| Dedupe tenant-first, unique pagination keys (002) | True for the three catalogue reads; **not** for the new N-122 key |
| Context filter + NOT_SETTABLE override rule (003) | True; matches the service |
| Interval trim; lock stage kept and shown; ASSUMED label (004) | True (version caveat: PR-UI01B-014) |
| Index domains required (005); check result tied to its version (006) | True |
| Records updated (007): OI-061, OD-TEN-2, handoff, dashboard, docstring | True |
| Owner answers applied word for word; packet rev 0.3.1 | True. Nothing is marked APPROVED beyond N-122 and the two acceptances. |

## Items I could not verify

* Playwright locally (I relied on the CI `stack` job).
* Windows / Docker Desktop behaviour (owner PT checks).

## Decisions that need the owner (plain language)

* **PR-UI01B-013:** when a stage could not be built because an option was left undecided, and you then add it again with the option set, should the counts table (a) show only the stages that exist, or (b) show the failed attempt too, clearly marked "not built" with no numbers? Either is fine. Showing the failed attempt with zeros is not, because it states counts that were never there.
