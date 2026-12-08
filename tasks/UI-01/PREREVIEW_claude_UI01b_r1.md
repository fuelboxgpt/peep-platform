# UI-01b: independent pre-review, round 1 (Claude)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent. I did not write this work. Review only: nothing in the repository was edited, committed or pushed. |
| Date | 2026-12-08 |
| Branch / commit | `task/UI-01b` @ `03a405e780fd3215a119c70c57a67a09817a6a20` (diff `aa52b91..03a405e`, 33 files, +2726/−34) |
| Inputs read | CLAUDE.md; tasks/UI-01/TASK_PACKET.md rev 0.3 (diff and full text); DECISIONS.md (all tables, incl. the ~02:20 and ~02:35 IST tables); RESULT_UI01b_r1.md; DR-051/DR-052; register_data.py, ADR.csv, T_governance.md diff; N_contracts N.2 catalogue rows; the full diff; context code: parameters/service.py (`_write`, `_check_target`, `_context`), parameters/definitions.py (E.8 tables), design_model/structure.py (`_domains`, `instantiate`, `list_bindables`), element_port.py, knowledge_view.py, analysis/evaluator_v0.py (AST grammar), api/deps.py (`paginate`), api/routes/*, ui/src/** and ui/e2e/**, packages/fixtures/*.json, migrations 0001/0002/0004 (constraints, grants); CI run 47918700835 |
| **Verdict** | **REWORK_REQUIRED** (1 MAJOR) |

## Validation run

| Check | Result |
|---|---|
| `find /tmp -maxdepth 1 -name '*:*'` | empty |
| `peep.__file__` | `/tmp/rev-ui01b/src/peep/__init__.py` |
| `PEEP_REQUIRE_DB=1 pytest -q` (own PG 16, port 5546) | **1584 passed, 267 skipped** (matches RESULT) |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 -m peep.api.openapi --check` | up to date |
| UI `npm ci && lint && typecheck && test && build` | all pass; **21** unit tests (matches RESULT) |
| CI run 47918700835 (head 03a405e) | success. `test`: 1584 passed / 267 skipped. `ui`: green. `stack`: Playwright **3 passed** (workspace, full design flow, two-tab conflict) |
| Playwright run locally | not run (CI result used) |
| Ad-hoc repro (temporary test file, deleted afterwards; the clone is clean) | Same fixture packages published for a tenant **and** as SYSTEM, which the schema allows (`UNIQUE NULLS NOT DISTINCT (tenant_id, package_id, version)`). Result: `/topologies` returns `inv.vsi2l/3w@1.2.0` and `dcl/2w@1.0.0` **twice each**, and `sys.product_root` twice. Paging with `limit=1` returns **11 of 22** definitions and **2 of 4** topologies (see PR-UI01B-002) |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| PR-UI01B-001 | **MAJOR** | ui/src/design/Structure.tsx:178-190 (`Tree` counts); ui/src/design/Structure.tsx:96-98 (stage response discarded); ui/e2e/design.spec.ts:51-113 | Acceptance criterion 2 says "F.11 counts (10/56/5+12/50/8) read on the structure page". The page does not show these counts, and the Playwright test does not check them. The tree shows only design-wide totals of objects, ports and nets (sys + inverter + DC link, merged nets apart). It never shows the stage's 10 objects, 56 virtual terminals, the 5 power / 12 gate net split or the 50 memberships. The `counts` returned by `POST /stages` are thrown away (`"Stage: done."`). Yet RESULT §4.1 says criterion 2 is built, and §3 calls the Playwright test "the full criterion-2 flow". | Packet §4 item 2; oracle `counts` = {design_objects 10, virtual_terminals 56, power_nets 5, gate_nets 12, net_memberships 50, ports 8}. design.spec.ts only checks one tree path (`sys/inverter[1]/leg[C]/S_lo`). N-119 elements carry no terminal or membership data. | Show each stage's F.11 counts on the structure page and assert 10/56/5/12/50/8 in Playwright. The counts can come from the `POST /stages` response or its idempotent replay, or from a stage read. A new read route is a NEW item for the owner. Otherwise the owner must accept the deviation, and RESULT must stop claiming criterion 2. |
| PR-UI01B-002 | MINOR | src/peep/api/routes/catalogue.py:24; src/peep/api/routes/parameters.py:148; src/peep/design_model/catalogue.py:128-157 | Pagination keys are not unique. `/topologies` uses (key, variant, revision) and `/parameter-definitions` uses (key, package_id, package_version). A tenant copy and a SYSTEM copy of the same package are both visible, so: (a) the cursor skips items (`paginate` requires a unique key, deps.py:95); (b) duplicates reach the UI (duplicate React keys; two identical options); (c) the listed row (label, FIXTURE flag, defaults) may be the SYSTEM one, while `create_system_root` / `_resolve_topology` take the tenant's row first (N-30). It is latent in today's single-user install, where shipped packages are tenant-scoped, but it happens in the shared test database. The "contains" assertions in test_ui01b_api.py:118-129 hide it. | Repro above: 11 of 22 and 2 of 4 items returned by cursor paging. | Add a scope key to the pagination key (e.g. `package_ref` + SYSTEM/TENANT, or the row id), or remove duplicates with the same tenant-first rule as instantiation. Add a test that publishes a SYSTEM copy and pages with `limit=1`. |
| PR-UI01B-003 | MINOR | ui/src/design/Parameters.tsx:110-111 | The entry form does not filter definitions by the context's type. The UI can only create DESIGN_WIDE. On the fixture data it offers 6 of 11 definitions that DESIGN_WIDE cannot take, and the API always refuses them with `CONTEXT_TYPE_NOT_ALLOWED`: `port.ac_3ph.pf`, `test.ac_3ph.i_out`, `net.dc_rail.v_dc`, `cell.halfbridge.i_rms`, `pos.switch.t_j`, `net.switching.dv_dt_max`. The reason field also follows behaviour DERIVED rather than the service rule "NOT_SETTABLE needs an override reason" (service.py:327), so a CONSTRAINT/NOT_SETTABLE value would be refused too (none in the fixtures). This misses N-121's approved purpose, "Parameter grid offers only valid entries". RESULT's literal claim (bindable kind and `applies_to`) is accurate. | params.core contexts; service.py:165-166, 327-328 | Filter on `d.contexts.includes(currentContext.context_type)`. Ask for an override reason when `def.configurability === "NOT_SETTABLE"` and a value is given. Add a unit test. |
| PR-UI01B-004 | MINOR | ui/src/design/Parameters.tsx:136-141, 129, 166-167 | The parameter form sends values or attributes the user did not choose: (a) an INTERVAL end typed as spaces passes the `lo === ""` check and is sent as **0** (`Number(" ") === 0`), which invents a value; (b) `lock_stage: "NONE"` and provenance `USER_ENTRY` are always sent. Re-saving an existing value written through the API with another lock stage or provenance (e.g. REQUIREMENT) silently overwrites them; (c) the ASSUMED "Note (optional)" is stored as `source_ref`, and N-114 and the grid's "Source / reason" column then show it as the value's source. | Code reading; `_write` upserts every column (service.py:345-360). | Trim and validate interval ends like SCALAR. Show lock stage and provenance kind (pre-filled from the existing value, visible to the user), or keep the existing ones. Store the ASSUMED note somewhere that is not labelled source, or label it honestly. |
| PR-UI01B-005 | MINOR | ui/src/design/Structure.tsx:84-86 | The comment "empty: not given; the API refuses rather than guessing" is wrong when the package has a default. If the user clears the pre-filled PHASE box, the key is left out, and `StructureServiceImpl._domains` (structure.py:375-380) then **uses the package default** without saying so. The outcome is package content, but the user saw an empty field. | structure.py:375-380 | Refuse an empty index-domain field in the form, or say "empty = package default". Fix the comment. |
| PR-UI01B-006 | MINOR | ui/src/design/Structure.tsx:11, 33-41 | A structure-check result stays on screen after later edits. `findings` state survives version changes, so "Structure check: no findings." is still shown after a stage or binding is added. This is a statement with no current data behind it. | Code reading | Clear `findings` when `version` changes, or label the result with the version it was run on. |
| PR-UI01B-007 | MINOR | tasks/HANDOFF.md:56; tools/dashboard/status.py:122-123; src/peep/api/identity.py:28; register OD-TEN-2 (register_data.py:169) | N-118 / passkey withdrawal is incomplete. HANDOFF and the dashboard still list "passkey off by default (N-118)" in UI-01b. A docstring says "passkey … is UI-01 scope". DR-052 says "OD-TEN-2's optional passkey stays an open item for the named-address step", but no open item (OI) row was added, and the OD-TEN-2 row still reads only "plus optional passkey" APPROVED. | grep output | Update the handoff, dashboard and docstring. Add an OI (or an OD-TEN-2 note) that tracks the deferred passkey, with DR-052 as the reference. |
| PR-UI01B-008 | OBSERVATION | src/peep/design_model/catalogue.py:146-157 | Which types count as system roots is inferred by PEEP, not declared by any package. The rule is: COMPOSITE, not a topology root, not a slot child. sys.roots@1.0.0 has no "root" marker, so any unused COMPOSITE in any package would be listed as a root. Also, `system_root_types` in `/topologies` goes beyond the approved N-120 wording ("topology list … options each needs"). RESULT states this openly. | sys.roots fixture content | Owner decision (see below). |
| PR-UI01B-009 | OBSERVATION | src/peep/design_model/catalogue.py:72-90 | Config-option extraction finds every `config.*` reference: only slot and net applicability exist (knowledge_view.py:36, 79). It collects only `enum` literals (`string` is not in the v0 grammar). Options compared against `num`/`bool` literals, or per-object values (the evaluator accepts a dict keyed by path), get no hint. The UI always sends a string, so a numeric or boolean option would end in EXPR_TYPE_ERROR → UNDETERMINED. No fixture is affected; the `values_named` label is honest. | evaluator_v0.py:121-145 | Record as a known limit; report the literal type in a later round. |
| PR-UI01B-010 | OBSERVATION | src/peep/api/routes/structure.py:88; structure.py:883-905 | N-119 changes one more thing than fields. The list form now answers 404 REVISION_NOT_FOUND for an unknown or other-tenant revision; before, RLS gave 200 with an empty list. It reads the WP4A tables instead of `platform.entity`. Both are improvements, but RESULT says only "same items and order". The order assertion in test_ui01b_api.py:55-56 is trivially true (`paginate` always sorts), and the item set is not compared with `list_bindables`. | — | State the change in RESULT. Optionally compare with the registry list in the test. |
| PR-UI01B-011 | OBSERVATION | parameters/service.py:593, catalogue.py:134,150 | WP3 and WP4A join `wp2.package_version` directly. SELECT is granted to them (0001:729), and the same pattern exists before this change (create_system_root, knowledge_view). DR-049 covers *instance* data only. RESULT mentions it. | — | No change. Have the S2 stage review confirm that package metadata is exempt. |
| PR-UI01B-012 | OBSERVATION | ui/src/design/Structure.tsx:11; Parameters.tsx (no envelope form) | `/topologies?limit=200` reads one page; `next_cursor` is ignored, so anything past 200 would be dropped without notice. The UI can create only the DESIGN_WIDE context, not envelopes or operating points (§1 item 4 says "create operating contexts"), so OPERATING_POINT-only parameters cannot be entered from the UI. | — | Use `getAll`. Owner to confirm DESIGN_WIDE-only for UI-01b. |

## Acceptance criteria (TASK_PACKET §4, UI-01b scope)

| # | Status | Notes |
|---|---|---|
| 1 Pages work on the real API; UNKNOWN shown; nothing invented | Mostly | UNKNOWN shown as UNKNOWN (grid, `Value`); N-114 gives `value: null` for UNKNOWN. Exceptions: PR-UI01B-004 (interval spaces → 0; hidden attributes), -005. |
| 2 Playwright full flow incl. F.11 counts on the structure page | **Not met** | The flow passes in CI, but the F.11 counts are neither shown nor checked (PR-UI01B-001). |
| 3 Edit check (UI part): stale write → message + reload | Met | Every write (root, stage, bind, validate, context, PUT parameters, submit, return, reject, freeze) goes through `useWriter` with If-Match; a 409 gives `CONFLICT_NOTICE` and a reload. Covered by a unit test and Playwright. Lockfile verify is a read (`SessionDep`). |
| 5 ROUTE_MAP + OpenAPI; routes call ports only | Met | 4 routes added; `--check` passes; no-SQL sweep passes. |
| 6 Security (passkey deferred) | Met | DR-052; packet rev 0.3. The WebAuthn reason (no IP-address RP ID) is correct. |
| 7 CI gates | Met | Run 47918700835 green. |
| 8 Install guide | Met | Stack line, design page paragraph, passkey note. |

## RESULT_UI01b_r1.md: claims vs evidence

| Claim | Verdict |
|---|---|
| 1,584 passed / 267 skipped; 21 UI tests; Playwright 3 passed | True (local and CI) |
| N-113 order DESIGN_WIDE first, then key; variables as stored | True (service.py:572-579; route key includes id) |
| N-114 path via `element_port`; UNKNOWN → `value: null`; unknown context → CONTEXT_UNDEFINED | True (tested) |
| N-119 "same items and order" | Order true, items true; the 404 change is unstated (PR-UI01B-010) |
| N-120 package content only; index-domain lookup same as instantiation | True for the lookup (identical SQL to structure.py:378). Root-type rule is inferred (PR-UI01B-008). Duplicates/paging (PR-UI01B-002) |
| Entry form offers only valid definitions | Only kind/`applies_to` are filtered; context type is not (PR-UI01B-003) |
| Statuses = E.8 minus run/evidence ones | True (ENTERABLE matches STATUSES minus CALCULATED/SIMULATED/MEASURED/VERIFIED) |
| "options left empty are not sent — nothing invented" | True for options; index domains fall back to defaults without notice (PR-UI01B-005) |
| Playwright covers "the full criterion-2 flow" | **Not true**: F.11 counts are missing (PR-UI01B-001) |
| Criteria 1, 2, 3 (UI part), 7 built | Criterion 2 is not fully built |
| PR-UI01A-014 fixed | True (eslint rules + probe tests for `d["innerHTML"]`, `document.writeln`) |
| N-118 withdrawn; DR-052 + register row | DR-052, ADR row, packet and install guide: yes. HANDOFF, dashboard, docstring and OD-TEN-2 register text are stale (PR-UI01B-007) |
| Owner decisions recorded word for word | DECISIONS tables match the packet rev 0.3 status line. Nothing beyond N-119/120/121 and the deferral is marked APPROVED. |

## Items I could not verify

* Playwright locally (I relied on the CI `stack` job, which ran 3 tests green).
* Behaviour on a real Windows / Docker Desktop install (PT checks stay with the owner).
* Whether the idempotent replay of a *refused* freeze could come back as 2xx. If it could, Lifecycle.tsx shows "Freeze passed." without checking `body.passed`; from service.py:303-320 a refusal is raised as an error.

## Decisions that need the owner (plain language)

1. **Structure counts (PR-UI01B-001):** the packet promises the stage counts (10 objects, 56 terminals, 5+12 nets, 50 connections, 8 ports) on the structure page. Show them (possibly with a small new read, which needs your approval as a NEW item), or accept the page without them?
2. **System-root list (PR-UI01B-008):** the topology list also returns "which types can be a system root". PEEP works this out from the package structure rather than reading it from a package declaration. Is that within your N-120 approval, and is the rule acceptable until packages mark root types explicitly?
3. **Contexts in the UI (PR-UI01B-012):** the page can create only the DESIGN_WIDE context, not operating envelopes or points. Values that exist only per operating point (power factor, output current, temperatures) cannot be entered from the page in UI-01b. Accept for now?
4. **Deferred passkey tracking (PR-UI01B-007):** open a tracked open item for "passkey at the named-address step" so it is not lost.
