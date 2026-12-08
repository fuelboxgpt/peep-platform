# S2-REL — independent review, round 1

| Field | Value |
|---|---|
| Task | S2-REL — RELEASE freeze policy, runtime pins (section E), interlock checks, replay with integrity verification |
| Branch / commit reviewed | `task/S2-REL` @ `25294f9` (diff `916e509..task/S2-REL`, 46 files) |
| Reviewer | independent Claude agent |
| Date | 2026-12-09 |
| Test result (own clone, own PostgreSQL 16 on port 5545) | `pytest -q`: **2268 passed, 267 skipped**, exit 0 (226.9 s); `ruff check src tests migrations tools`: all checks passed; UI: `npm run lint` clean, `npm run typecheck` clean, `npm test` 30/30 passed. Playwright not run (needs the stack). |
| Additional probes | 7 throw-away tests run against the branch (deleted afterwards; nothing committed). Results quoted under the findings. |

## Verdict

**REWORK_REQUIRED**

One MAJOR finding: replay integrity verification does not check method hashes (AIB §7.2 item 3). In a probe, a tampered
method manifest on a FROZEN revision passed every integrity check, and a +1.0 V output drift was then reported as
REPRODUCED_WITHIN_TOLERANCE. The other findings are MINOR or OBS. Most of the task is implemented and tested as claimed.

## Findings

