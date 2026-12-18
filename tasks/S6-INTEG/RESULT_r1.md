# S6-INTEG — result report r1 (claims, not approval)

Branch `task/S6-INTEG` from `dev/S6` (base `3278c2f`); PR target `dev/S6`. Builder: `builder` (Opus). Status of every
new decision: PROPOSED (`DECISIONS.md` N-01 … N-15; ADR-096). Owner answers applied: A-66 … A-70, A-74, OD-006.

## 1. What was built

| Part | Files |
|---|---|
| Migration 0032 (`down_revision` 0031): role `peep_integ` (NOLOGIN, granted to `peep_app` with INHERIT FALSE), schema `integ` with `upload`, `quarantine_blob`, `tool`, `adapter_version`, `capability`, `tool_execution`, `tool_execution_event`, `manual_import_package`; forced RLS on all; insert-only triggers; N.6 event trigger | `migrations/sql/0032_s6integ_gateway.sql`, `migrations/versions/0032_s6integ_gateway.py` |
| Q.5 pipeline (steps 1–6), idempotent uploads, quarantine | `src/peep/integration/pipeline.py` |
| Type by content, archive checks, sandbox worker | `src/peep/integration/sandbox.py` |
| Built-in parsers (stdlib, run in the worker) and operations | `src/peep/integration/parsers.py`, `operations.py` |
| MM-16.06 adapter SDK, import-operation registry, scanner hook | `src/peep/integration/sdk.py` |
| MM-16.01 tool registry (licence status, OD-006) | `src/peep/integration/registry.py` |
| MM-16.02 capability matcher | `src/peep/integration/matcher.py` |
| MM-16.05 manual-import validator (N.10) | `src/peep/integration/manual_import.py` |
| Tool executions = MM-15.01 job record (NEW), local runner (A-70) | `src/peep/integration/jobs.py` |
| Port for importing modules | `src/peep/integration/ports.py` |
| Routes + models | `src/peep/api/routes/integration.py`, `src/peep/api/models_integration.py` |
| Read-only page "Tools and uploads" (A-68) | `ui/src/pages/Integration.tsx`, `ui/src/integration.test.tsx` |
| Tests | `tests/db/test_s6integ_api.py` (37), `tests/db/s6integ_parsers.py` (hostile FIXTURE parsers) |
| Records | `TASK_BRIEF.md`, `DECISIONS.md`, this file; `docs/adr/ADR-096-INTEGRATION-GATEWAY-Q5.md`; register ADR-096, OI-226 … OI-229, RC-209, RC-210 |

## 2. Entry points for the other streams (stable; tell streams C and D)

* **Upload a file:** `POST /api/v1/uploads`, `multipart/form-data` fields `operation` and `file`, header
  `Idempotency-Key`. 201 `UploadOut` (`id`, `sha256`, `detected_type`, `status` ACCEPTED, `artifact_id`, `parsed`
  summary, `scan_status`, `sandbox`); a refusal is the catalogued error with `details.upload_id` (record kept, REJECTED).
  Same key + same file → same answer (200 on replay). `GET /api/v1/uploads/{id}`, `GET /api/v1/uploads`.
* **S6-SCH (ERC ingestion):** operation **`kicad.erc_report`** (JSON; schema requires `kicad_version` (non-empty
  string) and `sheets[].violations[]` with `severity` and `type`; summary gives `kicad_version`, `source`, `sheets`,
  violation counts by severity). Then, in S6-SCH's own transaction:
  `with as_module(c, "peep_integ"): f = peep.integration.ports.accepted_upload(c, tenant, upload_id, "kicad.erc_report")`
  → `f.content` (bytes, re-hashed by WP2), `f.sha256`, `f.artifact_id`, `f.parsed`. Refuses rejected / other-operation
  uploads (409 UPLOAD_NOT_ACCEPTED) and other tenants (404). The schema is PROPOSED; S6-SCH may tighten it by
  registering its own operation.
* **New file kinds (S6-KICAD, S7-BUILD, S8-SIM, S8-VV, S8-PCB):** in a module file of your own,
  `peep.integration.sdk.register_operation(ImportOperation(name="area.kind", allowed_types=frozenset({...}),
  parser="your.module:func", schema={...}, limits=Limits(...), validator=None))`. Parser:
  `func(data: bytes, files: dict[str, bytes] | None) -> {"summary": {...}, "result": ...}`, standard library only,
  `raise ParseRefused("UPLOAD_PARSE_FAILED", "...")` to refuse; it runs in the sandbox worker. Type names:
  JSON, ZIP, KICAD_SCH, KICAD_PCB, KICAD_SYM, XML, TEXT, PDF, PNG, GZIP, BINARY … (`sandbox.detect_type`). The module
  must be imported at app start (e.g. from its routes module) so the operation is registered.
