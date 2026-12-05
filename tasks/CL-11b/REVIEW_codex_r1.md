# Review — CL-11b — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6, 2026-12-05) |
| Reviewed branch / commit | task/CL-11b / 3184717a267793791a94b7d318d4c045aa721bed |
| Inputs read | tasks/CL-11b/TASK_PACKET.md; tasks/CL-11b/RESULT_r1.md and RESULT_r2.md; tasks/CL-11b/PREREVIEW_claude_r1.md; tasks/CL-11b/RESPONSE_prereview_r1.md; tasks/templates/REVIEW_TEMPLATE.md; docs/decisions/DCP-001_S1_Decision_Closure_Pack.md; contracts/schemas/domain/topology_package.schema.json; migrations/sql/0002_wp4a_knowledge.sql; src/peep/knowledge/loader.py; packages/fixtures/topo.cells@1.4.0.json, topo.inverters@2.3.0.json, vocab.porttypes@1.1.0.json and HASHES.json; tests/db/test_knowledge.py; pyproject.toml; S1 Rev 0.2 extracted text §§4.2–4.3, 6.4; WP4A source excerpts and citations recorded in PREREVIEW_claude_r1.md |
| Outcome | **REWORK_REQUIRED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11b-D-001 | MAJOR | src/peep/knowledge/loader.py:256–275; contracts/schemas/domain/topology_package.schema.json:494–519; tests/db/test_knowledge.py:308–329 | The transition validator checks that both state keys exist, neither endpoint is PROHIBITED, no more than one gate bit differs, and every on/off command names a controlled switch. It does not require the sequence to perform the state-vector change it declares. For example, P→Z has P=(S_hi ON, S_lo OFF) and Z=(S_hi OFF, S_lo OFF), but a schema-valid sequence ["on:S_lo"] passes these checks and never turns S_hi off. The action sequence stored in the projection can therefore contradict the approved D-08 transition. | The DCP-001 D-08 row calls for the sample transition P→Z [off:S_hi], then Z→N [wait:t_dead, on:S_lo], with a package-validation regression. Current tests reject direct P→N and transitions involving PROHIBITED states, but have no mismatched or missing gate-action mutation. The loader only checks the action target name at lines 272–275. | Derive required on/off commands from the source and destination gate vectors. Reject missing, extra, or opposite-direction gate commands; add path-reporting mutations for P→Z with the wrong command and with no required command. | PR-CL-11b-007 (the direct-transition defect is closed; this is an additional gap) | NEW |
| CX-CL-11b-D-002 | MAJOR | contracts/schemas/domain/topology_package.schema.json:422–486; src/peep/knowledge/loader.py:244–275; migrations/sql/0002_wp4a_knowledge.sql:188–200; tests/db/test_knowledge.py:283–329 | A VALID or TRANSITIONAL switching state may omit `output` in the file: the schema requires only key, class and gates, and semantic validation does not check output. The database later rejects the projected row because N-31’s CHECK requires output_connection for every non-PROHIBITED state. That late CHECK failure does not satisfy R-07’s PACKAGE_SCHEMA_INVALID response with a JSON path and can escape as a database constraint error. | The SQL check is at migration line 200. The current semantic mutation list covers hazard/class and transition cases, but no missing-output case. The fixture supplies output for P, N and Z, so the successful golden load does not exercise this invalid package. | Add a schema conditional or semantic check requiring output for VALID and TRANSITIONAL states; emit PACKAGE_SCHEMA_INVALID with the switching-state JSON path before inserting package_version. Add a publication test that checks the code, path and rollback. | N-31 | NEW |
| CX-CL-11b-D-003 | MAJOR | migrations/sql/0002_wp4a_knowledge.sql:87–105; tasks/CL-11b/RESULT_r2.md, N-40 | N-40 deliberately allows terminal direction and domain_kind to remain NULL when the package does not state them. This preserves the “do not default unknown values” rule and matches the current fixture inputs, but it conflicts with WP4A §16.3’s NOT NULL DDL. The result records the conflict without an owner disposition, so compliance with the source contract is unresolved. | The terminal table has nullable domain_kind and direction columns (migration lines 91–94); the fixture uses absent values for cell and stage terminals, and tests assert NULL direction. N-40 itself records the WP4A DDL discrepancy. | Obtain owner approval for this source deviation, or define a lossless mapping for unstated values that satisfies the WP4A constraint. Record the decision before treating R-02 as fully source-aligned. | — | NEW |
| CX-CL-11b-D-004 | OBSERVATION | src/peep/knowledge/loader.py:666–696; migrations/sql/0002_wp4a_knowledge.sql:290–301, 327–338; tasks/CL-11b/RESULT_r2.md, N-41 | The tenant-versus-SYSTEM topology rule is implemented consistently: definitions and variants are scope-local and variant/revision references use strict-scope checks. However, prohibiting tenants from extending SYSTEM topology definitions is a new product policy, not a rule established by the cited S1/WP4A text. It remains an owner decision. | The loader selects definitions only in the publisher’s scope; the database rejects cross-scope variant and revision references. Tests cover a tenant publishing the same key and revision number as SYSTEM and a direct strict-scope bypass. N-41 records the new policy. | Owner to approve or revise N-41. Keep the strict-scope behavior if approved. | PR-CL-11b-004 (implementation gap closed; policy remains NEW) | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | Draft 2020-12 schema and neutral AST references are used by the loader. |
| R-02 | MET | The requested knowledge tables exist; constraints, bindings and modes are stored on topology_revision. |
| R-03 | MET | All 15 tables derive tenant/scope from package_version, use FORCE RLS, and limit inserts to peep_wp4a or peep_release under their scope policy. |
| R-04 | MET | Composite type/terminal keys and tr_scope_ref constrain cross-row references to own-tenant or SYSTEM data; strict scope is applied to topology definitions, variants and revisions. |
| R-05 | MET | Each knowledge table has update/delete and truncate guards; published-package inserts are blocked outside the package’s publication transaction. |
| R-06 | MET | Package row, dependencies and projection are written in the caller’s transaction; role is checked and restored. |
| R-07 | PARTIAL | The semantic validator covers the reported reference, duplicate, AST, slot, domain and D-08 cases. D-001 and D-002 identify two remaining switching-state validation gaps. |
| R-08 | MET | Canonical hashes cover the topology closure and tests check recomputation, ordering/prose changes, and a structural change in a required type. |
| R-09 | MET | Compatibility includes reflexive and both directional pairs; conformance closure is transitive. |
| R-10 | MET | Schema and database enforce PROHIBITED iff hazard is present. |
| R-11 | MET for package projection | Fixture projection counts and fidelity are tested. N-42’s instantiated-port interpretation is explicitly deferred to CL-11c. |

