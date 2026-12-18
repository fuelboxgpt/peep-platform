# S6-INTEG — result, fix round 1 (r2)

| Field | Value |
|---|---|
| Task | S6-INTEG — integration gateway (MOD-16), Q.5 file pipeline, tool registry, matcher, manual import, adapter SDK, job record |
| Branch | `task/S6-INTEG` (base `dev/S6` 3278c2f); review round 1 at `bb486ab` (REV-S6-INTEG-R1, REWORK_REQUIRED) |
| Fix commits | `07c5116` (code + tests), `1afee84` (label-cap test), `d3c7172` (hostile test split), then this records commit |
| Author | Builder (Claude agent), fix round 1, 2026-12-18 |
| Owner answers applied | A-81 (N-01 job-state names), A-82 (cancel before running; FND/PR-007), A-83 (N-08, N-09), A-74/A-80 (plan names in LEGACY_MAP, done by the lead) — `DECISIONS.md` D-08 … D-11 |
| New builder decisions | N-16 … N-20 (`DECISIONS.md`, PROPOSED) |
| Register | RC-209 → N-01 APPROVED (A-81); RC-210 text corrected (PR-009); **RC-211** new (A-82 cancel graph, BLOCKED final); OI-226 extended (PR-010); ADR-096 row and file updated. Only IDs of the reserved block (RC-209…211, OI-226…230, ADR-096…097) |

## 1. Per-finding table

