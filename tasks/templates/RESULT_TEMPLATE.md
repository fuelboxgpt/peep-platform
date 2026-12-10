# Result report — <TASK ID> — round <n>

Fields follow the EWO author-report contract (EWO design §8.2).

| Field | Value |
|---|---|
| Task ID | |
| Round | |
| Branch / head commit | |
| status | COMPLETED / PARTIAL / BLOCKED |
| CI result on head commit | link or pasted summary |

## summary

## files_changed_claimed

| Path | Change |
|---|---|

## acceptance_criteria

| AC | Met? | Evidence (file / section / test) |
|---|---|---|

## finding_responses

| Finding ID | Response (ACCEPTED / REJECTED / DEFERRED) | Justification | Action / commit |
|---|---|---|

## Pre-hand-over checks (mandatory before the task goes to the reviewer; DR-074)

### Owner decisions

Every row of the brief's "Owner decisions" table was answered on a question card before building: date and where
recorded (`DECISIONS.md`). Rows added while building (N-xx) are listed under human_decisions_required.

### Known bug types — shared tests

| KB | Shared test (file::name) | Failed or skipped before the code? | Passes now? | Planted defect of this type | KILLED? |
|---|---|---|---|---|---|

### Probes run (P1…P8, `tasks/README.md`)

| Probe type | What was tried, through which public path | Real output | Defect found → test added |
|---|---|---|---|

### Planted-bug check

At least one defect per known bug type and five more in the changed code, each alone in a fresh copy.

| # | Defect planted (one line) | Tests run | KILLED / SURVIVED | First failing test, or why it cannot be caught |
|---|---|---|---|---|

### Final runs (quoted)

Full suite once on the head commit, `ruff`, openapi check, register duplicates, migration chain.

## verification_performed

| Kind (NONE / STATIC_REVIEW / UNIT_TEST_RUN / CALCULATION / BUILD) | What | Evidence reference |
|---|---|---|

Only what was actually executed is listed.

## assumptions

## open_questions

## human_decisions_required

| ID | Decision (created or directly required by this task only) | Options | Recommendation | Blocking for |
|---|---|---|---|---|