* **Tool adapters (S6-KICAD, S8-SIM):** subclass `peep.integration.sdk.ToolAdapter` with a `CapabilityManifest`
  (operation → lossy fields, tool version range, licence model), implement `discover()` → `ToolInstallation(version,
  licence_status)` and `execute(job, workdir)` → `ExecResult(files=(OutputFile(name, bytes, import_operation),),
  licence_status=…)`; optional `import_package` / `export`; `register_adapter(...)`. `POST /api/v1/tools:discover`
  records it. Run a job with `ToolExecutionServiceImpl.submit(ctx, Requirement(operation, tool, tool_version_range,
  adapter_version_range), inputs=[{"name", "upload_id"}], parameters, idempotency_key)` then `.run(ctx, id)`; outputs
  pass Q.5. `GET /api/v1/tool-executions/{id}`.
* **Manual import (S8-SIM, S8-VV):** `ManualImportServiceImpl.create_input_package(ctx, operation, tool_key,
  tool_version_range, expected_files)`; the engineer uploads the output ZIP with operation `manual_import.package`.

## 3. Requirement checklist (LS-09: every Q.5 step and MM item → file + test, or the written deferral)

| Source | Rule | File | Test (`tests/db/test_s6integ_api.py`) |
|---|---|---|---|
| Q.5 step 1 | SHA-256 on receipt | `pipeline.py` `upload` | `test_artefact_hash_is_bytes_only` |
| Q.5 step 1 | write-only quarantine | migration (`GRANT INSERT` only), `pipeline._record` | `test_rejected_bytes_stay_in_write_only_quarantine` |
| Q.5 step 2 | type by content, per-operation allow-list | `sandbox.detect_type`, `pipeline._decide` | `test_renamed_file_type_is_refused`, `test_parse_and_schema_refusals_are_coded` |
| Q.5 step 3 | malware scan; no engine = recorded, not a pass | `sdk.Scanner`, `pipeline._decide`, DB CHECK | `test_no_scanner_is_recorded_not_passed` |
| Q.5 step 4 | expanded size, entries, depth; traversal and symlinks rejected | `sandbox.check_zip` | `test_archive_with_traversal_entry_is_quarantined`, `test_archive_over_expanded_limit_is_refused` |
| Q.5 step 5 | worker: no network, CPU/memory/time limits | `sandbox.run_sandboxed`, `worker_main` | `test_sandbox_worker_has_no_network`, `test_sandbox_worker_is_killed_at_its_time_limit`, `test_sandbox_worker_cannot_write_files_or_flood_its_output` |
| Q.5 step 5 | read-only root FS, seccomp | — | **Deferred**: OI-226 (N-05); recorded `false` on every upload |
| Q.5 step 5 | XML external entities off; spreadsheet macros/formulas | — | No XML or spreadsheet parser on any allow-list (N-07); rule applies when one is added (OI-226) |
| Q.5 step 6 | schema validation, promotion ACCEPTED | `pipeline._decide`, `_record` (WP2 `store_artifact`) | `test_parse_and_schema_refusals_are_coded`, `test_artefact_hash_is_bytes_only` |
| Q.5 | rejected stays quarantined, reason code shown | `pipeline`, `GET /uploads/{id}` | KB-1 test, `test_rejected_upload_replays_its_refusal` |
| Q.5 | purge after retention | — | **Deferred**: OI-228 |
| MM-16.01 | tool registry, adapter versions, capabilities, licence status (OD-006) | `registry.py` | `test_tool_registry_records_licence_status_and_capabilities` |
| MM-16.02 | capability matcher: range vs installed → ADAPTER_CAPABILITY_MISSING | `matcher.py` | `test_capability_matcher_refuses_out_of_range_adapter`, `test_version_ranges_at_the_edges` |
| MM-16.03, 16.04 | agent gateway, job signer | — | **Not built**: owner answer A-70 (OI-227) |
| MM-16.05 | manual import: expected files, tool version, package id, hashes | `manual_import.py` | `test_manual_import_missing_expected_file_is_rejected`, `test_manual_import_package_of_another_tenant_is_unknown` |
| N.10 | accepted package becomes evidence IMPORTED_MANUAL; metrics schema | — | **Deferred** to the consuming module: OI-229 (N-13) |
| MM-16.06 | adapter SDK: capabilities(), import_package(), export(), lossy-field manifest | `sdk.py` | used by `FixtureAdapter` in the registry/matcher/execution tests |
| MM-15.01 (NEW) / N.6 | job record, states, idempotent submission | `jobs.py`, event trigger | `test_tool_execution_runs_locally_and_outputs_pass_q5`, `test_tool_execution_failures_are_recorded`, `test_execution_events_follow_n6_in_the_database`, `test_two_callers_submit_and_run_one_execution` |
| N.9 | licence observed at execution and reported | `jobs.run`, `registry.observe_licence` | `test_tool_execution_runs_locally_and_outputs_pass_q5` (event licence) |
| Brief routes | `POST /uploads` (Idempotency-Key), `GET /uploads/{id}`, `GET /tools` | `routes/integration.py` | all KB tests; ROUTE_MAP |

