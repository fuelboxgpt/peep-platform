# Task brief — S4-NPCW-FIX — NPC switching losses at the upper DC voltage; battery k-factor test; S4 round-1 records

| Field | Value |
|---|---|
| Stage | S4, fix task after S4-REVIEW round 1 (`tasks/S4/REVIEW_claude_S4ST_r1.md`, outcome REJECT) |
| Branch | `task/S4-NPCW-FIX` from `main` `0ce6a56` (PR #71) |
| Status | **OWNER DECISIONS ANSWERED** (rows A–B (a), 2026-12-15 ~08:10 IST); Q-1…Q-7 of the stage review answered (a), `tasks/S4/DECISIONS.md` |
| Register ranges | OI-203…209; RC-203…205; no new DR (DR-079 is amended); no migration |
| Sources | `tasks/S4/REVIEW_claude_S4ST_r1.md` PR-S4ST-001, -003, -005, -007, plants 42–43, probe P3, Q-1…Q-7; `tasks/S4/DECISIONS.md`; `docs/adr/DR-079.md`; `tasks/S4-NPCW/DECISIONS.md` S4NPCW-N-01; `tools/packages/build_s4npcw_packages.py`; `src/peep/analysis/methods/kernels/loss_switching_npc3l_v1_0_0.py`; `tools/packages/build_s4bat_packages.py`; `tasks/S4-entry/S4_PLAN.md` §6 |

## 1. Scope

**F1 — NPC commutation voltage (PR-S4ST-001, owner Q-1 a).** Only `loss.switching_npc3l` scales energy by a DC
voltage (`kernels/loss_switching_npc3l_v1_0_0.py:220`, `(0.5·v_dc / V_ref)^k`). Today `v_dc` is bound to
`port.dc_bus.v_dc_lo` for every NPC method (`build_s4npcw_packages.py:153`).
- New frozen kernel file `loss_switching_npc3l_v1_1_0.py`: the modulation index and device currents from `v_dc`
  (V_dc,lo, unchanged), the commutation voltage from a new input `v_dc_comm` bound to `port.dc_bus.v_dc_hi`
  (`(0.5·v_dc_comm / V_ref)^k` for switch and recovery energy). The 1.0.0 kernel stays byte-identical.
- `methods.npc` **1.3.0** = 1.2.0 + `loss.switching_npc3l` **1.1.0** on the new kernel; every other method unchanged.
  Method assumptions say which voltage is used for what (V_dc,lo: m, currents, NP ripple; V_dc,hi: commutation).
- `topo.inverters` **2.20.0** with `inv.npc3l/diode_clamped` revision **1.3.0** = 1.2.0 with SWITCHING_LOSS bound to the
  new method version (DEVICE_LOSS_TOTALS and JUNCTION_TEMPERATURE / SG-ET then follow, so the three HARD T_j rules see
  V_dc,hi). `params.core` unchanged unless a definition is missing (then the next minor version, recorded).
- Packages-only commit (no `src/` file except the new kernel). Older published versions byte-identical (test-guarded).
- Builder: a new `tools/packages/build_s4npcwfix_packages.py` (the S4-NPCW builder is not edited).
- Worksheet: `worksheets/npc3l_losses_check.py` gains a V_dc,hi ≠ V_dc,lo vector (time-domain simulation with the
  commutation at V_dc,hi/2), or a new independent check file; json and math only, no peep import.

**F2 — battery k-factor test (PR-S4ST-007, plant 43).** One API test with three different k values (e.g. `k_temp` 0.9,
`k_age` 0.8, `k_rate` 0.95) and the autonomy worked out by hand in the test; a contract test that each battery method
input is bound to its own definition. Same pattern checked for any other S4 method whose inputs enter only as a product
(list them in `RESULT_r1.md`; add a test where one is missing).

**F3 — records of the stage-review answers (Q-2…Q-7, owner card row B).** Register rows, DR status words and plan
wording as `tasks/S4/DECISIONS.md` lists them: Q-2 criterion 3 and DR-077 item 4 name both core exceptions, the "option
1" row in `tasks/S4-TOPO/DECISIONS.md`, one new OI "component roles as package data" (gate S5 or later); Q-3 the
eighteen "S4 exit" OIs (incl. OI-154) re-gated to S5 planning, G-06 recorded as not complete; Q-4 new OI
"output-inductor drop as a declared method term" (gate S5); Q-5 DR-077/078/080/081/082/084/086/087 → APPROVED with the
PR-S4ST-003/-005 corrections; DR-079 item 2 rewritten for F1 and stays PROPOSED until this PR is merged; Q-6 new OI
"run-engine guard: kernel exception or non-finite output → INVALID_INPUT", gate S5 entry; Q-7 PR-S3ST-011, -013, -014,
PR-S4QC-008 added to OI-195. One records commit (DR-087 records check).

## 2. Acceptance criteria

1. API test, NPC FIXTURE design with V_dc,lo 700 V and V_dc,hi 800 V: SWITCHING_LOSS per position equals a hand-worked
   value written in the test (energy curve at the test current × (0.5·800/V_ref)^k × f_sw), and differs from the same
   design at 700/700 V; the modulation index and conduction losses equal the 700/700 V case.
2. Probe P3 re-run: raising V_dc,hi 800 → 900 V marks the switching, total and thermal results stale and the new run
   changes `p_sw_t_a_s1` and max T_j; raising V_dc,lo changes m and conduction, as before.
3. Review plant 42 (all NPC inputs read `v_dc_hi`) and its mirror (the commutation input reads `v_dc_lo`) are each
   KILLED; plant 43 (battery `k_temp` bound to `k_age`) KILLED.
4. Designs on NPC revision 1.2.0 give the same results as on `main` (replay REPRODUCED); `methods.npc` 1.0.0–1.2.0,
   `topo.inverters` ≤ 2.19.0 and kernel 1.0.0 byte-identical.
5. Worksheet vector at V_dc,hi ≠ V_dc,lo matches the platform within the method tolerance.
6. Full suite green once on the final code commit; ruff, openapi check, register duplicate check, one migration head;
   records commit passes `tests/contracts tests/golden`.

## 3. Owner decisions

| Row | Question | Answer |
|---|---|---|
| Q-1…Q-7 | Stage-review card | (a) all, 2026-12-15 ~07:55 IST (`tasks/S4/DECISIONS.md`) |
| A | Existing NPC designs on revision 1.2.0 | (a) left as they are (replay unchanged); new OI "upgrade a design to a newer topology revision", gate S5; no core code |
| B | Records for Q-2…Q-7 in this PR or a separate one | (a) in this PR, one records-only commit |

Anything new while building → S4NPCWFIX-N-xx rows (PROPOSED); anything that changes an answer → stop and ask.

## 4. Known bug types — one shared test each

| # | Bug type | Shared test (file) |
|---|---|---|
| KB-1 | Commutation voltage read from V_dc,lo (or a fixed V_dc) | `tests/db/test_s4npcwfix_api.py` (hand-worked loss at 700/800 V) |
| KB-2 | Modulation index or currents read from V_dc,hi | same file (m and conduction equal the 700/700 V case) |
| KB-3 | New revision binds only SWITCHING_LOSS; totals/T_j still read the old method | same file (T_j and HARD rule results move with V_dc,hi) |
| KB-4 | An older package version or kernel 1.0.0 changed | `tests/contracts/test_s4npcwfix_packages.py` (byte-identical) |
| KB-5 | Product inputs bound to the wrong definition (battery k factors) | `tests/db/test_s4bat_api.py` + `tests/contracts/test_s4bat_packages.py` |

## 5. Probe types that apply

P3 (input change → stale → rerun), P7 (closed form by hand), replay of a 1.2.0 design, P8 (freeze/replay of a 1.3.0
design). Planted-bug check per `.claude/agents/builder.md`, including plants 42 (and mirror) and 43.

## 6. Out of scope

Losses and thermal for the T-type and active-NPC legs (OI-177); the run-engine guard itself (Q-6, S5 entry); the
OI-195 test-maintenance task; S4-REVIEW round 2 (separate chat after the merge).
