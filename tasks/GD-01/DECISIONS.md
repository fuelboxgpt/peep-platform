# GD-01 — Owner decisions

**Owner decision:** packet approval and answers to Q1–Q7, chosen on question cards in the Claude session on 2026-12-06, answered before 15:21 IST (recorded on task/S2-entry in 77ac217, 15:21:03; on this branch in 707779b). Relayed to the author by the coordinating Claude session; the answer texts below are the card labels as relayed, word for word, except where an entry is marked as a relayed paraphrase (PR-GD01-014).
**Context:** `TASK_PACKET.md` rev 0.1 (commit `8c77a8c`, branch `task/GD-01`).

## Packet

| Item | Decision |
|---|---|
| GD-01 task packet rev 0.1 | APPROVED (owner, 2026-12-06, question card). Packet revision 0.2 records this approval and the answers below |

## Owner questions

| Question as asked | Answer (word for word) | Effect on the work |
|---|---|---|
| **Q1.** Which CEL library should candidate B use? (a) `cel-python` 0.5.0; (b) `common-expression-language` 0.10.0; (c) `cel-expr-python` 0.1.4; (d) a half-day screening of all three on fixed criteria, then build on one | "Half-day screening of all three (Recommended)" | `spikes/gd01/engine_b/SCREENING.md` screens all three, then B is built on one |
| **Q2.** May candidate B differ from PEEP's truth table where CEL's logic differs (for example `false AND error` = false in CEL, ERROR in PEEP)? (a) No: B must match the fixture exactly, using PEEP functions instead of CEL operators; (b) Yes: measure CEL as-is and accept a semantic change | "Yes, match PEEP exactly (Recommended)" | B uses PEEP's own K3 functions; the B-native gap is reported |
| **Q3.** How should the winner be judged? (a) Must-pass gates (K3 conformance 100 %, no exception escapes, deterministic hashes, zero I/O events), then compare performance, units and maintenance; (b) a weighted score across all seven criteria | "Must-pass gates, then compare (Recommended)" | Gates: 100 % match with the K3 fixture, no exception escapes, identical results on every run, no file/network access; then compare speed, units, upkeep; 100k evaluations/s is a target, not a gate |
| **Q4.** Should structural functions (objects, children, port, net, assigned type, barrier crossing) be part of the comparison? (a) Yes, through a shared in-memory FIXTURE model; (b) No, pure logic and quantities only | Relayed paraphrase (no card label relayed): the owner chose the recommended option (a) | Structural functions are part of the comparison, through a shared in-memory FIXTURE model |
| **Q5.** Where should spike code and tests live, and does CI install CEL? (a) `spikes/gd01/`, tests in `tests/spikes/gd01/`, CEL as optional extra `spike-gd01`, with a CI step that installs it and runs the spike tests; (b) the same, but spike tests skipped in CI; (c) a separate branch never merged | "Spike folder on main, winner seeds S2 (Recommended)" (one card for Q5 and Q7) | `spikes/gd01/`; spike tests run in CI with CEL as optional extra `spike-gd01` (a CI step installs it and runs the spike tests); production dependencies unchanged |
| **Q7.** What happens to the winning spike? (a) It becomes the starting point of the S2 full evaluator task; (b) it is thrown away and S2 rebuilds | (same card as Q5) | The winner becomes the starting point of the S2 evaluator task |
| **Q6.** Can you supply S1 Rev 0.2 §4.8 and CP §2.6/§2.9 (amendment list V1…, OD01-N1…N4)? (a) Supply the text; (b) proceed with in-repo restatements only, gaps flagged | Relayed paraphrase (no card label relayed): the owner gave access to the EWO repository (option a) | Corpus built from the original texts in `fuelboxgpt/engineering-workflow-orchestrator`, `projects/PEEP/source/baseline/`: "PEEP — S1 Implementation Readiness and Execution Specification, Rev 0.2.pdf" §4.8 and "PEEP Rev 1.1 — Architecture Decision Closure Pack.pdf" §2.6, §2.9 (plus WP4A §11.4, §12.2–12.3 and AIB Rev 1.1 §12.3, §12.5). Gaps G-1…G-6 closed where the text allows; remaining gaps listed. The PDFs are not committed |

## Numbering (coordinator instruction, not an owner decision)

DR-050 for the ADR; RC-070 onward for reconciliation rows (RC-062 is taken on `task/S2-entry`, CL-04b uses RC-063 onward). The numbers may need renumbering at merge.

## Owner decisions after the independent review (2026-12-07)

**Owner decision:** question cards in the Claude session on 2026-12-07, relayed by the coordinating Claude session after the independent review (`PREREVIEW_claude_r1.md`, ACCEPT_WITH_OBSERVATIONS). Time: answered before the git time of the commit that first records this section on `task/GD-01` (time rule: the recording commit is the upper bound). The questions are given as relayed; the answers are the card labels and their descriptions, word for word.

| # | Question as asked (relayed) | Answer (word for word) | Effect |
|---|---|---|---|
| 1 | OD-01b engine: which engine runs the neutral AST from S2 on (DR-050, OQ-1)? | "A: PEEP's own evaluator (Recommended)" — "Approve DR-050; it becomes the starting point of the S2 evaluator." | DR-050 APPROVED (owner, 2026-12-07); register DR-050 and OD-01 updated (OD-01 fully decided: OD-01a GA, OD-01b and OD-01c GD); pinned in `tests/contracts/test_registers_in_sync.py`. Gate GD is passed when this branch merges |
| 2 | CP §2.6 human steps: does your Q3 rule replace the CP §2.6 gates, weighted score and human review steps (second-engineer oracle, blind readability review, equal logged budgets, WP4A/WP5 consultation) (OQ-2, RC-071)? | "Yes, my rule replaces them (Recommended)" — "As a one-person firm you hold the WP4A/WP5 roles; the human review steps are dropped for this decision and noted in the record." | RC-071 updated; no human-review steps for OD-01b |
| 3 | TC-04: the rule format cannot select "switches or clamps" in one scope selector (PR-GD01-001). What now? | "Add a role-union selector in S2 (Recommended)" — "A small addition to the rule format in the S2 evaluator task, with TC-04 tested on clamps too." | S2-EVAL item: role-union scope selector; TC-04 vectors extended to clamps |
| 4 | Small items (OQ-3 … OQ-7) | "Settle all in the S2 evaluator task (Recommended)" — "The agent's 13 proposed evaluation conventions (GD01-N-01…N-13); a governing-context field in rule results; an error code for division by zero; margin definitions for relative and set comparisons; speed work toward 100,000 checks/s. Each comes to you as a proposal there." | GD01-N-01…N-13 stay PROPOSED and are S2-EVAL inputs, together with RC-072, G-5, G-3 and the speed work. GD01-N-14 (the TC-03/TC-04 rewrite, added in round 2 after PR-GD01-002) falls under "margin definitions" and is listed with them |
