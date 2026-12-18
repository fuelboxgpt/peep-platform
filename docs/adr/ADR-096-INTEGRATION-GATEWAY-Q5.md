# ADR-096 — Integration gateway (MOD-16) and the Q.5 file pipeline on a single-user PC (S6-INTEG, migration 0032)

| Field | Value |
|---|---|
| Status | PROPOSED (builder S6-INTEG, 2026-12-18). Owner answers applied: A-66 … A-70, A-74, OD-006 (APPROVED, 2026-12-18); builder choices N-01 … N-15 PROPOSED |
| Owner | Owner |
| Source / where specified | Rev 3.0 Q.5, N.6, N.9, N.10, C (MOD-15, MOD-16), M (`integ`); `tasks/S6-INTEG/TASK_BRIEF.md`, `DECISIONS.md`, `RESULT_r1.md` |
| Closure gate | Merge of `task/S6-INTEG` into `dev/S6` |
| Register row | `ADR-096` in `register_data.ADR`; OI-226 … OI-229; RC-209, RC-210 |

## 1. Context

Every later import (KiCad ERC and schematics, CI builds, simulation results, measurements, PCB reports) needs one safe
path for external files and one record of which tool and adapter ran a job. Owner answer A-70: tools run on this PC only.

## 2. Decision

1. **Schema `integ`, role `peep_integ`** (migration 0032): `upload` (RECORD), `quarantine_blob` (INSERT only for the
   application; forensics through `peep_integrity`), `tool`, `adapter_version`, `capability`, `tool_execution` +
   `tool_execution_event` (N.6 states, trigger-checked; the MM-15.01 job record for tools), `manual_import_package`.
   Forced RLS on every table.
2. **Q.5 pipeline** (`peep.integration.pipeline`): SHA-256 over bytes; type by content against the operation's
   allow-list; scanner hook (`SCAN_NOT_CONFIGURED` recorded, never a pass); archive checks and parsing in a sandbox
   worker process (`peep.integration.sandbox`); JSON-Schema validation; ACCEPTED → `wp2.artifact` through WP2's port,
   REJECTED → catalogued reason code, bytes quarantined. Idempotent on (tenant, Idempotency-Key).
3. **SDK** (`peep.integration.sdk`): `ImportOperation` / `register_operation`, `ToolAdapter` / `register_adapter`,
   `Scanner`; port `peep.integration.ports.accepted_upload` for the importing module.
4. **Registry, matcher, manual import**: licence status as observed (OD-006), version-range matching
   (ADAPTER_CAPABILITY_MISSING, BLOCKED_TOOL_UNAVAILABLE), N.10 output-package checks.
5. **Routes**: `POST /uploads`, `GET /uploads`, `GET /uploads/{id}`, `GET /tools`, `POST /tools:discover`,
   `GET /tool-executions/{id}`; read-only page "Tools and uploads" (A-68).

## 3. Not decided here / deferred

Agents and job signing (A-70, OI-227); seccomp and read-only root of the worker (OI-226); quarantine purge (OI-228);
manual-import evidence and metrics schema (consuming modules, OI-229).