| Finding | Sev. | Fixed how | Test (real public path) | Re-planted defect | Result |
|---|---|---|---|---|---|
| PR-S6-INTEG-001 | MAJOR | Q.5 step 6 moved into the sandbox worker (`sandbox._schema_check`, run after the parser under the same CPU/memory/time limits); the validator's errors are taken lazily, at most 20 (`itertools.islice`), the first by path is reported. The worker's reply is bounded (`sandbox._bounded_reply`): summary ≤ 64 KiB (else SANDBOX_LIMIT_EXCEEDED), the parsed result only if the reply fits in `Limits.max_output_bytes` (default lowered 16 MiB → 1 MiB); otherwise `result_returned: false` and `UploadInfo.result = None`; an operation with a validator needs the result and is refused with SANDBOX_LIMIT_EXCEEDED. The parent still kills a worker whose output passes the cap. The configuration now goes to the worker on stdin (length-prefixed), not argv (schemas can be large). `pipeline` no longer imports `jsonschema` | `test_hostile_schema_errors_are_checked_in_the_sandbox_bounded` (3.0 MB ERC, 1 000 000 invalid violations, `POST /uploads`: 422 UPLOAD_SCHEMA_INVALID, < 30 s, then a second upload under `tracemalloc`: API allocation peak < 64 MiB); `test_large_valid_result_is_not_sent_to_the_api_process` (2 MB valid ERC accepted with summary, `result_returned` false, `UploadInfo.result` None; small result returned; validator op refused); `test_sandbox_worker_cannot_write_files_or_flood_its_output` (stdout flood, 128 KiB summary, 4 MiB result) | P1: the round-1 `pipeline.py`, `sandbox.py`, `sdk.py` restored (old in-process `sorted(iter_errors)`), run under `ulimit -v 3000000` | **KILLED** — `test_hostile_schema_errors_…` fails in 20 s: `SystemError: <built-in function sorted> returned NULL without setting an exception` (memory exhausted in the API process). Without the memory cap the old code ran > 600 s and was stopped by `timeout` |
| | | | | P2: reply always carries the result (`if True or len(...)`) | KILLED — `test_sandbox_worker_cannot_write_files_or_flood_its_output` |
| | | | | P3: all errors materialised in the worker (`list(iter_errors)`) | KILLED — `test_hostile_schema_errors_…` |
| | | | | P16: summary cap off | KILLED — `test_sandbox_worker_cannot_write_files_or_flood_its_output` |
| | | | | P18: worker schema check removed | KILLED — `test_parse_and_schema_refusals_are_coded` |
| | | | | P19: validator op with an over-cap result not refused | KILLED — `test_large_valid_result_is_not_sent_to_the_api_process` |
| PR-S6-INTEG-002 | MINOR | `pipeline.refusal_code`: a code is used only if it matches the families UPLOAD_* / SANDBOX_* / MANUAL_IMPORT_* **and** is a REQUEST code of `contracts/errors/error_codes.json`; else UPLOAD_PARSE_FAILED with the original code (≤ 100 chars) at the start of the reason. ARTIFACT_HASH_MISMATCH removed from the parser families (N-18) | `test_parser_code_outside_the_catalogue_is_parse_failed` (7 params: uncatalogued UPLOAD_*, SANDBOX_*, AUTH_FORBIDDEN, ARTIFACT_HASH_MISMATCH, free text → 422 UPLOAD_PARSE_FAILED, never 500; catalogued codes pass); `tests/contracts/test_s6integ_catalogue.py::test_refusal_codes_are_…` | P4: catalogue check dropped (regex only) | KILLED — `…[UPLOAD_NOT_A_CATALOGUED_CODE-UPLOAD_PARSE_FAILED]` |
| PR-S6-INTEG-003 | MINOR | `_record` → `_record_tx`: when the upload insert hits the key conflict, `_LostRace` is raised inside the unit of work, so the artefact insert of the same transaction is rolled back; then the request replays the winner (IDEMPOTENCY_KEY_REUSED for other bytes) | `test_losing_racer_leaves_no_artefact` (two HTTP callers, one key, different bytes; a barrier after `_decide` makes both pass the key check before either records: `[201, 422 IDEMPOTENCY_KEY_REUSED]`, 1 upload row, exactly 1 new `wp2.artifact`) | P5: `raise _LostRace` → `return None` (commit) | KILLED — `test_losing_racer_leaves_no_artefact` |
| PR-S6-INTEG-004 | MINOR | `AcceptedFile` gains `scan_status` and `scan_engine` (read from the upload row) | `test_no_scanner_is_recorded_not_passed` now also reads the port: SCAN_NOT_CONFIGURED / None without a scanner, CLEAN / `fixture-engine` with the FIXTURE scanner | P6: port returns `"CLEAN"` | KILLED — `test_no_scanner_is_recorded_not_passed` |
| PR-S6-INTEG-005 | MINOR | `jobs.output_key`: `exec:<execution id>:<sha256 of the name>` (106 chars; N-20); failure reason truncates the name | `test_tool_output_with_a_long_name_is_recorded` (205-char output name → COMPLETED) | P7: key back to `exec:{id}:{name}` | KILLED — `test_tool_output_with_a_long_name_is_recorded` |
| PR-S6-INTEG-006 | MINOR | Tests for the six rules (no code change) | `test_failing_scanner_refuses_the_file` (m15); `test_encrypted_duplicate_and_deep_members_are_refused` (m16, m17, m21; 33 levels refused, exactly 32 accepted); `test_body_without_content_length_is_capped` (chunked body, no Content-Length, 66 MiB → 413, no row) (m18); `test_cancel_while_running_stands` (adapter cancels its own execution during `execute` → events end RUNNING, CANCELLED) (m20) | P8 scanner exception → clean; P9 encrypted check off; P10 duplicate check off; P11 depth check off; P12 streaming cap off; P13 cancel-stands guard off | all **KILLED** — P8 `test_failing_scanner_refuses_the_file`; P9/P10/P11 `test_encrypted_duplicate_and_deep_members_are_refused`; P12 `test_body_without_content_length_is_capped`; P13 `test_cancel_while_running_stands` |
| PR-S6-INTEG-007 | MINOR | Owner A-82: cancel from QUEUED/VALIDATING/READY kept, recorded as a deliberate departure from the N.6 diagram (RC-211, D-09). BLOCKED final: N.6 does not cover it → kept final and documented (N-19, RC-211). No code change | `test_execution_events_follow_n6_in_the_database` extended: READY → CANCELLED through the service; CANCELLED final; database paths QUEUED → CANCELLED and QUEUED → VALIDATING → CANCELLED accepted; BLOCKED → CANCELLED and REJECTED → CANCELLED refused (TOOL_EXECUTION_STATE_INVALID); cancel on BLOCKED refused | P17: trigger without QUEUED → CANCELLED | KILLED — `test_execution_events_follow_n6_in_the_database` |
| PR-S6-INTEG-008 | MINOR | New catalogue code MANUAL_IMPORT_HASH_MISMATCH (422, ERROR, own user message; N-17); `manual_import.validate_output` uses it; ARTIFACT_HASH_MISMATCH unchanged for stored-artefact integrity | `test_manual_import_missing_expected_file_is_rejected` expects 422 MANUAL_IMPORT_HASH_MISMATCH; contract test checks code fields and that ARTIFACT_HASH_MISMATCH stays CRITICAL | P14: validator returns ARTIFACT_HASH_MISMATCH | KILLED — `test_manual_import_missing_expected_file_is_rejected` |
| PR-S6-INTEG-009 | OBS | N-03 and RC-210 reworded: Starlette 1.7 `MultiPartParser.spool_max_size` = 1 MiB (verified in the installed source) spools a larger file part to a `SpooledTemporaryFile` — on Linux an unnamed file (`O_TMPFILE`), gone at `form.close()`; PEEP writes no file and never extracts. Not reconfigured (would mean patching a library global) | — (records) | — | — |
| PR-S6-INTEG-010 | OBS | OI-226 consequences extended: Python-level socket guard bypassable (ctypes / child) where the namespace fails (`GUARD`); RLIMIT_NPROC ignored for root | — (records) | — | — |
| PR-S6-INTEG-011 | OBS | ERC summary labels `kicad_version`, `source` capped at 200 chars; severity names capped at 200 and at most 50 distinct (rest counted under `(other)`); `json_document` keys capped at 200 chars | `test_large_valid_result_…` (5000-char source and version → 200) | P15: source cap off | KILLED — `test_large_valid_result_is_not_sent_to_the_api_process` |
| PR-S6-INTEG-012 | OBS | The one `\u00a7` restored to `§` by a text edit; `git diff 3278c2f -- contracts/errors/error_codes.json` now has no removed line (additions only) | — | — | — |
| PR-S6-INTEG-013 | OBS | `tests/contracts/test_s6integ_catalogue.py` (no DB): every code the integration module raises or returns is a catalogued REQUEST code; MANUAL_IMPORT_HASH_MISMATCH fields; `refusal_code`; built-in operations unique, within the upload cap, reply cap ≤ 1 MiB, schemas valid Draft 2020-12. Alias part: done by the lead (A-74/A-80, D-11) | 4 passed | — | — |

