# Task brief — S4-FIX — S4 carry-overs: position selection, stale runs, pins, index domain, test isolation, topology strings

| Field | Value |
|---|---|
| Stage | S4, S4_PLAN row 9 (+ OI-178 from S4VAR-N-02) |
| Branch | `task/S4-FIX` from `main` `63d0751` (PR #65) |
| Status | **OWNER DECISIONS ANSWERED** 2026-12-14 21:01 IST (`DECISIONS.md`, all (a)) |
| Register ranges | DR-086; OI-194…196; RC-194…196; migration 0029 reserved (not expected: Q1 a needs none) |
| Sources | `tasks/S4-FIX/PREBUILD.md` (scope table F1–F7, file scope); `tasks/S4-entry/S4_PLAN.md` §2 SG-7, §5, §6; registers OI-152, OI-153, OI-156, OI-178, OI-202; `tasks/S4-VAR/DECISIONS.md` S4VAR-N-02; `tasks/S4-LOUT/REVIEW_claude_S4LOUT_r1.md` PR-S4LOUT-001, -006; `tasks/S4-QC/REVIEW_claude_S4QC_r1.md` PR-S4QC-006, -007; Rev 3.0 F TC-04, F.14 |

## 1. Scope

F1–F6 of `PREBUILD.md` built to the answers in `DECISIONS.md`; F7 is a records change (DR-086, S4_PLAN §6 note).
Commit layout: (1) shared tests (failing/skipped); (2) `S4-FIX:` code; (3) `S4-FIX:` packages-only commit for
`topo.inverters` 2.19.0 (touches no `src/`); (4) records. T-type TC-04 right-hand sides are the two
`stress.blocking_ttype` values (outer V_dc,hi + V_os; inner V_dc,hi/2 + ΔV_np,max + V_os), as T2-B and DR-081 give them;
`inv.ttype3l.stage.k_v_block` enters `params.core` 1.14.0 only if TC-04 reads it (it was left out of 1.11.0 for that
reason). Older published package versions stay byte-for-byte unchanged.

## 2. Acceptance criteria

1. A T-type FIXTURE design through the API gets TC-04 instances on exactly S1,S4 (outer limit) and S2,S3 (inner limit)
   of each leg; NPC and 2L designs produce the same rule instances and results as on `main`.
2. OI-152: after the PR-S4QC-006 sequence (allocation deleted and saved again) the run reports `current = false`
   (runs and impact endpoints) and a WORKING freeze reports `run_current = false`. FAILED runs and runs without
   fingerprints keep their present behaviour.
3. OI-153: a design whose rules read definitions from two packages pins both; R11–R13 each KILLED.
4. OI-156: NOT_CONNECTED with an index outside the domain → PATH_NOT_FOUND on 1.12.0, 1.13.0 and 1.14.0 designs, for
   every index position; valid indices unchanged.
5. r03/r04/r06 pass after `test_ui01b_api.py`, in any order and under xdist, without `serial`; exactly three serial tests.
6. `grep -rE "vsi2l|npc3l|ttype3l" src/ --exclude-dir=kernels` finds nothing (contract test); winding check results
   unchanged for existing designs.
7. Full suite green once on the final commit; ruff, openapi check, register duplicate check, one migration head.

## 3. Owner decisions

All answered (a), `DECISIONS.md`. Anything new while building → S4FIX-N-xx rows (PROPOSED); anything that changes an
answer → stop and ask.

## 4. Known bug types — one shared test each

| # | Bug type | Shared test (file) |
|---|---|---|
| KB-1 | Slot filter matches a prefix or nested slot (`S1` vs `S10`, deeper paths) | `tests/db/test_s4fix_api.py` |
| KB-2 | Slot filter ignored with a role list, or applied to STAGE-scoped rules | `tests/db/test_s4fix_api.py` |
| KB-3 | `current` changes for FAILED or unfingerprinted runs, or a stale run still accepted by freeze | `tests/db/test_s4fix_api.py` |
| KB-4 | Index check accepts another domain's value or refuses a valid one on older topology versions | `tests/db/test_s4fix_api.py` |
| KB-5 | Isolation passes only in default order | `tests/db/test_knowledge.py` run after `test_ui01b_api.py` and with `-n 2` |
| KB-6 | `a_cu` taken from another binding or context | `tests/db/test_s4fix_api.py` or the existing selection tests |

## 5. Probe types that apply

P1–P8 of `tasks/README.md` as they apply (API probes for F1, F2, F4; replay of an existing design for F6).

## 6. Out of scope / deferred in writing

`position_class` as a schema attribute (Q1 b); TC-06 instantiation (OI-168); active-clamp `clamp_impl` (OI-179);
WP4A test text (SR-3 a, not checkable). S4-REVIEW is a separate step.
