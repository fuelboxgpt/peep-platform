# S4-VAR review r1 — NOT INDEPENDENT (owner answer Q8 a: build and review in the same chat)

Verdict: **ACCEPT_WITH_OBSERVATIONS**

Checked against `TASK_BRIEF.md`, `DECISIONS.md` and `tasks/S4-entry/T2_N1_PROPOSAL.md`:

- NFR-010 / KB-8: the `S4-VAR:` commit adds one file under `src/`, the new kernel, and nothing under `migrations/` or
  `contracts/` (guard test).
- KB-1: the versions S4-VAR builds on keep their bytes (hash test); 1.6.0, 1.11.0 and 2.18.0 only add.
- Counts: worked out by hand from the package JSON and through the API on PostgreSQL, both equal T2-A (22, 144,
  12 + 36, 126, 18, 20) and T2-B (16, 102, 9 + 24, 90, 12, 14).
- KB-5 / AC-4: every PROHIBITED row breaks an interlock and every other state keeps all of them, by hand and through
  the production check and the switching route; every declared transition is legal.
- TC-04 on the active NPC covers all 18 positions (S5/S6 included) at 400 + 40 + 50 = 490 V; the T-type method gives
  850 V outer and 490 V inner, worked out by hand.
- KB-5 / AC-7: the new kernel imports only the standard library and its hash is in the manifest; the reused kernels
  and vectors are byte-equal to `methods.npc` 1.0.0.

Observations (owner notes in `DECISIONS.md`): S4VAR-N-01 PROHIBITED rows (OI-180); N-02 T-type TC-04 answered option 1
(OI-178); N-03 active clamps by label (OI-179); N-04 O_UL one branch per direction; N-05 T-type hazard names.