Planted-defect summary: **19 planted, 19 KILLED, 0 SURVIVED** (each alone in a fresh `git archive HEAD` copy at `d3c7172`;
P1 at the same commit with the three round-1 files restored). Commands: `/home/claude/plant-s6integ/run.sh` (outside the
repository).

## 2. Pre-hand-over checks

### 2.1 Author self-check (tasks/README.md items 1–5)

1. Requirements against source: each finding's "recommended correction" (REV-S6-INTEG-R1) and the owner answers A-81 …
   A-83 checked against the change (table §1; DECISIONS D-08 … D-11). Q.5 step 5 "parsing in a sandbox with limits" now
   covers step 6 too (Q.5 step 6 still "validate the parsed result against the schema").
2. Every claim in this report was checked against the code and a run (outputs quoted in §2.2, §2.4).
3. All new tests go through `POST /uploads`, the services and PostgreSQL; the race test uses two HTTP clients. The only
   seam patched is a barrier after `_decide` in the race test to make the interleaving certain (the code under test,
   `_record`, runs unpatched).
4. Owner answers applied word for word: N-01 APPROVED (A-81); cancel before running recorded as a departure (A-82,
   RC-211), BLOCKED final decided and documented (N-19); N-08, N-09 APPROVED and the licence verified (A-83:
   `License-Expression: Apache-2.0`, python-multipart 0.0.32); no LEGACY_MAP rows added (A-74/A-80).
5. Sweep of the defect class "a step on untrusted content outside the limits" (PR-001) in the API process:
   `detect_type` reads at most a 64 KiB probe; `clean_filename` ≤ 255 chars; the multipart body is capped before the
   form parser (64 MiB + 64 KiB); the scanner hook is the engine's own; the validator now gets a result ≤ 1 MiB; the
   parent's `json.loads` of the worker reply is bounded by the output cap; `jobs.run` sends adapter outputs through the
   same pipeline. No other `json.loads`/`jsonschema` on untrusted content remains in `src/peep/integration` or the route
   (grep). **Open for consumers:** `ports.accepted_upload(...).content` is the raw untrusted file; a module that parses
   it in the API process re-opens PR-001 — see §4.

### 2.2 Probes (P1 … P8)

