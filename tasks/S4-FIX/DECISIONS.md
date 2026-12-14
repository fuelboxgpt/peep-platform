# S4-FIX decisions

## Pre-build card (owner, 2026-12-14 21:01 IST: "S4-FIX: 1a 2a 3a 4a 5a 6a 7a 8a — go ahead and build S4-FIX")

Card: `tasks/S4-FIX/PREBUILD.md`. All answers (a):

| Q | Answer | Build to |
|---|---|---|
| Q1 OI-178 | (a) | `slot` key in the existing selector filter (string, comma-separated slot names, exact match on the slot name); no contract or migration change; T-type TC-04 as two rules (outer S1,S4; inner S2,S3) in new `topo.inverters` 2.19.0 (`inv.ttype3l/common_emitter` 1.1.0) in a packages-only commit |
| Q2 OI-152 | (a) | a run with any stale result is not current; a WORKING freeze no longer accepts it as current |
| Q3 OI-153 | (a) | test with definitions from `params.core` and `params.magnetics`; R11–R13 re-planted and KILLED |
| Q4 OI-156 | (a) | refuse an out-of-domain index with PATH_NOT_FOUND; stored rows untouched |
| Q5 PR-S4LOUT-006 / OI-202 | (a) | r03/r04/r06 independent, `serial` marks removed, serial count 6 → 3 |
| Q6 SG-7 | (a) | copper area by method output name `a_cu`; neutral docstrings; contract test bans `vsi2l`/`npc3l`/`ttype3l` in `src/` outside frozen kernels |
| Q7 criterion 3 | (a) | the grep excludes `src/peep/analysis/methods/kernels/`; recorded in DR-086 and S4_PLAN §6 |
| Q8 process | (a) | builder agent builds, full suite before the code commit, then an independent `task-reviewer` agent (no authoring context) before the PR |

## S4-REVIEW pre-decisions (owner, 2026-12-14 21:01 IST)

- **SR-1 (a):** S4-REVIEW also reviews each S4 task's change set independently (one report, a section per task).
- **SR-2 (a):** a separate Claude reviewer session / sub-agent per DR-061; no Codex.
- **SR-3 (a):** WP4A AT-02, AT-06, AT-17, NT-04, NT-05, NT-09, NT-10, NT-11 are mapped as "not checkable".

## End-of-task notes for the owner (S4FIX-N-xx)

(written by the builder)
