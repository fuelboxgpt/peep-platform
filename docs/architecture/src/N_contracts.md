# Part N — APIs, events and internal contracts

## N.1 Contract layers

| Layer | Form | Source of truth | Scope |
|---|---|---|---|
| External REST API | OpenAPI 3.1 + JSON Schema 2020-12 | `contracts/openapi/` | UI, scripts, external integrations only (v2.3 §14.4) |
| Internal module interfaces | Typed Python protocols (ports) + DTO package | `src/<module>/ports.py`, `contracts/schemas/domain/` | In-process; no OpenAPI imposed (assignment Part N) |
| Domain events | JSON Schema per event type and version | `contracts/schemas/events/` | Outbox → consumers |
| Agent jobs | Signed job envelope schema | `contracts/schemas/jobs/` | Gateway ↔ agents |
| Adapter capability manifests | YAML schema | `contracts/schemas/adapters/` | MOD-16 |
| Method packages | Manifest schema (D.3.1) | `contracts/engineering/` | MOD-04/06 |

The Word/PDF master is the human-readable design authority. Machine contracts are the implementation authority. A conflict between them is a discrepancy, resolved by change control (v2.3 §13.17).

## N.2 External REST API

**Conventions (retained from v2.3 §13.4).**

| Concern | Rule |
|---|---|
| Base path | `/api/v1` (major incompatibilities → `/api/v2`) |
| Format | JSON UTF-8; RFC 3339 UTC timestamps; quantities as `{"value": …, "unit": "…"}` |
| Identity | OIDC bearer token; project scope checked on every request |
| Concurrency | `ETag` / `If-Match` on mutable resources; 409 on conflict |
| Idempotency | `Idempotency-Key` header required for job creation and retryable mutations; same key + same body → same result; same key + different body → 422 `IDEMPOTENCY_KEY_REUSED` |
| Async work | 202 + `Location` of a job/run resource |
| Pagination | Cursor-based (`next_cursor`), stable sort |
| Errors | RFC 9457 Problem Details with `code`, `correlation_id`, `field_errors` |
| Compatibility | Additive optional fields only within a major version; unit, meaning and enum semantics never changed silently |

**Resource catalogue (principal).**

| Method and path | Purpose | Owner module |
|---|---|---|
| `POST /projects`, `POST /products`, `POST /products/{id}/variants` | Workspace | MOD-02 |
| `POST /variants/{id}/revisions` | Create draft (optional `parent_revision_id`) | MOD-14 |
| `POST /revisions/{id}:submit`, `:return`, `:reject`, `:freeze` | Lifecycle | MOD-14 |
| `GET /revisions/{id}/lockfile`, `POST /revisions/{id}/lockfile:verify` | Lockfile | MOD-14 |
| `POST /revisions/{id}/requirements`, `POST /requirements/{id}/allocations` | Requirements | MOD-03 |
| `POST /revisions/{id}/stages` (instantiate), `POST /revisions/{id}/port-bindings` | Structure | MOD-05 DS |
| `GET /revisions/{id}/elements?path=…` | Path resolution, bindables | MOD-05 DS |
| `PUT /revisions/{id}/parameters` (batch upsert by (path, definition, context)) | Parameters | MOD-05 PC |
| `POST /revisions/{id}/envelopes`, `POST /envelopes/{id}:generate` | Contexts | MOD-05 PC |
| `POST /revisions/{id}/analyses` | Request analysis (plan + execute) | MOD-06 |
| `GET /revisions/{id}/impact-preview?changes=…` | Read-only impact | MOD-06 |
| `GET /runs/{id}`, `GET /runs/{id}/outputs` | Run records | MOD-06 |
| `POST /component-selections` | Selection report | MOD-07 |
| `POST /revisions/{id}/boms`, `GET /boms/{id}/diff/{other}` | BOM | MOD-08 |
| `POST /revisions/{id}/electrical-designs/{ed}:import`, `:export` | Schematic sync | MOD-09 |
| `POST /revisions/{id}/mcu-allocations`, `POST /revisions/{id}/firmware-builds` | Firmware | MOD-10 |
| `POST /revisions/{id}/simulation-runs` | Simulation | MOD-12 |
| `POST /test-executions/{id}:readiness`, `:submit`, `/results` | Verification | MOD-13 |
| `POST /revisions/{id}/release-records` | Release | MOD-14 |
| `GET /jobs/{id}`, `POST /jobs/{id}:cancel` | Jobs | MOD-15 |
| `POST /approvals` | Approvals | MOD-15 |

