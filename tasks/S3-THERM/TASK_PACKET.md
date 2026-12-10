# S3-THERM — task packet (solver groups, G-08 junction temperature, SG-ET, T_j limit)

| Field | Value |
|---|---|
| Task | S3-THERM: solver-group runner (MM-06.04, DR-014), G-08 `thermal.foster_network`, solver group SG-ET closing thermal ↔ conduction / switching / totals, the junction-temperature limit rule (N-09 second half, OI-071), `SOLVER_NOT_CONVERGED` / `SOLVER_DIVERGED`, TV-G08-001, -N1, -N2 |
| Packet status | Revision 0.1 **PROPOSED** (Claude, 2026-12-09). Not approved. Row 5 of `tasks/S3-entry/S3_PLAN_AND_PACKET.md`; S3-Q4 (DR-014) built to the recommended option "approve"; every open choice stays PROPOSED (`DECISIONS.md` T-01…, DR-069) |
| Branch | `task/S3-THERM`, stacked on `task/S3-LOSS` (5bdede3) |
| Author / reviewer / approver | Claude / independent Claude agent (DR-061) / Owner |
| Sources | Rev 3.0 G-08 (items 1–13, network equations), D.14.2 (SG-ET map, convergence trace), D.6 (fixed point with relaxation, convergence criterion, spectral radius, Broyden fallback, failure states NOT_CONVERGED / DIVERGED), D.3.1 (`coupling: SG-ET` on an input), D.3.2 (solver requirements, convergence criteria), D.4 (per-context status: NOT_CONVERGED), D.11.2 (SCC → SolverGroup when every member declares the coupling, else DEPENDENCY_CYCLE), D.11.3 (group execution, status propagation: NOT_CONVERGED → ERROR downstream); S_roadmap S.3 "S3" (SG convergence negative tests); register DR-014, OI-071 (S1 T2-08 / N-09: "the junction-temperature limit is UNKNOWN wherever it depends on PF or Tj"); worksheets `electrothermal_solve`, TV-G08-001, -N1, -N2; tasks/S3-LOSS (T_j seam, loss outputs), tasks/S3-COMP (FIXTURE thermal facts) |

## 0. Review contract

As `tasks/README.md` (EWO §8.3). Independent review findings `PR-S3THERM-nnn`; author self-findings `CL-S3THERM-nnn`.

## 1. Scope

| In | Out (where it goes) |
|---|---|
| Planner: `declared_group` turns a cycle into a SOLVER_GROUP step when every member declares the same coupling (D.3.1 `coupling` on an input or output) and exactly one member defines the group's solver policy; any other cycle stays DEPENDENCY_CYCLE | Nested or overlapping groups |
| Runner (MM-06.04): per context, fixed point x ← x + ω(Φ(x) − x) on the declared unknowns, convergence ‖Φ(x) − x‖∞ ≤ τ_abs + τ_rel‖x‖∞, residual history, switch to Broyden after k_fp iterations without residual decrease (recorded), SOLVER_NOT_CONVERGED at the budget, SOLVER_DIVERGED on non-finite values or a growing Broyden residual; a member status (OUT_OF_MODEL_RANGE without value, MISSING_COMPONENT_DATA, UNKNOWN) ends that context with that status | Transient thermal (G-13 Foster/Cauer, ODE) |
| Convergence record (group, members, unknowns, policy, per context: status, iterations, method, switch, residual history) in the hashed output document and the evidence; rebuilt by the integrity check; reproduced by replay | A new table (the record rides in the content-addressed evidence; no migration) |
| `thermal.foster_network` 1.0.0 (G-08): steady-state network T_h = T_amb + R_th,ha Σ P_pos, T_c = T_h + R_th,ch (P_T + P_D), T_j,T = T_c + R_th,jc,T P_T, T_j,D = T_c + R_th,jc,D P_D per position; solver policy of SG-ET from G-08 item 8 (ω 0.7, 0.01 K, 100 iterations, Broyden fallback); coupled loss method versions 1.1.0 (same frozen kernels) | Heatsink design, T_h limit rule (no heatsink data), `rules.derating` package |
| T_j limit (G-08 item 9; N-09 second half, OI-071): T_j ≤ T_j,max − derating margin per switch position, transistor and diode, each operating point; UNKNOWN where T_j depends on an unknown PF | Derating margin from a published rules package (entered stage value here, as k_v in S3-COMP C-12) |
| Packages: `params.core` 1.6.0 (definitions only), `methods.losses` 1.1.0, `methods.thermal` 1.0.0, `topo.inverters` 2.11.0 | Discrete diodes, unequal heatsinks |

## 2. Acceptance criteria

1. A cycle whose members all declare the coupling SG-ET and one of which defines the solver policy is planned as one SOLVER_GROUP step (plan document `step_kind`, `group_id`); a cycle with a member that does not declare it is still refused with DEPENDENCY_CYCLE and nothing is written.
2. Runner per D.6: relaxation, convergence criterion, residual history, Broyden fallback after k_fp non-decreasing iterations (recorded), SOLVER_NOT_CONVERGED at the budget, SOLVER_DIVERGED on divergence; per-context status (one context's failure never hides another's convergence, D.4).
3. TV-G08-001 through a real API run on the reference inverter with the FIXTURE IGBT module, 100 kW, PF 0.95, 750 V, 16 kHz, T_amb 40 °C, R_th,ha 0.015 K/W: CONVERGED in 11 iterations, T_j,T 118.3 °C, T_j,D 101.4 °C, T_h 76.8 °C, P_T 325.4 W; the residual history follows D.14.2 (30.92, 13.40, 5.83 … K).
4. TV-G08-N1: the FIXTURE strong-temperature-coefficient device with R_th,ha 0.25 K/W does not give a temperature: OUT_OF_MODEL_RANGE (curve range left) or SOLVER_DIVERGED, residual history recorded, assessment not FEASIBLE.
5. TV-G08-N2: an iteration budget of 3 gives SOLVER_NOT_CONVERGED, values withheld, assessment INCOMPLETE.
6. T_j is DERIVED by the group when the thermal analysis is resolved (the group output replaces an entered value, with a finding); an entered ASSUMED T_j still drives the loss methods when no group is resolved.
7. The convergence record is in the evidence and in the output hash; replay of a frozen revision reproduces it (REPRODUCED); a changed group output row is an integrity failure.
8. Older runs (plan format 1 and 2 without groups) replay unchanged; no existing package file changes.
9. T_j limit: PASS with margin at the converged T_j; FAIL when the margin is too small; UNKNOWN (never PASS/FAIL) when PF is unknown (N-09); ERROR / INCOMPLETE when the group did not converge.
10. The thermal kernel has SRC (D.14.2) and DERIVED vectors; the package loader runs them; coupling and solver-policy fields are checked at load.
11. `PEEP_REQUIRE_DB=1 pytest -q`, ruff (CI scope), OpenAPI check pass.
12. RESULT report with checklist, self-check and mutation check; independent review (not the author's step).

## 3. Risks

| Risk | Mitigation |
|---|---|
| Plan hash of existing runs changes | Groups add `step_kind`/`group_id` only to group rows; the output document gains `solver_groups` only when a group ran |
| Iteration cost (kernels re-run each iteration) | Kernels vectorised over contexts; ≤ 100 iterations; converged contexts frozen |
| Fallback and divergence thresholds are not in the sources (k_fp, divergence test) | Declared in the manifest's solver policy, PROPOSED (T-04) |
| N1 outcome depends on where the runaway leaves the curve | Test accepts the two statuses G-08 item 10 names for runaway, never a temperature |
