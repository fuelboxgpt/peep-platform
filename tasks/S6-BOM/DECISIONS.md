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
| A-79 | A lifecycle waiver has no end date; the lifecycle history is insert-only | N-08 stands (OI-252) |
| A-80 | Plan names are IDs in LEGACY_MAP | done by the lead on another branch; nothing here |
| A-84 (18 Dec 2026, replaces A-78; OI-251) | In Mode B (AUTOMOTIVE_ISO26262_ASPICE) an alternate is approved only by a member with the APPROVER role who did not add that alternate; the same independence rule as the other Mode B approvals (reuse the existing code path). Mode A unchanged | replaces N-07; N-14, N-15, N-16 |
| A-85 (18 Dec 2026; PR-S6-BOM-002) | Lifecycle waivers: Mode B only a member with APPROVER; Mode A anyone, as now | N-08 extended; `waive_lifecycle`, database trigger |
| A-86 (18 Dec 2026; PR-S6-BOM-003) | When a line's main part changes (regenerate and MANUAL line part edit), its approved alternates go back to UNAPPROVED (kept, history preserved), so ALTERNATE_UNAPPROVED fires again | `_unapprove_alternates` |
| A-89 (18 Dec 2026) | The BOM CSV export starts with a UTF-8 byte-order mark (Excel) | route `export_bom`; test `test_export_starts_with_a_utf8_byte_order_mark_...` |
| A-91 (18 Dec 2026; PR-S6-BOM-019) | An alternate approval copied into a child draft counts only if it meets the child's mode rule (Mode B: given by an APPROVER, a person, who did not add it, on a record of that alternate); otherwise the alternate is UNAPPROVED in the child. Enforced in the copy and in the database (INSERT and UPDATE trigger) | N-19 |
| A-95 (18 Dec 2026) | N-19 kept as built: the APPROVER role is judged at copy time; approvals by a person who later lost the role lapse in new Mode B drafts | N-19 is APPROVED |
| A-92 (18 Dec 2026) | A member with only APPROVER (no AUTHOR) may approve an alternate in Mode B, for this action only | N-14 is APPROVED |
| A-68 / PR-004 (18 Dec 2026) | The read-only BOM page is built now, in this task | ui/src/pages/Bom.tsx; N-09 page part closed |

## New decisions (PROPOSED, for the reviewer and owner)
| ID | Decision | Why |
|---|---|---|
| N-01 | New module role `peep_bom`, schema `bom`; `MODULE_ROLES` gains it | each module owns its schema; BOM is MOD-08 |
| N-02 | BOM tables are registry-less CONTENT tables (tenant trigger + mutability trigger); no `platform.entity_kind` rows | `owner_wp` CHECK has no BOM value |
| N-03 | Validation findings are computed on demand, not stored | they are a pure function of BOM, assignments, lifecycle and waivers; stored copies would go stale |
| N-04 | Every assigned position yields a line, except role CORE_CANDIDATE (OI-101); there is no `bom_required` attribute | none exists in the model |
| N-05 | `PER_PARALLEL_COUNT` takes the assignment multiplicity; a value that is not a whole number >= 1 is refused with BOM_QUANTITY_UNKNOWN (never defaulted) | LS-10 |
| N-06 | PROTOTYPE generation refuses any part that is not APPROVED_FOR_DESIGN (COMPONENT_NOT_APPROVED); RELEASED and AS_BUILT generation is refused (S9-REL / later) | MM-08.01 |
| N-07 | SUPERSEDED by A-84 (round 2). Was: alternate approval in Mode B checks the author only | the reason given ((b) cannot pass on one account) did not hold: Mode B already needs two or more people (A-22, MODE_B_NEEDS_TWO_MEMBERS) |
| N-08 | Lifecycle waiver is insert-only with no end date (A-79); in Mode B only an APPROVER waives (A-85); lifecycle UNKNOWN is a warning, only OBSOLETE blocks release | UNKNOWN is never defaulted, but is not evidence of obsolescence |
| N-09 | Snapshot CSV is sent as JSON text with an optional `upload_ref`; S6-INTEG upload is not in this branch. The BOM page was built in fix round 1 (A-68) | independence of streams |
| N-10 | Diff cost totals include only lines whose effectivity is T; a line with effectivity F is left out; a line with effectivity U or E is listed in `not_evaluated_a/b`; delta is null when any line is unpriced or not evaluated (complete = false) | no defaulted prices; UNKNOWN is never taken as F (LS-10, PR-S6-BOM-007) |
| N-11 | Impact for PART_CHANGED reuses analysis preview for read-through definitions; schematic, PCB, firmware, tests are named as not covered; `completeness` is PARTIAL whenever `not_covered` is not empty, the preview's own value is `analysis_completeness` | those artefacts do not exist yet; "COMPLETE" read as a claim about the whole impact (PR-S6-BOM-008) |
| N-12 | Manual lines are not pinned in lockfile section D | D pins assignments only |
| N-13 | `bom_line_refdes` and the schematic rules are left to S6-BOMSCH (migration 0040) | brief scope |

