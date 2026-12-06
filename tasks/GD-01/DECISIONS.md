# GD-01 — Owner decisions

**Owner decision:** packet approval and answers to Q1–Q7, chosen on question cards in the Claude session on 2026-12-06, answered before 15:21 IST (recorded on task/S2-entry in 77ac217, 15:21:03; on this branch in 707779b). Relayed to the author by the coordinating Claude session; the answer texts below are the card labels as relayed, word for word.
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
| **Q4.** Should structural functions (objects, children, port, net, assigned type, barrier crossing) be part of the comparison? (a) Yes, through a shared in-memory FIXTURE model; (b) No, pure logic and quantities only | Owner approved the recommended option (a) | Structural functions are part of the comparison, through a shared in-memory FIXTURE model |
| **Q5.** Where should spike code and tests live, and does CI install CEL? (a) `spikes/gd01/`, tests in `tests/spikes/gd01/`, CEL as optional extra `spike-gd01`, with a CI step that installs it and runs the spike tests; (b) the same, but spike tests skipped in CI; (c) a separate branch never merged | "Spike folder on main, winner seeds S2 (Recommended)" (one card for Q5 and Q7) | `spikes/gd01/`; spike tests run in CI with CEL as optional extra `spike-gd01` (a CI step installs it and runs the spike tests); production dependencies unchanged |
| **Q7.** What happens to the winning spike? (a) It becomes the starting point of the S2 full evaluator task; (b) it is thrown away and S2 rebuilds | (same card as Q5) | The winner becomes the starting point of the S2 evaluator task |
| **Q6.** Can you supply S1 Rev 0.2 §4.8 and CP §2.6/§2.9 (amendment list V1…, OD01-N1…N4)? (a) Supply the text; (b) proceed with in-repo restatements only, gaps flagged | Owner gave access to the EWO repository (option a) | Corpus built from the original texts in `fuelboxgpt/engineering-workflow-orchestrator`, `projects/PEEP/source/baseline/`: "PEEP — S1 Implementation Readiness and Execution Specification, Rev 0.2.pdf" §4.8 and "PEEP Rev 1.1 — Architecture Decision Closure Pack.pdf" §2.6, §2.9 (plus WP4A §11.4, §12.2–12.3 and AIB Rev 1.1 §12.3, §12.5). Gaps G-1…G-6 closed where the text allows; remaining gaps listed. The PDFs are not committed |

## Numbering (coordinator instruction, not an owner decision)

DR-050 for the ADR; RC-070 onward for reconciliation rows (RC-062 is taken on `task/S2-entry`, CL-04b uses RC-063 onward). The numbers may need renumbering at merge.
