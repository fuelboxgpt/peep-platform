# Review — S6-INTEG — integration gateway (MOD-16), Q.5 file pipeline, tool registry, matcher, manual import, adapter SDK, job record — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061); 2026-12-18 |
| Reviewed branch / commit | `task/S6-INTEG` at `ead94f0`; base `3278c2f` (`dev/S6`); review range `git diff 3278c2f..HEAD` |
| Inputs read | The change set (40 files) and every changed file in full: `src/peep/integration/{pipeline,sandbox,parsers,operations,sdk,registry,matcher,manual_import,jobs,ports}.py`, `src/peep/api/routes/integration.py`, `src/peep/api/models_integration.py`, `migrations/sql/0032_s6integ_gateway.sql` and its version file, `tests/db/test_s6integ_api.py`, `tests/db/s6integ_parsers.py`, `ui/src/pages/Integration.tsx` and test, register/ADR/contract diffs. Touched files: `src/peep/revision/evidence.py` (`store_artifact` / `read_artifact`, called by the pipeline, jobs and port), `src/peep/db/session.py` (`as_module`, `MODULE_ROLES` changed), `src/peep/api/errors.py` (renders the catalogued codes the pipeline raises), `starlette.formparsers` (spool behaviour behind N-03's "nothing written to disk"), `tests/db/conftest.py`, `tests/db/api_support.py` (fixtures used). Sources: `TASK_BRIEF.md`, `DECISIONS.md`, `docs/architecture/src/Q_*.md` §Q.5, `N_contracts.md` §N.6, `tasks/LESSONS.md`, `tasks/README.md` probe table, `CLAUDE.md`. Outside the set, named with reason: `tasks/PLAN-S5-S9/briefs/S8-SIM.md` lines 19–38 (grep only) to judge the impact of the N-01 state renaming on the consumer that names `BLOCKED_TOOL_UNAVAILABLE` as a state. `RESULT_r1.md` read only after my own runs and probes below were recorded. |
| Outcome | **REWORK_REQUIRED** (one MAJOR: PR-S6-INTEG-001) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite | Not run (coordinator rules: shared 2-CPU host; CI runs it). Instead: `nice pytest -q tests/db/test_s6integ_api.py` → `37 passed in 34.70s`; `nice pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` → `1 failed, 1387 passed, 1 skipped` — the one failure is the known base failure `test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` |
| 2 | `ruff check src tests migrations tools` (ruff 0.17.8 = CI pin) | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date`. Semantic diff of the JSON: 5 paths added, 8 schemas added, 0 removed, 0 changed (the 715-line textual diff is key order only) |
| 4 | register IDs: duplicates | every list in `register_data.py` scanned: no duplicate IDs; `test_registers_in_sync.py` passed |
| 5 | migration chain, one head | `test_migration_heads.py` passed; head `0032` revises `0031` |
| 6 | UI | `npx vitest run src/integration.test.tsx src/route.test.ts` → `3 passed`; `tsc --noEmit` clean |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-1 traversal / symlink | `test_archive_with_traversal_entry_is_quarantined` | PASS (5 params) | m01 `..` check off; m02 symlink check off | yes / yes |
| KB-2 type by extension | `test_renamed_file_type_is_refused` | PASS | m03 allow-list check off | yes |
| KB-3 zip bomb | `test_archive_over_expanded_limit_is_refused` | PASS | m04 declared-size check off; m19 nesting check off | yes / yes |
| KB-4 second tenant | `test_second_tenant_cannot_read_upload_or_execution` | PASS | m05 RLS policy `USING (true)` | yes |
| KB-5 double submit | `test_same_idempotency_key_twice_gives_one_artefact` | PASS | m06 request-hash comparison off | yes |
| KB-6 unstable hash | `test_artefact_hash_is_bytes_only` | PASS | m07 hash over bytes + name | yes |
| KB-7 missing scanner = pass | `test_no_scanner_is_recorded_not_passed` | PASS | m08 no scanner recorded CLEAN | yes |

All seven shared tests exist and can fail. Process note: the author states they were written with, not before, the
code (RESULT §4); judged by planted defects, they hold.

## Probes (P1…P8)

| Probe | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P2 traversal variants | members `./../x`, `C:evil.txt`, `a/b/../../../x`, `..`, `\\srv\share\x` via `POST /uploads` (`kicad.project_archive`) | all `422 UPLOAD_ARCHIVE_UNSAFE` ("path traversal …", "absolute member path …", "backslash …") | no |
| P2 lying size (declared smaller) | one member 300 MiB of zeros, declared size rewritten to 10 B | `422 UPLOAD_PARSE_FAILED member 'z.bin' cannot be read (BadZipFile)` in 0.48 s | no |
| P2 at the limit | `kicad.project_archive`, two members 125 MiB each (250 of 256 MiB) | `201` in 0.96 s; sandbox fits in its 768 MiB | no |
| P2 bzip2 bomb | 400 MiB of zeros, BZIP2, 445 bytes packed | `413 UPLOAD_ARCHIVE_LIMIT` in 0.31 s | no |
| P2 body cap without Content-Length | chunked multipart body of 68 MiB (no Content-Length) | `413 UPLOAD_TOO_LARGE` (request header `transfer-encoding: chunked`) | no |
| P2 type sniffing | BOM+`{}` → JSON; 70 KiB spaces + `{}` → TEXT; `"string"` → TEXT; `PK\x03\x04junk` → ZIP (then parse fails); UTF-16 JSON → BINARY; `(kicad_sch_evil)` → TEXT | as listed | no (70 KiB leading whitespace refused: acceptable) |
| **P2 step-6 cost** | ERC report with `sheets[0].violations = [{}] * 50000` (150 KB) through `POST /uploads` | `422 UPLOAD_SCHEMA_INVALID … seconds 2.6, maxrss MiB before/after 119 486`. Same document, 200 000 items (600 KB), direct `iter_errors`+`sorted` as in `pipeline._decide`: `seconds 16.8 maxrss MiB 1482`; 1 000 000 items (3 MB, the limit is 16 MiB): **process killed by the kernel (OOM)** | **yes → PR-S6-INTEG-001** |
| P6 idempotency per tenant | tenants 1 and 2 both use key `shared` | `201 201`, different ids | no |
| P6 RLS on all eight tables | tenant 2 `SELECT count(*)` on `upload, tool, adapter_version, capability, tool_execution, tool_execution_event, manual_import_package` after tenant 1 wrote rows in each | all `0` | no |
| P6 cross-tenant writes | as tenant 2: quarantine row for tenant 1; quarantine row under tenant 2 pointing at tenant 1's upload; event on tenant 1's execution; capability on tenant 1's adapter; upload referencing tenant 1's manual package; upload referencing tenant 1's artefact; `UPDATE integ.tool` of tenant 1 | RLS violation / `ForeignKeyViolation` (composite tenant FKs) / trigger refusal / `UPDATE` rowcount 0 | no |
| P6 race, same key, different bytes | two concurrent `POST /uploads`, key `race2`, different ERC bytes | `[(201, None), (422, 'IDEMPOTENCY_KEY_REUSED')]` | no |
| P6 race, orphan artefact | as above, counting `wp2.artifact` | `[201, 422] artifacts added 2 uploads accepted 1` | yes → PR-S6-INTEG-003 |
| P8 seam to the port (KB-7) | `peep.integration.ports.AcceptedFile` fields | `['upload_id','operation','filename','detected_type','sha256','artifact_id','parsed','content']` — no `scan_status` | yes → PR-S6-INTEG-004 |
| P8 SDK: parser code | a downstream-style parser raising `ParseRefused("UPLOAD_NOT_A_CATALOGUED_CODE", …)` and `ParseRefused("SANDBOX_WHATEVER", …)` | both `500 INTERNAL_ERROR internal error` | yes → PR-S6-INTEG-002 |
| P8 SDK: adapter output name | adapter returns `OutputFile("n"*200+".json", …)` | execution `FAILED REQ_SCHEMA_INVALID` (the derived Idempotency-Key `exec:<id>:<name>` is over 200 characters) | yes → PR-S6-INTEG-005 |
| P8 job graph | `cancel` on a READY execution | `['QUEUED','VALIDATING','READY','CANCELLED']` (N.6 draws CANCELLED only from RUNNING) | yes → PR-S6-INTEG-007 |
| P1 sandbox record on this host | ERC upload | `sandbox.network = NAMESPACE+GUARD, seccomp false, read_only_root false` (root here; on a non-root PC with unprivileged user namespaces disabled it is `GUARD`) | OBS-008 |
| P3, P4, P5, P7 | not applicable to this change (no revision content, freeze, formula); P5 (upgrade with data) claimed by the author, not re-run | — | — |

## Planted defects (reviewer's own; each alone in a fresh `git archive HEAD` copy; task test file, `-k` on the relevant tests)

| # | Defect planted (one line) | KILLED / SURVIVED | First failing test |
|---|---|---|---|
| m01 | `sandbox._unsafe_name`: `..` check `if False and …` | KILLED | `…quarantined[../../evil.txt]` |
| m02 | `check_zip`: symlink check `if False` | KILLED | `…quarantined[SYMLINK]` |
| m03 | `pipeline._decide`: allow-list check `if False` | KILLED | `test_renamed_file_type_is_refused` |
| m04 | `check_zip`: declared expanded-size check `if False` | KILLED | `test_archive_over_expanded_limit_is_refused` |
| m05 | 0032: policy `USING (true)` | KILLED | `test_second_tenant_cannot_read_upload_or_execution` |
| m06 | `_replay`: request-hash check `if False` | KILLED | `test_same_idempotency_key_twice_gives_one_artefact` |
| m07 | SHA-256 over bytes + name | KILLED | `test_artefact_hash_is_bytes_only` |
| m08 | no scanner → `CLEAN`, engine `none` | KILLED | `test_no_scanner_is_recorded_not_passed` |
| m09 | socket guard `setattr` → `pass` | KILLED | `test_sandbox_worker_has_no_network` |
| m10 | trigger: READY → COMPLETED allowed | KILLED | `test_execution_events_follow_n6_in_the_database` |
| m11 | matcher: adapter's own tool range ignored | KILLED | `test_capability_matcher_refuses_out_of_range_adapter` |
| m12 | manual import: `missing = []` | KILLED | `test_manual_import_missing_expected_file_is_rejected` |
| m13 | 0032: `GRANT SELECT, INSERT` on `quarantine_blob` | KILLED | `test_rejected_bytes_stay_in_write_only_quarantine` |
| m14 | worker: `_refuse_file_writes()` → `pass` | KILLED | `test_sandbox_worker_cannot_write_files_or_flood_its_output` |
| m19 | `check_zip`: nesting-depth check `if False` | KILLED | `test_archive_over_expanded_limit_is_refused` |
| m15 | scanner exception → treated as clean (fail open) | **SURVIVED** | — (PR-S6-INTEG-006) |
| m16 | encrypted-member check `if False` | **SURVIVED** | — (PR-S6-INTEG-006) |
| m17 | duplicate-member check `if False` | **SURVIVED** | — (PR-S6-INTEG-006) |
| m21 | member path-depth check `if False` | **SURVIVED** | — (PR-S6-INTEG-006) |
| m18 | route: streaming body cap `if False` (no Content-Length) | **SURVIVED** | — (PR-S6-INTEG-006) |
| m20 | `jobs.run`: "cancelled while running" guard `if False` | **SURVIVED** | — (PR-S6-INTEG-006) |
| m22 | `_decide`: operation `max_bytes` check `if False` | SURVIVED (equivalent: the worker repeats the check with the same code) | — |

15 of 22 KILLED; one equivalent; six SURVIVED where a claimed rule (N-06, N-05 fail-closed scanner, route cap, cancel
while running) has no test.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| §5.2 "P2 zip duplicate member: 422 UPLOAD_ARCHIVE_UNSAFE" | `422 UPLOAD_ARCHIVE_UNSAFE duplicate member name 'a.txt'` | yes (but no test holds it: m17) |
| §5.2 "P6 cross-origin POST: 403 FORBIDDEN"; "P1 JSON null: 415" | `403 FORBIDDEN`; `415 UPLOAD_TYPE_REFUSED` | yes |
| §5.3 X-13 "run lock removed KILLED"; X-05 "event sequence check off KILLED" | both KILLED (`test_two_callers_submit_and_run_one_execution`, `test_execution_events_follow_n6_in_the_database`) | yes |
| §5.3 KB-3b "streaming counter cannot be caught" | consistent with my lying-size probe (`zipfile` stops at the declared size, BadZipFile) | yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Closure |
|---|---|---|---|---|---|---|
| PR-S6-INTEG-001 | **MAJOR** | `src/peep/integration/pipeline.py:212-217` (`_decide`, step 6); also `sandbox.py:233` (`json.loads` of the worker's full result) | Q.5 step 6 runs on untrusted structure **in the API process**, outside every sandbox limit, and materialises *all* schema errors before sorting them (`sorted(iter_errors(...))`). The error count is linear in the upload and each error is a heavy object, so a small hostile file exhausts the API's memory. The sandbox's CPU/memory/time limits (the core of Q.5 step 5 and of the "one safe path" goal, LS-20) do not cover this step. Same applies to any operation with a schema (every S6-SCH / S6-KICAD / S8-SIM operation will inherit it). | 150 KB ERC upload through `POST /uploads`: 2.6 s, API RSS 119 → 486 MiB. 600 KB: 16.8 s, 1482 MiB. 3 MB (limit is 16 MiB): OOM-killed. | Run step 6 inside the worker under its limits (jsonschema is importable there; return only verdict + first error + summary), or at minimum take the first error lazily (`next(iter_errors)` / `best_match` with a cap) and bound the result size returned to the parent. Add a test: an ERC of ≥100 000 invalid violations is refused with `UPLOAD_SCHEMA_INVALID` within a stated time and memory. | NEW |
| PR-S6-INTEG-002 | MINOR | `pipeline.py:47` `REFUSAL` and `:88-91` | The "catalogue stays closed" guard is a regex, not the catalogue: any `UPLOAD_*` / `SANDBOX_*` / `MANUAL_IMPORT_*` string from a parser or validator passes, is stored as the reason code, and reaches the edge as an unknown code → `500 INTERNAL_ERROR` (LS-12). This is the SDK path S6-SCH, S6-KICAD, S8-SIM will use. | `ParseRefused("UPLOAD_NOT_A_CATALOGUED_CODE")` → `500 INTERNAL_ERROR`; same for `SANDBOX_WHATEVER` | Check the code against `contracts/errors/error_codes.json` (REQUEST surface) and map anything else to `UPLOAD_PARSE_FAILED`; test it. | NEW |
| PR-S6-INTEG-003 | MINOR | `pipeline.py:229-256` `_record` | On an idempotency race the loser's `store_artifact` commits even though its `integ.upload` insert hits `ON CONFLICT DO NOTHING`: an orphan `wp2.artifact` (bytes that no upload record references, and that the client was told were refused with IDEMPOTENCY_KEY_REUSED) (LS-13). | race with key `race3`, different bytes: `[201, 422] artifacts added 2 uploads accepted 1` | When the upload insert returns no row, roll the unit of work back (raise inside it, then replay), or insert the upload first in a savepoint. | NEW |
| PR-S6-INTEG-004 | MINOR | `src/peep/integration/ports.py:311-340` `AcceptedFile` | The port the other modules use hands over an ACCEPTED file without its `scan_status`, so a consuming module (S6-SCH ERC record, later evidence) cannot carry "not scanned (SCAN_NOT_CONFIGURED)" forward; the KB-7 rule holds on the upload record but is lost at the seam (P8, LS-10). | field list above | Add `scan_status` (and `scan_engine`) to `AcceptedFile` now, before streams C/D build on it. | NEW |
| PR-S6-INTEG-005 | MINOR | `jobs.py:235` | Output uploads use Idempotency-Key `exec:{execution_id}:{f.name}`; a returned file name over 157 characters makes the key over 200 and the execution FAILS with `REQ_SCHEMA_INVALID` (a request-validation code for a tool output). | probe: `FAILED REQ_SCHEMA_INVALID output nnnn…` | Key on `exec:{id}:{index}` or a hash of the name. | NEW |
| PR-S6-INTEG-006 | MINOR | `tests/db/test_s6integ_api.py` | Six claimed rules have no test that can fail (LS-01): scanner exception fails closed (N-05/`_decide`), encrypted members, duplicate members, member path depth (N-06), the streaming body cap without Content-Length, and "a cancel while running stands" (`jobs.run`). | m15, m16, m17, m21, m18, m20 SURVIVED | One assertion each (the duplicate and chunked-body cases are already in my probes / the author's §5.2 output). | NEW |
| PR-S6-INTEG-007 | MINOR | `0032_s6integ_gateway.sql:191-194`; DECISIONS N-01; RC-209 | The trigger allows CANCELLED from QUEUED, VALIDATING and READY, and makes BLOCKED terminal; N.6 draws CANCELLED only after RUNNING and does not say BLOCKED is final. N-01/RC-209 record the renaming but not these transitions (LS-05). | probe `cancel` on READY → `['QUEUED','VALIDATING','READY','CANCELLED']` | Record the extra transitions (and BLOCKED terminal under A-70/OI-227) in N-01 and RC-209; no code change needed if the owner accepts. | NEW |
| PR-S6-INTEG-008 | MINOR | `manual_import.py:283`; `error_codes.json` `ARTIFACT_HASH_MISMATCH` | A manifest hash that does not match its own file (an engineer's mistake) is answered with `ARTIFACT_HASH_MISMATCH` — catalogued as "Quarantine and security alert", CRITICAL, user message "Artifact {artifact} failed its hash check and was quarantined"; no `artifact` detail is given, so the user reads "Artifact ? failed its hash check…". | `errors.render_user_message`; test expects `409 ARTIFACT_HASH_MISMATCH` | A new code such as `MANUAL_IMPORT_HASH_MISMATCH` (422) for the package check; keep `ARTIFACT_HASH_MISMATCH` for stored-artefact integrity. | NEW |
| PR-S6-INTEG-009 | OBSERVATION | DECISIONS N-03; RC-210 | "Nothing is written to disk" is not exact: Starlette's multipart parser spools any file part over 1 MiB to a `SpooledTemporaryFile` in the API process (`spool_max_size = 1024 * 1024`); it is removed on `form.close()`. Not exploitable (never extracted, random name), but the claim should say so (LS-11). | `starlette.formparsers` source | Reword N-03 / RC-210. | NEW |
| PR-S6-INTEG-010 | OBSERVATION | `sandbox.py` / N-05 / OI-226 | Honest record verified. Further limits to add to OI-226: the socket guard is Python-level only (ctypes or a child process bypass it where the namespace fails, e.g. non-root with unprivileged user namespaces disabled); RLIMIT_NPROC is ignored for root, so children of a parser would survive the kill. Acceptable while every parser is PEEP's own stdlib code. | sandbox record `NAMESPACE+GUARD` here (root) | Extend OI-226 text; no change now. | NEW |
| PR-S6-INTEG-011 | OBSERVATION | `parsers.py:310-311` | ERC `source` and `kicad_version` are copied into the stored summary without a length cap (other parsers cap at 100). | code | Cap at e.g. 200 characters. | NEW |
| PR-S6-INTEG-012 | OBSERVATION | `contracts/errors/error_codes.json:197` | Regeneration changed `§` to `\u00a7` in an unrelated entry (same value, noise in the shared file; merge-conflict risk with other streams). | diff | Write with `ensure_ascii=False` as before. | NEW |
| PR-S6-INTEG-013 | OBSERVATION | brief "Files"; D-05 | No `tests/contracts/test_s6integ_*.py` (brief lists it; all tests are DB tests — acceptable); the A-74 legacy-map alias row is left to the lead (RESULT §7). | — | Lead to add the alias row with the other 17 plan tasks. | NEW |

## Acceptance-criteria check

| AC (Done when) | Status | Note |
|---|---|---|
| 1 seven shared tests pass; each KB has a planted defect KILLED | MET | reproduced (m01–m08, m19) |
| 2 sandbox: socket fails; time-limit kill | MET | m09, author X-02 |
| 3 matcher refuses out-of-range adapter with ADAPTER_CAPABILITY_MISSING | MET | m11 |
| 4 manual import, missing expected file → reason code | MET | m12 |
| 5 codes, OpenAPI, migration head, ruff | MET | runs 2–5 |
| 6 RESULT lists every Q.5 step and MM-16 item | PARTIAL | list is complete, but Q.5 step 6 is claimed "met" while it runs unbounded outside the sandbox (PR-001) |

## Validation-claims check

The counts I re-ran agree (37 task tests; ruff; openapi; KILLED rows X-05, X-13). The claim "the full suite was not
run locally" is stated honestly. No claim of physical or tool validation; all data FIXTURE.

## Focus questions of the coordinator

* **Upload security (LS-19):** traversal, absolute, backslash, drive letters, symlinks, encrypted, duplicate, nesting,
  entries, declared and real expanded size, chunked body cap, content sniffing — all hold under my probes. The gap is
  step 6 (PR-001), not the archive path.
* **Worker isolation:** no network (namespace here + guard), CPU/AS/FSIZE/NOFILE/NPROC limits, wall-clock kill, output
  cap, empty env, `close_fds` — verified; N-05's admissions (no seccomp, no read-only root) are recorded honestly on every
  upload (PR-010 adds two limits to OI-226).
* **Write-only quarantine:** `GRANT INSERT` only; SELECT refused for `peep_integ`; RLS on insert; composite FK to the
  upload — verified (m13 KILLED, P6).
* **RLS on all eight tables:** forced RLS with USING and WITH CHECK on all eight; second-tenant read is 0 rows on seven
  readable tables, writes refused on all I tried (P6).
* **POST /uploads two callers:** one row, same id; different bytes → IDEMPOTENCY_KEY_REUSED; orphan artefact (PR-003).
* **SCAN_NOT_CONFIGURED:** never a pass on the record (DB CHECK + m08 KILLED); lost at the port seam (PR-004).
* **Job-state trigger vs N.6:** sequence and graph enforced in the database; extra CANCELLED edges undocumented (PR-007).
* **N-01 renaming (RC-209):** right by CLAUDE.md (architecture is the authority); S8-SIM's brief names
  `BLOCKED_TOOL_UNAVAILABLE` as a state, so S8-SIM must read `state = BLOCKED, reason_code = BLOCKED_TOOL_UNAVAILABLE`.
* **N-09 three extra routes:** small, read-only except `POST /tools:discover` (records only, runs adapter discovery on
  this PC); in ROUTE_MAP and OpenAPI; reasonable.
* **N-08 python-multipart:** `>=0.0.18` (the version that fixed the 2024 multipart DoS), installed 0.0.32; body is
  capped before the parser sees it. Acceptable.
* **SDK stability for S6-SCH / S6-KICAD / S7-BUILD / S8-SIM:** the shapes (`register_operation`, `ImportOperation`,
  `Limits`, parser signature, `ToolAdapter`, `ports.accepted_upload`) are usable now. Fix before others build on them:
  PR-001 (every schema operation inherits it), PR-002 (parser codes), PR-004 (`scan_status` on `AcceptedFile`).
  Note for builders: the worker sets RLIMIT_AS 768 MiB and RLIMIT_NPROC 0 before importing the parser module, so
  parsers that import numpy/OpenBLAS (threads) may fail to load — the SDK says "standard library", keep it so.

## Items the reviewer could not verify

The full suite (CI); P5 upgrade with data (author's claim, not re-run); behaviour as a non-root user without user
namespaces (expected `GUARD`); the Docker image install of `python-multipart`.

## Decisions the reviewer believes need the owner

1. **N-01 job-state names (RC-209).** Options: (a) keep the architecture's N.6 names (COMPLETED, BLOCKED with reason
   BLOCKED_TOOL_UNAVAILABLE) and tell S8-SIM to use them — recommended; (b) use the brief's names (SUCCEEDED,
   BLOCKED_TOOL_UNAVAILABLE as a state) — departs from N.6 and needs an architecture change.
2. **Cancelling before a job runs (PR-007).** Options: (a) allow CANCELLED from QUEUED / VALIDATING / READY and record it
   as a departure from the N.6 drawing — recommended (one local runner, harmless); (b) only from RUNNING, as drawn.
3. **N-09 extra routes and N-08 new dependency.** Options: (a) accept both — recommended; (b) drop the extra routes
   (the read-only page and discovery then have no data path).

## New lesson

LS-23 candidate: every step that touches untrusted content (parse, schema check, summary) runs under the stated
limits — not only the parser; check the cost of the error path too (PR-S6-INTEG-001).
