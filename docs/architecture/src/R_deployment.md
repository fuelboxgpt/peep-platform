# Part R — Deployment, operations and technology selection

## R.1 Deployment topology

The node set is defined in C.4 (D04). Revision 3.0 adopts a **modular monolith** (`peep-app`) with separately scaled workers (DR-030, PROPOSED). The reasons are the following:

* Module boundaries are enforced in code (import-linter contracts plus schema-level RLS per module role, M.4). Microservices are therefore not needed to keep the domains separate.
* One database transaction per command (O.1) is simplest inside one process.
* The team and the load (tens to hundreds of engineers) do not justify the operational cost of distributed services (REV §13.5).

**Extraction criteria.** A module is split out only when one of these holds:

* it has a measured scaling need different from the rest (for example `peep-worker-calc`, already separate);
* it must be isolated for security (the ingest sandbox, already separate);
* it has an independent release cadence driven by an external integration.

**Environments.**

| Environment | Purpose | Data |
|---|---|---|
| dev | Per-developer, docker-compose | Synthetic fixtures |
| ci | Ephemeral per pipeline | Fixtures + golden vectors |
| test | Integration with real tool agents (KiCad, PLECS/LTspice if licensed) | Anonymised reference product |
| staging | Release candidate; migration rehearsal on a production snapshot | Production copy (access-restricted) |
| prod | Engineering use | Live |

Hosting is TBD (OD-R-1): on-premises Kubernetes, managed cloud Kubernetes, or a VM-based docker-compose deployment for the MVP. The design assumes only containers, PostgreSQL, an S3-compatible object store and an OIDC IdP.

## R.2 Technology selection with alternatives

| Concern | Selected (status) | Alternatives considered | Rationale | Revisit trigger |
|---|---|---|---|---|
| Language (core) | Python 3.12 (PROPOSED, DR-030) | Rust, Kotlin/JVM, C#/.NET | NumPy/SciPy ecosystem for methods; one language for kernels and services; engineering staff familiarity | Kernel performance below targets after profiling → kernels in Rust/C via bindings |
| Web framework | FastAPI + Pydantic v2 (PROPOSED, DR-030) | Django + DRF, Litestar | OpenAPI generation from types; async I/O; Pydantic for schema validation | — |
| Database | PostgreSQL ≥ 15 (PROPOSED, DR-031) | SQL Server, Neo4j (graph), MongoDB | Transactions, RLS, triggers, JSONB, recursive CTE for graph joins; one store (DA-1) | Impact preview p95 > NFR-005 after indexing and materialisation |
| Migrations | Alembic, forward-only, expand–contract (PROPOSED) | Flyway, Sqitch | Python-native; reviewable scripts | — |
| Object store | S3-compatible (MinIO on-prem, or cloud S3) (PROPOSED) | File share | Versioning, object lock (retention), presigned URLs | — |
| Units | Pint at boundaries (TBD, OD-02) | Own unit library, `unyt` | Mature; dimension checks; SI conversion at the boundary, floats in kernels | OD-02 decision |
| Numerics | NumPy, SciPy (PROPOSED) | JAX | Stability, reproducibility (fixed BLAS threads, pinned versions in lockfile E) | — |
| Event transport | Outbox table + relay; in-process dispatch for the MVP; message broker later (PROPOSED) | Kafka, RabbitMQ, NATS | At-least-once without a broker in the MVP; the broker added when external consumers appear | > 1 external consumer or > 100 events/s sustained |
| Job queue | PostgreSQL-backed queue with `SKIP LOCKED` leases (PROPOSED) | Celery + Redis, RQ, Temporal | No extra infrastructure; transactional with the domain | Throughput or scheduling needs beyond it |
| Frontend | TypeScript + React (PROPOSED) | Vue, Angular | Grid and graph component ecosystem (envelope grids, D3/Cytoscape) | — |
| Auth | OIDC with an external IdP (TBD, OD13-03) | Built-in auth | No password storage in PEEP | — |
| EDA first target | KiCad 8+ (PROPOSED) | Altium, OrCAD | Open file formats, scriptable, no licence barrier for CI | Customer EDA demand |
| Simulation first target | Manual import + one automated adapter (PLECS or LTspice) (TBD) | — | Licence availability decides | OD-SIM-1 |
| Observability | OpenTelemetry → Prometheus/Grafana + Loki (PROPOSED) | Commercial APM | Vendor-neutral | — |

