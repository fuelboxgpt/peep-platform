# S7-BUILD — CI build ingestion, timing budgets, firmware release manifest

| Field | Value |
|---|---|
| Stage / stream | S7 / D |
| Branch | `task/S7-BUILD` from `dev/S7` after S7-CAT and S6-INTEG merged |
| Risk / build / review | medium / `builder-light` (Sonnet) / `task-reviewer` (Opus) · 1.0 d |
| Reserved | ADR-118–119 · OI-281–285 · RC-242–244 · migrations 0048–0049 |
| Brief status | DRAFT — needs card B-5 (signing) |

## Goal
J.13 `register_build`, `register_test_run`, `set_timing_budget` / `check_timing`, `prepare_firmware_release`,
`request_signing` (request record only). Build and test runs are RECORD kind; a firmware release is an unsigned
evidence package.

## Scope in (sources)
- MM-10.10: a build manifest (source commit, toolchain from S7-CAT, configuration hash, output hashes, SBOM ref)
  uploaded through S6-INTEG; T-FW-05 (same inputs → identical binary hash recorded as reproducible), T-FW-06
  (different compiler patch → `BUILD_NOT_REPRODUCIBLE` with environment diff), T-FW-07 (`STATIC_ANALYSIS_BLOCKED`).
- MM-10.06: budgets TB-01…TB-10 (J.9) per revision; T-FW-09 (measured 21 µs vs 18 µs → `TIMING_BUDGET_EXCEEDED`);
  TB-01 derived from f_sw (link to the design parameter, stale on change).
- MM-10.11: `fw.artifact` + manifest (J.12); `REQ_TRACE_GAP` blocks release (T-FW-08) using the PH-05 trace links;
  T-FW-11 (no signing key reachable from a CI path), T-FW-12 (`request_signing` without approval →
  `APPROVAL_POLICY_VIOLATION`).
- PEEP never compiles firmware; FIXTURE manifests and FIXTURE trace files in tests.

## Scope out
Allocation, BSP (S7-ALLOC); HIL execution; real HSM.

## Files
`src/peep/firmware/{build,budget,manifest}.py`, `src/peep/api/routes/firmware.py` (build block), migrations
0048–0049, `tests/db/test_s7build_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 reproducibility compared on unstable fields (timestamps) | LS-03 | `tests/db/test_s7build_api.py::test_rebuild_with_new_timestamp_is_reproducible` | register two manifests | reproducible; env diff empty |
| KB-2 budget boundary wrong (≤ vs <) | LS-02 | `...::test_wcet_equal_budget_passes_over_fails` | `check_timing` 18.0 / 18.01 / NaN | PASS / EXCEEDED / refused |
| KB-3 missing measurement counted as pass | LS-10 | `...::test_budget_without_trace_is_unknown` | check without trace | UNKNOWN, not PASS |
| KB-4 duplicate build registration | LS-13 | `...::test_same_manifest_twice_one_build_run` | two concurrent POSTs | one row |
| KB-5 signing without approval | LS-14 | `...::test_signing_request_without_approval_refused` | `request_signing` | `APPROVAL_POLICY_VIOLATION` |
| KB-6 f_sw change does not stale TB-01 | LS-21 | `...::test_fsw_change_marks_tb01_stale` | PUT parameter, GET budget | TB-01 stale |

## Probes
P1, P2, P3 (f_sw change), P6.

## Done when
1. T-FW-05…09, 11, 12 pass through the API; six shared tests pass; planted defects KILLED.
2. DR-027 row from the owner answer (card B-5).
