# Task brief — S4-NP — Three-level DC-link methods: minimum voltage, NPC blocking (TC-04) and neutral-point balance (TC-08)

| Field | Value |
|---|---|
| Stage | S4 (after S4-TOPO) |
| Branch | `task/S4-NP` stacked on `task/S4-TOPO` (or from `main` once S4-TOPO is merged) |
| Written by | the lead acting as stage-planner (Opus), 2026-12-12 — see `tasks/S4-entry/S4_PLAN.md` |
| Built by / reviewed by | builder (Opus) / task-reviewer (Opus), each in its own chat or agent |
| Register ID ranges | DR-078; OI-162…166; RC-162…166; no migration expected |
| Package versions | methods.npc **1.0.0** (new), params.core **1.8.0**; topo.inverters **2.16.0** only if new method bindings on `inv.npc3l.stage` need a new topology version (the builder states which before building) |
| Brief status | **OWNER DECISIONS ANSWERED (2026-12-12)**: all questions option (a), card "Accept all recommended" ; S4-NP is built after S4-TOPO |

## 1. Scope

**Why.** The NPC topology from S4-TOPO has structure but no 3-level engineering checks. S_roadmap §S4 asks for the
"NP-balance method" and "DC_BUS_3W conformance"; F.12 names the 3L methods; F TC table defines TC-04 and TC-08.

**Built** (to the recommended answers of §3):