| ID | Severity | File:lines | Finding | Required fix |
|---|---|---|---|---|
| PR-S2REL-001 | MAJOR | `src/peep/revision/service.py:573-626` (`verify_lockfile`), `:669-679` (replay integrity); `src/peep/analysis/runs.py:599` (`_resolutions`), `:625` (tolerance from manifest) | AIB §7.2 item 3 says that before any replay WP2 verifies "for every pin … method and datasheet hashes". `verify_lockfile` checks the lockfile hash, the package hashes, the structure hashes, re-instantiation and the content hash. It never checks section C `method_hash` against the method manifest that replay actually runs (`wp5.method_version.manifest`; `catalogue.method_hash()` = SHA-256 of that manifest). Replay also takes its methods and tolerances from WP5's live `method_resolution`/`method_version` rows, not from section C. RESULT_r1 §2 (N-10 row) says "replay uses section C resolutions", which the code does not do. **Probe:** freeze a revision, then as superuser set `wp5.method_version.manifest.numerical_policy.tolerance = {"rel":0.5,"abs":1000}` for the pinned method. Then replay with outputs shifted by +1.0. Result: `201 REPRODUCED_WITHIN_TOLERANCE`, all four integrity flags true, `mismatches: []`. No quarantine, no security event. The task packet's integrity list (§3 "lockfile hash, package hashes, structure hashes, re-instantiation, E") already left method hashes out, and that gap is not recorded anywhere. | Before replay, verify every section C pin: recompute `method_hash(manifest)` of the pinned `method_version` and compare it with `lockfile_method_pin.method_hash` and `method_version.method_hash`. Also check that WP5's resolutions equal section C (binding → method version). Treat any mismatch as LOCKFILE_INTEGRITY_FAILURE with quarantine and a security event. Add a test that tampers the manifest or the resolution. Correct the N-10 claim, or make replay resolve its methods through section C. Record the packet-vs-AIB omission. |
| PR-S2REL-002 | MINOR | `src/peep/revision/service.py:584-586` (raise inside `verify_lockfile`), `:669` | An integrity failure raised inside `verify_lockfile` skips the quarantine/report/audit branch of `replay`. **Probe:** delete the `wp2.lockfile` header row of a FROZEN revision (superuser). `POST :replay` returns `409 LOCKFILE_INTEGRITY_FAILURE` with 0 quarantine rows, no replay report, and the last audit action still `FREEZE_WORKING`. AIB §7.2 item 3: "Any mismatch … quarantines the revision for replay and raises a security audit event." | Catch integrity errors from `verify_lockfile` inside `replay` (or have verify return them as mismatches) and send them through the same quarantine + report + `SECURITY:` audit path. Add a test. |
| PR-S2REL-003 | MINOR | `src/peep/analysis/runs.py:595-599`; `src/peep/revision/service.py:702-704`; `ui/src/design/Replay.tsx:6` | A run whose plan differs from the frozen plan is listed as PLAN_NOT_IN_FROZEN_CONTENT and left out of the outcome. **Probe:** run with no allocation, add the DIRECT allocation, run again, submit, freeze, replay. Outcome `REPRODUCED`, runs `[(first, PLAN_NOT_IN_FROZEN_CONTENT), (second, REPRODUCED)]`. The UI then says "every calculation gave exactly its stored result". AIB §7.2 item 4 requires replay of "every calculation run". The old method versions still exist (§7.2 item 5), and the run's plan is in its evidence artefact, so the run could be replayed. S2REL-N-08 is still only a proposal, and the deviation from §7.2 item 4 is not recorded in the registers. | Either re-run such runs from their evidence plan with their own pinned method versions, or make the outcome say that runs were skipped (for example a `not_replayed` count, or no plain REPRODUCED when any run was skipped) and fix the UI wording. Record the AIB §7.2 item 4 discrepancy in the register for the owner's answer on N-08. |
| PR-S2REL-004 | MINOR | `src/peep/analysis/runs.py:604-614`; `src/peep/revision/service.py:702-704` | FAILED runs. (a) An old FAILED run (for example a kernel check failure) makes every later replay NOT_REPRODUCED, even when the run the freeze names reproduces. **Probe:** FAILED run, then a good run, submit, WORKING freeze passes, replay gives `NOT_REPRODUCED` ("the stored run FAILED; the replay produced outputs"). (b) A stored FAILED run that fails again counts as REPRODUCED without comparing the failure reason. No test covers either case. | Decide the rule and test it. Options: report the freeze-named run (`freeze_evaluation.run_id`) separately from history runs, or have a historic FAILED run produce a listed difference without failing the revision. Compare failure reasons for FAILED vs FAILED. Put the rule in N-08/N-09 for the owner. |
| PR-S2REL-005 | MINOR | `src/peep/analysis/runs.py:600-602`, `:640` | A kernel-hash difference between the run manifest and the current kernels goes into `report["differences"]`, then is overwritten by `report["differences"] = diffs` on the tolerance path. **Probe:** tamper the run manifest `kernels`. With exact outputs: `REPRODUCED` and the kernel difference listed. With 1e-10 drift: `REPRODUCED_WITHIN_TOLERANCE` and `differences: []`, so the kernel difference is lost. | Append to the list instead of replacing it (`report["differences"] += diffs`). Base the result on the output/rule diffs only, and keep the kernel note. Add a test. |
| PR-S2REL-006 | MINOR | `tests/db/test_s2rel_api.py` | Claimed behaviour without a test: (a) P7 fails when the run's runtime differs from section E (S2REL-N-04, packet claim 2). My probe shows it works: `STALE: run … ran on a different runtime than section E: python: run 3.13.18, pinned 9.9.9`, and the WORKING freeze still passes. (b) "nothing stored" for `GET …/release-check` (S2REL-N-10). My probe shows audit_event, entity, freeze_evaluation and freeze_check counts unchanged. Neither is in the suite, so a regression would go unnoticed. | Add both tests to the suite. |
| PR-S2REL-007 | MINOR | `src/peep/revision/service.py:650-652` (docstring); `tasks/S2-REL/RESULT_r1.md` §4 N-09, §5; `docs/architecture/registers/register_data.py` | Source conflicts are recorded only in RESULT §5, not in the registers (CLAUDE.md: record discrepancies). Also unrecorded: (i) DR-058 item 3 says "none on a FROZEN revision **except replay** (S2-REL)", Rev 3.0 M_data has `wp5.calculation_run.replay_of`, and N_contracts I-12 puts `replay()` on WP5's AnalysisService. The build has no replay runs and a new `wp2.replay_report` owned by WP2, and justifies this as "DR-058: no run rows on FROZEN", which misquotes DR-058. The packet's "rolled-back scratch transaction" supports writing no run rows, but the divergence from M/N must be recorded. (ii) `wp2.lockfile_runtime_pin` FK goes to `wp2.lockfile` (ON DELETE CASCADE), while M_data references `wp2.design_revision`. (iii) M_data's `numeric_stack` example includes `blas`; the build pins numpy/pint/scipy. (iv) The new tables `wp2.replay_report` and `wp2.replay_quarantine` and entity kind `REPLAY_REPORT` are not in M_data. Only RC-008 and RC-082 were changed. | Add Reconciliation rows (or one RC with sub-items) for (i)–(iv) and for the S1 §7.2 I-9 placement, all marked open for the owner. Correct the DR-058 citation in the docstring and in N-09. |
| PR-S2REL-008 | OBS | `ui/src/design/Replay.tsx:63-66` | When the revision is already quarantined, a refused replay writes no audit event and no report (S2REL-N-07). The refusal panel still says "a security event was recorded". | Word it by case, for example "the design is quarantined for replay (since …)". |
| PR-S2REL-009 | OBS | `src/peep/revision/service.py:573-626`; route `POST …/lockfile:verify` | AIB §7.2 item 3 asks for verification "on every load of a frozen revision", and N-04 expects "STRUCTURE_HASH_MISMATCH on verification; revision quarantined". Here quarantine and the security event happen only on replay. `lockfile:verify` returns 200 with `structure_hashes_ok=false` and quarantines nothing. This was already so in S1, and the S1 T2-15 wording is met through replay. | Record as a known gap (register), or quarantine on verify as well. |
| PR-S2REL-010 | OBS | `src/peep/analysis/runs.py:620-641` | REPRODUCED_WITHIN_TOLERANCE is decided from method outputs, rule result tuples and the assessment value. If the output hash differs only in uncompared fields (assessment counts/reasons, margins, explanations), the run is reported within tolerance with an empty difference list and no sign that the hash differed. | Add a line such as "output hash differs; compared fields within tolerance". |
| PR-S2REL-011 | OBS | `src/peep/revision/service.py:693-704` vs TASK_PACKET §3 | The packet says the re-runs happen "in a rolled-back scratch transaction". They run in the committing transaction that also stores the report, which is safe only because `replay_run` writes nothing (the XS2 test counts runs). Behaviour is correct today. | Either use a savepoint and roll it back as the packet says, or update the packet/RESULT wording. |
| PR-S2REL-012 | OBS | `src/peep/design_model/structure.py:31-34` | `INSTANTIATION_ENGINE_VERSION` is defined in the middle of the import block. | Move it below the imports. |

