# Task brief — <TASK ID> — <short title>

| Field | Value |
|---|---|
| Stage | S<n> |
| Branch | `task/<ID>` (from `main` at <commit>, or stacked on `task/<previous>`) |
| Written by | stage-planner (Fable) or the lead, date |
| Built by / reviewed by | builder (Opus) / task-reviewer (Opus), each in its own chat or agent |
| Register ID ranges | DR-…; OI-…; RC-…; migration … (reserved for this task only) |
| Brief status | DRAFT / OWNER DECISIONS ANSWERED (date) — the builder starts only at the second |

## 1. Scope

What is built, in plain words, and what is not. Source clauses quoted by section (Rev 3.0 / contracts).

## 2. Acceptance criteria

| AC | Criterion (testable) | Source |
|---|---|---|

## 3. Owner decisions — asked as one question card BEFORE the task is built

Every choice only the owner can make. Each row is one card question: plain words, no ID codes in the question text,
2–4 options with the recommended one first, and what each option changes. The answers are copied into
`tasks/<ID>/DECISIONS.md` ("Owner answer" column) before any code is written.

| Q | Question in plain words | Options (recommended first) | Impact of each | Owner answer (date) |
|---|---|---|---|---|

## 4. Known bug types — one shared test each

Defect classes this change is likely to have: from earlier review findings and surviving planted defects in the same
area, and from the sources. The shared test is written by the builder **before** the code (it must fail or skip first),
goes through the real public path (service, database or API, not a helper called by hand), and is run by the builder's
pre-hand-over check and by the reviewer. A planted defect of the type must make it fail.

| KB | Bug type (plain words) | Where it was seen before | Shared test (file::name) | Public path | What it asserts |
|---|---|---|---|---|---|
| KB-1 | | | | | |

## 5. Probe types that apply

Which of P1…P8 (`tasks/README.md`) the builder and reviewer must run for this task, with any task-specific inputs.

## 6. Out of scope / deferred in writing