**Example — batch parameter upsert (object-bound, replacing v2.3 §13.4.2 global keys).**

```http
PUT /api/v1/revisions/0193a9f2-…/parameters
If-Match: "rev-12"
Idempotency-Key: 6f1c…-set-ac-out
Content-Type: application/json

{
  "values": [
    { "path": "sys/inverter[1]:AC_OUT",
      "definition": "port.ac_3ph.v_ll_rms@1.0.0",
      "context": "DESIGN_WIDE",
      "behaviour": "INPUT", "configurability": "ENTERED", "status": "SPECIFIED",
      "value": {"form": "SCALAR", "value": 415, "unit": "V"},
      "provenance": {"kind": "REQUIREMENT", "ref": "REQ-AC-001"} },
    { "path": "sys/inverter[1]:AC_OUT",
      "definition": "port.ac_3ph.pf@1.0.0",
      "context": "ENV-INV-001/OP-005",
      "behaviour": "INPUT", "configurability": "ENTERED", "status": "UNKNOWN",
      "missing_data_reason": "OI-002 output PF envelope not specified" }
  ]
}
```

```http
HTTP/1.1 200 OK
ETag: "rev-13"

{ "revision_token": "rev-13",
  "written": [ {"instance_id": "0193a9f4-…", "path": "sys/inverter[1]:AC_OUT", "definition": "port.ac_3ph.v_ll_rms@1.0.0"},
               {"instance_id": "0193a9f4-…", "path": "sys/inverter[1]:AC_OUT", "definition": "port.ac_3ph.pf@1.0.0"} ],
  "impact": {"stale_runs": 2, "stale_constraint_results": 7, "preview": "/api/v1/revisions/0193a9f2-…/impact/9c1e…"} }
```

**Example — request analysis.**

```http
POST /api/v1/revisions/0193a9f2-…/analyses
Idempotency-Key: 2b7e…
{ "outputs": [ {"definition": "pos.switch.t_j", "path_pattern": "sys/inverter[1]/leg[*]/S_*"},
               {"constraint": "TC-05", "path": "sys/inverter[1]"} ],
  "envelope": "ENV-INV-001", "generators": ["NAMED"], "fidelity_max": "L3" }

HTTP/1.1 202 Accepted
Location: /api/v1/runs/0193aa10-…
{ "run_id": "0193aa10-…", "status": "QUEUED", "plan_hash": "sha256:4e…" }
```

**Example — structured error.**

```json
{ "type": "https://errors.peep/unit-dimension-mismatch",
  "title": "Parameter unit is incompatible",
  "status": 422, "code": "UNIT_DIMENSION_MISMATCH",
  "detail": "port.ac_3ph.v_ll_rms expects dimension VOLTAGE; received unit 'A'.",
  "correlation_id": "01JDX…",
  "field_errors": [ {"path": "values[0].value.unit", "expected_dimension": "M L2 T-3 I-1", "received_unit": "A"} ] }
```

(The `errors.peep` host is illustrative, not a registered URL.)

## N.3 Authentication and authorisation

* OIDC with MFA for privileged roles (IdP choice OD13-03, TBD).
* Authorisation: RBAC roles (A.3) plus attribute rules. Examples: separation of duties (an approver must differ from the author), project scope, and "AI identity may only create proposals".
* Scopes per API domain: `design:read`, `design:write`, `analysis:run`, `release:approve`, `agent:execute`, and so on.
* Object-level authorisation is checked on every request, query, artefact download and agent operation. Unguessable IDs are not authorisation (v2.3 §12.19).

## N.4 Internal module interfaces

Rev 1.1 interfaces I-1…I-10 are retained with their invariants (AIB §16). Revision 3.0 adds I-11…I-22 for the domains that AIB did not cover.

