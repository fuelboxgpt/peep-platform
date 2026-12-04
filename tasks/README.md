# Task workflow (EWO-lite, trial)

**Status:** PROPOSED by Claude on 2026-12-04 for trial on tasks CL-01 and CL-02. Not an approved replacement for the EWO design (`fuelboxgpt/engineering-workflow-orchestrator`, `orchestration/ORCHESTRATOR_MVP_DESIGN.md`). It reuses EWO's task-packet, author-report and review contracts, and carries them on GitHub instead of a local file watcher.

## Roles

| Role | Who | Authority |
|---|---|---|
| Owner | Parvez | Approves task packets, takes decisions, merges to `main`. The only role that can mark anything APPROVED. |
| Author | Claude | Writes deliverables on the task branch; writes the result report; responds to every review finding. |
| Independent reviewer | ChatGPT / Codex | Reviews the packet before work starts and the deliverables after; writes review records; never edits deliverables. |

## Lifecycle of one task

| Step | Who | Action | Record |
|---|---|---|---|
| 1 | Author | Drafts the task packet on branch `task/<ID>` | `tasks/<ID>/TASK_PACKET.md` |
| 2 | Reviewer | Reviews the packet (scope, inputs, acceptance criteria) | `tasks/<ID>/REVIEW_PACKET_<reviewer>_r<n>.md` |
| 2a | Author | Answers each packet finding | `tasks/<ID>/RESPONSE_PACKET_r<n>.md` |
| 3 | Author | Revises the packet if needed | Packet revision history |
| 4 | Owner | Approves the packet (`Packet status: APPROVED`, name, date) | Packet header |
| 5 | Author | Produces the deliverables on the same branch; runs `pytest -q` | Commits on `task/<ID>` |
| 6 | Author | Writes the result report (claims, not approval) | `tasks/<ID>/RESULT_r<n>.md` |
| 7 | Reviewer | Reviews the deliverables against the acceptance criteria | `tasks/<ID>/REVIEW_<reviewer>_r<n>.md` |
| 8 | Author | Accepts or rejects each finding with justification; corrects | `tasks/<ID>/RESPONSE_r<n>.md`, new commits |
| 9 | — | Steps 6–8 repeat, at most 3 rounds; then the owner decides | — |
| 10 | Owner | Takes the listed decisions | `tasks/<ID>/DECISIONS.md` and the registers |
| 11 | Owner | Merges the branch into `main` (pull request) | Merge commit |

## Rules

- Nothing reaches `main` without the owner's merge.
- Status words: PROPOSED until the owner records APPROVED. An AI review never approves.
- Review contract: outcomes, severities, coverage statuses and closure values follow the EWO design §8.3 (see the task packet §0). Finding IDs: `CX-<task>-P-<nnn>` (packet review), `CX-<task>-D-<nnn>` (deliverable review), `CL-<task>-<nnn>` (author self-findings). Every finding gets a response: ACCEPTED, REJECTED (with justification) or DEFERRED (with owner and gate).
- The reviewer writes only `REVIEW_*` files; the author never edits them.
- CI must be green on the branch before the result report is written.
- Reports are claims. Evidence (files, test output, commit hashes) must be referenced.
- No credentials, tokens or raw agent logs in the repository.
