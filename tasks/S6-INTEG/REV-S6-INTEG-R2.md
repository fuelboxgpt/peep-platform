# Review — S6-INTEG — integration gateway (MOD-16), Q.5 file pipeline — round 2 (fix round 1)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus), no part in the authoring (DR-061); 2026-12-18 |
| Reviewed branch / commit | `task/S6-INTEG` at `45ae0bc`; review range `git diff bb486ab..HEAD` (the fix round); round 1 `REV-S6-INTEG-R1.md` at `bb486ab` |
| Inputs read | Fix-round diff (20 files) and every changed code file in full where changed: `src/peep/integration/{sandbox,pipeline,sdk,ports,jobs,parsers,manual_import}.py`, `contracts/errors/error_codes.json`, `tests/db/test_s6integ_api.py`, `tests/db/s6integ_parsers.py`, `tests/contracts/test_s6integ_catalogue.py`, register / ADR / RC diffs, `DECISIONS.md`. Touched: `src/peep/integration/operations.py` (the four built-in operations whose limits the 1 MiB default now governs), `src/peep/api/models_integration.py` (`UploadOut.sandbox`, where `result_returned` surfaces), `src/peep/api/errors.py` (same catalogue-path pattern as the new `pipeline.CATALOGUE`), `tests/db/conftest.py` / `api_support.py` (fixtures used by my probes), `ui/src/pages/Integration.tsx` (grep only: does the page show `result_returned`). `REV-S6-INTEG-R1.md` (round-1 findings), `tasks/LESSONS.md`, `CLAUDE.md`, `/home/claude/review_rules.txt`. `RESULT_r2.md` read only after my runs, probes and planted defects below were recorded. |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** (0 CRITICAL, 0 MAJOR, 2 MINOR, 2 OBS; round-1 MAJOR closed) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `nice pytest -q tests/db/test_s6integ_api.py tests/contracts/test_s6integ_catalogue.py` | `56 passed in 42.22s` |
| 2 | `nice pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` | `1 failed, 1391 passed, 1 skipped in 267.58s` — the failure is the known base failure `test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` |
| 3 | `ruff check src tests migrations tools` (ruff 0.17.8) | `All checks passed!` |
| 4 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 5 | registers / migration chain | `test_registers_in_sync.py test_migration_heads.py` → `140 passed`; no migration in this round, head `0032` |
| 6 | `error_codes.json` vs base `3278c2f`, semantic | `removed set()`, `changed []`, `added 20`, base order kept `True`; `git diff 3278c2f..HEAD` has no `-` line (PR-012 closed) |
| 7 | Full suite | Not run (coordinator rule: shared 2-CPU host; CI runs it) |

## Round-1 findings: disposition verified against RESULT_r2

| Round-1 ID | Sev. | Author's disposition | Reviewer's check | Verdict |
|---|---|---|---|---|
| PR-001 | MAJOR | step 6 in the worker, lazy ≤ 20 errors, summary ≤ 64 KiB, reply ≤ 1 MiB | Probe A (below): 16 MiB hostile ERC (5.6 M `{}` violations, at the operation's limit) → `422 UPLOAD_SCHEMA_INVALID … (and at least 19 more)` in **2.35 s**, API RSS peak +99 MiB (the in-process TestClient's own copies of the 16 MiB body included). Round 1: 3 MB was OOM-killed. M01, M15 KILLED | **CLOSED** |
| PR-002 | MINOR | `refusal_code` checks the catalogue | M06, M14 KILLED; 7-param test | CLOSED |
| PR-003 | MINOR | `_LostRace` rolls back the unit of work | Probe R: 4 real HTTP clients, barrier at start, no patching, 6 rounds: different bytes `[201, 422×3 IDEMPOTENCY_KEY_REUSED]` artefacts +1, uploads 1; same bytes `[201, 200×3]` same id, artefacts +1; both-rejected race `[422 UPLOAD_SCHEMA_INVALID, 422 IDEMPOTENCY_KEY_REUSED]`. M07 KILLED | CLOSED |
| PR-004 | MINOR | `scan_status`, `scan_engine` on `AcceptedFile` | M08 (fields swapped) KILLED | CLOSED |
| PR-005 | MINOR | key = hash of the name | 205-char name test passes; but key uniqueness per output untested (M09 SURVIVED → PR-014) | CLOSED (gap in PR-014) |
| PR-006 | MINOR | six tests | tests present and pass; author reports P8–P13 KILLED; not re-planted by me | CLOSED |
| PR-007 | MINOR | RC-211, D-09 (A-82), N-19 | Probe J: `submit` → `['QUEUED','VALIDATING','READY']`, `cancel` → `[…,'CANCELLED']`, `run` after → `TOOL_EXECUTION_STATE_INVALID`. BLOCKED final is N-19 PROPOSED (owner question below) | CLOSED |
| PR-008 | MINOR | `MANUAL_IMPORT_HASH_MISMATCH` 422 ERROR | catalogue entry added only; M10 KILLED | CLOSED |
| PR-009 | OBS | N-03 / RC-210 reworded | text read: states the 1 MiB spool and `O_TMPFILE` | CLOSED |
| PR-010 | OBS | OI-226 extended | text read | CLOSED |
| PR-011 | OBS | labels capped at 200, ≤ 50 distinct severities + `(other)` | Probe S: 80 distinct 300-char severities → `201`, 51 keys, `(other)`=30, longest key 200. But M11, M12 SURVIVED → PR-014 | CLOSED (gap in PR-014) |
| PR-012 | OBS | `§` restored | run 6 | CLOSED |
| PR-013 | OBS | contract test; alias by the lead (A-80) | `test_s6integ_catalogue.py` 4 passed | CLOSED |

