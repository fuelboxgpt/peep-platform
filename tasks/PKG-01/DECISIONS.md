# PKG-01 — Owner decisions

Times: the git time of the commit that first records this file is the upper bound of the answer time (as in
`tasks/S2-entry/DECISIONS.md`).

## Earlier decision this task carries out

* CL-07b OQ-4 (2026-12-07, `tasks/CL-07b/DECISIONS.md`): **"Install step loads them (Recommended)"** — "The installer
  publishes the packages shipped with PEEP; a command-line tool reloads them after updates. Small task before UI-01."

## 2026-12-07 — question cards in the Claude session

| Question as asked (summary) | Decision (option chosen, word for word) |
|---|---|
| Which task next, now that CL-07b is merged: package loading, or the web UI plan first? | **"Start package loading now (Recommended)"** — "Small task (~half a day): I build it myself (no parallel agents, to save usage), one independent review, then the PR. I draft the web UI plan meanwhile for your approval." |
| The only packages that exist are the S1 packages, partly FIXTURE. Load them as they are? | **"Load them, clearly marked FIXTURE (Recommended)"** — "Each package keeps its FIXTURE label, the API and UI show it, and designs built on them are flagged as using FIXTURE content." |

The first card also approves the task packet (step 4): it described the work and the review plan that
`TASK_PACKET.md` records.

## 2026-12-07 — question cards after the independent review (round 1)

| Question as asked (summary) | Decision (option chosen, word for word) |
|---|---|
| When PEEP starts and a shipped package cannot be loaded (a changed file that kept its version, or a damaged file), what should happen? One rule for every case (finding PR-PKG01-004). | **"Start, but show a warning (Recommended)"** — "PEEP starts with the packages that did load. The health check and the package list say 'packages incomplete', and the web UI shows a warning banner. Nothing is hidden, and you can still open PEEP to fix it." |
| Approve the new read-only list of loaded knowledge packages (`GET /api/v1/packages`, N-110)? | **"Approve N-110 (Recommended)"** — "Recorded as APPROVED in the task's decision record, the route map and the API description." N-110: APPROVED (owner, 2026-12-07). |

Follow-ups: the warning banner and the design-level FIXTURE flag are built in UI-01.
