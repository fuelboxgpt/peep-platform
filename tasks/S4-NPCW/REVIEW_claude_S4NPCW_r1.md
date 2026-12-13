# S4-NPCW review r1 — NOT INDEPENDENT (owner answer Q7 a: build and review in the same chat)

Verdict: **ACCEPT_WITH_OBSERVATIONS**

Checked against `TASK_BRIEF.md`, `DECISIONS.md` and the KB list:

- KB-5 / AC-7: six new kernel files only; every shipped kernel still matches its recorded hash; no `src/` file other
  than the new kernels in the `S4-NPCW:` commits (guard test).
- KB-4 (static and DB): T_j rules bound by role CONTROLLED_SWITCH / CLAMP_PATH within the stage; 12 + 12 + 6 results.
- KB-7: numeric vectors from the independent simulation, which imports json and math only and works from switch
  states; the kernel uses the duty formulas.
- KB-1 / KB-2: missing clamp R_th,ch → never FEASIBLE; SVPWM, POD, m > 1, pf 0, f_sw 0 → not OK.
- AC-5: no 2-level topology names a methods.npc 1.1.0 method or `npc.tj_limit_clamp`; a design on 1.1.0 is unchanged.

Observations (owner notes in `DECISIONS.md`): S4NPCW-N-01 operating point computed inside the methods; N-02 DISCRETE
not detectable (OI-167); N-03 TC-06 not instantiable, named as unevaluated like the 2-level TC-06 (OI-168); N-04 E_sw
not split into E_on/E_off; N-05 which analyses are required.
