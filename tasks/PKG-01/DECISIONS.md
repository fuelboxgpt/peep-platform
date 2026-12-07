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

## Open for the owner (asked with the PR)

* **N-110** `GET /api/v1/packages` — a NEW route (not in N.2). Status: PROPOSED until the owner approves it.
* The design-level FIXTURE flag arrives with UI-01 (see `TASK_PACKET.md`, Out of scope).