## Decisions of fix round 1 (PROPOSED)
| ID | Decision | Why |
|---|---|---|
| N-14 (APPROVED, owner A-92) | Approving an alternate is a Mode B APPROVER act, not an AUTHOR write: `approve_alternate` skips the AUTHOR check of the edit gate (DRAFT, If-Match and AI refusal stay). The adder holds AUTHOR, the approver APPROVER; one member may hold both but never approves what they added | A-84 says "a member with the APPROVER role"; requiring AUTHOR as well would add a rule the owner did not give |
| N-15 | New column `bom.bom_alternate.added_by` (NOT NULL) and two database triggers in migration 0038 (edited in place: the branch is not merged, no installed database holds 0038): `tr_modeb_approver` (APPROVER role and a person, on alternate approvals and lifecycle waivers in Mode B) and `tr_modeb_independence` (approver is not `added_by`) | LS-14: the rule in the service and in the database |
| N-16 | The service reuses `rbac.require_role` and `rbac.require_person` (A-26) and `trace.revision_mode_b`; an AI or service actor is still refused first (STATUS_NOT_PERMITTED) | "reuse the existing Mode B approval-policy code path" |
| N-17 | A-86 keeps an alternate whose part becomes the line's new main part (it is only unapproved, not deleted; the engineer deletes it). The old approval record and `impact_review_ref` stay | owner: "kept, history preserved"; deleting would be a choice not given |
| N-18 | `would_stale_rules` in the impact entry lists the rule instance id, not the constraint name (TC-03): the analysis module reports it so; a name lookup would read another module's table | open point, not decided here; see RESULT_r2 OBS |

## Decisions of fix round 2 (PROPOSED)
| ID | Decision | Why |
|---|---|---|
| N-19 (APPROVED, owner A-95, 18 Dec 2026) | The A-91 test "meets the Mode B rule" is evaluated at copy time with the roles the approver holds then (the role at approval time is not recorded); the rule lives once in the SQL function `bom.alternate_approval_problem` (also used by the triggers and by `bom.revision_port`). `content.serialise(..., copied_to=)` and `_verify_copy` compare the copy with the parent as it is copied (a lapsing approval shown UNAPPROVED), so the platform's copy verification still checks everything else | the copy verification (S1 6.3 step 5) would otherwise refuse the intended difference |
| N-20 | Adder independence raises REVIEW_INDEPENDENCE_VIOLATION (as `wp2.tr_approval_check`); a missing role, person or record raises APPROVAL_POLICY_VIOLATION (PR-S6-BOM-021) | one code per kind of refusal as for the other approvals |
| N-21 | A BOM that is stale gives a cost with `stale_a`/`stale_b` true and `complete` false (no delta) (PR-S6-BOM-023); the trigger functions are owned by peep_integrity like the other Mode B functions (PR-S6-BOM-026); `added_by` never changes (PR-S6-BOM-025) | LS-10, LS-14 |
| N-22 | In Mode B `validate` counts an APPROVED alternate as approved only if `bom.alternate_approval_problem` is NULL; the trigger also re-checks when the line or the alternate part of an APPROVED row changes (PR-S6-BOM-028) | the rule, not the status column, decides |