## Prior pre-review closure check

| Pre-review findings | Status | Check |
|---|---|---|
| PR-CL-11b-001…004 | VERIFIED_CLOSED | Own-side compatibility rule; transaction-bound package writes; typed terminal references; scope-local topology definitions and strict references are present and have regression coverage. N-41 still needs owner disposition. |
| PR-CL-11b-005…006 | VERIFIED_CLOSED | Duplicate variant revisions are rejected; closure key collisions are reported and projection resolves through the origin map. |
| PR-CL-11b-007 | VERIFIED_CLOSED for the reported defect | Fixture follows P→Z→N and N→Z→P; tests cover direct P→N and prohibited endpoints. D-001 is a separate sequence/action consistency gap. |
| PR-CL-11b-008…010 | VERIFIED_CLOSED | Unstated direction stays NULL; semantic validation gaps were added; structural views sort set-like content and preserve intended order-sensitive sequences. |
| PR-CL-11b-011…012 | VERIFIED_CLOSED | Golden counts filter by tenant; loader pre-checks duplicate package/revision publication and maps the listed uniqueness cases. |
| PR-CL-11b-013…015 | VERIFIED_CLOSED | Fixture deviations are labelled, TH_CASE is required per GC-05, and the stage-owned eight-port interpretation is recorded as N-42. |
| PR-CL-11b-016…021 | VERIFIED_CLOSED | Caller role is checked/restored; member terminals use typed composite FKs; result claims are restated; regclass lookup, uniform hidden-package errors, semantic star test and transitive conformance are present. |

