# S6-BOM decisions

## Owner answers (18 Dec 2026)
| ID | Answer | Effect |
|---|---|---|
| A-66 | S3/S4 carry-overs go to the backlog after S9 | none for this task |
| A-67 | The briefs stand in for the 20-field specs | brief is the spec |
| A-68 | One read-only web page per module, built inside each task | BOM page: see N-09 |
| A-69 | Reference product = 2-level three-phase inverter on FIXTURE data; stages close CONDITIONAL until real data | all test parts are FIXTURE |
| A-71 (card B-3) | DR-023 APPROVED as written: BOM kinds ENGINEERING / PROTOTYPE / RELEASED (AS_BUILT later); effectivity and alternates as the architecture says; CSV export only (no IPC-2581, no ERP) | DR-023 register row set to APPROVED |
| A-74 | Keep plan task names | branch task/S6-BOM |

## New decisions (PROPOSED, for the reviewer and owner)
| ID | Decision | Why |
|---|---|---|
| N-01 | New module role `peep_bom`, schema `bom`; `MODULE_ROLES` gains it | each module owns its schema; BOM is MOD-08 |
| N-02 | BOM tables are registry-less CONTENT tables (tenant trigger + mutability trigger); no `platform.entity_kind` rows | `owner_wp` CHECK has no BOM value |
| N-03 | Validation findings are computed on demand, not stored | they are a pure function of BOM, assignments, lifecycle and waivers; stored copies would go stale |
| N-04 | Every assigned position yields a line, except role CORE_CANDIDATE (OI-101); there is no `bom_required` attribute | none exists in the model |
| N-05 | `PER_PARALLEL_COUNT` takes the assignment multiplicity; a value that is not a whole number >= 1 is refused with BOM_QUANTITY_UNKNOWN (never defaulted) | LS-10 |
| N-06 | PROTOTYPE generation refuses any part that is not APPROVED_FOR_DESIGN (COMPONENT_NOT_APPROVED); RELEASED and AS_BUILT generation is refused (S9-REL / later) | MM-08.01 |
| N-07 | Alternate approval in Mode B checks the author only; the independent-approver rule waits for S9-REL | no second-person gate exists before release |
| N-08 | Lifecycle waiver is insert-only; lifecycle UNKNOWN is a warning, only OBSOLETE blocks release | UNKNOWN is never defaulted, but is not evidence of obsolescence |
| N-09 | Snapshot CSV is sent as JSON text with an optional `upload_ref`; S6-INTEG upload is not in this branch. Web page for the BOM: see RESULT (not built if `npm` cannot verify it) | independence of streams |
| N-10 | Diff cost totals include only lines whose effectivity is T; delta is null when any line is unpriced | no defaulted prices |
| N-11 | Impact for PART_CHANGED reuses analysis preview for read-through definitions; schematic, PCB, firmware, tests are named as not covered | those artefacts do not exist yet |
| N-12 | Manual lines are not pinned in lockfile section D | D pins assignments only |
| N-13 | `bom_line_refdes` and the schematic rules are left to S6-BOMSCH (migration 0040) | brief scope |
