# Review — CL-01 and CL-02 — PACKET — round 2

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex, 5 December 2026 |
| Reviewed branch / commit | `task/CL-01-02`, commit `677f3ea`. Packet and response file blobs on the branch ref match this commit; the connected file reader does not expose the branch’s full current HEAD SHA. |
| Inputs read | Round 0 review `REVIEW_PACKET_codex_r1.md`; packet rev 0.2; `RESPONSE_PACKET_r1.md`; branch `tasks/README.md`, `CLAUDE.md`, `README.md`, review/result templates and `DECISIONS.md`; Rev 3.0 Part D and cited worksheet source ranges at `edb905e); EWO `MASTER_INSTRUCTIONS.md`, `CODEX_INSTRUCTIONS.md`, design §8.3, owner requirements, lineage comparison and disagreement register |
| Outcome | **REWORK_REQUIRED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL0102-P-001 | MAJOR | Packet §0; `tasks/README.md`; review/result templates | The EWO review vocabulary, severity/coverage values, finding IDs and artifact paths are now aligned. | Packet §0, README and templates use the EWO §8.3 outcome set, `CX-CL0102-P/D-nnn` patterns, matching closure values, and `REVIEW_PACKET_codex_r<n>.md`. | None for this finding. | CX-CL0102-P-001 | VERIFIED_CLOSED |
| CX-CL0102-P-002 | MAJOR | Packet §3, IN-06–IN-10 | The source list is now substantially exact and corrects the Part D citation. | IN-06 names exact Rev 3.0 files/sections and cites D.5 for three-valued logic; Part D confirms D.6 is numerical solvers. IN-08 gives worksheet paths/ranges, IN-10 gives the full v2.3 path, and IN-09 records the stated absence of existing contract files. | None for this finding. At deliverable review, verify the cited fixture inputs and any claims about the contract-directory contents against the branch. | CX-CL0102-P-002 | VERIFIED_CLOSED |
| CX-CL0102-P-003 | MINOR | Packet §§2–3, C-AC-02 | The prior critical lineage finding now has explicit source and disposition traceability. | IN-03 cites Codex lineage finding F-01; the objective and C-AC-02 require F-01 and AG-05 disposition alongside D-22/G-C1. | None for this finding. | CX-CL0102-P-003 | VERIFIED_CLOSED |
| CX-CL0102-P-004 | MAJOR | Packet §5.1; U-AC-03 and U-AC-08 | The fixed fixtures, contexts, boundaries, missing-data case, and COMPOSE case close the broad testability gap, but the expected-results matrix still does not define an oracle for every criterion in U-AC-03. | U-AC-03 requires results for function, interfaces, ratings, envelope, dependencies, method validity, standards, maturity, and licence/permissions. The §5.1 rows specify only a subset for several cases; for example, FX-B1 × CTX-1 omits dependencies and standards, and CTX-4 specifies function FALSE without an expected interface result. U-AC-08 then requires tests to assert “every expected per-criterion result,” leaving the unlisted criteria without an acceptance oracle. | Complete the §5.1 result matrix for every case and criterion, including an explicit TRUE/FALSE/UNKNOWN result and reason/evidence reference, or an explicit non-applicability rule. Ensure U-AC-08 requires tests for that complete matrix. | CX-CL0102-P-004 | STILL_OPEN |
| CX-CL0102-P-005 | MAJOR | Packet §4; C-AC-01 and C-AC-04 | The allowed-path scope and verification outputs are now reconciled. | Generated register outputs, conditional build-script changes, ignored DOCX/PDF outputs, and `tasks/CL-01-02/evidence/BUILD_EVIDENCE.md` are explicitly addressed. C-AC-01/04 specify commands and build checks. | None for this finding. | CX-CL0102-P-005 | VERIFIED_CLOSED |
| CX-CL0102-P-006 | MAJOR | Packet §§5.3, 6; `DECISIONS.md` | Data residency is now a bounded owner decision, and the architecture has a defined fallback while it remains open. | OD-RES-1 lists three options and implications; V-AC-07 says no policy is assumed and data location remains configurable if the decision stays open. OD-RES-1 and PKT-1 remain open, consistent with packet status PROPOSED. | No packet change required. The owner still needs to decide OD-RES-1 and PKT-1 before the corresponding work proceeds. | CX-CL0102-P-006 | VERIFIED_CLOSED |
| CX-CL0102-P-007 | MINOR | Packet §5.4, C-AC-05 | The result-report decision list is now bounded to this task. | C-AC-05 limits decisions to those created or directly required by CL-01/CL-02 and requires upstream blockers to be listed by reference only. | None for this finding. | CX-CL0102-P-007 | VERIFIED_CLOSED |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| U-AC-01 | MET | Defines a package-based block and prohibits a parallel registry. |
| U-AC-02 | MET | Covers owner-required fields, adaptation points, draft schema, and named fixtures. |
| U-AC-03 | PARTIAL | Criterion set and missing/invalid/boundary behavior are clearer; the fixture oracle is incomplete for some criteria and cases (P-004). |
| U-AC-04 | MET | Recommendation rules, status, evidence, mismatch, alternatives, re-verification, and override are specified. |
| U-AC-05 | MET | Proposed maturity state machine and promotion controls are stated. |
| U-AC-06 | MET | Scope, governance, security and public-library boundary are specified as proposals. |
| U-AC-07 | MET | Integration elements and Rev 3.0 traceability are required. |
| U-AC-08 | PARTIAL | Named runnable cases now exist; tests still lack complete per-criterion expected results (P-004). |
| U-AC-09 | MET | Traceability to owner requirements is explicit. |
| V-AC-01 | MET | OD-B options and comparison dimensions are specified. |
| V-AC-02 | MET | Hierarchy, tenant keys, uniqueness, RLS and entity-registry join are explicit and proposed. |
| V-AC-03 | MET | Local and OIDC identity paths are required. |
| V-AC-04 | MET | Compares deployment options and requires an unverified prototype plan with pass criteria. |
| V-AC-05 | MET | Storage/runtime elements, status, and source trace are required. |
| V-AC-06 | MET | Migration content, hash preservation, identity remapping and exceptions are covered. |
| V-AC-07 | MET | Owner decision and no-assumed-policy fallback are explicit. |
| V-AC-08 | MET | Owner and historical tenancy traceability are named. |
| C-AC-01 | MET | ADR fields and register-generation command are specified; outputs are in scope. |
| C-AC-02 | MET | F-01, AG-05, lineage gaps and historical items are enumerated. |
| C-AC-03 | MET | Fixture labeling and no-invention rule are explicit. |
| C-AC-04 | MET | CI, build command and evidence checks are specified. |
| C-AC-05 | MET | Decision-report scope is bounded. |

## Validation-claims check

No implementation, test run, deployment, engineering-model validation, or physical validation was performed in this packet review. The packet labels its example data as FIXTURE and the proposed maturity as code-verified only, not physically validated. Its listed calculations remain acceptance targets, not results verified by this reviewer.

## Items the reviewer could not verify

- I reviewed the specified packet and response at commit `677f3ea`; their file contents match the `task/CL-01-02` branch ref. The connector did not expose the full branch HEAD SHA.
- I checked Part D’s three-valued-logic and numerical-solver sections and the cited worksheet sources. I did not independently regenerate the proposed 118.28 °C and 82.75 A figures or execute the PEEP test suite.
- I did not inspect every Rev 3.0 source part, enumerate the full `contracts/` tree, or inspect the historical v2.3 PDF itself. These are not needed to assess the remaining P-004 oracle gap, but should be examined during deliverable review.
- The owner’s acceptance of OD-A/B/C/E and PROC-1 is recorded in the branch’s `DECISIONS.md`; the chat statements themselves were not independently retrieved.

## Decisions the reviewer believes need the owner

- PKT-1 (approve packet rev 0.2) remains open.
- OD-RES-1 remains open; the packet’s no-residency-assumption fallback is adequate for authoring a proposed design if the owner leaves it open.
- Do not begin authoring until the owner records PKT-1. The packet remains PROPOSED and this review does not approve it.

## Recommended next action

Complete the per-criterion expected-results matrix for P-004, update the response/packet revision record, and request a focused round 3 packet review. All other round 1 findings are verified closed.
