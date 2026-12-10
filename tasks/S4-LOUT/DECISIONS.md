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
