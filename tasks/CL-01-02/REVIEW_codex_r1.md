# Review — CL-01/CL-02 — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 2026-12-05) |
| Reviewed branch / commit | `fuelboxgpt/peep-platform` `task/CL-01-02` / `38552b22dab2e70ce9ea287c600e153399fac6ea` |
| Inputs read | `tasks/CL-01-02/TASK_PACKET.md` rev 0.3; `tasks/CL-01-02/RESULT_r1.md`; `tasks/CL-01-02/evidence/BUILD_EVIDENCE.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `docs/architecture/src/U_reuse_library.md`; `docs/architecture/src/V_tenancy_deployment.md`; `contracts/schemas/domain/block_manifest.schema.json`; `contracts/schemas/domain/applicability_result.schema.json`; `contracts/schemas/domain/reuse_recommendation.schema.json`; `worksheets/reuse_applicability.py`; `worksheets/fixtures/reuse_blocks.json`; `tests/golden/test_reuse_applicability.py`; `pyproject.toml` |
| Outcome | **REWORK_REQUIRED** |

The branch was verified at the requested commit before review: comparing `task/CL-01-02` with `38552b22dab2e70ce9ea287c600e153399fac6ea` returned identical refs (0 commits ahead/behind). The reviewed implementation is the eight-commit change from packet input `edb905e` to this commit.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL0102-D-001 | MAJOR | `docs/architecture/src/V_tenancy_deployment.md:51-55, 66-84` | The tenant data model is internally inconsistent and permits a cross-tenant organisation association. V.3 says every table has non-null `tenant_id`, then says SYSTEM packages use NULL. More critically, `membership.tenant_id` and `membership.organisation_id` are independent foreign keys; the DDL does not require the organisation to belong to that same tenant, despite the stated no-cross-tenant-FK invariant. | A membership row can refer to tenant A and an organisation owned by tenant B. That contradicts V-AC-02's isolation goal and makes the “one simple predicate” account incomplete for this relationship. | Define the SYSTEM-row exception consistently in the key/RLS rules. Add tenant-scoped composite keys and a composite membership-to-organisation foreign key (or equivalent enforced constraint), and specify tests for mismatched tenant/organisation inserts. | — | NEW |
| CX-CL0102-D-002 | MAJOR | `worksheets/reuse_applicability.py:135-149`; `docs/architecture/src/U_reuse_library.md:111`; `tasks/CL-01-02/TASK_PACKET.md:112` | C2 only compares required port-type strings. It does not check direction, units, or polarity, although the packet requires compatible types, units, and polarity and Part U says direction and units must be compatible. This can mark an incompatible block reusable or composable. | `c2_interfaces` builds `available` from `port_type` alone and returns TRUE when the requested type multiset is present. The fixture schema carries direction but the evaluator ignores it; no target-side unit/polarity contract is evaluated. | Evaluate port identity/type, direction, units, and polarity against the target requirements; return FALSE/UNKNOWN with specific reasons when incompatible or unspecified. Add negative tests for each incompatibility. | — | NEW |
| CX-CL0102-D-003 | MAJOR | `worksheets/reuse_applicability.py:282-298, 332-355` | Composition C1 is set TRUE whenever the target has any non-empty `function_required`; the code never checks that the selected recipe provides that function. The slot `count` is also not used in composition validation (it only appears in the selected label). A wrong recipe or count can therefore receive COMPOSE. | The packet requires C1 to be provided by the composition and its CTX-6 oracle is a three-leg inverter plus a DC link. The current implementation accepts composition C1 without a functional relation check; the composition test checks that all returned results are TRUE for the one happy-path fixture only. | Validate the composition's declared provided function against the target and validate every role, count, port binding, and member result before selecting COMPOSE. Add negative tests for wrong function, missing role/count, and invalid binding. | — | NEW |
| CX-CL0102-D-004 | MAJOR | `worksheets/reuse_applicability.py:51-52`; `docs/architecture/src/U_reuse_library.md:106`; `tasks/CL-01-02/TASK_PACKET.md:156` | Applicability criteria omit the required evidence reference. The packet and Part U require each criterion result to carry an evidence reference, but `crit()` returns only result, reason, failed quantities, and values; no criterion path adds `evidence_ref`. The schema makes that field optional, and tests do not assert it. | As written, a successful engineering calculation or a failed check cannot be traced to the evidence/run record from its criterion result, contrary to U-AC-03. | Include a validated evidence reference for each criterion result that depends on evidence/calculation, and define the explicit representation for criteria with no evidence reference. Assert the reference contract in tests and the schema. | — | NEW |
| CX-CL0102-D-005 | MAJOR | `pyproject.toml:12`; `tasks/CL-01-02/TASK_PACKET.md:58-75`; `tasks/CL-01-02/RESULT_r1.md:41, 77, 117` | The branch modifies `pyproject.toml` to add `jsonschema`, outside the packet’s allowed paths. The result report records the deviation as an author self-finding and lists accept/rework as a human decision required; no owner decision is recorded. | Packet §4 limits changes to its path list. The result report says the dependency change is outside scope and “flagged” for owner/reviewer, while also recording the decision as required for merge. | Obtain and record the owner’s decision under the packet’s decision rules, or remove the out-of-scope dependency change and use an in-scope validation approach. Do not treat the author’s ACCEPTED self-finding as owner approval. | CL-CL0102-003 | STILL_OPEN |

Severity: CRITICAL = acceptance criterion failed or engineering error; MAJOR = material gap or inconsistency; MINOR = local defect; OBSERVATION = no change required. ACCEPT or ACCEPT_WITH_OBSERVATIONS with an open CRITICAL or MAJOR finding counts as REWORK_REQUIRED.

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| U-AC-01 | MET | Part U maps block member kinds to existing package types. |
| U-AC-02 | MET | The DRAFT manifest schema and fixture validation are present; schema remains appropriately marked DRAFT. |
| U-AC-03 | PARTIAL | C2 omits required compatibility dimensions; criterion records omit required evidence references (D-002, D-004). |
| U-AC-04 | MET | Recommendation rules and record schema are present; tested outcomes cover the listed fixture recommendations. |
| U-AC-05 | MET | Proposed maturity states, transitions, evidence and approvers are specified. |
| U-AC-06 | MET | Scopes, permissions, governance, import/export and security design are described. |
| U-AC-07 | MET | Module, data, interfaces, workflows and staleness integration are described. |
| U-AC-08 | PARTIAL | The happy-path fixture matrix is covered, but the evaluator's C2 and composition semantics are incomplete; no negative tests expose those false-positive paths (D-002, D-003). |
| U-AC-09 | MET | Part U includes a traceability section for the specified owner-requirement sections. |
| V-AC-01 | MET | Three tenancy options are compared and a proposed direction is recorded. |
| V-AC-02 | PARTIAL | Tenant/org referential integrity and the SYSTEM tenant-key exception conflict or remain unenforced (D-001). |
| V-AC-03 | MET | Local and OIDC identity modes and identity remapping are described. |
| V-AC-04 | MET | Options and a prototype test plan with pass criteria are provided; the choice is explicitly unverified. |
| V-AC-05 | MET | Local/cloud storage, runtime, identity and adapter choices are described. |
| V-AC-06 | MET | Export contents, import sequence, preserved data and exclusions are specified. |
| V-AC-07 | MET | Residency direction and revisit trigger are recorded. |
| V-AC-08 | MET | Traceability to the owner requirements and v2.3 items is provided. |
| C-AC-01 | MET | New ADRs and register entries are included in the change set. |
| C-AC-02 | MET | Reconciliation and related register entries are claimed and present in the change set. |
| C-AC-03 | MET | Fixture data is explicitly labelled illustrative and not manufacturer data. |
| C-AC-04 | PARTIAL | Build evidence reports 223 pages and a known low-text page defect (CL-CL0102-006); I did not independently inspect the generated PDF/DOCX. |
| C-AC-05 | PARTIAL | The result lists the `pyproject.toml` scope deviation as requiring an owner decision, but no owner decision is recorded (D-005). |

## Validation-claims check

The result and build-evidence report claim `pytest -q`: 39 passed, plus lint, schema checks, and a successful document build. The GitHub Actions `ci` push run for the reviewed commit is completed with conclusion `success` (run 47415872944). The evidence file records the test command and environment, but I did not independently execute `pytest -q` or inspect the workflow logs; thus I cannot independently confirm the reported 39-test count. The result explicitly says no model validation, simulation, physical validation, or test on the owner’s Windows PC was performed; I found no claim that those activities were completed.

**Reviewer test command:** `pytest -q` — **NOT RUN**; this review was performed through the GitHub connector, which provides repository file and CI-status access but no repository execution environment.

## Items the reviewer could not verify

- An independent `pytest -q` run or raw test log/count for the reviewed commit.
- Generated PDF/DOCX visual layout and the claimed page/diagram counts.
- Windows-local feasibility or any simulation, model, or physical-validation result (the deliverable correctly marks these as not performed).

## Decisions the reviewer believes need the owner

- Decide whether to accept the out-of-scope `pyproject.toml` dependency change or require its removal, and record that decision in the owner-controlled decision record.
- Confirm the intended SYSTEM-package tenant-key exception after the tenant model is made internally consistent.
