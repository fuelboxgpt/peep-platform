# S6-INTEG — Integration gateway (MOD-16) and the Q.5 file pipeline

| Field | Value |
|---|---|
| Stage / stream | S6 / A (built first: KiCad, CI builds, simulation, measurements and PCB reports all import through it) |
| Branch | `task/S6-INTEG` from `dev/S6`; PR into `dev/S6` |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 1.2 d |
| Reserved | ADR-096–097 · OI-226–230 · RC-209–211 · migrations 0032–0033 |
| Brief status | DRAFT — builder starts after card G-1…G-3 and A-2 are answered |

## Goal
One safe path for every external file and tool run: quarantine, type check, limits, sandboxed parse, schema validation,
then an artefact; and a tool registry that says which adapter (tool, version range, capability) may run a job.

## Scope in (sources)
- Q.5 steps 1–6: SHA-256 on receipt; type by content (magic bytes + parser probe) against a per-operation allow-list;
  archive limits (expanded size, entries, depth), path-traversal and symlink entries rejected; parse in a worker
  process with no network, CPU/memory/time limits; schema validation; promote to `wp2.artifact` ACCEPTED; rejected
  files stay quarantined with a reason code. Malware scan: hook only, engine TBD (R.3) — report `SCAN_NOT_CONFIGURED`
  as a recorded status, never as a pass.
- MM-16.01 tool registry (`integ.tool`, `integ.adapter_version`, `integ.capability`, licence status per OD-006);
  MM-16.02 capability matcher (template version range vs installed adapter → `ADAPTER_CAPABILITY_MISSING`);
  MM-16.05 manual-import validator (expected-file manifest; missing file → rejected, T-SCH-12 / T-SIM-04 pattern);
  MM-16.06 adapter SDK (Python base class: `capabilities()`, `import_package()`, `export()`, lossy-field manifest);
  `integ.tool_execution` (RECORD) with job state QUEUED/RUNNING/SUCCEEDED/FAILED/BLOCKED_TOOL_UNAVAILABLE.
- Routes: `POST /api/v1/uploads` (multipart, Idempotency-Key), `GET /api/v1/uploads/{id}`, `GET /api/v1/tools`.

## Scope out
MM-16.03 agent gateway and MM-16.04 job signer (mTLS, remote agents) — local single-user install (V.4), deferred to the
multi-user deployment; no KiCad code (S6-KICAD); no malware engine.

## Files
`src/peep/integration/{pipeline,registry,matcher,manual_import,sdk,jobs}.py`, `src/peep/api/routes/integration.py`,
migrations 0032–0033 (`integ.*`), `tests/db/test_s6integ_*.py`, `tests/contracts/test_s6integ_*.py`.

## Known bug types — one shared test each (write first)
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 path traversal / symlink in an archive | LS-19 | `tests/db/test_s6integ_api.py::test_archive_with_traversal_entry_is_quarantined` | `POST /uploads` | 4xx with the catalogued code; nothing written outside the quarantine dir; artefact not ACCEPTED |
| KB-2 type by extension, not content | LS-12 | `...::test_renamed_file_type_is_refused` | `POST /uploads` | a ZIP named `.kicad_sch` is refused with the type code |
| KB-3 zip bomb / unbounded size | LS-20 | `...::test_archive_over_expanded_limit_is_refused` | `POST /uploads` | refused before full expansion; time < limit |
| KB-4 second tenant reads an artefact or tool run | LS-04 | `...::test_second_tenant_cannot_read_upload_or_execution` | `GET /uploads/{id}` as tenant 2 | 404 |
| KB-5 double submit creates two artefacts | LS-13 | `...::test_same_idempotency_key_twice_gives_one_artefact` | two concurrent `POST /uploads` | one row, same id returned |
| KB-6 hash over unstable content | LS-03 | `...::test_artefact_hash_is_bytes_only` | upload same bytes under two names | same SHA-256 |
| KB-7 a missing scanner counts as a pass | LS-10 | `...::test_no_scanner_is_recorded_not_passed` | `GET /uploads/{id}` | scan status `SCAN_NOT_CONFIGURED`, visible in the response |

## Probes
P1 (no file / empty file), P2 (limits at, just over, far over), P6 (tenant, idempotency, duplicate names).

## Done when
1. All seven shared tests pass and each KB has a planted defect KILLED (LS-01).
2. Sandbox worker test proves no network (a parser that opens a socket fails) and a time limit kill.
3. Capability matcher refuses an out-of-range adapter with `ADAPTER_CAPABILITY_MISSING` (test).
4. Manual import with a missing expected file is rejected with the reason code (test).
5. New codes in `error_codes.json`; OpenAPI regenerated; migration head test updated; ruff clean.
6. RESULT lists every Q.5 step and MM-16 item → file + test, or the written deferral (LS-09).