### Done-when

1. Seven shared tests pass; each KB has a planted defect KILLED — **met** (§5.3).
2. Sandbox: a socket-opening parser fails; time-limit kill — **met** (`test_sandbox_worker_has_no_network`,
   `test_sandbox_worker_is_killed_at_its_time_limit`).
3. Out-of-range adapter → ADAPTER_CAPABILITY_MISSING — **met**.
4. Manual import with a missing expected file → rejected with MANUAL_IMPORT_FILE_MISSING — **met**.
5. New codes in `error_codes.json` (19); OpenAPI regenerated (`--check`: up to date); migration head test updated
   (0032); ruff clean — **met**.
6. This checklist — **met** (deferrals written: OI-226 … OI-229).

## 4. Departures and notes (LS-05)

N-01 (N.6 state names instead of the brief's; RC-209), N-03 (quarantine is a write-only table; RC-210), N-04 (promotion
= upload status, `wp2.artifact` untouched), N-08 (new runtime dependency `python-multipart`), N-09 (three extra routes).
Shared tests were written together with the first service code, not strictly before it: on the base tree they fail at
collection (`ModuleNotFoundError: No module named 'peep.integration.jobs'`); that each can fail is shown by the planted
defects (§5.3).

## 5. Pre-hand-over checks

### 5.1 Author self-check (tasks/README.md items 1–5)