**Licensing.** All selected core components are under permissive or weak-copyleft licences: PostgreSQL (PostgreSQL licence), Python libraries (BSD/MIT), and KiCad (GPL, used as an external tool only, so not linked). The MinIO AGPL licence must be reviewed if MinIO is deployed (OI-050, owner: legal). Vendor-tool licences (PLECS, MATLAB) are the user organisation's, and PEEP never circumvents them (NFR-011).

## R.3 CI/CD

![D26 — CI/CD pipeline: static checks, contract tests, migrations, golden vectors, package publication gates and deployment.](../img/D26_cicd.png){width=16.1cm}

**Pipeline stages (each blocking).**

1. **Lint and type checks:** ruff, mypy strict on domain packages, and import-linter module contracts (no illegal cross-module imports).
2. **Unit tests** with coverage thresholds per module (domain ≥ 90 % lines and ≥ 80 % branches, PROPOSED).
3. **Contract tests.** OpenAPI and JSON-Schema compatibility against the previous release: a breaking change fails unless the major version is bumped. Event schemas are checked for N−1 compatibility.
4. **Migration tests.** Apply all migrations on an empty database and on the previous release's snapshot. Run expand–contract checks. Verify the triggers (TR-1…TR-5) with negative tests.
5. **Golden vectors.** `run_worksheets.py`-style suites per method package. Any change in an output beyond tolerance fails, unless the package change class is MINOR/MAJOR with re-baselined vectors and review approval.
6. **Property and fuzz tests** for the evaluator, the unit parser and the importers.
7. **Security scans:** dependency audit, SBOM (CycloneDX), container scan, secret scan.
8. **Build and sign** images; the image digest is recorded.
9. **Deploy** to test, then staging (migration rehearsal), then prod with manual approval.

**Knowledge-package publication** is a separate pipeline. A package (method, topology, parameter, component catalogue) passes schema validation, golden vectors, the change-class check and reviewer approval. Then it is published immutably with its hash.

## R.4 Observability and operations

| Signal | Content | Alert examples |
|---|---|---|
| Metrics | Request latency p50/p95/p99 per route; job queue depth and age per class; run durations; SG iteration counts; outbox lag; DB connections | Outbox lag > 60 s; queue age > 15 min; p95 > NFR-004 for 10 min |
| Logs | Structured JSON with correlation and causation IDs; no secrets or parameter values from CONFIDENTIAL projects at INFO level | Error-rate spike; ARTIFACT_HASH_MISMATCH (always alert) |
| Traces | OpenTelemetry spans across API → use case → repository → outbox → consumer | — |
| Audit | Separate from logs (Q.4) | Chain verification failure |
| Engineering health | Fraction of contexts SOLVER_NOT_CONVERGED or OUT_OF_MODEL_RANGE per method version | A rise after a package release (possible regression) |

**Runbooks (required before production).** Covering:

* outbox relay stuck;
* dead-letter jobs;
* agent certificate expiry;
* database failover;
* restore from backup;
* audit chain break;
* object-store unavailability;
* package publication rollback (supersede, never delete).

## R.5 Performance targets and capacity

| Target | Value | Basis | Verification |
|---|---|---|---|
| CRUD/read p95 | ≤ 500 ms (NFR-004) | v2.3 §13.10 | Load test at 50 concurrent users |
| Impact preview | ≤ 3 s at 10k nodes / 50k edges (NFR-005) | REV §7.1 | Benchmark B-02 on a synthetic NPC + 3-stage design |
| Analysis plan build | ≤ 2 s for the reference product (all methods, 10 contexts) | PROPOSED | Benchmark B-03 |
| Analytical run (G-01…G-12, 10 contexts) | ≤ 30 s on one calc worker | PROPOSED | Benchmark B-04 |
| SG-ET per context | ≤ 200 ms for n = 720 waveform points | Measured order of magnitude in the worksheets | Benchmark B-05 |
| Database size, year 1 | Estimate: < 50 GB relational; < 2 TB objects | Assumption A-R-1 | Re-estimate after the pilot |

## R.6 Backup, recovery and retention

* PostgreSQL: continuous WAL archiving with point-in-time recovery, daily base backups, and a cross-site copy. RPO ≤ 24 h and RTO ≤ 8 h for the MVP (NFR-007), proven by a quarterly restore drill.
* Object store: versioning plus object lock for frozen/released artefacts (compliance mode for the retention period, OI-012).
* Restore consistency: the database and the object store are restored to a consistent point using artefact hashes recorded in the database. Orphan objects are reported, never deleted automatically.
* Retention (M.11): engineering records are kept for the product life plus the liability period, and are exportable in open formats (NFR-009).
