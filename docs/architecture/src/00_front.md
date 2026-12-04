---
title: "PEEP — Power Electronics Engineering Platform"
subtitle: "Architecture and Detailed Design Master — Revision 3.0 (Reconstruction)"
author: "Chief Architect, PEEP"
date: "29 November 2026"
lang: en-GB
---

# Document control {.unnumbered}

| Field | Value |
|---|---|
| Document ID | PEEP-ARCH-MASTER-003 |
| Revision | 3.0 — complete architecture reconstruction |
| Supersedes | PEEP Complete Architecture and Implementation Design Master v2.3 (PEEP-ARCH-SPEC-WP01-WP15) as the human-readable design baseline, subject to approval |
| Status | **DRAFT FOR ARCHITECTURE REVIEW. Every decision in this document is PROPOSED unless a cited source records an approval. No source document records an approval.** |
| Implementation status | None. No software, schema, adapter, model library, schematic, BOM, firmware, PCB or hardware described here exists or has been verified |
| Reference product | PEEP-INV-001, provisional baseline revision 0.3 (100 kW, three-phase, 415 V AC, battery-backed). Used as a validation fixture, not as platform identity |
| Companion deliverables | Diagram sources (Mermaid/Graphviz/Python), executable calculation worksheets with 36 automated checks, requirement traceability matrix, architecture decision register, open issues register (spreadsheets) |
| Classification | Engineering working document. Design decisions require review and approval by the named owners |

## Revision history {.unnumbered}

| Revision | Date | Description |
|---|---|---|
| 1.0 | 29-Nov-2026 | v1.0 master: WP1–WP8 consolidated architecture |
| 1.1–2.3 | 29-Nov-2026 | WP9–WP15 appended (firmware, V&V, integration, DDIS, contract pack, executable specs, complete-platform scope) |
| AIB 1.1 | 29-Nov-2026 | Architecture Integration Baseline Rev 1.1 (separate document): ownership, binding, lifecycle, lockfile, constraints |
| CP | 29-Nov-2026 | Architecture Decision Closure Pack for OD-01, OD-03, OD-05, OD-14 (PROPOSED) |
| S1 0.2 | 29-Nov-2026 | S1 Implementation Readiness and Execution Specification Rev 0.2 (PROPOSED) |
| **3.0** | **29-Nov-2026** | **This document. Reconstructs the architecture from all six sources; adds the Method/Model Package framework, full engineering-method specifications, first-class BOM, schematic, MCU/DSP and firmware domains, physical database design, contracts, workflows, cross-domain change impact, roadmap and governance registers. Retains every valid prior decision with traceability (Appendix A).** |
| 3.1-delta (draft) | 05-Dec-2026 | Task CL-01-02, branch `task/CL-01-02`. Adds Part U (intelligent engineering reuse library, MOD-19, DR-034…DR-038) and Part V (tenancy, identity, Windows-local-to-cloud deployment, DR-039…DR-044), with draft domain schemas and an executable applicability example. Owner directions OD-A, OD-B, OD-C, OD-E and OD-RES-1 ACCEPTED on 2026-12-05; all detailed design PROPOSED. Rev 3.0 Parts A–T are not rewritten; their required changes are listed in V.12 and the task records |

## Approval record {.unnumbered}

| Role | Name | Decision | Date | Signature |
|---|---|---|---|---|
| Architecture owner | | | | |
| WP2 platform architect | | | | |
| WP3 parameter owner | | | | |
| WP4A topology owner | | | | |
| WP5 calculation owner | | | | |
| Power-electronics domain owner | | | | |
| Firmware owner | | | | |
| Electrical design / EDA owner | | | | |
| Quality / release owner | | | | |
| Product owner (PEEP-INV-001) | | | | |

# How to read this document {.unnumbered}

**Structure.** Parts A–T follow the order requested in the reconstruction assignment. Parts U and V are Rev 3.1 delta Parts (reuse library; tenancy and deployment), added by task CL-01-02 without rewriting A–T. Part A defines the product and the platform. Parts B–D explain the conceptual model and system architecture. Parts E–L specify the engineering domains in detail: parameters, topology, methods, components and BOM, schematic, firmware, PCB and simulation. Parts M–O give the data, contract and workflow layers. Parts P–T cover traceability, security, operations, the roadmap and governance. The appendices hold the source reconciliation register, the engineering worksheet results, the glossary and the source index.

**Statement labels.** Every normative statement carries, explicitly or by section heading, one of these labels. They follow the source-reconciliation vocabulary required by the assignment.

| Label | Meaning |
|---|---|
| APPROVED | A source records approval by the named authority. **No item in the six sources meets this test; the label is therefore unused in Revision 3.0.** |
| ACCEPTED | Stated consistently by every source that addresses it and not contested (for example "PEEP is product-family agnostic"). It still requires formal approval, but no reconciliation is needed |
| PROPOSED | A recommendation that awaits approval, whether from a source document or new in Revision 3.0 |
| REJECTED | An alternative considered and not recommended, with a reason |
| SUPERSEDED | A source statement replaced by a later source or by this revision, with a reason |
| TBD | Not established. It has an owner, an impact and a closure gate (Part T) |
| CONFLICT | Sources disagree. The conflict is described, a resolution is PROPOSED, and the conflict stays open until approved |
| FIXTURE | A test-data value used only to exercise a method or an acceptance test; it is never product data |

**Normative language** (retained from v2.3 §12.1): MUST is mandatory for a conforming implementation; SHOULD is recommended, and a deviation needs a recorded rationale; MAY is optional. A conflict between prose, diagram, schema and test is a design defect, raised as a discrepancy and resolved through change control (v2.3 §12.1, §13.17), never by silent precedence.

**Identifier schemes used in this document.**

| Prefix | Object | Example |
|---|---|---|
| PR-, FR-, NFR- | Platform requirements (product, functional, non-functional) | FR-BOM-004 |
| MOD-nn / MM-nn.mm | Module / micro-module | MOD-06 / MM-06.03 |
| E- | Canonical entity | E-PARAMETER-INSTANCE |
| G-nn | Engineering method family | G-07 semiconductor losses |
| I-n | Cross-module interface (I-1…I-10 from AIB 1.1; I-11…I-22 new) | I-14 |
| EV- | Domain event | EV-ParameterValuesChanged.v1 |
| DR-nnn | Decision register entry (ADR) | DR-014 |
| OI-nnn | Open issue / unresolved assumption | OI-031 |
| RK-nn | Risk | RK-07 |
| AT-, TV- | Acceptance test / test vector | TV-G07-001 |
| RC-nnn | Source reconciliation row (Appendix A) | RC-042 |

**Source citation form.** v2.3 §x.y = Master v2.3; AIB §x = Architecture Integration Baseline Rev 1.1; CP §x = Closure Pack; WP4A §x; S1 §x = S1 Specification Rev 0.2; REV §x = Independent Review.

**Diagram index.** Diagrams D01–D29 are embedded where they are discussed. Their editable sources (`.mmd`, `.dot`, `plots.py`) ship with this document. Each diagram states its viewpoint, and a legend appears where shapes or colours carry meaning.