1. Each requirement checked against its source text: Q.5 steps 1–6 (quoted in the migration and module docstrings),
   N.6 graph, N.9 rules ("unsupported operation fails explicitly with ADAPTER_CAPABILITY_MISSING", "licence state is
   observed at execution and reported"), N.10 validation list. Requirements not met are deferrals the owner already
   decided (A-70) or written OIs (226, 228, 229) — no silent gaps.
2. Claims in this report re-checked against code and test runs on head (§5.4).
3. Tests go through `POST/GET /api/v1/...` with the real database as `peep_app`, or through the services with module
   roles; hostile parsers run in the real worker.
4. Owner answers word for word: A-70 (no agents, no signing — nothing built), OD-006 (registry records the status, no
   audit), A-68 (one read-only page), A-69 (FIXTURE only), A-74 (name kept; alias row left to the lead, §7).
5. Sweeps: every new table has forced RLS (8 of 8, one DO block); every write path has a two-caller test (upload KB-5,
   submit and run); every refusal code is catalogued (`tests/contracts/test_code_sweep.py`, `test_api_contract.py`
   passed); no SQL in `src/peep/api` (sweep test passed after moving one description text).

### 5.2 Probes (real output, through `POST /api/v1/uploads` etc.)

```
P1 empty file: 422 code=UPLOAD_EMPTY detail=the file is empty
P1 whitespace-only file: 415 code=UPLOAD_TYPE_REFUSED detail=the content is TEXT; kicad.erc_report accepts JSON (decided by content, not by the file name)
P1 JSON null: 415 code=UPLOAD_TYPE_REFUSED (a bare JSON scalar is TEXT, N-07)
P1 ERC kicad_version empty: 422 code=UPLOAD_SCHEMA_INVALID detail=kicad_version: '' should be non-empty
P2 deep JSON nesting 100000: 422 code=UPLOAD_PARSE_FAILED detail=nesting too deep
P2 Infinity: 422 code=UPLOAD_PARSE_FAILED detail=Infinity is not a JSON number
P2 ERC just over 16 MiB: 413 code=UPLOAD_TOO_LARGE detail=16777258 bytes; kicad.erc_report accepts at most 16777216
P2 zip drive-letter member: 422 code=UPLOAD_ARCHIVE_UNSAFE detail=absolute member path 'C:/win.txt'
P2 zip duplicate member: 422 code=UPLOAD_ARCHIVE_UNSAFE detail=duplicate member name 'a.txt'
P2 truncated zip: 422 code=UPLOAD_PARSE_FAILED detail=not a readable ZIP archive (BadZipFile)
P2 executable named .json: 415 code=UPLOAD_TYPE_REFUSED detail=the content is EXECUTABLE; ...
P6 accepted: 201 status=ACCEPTED ; same key replay: 200 status=ACCEPTED
P6 same key other tenant (own key space): 201 ; other tenant GET: 404 RESOURCE_NOT_FOUND
P6 cross-origin POST: 403 FORBIDDEN ; key 201 chars: 422 REQ_SCHEMA_INVALID ; GET bad id: 422 REQ_SCHEMA_INVALID
P6 tool execution unknown: 404 RESOURCE_NOT_FOUND ; tools:discover with no adapters on this PC: 200 (empty list)
P5 0031 database with tenant, user and 61 FIXTURE packages, upgraded to 0032: packages 61 → 61, head 0032,
   upload after upgrade 201 ACCEPTED, GET /packages 200
```

P2 "at the limit" (100 of 100 bytes accepted, 101 refused; 1 MiB expanded accepted, over refused) and "far over"
(Content-Length 128 MiB refused before reading, nothing recorded) are in `test_p2_size_limits_at_just_over_and_far_over`
and the KB-3 test. P3, P4, P7, P8 do not apply (no revision content, no freeze, no formula; the seam to WP2's artefact
port is covered by KB-6 and the port test).

### 5.3 Planted-bug check (each alone in `git archive HEAD`, named tests run)

| # | Defect (single line) | File | Result | First failing test |
|---|---|---|---|---|
| KB-1 | `..` member check off | sandbox.py | KILLED | `test_archive_with_traversal_entry_is_quarantined[../../evil.txt]` |
| KB-1b | symlink check off | sandbox.py | KILLED | `…quarantined[SYMLINK]` |
| KB-2 | allow-list check off | pipeline.py | KILLED | `test_renamed_file_type_is_refused` |
| KB-3 | declared expanded-size check off | sandbox.py | KILLED | `test_archive_over_expanded_limit_is_refused` (lying-size archive) |
| KB-3b | streaming expanded-size counter off | sandbox.py | SURVIVED | — cannot be caught: `zipfile` never returns more than a member's declared size, which the declared check already bounds; kept as defence in depth |
| KB-4 | `integ.upload` left out of the RLS loop | 0032 SQL | KILLED | `test_second_tenant_cannot_read_upload_or_execution` |
| KB-5 | request-hash comparison off | pipeline.py | KILLED | `test_same_idempotency_key_twice_gives_one_artefact` |
| KB-5b | unique (tenant, Idempotency-Key) removed | 0032 SQL | KILLED | same (500 on ON CONFLICT) |
| KB-6 | hash over bytes + name | pipeline.py | KILLED | `test_artefact_hash_is_bytes_only` |
| KB-7 | no scanner recorded as CLEAN | pipeline.py | KILLED | `test_no_scanner_is_recorded_not_passed` (database CHECK refuses) |
| X-01 | socket guard off | sandbox.py | KILLED | `test_sandbox_worker_has_no_network` |
| X-02 | no wall-clock timeout | sandbox.py | KILLED | `test_sandbox_worker_is_killed_at_its_time_limit` |
| X-03 | adapter's own tool range ignored | matcher.py | KILLED | `test_capability_matcher_refuses_out_of_range_adapter` |
| X-04 | missing expected files ignored | manual_import.py | KILLED | `test_manual_import_missing_expected_file_is_rejected` |
| X-05 | event sequence check off | 0032 SQL | KILLED (after a new gap case was added; first SURVIVED) | `test_execution_events_follow_n6_in_the_database` |
| X-06 | SELECT granted on quarantine | 0032 SQL | KILLED | `test_rejected_bytes_stay_in_write_only_quarantine` |
| X-07 | empty-file check off | pipeline.py | KILLED | `test_p1_missing_or_empty_file_and_unknown_operation` |
| X-08 | size limit `>` → `>=` | pipeline.py | KILLED | `test_p2_size_limits_at_just_over_and_far_over` |
| X-09 | file-write guard off | sandbox.py | KILLED | `test_sandbox_worker_cannot_write_files_or_flood_its_output` |
| X-10 | READY → COMPLETED allowed | 0032 SQL | KILLED (after a READY case was added; first SURVIVED) | `test_execution_events_follow_n6_in_the_database` |
| X-11 | unavailable tool not blocked | matcher.py | KILLED (after a registered-but-not-installed case was added; first SURVIVED) | `test_tool_registry_records_licence_status_and_capabilities` |
| X-12 | UNKNOWN licence stamped as observed | registry.py | KILLED (after an assertion was added; first SURVIVED) | same |
| X-13 | run lock removed | jobs.py | KILLED | `test_two_callers_submit_and_run_one_execution` |

Harness: `/home/claude/s6integ-tools/plant.py` (outside the repository).

### 5.4 Test runs on the final commit

* `ruff check src tests migrations tools`: All checks passed. `python -m peep.api.openapi --check`: up to date.
* `pytest -q tests/db/test_s6integ_api.py`: **37 passed** in 17.5 s.
* `pytest -q tests/contracts tests/golden tests/api`: **1440 passed, 1 skipped, 1 failed** —
  `tests/contracts/test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` fails on
  the `dev/S6` base too (plan.json, lead's file; not touched here).
* `pytest -q -m "not serial" tests/db/test_hardening.py tests/db/test_baseline.py` (role and session changes): 132 passed.
* UI: `tsc --noEmit`, `eslint .` clean; `vitest run`: 219 passed (9 files).
* Register build: `python3 registers/build_registers.py` (adr 95, issues 131); `test_registers_in_sync.py`,
  `test_legacy_map.py` passed. Migration chain: one head 0032 (`test_migration_heads.py`).
* **Full suite not run locally** (shared 2-CPU machine, rules file); it runs in CI on the PR (ADR-091).

### 5.5 LESSONS.md items checked

LS-01 (planted table), LS-03 (hash over bytes; request hash over operation, name, bytes), LS-04 (forced RLS on 8
tables; second-tenant tests for uploads, executions, tools, manual packages; composite tenant FKs), LS-05 (§4), LS-06
(all new decisions PROPOSED; only owner answers APPROVED), LS-07 (docstrings, ADR, DECISIONS, register agree), LS-08
(ruff hook; `python-multipart` declared in `pyproject.toml`), LS-09 (§3), LS-10 (scanner and licence never defaulted;
UNKNOWN licence has no observed time), LS-11 (counts above from runs), LS-12 (every refusal catalogued; uncatalogued
parser codes become UPLOAD_PARSE_FAILED), LS-13 (two-caller tests), LS-16 (P5), LS-19 (file name never a path; archive
members never extracted), LS-20 (limits per operation, 64 MiB body cap, output cap), LS-22 (own file 17.5 s).
Known limit (LS-20): `GET /uploads` pages over the tenant's full list in memory, as the other list routes do.

## 6. Shared-file edits (merge-conflict forecast)

`contracts/errors/error_codes.json` (19 codes appended), `contracts/openapi/peep-api.v1.json` (regenerate after merge),
`src/peep/api/app.py` (import `integration`, one router entry), `src/peep/db/session.py` (`peep_integ` added to
`MODULE_ROLES`), `tests/api/test_api_contract.py` ROUTE_MAP (6 rows), `tests/contracts/test_migration_heads.py`
(head 0032), `pyproject.toml` (+`python-multipart`), `ui/src/api.ts` (types appended), `ui/src/App.tsx` (nav link and
route), `ui/src/route.ts`, `ui/src/route.test.ts`, `docs/architecture/registers/register_data.py` + generated CSV/XLSX/
`T_governance.md`/`Y_appendix_A.md`. Not touched: `tests/db/api_support.py` PACKAGES, the knowledge package-type list.

## 7. Open items for the lead

* **A-74 legacy map row:** LEGACY_MAP rows need a `WP-NN-NNN-TOPIC` target id (`tests/contracts/test_legacy_map.py`);
  the plan names have none. Not added here — the lead picks the numbering for all 18 plan tasks in one place.
* No open owner question blocks this task.
