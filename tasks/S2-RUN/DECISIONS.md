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
