# S2-RUN — owner decisions

Asked by question cards, 2026-12-08 (IST). Answers are the owner's own; every option chosen was the recommended one.

## Plan card

| # | Question | Answer | Recorded as |
|---|---|---|---|
| Q-1 | Approve the plan (TASK_PACKET rev 0.1) as two PRs: (a) requirements + allocations, (b) run, results, assessment, evidence | **Approve, two PRs** | DR-057 item 1 |
| Q-2 | Allocation meanings (proposal; AIB §11 not readable in this session): DIRECT = the requirement's value used as-is by a rule; DERIVED = a method turns it into a requirement on another quantity, which is then checked | **Approve** (correct later if AIB §11 differs) | DR-057 item 2; OI-067 (check against AIB §11) |
| Q-3 | Run results stay in the run record; not written back into the design's parameters in S2 (copying keeps working; write-back with a Q-18 decision later) | **Results in the run only** | DR-057 item 3 |
| Q-4 | Evidence artefact bytes stored in the PEEP database, content-addressed | **In the database** | DR-057 item 4 |

## Checkpoint GE card (S1 Rev 0.2 §9.1)

| # | Question | Answer | Recorded as |
|---|---|---|---|
| GE-1 | Q-12 source of v_dc: lowest DC voltage per operating point entered in S2; v_dc method with the rectifier / DC-source work in S3 | **Entered now, method in S3** | DR-058 item 1 |
| GE-2 | Q-13 method package ID: settled by DR-055/056 — close | **Close** | DR-058 item 2 |
| GE-3 | Q-17 writes during IN_REVIEW: content DRAFT-only; runs, results, assessments, evidence allowed in DRAFT and IN_REVIEW; none on FROZEN except replay | **Accept** | DR-058 item 3 |
| GE-4 | OD-06 runtime pins: decided at S2-REL start | **At S2-REL start** | DR-058 item 4 |

## S2-RUN-a card (NEW items S2R-N-01…13, RESULT_a_r2 §4)

| # | Question | Answer | Recorded as |
|---|---|---|---|
| A-1 | Ownership: WP2 owns requirements, WP5 allocations and rules (S1 plan), or a new requirements module | **Keep as built** | DR-059 item 1 |
| A-2 | Requirement contents and delete behaviour | **Approve** | DR-059 item 2 |
| A-3 | Allocation rules (direct/derived, single value, one requirement per input, one rule per stage, pinned definitions) | **Approve** | DR-059 item 3 |
| A-4 | Records and checks (source references, hash only when present, freeze blocking vs notes, routes, codes) | **Approve** | DR-059 item 4 |

## S2-RUN-b card (NEW items S2RB-N-01…12, RESULT_b_r2 §3–§4)

| # | Question | Answer | Recorded as |
|---|---|---|---|
| B-1 | Ownership of runs (analysis module) and of evidence, files and verdicts (revision module), against S1 plan and packet wording | **Keep as built** | DR-060 item 1 |
| B-2 | How a run works (synchronous, inputs, requirement replaces entered value, methods, rules, no AI-started runs) | **Approve** | DR-060 item 2 |
| B-3 | Verdict rules, evidence file, fidelity, freeze link | **Approve** | DR-060 item 3 |
| B-4 | Recorded gaps (text context keys and float margins, out-of-range values, no quarantine yet) | **Accept** | DR-060 item 4 |
