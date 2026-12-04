# Owner decisions — CL-01 and CL-02

Only the owner edits the decision and date columns. The author may transcribe a decision the owner gave in chat, citing the date and channel. A decision is not in force until it is recorded here (and, for architecture decisions, in `docs/architecture/registers/register_data.py`).

## Before authoring

| ID | Decision | Recommendation | Owner decision | Date | Channel / notes |
|---|---|---|---|---|---|
| OD-A | Architect the reuse library now? | Yes: block contract in S0, prototype in S2–S3 | Accepted recommendation | 2026-12-05 | Claude chat ("Accept all recommendations"); transcribed by Claude |
| OD-B | Tenancy model | Single tenant now, with tenant-ready keys and RLS | Accepted recommendation | 2026-12-05 | as above |
| OD-C | Library scopes | Personal and organisation now; public designed, not built | Accepted recommendation | 2026-12-05 | as above |
| OD-E | Windows-local deployment | Containerised stack on a Windows container runtime, prototyped before commitment; feasibility unverified | Accepted recommendation | 2026-12-05 | as above |
| PROC-1 | Bounded GitHub handoff trial (OD-EWO-LITE-01, text below) | Yes | Accepted recommendation | 2026-12-05 | as above |
| OD-RES-1 | Data residency | Option 1 | Option 1 (no residency requirement now; location configurable) | 2026-12-05 | Claude chat; transcribed by Claude |
| PKT-1 | Approve task packet rev 0.3 | Approve | Authoring authorised: "Directly work on git, keep pushing updates. We will get the review done once at the end or at bigger milestones" | 2026-12-05 | Claude chat; transcribed by Claude. Codex round-3 packet review not requested; review deferred to the end of the task |

## OD-EWO-LITE-01 (wording proposed by Codex, 2026-12-05)

- **Title:** Bounded GitHub handoff trial for PEEP tasks CL-01 and CL-02.
- **Scope:** Use the `task/CL-01-02` branch and the task-packet, author-report, review and response records for CL-01 and CL-02 only. Claude authors; Codex reviews; the owner approves decisions and alone merges. All deliverables stay proposed until the owner records approval.
- **Owner amendment (2026-12-05):** review rounds happen at the end of the task or at larger milestones, not per packet revision; the author pushes directly to the task branch.
- **Duration:** From owner approval of the CL-01/CL-02 packet through the owner's merge or closure decision for that branch, with no more than three deliverable-review rounds. Not authorised for later tasks.
- **Exit criteria:** The owner decides to merge or close after CI is green on the final branch head, the result report cites the exact revision and verification evidence, each review finding has a recorded disposition, and the required owner decisions are recorded. Extension to more tasks needs a separate owner decision.
- **Does not change:** the EWO design, runtime, owner-decision register, authorisations, or any EWO phase or gate status. It claims or grants no EWO gate (P1/G1, G0b or other), authorises no real-agent execution beyond the CL-01/CL-02 task instructions, and merges nothing without the owner's approval.

## OD-RES-1 Data residency (from CX-CL0102-P-006)

| Option | Meaning | Implications |
|---|---|---|
| 1 | **No residency requirement now; location configurable.** Architecture makes data location a per-deployment and per-tenant setting; no region is assumed. Revisit before the first cloud deployment or first external customer. | Cheapest; nothing hard-coded; a later requirement is a configuration and hosting choice, not a redesign. |
| 2 | **India-only residency** for all cloud data from the start. | Constrains cloud provider and region choice and backups now; may limit some managed services. |
| 3 | **Per-tenant region selection** designed now. | Highest design and operating cost; justified only with known multi-region customers. |

Recommendation: **option 1** (PROPOSED). Local single-user use (the first deployment) is unaffected by any option.

## After review

| ID | Decision | Recommendation | Owner decision | Date | Channel / notes |
|---|---|---|---|---|---|
| PROC-2 | Accept the out-of-scope dev dependency `jsonschema>=4.20` in `pyproject.toml` (CX-CL0102-D-005) | Accept | **Accepted** | 2026-12-05 | Claude chat ("accept"); transcribed by Claude |
| PKT-2 | Acknowledge packet rev 0.4 amendment (FX-B3 × CTX-4 C2 T → F; outcome unchanged) | Acknowledge | **Acknowledged** | 2026-12-05 | Claude chat ("acknowledge"); transcribed by Claude |
| DOC-1 | Store generated DOCX/PDF masters in the repository | A (per release) / B (per round) | **Neither**: not stored in Git; owner keeps them locally and/or in the claude.ai project | 2026-12-05 | Claude chat ("none"); transcribed by Claude |
| OD-LIB-1…4, OD-TEN-1…4 | Listed in `RESULT_r1.md` | — | Not yet decided; not merge-blocking | — | Open |

With PROC-2 and PKT-2 recorded, no merge-blocking owner decision remains open for CL-01/CL-02. Merging is the owner's action.