## Known bug types (from the brief)

The seven shared tests (KB-1 … KB-7) pass on `45ae0bc` (run 1). Each was shown able to fail by a planted defect in
round 1 (m01–m08, m19); the fix round does not change those code paths except KB-5 (race, re-planted as M07: KILLED).

## Probes (P1…P8; through `POST /uploads` in a `git archive` copy, own databases)

| Probe | Input (differs from the author's) | Real output | Defect? |
|---|---|---|---|
| P2 A hostile at the limit | `kicad.erc_report`, 16 777 174 B, 5.6 M `{}` violations | `2.35s RSS 176->260 MiB peak 275 MiB`; `422 UPLOAD_SCHEMA_INVALID sheets/0/violations/0: 'severity' is a required property (and at least 19 more)` | no |
| P2 B huge instance in the error message | one 15 MiB string as a violation | `0.41s peak +28 MiB`; `422 … 'xxxx…` (cut at 500) | no |
| P2 C nesting | 2 M nested arrays | `0.23s +0 MiB`; `422 UPLOAD_PARSE_FAILED nesting too deep` | no |
| P2 D large valid | 15 MiB valid ERC, 327 680 violations | `3.84s`, peak +4 MiB, `201`, `result_returned False`, summary `{'violations': {'error': 327680}, …}` | no |
| P8 D2 consumer seam | D's bytes read through `ports.accepted_upload` and `json.loads` in the API process (the path the SDK text names) | `0.33s RSS 311->376 MiB peak 469 MiB (+158 MiB)`; a 16 MiB ERC of minimal valid items in a bare interpreter: `maxrss 82 -> 201 MiB` | yes → PR-015 (bounded, outside the sandbox) |
| P2 reply cap edges | `json_document` op without / with validator, 900 000 / 1 048 000 / 1 100 000-char string | 201 `True` / 201 `True` / plain `201 result_returned False`, validated `422 SANDBOX_LIMIT_EXCEEDED the parsed result is over 1048576 bytes` | no (surfaced, not silent) |
| P2 legit manual import near the cap | `manual_import.package`, 1999 files, all hashes declared; paths 96 / 156 / 226 / 296 chars | 201 / 201 / `422 SANDBOX_LIMIT_EXCEEDED the parsed result is over 1048576 bytes` / same | OBS → PR-016 |
| P6 race, 4 real callers | see PR-003 row | as quoted | no |
| P8 job graph | cancel READY, run after cancel, cancel on REJECTED | as PR-007 row; cancel REJECTED → `TOOL_EXECUTION_STATE_INVALID` | no |
| P3, P4, P5, P7 | no revision content, freeze, migration or formula in this round | — | — |

API-process sweep (coordinator focus, LS-23 candidate): `detect_type` reads ≤ 64 KiB; `clean_filename` ≤ 255; the
body is capped before python-multipart; the parent's `json.loads` of the worker reply is ≤ 1 MiB (killed above);
the validator gets ≤ 1 MiB of schema-checked result; `pipeline` no longer imports `jsonschema`. The only remaining
untrusted-content path in the API process is the consumer re-parse the SDK text recommends (PR-015).

## Planted defects (reviewer's own, round-2 code; each alone in a fresh `git archive HEAD` copy; task test files)

| # | Defect (one line) | Result | First failing test |
|---|---|---|---|
| M01 | `_schema_check`: `if not errors: return` → `if True: return` | KILLED | `test_parse_and_schema_refusals_are_coded` |
| M02 | `_bounded_reply`: `<= cap` → `<= cap * 16` | KILLED | `test_sandbox_worker_cannot_write_files_or_flood_its_output` |
| M03 | `_bounded_reply`: `if need_result:` → `if False:` | KILLED | `test_large_valid_result_is_not_sent_to_the_api_process` |
| M04 | summary cap `MAX_SUMMARY_BYTES` → `* 4` | KILLED | `test_sandbox_worker_cannot_write_files_or_flood_its_output` |
| M05 | `pipeline._decide`: `need_result=False` | KILLED | `test_large_valid_result_is_not_sent_to_the_api_process` |
| M06 | `reject`: original code dropped from the reason | KILLED | `test_parser_code_outside_the_catalogue_is_parse_failed[UPLOAD_NOT_A_CATALOGUED_CODE-…]` |
| M07 | `_record_tx`: `raise _LostRace` → `return None` | KILLED | `test_losing_racer_leaves_no_artefact` |
| M08 | `accepted_upload`: `r[8], r[9]` swapped | KILLED | `test_no_scanner_is_recorded_not_passed` |
| M09 | `jobs.output_key` → `f"exec:{execution_id}"` (same key for every output) | **SURVIVED** | — (PR-014) |
| M10 | `validate_output`: `MANUAL_IMPORT_HASH_MISMATCH` → `MANUAL_IMPORT_INVALID` | KILLED | `test_manual_import_missing_expected_file_is_rejected` |
| M11 | ERC parser: distinct-severity cap `if True:` | **SURVIVED** | — (PR-014) |
| M12 | ERC parser: `sev = sev[:MAX_LABEL]` → `sev = sev` | **SURVIVED** | — (PR-014) |
| M13 | `run_sandboxed`: `record["result_returned"] = True` | KILLED | `test_sandbox_worker_cannot_write_files_or_flood_its_output` |
| M14 | `refusal_code`: catalogue membership dropped | KILLED | `test_parser_code_outside_the_catalogue_is_parse_failed[…]` |
| M15 | `_schema_check`: `islice(…, 20)` removed (all errors) | KILLED | `test_hostile_schema_errors_are_checked_in_the_sandbox_bounded` |

12 of 15 KILLED; 3 SURVIVED (PR-014).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| §2.2 "`kicad_version` = list of 1 000 000 ints, 2.0 MB → 422, message cut at 500" | 3 000 033 B (my JSON spacing): `0.63s, +21 MiB, 422 UPLOAD_SCHEMA_INVALID kicad_version: [1, 1, 1, …` | yes |
| §2.2 "100 000 top-level keys, 1.3 MB → 201 result_returned=False" | 1 288 926 B: `201`, `result_returned False`, 4 summary keys, 0.31 s | yes |
| §1 P5 "`raise _LostRace` → `return None` KILLED by `test_losing_racer_leaves_no_artefact`" | M07: KILLED, same test | yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Closure |
|---|---|---|---|---|---|---|
| PR-S6-INTEG-014 | MINOR | `tests/db/test_s6integ_api.py`; code `jobs.py:81-83`, `parsers.py:62-67` | Three round-2 rules have no test that can fail (LS-01): (a) each returned file gets its own key — with one key for all outputs, a tool returning two files would FAIL with IDEMPOTENCY_KEY_REUSED on the second; (b) at most 50 distinct severities; (c) severity names cut at 200 (without (b)/(c) a valid ERC with many long severity names is refused by the 64 KiB summary cap instead of accepted). | M09, M11, M12 SURVIVED; behaviour on HEAD correct (probe S) | Add: a FIXTURE adapter returning two files → COMPLETED with two outputs; an ERC with 80 distinct 300-char severities → 51 keys, `(other)` 30, longest 200 (probe S input). | NEW |
| PR-S6-INTEG-015 | MINOR | `sdk.py:24-26`, `sandbox.py` module docstring ("the consuming module reads the stored bytes"), DECISIONS N-16 | The durable SDK text tells S6-SCH / S6-KICAD / S8-SIM that, when the result is not returned, they read the stored bytes through `ports.accepted_upload` — i.e. parse untrusted content in the API process outside every sandbox limit (LS-23). RESULT_r2 §4 says the opposite ("do not parse it in the API process"), but RESULT files are not what builders of other streams read (LS-07). The cost is bounded (schema-valid, ≤ 16 MiB), not an OOM. | probe D2: +158 MiB peak for a 15 MiB ERC; 82 → 201 MiB for 16 MiB of minimal items | Make `sdk.py`, the `sandbox.py` docstring, the `ports.py` docstring and N-16 say what RESULT §4 says; better, give consumers one way: a port helper that runs the operation's (or the consumer's) parser through `run_sandboxed` and returns a bounded projection. | NEW |
| PR-S6-INTEG-016 | OBSERVATION | `operations.py:44-47` (`manual_import.package`), `sandbox._bounded_reply` | The operation's own limits (2000 entries, 64 MiB) admit packages whose parsed result is over the 1 MiB reply cap; such a package is refused `SANDBOX_LIMIT_EXCEEDED the parsed result is over 1048576 bytes`, a message that gives the engineer no cause they can act on. Refusing (not silently passing a partial result to the validator) is correct. | 1999 files with 226-char paths → 422; 156-char paths → 201 | Set `max_output_bytes` for this operation to match its entry limit (e.g. 4 MiB), or hand the validator only names and hashes; or word the message ("too many or too long file names"). | NEW |
| PR-S6-INTEG-017 | OBSERVATION | `pipeline.py:231` | `need_result=… or op.name == "manual_import.package"`: the generic pipeline special-cases one operation by name, and the case is already covered (that operation has a validator). | code | Drop the name test, or add `ImportOperation.needs_result`. | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 shared tests pass, each KB able to fail | MET | run 1; round-1 plants; M07 |
| 2 sandbox network / time kill | MET | unchanged; tests pass |
| 3 matcher | MET | unchanged |
| 4 manual import missing file | MET | unchanged; hash case now 422 MANUAL_IMPORT_HASH_MISMATCH |
| 5 codes, OpenAPI, migration head, ruff | MET | runs 3–6 |
| 6 RESULT lists every Q.5 step | MET | step 6 now inside the sandbox, verified by probe A |