| Probe | Input (through `POST /uploads`, `kicad.erc_report`) | Real output | Defect? |
|---|---|---|---|
| P2 reviewer's case, larger | 1 000 000 `{}` violations, 3.0 MB | `422 UPLOAD_SCHEMA_INVALID "sheets/0/violations/0: 'severity' is a required property (and at least 19 more)" seconds 0.68 maxrss MiB 214->214` (round 1: OOM-killed) | no |
| P2 reviewer's case | 200 000 `{}` violations, 0.6 MB | `422 UPLOAD_SCHEMA_INVALID … seconds 0.18 maxrss MiB 214->214` (round 1: 16.8 s, 1482 MiB) | no |
| P2 neighbour (LS-17): huge instance in the message | `kicad_version` = list of 1 000 000 ints, 2.0 MB | `422 UPLOAD_SCHEMA_INVALID 'kicad_version: [1, 1, 1, …'` (message cut at 500) `seconds 0.25 maxrss 214->214` | no |
| P2 deep nesting | 100 000 nested arrays | `422 UPLOAD_PARSE_FAILED 'nesting too deep' seconds 0.19` | no |
| P2 large valid | 220 000 valid violations, 10.6 MB | `201 ACCEPTED sandbox.result_returned=False seconds 2.68 maxrss MiB 214->230` (the +16 MiB are the body copies) | no |
| P2 many summary keys | 100 000 top-level keys, 1.3 MB | `201 ACCEPTED result_returned=False seconds 0.21` (summary keys capped at 50) | no |
| P6 race | two callers, one key, different bytes | `[201, 422 IDEMPOTENCY_KEY_REUSED]`, artefacts +1 (test) | no (fixed) |
| P8 SDK seams | parser codes, `AcceptedFile`, output name | as §1 (002, 004, 005) | no (fixed) |
| P1 | empty / missing inputs | unchanged from r1; `test_p1_…` passes | no |
| P3, P4, P5, P7 | not applicable (no revision content, freeze, formula, migration change in this round) | — | — |

### 2.3 Planted-bug check

See §1 (19/19 KILLED, first failing test per row).

### 2.4 Tests, lint, contracts (quoted)

| Check | Command | Output |
|---|---|---|
| Task tests | `nice pytest -q tests/db/test_s6integ_api.py` | `52 passed in 28.04s` (slowest: 3.34 s) |
| Contracts, golden, API contract | `nice pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` | `1 failed, 1391 passed, 1 skipped in 172.42s` — the one failure is the known base failure `test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` (also failing on the base, REV-S6-INTEG-R1 run 1) |
| New contract test | `pytest -q tests/contracts/test_s6integ_catalogue.py` | `4 passed in 0.17s` |
| ruff (CI pin 0.17.8) | `ruff check src tests migrations tools` | `All checks passed!` |
| OpenAPI | `python -m peep.api.openapi --check` | `openapi: up to date` (no route or model change) |
| Register IDs | duplicate scan of RECON, ADR, OPEN, ASSUMPTIONS | `RECON 125 dups set()`, `ADR 95 dups set()`, `OPEN 164 dups set()`, `ASSUMPTIONS 14 dups set()`; `build_registers.py`: `recon 125 adr 95 decisions 33 issues 131`; `test_registers_in_sync` passed (in the contracts run) |
| Migration chain | `test_migration_heads.py` (contracts run) | passed; head `0032` (no migration change this round) |
| Dashboard | `python3 tools/dashboard/status.py /tmp/s6integ-dash` | exit 0 |
| Full suite | not run locally (coordinator rule: shared 2-core host); CI runs it on the PR (ADR-091) | — |

### 2.5 LESSONS checked

LS-01 (every new test planted, 19/19 KILLED), LS-05 (N.6 departure recorded, RC-211), LS-06 (APPROVED only for
A-81 … A-83 rows; N-16 … N-20 PROPOSED), LS-07 (swept: ADR-096 file and row, RC-210, OI-226, SDK and sandbox
docstrings, ports docstring), LS-08 (ruff, area tests, commit messages name the tests; no new dependency this round),
LS-10 (scan status carried through the port), LS-11 (every number above from a run), LS-12 (parser codes, never 500),
LS-13 (race test with two callers), LS-17 (neighbour probes: huge instance in the error message, deep nesting, large
valid result), LS-20 (limits stated: 20 errors, 64 KiB summary, 1 MiB reply), LS-22 (slowest test 3.3 s).
Not applicable: LS-02, LS-03, LS-04 (no new table), LS-14, LS-15 (no UI change), LS-16 (no migration), LS-18, LS-19.

## 3. LESSONS candidate (for the lead to add to tasks/LESSONS.md)