| ID | Provider → consumer | Operations (summary) | Key invariants |
|---|---|---|---|
| I-1 | WP2 → all | create_draft, submit, return, reject, request_freeze, get/verify_lockfile, publish/resolve_package, record_milestone | Frozen immutable; packages immutable |
| I-2 | WP4A → WP3 | list_bindables, resolve_path, electrical_location, events BindablesCreated/Removed | Every object, port and net registered with a canonical path |
| I-3 | WP3 → WP5 | resolve_parameter_snapshot (immutable, hashed), generate_contexts, get_configuration | UNKNOWN never defaulted |
| I-4 | WP5 → WP3 | write_derived_values(run, values), write_proposals | DRAFT only; derived writes carry the run ID |
| I-5 | WP4A → WP5 | objects/ports/nets queries, cell_states, interlocks, constraint_definitions, method_bindings, structure_hash | From the pinned topology revision |
| I-6 | WP5 → all | typecheck, evaluate (K3 + error channel) | One evaluator version per revision; sandboxed |
| I-7 | WP3 ↔ WP2 | Parameter package publication; lockfile A contribution; lock-stage milestones | — |
| I-8 | WP4A ↔ WP2 | Topology publication (change class), instantiate, bind_ports, lockfile B | Instantiation only in DRAFT |
| I-9 | WP5 ↔ WP2 | Runs, method resolutions (lockfile C), assessment, evidence | Runs immutable |
| I-10 | WP6/MOD-07 → WP2, WP5 | Component revision pins (lockfile D), curve read-through, pin maps | Component revisions immutable |
| I-11 | MOD-03 → MOD-06 | create_requirement, allocate(requirement, constraint_definition, scope, kind) | Allocation compiles to a typed constraint instance |
| I-12 | MOD-06 → all | request_analysis, preview_impact, replay | Plans hashed; results RECORD |
| I-13 | MOD-07 → MOD-08/09/10/06 | screen, evaluate_candidates, get_pin_map, get_footprint | Only APPROVED_FOR_DESIGN for release |
| I-14 | MOD-08 → MOD-09/11/14 | generate_bom, validate_bom, diff_bom, approve_alternate | BOM ⇄ schematic consistency |
| I-15 | MOD-09 → MOD-08/10/11 | import/export/accept_sync, semantic checks, cross_probe | 3-way sync; lossy fields declared |
| I-16 | MOD-10 → MOD-09/13 | allocate_resources, generate_bsp_config, register_build/test, prepare_release, request_signing | No keys in PEEP |
| I-17 | MOD-11 → MOD-14 | compile/export constraints, ingest reports, build manufacturing package | No universal creepage values |
| I-18 | MOD-12 → MOD-06/13 | submit_simulation, ingest_manual_result, compare, correlate | Probe-map normalisation |
| I-19 | MOD-13 → MOD-14 | readiness, execution, measurements, acceptance, coverage, evidence package | Readiness gate before physical execution |
| I-20 | MOD-16 → MOD-09/10/11/12/13 | resolve_adapter, check_capabilities, execute_job, validate_manual_package | Signed, scoped, expiring jobs |
| I-21 | MOD-15 → all | submit_job, lease, complete, cancel; request_review, approve; notify | At-least-once; idempotent consumers |
| I-22 | MOD-17 → MOD-03/05/07 | propose_* (proposal records only) | Restricted identity |

**Port definition example (Python protocol, I-12).**

```python
class AnalysisService(Protocol):
    def request_analysis(self, cmd: RequestAnalysis, actor: Actor) -> RunRef: ...
    def preview_impact(self, revision: DesignRevisionId, changes: Sequence[ChangeSpec]) -> ImpactReport: ...
    def replay(self, revision: DesignRevisionId, actor: Actor) -> ReplayReport: ...

@dataclass(frozen=True)
class RequestAnalysis:
    revision: DesignRevisionId
    outputs: tuple[OutputSpec, ...]          # (definition key, path pattern) or constraint id
    envelope: EnvelopeRef
    generators: tuple[GeneratorSpec, ...]
    fidelity_max: Fidelity
    idempotency_key: str
```

Every port defines input and output schemas, error semantics (stable codes), timeout and cancellation behaviour, and the observability fields (correlation, causation, actor) (v2.3 §14.5).

## N.5 Event contracts

Envelope (all events):

```json
{ "event_id": "uuid", "event_type": "ParameterValuesChanged", "schema_version": 1,
  "aggregate_kind": "DESIGN_REVISION", "aggregate_id": "uuid",
  "occurred_at": "2026-11-29T10:15:02Z", "correlation_id": "uuid", "causation_id": "uuid|null",
  "actor": {"id": "uuid", "kind": "USER|SERVICE"}, "payload": { } }
```