## Validation-claims check

Author's counts agree: `52 passed` for the task DB file plus `4 passed` contract test = my 56; `1 failed (known base
failure), 1391 passed, 1 skipped` matches my run 2; three re-run entries reproduce. Claim "19/19 KILLED" not
re-run in full (3 of them re-run above, consistent). All data FIXTURE.

## Coordinator focus answers

* **MAJOR fix:** holds at the operation's 16 MiB limit (probe A): 2.35 s, no growth with the error count; the API
  process walks nothing (`jsonschema` no longer imported in `pipeline`).
* **Other API-process steps on untrusted content:** none in the gateway; the consumer seam remains (PR-015).
* **1 MiB reply cap:** not silent — `sandbox.result_returned: false` is in `UploadOut.sandbox` (API) and
  `UploadInfo.result` is None; the read-only page does not show it (acceptable). Refusing validator operations is
  correct (a validator on a missing result would pass blindly); edge in PR-016.
* **Race rollback:** holds with four real concurrent callers, different and same bytes, and with two rejected files.
* **MANUAL_IMPORT_HASH_MISMATCH:** catalogued (422, ERROR, REQUEST, `{reason}`), raised only by `validate_output`.
* **error_codes.json:** additions only against the base (run 6).
* **BLOCKED final (N-19):** enforced by the trigger and tested; status PROPOSED — owner question below.

## Items the reviewer could not verify

Full suite (CI); behaviour as a non-root user without user namespaces; the Docker image.

## Decisions the reviewer believes need the owner

1. **Is a BLOCKED tool job final (N-19, PROPOSED)?** A job is BLOCKED when the tool it needs is not installed.
   Options: (a) final — the module submits a new job once the tool is installed (as built; recommended: one local
   runner, nothing to re-check jobs); (b) BLOCKED can return to READY when the tool appears (needs a re-check step,
   not built).

## New lesson

None beyond the author's LS-23 candidate, which this review supports; extend it with "and the text that tells
consuming modules how to read the stored bytes" (PR-015).