**LS-23.** Every step that touches untrusted content — parse, schema check, summary, and the error path (building and
sorting error lists, formatting messages) — runs under the stated sandbox limits, and what comes back to the trusted
process is size-capped. Check the cost of the refusal path with a hostile file, not only the happy path.
Source: PR-S6-INTEG-001 (MAJOR, S6-INTEG review round 1): a 150 KB ERC with 50 000 empty violations grew the API process
from 119 to 486 MiB; 3 MB OOM-killed it, because the schema errors were all built and sorted in the API process.

## 4. For the other streams (SDK / port changes)

* **`Limits.max_output_bytes` default 16 MiB → 1 MiB.** It now caps the worker's whole reply. A parsed result larger
  than that is *not* returned: `UploadInfo.result` is None and the upload's `sandbox.result_returned` is false. An
  operation with a `validator` is refused with SANDBOX_LIMIT_EXCEEDED instead. Raise `max_output_bytes` in your own
  operation only if you need the full result in the API process and accept the memory.
* **The schema check runs in the worker.** A schema must be plain JSON (dict/list/str/number/bool/None; Mappings and
  tuples are converted). Error text: `"<path>: <message> (and at least N more)"`.
* **Summary ≤ 64 KiB of JSON**, else SANDBOX_LIMIT_EXCEEDED.
* **Parser / validator codes**: only catalogued REQUEST codes of UPLOAD_*, SANDBOX_*, MANUAL_IMPORT_*. Add a new code to
  `contracts/errors/error_codes.json` first; anything else is recorded as UPLOAD_PARSE_FAILED.
* **`ports.AcceptedFile`** has two new fields, `scan_status` (CLEAN or SCAN_NOT_CONFIGURED) and `scan_engine`. Carry
  `scan_status` into your own record (S6-SCH ERC record): SCAN_NOT_CONFIGURED is not a pass.
* **`AcceptedFile.content` is untrusted bytes.** S6-SCH, S6-KICAD, S8-SIM: do not parse it in the API process; take
  what you need from your own operation's parser (summary / bounded result), or run a parser through
  `sandbox.run_sandboxed`. Otherwise PR-001 comes back in your module.
* **Manual import:** a manifest hash mismatch is now `422 MANUAL_IMPORT_HASH_MISMATCH` (was 409 ARTIFACT_HASH_MISMATCH).
* **Job states (S8-SIM):** N.6 names (A-81): `state = BLOCKED, reason_code = BLOCKED_TOOL_UNAVAILABLE`; COMPLETED, not
  SUCCEEDED. CANCELLED from QUEUED/VALIDATING/READY/RUNNING (A-82); BLOCKED is final — submit a new execution once the
  tool is installed (N-19).
* **Tool outputs:** the derived Idempotency-Key is `exec:<id>:<sha256(name)>`.

Shared files touched this round: `contracts/errors/error_codes.json` (+1 code MANUAL_IMPORT_HASH_MISMATCH after
MANUAL_IMPORT_INVALID; `§` restored on the S3-ST entry), `docs/architecture/registers/register_data.py` (RC-209, RC-210,
RC-211, OI-226, ADR-096) and the generated register files. No change to openapi, `app.py`, `api.ts`, `App.tsx`,
ROUTE_MAP, PACKAGES or the knowledge type list.

## 5. Not verified

Full suite (CI); behaviour as a non-root user without user namespaces (`GUARD`); the Docker image (no dependency change
this round).

## 6. Round-2 fixes (REV-S6-INTEG-R2, ACCEPT_WITH_OBSERVATIONS; lead's final fix round)

Commits `375b5ae` (code + tests), `ae77d5c` (uncatalogued-code assertion for P28), then the records commit. Each planted
defect alone in a fresh `git archive HEAD` copy (`/home/claude/plant-s6integ/run.sh`).

