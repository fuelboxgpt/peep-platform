# S2-RUN-a — result report r2

| Field | Value |
|---|---|
| Task | S2-RUN PR a: requirements, allocations, constraint instances (`TASK_PACKET.md` rev 0.2, APPROVED; DR-057) |
| Branch | `task/S2-RUN` |
| Tests | `pytest -q` with DB: 2180 passed, 267 skipped; `tests/db/test_s2runa_api.py` 34; ruff clean; OpenAPI up to date |
| Status | Review r2 ACCEPT (REVIEW_claude_S2RUNa_r2.md; notes 011, 013 fixed, 012 recorded); owner answers next |

## 1. What was built

| Part | Where |
|---|---|
| Migration 0011 | `migrations/sql/0011_req_allocations.sql`: schema `req` with `req.requirement` (WP2, REQUIREMENT_REVISION) and `req.requirement_allocation` (WP5, REQUIREMENT_ALLOCATION); `wp5.constraint_instance` (WP5, CONSTRAINT_INSTANCE); CONTENT triggers, RLS, grants |
| Requirements (WP2) | `src/peep/revision/requirements.py`: service (list/get/create/replace/delete) and WP2's requirement port |
| Allocations and compilation (WP5) | `src/peep/analysis/allocations.py`: DIRECT and DERIVED, compile to one constraint instance (I-11), findings, WP5's allocation port |
| Revision integration | `revision/service.py` (copy WP2 registry + requirements, P1 allocation findings), `revision/content.py` (requirements and allocations in the content hash when present), `analysis/revision_port.py` (copy tables, serialisation, findings) |
| API | `src/peep/api/routes/requirements.py`: 8 routes (requirements CRUD, allocations list/create/delete); models; OpenAPI regenerated |
| Catalogue 0.3.9-draft | `REQ_SOURCE_REQUIRED`, `UNIT_AMBIGUOUS` (Rev 3.0 MOD-03), `REQUIREMENT_CONFLICT` (Rev 3.0 E.12), `ALLOCATION_TARGET_INVALID` (NEW) |
| Tests | `pytest -q` with DB: 2180 passed, 267 skipped; `tests/db/test_s2runa_api.py` 34; ruff clean; OpenAPI up to date |

## 2. Acceptance (packet PR a)

| # | Criterion | Result |
|---|---|---|
| 1 | Requirements in DRAFT with source, verification method, quantity or UNKNOWN reason | Met: create/replace/delete with N-115 If-Match and ETag; refusals REQ_SOURCE_REQUIRED, UNIT_AMBIGUOUS, REQ_SCHEMA_INVALID (key, relation/value shape, verification method, strings for numbers), RESOURCE_EXISTS; UNKNOWN kept with its reason, never defaulted |
| 2 | DIRECT allocation compiles to the rule with the requirement as input | Met: TC-05 at `sys/inverter[1]`, input `port.ac_3ph.v_ll_rms_required@self:AC_OUT`; instance = the rule's definition, inputs name the requirement; kV requirement accepted for a V input; refusals for stage, rule, input not in the rule (inputs listed), unit dimension, RANGE requirement, duplicate, second requirement (REQUIREMENT_CONFLICT) |
| 3 | DERIVED allocation compiles a checked rule on the method output | Met: needs the analysis in the plan (RESOURCE_NOT_FOUND) and resolved (METHOD_BINDING_UNRESOLVED); generated rule `req.ac_01.dc_link_min_voltage`: `port.dc_bus.v_dc_lo@self:DC_IN GE inv.vsi2l.stage.v_dc_min@self`, EACH_CONTEXT, source kind REQUIREMENT, schema-valid and type-checked before storing |
| 4 | Stale or invalid allocations are found and block the freeze | Met: requirement unit changed to A → finding, P1 FREEZE_POLICY_UNMET; analysis removed from the plan → finding; UNKNOWN requirement listed, freeze not blocked; editing a value needs no recompilation |
| 5 | Copy, content hash, delete | Met: freeze + lockfile verify; child draft carries requirements, allocations and identical instance hashes with new ids; requirements/allocations in the content body only when present; deleting a requirement removes its allocations, instances and registry rows |
| 6 | Module ownership | Met by grants and probes: only WP2 reads/writes `req.requirement`; only WP5 reads/writes allocations and instances; WP5 reads requirements and the lockfile through WP2's ports; another tenant gets REVISION_NOT_FOUND |

## 3. Discrepancies found (recorded)