| Event | Producer | Consumers | Payload (essentials) |
|---|---|---|---|
| EV-ParameterValuesChanged.v1 | MOD-05 PC | MOD-06 impact, MOD-18 | revision, changed (path, definition, context), stale summary |
| EV-StructureChanged.v1 | MOD-05 DS | MOD-06, MOD-09 | revision, added/removed paths |
| EV-ComponentAssignmentChanged.v1 | MOD-05 DS | MOD-06, MOD-08, MOD-09, MOD-10 | revision, path, old/new component revision |
| EV-AnalysisCompleted.v1 / Failed.v1 | MOD-06 | MOD-14, MOD-18 | run, status, output hash, findings count |
| EV-ImpactComputed.v1 | MOD-06 | MOD-08…13, MOD-18 | revision, affected entities by domain, report ref |
| EV-BomRevised.v1 | MOD-08 | MOD-09, MOD-11 | bom, diff ref |
| EV-ElectricalDesignSynchronised.v1 | MOD-09 | MOD-08, MOD-10, MOD-11 | ED, change summary, lossy fields |
| EV-McuAllocationChanged.v1 | MOD-10 | MOD-09 | allocation diff |
| EV-FirmwareBuildCompleted.v1 | MOD-10 | MOD-13 | build run, binary hash, reproducible flag |
| EV-SimulationCompleted.v1 | MOD-12 | MOD-13, MOD-14 | run, status, evidence ref |
| EV-TestResultRecorded.v1 | MOD-13 | MOD-14, MOD-18 | execution, result, requirement links |
| EV-EvidenceStale.v1 | MOD-14 | MOD-13, MOD-18 | evidence ids, cause |
| EV-RevisionFrozen.v1 | MOD-14 | all | revision, freeze class, content hash, lockfile hash |
| EV-ReleaseRecorded.v1 | MOD-14 | MOD-08, MOD-11, MOD-18 | revision, scope, status |

**Delivery semantics.** Events go to the transactional outbox in the same transaction as the change. The relay publishes them at least once in occurred_at order per aggregate. Consumers deduplicate through `platform.inbox (consumer, event_id)` and must be idempotent. Ordering is guaranteed per aggregate only, and consumers must tolerate gaps by re-reading the aggregate. Exactly-once is never claimed (C-12).

![D23 — API and event interaction: command transaction with audit and outbox, then asynchronous at-least-once delivery with inbox deduplication.](../img/D23_api_event.png){width=17.0cm}

## N.6 Job lifecycle, idempotency and retry

```text
QUEUED → VALIDATING → READY → RUNNING → COMPLETED
                │          │        ├→ FAILED
                │          │        ├→ CANCELLED
                │          │        └→ RETRY_WAIT → READY
                │          └→ BLOCKED (tool/licence/readiness)
                └→ REJECTED (validation)
```

(v2.3 §13.5.1, retained.)

* **Leases.** A worker claims with a lease (default 60 s), renewed by heartbeat. When the lease expires the job returns to READY, and the attempt counter increments.
* **Retry policy.** Only transient failures are retried: worker loss, storage or network errors, and tool unavailability where the policy permits. Retries use exponential backoff with jitter (base 2 s, factor 2, cap 5 min, max 5 attempts). Deterministic failures are never retried: invalid input, unit mismatch, constraint violation, model not applicable, non-convergence without changed inputs. A job over the attempt budget becomes FAILED (dead-letter) and raises an operator alert.
* **Idempotency.** Job submission is unique on (scope, idempotency_key). Result publication is unique on (job, attempt), and the first successful attempt wins.
* **Cancellation.** Cooperative: workers check cancellation between DAG nodes and between solver iterations. External tools are terminated by the agent where the adapter supports it.

## N.7 Error model

There is one stable code catalogue across REST, ports and events. It merges the v2.3 §5.11, §9.14, §12.11 and §13.4 codes with the AIB and S1 codes. Each code has an HTTP mapping, a retryable flag, a severity and a user message template.

