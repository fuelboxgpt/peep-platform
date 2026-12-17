# ADR-094 — One ID per task: branch, folder, pull request and review files; fix IDs after a merge

| Field | Value |
|---|---|
| Status | APPROVED (owner, 2026-12-17, in chat: naming rule A) |
| Owner | Owner |
| Source / where specified | Owner answer of 2026-12-17 (`tasks/PH-05/OWNER-ANSWERS-R1.md` A-43); `tasks/PH-05/SESSION-REPORT-2026-12-17.md` §5, §6 item 1 |
| Amends | ADR-089 §2 (review row: `REV-<WP_ID>-R<N>` widened to `REV-<ID>-R<n>` for every task ID) |
| Closure gate | Merge of this record into `dev/PH-05`; applies to every task whose ID is fixed after the merge |
| Register row | `ADR-094` in `register_data.ADR` |

## 1. Context

During PH-05 one piece of work was known by a wave ID (`WT-1` … `WT-4`), a work-package ID (`WP-05-001-CORE` …), review
round numbers and pull request numbers. Fix branches had no naming rule, and review files sat under two names
(`REV-WT-3-R1` and `REV-WP-05-003-UI-R2`). The dashboard could not tell which rounds belonged to which task
(`tasks/PH-05/SESSION-REPORT-2026-12-17.md` §5).

## 2. Decision (owner's rule A)

1. **One ID per task, fixed before building starts.** The ID follows ADR-089 §2 (`WP-<NN>-<NNN>-<TOPIC>`,
   `PH-<NN>-<…>` task IDs of a phase, `OPS-<NNN>-<TOPIC>` of ADR-093).
2. The same ID names everything of the task:
   - branch `task/<ID>`;
   - records folder `tasks/<ID>/`;
   - pull request title `<ID>: …`;
   - review files `REV-<ID>-R<n>.md` (in `tasks/<ID>/`).
3. **Fix rounds before the merge stay on `task/<ID>`**: no new branch, no new ID; the review rounds count up
   (`R1`, `R2`, …).
4. **A fix after the merge, or a fix asked for by a stage review, gets its own ID** `<PARENT>-FIX<n>`, numbered per
   parent from 1 (example: `PH-05-STAGE-R1-FIX1` for the first fix task from round 1 of the PH-05 stage review). It
   then follows items 2 and 3 under that ID.
5. **Nothing already made is renamed.** Earlier branches and folders (`task/WT-1-CORE`, `tasks/WT-4-DASHBOARD*`, …)
   keep their names as history; the mapping from earlier names to IDs is recorded in `register_data.LEGACY_MAP` and
   the Control Tower ID map.

## 3. Alternatives considered

The owner chose rule A from the options presented in chat on 2026-12-17. The other options are not recorded in the
answer as relayed; nothing is inferred about them here.

## 4. Consequences

- ADR-089 §2's review pattern `^REV-WP-\d{2}-\d{3,}-[A-Z0-9-]+-R\d+$` covers work packages only; under this rule a
  review file of any task is `REV-<ID>-R<n>.md`. A tool or test that checks the narrower pattern must accept the
  wider one before a non-WP task's review is filed under it (not changed by this records-only task).
- The Control Tower ID map (`tools/orchestrator/id_map.json`) already treats `<alias>-FIX<n>` and `REV-<alias>-R<n>`
  as subtasks of the task that owns `<alias>`; a `<PARENT>-FIX<n>` task after a merge is a task of its own under this
  rule. Whether the map lists such tasks separately is left to the next tooling task (ADR-093 scope).
- Rule A applies to `OPS-<NNN>-<TOPIC>` tasks of ADR-093 too: branch `task/<OPS ID>`, folder `tasks/<OPS ID>/`,
  pull request title `<OPS ID>: …`, review files `REV-<OPS ID>-R<n>.md`, fixes after a merge `<OPS ID>-FIX<n>`.
  The dashboard keeps the ID `OPS-001-DASHBOARD` (ADR-093; owner answer A-51, which withdrew A-42).

## 5. Evidence

Owner answer in chat, 2026-12-17, relayed by the coordinating session (recorded as A-43): naming rule A, one ID per
task fixed before building; branch `task/<ID>`, folder `tasks/<ID>`, PR title `<ID>: ...`, review files
`REV-<ID>-R<n>.md`; fix rounds before merge stay on `task/<ID>`; fixes after merge or from a stage review get their
own ID `<PARENT>-FIX<n>` (e.g. `PH-05-STAGE-R1-FIX1`).