Counts: BLOCKER 0, MAJOR 1, MINOR 6, OBS 5.

## Claims checked

### 1. Lockfile section E (DR-062 item 1) — met
- `lockfile.write_header` builds `secs = {A–D, "E": runtime.current()}`, hashes that set and stores the same dict through
  `runtime.write` in the same transaction (`lockfile.py:167-182`). `stored_document` adds E only when a row exists.
  `body()` hashes A–E-if-present. Both lockfile-hash recomputation sites (`service.py:483`, `:587`) use `body()`, and
  no site uses an A–D-only set except the run's deliberate `lf_hash` (S2RB-N-11). The content hash covers the
  lockfile hash, so it covers E. Hashing is consistent.
- Schema `peep-lockfile/0.2` holds exactly when E is present. This is enforced by the JSON Schema `if/then/else` and by
  P1 (`service.py:485`). A 0.1 lockfile without E stays valid for WORKING and is refused for RELEASE
  (`test_a_lockfile_without_section_e_…`). Tampering with E is detected (`test_tampered_section_e_fails_integrity`).
  E is not copied to a new draft and is removed with the header on return (tests).
- The container digest is stored when `PEEP_IMAGE_DIGEST` is set. `runtime.compare` reports it as information only.
- RLS, tenant trigger, mutability trigger and WP2-only grants are in place on all three new tables. The role test
  checks only SELECT denial for WP3/WP4A/WP5/AI.

