# ADR-096 — Integration gateway (MOD-16) and the Q.5 file pipeline on a single-user PC (S6-INTEG, migration 0032)

| Field | Value |
|---|---|
| Status | PROPOSED (builder S6-INTEG, 2026-12-18). Owner answers applied: A-66 … A-70, A-74, OD-006, A-81 … A-83 (APPROVED, 2026-12-18), A-90 (2026-12-19); N-01, N-08, N-09, N-19 APPROVED (A-81, A-83, A-90); other builder choices N-02 … N-20 PROPOSED |
| Owner | Owner |
| Source / where specified | Rev 3.0 Q.5, N.6, N.9, N.10, C (MOD-15, MOD-16), M (`integ`); `tasks/S6-INTEG/TASK_BRIEF.md`, `DECISIONS.md`, `RESULT_r1.md`, `RESULT_r2.md` |
| Closure gate | Merge of `task/S6-INTEG` into `dev/S6` |
| Register row | `ADR-096` in `register_data.ADR`; OI-226 … OI-229; RC-209 … RC-211 |

## 1. Context

Every later import (KiCad ERC and schematics, CI builds, simulation results, measurements, PCB reports) needs one safe
path for external files and one record of which tool and adapter ran a job. Owner answer A-70: tools run on this PC only.

## 2. Decision

1. **Schema `integ`, role `peep_integ`** (migration 0032): `upload` (RECORD), `quarantine_blob` (INSERT only for the
   application; forensics through `peep_integrity`), `tool`, `adapter_version`, `capability`, `tool_execution` +
   `tool_execution_event` (N.6 states, trigger-checked; the MM-15.01 job record for tools), `manual_import_package`.
   Forced RLS on every table.
2. **Q.5 pipeline** (`peep.integration.pipeline`): SHA-256 over bytes; type by content against the operation's
   allow-list; scanner hook (`SCAN_NOT_CONFIGURED` recorded, never a pass); archive checks, parsing and the
   JSON-Schema check (lazy, at most 20 errors) all in a sandbox worker process under its limits
   (`peep.integration.sandbox`; every step that touches the untrusted content, the error path included, N-16); the
   worker's reply to the API process is capped (summary ≤ 64 KiB; the parsed result only if the reply fits in 1 MiB);
   ACCEPTED → `wp2.artifact` through WP2's port, REJECTED → catalogued reason code (only catalogued REQUEST codes of the
   upload families, else UPLOAD_PARSE_FAILED, N-18), bytes quarantined. Idempotent on (tenant, Idempotency-Key); a
   request that loses the race on its key rolls back its whole record, artefact included.
3. **SDK** (`peep.integration.sdk`): `ImportOperation` / `register_operation`, `ToolAdapter` / `register_adapter`,
   `Scanner`; port `peep.integration.ports.accepted_upload` for the importing module.
4. **Registry, matcher, manual import**: licence status as observed (OD-006), version-range matching
   (ADAPTER_CAPABILITY_MISSING, BLOCKED_TOOL_UNAVAILABLE), N.10 output-package checks (MANUAL_IMPORT_HASH_MISMATCH for
   a manifest hash that does not match its file, N-17). Job states are N.6's (A-81); CANCELLED is allowed from QUEUED,
   VALIDATING and READY as well as RUNNING (A-82, a departure from the N.6 diagram, RC-211); BLOCKED is final, a new
   job is submitted once the tool is installed (N-19, A-90). Consumers read upload content only through
   `ports.parse_sandboxed` (never parsing `AcceptedFile.content` in the API process).
5. **Routes**: `POST /uploads`, `GET /uploads`, `GET /uploads/{id}`, `GET /tools`, `POST /tools:discover`,
   `GET /tool-executions/{id}`; read-only page "Tools and uploads" (A-68).

## 3. Not decided here / deferred

Agents and job signing (A-70, OI-227); seccomp and read-only root of the worker (OI-226); quarantine purge (OI-228);
manual-import evidence and metrics schema (consuming modules, OI-229).