## NEW-item assessment (N-30…N-43)

| Item | Assessment |
|---|---|
| N-30 | Recommend approval. Own-tenant package resolution precedes SYSTEM resolution and a database test verifies the dependency points to the tenant package. |
| N-31 | The database rule is sensible and allows the WP4A prohibited-state example without an output. The file-level validation is incomplete; see D-002. |
| N-32 | Recommend approval as a staged schema reconciliation: an indexed terminal definition carries its index domain here; CL-11c must include the concrete index value in terminal instance keys. |
| N-33 | Recommend approval for the catalogue’s current forms. The schema/loader constrain paths to one slot level, exact-version requirements, a single lower-case index variable and net-only wildcard use. |
| N-34 | Recommend approval. Package hashes use canonical JSON; topology structure hashes include identity, behavior and sorted structural views of reachable types, port types and domains. Tests exercise these distinctions. |
| N-35 | Verified: jsonschema is a runtime dependency in pyproject.toml. |
| N-36 | Recommend approval. First publication creates the definition/variant; later revisions reuse them, and identity attributes are checked before reuse. |
| N-37 | Recommend approval as an S1 staging choice. Constraint definitions, method bindings and operating modes remain on the immutable topology revision until WP5 projection. |
| N-38 | Recommend approval. The loader inserts reflexive and both directional compatibility rows; the projection test checks them. |
| N-39 | The insert-time package-version check is applied across the 15 tables and published-package tests cover tenant and release roles. The separate claim that publication inside a savepoint fails closed is not exercised by a named regression test in test_knowledge.py; add that case before relying on the claim. |
| N-40 | Owner decision required. The NULL policy avoids inventing direction/domain data but conflicts with WP4A §16.3 NOT NULL. |
| N-41 | Owner decision required. The same-scope rule is implemented, but the prohibition on extending SYSTEM topologies is a new product policy. |
| N-42 | Recommend approval for CL-11c planning. DCP-001 GC-04 assigns GATE_HI/LO to the stage, and the S1 “8 ports” count is interpreted as stage-owned ports; the six position GATE ports make 14 instances total. CL-11c must verify both counts against F-S1. |
| N-43 | D-08’s P→Z→N and N→Z→P fixture and prohibited-endpoint/direct-transition checks are present. Treat the at-most-one-gate-change and unvalidated wait-parameter rules as NEW policy for owner confirmation. Sequence actions must also be tied to gate-vector changes (D-001). |

## Validation-claims check

RESULT_r2 reports `pytest -q`: 450 passed on PostgreSQL 16.15 (205 database tests, including 73 in test_knowledge.py), and `ruff check src tests migrations`: clean. GitHub Actions run 47508138269 for commit 3184717 completed successfully; its job shows both Ruff and `pytest -q` succeeded. I did not rerun the suite locally.

## Items the reviewer could not verify

- Owner disposition of N-40 and N-41, and approval status for the remaining NEW policy items.
- The N-39 savepoint-specific behavior; the checked-in tests exercise post-publication writes but do not explicitly exercise this savepoint case.
- CL-11c’s F-S1 object/port instance counts, which are outside this deliverable’s projection scope.

## Decisions the reviewer believes need the owner

- Resolve N-40’s nullable terminal direction/domain_kind versus WP4A §16.3 NOT NULL conflict.
- Approve or revise N-41’s rule that tenants cannot add variants or revisions to SYSTEM topologies.
- Review N-30…N-43 as NEW items requiring owner approval, including N-43’s timing-validation boundary and N-42’s F-S1 port-count interpretation.
