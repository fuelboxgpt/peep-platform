# ADR-107 — BOM alternates, lifecycle events, waivers and sourcing snapshots (S6-BOM)

| Field | Value |
|---|---|
| Status | PROPOSED (builder choices N-05, N-07, N-08, N-09) |
| Owner | Owner |
| Source | `tasks/S6-BOM/DECISIONS.md`; architecture Rev 3.0 Part H (H.7, H.9, MM-08.03 ... MM-08.06) |
| Closure gate | Merge of task/S6-BOM into dev/S6 |
| Register row | `ADR-107`; open items `OI-251` ... `OI-255` |

## 1. Decision
1. An AI actor may only propose an alternate (record `bom.alternate_proposal`). A person adds the alternate (status
   UNAPPROVED) and approves it with five impact statements (electrical, thermal, mechanical, firmware, compliance); the
   approval is an insert-only record whose approver kind is USER (database check).
2. `comp.lifecycle_event` is insert-only (PRODUCTION, NRND, LAST_TIME_BUY, OBSOLETE, effective date). No event means
   UNKNOWN (a warning). OBSOLETE blocks release unless a person records a waiver (insert-only record).
3. A sourcing snapshot is imported from CSV text, time-stamped, labelled FIXTURE or real, never replaced; the source
   hash is stored. The unit price is that of the highest quantity break not above the quantity; below the lowest break
   the line is unpriced. A cost delta between two designs is split into design change and price change.
4. A part change in a diff carries an impact query that reuses the analysis preview for read-through definitions;
   schematic, PCB, firmware and test impact are named as not covered until those artefacts exist.

## 2. Open points
Independent approver in Mode B (OI-251), waiver end date (OI-252), supplier feeds (OI-253), BOM web page (OI-254),
upload from S6-INTEG (OI-255).
