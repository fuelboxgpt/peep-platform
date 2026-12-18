# ADR-107 — BOM alternates, lifecycle events, waivers and sourcing snapshots (S6-BOM)

| Field | Value |
|---|---|
| Status | PROPOSED (builder choices N-05, N-08, N-09, N-14..N-18); owner answers A-79, A-84, A-85, A-86, A-89, A-91, A-92 recorded |
| Owner | Owner |
| Source | `tasks/S6-BOM/DECISIONS.md`; architecture Rev 3.0 Part H (H.7, H.9, MM-08.03 ... MM-08.06) |
| Closure gate | Merge of task/S6-BOM into dev/S6 |
| Register row | `ADR-107`; open items `OI-251` ... `OI-255` |

## 1. Decision
1. An AI actor may only propose an alternate (record `bom.alternate_proposal`). A person adds the alternate (status
   UNAPPROVED) and approves it with five impact statements (electrical, thermal, mechanical, firmware, compliance); the
   approval is an insert-only record whose approver kind is USER (database check). In Mode B the approver holds
   APPROVER, is a person (A-26) and did not add the alternate (A-84; Mode A: anyone). When the main part of a line
   changes, its approved alternates go back to UNAPPROVED and the approval records stay (A-86). An alternate stays
   in a child draft with its approval only if the approval meets the child's mode rule (Mode B: an APPROVER, a person,
   who did not add it; otherwise it is UNAPPROVED in the child, A-91, enforced in the copy and by database triggers);
   waivers and proposals are not copied (records of the parent revision), and a waiver or proposal may be recorded on
   a FROZEN revision. The CSV export starts with a UTF-8 byte-order mark (A-89). A cost of a stale BOM is flagged and
   not complete.
2. `comp.lifecycle_event` is insert-only (PRODUCTION, NRND, LAST_TIME_BUY, OBSOLETE, effective date). No event means
   UNKNOWN (a warning). OBSOLETE blocks release unless a person records a waiver (insert-only record, no end date, A-79); in Mode B only a
   member with APPROVER waives (A-85).
3. A sourcing snapshot is imported from CSV text, time-stamped, labelled FIXTURE or real, never replaced; the source
   hash is stored. The unit price is that of the highest quantity break not above the quantity; below the lowest break
   the line is unpriced. A cost delta between two designs is split into design change and price change.
4. A part change in a diff carries an impact query that reuses the analysis preview for read-through definitions;
   schematic, PCB, firmware and test impact are named as not covered until those artefacts exist.

## 2. Open points
Independent approver in Mode B (OI-251, answered A-84), waiver rules (OI-252, answered A-79, A-85), supplier feeds
(OI-253), BOM web page (OI-254, built), upload from S6-INTEG (OI-255).