| Code | HTTP | Retryable | Meaning |
|---|---|---|---|
| REQ_SCHEMA_INVALID | 422 | no | Payload fails schema |
| UNIT_DIMENSION_MISMATCH | 422 | no | Incompatible unit |
| PARAM_RANGE_VIOLATION | 422 | no | Outside declared validity |
| PARAM_UNKNOWN_REQUIRED | 409 | no | Required input UNKNOWN |
| REVISION_CONFLICT | 409 | after reload | Stale token |
| REVISION_FROZEN / REVISION_NOT_EDITABLE | 409 | no | Lifecycle forbids write |
| ILLEGAL_TRANSITION | 409 | no | State machine |
| FREEZE_POLICY_UNMET | 409 | no | Lists failed preconditions |
| DUPLICATE_QUANTITY_BINDING | 409 | no | Same quantity at overlapping location |
| METHOD_BINDING_UNRESOLVED | 409 | no | Engineer selection needed |
| MODEL_NOT_APPLICABLE | 422 | no | Applicability F or validity violated |
| SOLVER_NOT_CONVERGED | (run status) | no | Per-context in the run |
| DEPENDENCY_CYCLE | 409 | no | Unmarked cycle |
| BLOCKED_TOOL_UNAVAILABLE | (job status) | policy | Tool or licence unavailable |
| ADAPTER_CAPABILITY_MISSING | 422 | no | Operation unsupported |
| ARTIFACT_HASH_MISMATCH | 409 | no | Quarantine and security alert |
| TEST_READINESS_BLOCKED | 409 | no | Gate not met |
| APPROVAL_POLICY_VIOLATION | 403 | no | Authority or separation of duties |
| FORBIDDEN | 403 | no | Authorisation |
| IDEMPOTENCY_KEY_REUSED | 422 | no | Same key, different body |
| INTERNAL_ERROR | 500 | yes (transient) | Never exposes stack traces |

## N.8 Versioning

Each contract kind is versioned separately:

* REST: path major version plus additive minors;
* events: `schema_version` per type, with consumers supporting N and N−1;
* ports: a module contract version per release;
* method packages: SemVer with behavioural change classes (D.9);
* adapters: SemVer with declared tool-version ranges.

A deprecation announces a window of at least one minor release with migration tooling (v2.3 §12.18).

## N.9 Tool adapters

**Adapter SDK contract (Python, executed by agents).**

```python
class ToolAdapter(Protocol):
    manifest: CapabilityManifest                      # operations, tool version range, lossy fields
    def discover(self) -> ToolInstallation: ...       # version, path, licence model (no secret values)
    def validate_inputs(self, job: SignedJob) -> list[Finding]: ...
    def prepare(self, job: SignedJob, workdir: Path) -> PreparedRun: ...   # native input files
    def execute(self, run: PreparedRun, cancel: CancelToken) -> ExecResult: ...
    def collect(self, run: PreparedRun) -> list[ArtifactFile]: ...         # outputs + logs, hashed
    def normalise(self, files: list[ArtifactFile], probe_map: ProbeMap) -> NormalisedResult: ...
```

**Rules.**

* The licence state is observed at execution and reported. It is never assumed in advance (REV §9.2).
* Adapters never own canonical recorwp4a.
* An unsupported operation fails explicitly with ADAPTER_CAPABILITY_MISSING.
* GUI automation is not used (REV §13.4).

**Signed job envelope.**

```json
{ "job_id": "uuid", "agent_id": "uuid", "operation": "plecs.run_transient",
  "adapter": "plecs@1.2.0", "tool_version_range": ">=4.8,<5.1",
  "inputs": [ {"name": "model", "sha256": "…", "uri": "presigned…"} ],
  "parameters_hash": "sha256:…", "not_before": "…", "expires_at": "…",
  "scope": {"project": "uuid", "revision": "uuid"},
  "signature": {"alg": "Ed25519", "key_id": "gw-2026-11", "value": "…"} }
```

## N.10 File exchange and governed manual import

**Input package (generated by PEEP):**

* `manifest.json`: job, design revision, template or project, expected outputs, checklist;
* parameter files;
* native model or project files.

**Output package (uploaded by the engineer):**

* `manifest.json` referencing the input package ID;
* output files;
* tool name and version as declared by the engineer;
* the engineer's attestation.

**Validation:** hashes, expected files present, parsed metrics schema, tool version within range, and input-package ID match. Accepted packages become evidence with status IMPORTED_MANUAL (REV §9.3).
