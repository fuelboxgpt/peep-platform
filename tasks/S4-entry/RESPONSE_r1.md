# S4-PLAN — response to independent review r1 (2026-12-12)

Reviewer: separate Claude agent that did not write the plan (DR-061 form), read-only. Verdict: ACCEPT_WITH_FIXES.

| Finding | Severity | Response | Change |
|---|---|---|---|
| RV-001 2W↔3W binding needs a core change (structure.py bind_ports refuses unequal roles), conflicts with AC-7 | MAJOR | ACCEPTED | S4-TOPO item 4, AC-5, KB-7 rewritten; new owner question Q8; plan SG-8 |
| RV-002 `vsi2l` in four places in `src/`, not one | MINOR | ACCEPTED | SG-7 lists all four; exit criterion 3 |
| RV-003 exit criterion 3 vs `rec.afe_boost` kernel | MINOR | ACCEPTED | criterion 3 points to the S4-NP Q5 answer |
| RV-004 loss/thermal bindings not "unchanged" for NPC | MINOR | ACCEPTED | S4-TOPO binds OUTPUT_FILTER only; loss/thermal to S4-NPCW |
| RV-005 named paper may not be carrier-based | MINOR | ACCEPTED | S4-NP Q1 (a) no longer names a paper; owner confirms the source before build |
| RV-006 topo.inverters 2.16.0 not reserved | MINOR | ACCEPTED | reserved in plan §4 |
| RV-007 2.8.0/2.9.0 do not exist | OBSERVATION | ACCEPTED | KB-1 lists actual files |
| RV-008 plan not written by `stage-planner` in a new chat | OBSERVATION | ACCEPTED | owner instruction recorded in `DECISIONS.md` and plan header |
| RV-009 "no open PRs" check method | OBSERVATION | ACCEPTED | HANDOFF states the check (public PR page) |
| RV-010 only two briefs | OBSERVATION | no change | owner question S-1 |
