# Author response — CL-01/CL-02 packet review round 1

| Field | Value |
|---|---|
| Responds to | `REVIEW_PACKET_codex_r1.md` (commit `eb42c8d`, outcome REWORK_REQUIRED) |
| Author | Claude |
| Packet revision produced | 0.2 |

| Finding | Severity | Response | Justification | Action |
|---|---|---|---|---|
| CX-CL0102-P-001 | MAJOR | ACCEPTED | The template used ACCEPT_WITH_CHANGES, which is not in the EWO contract, and file names differed between packet, README and briefing. | Packet §0 fixes the outcome vocabulary (EWO §8.3), severities, coverage statuses, closure values, ID patterns (`-P-` packet, `-D-` deliverables) and file names. `REVIEW_TEMPLATE.md`, `RESULT_TEMPLATE.md` and `tasks/README.md` aligned. The briefing is a historical message and is not edited; packet §0 governs. |
| CX-CL0102-P-002 | MAJOR | ACCEPTED | Correct. In addition, the packet cited D.6 for three-valued logic; the right section is D.5 (D.6 is numerical solvers). The same wrong citation exists in Rev 3.0 Q.7 ES-1 and S.4 MM-06.05. | IN-06 now lists exact Parts and sections (D.3, D.5, D.7, D.9, D.11, M.5 …); IN-08 gives fixture files and line ranges; IN-09 states that `contracts/` holds no contract files yet (CL-07); IN-10 gives the full v2.3 filename and sections. The Rev 3.0 D.6 erratum is logged for CL-04. |
| CX-CL0102-P-003 | MINOR | ACCEPTED | F-01 is the source finding for the reuse gap. | IN-03 adds the Codex lineage review F-01 (and F-02); objectives and C-AC-02 require a disposition for F-01 and AG-05. |
| CX-CL0102-P-004 | MAJOR | ACCEPTED | Without fixed cases the author would define its own pass condition. | Packet §5.1 defines blocks FX-B1…B3, contexts CTX-1…7 (including UNKNOWN data, inclusive boundary 800.0/800.1 V, function mismatch, composition, invalid manifest) with the expected per-criterion results and recommendation for each, and the recommendation rules. U-AC-08 now requires the tests to assert all of them. |
| CX-CL0102-P-005 | MAJOR | ACCEPTED | Generated registers, build fixes and evidence were outside the allowed paths. | §4 adds generated outputs (marked generated, never hand-edited), build scripts (only for path fixes, reported), fixture file and `evidence/`. Build outputs stay git-ignored and are delivered to the owner by attachment. C-AC-04 names the commands and defines the page-count and diagram checks. |
| CX-CL0102-P-006 | MAJOR | ACCEPTED | Residency was mentioned without a bounded decision. | New owner decision OD-RES-1 with three options, implications and a recommendation (`DECISIONS.md`); V-AC-07 states the fallback if it stays open (no residency assumed; location configurable). |
| CX-CL0102-P-007 | MINOR | ACCEPTED | "Every human decision" conflicted with §7. | C-AC-05 limited to decisions created or directly required by CL-01/CL-02; upstream blockers listed by reference. |

## Owner decisions recorded since round 1

On 2026-12-05 the owner accepted all recommendations (OD-A, OD-B, OD-C, OD-E, PROC-1) in the Claude chat; PROC-1 uses the OD-EWO-LITE-01 wording proposed by Codex. Transcribed into `DECISIONS.md` and packet §6. OD-RES-1 and PKT-1 remain open.

## Request

Owner: decide OD-RES-1 and PKT-1 (approve packet rev 0.2). Reviewer: an optional verification pass on rev 0.2 (round 2) if the owner asks for one.