| Finding | Fix | Test | Re-planted defect | Result |
|---|---|---|---|---|
| A-90 (owner, 2026-12-19) | N-19 → **APPROVED** (owner A-90): BLOCKED is final; a new job is submitted once the tool is installed. RC-211 status and ADR-096 updated | `test_execution_events_follow_n6_in_the_database` (BLOCKED → CANCELLED refused; cancel on BLOCKED refused) — unchanged, KILLED in round 1 (P17) | — | — |
| PR-S6-INTEG-014 (MINOR) | Tests only | `test_tool_returning_two_files_records_both` (FIXTURE adapter returns two files → COMPLETED, two outputs, different upload ids); `test_erc_summary_keeps_50_severity_names_of_200_characters` (reviewer's probe S input: 80 distinct 300-char severities → 201, 51 keys, `(other)` 30, longest 200) | P20 = M09 one key for all outputs; P21 = M11 distinct cap `if True:`; P22 = M12 no 200-char cut | **KILLED** ×3 — `test_tool_returning_two_files_records_both`; `test_erc_summary_keeps_50_…` (both) |
| PR-S6-INTEG-015 (MINOR) | New port helper `ports.parse_sandboxed(file, parser=None, *, limits=None, schema=None)`: re-runs the operation's parser (or a consumer's projection parser) in the sandbox worker under the operation's (or given) limits, optional schema check there, always returns the result, bounded by `max_output_bytes`; refusals raise PortError with the catalogued code (uncatalogued → UPLOAD_PARSE_FAILED). `sdk.py`, `sandbox.py` and `ports.py` docstrings and N-16 now say: never parse `AcceptedFile.content` in the API process; `parse_sandboxed` is the way S6-SCH / S6-KICAD / S8-SIM read results | `test_consumer_reads_content_only_through_the_sandbox` (60 000-violation ERC, `result_returned` false: projection parser → `{"errors": 60000}`; operation's own parser → SANDBOX_LIMIT_EXCEEDED; with `max_output_bytes` 8 MiB → full result; schema check in the worker → UPLOAD_SCHEMA_INVALID; socket → SANDBOX_POLICY_VIOLATION; uncatalogued code → UPLOAD_PARSE_FAILED) | P23 `need_result=False`; P24 given limits ignored; P28 parser code passed through unchecked | **KILLED** ×3 — `test_consumer_reads_…` (P28 SURVIVED at first; the uncatalogued-code assertion was added, then re-planted → KILLED) |
| PR-S6-INTEG-016 (OBS) | `manual_import.package` gets `max_output_bytes = 4 MiB` (2000 members listed with name, size, hash, and the manifest declaring them again: ≈ 4 MiB at ≈ 900-char names). The refusal now reads `the parsed result is <n> bytes, over this operation's limit of <cap> bytes: reduce the content (for an archive: fewer files or shorter file names, and a smaller manifest)` | `test_manual_import_package_at_its_entry_limit_fits_its_reply_cap` (reviewer's 1999 files × 226-char names, all hashes declared → 201, `files` 1999; 1999 × 1200-char names → 422 SANDBOX_LIMIT_EXCEEDED with "fewer files or shorter file names"); contract test pins the cap (4 MiB for this operation, 1 MiB for the others) | P25 operation cap back to the 1 MiB default; P26 message without the advice | **KILLED** ×2 — `test_manual_import_package_at_its_entry_limit_…` |
| PR-S6-INTEG-017 (OBS) | `need_result = op.validator is not None` (name test dropped); the `manual_package_id` line also requires a result | `test_manual_import_missing_expected_file_is_rejected` and the entry-limit test stay green | P27 `need_result=False` | **KILLED** — `test_manual_import_package_at_its_entry_limit_…` |
| Lead (S7-CAT CI) | 404 sweep: `upload_id`, `execution_id` added to the name list in `tests/db/test_s2st_api.py` (line added in the list, order kept); `tests/db/test_ph05_stage_r1_fix1.py` reads the alembic head with `ScriptDirectory.from_config(cfg).get_current_head()` — applied from S7-CAT commit `9e36d1a` with `git apply` (byte-identical hunk) | both tests | — (without the names the sweep stops at `assert "{" not in path`) | `2 passed` |

Round-2 planted defects: 9 planted, 9 KILLED (P28 after one added assertion).

Tests (final commit):

| Check | Output |
|---|---|
| `nice pytest -q tests/db/test_s6integ_api.py tests/contracts/test_s6integ_catalogue.py` | `60 passed in 40.59s` |
| `PYTHONPATH=<wt>/src:<wt> pytest -q tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id "tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_…"` | `2 passed in 7.92s` |
| `nice pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` | `1 failed, 1391 passed, 1 skipped in 166.30s` (known base failure `test_orchestrator::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases`) |
| `ruff check src tests migrations tools` (0.17.8) | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| registers rebuilt (`build_registers.py`) | `recon 125 adr 95 decisions 33 issues 131`; no duplicate IDs (only RC-211 status text changed) |
| full suite | not run locally (CI, ADR-091) |

SDK note for streams C and D (adds to §4): use `ports.parse_sandboxed(f, parser="<your module>:<projection>")` after
the transaction that read `f`; a `manual_import.package` result may be up to 4 MiB in the API process.
