# Review — <TASK ID> — <PACKET or DELIVERABLES> — round <n>

| Field | Value |
|---|---|
| Reviewer | ~~ChatGPT / Codex (model and date)~~ Independent Claude agent, no part in the authoring (task review: `task-reviewer`, Opus; stage review: `stage-reviewer`, Fable; DR-061, DR-074), and date |
| Reviewed branch / commit | |
| Inputs read | the change set (`git diff main...task/<ID>`), every changed file, and each file the changes touch with the reason (e.g. "caller of `runs.assess`"); the task brief and its cited source sections. Nothing else, unless named here with the reason |
| Outcome | ACCEPT / ACCEPT_WITH_OBSERVATIONS / REWORK_REQUIRED / HUMAN_DECISION_REQUIRED / INCONCLUSIVE (EWO design §8.3) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite once (`tasks/README.md`) | |
| 2 | `ruff check src tests migrations tools` | |
| 3 | `python -m peep.api.openapi --check` | |
| 4 | register IDs: duplicates | |
| 5 | migration chain, one head | |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|

A shared test that does not catch its own bug type is a MAJOR finding.

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|

## Planted defects (reviewer's own, at least 10; stage review at least 20)

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|

## Author's pre-hand-over check re-run

Three entries of the author's probe or planted-bug tables, chosen by the reviewer, re-run. A claim that does not
reproduce is a finding.

| Author entry | Re-run result | Reproduces? |
|---|---|---|

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-<task>-001 | CRITICAL / MAJOR / MINOR / OBSERVATION | file §section | | | | | NEW / STILL_OPEN / VERIFIED_CLOSED |

Severity: CRITICAL = acceptance criterion failed or engineering error; MAJOR = material gap or inconsistency; MINOR = local defect; OBSERVATION = no change required. ACCEPT or ACCEPT_WITH_OBSERVATIONS with an open CRITICAL or MAJOR finding counts as REWORK_REQUIRED. A surviving planted defect that a test should catch is at least MINOR.

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|

## Validation-claims check

Did the deliverable claim tests, simulation or physical validation without evidence?

## Items the reviewer could not verify

## Decisions the reviewer believes need the owner

In plain words, with options (recommended first) and the impact of each, ready to be put on a question card.
