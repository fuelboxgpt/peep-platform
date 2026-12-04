# Review — CL-07 — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6, 2026-12-05) |
| Reviewed branch / commit | `task/CL-07` / `48ee8923335bb76646cea6f5fc5e9fc0969947b7` |
| Inputs read | `tasks/CL-07/TASK_PACKET.md`; `tasks/CL-07/RESULT_r1.md`; `contracts/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; S1 Rev 0.2 PDF; CP Rev 1.1 PDF; AIB Rev 1.1 PDF; WP4A topology specification PDF; `docs/architecture/src/N_contracts.md`; common schemas `ids.schema.json`, `path.schema.json`, `quantity.schema.json`, `error.schema.json`; domain schemas `expression_ast.schema.json`, `constraint_definition.schema.json`, `parameter_instance.schema.json`, `lockfile.schema.json`, `stage_instance.schema.json`, `applicability_result.schema.json`, `block_manifest.schema.json`, `reuse_recommendation.schema.json`; event schemas `envelope.schema.json`, `StructureChanged.v1.schema.json`, `ParameterValuesChanged.v1.schema.json`, `RevisionFrozen.v1.schema.json`; `contracts/errors/error_codes.json`; ports `src/peep/revision/ports.py`, `src/peep/knowledge/ports.py`, `src/peep/design_model/ports.py`, `src/peep/analysis/ports.py`; shared modules `src/peep/shared/canonical.py`, `paths.py`, `actors.py`, `errors.py`; `contracts/fixtures/k3_truth_table.json`; `contracts/fixtures/s1_inv_vsi2l_3w_oracle.json`; `tests/contracts/test_canonical.py` |
| Outcome | **REWORK_REQUIRED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-07-D-001 | MAJOR | `src/peep/shared/canonical.py` lines 32–40, 50–53; `tests/contracts/test_canonical.py` lines 12–20 | N-02 claims RFC 8785/JCS number serialization, but the formatter is not JCS-compatible at the decimal/exponent boundary. For example, Python `repr(1e-6)` normalizes to `1e-6`, while ECMAScript/JCS serializes the same number as `0.000001`. The generic integer branch also accepts arbitrary-size Python integers without enforcing the I-JSON/IEEE-754 number domain. These differences yield different canonical bytes and lockfile hashes across implementations. | The current vectors cover `1.5e-7`, `1e20`, and `1e21`, but not the `1e-6` boundary or out-of-range integers. The implementation uses Python `repr` plus exponent-sign cleanup, not ECMAScript number formatting. | Use a tested RFC 8785 implementation or implement the full ECMAScript number serialization rules. Add cross-language vectors at the decimal/exponent thresholds and define/reject integers outside the supported JCS numeric domain. | — | NEW |
| CX-CL-07-D-002 | MAJOR | `contracts/errors/error_codes.json` (catalogue entries; e.g. lines 14–19 and 22–28) | The catalogue does not meet Rev 3.0 Part N.7’s required per-code fields: it has `meaning`, but no `severity` or user-message template. Also, N-04 promises HTTP mappings including `APPLICABILITY_UNKNOWN`, but that code has `http_status: null`; `EXPR_RESOURCE_LIMIT` is likewise null while `http_status_null` says null is for run/job statuses, which does not describe either entry. | Part N.7 states that each code has an HTTP mapping, retryable flag, severity, and user message template. The current entry shape contains code/status/retryable/meaning/owner/source/mapping provenance. N-04 is in `RESULT_r1.md` lines 23–24. | Add severity and stable user-message template fields for all codes. Give request/evaluation errors their required HTTP mapping, or explicitly classify non-request result statuses and reconcile that exception with N-04 and Part N.7. | — | NEW |
| CX-CL-07-D-003 | MAJOR | `contracts/schemas/common/ids.schema.json` lines 129–148; `contracts/schemas/events/envelope.schema.json` lines 59–60 | The shared actor definition permits `AI`, and every event envelope references it. Consequently the S1 event schemas permit AI as the recorded actor for `StructureChanged`, `ParameterValuesChanged`, or `RevisionFrozen`. Part N.5’s envelope specifies actor kind `USER|SERVICE`; Part N.3 says an AI identity may only create proposals. N-12 adds AI to the shared actor enum but does not narrow the event envelope or define a proposal event. | The schema reference is unconstrained by event type; the three event payload schemas inherit it. This permits event contracts that conflict with the stated actor boundary and weakens audit attribution. | Keep AI available in the shared Actor type for proposal operations, but constrain S1 event envelope actors to USER or SERVICE. If AI-authored events are needed, define the permitted proposal event and get the Part N contract explicitly reconciled. | — | NEW |
| CX-CL-07-D-004 | MAJOR | `src/peep/design_model/ports.py` lines 4, 47–53; `contracts/errors/error_codes.json` entry `STRUCTURE_UNDETERMINED` (around line 418) | The port module promises that “on any error nothing is written,” while I-8 `instantiate` lists `STRUCTURE_UNDETERMINED` as an error. The catalogue says that condition is “persisted as a finding,” and S1 §7.2 I-8 likewise marks it as a finding that is still persisted. The transaction guarantee and the required observable effect are therefore contradictory. | S1 §4.2 requires unresolved configuration to yield STRUCTURE_UNDETERMINED rather than a guessed structure; S1 §7.2 I-8 says the finding remains persisted. | Specify this case as a documented exception to the no-write-on-error rule, or return a structured instantiation result that persists the finding while clearly defining which structural writes are rolled back. Keep the port, catalogue, and S1 mapping consistent. | — | NEW |
| CX-CL-07-D-005 | MAJOR | `src/peep/revision/ports.py`; `src/peep/knowledge/ports.py`; `src/peep/design_model/ports.py`; `src/peep/analysis/ports.py` | The typed ports do not define timeout and cancellation behavior or correlation/causation observability fields. Part N.4 says every port defines these alongside its input/output schemas and stable error semantics. Mutations often carry an actor and some carry an idempotency key, but that does not define deadlines, cancellation, or request correlation across the in-process calls. | Part N.4, line 174. For example, I-6 `evaluate` is synchronous and only names `EXPR_RESOURCE_LIMIT`; its signature has no deadline/cancellation context. | Add a shared call context or document per-operation timeout/cancellation and correlation/causation semantics in the protocol contracts. Preserve actor attribution and specify how observability propagates across port calls. | — | NEW |
| CX-CL-07-D-006 | MINOR | `tasks/CL-07/RESULT_r1.md` line 11 | The schema inventory says “10 new schemas” but then counts 4 common + 5 domain + 4 event schemas, which totals 13. This makes the delivered-schema count ambiguous. | The same line explicitly counts the event envelope plus three event files (four), so the component counts do not reconcile to ten. | Correct the total or explain which items are grouped rather than counted as separate schemas. | — | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| Every schema is valid JSON Schema 2020-12 and cross-file references resolve | MET (CI evidence) | GitHub Actions run 47432467118 completed successfully; the test job passed. I did not run tests locally. |
| Every schema has valid and invalid examples and tests check both | PARTIAL | The repository includes paired examples for the in-scope new schemas and CI passes. The claimed schema inventory count is inaccurate (D-006); this review relied on repository CI rather than independently running the validator. |
| Every port error code exists in the catalogue | MET (static check) | Compared error names in the four port modules with the 49 catalogue codes; no missing port code found. |
| Source alignment: S1 §§4.3–4.9, 6.4, 7; CP §2.6; AIB §5.3; WP4A §11.1; Rev 3.0 Part N | PARTIAL | The schema and port coverage is broadly aligned, but findings D-001…D-005 identify material mismatches or missing contract requirements. |
| Every NEW item is listed in `RESULT_r1.md` | MET | N-01…N-12 are all listed with location and rationale. Their status remains proposed for owner approval. |
| `pytest -q` and `ruff check src tests` pass | MET (CI evidence) | The completed CI job for the reviewed commit shows both commands succeeded. `RESULT_r1.md` reports 218 tests passed and Ruff clean; I did not run them locally. |

## Schema-by-schema audit

| Schema | Review against sources |
|---|---|
| `common/ids.schema.json` | Typed entity/bindable/context references and package/topology identifiers are present; revision-scoped references follow S1 §6.2 and Part V. AI actor scope needs the event-specific constraint in D-003. |
| `common/path.schema.json` | Canonical `sys` root and object/port/terminal/net sigils align with AIB §5.3. N-11’s added name and quoted-index rules are shared by the schema pattern and parser; they remain an explicit proposed extension. |
| `common/quantity.schema.json` | `{value, unit}` shape matches Part N.2; dimensional validation is correctly left to WP3/I-6 rather than JSON Schema. |
| `common/error.schema.json` | Port error envelope is compatible with S1 §7.1 and maps cleanly to the catalogue, with optional path/details and correlation ID. Catalogue metadata omissions are reported in D-002. |
| `domain/expression_ast.schema.json` | N-05 node shapes are represented; the callable set matches CP §2.6. Schema-shape validation is separated from I-6 type/dimension validation as intended. |
| `domain/constraint_definition.schema.json` | WP4A §11.1 fields are represented; N-06 supports either predicate or lhs/comparator/rhs and rejects the invalid form combinations in examples. |
| `domain/parameter_instance.schema.json` | Required context, value-form alternatives, and single-row conditional rules track S1 §6.4; cross-table, unit-dimension, and actor authorization checks are left to WP3. |
| `domain/lockfile.schema.json` | Header and sections A–D are required for S1, C permits an empty list, and E remains optional per GC-01/OD-06. Hash behavior follows N-03, subject to the JCS serialization defect in D-001. |
| `domain/stage_instance.schema.json` | N-09’s proposed summary carries revision, topology, hashes, counts, ports, and findings; this is a plausible DTO for S1 §7.2 I-8. The unresolved-structure error/finding semantics need the correction in D-004. |
| `domain/applicability_result.schema.json` | Existing Part U draft schema uses C1–C9 with K3 outcomes; it is outside the new S1 contract set and remains marked DRAFT. |
| `domain/block_manifest.schema.json` | Existing Part U draft follows the reuse-library manifest fields and package composition; it is not a CL-07 NEW decision and remains DRAFT. |
| `domain/reuse_recommendation.schema.json` | Existing Part U draft distinguishes outcome/status and reasons; outside the CL-07 S1 implementation slice. |
| `events/envelope.schema.json` | N.5 envelope fields and event metadata are present; actor scope differs from N.5 (D-003). |
| `events/StructureChanged.v1.schema.json` | Event name/version/aggregate and added/removed paths match the Part N.5 event summary. |
| `events/ParameterValuesChanged.v1.schema.json` | Changed path/definition/context and stale summary match the Part N.5 payload description. |
| `events/RevisionFrozen.v1.schema.json` | Freeze class, revision, and hashes match the Part N.5 event summary. |

## NEW-item audit (N-01…N-12)

| Item | Assessment |
|---|---|
| N-01 — shared `peep.shared` value package | Reasonable module-boundary choice; no source requires tables in this package. Keep proposed pending owner approval. |
| N-02 — RFC 8785/JCS number rules | Justified need, but current serializer does not implement the claimed number formatting (D-001). |
| N-03 — lockfile hash includes stable header and excludes generated time/hash | Reasonable deterministic hash scope; ensure the canonical byte serializer is corrected (D-001). |
| N-04 — HTTP mappings for uncovered codes | Direction is needed, but required N.7 catalogue fields are absent and some claimed mappings remain null (D-002). |
| N-05 — AST node shapes | Necessary contract detail; shapes cover the CP §2.6 function set and keep type/dimension checking in I-6. |
| N-06 — predicate form | Reasonable way to represent boolean-only structural/interlock constraints alongside WP4A comparator constraints. |
| N-07 — `value_form` enum | Useful closure of S1 §6.4’s free-text form; corresponding per-form checks are expressed in the schema. |
| N-08 — section C binding fields | Reasonable future-ready fields while S1 accepts an empty C section under GC-01. |
| N-09 — `StageInstance` field set | Reasonable proposed DTO where S1 §7.2 names the type but leaves fields open; align error/finding behavior per D-004. |
| N-10 — `GATE_DRIVE` type name | A needed explicit type label; S1 §4.3 identifies gate port members but does not name this type. Keep proposed pending owner/WP4A approval. |
| N-11 — path names and quoted indexes | Fills gaps left by AIB §5.3; schema and parser agree, but these additions remain proposed. |
| N-12 — actor kind `AI` | Useful for proposal-only identity, but the shared actor type is also used by S1 event envelopes; constrain event actors or reconcile N.5 (D-003). |

## Validation-claims check

The result reports 218 passing tests and clean Ruff. GitHub Actions run 47432467118 for the reviewed commit completed successfully; its test job shows `ruff check src tests` and `pytest -q` both passed. I did not run either command locally. The CI result confirms the authored checks pass, but the tests do not cover the JCS 1e-6 boundary or enforce Part N.7’s catalogue metadata requirements.

## Items the reviewer could not verify

- Tests were not independently run in this environment; the completed GitHub Actions job is the validation evidence.
- The contracts are DRAFT, and N-01…N-12 remain for owner approval. This review assesses their source alignment and implementation consistency, not owner authorization.
- The schema inventory in RESULT_r1.md is inconsistent as noted in D-006.

## Decisions the reviewer believes need the owner

- Review and decide N-01…N-12 after correcting D-001…D-005. In particular, approve the JCS number domain, resolve whether `APPLICABILITY_UNKNOWN` has an HTTP mapping, and reconcile AI actor scope with Part N.5.
