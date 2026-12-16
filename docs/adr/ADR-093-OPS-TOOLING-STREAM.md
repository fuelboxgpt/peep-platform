# ADR-093 — Cross-phase tooling stream: OPS-NNN IDs, merged into main; the dashboard runs from its own worktree

| Field | Value |
|---|---|
| Status | PROPOSED. The owner chose the options of §2 from a question card in chat on 2026-12-17 (§4, quoted); the card said the record stays PROPOSED until the owner approves it. Not APPROVED. |
| Owner | Owner |
| Source / where specified | Owner answers in chat of 2026-12-17 (§4); `tasks/WT-4-DASHBOARD-R4/DECISIONS.md` D-2, P-1, D-5...D-8; ADR-089 (2), §8; ADR-091 §2 B |
| Would amend, once approved | ADR-089 (2) (a work-package ID is tied to a roadmap phase); ADR-091 §2 B rules 1 and 2 (every task branch merges into the phase's integration branch) — for tooling work only |
| Closure gate | Owner approval of this record; then the ID map entry and the first `task/OPS-…` branch |
| Register row | `ADR-093` in `register_data.ADR` |

## 1. Context

The Control Tower dashboard (`tools/orchestrator/`) serves every phase of PEEP. ADR-089 (2) gives a work package an ID
of the form `WP-<phase>-<nnn>-<TOPIC>`, so the dashboard has none; the ID map lists it as `WT-4-DASHBOARD`, phase
`CROSS-PHASE`, work-package ID empty. On 2026-12-16 the owner said (D-2): "Shall have ID but not under PH-05 as it is
applicable for full PEEP, May be a separate branch, task, id, merging directly to main. Suggest a better approach."

Two practical problems follow from the present set-up:

- Tooling merged into the phase branch reaches `main` only when the phase ends (ADR-091 §2 B rule 1).
- The dashboard runs from the main checkout, so it serves whatever branch that checkout is on. Since R4 the page
  chooses the ref its **data** comes from; the **code** no longer has to sit on the branch being worked on.

## 2. Decision (proposed)

1. **A standing stream for tooling that serves every phase**, with its own ID form: `OPS-<nnn>-<TOPIC>`, numbered
   from 001, never reused. The dashboard is `OPS-001-DASHBOARD`. `PH-NN` and `WP-NN-…` keep naming roadmap phases
   and their work packages only (ADR-089 §2a).
2. **Branches** `task/OPS-<nnn>-<TOPIC>[-<round>]` are cut from `main`; the pull request goes into `main`; **the owner
   merges it**, after an independent review (author ≠ reviewer, DR-061) and green CI. Mode A.
   The integration branch takes the change from `main` at its next sync.
3. **Scope of the stream:** files under `tools/` and their tests and records. Never product code under `src/`,
   never `contracts/`.
4. **Records** in `tasks/OPS-<nnn>-<TOPIC>/`. The folders `tasks/WT-4-DASHBOARD*` stay as they are; the ID map lists
   them as aliases. Nothing is renamed.
5. **Transition.** The redesigned dashboard is on `dev/PH-05` (pull requests #87, #89) and not yet on `main`. Until
   `dev/PH-05` is merged into `main`, dashboard work keeps going into `dev/PH-05` (rule 2 cannot be followed from a
   `main` that lacks the code). Rule 2 applies from the first tooling task after that merge.
6. **Where the dashboard runs.** From a worktree of its own, `<parent of the main checkout>\worktrees\control-tower`,
   detached, in which nobody builds. `tools/orchestrator/start.ps1` fetches, picks the ref whose code under
   `tools/orchestrator` is newest (`origin/main` or the highest `origin/dev/PH-NN`), moves that worktree to it and
   starts the server; the data still comes from the main checkout and the ref chosen on the page. The script
   commits, pushes and merges nothing and leaves the main checkout alone. No start at logon.

Not part of this record: the ID map still shows no work-package ID for the dashboard, and `server.py` still accepts
only `WP-…` IDs there. Both change with the approval, not before (no ID is assigned by a PROPOSED record).
ADR-089 §8 still says the tool "creates and removes local task worktrees" (DECISIONS.md P-2); that amendment is open.

## 3. Alternatives considered

- OPS IDs, but tooling keeps merging through the phase branch: no change to the merge rules; tooling still waits for
  the phase end to reach `main`.
- A pseudo-phase (`WP-99-001-DASHBOARD`): reads as a roadmap phase, which ADR-089 §2a reserves.
- Keep running from the main checkout: simple; the tool changes whenever that checkout changes branch.
- A scheduled task that starts the dashboard at logon: not chosen (a system setting on the owner's computer).

## 4. Owner decisions

Question card of 2026-12-17, answers as given:

| No. | Question | Owner answer (verbatim) |
|---|---|---|
| D-5 | How should dashboard (tooling) work be identified and merged from now on? | "OPS stream to main (Recommended)" |
| D-6 | PR #89 is already open against dev/PH-05. Where should it land? | "I am not sure about question and its outcome, PH-05 is not done yet" — not a decision. Pull request #89 was merged into `dev/PH-05` (merge commit `e02beec`) before this record was written, so the question no longer arises; §2 rule 5 covers the time until the phase end. |
| D-7 | Where should the dashboard run from on this computer in the long term? | "Dedicated worktree (Recommended)" |
| D-8 | How should the dashboard be started? | "Start script only (Recommended)" |

Open for the owner: approve this record (then `OPS-001-DASHBOARD` goes into the ID map), or change it.
