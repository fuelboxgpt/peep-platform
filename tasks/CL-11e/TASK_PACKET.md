# CL-11e — Revision lifecycle, freeze, lockfile and copy (WP2)

| Field | Value |
|---|---|
| Task | CL-11 part e (last S1 build task) |
| Branch | `task/CL-11e`, stacked on `task/CL-11d` at `5775c01` (approved process: stacked branches) |
| Author / pre-reviewer / reviewer / approver | Claude / independent Claude agent (6a, when the usage limit allows) / Codex / Owner |
| Baseline | Migrations 0001–0004; contracts CL-07 (`lockfile.schema.json`, I-1 `RevisionService`); GC-01, GC-06 (APPROVED); DR-017, DR-018 (APPROVED); N-01…N-74 |

## Objective

Carry a design revision through DRAFT → IN_REVIEW → FROZEN (WORKING), with return and reject; generate the lockfile header and `lockfile_hash`; evaluate and store the freeze preconditions; compute the revision `content_hash`; verify a lockfile by recomputation and re-instantiation; copy a frozen revision into a new draft (S1 §5 steps 9–14).

## Requirement checklist

| Req | Rule | Source |
|---|---|---|
| R-01 | `create_draft(variant)`: new DRAFT; one DRAFT per variant (REVISION_CONFLICT); audit event | S1 §7.2 I-1; R-14 |
| R-02 | `submit`, `return_to_draft(comments)`, `reject(reason)`: only the DR-017 transitions (ILLEGAL_TRANSITION otherwise); REJECTED is terminal; comments and reason are stored; audit event per transition | S1 §4.9, §6.3 TR-4; CP §3.5 |
| R-03 | Lockfile header (`lockfile_schema`, revision id, `generated_at`, `generator_version`, `lockfile_hash`) and sections A–D as `lockfile.schema.json`; A holds every package the content references with resolved dependencies; B one entry per stage; C per GC-01; D empty; E absent. `lockfile_hash` = SHA-256 of canonical JSON of all sections except the hash | S1 §4.6; Rev 1.1 §7.1–7.2; GC-01; T1-29 |
| R-04 | Revision `content_hash`: all CONTENT rows by path or key plus `lockfile_hash`, no UUIDs, no RECORD rows; unchanged by rejected writes to a frozen revision | S1 §4.6; T1-32 |
| R-05 | `request_freeze(WORKING)`: P1–P5 blocking, P6 reported; evaluation stored whether it passes or not; assessment UNKNOWN with basis; on pass the freeze fields are written once and an audit event is written; idempotency key; RELEASE needs an approver other than the author (GC-06) | S1 §4.9; GC-06; T1-31, T1-34 |
| R-06 | `create_draft(variant, parent)`: S1 §6.3 copy in one SERIALIZABLE transaction — id map, registry rows, subtype and registry-less rows remapped, knowledge references unchanged, RECORD rows and lockfile header not copied; verification (path sets, `instantiated_structure_hash`) or COPY_VERIFICATION_FAILED | S1 §6.3; T1-39 |
| R-07 | `get_lockfile` returns the stored lockfile | S1 §7.2 I-1 |
| R-08 | `verify_lockfile`: recompute `lockfile_hash`, package content hashes, topology structure hashes, and re-instantiate to recompute `instantiated_structure_hash`; nothing persists | Rev 1.1 §7.2; S1 §5 step 12; T1-35 |
| R-09 | TR-5: a write rejected on a frozen revision is audited in a separate transaction after the rollback | S1 §6.3 TR-5; P-02; T1-32 |

## Scope boundary

| In | Out (later task) |
|---|---|
| Migration 0005, `src/peep/revision/{lockfile,content,service}.py`, scratch unit of work for the replay | `record_milestone` and lock stages (S2) |
| WORKING freeze; RELEASE refused in S1 (P7–P9 undefined) | RELEASE preconditions P7–P9 (S3+) |
| TR-5 audit on every public write of the structure and parameter services (changed in r2 after CX-CL-11e-D-004) | Raw SQL writes outside the services (no caller to audit them; the API layer CL-07b uses the services) |

## Acceptance

Every requirement maps to an implementing file and to positive and negative tests that run in CI against PostgreSQL. `pytest -q` and ruff are clean. The result report lists every gap and every NEW item.