1. `dc.min_voltage_3l` 1.0.0 (G-04 "3L NPC": "The same relation holds with the phase-leg peak defined against the DC
   midpoint, so V_dc,min is unchanged for the same output") with a frozen kernel; TC-05 bound on `inv.npc3l.stage`.
   Vectors: TV-G04-001/-002 values must hold for 3L (677.69 V SPWM, 586.89 V SVPWM at 415 V).
2. `stress.blocking_npc` 1.0.0 and **TC-04** "NPC blocking: V_block,rated·k_v ≥ max_E(V_dc,hi/2 + ΔV_np) +
   V_overshoot" on CONTROLLED_SWITCH and CLAMP_PATH positions (F TC table). ΔV_np comes from `np.balance_3l` or the
   entered maximum (Q3); V_overshoot as entered today for TC-03 (UNKNOWN never defaulted).
3. `np.balance_3l` 1.0.0 (F.12) and **TC-08** "NPC neutral-point balance: ripple_pp/2 ≤ ΔV_np,max" on port DC_IN (3W),
   severity per Q2. The method's equations come from the source the owner picks in Q1; until then nothing is
   invented: inputs, assumptions, validity domain and vectors are written from that source, and the result report
   carries a "intended to follow" statement unless an independent script (P7) reproduces the vectors.
4. `params.core` 1.8.0: the definitions the methods read and write (ΔV_np,max on DC_IN per Q3, NP ripple output,
   capacitor value per bank from `dcl.split`). No manufacturer data; FIXTURE values only in tests.
5. Method bindings for `inv.npc3l.stage` (DC_LINK_FEASIBILITY, DEVICE_VOLTAGE_STRESS, NP_BALANCE per F.12).
6. First verdict on the S4-TOPO NPC reference design: FEASIBLE with every input entered; INCOMPLETE with the stated
   reason when an input is missing.

**Source clauses** (quoted): F.12 table rows DC_LINK_FEASIBILITY, DEVICE_VOLTAGE_STRESS, NP_BALANCE; F TC table rows
TC-04 and TC-08 ("HARD or SOFT"); G-04 "3L NPC" paragraph; D methods framework (kernel freezing, five result states, as
built in S2-METH / S3-PLAN).

## 2. Acceptance criteria

| AC | Criterion (testable) | Source |
|---|---|---|
| AC-1 | `dc.min_voltage_3l` reproduces TV-G04-001/-002 and refuses an unsupported modulation with MODEL_NOT_APPLICABLE (TV-G04-N1) | G-04 |
| AC-2 | TC-04 evaluates per switch and clamp position over the envelope with V_dc,hi/2 + ΔV_np; a device rated just below the bound fails, just above passes | F TC-04 |
| AC-3 | `np.balance_3l` reproduces the vectors of the Q1 source within the stated tolerance, through the run API | Q1 source |
| AC-4 | TC-08 evaluates on DC_IN (3W) with the Q2 severity; missing ΔV_np,max gives INCOMPLETE with the reason, never a default | F TC-08; CLAUDE.md "UNKNOWN is never defaulted" |
| AC-5 | A 2L design on `dcl.split` is unaffected by the new methods (no TC-04/TC-08 rows) | F.12 (2L column "—" for NP_BALANCE) |
| AC-6 | The NPC reference design reaches FEASIBLE through the public path with every input entered | S4 plan exit item 4 |
| AC-7 | Kernels frozen (one file per version, standard library only) and listed per the Q5 answer; full suite passes once; every shared test fails on its planted defect | kernels `__init__`; DR-074 |

## 3. Owner decisions — asked as one question card BEFORE the task is built

| Q | Question in plain words | Options (recommended first) | Impact of each | Owner answer (date) |
|---|---|---|---|---|
| Q1 | The architecture names the neutral-point balance method but gives no formula. Which source should it follow? | (a) a published analytic model of the neutral-point current and ripple from the NPC literature, which I propose to you by name and you confirm before it is built, marked PROPOSED, with test values checked by an independent script; its modulation scope sets Q6; (b) for now, check an entered ripple value only and add the method once you give a source; (c) you give me the source document | (a) S4 gets a real method now; it is "intended to follow" the paper until checked against simulation (Part L); (b) quickest, but the S4 roadmap item stays open; (c) most certain, waits for you || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q2 | Should the neutral-point balance rule block a design (HARD) or only warn (SOFT)? The architecture allows both | (a) HARD; (b) SOFT | (a) a design over the limit is INFEASIBLE; (b) it stays FEASIBLE with a warning || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q3 | How should the allowed neutral-point voltage deviation be entered? | (a) as a voltage on the DC input of each design, required, with no default; (b) as a percentage of the DC-link voltage | (a) matches the rule's units directly; (b) easier to reuse across voltages, one more conversion to test || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q4 | Which 3-level methods go in this task? | (a) minimum DC voltage, blocking-voltage check and neutral-point balance now; device current waveforms, ripple current and losses in the next task (S4-NPCW); (b) all of them in this task | (a) one reviewable task; (b) one large task, harder to review in one round || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q5 | Method code files live under `src/`. Does adding a new frozen method file count as a "core code change" for the S4 exit test? | (a) no: a new frozen method file is a plugin (the requirement names "method … added as a package or plugin"); the S4 exit check allows new files only in the method-kernels folder; (b) yes: first move method files out of `src/` into the packages folder (a separate task) | (a) no extra work, clear rule for the stage review; (b) cleaner separation, adds a task before S4-NP || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q6 | Which modulation schemes should the 3-level methods cover now? | (a) carrier-based sine modulation with phase-disposition carriers only, others refused as "model not applicable"; (b) also space-vector modulation | (a) matches one well-documented case; (b) more vectors and checks || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |

## 4. Known bug types — one shared test each

File `tests/db/test_s4np_api.py` unless stated; public path = HTTP API through `tests/db/api_support.Stack`.

| KB | Bug type (plain words) | Where it was seen before | Shared test (file::name) | Public path | What it asserts |
|---|---|---|---|---|---|
| KB-1 | A missing input defaulted (e.g. ΔV_np = 0) so a rule passes | S2-ST D-4; S3 L-01 (T_j never defaulted) | `::test_missing_np_limit_gives_incomplete` | run on the NPC design without ΔV_np,max | TC-08 and TC-04 INCOMPLETE with reason; verdict INCOMPLETE |
| KB-2 | Out-of-validity input extrapolated silently | S3-LOSS curves, PR-S2ST range checks | `::test_np_balance_outside_validity_is_out_of_model_range` | run with modulation index / power factor outside the Q1 validity | OUT_OF_MODEL_RANGE, no number used by TC-08 |
| KB-3 | Half-voltage forgotten or doubled in the NPC blocking check | TC-03 vs TC-04 (F TC table) | `::test_tc04_uses_half_dc_plus_np_deviation` | run with a part rated just below / above the bound | fail below, pass above, per position class |
| KB-4 | Rule bound to the wrong port or position role (2L design picks up 3L rules, or clamps skipped) | PR-S3MAG-001 binding; S4-LOUT KB-4 | `::test_3l_rules_bind_only_to_npc_positions` | allocations list on 2L and NPC designs | TC-04 on 12 switches + 6 clamps; none on the 2L design |
| KB-5 | A changed kernel file under an existing version | `test_frozen_kernels_match_every_shipped_manifest` | `tests/contracts/test_s4np_packages.py::test_new_kernels_are_frozen_and_hashed` | package + kernel files | each new kernel hash in its manifest; no existing kernel changed |
| KB-6 | Stale results not marked after a capacitor or limit change | S3-IMP I-rows; OI-152 | `::test_changing_bank_capacitance_stales_np_results_only` | change C_top after a run | NP and TC-08 stale; TC-05 not |
| KB-7 | Vectors pass only because the test re-uses the kernel | CL-07 rule "no conformance claim without outside evidence" | `tests/contracts/test_s4np_vectors.py::test_np_vectors_from_independent_script` | worksheet runner | vectors computed by a script that does not import the kernel |

## 5. Probe types that apply

P1 (each input removed or UNKNOWN; expect UNKNOWN_INPUT per PR-S4LOUT-005), P2 (NaN, negative capacitance, m > 1
for SPWM, unknown modulation), P3 (change C_top, ΔV_np,max, V_dc after a run), P4 (freeze/replay, tamper a result),
P5 (old 2L designs unchanged after methods.npc is published), P6 (wrong tenant, frozen revision, missing If-Match),
P7 (hand re-derivation of one TC-04 and one NP ripple value), P8 (TC-04 + selection on clamp positions; envelope corners;
impact engine).

## 6. Out of scope / deferred in writing

- NPC device current waveforms, DC ripple current 3L, losses at V_dc/2 (S4-NPCW).
- Active NP balancing control (firmware, Part J); NP balancing resistors (S4-TOPO Q4 b only).
- Space-vector modulation unless Q6 b; active NPC / T-type methods (S4-VAR).
- Simulation check of the NP model (Part L) — the method stays "intended to follow" its source until then.
