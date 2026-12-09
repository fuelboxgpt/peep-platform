# Review — S3-PLAN + S3-METH-A — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus 5.5), no part in the authoring; task review, 2026-12-09 |
| Reviewed branch / commit | `task/S3-PLAN`, head ef1e149; fix diff `614f8f4..ef1e149` (3db5e4a fixes, ef1e149 renumbering, bb3a41a merge of `task/S2-ST` 3e094c1, b4d9d88) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-PLAN/REVIEW_claude_S3PLAN_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (N-13, N-14), `RESULT_r1.md` (diff); `docs/adr/DR-065.md`, `DR-064.md` (diff); register rows RC-090, RC-092, OI-074, OI-075, OI-080, OI-081 (and S3-COMP's OI-076…079 on `task/S3-COMP` 33636a5); the whole diff of `src/` (`runs.py`, `allocations.py`, `plan.py`, `revision_port.py`, `parameters/service.py`, `design_model/structure.py`, `shared/canonical.py`, `revision/*.py`); the diff of `tests/db/test_s3plan_api.py`, `test_s2st_api.py`, `test_s2runb_api.py`, `tests/analysis/test_planner.py`; the three changed method package files; `git diff 3e094c1 ef1e149 -- tests/db/test_s2st_api.py` |
| Outcome | **ACCEPT** — the four MINOR findings of round 1 are closed and verified by my own probes; the merge of S2-ST keeps the S2 behaviour (checked with the real S2-ST and pre-S2-ST software, not only with the fixtures); two observations, no change required |

## Validation runs (by the reviewer)

PostgreSQL 16 at `/tmp/pg5553`, `PEEP_REQUIRE_DB=1`, `PYTHONPATH=/tmp/wt-s3plan/src` (or a scratch copy under
`/tmp/s3imp-review/`). The full suite was not rerun (instruction).

1. New and changed test files on the unmodified worktree:
   `pytest -q tests/analysis/test_planner.py tests/analysis/methods/test_s3_scalar_methods.py tests/contracts/test_shipped_packages.py tests/db/test_s3plan_api.py tests/db/test_s2st_api.py tests/db/test_s2runb_api.py tests/api/test_api_contract.py`
   → **432 passed in 282.44 s**.
2. `ruff check --no-cache src tests migrations tools spikes` → **All checks passed!**;
   `python -m peep.api.openapi --check` → **openapi: up to date**.
3. Registers: `build_registers.py` run in a scratch copy regenerates the six CSV files, `T_governance.md` and
   `Y_appendix_A.md` byte-identical to the committed files.
4. My own probe file (scratch copy, through HTTP; not the author's tests) — **17 passed**:

   | Probe (round-1 finding) | Result |
   |---|---|
   | 001: frozen chain, `runtime_manifest.plan_version` set to 1 | 409 `LOCKFILE_INTEGRITY_FAILURE`, "the runtime manifest names plan format 1, its hashed plan document format 2" |
   | 001: `plan_version` and `planner` removed | 409, same message (format 1 named) |
   | 001: `plan_version` 3 / `"2"` (a string) / `null` | 409 each, the named value quoted |
   | 001: `plan_version` `2.0` | 201 REPRODUCED (the same format; harmless) |
   | 001: only `planner` changed to `peep-planner 1.0.0` | 201 REPRODUCED with `runtime_differences: ["planner: run peep-planner 1.0.0, now 2.0.0"]` — listed, not hidden; the planner key chooses no behaviour (author's sweep statement confirmed) |
   | 002: NaN, -Infinity, 1e999 nested in an envelope list (`variables.x[1]`), in a named point two levels deep (`named_points.P.a.b`), in a context | 422 `REQ_SCHEMA_INVALID`, field path named exactly (9 cases) |
   | 002: the same three tokens in a parameter `hi` | 422 (3 cases) |
   | 004: applicability | the author's test plus planted R6 below |

5. **Cross-version replay with real software** (not fixtures). Each design built, run and frozen by the old code in its
   own database through HTTP, the database migrated by the S3-PLAN head, then replayed through HTTP:

   | Built by | Design | Stored plan / output hash | Replay by ef1e149 |
   |---|---|---|---|
   | `main` bc378dc (planner 1.0.0, migration 0013) | S2 reference design, thermal terminals declared NOT_CONNECTED | 6f3f07b8… / f8f6de27… | **REPRODUCED**, `plan_version` 1, `planned_by` "peep-planner 1.0.0", output f8f6de27…, integrity all true |
   | `main` bc378dc | S2 reference design as main builds it (six open CV-02) | 6f3f07b8… / f8f6de27… | NOT_REPRODUCED, "assessment: stored FEASIBLE, replay INCOMPLETE" with the plain-words explanation; replay hash 0a1d9ac2… |
   | same database, replayed by **S2-ST 3e094c1** (control) | same | same | NOT_REPRODUCED with the **same** replay hash 0a1d9ac2… and the same explanation — the merge did not change S2-ST's answer |
   | S2-ST 3e094c1 (planner 1.1.0, migration 0014) | S2 reference design | **a5d79c2f… / d3ee9764…** (= `S2_GOLDEN`) | **REPRODUCED**, `plan_version` 1, output d3ee9764…, `runtime_differences: ["evaluator: run 1.0.0, now 1.1.0"]` |

   Publishing all eighteen packages afterwards changes none of these answers.
6. Planted defects, one at a time, in a scratch copy (kernel pins re-hashed for the kernel defect), against the named
   test files: **11 planted, 10 caught, 1 missed** (an equivalent mutant, see PR-S3PLAN-009).

   | # | Defect | Tests | Result |
   |---|---|---|---|
   | P05 | `kernel_sha256` dropped from the format-2 order document (round-1 miss) | planner, s3plan | caught |
   | P07 | format-1 replay evaluated with evaluator 1.1.0 (round-1 miss) | s3plan | caught |
   | P08 | planner version not compared in `run_runtime_differences` (round-1 miss) | s3plan | caught |
   | K07 | `cap.esr_loss` refuses ESR = 0 (round-1 miss) | scalar methods | caught (TV-G03-S3A-24 at package load) |
   | R1 | a manifest without `plan_version` treated as agreeing with the evidence | s3plan | caught |
   | R2 | FAILED-run format search skipped (manifest trusted) | s3plan | caught |
   | R3 | the planner-1.0.0 fingerprint also accepted in format 2 | s3plan, s2st | **missed** (equivalent: see 009) |
   | R4 | a planner-1.0.0 run's replay output hashed with the coverage statement | s2st | caught |
   | R5 | replay does not pass the method outputs to `assess` (PR-S2ST-013 b lost in the merge) | s2st, s3plan | caught |
   | R6 | applicability refused only when it is literally `true` | s3plan | caught |
   | R7 | non-finite check skipped for named points | s3plan | caught |

## Closure of the round-1 findings

| ID | Severity | Author response | Reviewer check | Closure |
|---|---|---|---|---|
| PR-S3PLAN-001 | MINOR | ACCEPTED: format from the hashed evidence; a disagreeing manifest is an integrity failure; swept to FAILED runs | The round-1 probes (set 1, remove, set 3) now give 409 with quarantine; four more tamper forms probed (run 4); planted R1, R2 caught | VERIFIED_CLOSED |
| PR-S3PLAN-002 | MINOR | ACCEPTED: `non_finite_path` on every context/envelope/named-point write; stage configuration found by the sweep | 12 new probe cases incl. nested lists and deep points → 422 with the exact field; planted R7 caught. Sweep of request models re-done: the only free-form `Any` request fields are `StageIn.configuration`, `ContextIn.variables`, `EnvelopeIn.variables` and `named_points`; numbers elsewhere are typed floats checked by the services | VERIFIED_CLOSED |
| PR-S3PLAN-003 | MINOR | ACCEPTED: tests for P07, P08, P05 and DERIVED boundary vectors | The four round-1 misses are now caught (P05, P07, P08, K07 above) | VERIFIED_CLOSED |
| PR-S3PLAN-004 | MINOR | ACCEPTED: a method declaring `applicability` fails the run before anything runs and is a P1 freeze finding; N-14 asks the owner | Code read (`runs.py` `run_plan`, `revision_port.py`); author test passes; planted R6 caught | VERIFIED_CLOSED |
| PR-S3PLAN-005 | OBSERVATION | Stated in DR-065 item 2, owner question N-13 | DR-065 lines 28–31 state the difference; N-13 in `DECISIONS.md` | VERIFIED_CLOSED |
| PR-S3PLAN-006 | OBSERVATION | RC-092 lists the author-chosen ranges | RC-092 names P < 0, P_out > P_in, PF = 0, V_d ≤ 0 and the zero boundaries with their vectors | VERIFIED_CLOSED |
| PR-S3PLAN-007 | OBSERVATION | NOTED | No change asked | VERIFIED_CLOSED |
| PR-S3PLAN-008 | OBSERVATION | NOTED | No change asked | VERIFIED_CLOSED |

## The merge of `task/S2-ST` (3e094c1) — checks

| Point | Check | Result |
|---|---|---|
| Planner-1.0.0 runs treated as plan format 1 | Real pre-S2-ST software (`main`) built and froze the designs; ef1e149 replays them as format 1 with `planned_by` (run 5) | Correct; same answers as S2-ST itself |
| Plan-format selection | Completed run: from the hashed evidence (`evidence_plan_version`), then compared with the manifest; FAILED run: the candidate whose plan document gives the stored hash, else the manifest value (then the plan check answers PLAN_NOT_IN_FROZEN_CONTENT, harmless). A 1.0.0 fingerprint is accepted only in format 1 | Correct; probes 4, planted R1/R2/R4 |
| S2 golden hashes | `S2_GOLDEN` asserted in `test_a_run_stored_in_the_s2_plan_format_still_replays_with_identical_hashes` (passes) **and** reproduced by the real S2-ST software (a5d79c2f… / bb902f40… / d3ee9764…) and replayed REPRODUCED by ef1e149 | Unchanged |
| S2-ST tests adjusted by the author | `old_install` publishes the S2 package list only (params.core 1.3.0 also declares the range, so leaving it in would defeat the "old install" fixture) — correct; `NEWEST_CORE = "1.3.0"` replaces three `"1.2.0"` literals (1.3.0 keeps the 1.2.0 ranges; the asserted lock behaviour is unchanged); `software_before_s2st` now also stores plan format 1 and accepts the extra `plan_document` arguments — the real-software replay in run 5 gives the same results as this fixture, so the fixture is faithful; `PLANNER_DIFF` now names 2.0.0 | Justified; nothing weakened |
| `assess(…, outputs)` in both formats | PR-S2ST-013 b applies to format-1 replays too; planted R5 caught | Correct |
| OI renumbering | OI-080 / OI-081 in `register_data.py`, the CSV, `T_governance.md`, DR-065, packet, result, decisions; OI-074 / OI-075 keep S2-ST's meaning; S3-COMP (33636a5) uses OI-076…079 and already carries OI-080 / OI-081 with the same text; no OI-076 / OI-077 left on this branch for S3-PLAN content | Consistent, no collision |

## The DERIVED vectors added without a version bump

Acceptable. The three files (`methods.ac`, `methods.dclink`, `methods.rectifier` @1.0.0) are DRAFT, FIXTURE-labelled,
not published to any owner install, and only gain test vectors; the kernels and their pinned hashes are unchanged.
The same blobs are on `task/S3-PLAN`, `task/S3-IMP` and `task/S3-COMP`; the old content exists only at 614f8f4. One
consequence should be written down (PR-S3PLAN-010).

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3PLAN-009 | OBSERVATION | `src/peep/analysis/runs.py::replay_run` (`legacy = fmt == 1 and …`) | Planted R3 (accept the planner-1.0.0 fingerprint in format 2 as well) passes every test. It is an equivalent mutant in practice: a format-2 plan hash covers `plan_version`, so the 1.0.0 document of a format-2 plan never gives a stored hash unless the hash itself was forged | Planted-defect table, R3 | None required. If wanted: one assertion that a format-2 run whose stored `plan_hash` is replaced by the 1.0.0 fingerprint of its plan is PLAN_NOT_IN_FROZEN_CONTENT | — | NEW |
| PR-S3PLAN-010 | OBSERVATION | `packages/fixtures/methods.{ac,dclink,rectifier}@1.0.0.json`; DR-065 | The vectors are inside the method manifests, so the stored manifest (and the method hash in lockfile section C) of 1.0.0 differs between 614f8f4 and ef1e149. A database that published the round-1 files would refuse the new files (`PACKAGE_IMMUTABLE`) and keep the old manifest. Nobody outside test databases has them, so no harm now | `git rev-parse` of the three files on each branch; loader `publish_package` refuses a published version | Add one sentence to DR-065: "methods.ac/dclink/rectifier 1.0.0 gained DERIVED vectors before any owner publication; from the owner's first publication on, any change is a new version (1.0.1)" | — | NEW |

No CRITICAL, MAJOR or MINOR finding.

## Items the reviewer could not verify

- The full suite on ef1e149 (not rerun by instruction; author: 2,526 passed, 267 skipped).
- CI status on GitHub.
- `task/S2-ST` has moved on to fe4e7d1 (round-3 answers; a small change in `src/peep/analysis/allocations.py` and
  tests). It is not in this branch; it was not part of this review. It will need to be merged or rebased in before or
  with S3-PLAN.

## Decisions the reviewer believes need the owner

Unchanged from round 1 and listed by the author: N-13 (refuse a duplicate producer before anything is stored, like a
cycle, or keep the stated difference), N-14 (refuse a method with an applicability condition when its package is
loaded, or fail the run as built), OI-081 (may a design be FEASIBLE when a HARD rule rests on an out-of-model-range
value).
