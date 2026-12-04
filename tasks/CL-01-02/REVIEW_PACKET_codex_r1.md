# Review — CL-01 and CL-02 — PACKET — round 0

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex, 5 December 2026 |
| Reviewed branch / commit | `task/CL-01-02`; current branch HEAD SHA not exposed by the connected file reader |
| Inputs read | EWO `MASTER_INSTRUCTIONS.md`, `CODEX_INSTRUCTIONS.md`, and `ORCHESTRATOR_MVP_DESIGN.md` §8.3; PEEP `tasks/README.md`, `CLAUDE.md`, `README.md`, `tasks/CL-01-02/TASK_PACKET.md`, `tasks/templates/REVIEW_TEMPLATE.md`, and `docs/architecture/src/00_front.md`; `PEEP-REQ-OWNER-001`; the lineage comparison, consolidated assessment, and disagreement register from the EWO repository |
| Verdict | **REWORK_REQUIRED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| CX-CL0102-P-001 | MAJOR | `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; packet §3 | The review contract has conflicting verdicts, finding IDs, and filenames. The branch template lists `ACCEPT_WITH_CHANGES`; EWO’s Codex instructions and §8.3 use `ACCEPT_WITH_OBSERVATIONS`, `HUMAN_DECISION_REQUIRED`, and `INCONCLUSIVE` instead. The README calls for `REVIEW_PACKET_<reviewer>_r<n>.md`, while the packet table names `REVIEW_codex_r<n>.md` and the briefing names `REVIEW_PACKET_codex_r1.md`. The packet’s generic ID form also differs from the requested `CX-CL0102-P-001` form. | These differences affect the review artifact and how findings and outcomes are recorded in the proposed handoff process. | Choose one review schema, outcome vocabulary, ID pattern, and filename. Align the packet, template, README, and EWO-derived contract before owner approval. |
| CX-CL0102-P-002 | MAJOR | Packet §3, IN-05–IN-07; U-AC-01, U-AC-03, U-AC-08 | The input set is not precise or complete enough to support the stated reuse-library work. U-AC-03 relies on Rev 3.0 D.6/K3, while IN-05 lists D.9 but not D.6. U-AC-08 requires examples using Rev 3.0 FIXTURE data but gives no fixture file, IDs, or values. The PEEP repository README identifies `contracts/` as an implementation-authority source, but it is absent from the input list. IN-07 uses an ellipsis in place of the v2.3 file’s exact path. | The acceptance criteria depend on source details that the packet does not identify reproducibly. | List exact Part D.6 and fixture paths/IDs, relevant existing contracts, and the full v2.3 filename and cited sections. Specify the commit for each. |
| CX-CL0102-P-003 | MINOR | Packet §3, IN-02; §5, C-AC-02 | The packet traces the reuse gap to D-22, G-C1 and V-01, but it does not explicitly carry forward Codex’s prior critical finding F-01 or require a disposition for it. | The lineage comparison identifies the intelligent reuse-library gap as F-01; the packet references related lineage items but not F-01. | Add F-01 to the input references and require the result/reconciliation record to map its disposition to D-22 and G-C1. |
| CX-CL0102-P-004 | MAJOR | U-AC-02–04, U-AC-08 | Key reuse acceptance criteria lack fixed examples and expected results. U-AC-03 lists applicable checks and TRUE/FALSE/UNKNOWN outputs, but does not define fixture IDs, boundary cases, missing-data behavior, or expected outcomes. U-AC-08 permits either ADAPT or CREATE for the stretched context and does not specify the inputs and expected result for the COMPOSE example. This leaves substantial room for the author’s implementation to define its own pass condition. | The reuse applicability function is the requirement’s core differentiator; the proposed examples are its only explicit executable check. | Name the fixture cases and contexts, set expected per-criterion results and overall recommendations, and require tests for TRUE/FALSE/UNKNOWN, invalid or missing inputs, and relevant operating-envelope boundaries. Define a concrete COMPOSE case. |
| CX-CL0102-P-005 | MAJOR | Packet §4; C-AC-01 and C-AC-04 | The permitted paths do not cover all required verification outputs. C-AC-01 requires register and XLSX regeneration, and C-AC-04 requires Word/PDF builds, page-count checks, and diagram checks. The allowed-path list does not include generated register files, build configuration, or build outputs, and the packet does not identify the build procedure or where evidence will be recorded. | The task may fail its own acceptance criteria if the required generated artifacts or build evidence need changes outside the listed scope. | Either add the required generated files/build inputs and verification-evidence paths to scope, or explicitly make those checks read-only and state where their outputs and results will be recorded. Name the commands and define what “page count and diagrams checked” means. |
| CX-CL0102-P-006 | MAJOR | Packet §6, OD-B; V-AC-07 | Data residency is called out as an owner decision in V-AC-07, but is absent from the four pre-authoring decisions and has no options, implications, recommendation, owner action, or closure point. The lineage comparison’s OD-B recommendation explicitly says to decide whether residency is a requirement. | Residency can affect tenancy, cloud deployment, and migration choices. “Raised as an explicit owner decision” does not define what the owner is being asked to decide. | Add a bounded residency decision with options and implications, or state that it remains unresolved and constrain the architecture proposal so it does not assume a residency policy. |
| CX-CL0102-P-007 | MINOR | Packet §5, C-AC-05; §7 | “Every human decision” in the result report is broader than this task’s scope, while §7 prohibits resolving other open items. | The acceptance criterion could be read to require decisions about unrelated PEEP issues that the packet expressly excludes. | Limit C-AC-05 to decisions created or directly required by CL-01/CL-02. List upstream blockers by reference without resolving them. |

## Acceptance-criteria check

| AC | Reviewer assessment | Note |
|---|---|---|
| U-AC-01 | PARTIAL | Direction is consistent with reuse of existing packages, but the source-package inputs need to be made exact. |
| U-AC-02 | PARTIAL | Required fields are comprehensive; the two examples and their paths are undefined, and schema scope must remain draft as specified. |
| U-AC-03 | PARTIAL | Criteria are listed, but deterministic expected results and missing/boundary-data rules are not specified. |
| U-AC-04 | PARTIAL | Outcomes and record fields are named; acceptance examples and disposition of UNKNOWN checks need clearer expected behavior. |
| U-AC-05 | MET | Clearly requests a proposed maturity model and prevents AI self-promotion or popularity-based status. |
| U-AC-06 | PARTIAL | Governance areas are broad but identifiable; keep all states and security controls explicitly proposed, not approved. |
| U-AC-07 | PARTIAL | Integration areas are listed; ensure these remain logical proposals and are traceable to exact Rev 3.0 contracts and modules. |
| U-AC-08 | PARTIAL | Executable work is testable in principle, but fixture references and expected COMPOSE/stretched-context results are underspecified. |
| U-AC-09 | MET | Explicitly covers owner requirements §§4.2, 4.3, 5 and 6. |
| V-AC-01 | MET | Requires comparison and a proposed recommendation across the OD-B options. |
| V-AC-02 | PARTIAL | The requested hierarchy and controls are clear; identify the exact entity registry and contract sources and preserve PROPOSED status. |
| V-AC-03 | MET | Requests a common authorization boundary and a local-to-cloud identity path. |
| V-AC-04 | MET | Comparison and prototype plan are required, and unsupported claims about the owner’s PC are prohibited. Treat the container recommendation as unverified until tested. |
| V-AC-05 | PARTIAL | Adapter and service areas are identified, but the proposed PostgreSQL/storage/worker/secret choices need explicit status and traceability rather than being treated as settled. |
| V-AC-06 | MET | Defines migration content, hash preservation, identity remapping, and non-migratable items. |
| V-AC-07 | PARTIAL | Requests an owner decision, but no decision options or closure requirements are given. |
| V-AC-08 | MET | Names both owner requirements and the historical tenancy items to trace. |
| C-AC-01 | PARTIAL | Regeneration is testable, but the output paths and allowed scope conflict. |
| C-AC-02 | MET | Names the required disagreement and lineage rows. Add F-01 traceability as described above. |
| C-AC-03 | MET | Clear constraint against invented manufacturer data or standards values. |
| C-AC-04 | PARTIAL | CI/build checks are named, but scope, commands, evidence location, and the meaning of the manual checks are unspecified. |
| C-AC-05 | PARTIAL | Restrict “every human decision” to the decisions in this task. |

## Items the reviewer could not verify

- I read the packet, task workflow, EWO review contract, owner requirements, lineage comparison, and disagreement register. I did not read all Rev 3.0 Parts B–T, the machine-readable contract files, or the fixture source files; their exact locations should be added to the packet inputs.
- I did not inspect the historical v2.3 PDF itself. The packet’s abbreviated path and the cited lineage material were insufficient to verify those source sections directly.
- The file reader did not expose the current branch HEAD SHA. I did not run CI or code tests; this is a pre-authoring packet review.
- No model, worksheet, deployment, or physical validation was performed or assessed in this round.

## Decisions the reviewer believes need the owner

- The owner must approve the packet before authoring starts, under the branch’s proposed workflow.
- Decide how data residency is handled: a decision now, or an explicitly open constraint on the architecture proposal.
- The lineage recommendation for a containerized Windows-local deployment is a proposal only. The source lineage comparison says owner-PC feasibility is untested; the packet correctly requires a prototype plan and prohibits claiming feasibility without a test.

## Recommended next action

Revise the packet to resolve the major findings, align the review contract and paths, and make the core applicability examples reproducible. Then return the revised packet for review and owner approval before Claude starts authoring.