### 2. Freeze policy P1–P9 — met, with PR-S2REL-006
- WORKING evaluates P1–P7, with P6 and P7 non-blocking. Migration 0013 changes `wp2.expected_preconditions`. The
  completeness trigger fires only at insert (deferred constraint trigger, 0001:622), so earlier P1–P6 evaluations stay
  valid. No WORKING freeze that passed before can now fail on P7 (P7 never blocks WORKING). One edge case: `_p7` reads
  the run's evidence artefact for the stale list, so a tampered artefact would raise during a WORKING freeze.
- RELEASE: P1 additionally needs E and PUBLISHED methods (`_p1_release`). P7 covers a missing run, a stale run (per
  input and plan) and a runtime different from E. P8 needs assessment FEASIBLE and current, and any SOFT FAIL needs a
  waiver, so it blocks. P9 is never met. This matches AIB §6.3 and S1 T2-12: N-02 is refused with P7 listed, and the
  WORKING freeze succeeds and records the stale list. P8's "not stale" uses input/plan currency only, and runtime
  staleness shows under P7 (S2REL-N-04, disclosed).

### 3. Read-only RELEASE check — met
`release_check` runs `_evaluate(…, RELEASE)` in a SHARE-locked unit of work and stores nothing (verified by the probe;
see PR-S2REL-006). It is refused outside IN_REVIEW (XS2 test).

### 4. Replay — partly met (PR-S2REL-001…005)
- Order is correct: the quarantine check comes first, then `verify_lockfile`, then the runs. On failure, the report,
  the quarantine row and the `SECURITY:<code>` audit event are written in their own unit of work, which commits before
  the `PortError` is raised (`unit_of_work` commits on normal exit; the raise is outside the `with`). The N-03 test
  reads all three after the 409. The code is STRUCTURE_HASH_MISMATCH when structure verification fails, otherwise
  LOCKFILE_INTEGRITY_FAILURE.
- Not met: method-hash verification (001), and failures raised inside `verify_lockfile` (002).
- Re-run soundness: frozen-content inputs are hashed exactly as at run time. Inputs from evidence are the
  canonical-JSON round-tripped document that the original input hash was computed from, so floats that become ints
  (700.0 → 700) do not change the hash, and the kernels convert them through pint/float
  (`test_a_stale_run_is_replayed_from_its_evidence` passes with such values). `op_keys` order is code-point sorted in
  both paths. Tolerance is looked up per output by `binding_key`, which is the right method, but the tolerance comes
  from the unverified manifest (001). I found no case where identical outputs give NOT_REPRODUCED, apart from the
  FAILED-history case (004).
- Runtime differences are listed per revision and per run, and the replay still runs (DR-062 item 2; test). No
  `calculation_run` row is written (XS2 test counts 1).

### 5. Interlock and transitions (T2-23) — met
`analysis/switching.py` evaluates the interlocks with the production `PeepEvaluator`. SHOOT_THROUGH violates the
interlock; P→Z→N and N→Z→P are legal; P↔N fails for lack of a declared transition. UNKNOWN never counts as satisfied.
The API route works through WP4A's port. The tests cover all T2-23 items plus inconsistent cells.

### 6. UI and OI-067 — met (PR-S2REL-008 wording)
The RELEASE check button shows P1–P9 with plain names, WORKING shows P6/P7 as reported, and the Replay panel shows
outcome, integrity, software differences and per-run results. Lint, typecheck and unit tests pass. RC-082 matches
AIB §11.2 and §11.4 rule 3 (DIRECT writes a WP3 ParameterInstance SPECIFIED/REQUIREMENT; the build binds it inside the
run). The OI-067 row is updated and stays OPEN pending S2REL-N-12.

### Owner decisions (DECISIONS.md, DR-062)
- Item 1 (pin now; container information only; pre-E revisions valid; replay note "no runtime pins (frozen before
  OD-06)") is implemented exactly.
- Item 2 (run and report; pass only on hash or tolerance) is implemented. Its "declared tolerance" is weakened by 001.
- Item 3 (one PR) is followed.
