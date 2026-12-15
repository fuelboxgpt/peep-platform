# S4-TOPO — owner decisions

Asked on one question card before the build (2026-12-12, `tasks/README.md` §"Process from S4" step 2). Questions as written in `TASK_BRIEF.md` §3. Owner pressed "Accept all recommended" on 2026-12-12 20:28 IST.

| Q | Owner answer (2026-12-12) | What is built |
|---|---|---|
| Q1 | **(a)** | diode-clamped NPC only; active NPC and T-type in S4-VAR |
| Q2 | **(a)** | structure of unsourced variants drafted by Claude, PROPOSED, owner approves the drawing before build |
| Q3 | **(a)** | separate small loader-fix task (OI-155, two-pass loading) before S4-TOPO |
| Q4 | **(a)** | two capacitor bank positions (top, bottom) + explicit NP net |
| Q5 | **(a)** | pos.clamp terminals A and K only (114 terminals) |
| Q6 | **(a)** | FIXTURE NPC example design in tests only |
| Q7 | **(a)** | automatic check: change set touches nothing under src/ or migrations/ |
| Q8 | **(a)** | dcl.split offers a DC_BUS_3W and a DC_BUS_2W port; general 3W/2W binding rule recorded as an open issue |

Proposals the builder makes while building (N-xx) are added below and asked on a card at the end of the task.

## Pre-build answers (2026-12-13 21:08 IST)

Asked in the chat after the pre-build check of 13 Dec (four gaps the brief did not cover). Owner answer: "1b 2a 3a 4a".

| # | Question | Owner answer | What is built |
|---|---|---|---|
| 1 | Clamp diodes need a component role the core does not have | **(b)** | one entry `"CLAMP_PATH": frozenset({"DIODE"})` in `src/peep/design_model/assignments.py`, the one named exception to Q7 |
| 2 | Optional NP_SENSE port needs a sensing port type | **(a)** | NP_SENSE left out of 1.0.0; OI-157 |
| 3 | The brief's `git diff base..HEAD` guard breaks after a merge of main | **(a)** | guard over the commits whose subject starts `S4-TOPO:` (as S4LDR-N-01) |
| 4 | Builder and reviewer as separate agents | **(a)** | build and review one after the other in this chat; the review says it is not independent; the full suite runs in CI only |

## Builder proposals (N-xx, for the end-of-task card)

| N | Proposal | Recommended |
|---|---|---|
| S4TOPO-N-01 | Write every one of the ten prohibited gate vectors as its own PROHIBITED state (the loader needs complete vectors), hazard DC_CAPACITOR_SHORT where S1+S3 or S2+S4 are on, otherwise UNEQUAL_VOLTAGE_SHARING | (a) as built |
| S4TOPO-N-02 | topo.inverters 2.15.0 and topo.dclinks 1.2.0 hold only the new topologies, because a topology revision can be published only once (PACKAGE_IMMUTABLE) | (a) as built |
| S4TOPO-N-03 | Slot position class (outer, inner, clamp) written in the slot label, because the schema has no such attribute; OI-159 | (a) as built |

**End-of-task card (owner, 2026-12-14 01:41 IST):** S4TOPO-N-01, N-02 and N-03 **APPROVED**, kept as built.

## Owner answer during the build, recorded at the S4 stage review (2026-12-15)

Recorded by the S4-NPCW-FIX records commit (S4 stage review PR-S4ST-003, owner answer Q-2 a of 2026-12-15); the answer
itself is in `RESULT_r1.md` §5 and was given in the chat.

| # | Question | Owner answer | What is built |
|---|---|---|---|
| 5 | `GET /topologies` listed `cell.halfbridge (topo.cells@1.5.0)` as a system-root type (it is in no slot of the 1.5.0 packages), so the UI root form picked it first | **option 1** (core fix), 2026-12-13 23:49 IST | `list_root_types` in `src/peep/design_model/catalogue.py` excludes a type whose key is a slot child in any package version (+4/−1); the second named core exception to exit criterion 3 besides answer 1 (b); test `tests/db/test_ui01b_api.py::test_topology_list_from_the_loaded_packages_only` |
