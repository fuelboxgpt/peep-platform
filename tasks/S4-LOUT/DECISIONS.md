# S4-LOUT — owner decisions

Asked on one question card before the build (2026-12-11, `tasks/README.md` §"Process from S4" step 2). Questions as
written in `TASK_BRIEF.md` §3.

| Q | Question | Owner answer (2026-12-11) | What is built |
|---|---|---|---|
| Q1 | One output-inductor position for all three phases, or three positions? | **(a) one position, three phases** | `pos.inductor` in topo.inverters 2.14.0 gets per-phase terminals `A[p]` / `B[p]`; slot `l_out` stays one; methods, rules, selection and component data unchanged; parts-list quantity 3 left to S6 |
| Q2 | Designs on topology 1.12 / 1.13 | **(a) leave them as they are** | no upgrade command; old designs replay as frozen; new designs instantiate 1.14.0 |
| Q3 | Selection rule for structural findings the design has before any part is placed | **(a) keep it as a general rule** | no change in `components/selection.py`; wording naming `l_out` as the reason updated; DR-074 item 5 closed by DR-076 |
| Q4 | When to plan the rest of S4 | **(a) after S4-LOUT is merged**, in its own new chat with `stage-planner` | nothing in this task |

Proposals the builder makes while building (N-xx) are added below and asked on a card at the end of the task.

| N | Proposal (plain words) | Options (recommended first) | Impact | Status |
|---|---|---|---|---|
| S4LOUT-N-01 | In the new package file the inverter stage is listed after the inductor position. The package loader stores the object types in the order of the file and, when it stores the stage's connections, looks up the inductor's connection points; if the stage came first, publishing the package crashed (an unhandled error, although the package checks passed). | (a) list the stage after the types it connects to, in this file only, and record the loader weakness as open issue OI-155 for a later loader task; (b) change the loader in this task to store all types and connection points first | (a) data-only, no change to how any existing package is published; the loader weakness stays until OI-155 is done. (b) fixes the cause now but changes the publication code of every package, outside this task's brief | PROPOSED (builder, 2026-12-11) |