- **Owner of requirements and allocations.** Rev 3.0 C names MOD-03 as owner of requirement and requirement_allocation;
  S1 §6.2 (KIND_INFO) assigns REQUIREMENT_REVISION to WP2 and REQUIREMENT_ALLOCATION to WP5, and the database has no
  MOD-03 role (`entity_kind.owner_wp` allows WP2/WP3/WP4A/WP5/WP6/WP10). Built per S1 §6.2; the `src/peep/requirements`
  package stays a stub (S2R-N-01).
- **Bind forms.** Method manifests write `port:AC_OUT`, rule expressions `self:AC_OUT`; allocations use the expression
  form and map method binds (OI-065, S2R-N-05).
- **Definition version choice differs between WP3 and WP5** (PR-S2RUNA-012): WP5 prefers a version from a package pinned
  in section A (S2R-N-13); WP3's parameter entry still takes own tenant, then highest. To be aligned in PR b before the
  run reads inputs.
- **OI-067** (DIRECT/DERIVED against AIB §11) stays open.

## 4. NEW items needing an owner answer

| ID | What | Proposal |
|---|---|---|
| S2R-N-01 | Ownership | Requirements owned by WP2, allocations and constraint instances by WP5 (S1 §6.2), in schema `req` (M_data name) and `wp5`; no MOD-03 role in S2 |
| S2R-N-02 | Requirement fields | FR-REQ-002 subset: key `REQ-…`, statement, rationale, priority (free text, no list invented), acceptance criterion, verification method (ANALYSIS, SIMULATION, TEST, INSPECTION, DEMONSTRATION), source (required); per-requirement status left to the revision state in S2 |
| S2R-N-03 | Requirement quantity | Relation MIN, MAX, NOMINAL (value + unit), RANGE (lo ≤ hi + unit), NONE (no quantity); or an UNKNOWN reason instead of the value; `""` is dimensionless |
| S2R-N-04 | Allocation rules | DIRECT only to STAGE-scoped rules; DIRECT and DERIVED feed exactly one value: RANGE and NONE requirements are refused; one requirement per input of a stage (REQUIREMENT_CONFLICT for a second one, either kind) |
| S2R-N-05 | Allocation target form | Input and checked quantity named as `definition` + bind (`self` or `self:PORT`), method binds mapped from `port:PORT` |
| S2R-N-06 | DERIVED compiled rule | Generated rule key `req.<requirement>.<analysis>`, version 1.0.0, `checked GE|LE output` chosen by the engineer with severity HARD/SOFT, EACH_CONTEXT, absolute margin; the method must have exactly one scalar output in S2 |
| S2R-N-07 | Instance inputs and hash | Instance inputs name their source (`requirement` key, or `method` key@version with binding key), never a copy of the value; content hash includes requirements and allocations only when present, so existing hashes stay valid |
| S2R-N-08 | API routes | The 8 routes in §1; DELETE returns 204 with the new ETag |
| S2R-N-09 | Freeze check | P1 fails on allocations that no longer compile or whose compiled instance differs from a fresh compile; UNKNOWN requirement values are shown but do not block (the run reports UNKNOWN) |
| S2R-N-10 | Catalogue codes | `REQ_SOURCE_REQUIRED`, `UNIT_AMBIGUOUS` (a unit the library cannot read), `REQUIREMENT_CONFLICT` (409) added from Rev 3.0; `ALLOCATION_TARGET_INVALID` (422) NEW |
| S2R-N-11 | Deleting a requirement | Removes its allocations and their instances (through WP5's port) instead of refusing |
| S2R-N-12 | One instance per rule and stage | S2 allows one requirement-fed input per rule and stage (a second gives RESOURCE_EXISTS), so results are keyed unambiguously (PR-S2RUNA-006) |
| S2R-N-13 | Which definition version | A version from a package already pinned in lockfile section A first; otherwise WP3's rule (own tenant, then highest version) (PR-S2RUNA-005) |

## 5. Review r1 changes

All ten findings fixed (see `REVIEW_claude_S2RUNa_r1.md`): findings carry a blocking flag, so a stale instance blocks
the freeze whatever the requirement's status, and UNKNOWN inputs appear in the freeze result as non-blocking P1 notes;
binds are checked against the stage's ports and the definition's `applies_to`; seven tests added.

## 6. Not in this PR

Runs, results, assessment and evidence (PR b). Requirement and allocation screens (UI-02). A requirement-sourced input
competing with an entered parameter is reported by the run (PR b), per DR-057 item 2.
