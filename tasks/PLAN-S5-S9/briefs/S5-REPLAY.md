# S5-REPLAY — Replay across a runtime upgrade; run-engine guard

| Field | Value |
|---|---|
| Stage / stream | S5 / A |
| Branch | `task/S5-REPLAY` from `dev/S5`; PR into `dev/S5` |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 0.8 d |
| Reserved | ADR-098–099 · OI-231–235 · RC-212–214 · migration 0034 |
| Brief status | DRAFT — no stream-specific card question; starts after card G-1…G-3 |

## Goal
Prove the roadmap S5 item "Replay test across a runtime upgrade (lockfile E itself built in S2-REL, DR-062)": a
revision frozen under runtime pins X replays under runtime Y, lists every difference, and passes only on matching
output hashes or a declared tolerance (DR-062 item 2). Close OI-205: a kernel exception or a non-finite output becomes
an INVALID result with a code, never a crash or a stored NaN.

## Scope in (sources)
- MM-14.03 field 20 "S5 (E)"; DR-062; `src/peep/revision/runtime.py` `compare` / `run_runtime_differences`.
- An upgrade simulation that does not need a second container: the runtime manifest is read through one seam that a
  test can replace (evaluator version, unit library, numeric stack). Document the seam.
- Replay report states: REPRODUCED, REPRODUCED_WITH_RUNTIME_DIFFERENCES (hashes equal), NOT_REPRODUCED (hash differs,
  outside tolerance) — use the existing replay codes; add a code only if none fits (catalogue it).
- OI-205 guard in the run engine: exception or NaN/inf output → run result INVALID with `KERNEL_FAILURE` /
  `NON_FINITE_OUTPUT` (or existing codes), no partial derived writes.

## Scope out
Container-digest enforcement (informational per OD-06); new lockfile sections.

## Files
`src/peep/revision/runtime.py`, replay code in `src/peep/revision/service.py`, the run engine guard in
`src/peep/analysis/` (executor only), `tests/db/test_s5replay_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 runtime difference silently ignored | LS-03 | `tests/db/test_s5replay_api.py::test_replay_after_numeric_stack_upgrade_lists_difference` | freeze → `POST /revisions/{id}:replay` with replaced manifest | report lists the changed package with old/new version; status per hash rule |
| KB-2 different output hash reported as reproduced | LS-02 | `...::test_changed_output_hash_is_not_reproduced` | same, kernel output perturbed beyond tolerance | NOT_REPRODUCED |
| KB-3 revision frozen before DR-062 breaks | LS-16 | `...::test_revision_without_section_e_replays_with_note` | replay an old-style revision | runs; report "no runtime pins" |
| KB-4 kernel exception escapes as 500 | LS-12 | `...::test_kernel_exception_gives_invalid_result` | `POST` run with a FIXTURE kernel that raises | run stored, result INVALID with code; HTTP 2xx/4xx, never 500 |
| KB-5 NaN stored as a value | LS-10 | `...::test_non_finite_output_is_refused` | run with kernel returning inf | no `wp3` derived value written; code present |
| KB-6 tampered section E accepted | LS-14 | `...::test_tampered_runtime_pin_fails_integrity` | superuser edit of `lockfile_runtime_pin`, replay | integrity failure / quarantine |

## Probes
P4 (freeze, replay, tamper), P5 (data from `main` before the task), P2 (non-finite outputs).

## Done when
1. Six shared tests pass; one planted defect per KB KILLED.
2. Golden vectors unchanged (`pytest tests/golden`).
3. The upgrade seam is documented in the module docstring and used only by tests.
4. OI-205 closed in the register with the test names; RESULT has the requirement checklist.
