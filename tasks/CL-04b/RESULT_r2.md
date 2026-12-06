# Result report — CL-04b — round 2

This round answers the independent pre-review r1 (`PREREVIEW_claude_r1.md`, REWORK_REQUIRED: 1 MAJOR, 3 MINOR, 6 OBSERVATION) and records the owner's answers to OQ-1…OQ-4 and the clarification OQ-4a (`DECISIONS.md`). This report makes claims; it approves nothing.

| Field | Value |
|---|---|
| Task ID / round | CL-04b / 2 |
| Branch / head commit | `task/CL-04b` at `0ffaac5` (fixes). This report and the build evidence are added in the next commit |
| Merge of main | `18881b0` merges `main` at `cf877d9` (PR #18, S2-entry). RC-062, RC-080, RC-081 and DR-051 come from main. This task's RC-063…RC-068 do not clash; the new erratum is RC-069 (free on main) |
| status | COMPLETED. One new owner question (OQ-5) |
| CI result on head commit | GitHub Actions `ci` run **47686853913** on `0ffaac5`: success |
| Tests (local, PostgreSQL 16, port 5546) | `PEEP_REQUIRE_DB=1 pytest -q`: **857 passed**. Main at `cf877d9` had 777, so this task adds 80. `ruff check src tests migrations`: clean |

## Response to the pre-review findings

| Finding | Severity | Response | Action | Evidence |
|---|---|---|---|---|
| PR-CL04B-001 | MAJOR | ACCEPTED | W-16 is now `not enforced: OQ-1 (fixed-values task)`, and its tests are listed as "fixture default only". The sheet defines `not enforced`. The index test accepts it only with a stated reason, and only with tests carrying that label. The W-16 Decision cell quotes the owner's OQ-1 answer. RC-068 says W-16 is not enforced. AC-03 and R-02 are restated below. D-07 closure follows the owner's OQ-4a | CS-001 W-16; `test_rows_enforced_in_code_have_existing_positive_and_negative_tests[W-16]` |
| PR-CL04B-002 | MINOR | ACCEPTED | Added W-20 for N-37 (APPROVED), marked `not in S1`, with WP4A §16.1 p60 quoted. Coverage table extended. The wider sweep is reported below. It found three storage choices that no decision records (OQ-5) | CS-001 W-20; sweep table |
| PR-CL04B-003 | MINOR | ACCEPTED | The index test now runs `pytest --collect-only -q` on every file the sheet cites, without a database. A bracketed ID must match a collected node ID exactly; a bare function name must match a function or its parametrised cases. **Revert check:** with `[direct P to N transition (D-08)]` changed to `[direct P to Q transition]` in CS-001, the test fails (`…[W-08]`: 1 failed, 42 passed). The file was restored from a copy and `cmp` confirmed it matched | `tests/contracts/test_wp4a_change_sheet_index.py::collected_ids` |
| PR-CL04B-004 | MINOR | ACCEPTED | The D-16 proposal now follows the owner's clarification OQ-4a ("D-16: corrections done; closes when the lost-capabilities follow-up is decided"). States to record at merge are below | This report |
| PR-CL04B-005 | OBSERVATION | ACCEPTED | `test_w13_wp3_owns_the_rows` now asserts `has_table_privilege`: `peep_wp3` holds INSERT on `wp3.parameter_instance` and `wp3.operating_context`; `peep_wp4a` does not | `tests/db/test_wp4a_change_sheet.py` |
| PR-CL04B-006 | OBSERVATION | ACCEPTED | C-07 now cites "pp70–71" | CS-001 C-07 |
| PR-CL04B-007 | OBSERVATION | ACCEPTED | RC-068's section list now adds §7.3, §7.5, §8.4, §13.4, §16.1 and §16.6. **Status-word choice: PROPOSED.** The Appendix A legend says the Status column is the status of the *source* statement at intake. WP4A content was SOURCE-DERIVED and not approved (AIB §2.3), which the legend writes as PROPOSED. Each replacement's own status stays in CS-001. RC-063…RC-067 and RC-069 keep the REJECTED/SUPERSEDED verdicts of the RC-055…RC-061 erratum precedent. Whether erratum rows should follow the intake rule too is a legend question for the owner, noted under OQ-5 | `register_data.py` RC-068 |
| PR-CL04B-008 | OBSERVATION | ACCEPTED | Status words added: W-11 (AIB and S1 m-09 PROPOSED; N-89/DR-047 APPROVED), W-12 (A-46/RC-023 PROPOSED; N-11 APPROVED), W-14 and W-15 (AIB PROPOSED; DR-047, GB-03 and DR-048/049 APPROVED) | CS-001 |
| PR-CL04B-009 | OBSERVATION | ACCEPTED | The sheet now states that W-05, W-07 and C-03 are checked statically until S2. The W-07 scan was tightened: `0.612` is flagged anywhere, `0.707` only within 80 characters of `k_mod`, `SPWM` or `SVPWM`. The test also checks the scan itself: it flags the WP4A forms and passes an unrelated `"rms_factor": 0.707`. Stated limit: other roundings such as `0.6124` are not detected | `tests/contracts/test_wp4a_change_sheet_rules.py` |
| PR-CL04B-010 | OBSERVATION | ACCEPTED | Register rows changed, so the master PDF was rebuilt at `0ffaac5`: 234 pages, no page under 25 words, T.12 whole on p. 189, 34 images, 0 unresolved references | `evidence/BUILD_EVIDENCE.md` §"Round 2 rebuild" |

## Owner answers applied (OQ-1…OQ-4a)

| Answer | Applied in |
|---|---|
| OQ-1 "Fix later: canonical values" | W-16 marked not enforced; the fixed-values task is a follow-up before S4 |
| OQ-2 "Follow-up task" | Not done here; it affects the D-16 state |
| OQ-3 "Add a correction note" | `docs/adr/DR-002.md` dated note; erratum RC-069 (pinned in OWNER_CHOICES). DR-002's decision, status and gate are unchanged (`test_adr_file_status_and_gate_match_the_register[DR-002]` passes) |
| OQ-4 "Approve the phase mapping (RC-063)" | RC-063 Consequence: "Corrected mapping APPROVED (owner, 2026-12-06, tasks/CL-04b/DECISIONS.md, OQ-4 …)". Status stays REJECTED (the Rev 3.0 statement, per the legend). Pinned in OWNER_CHOICES and `test_rc063_phase_mapping_is_recorded_as_owner_approved`. RC-031 is also pinned in OWNER_CHOICES |
| OQ-4a "Partly closed now, fully after follow-ups" (governs over "Close D-07 and D-16 on merge") | States below. DCP-001 §7 is not edited |
| Packet-approval time | DECISIONS.md now says "answered before 15:21 IST (recorded on task/S2-entry in 77ac217, 15:21:03)" |

## States to record in DCP-001 §7 at merge (owner action; the author does not edit DCP-001)

| Item | State to record |
|---|---|
| D-07 | **Closed except row W-16** (path display aliases), which closes with the fixed-values task (OQ-1). Rows W-18 and W-20 are `not in S1` and are recorded, with their stage (S2), in CS-001. OQ-5 (three unrecorded storage choices) may add rows; if the owner wants them recorded first, D-07 stays open on that too |
| D-16 | **Partly closed.** The Appendix A corrections (RC-003, 006, 029, 030, 033, 035, 046; same class RC-028, 031, 040), the S.1 mapping (RC-063, APPROVED) and the citation correction (RC-064) are done. D-16 closes when the lost-capabilities follow-up (OQ-2, with CL-08) is decided |

## Wider sweep: WP4A §16.1 table groups against migrations 0001–0007

| WP4A §16.1 (p59–60) table | PEEP | Row / disposition |
|---|---|---|
| package_version, topology_definition, topology_variant, topology_revision | Same (`wp2.package_version`; wp4a) | No departure |
| port_type, index_domain | Same | No departure |
| port_type_member | Members as JSON on `wp4a.port_type` | **Unrecorded**, OQ-5 |
| component_role, role_allowed_type, pin_map_template | Not built (components, S3) | No departure yet |
| object_type, terminal_def, port_def, slot_def, net_def, net_def_member | Same | W-01, W-03 |
| port_def_member | `wp4a.port_def_terminal` | Rename only; no row |
| applicability_rule (WP4A §5.1: an entity with "key + version", "Used by many entities") | AST inline on `slot_def` / `net_def` | **Unrecorded**, OQ-5. WP4A §16.2 allows parsed ASTs as JSONB, but not dropping the reusable rule entity |
| constraint_def, method_binding, operating_mode_def | JSON on `topology_revision` | **W-20** (N-37, APPROVED) |
| cell_interlock | Inside `object_type.content` (JSON) | **Unrecorded**, OQ-5. N-37's text names constraints, method bindings and modes, not interlocks |
| switching_state_def; state_transition_def | Same; `state_transition` | W-02, W-08; rename only |
| parameter_def | `wp3.parameter_definition_version` | W-13 (A-43), W-14 |
| bindable | `platform.entity` registry | W-19 |
| design_object, port_instance, port_binding, net_instance, net_membership | Same (plus `port_binding_endpoint`, `net_alias`) | W-03, C-04 |
| topology_lock | `wp2.lockfile_topology_pin` (WP2) | W-17 |
| operating_context, parameter_value | `wp3.operating_context`, `wp3.parameter_instance` | W-04, W-13, W-15 |
| constraint_instance, constraint_result | Not built (WP5, S2) | W-13 (not in S1 part) |
| component_assignment, assignment_target, pin_map, artifact_mapping | Not built (S3+) | No departure yet |

## Acceptance criteria and requirement checklist (changes since round 1)

- **AC-03 (restated).** Every row enforced in code has at least one positive and one negative test that exist in the pytest collection. **W-16 is not enforced** (OQ-1): its two tests show only the fixture default and do not guard D-09. W-18 and W-20 are `not in S1`. Revert proofs: round 1's four, the reviewer's R-01…R-09, and this round's misspelt-ID check.
- **R-02 (restated).** "A regression test per superseded rule" is met for every row enforced in code. W-16 waits for the fixed-values task; W-18 and W-20 wait for S2.
- **R-04/R-05.** Met, with RC-063 now APPROVED. D-16's closure also depends on OQ-2, see above.
- **AC-10.** Met again at `0ffaac5`.
- All other ACs: unchanged from round 1 and still met.

## Author self-check (5 points)

1. **Requirements against sources.**
   - The W-20 quote was checked against WP4A p60. The C-07 page was re-checked (pp70–71).
   - The owner answers in DECISIONS.md are taken from the coordinator's message, word for word.
   - The DR-002 note quotes v2.3 §12.4 p58, the same text verified in round 1 and by the reviewer.
2. **Claims against code.**
   - Each "Action" in the response table was checked against the changed file.
   - The index test proves every cited node ID is collected.
   - The test count (857) comes from the full local run before the push. CI run 47686853913 is on that commit.
3. **Real paths.**
   - The W-13 grant check uses `has_table_privilege` on the real roles. The test still also attempts the write as `peep_wp4a`.
   - The index test runs real pytest collection.
   - The PR-CL04B-003 fix was proved by a revert that fails without it.
4. **Owner decisions word for word.**
   - OQ-1…OQ-4 and OQ-4a are quoted in DECISIONS.md, and the later card is marked as governing.
   - RC-063 says "APPROVED (owner, 2026-12-06, tasks/CL-04b/DECISIONS.md, OQ-4", pinned.
   - The DR-002 decision is not touched.
5. **Defect-class sweeps.**
   - (a) Rows marked `code` that code does not guarantee: all W/C rows re-checked; only W-16 found.
   - (b) WP4A departures missing from the sheet: widened from §16.3 to §16.1 (table above): W-20 added, three unrecorded items raised as OQ-5.
   - (c) Parametrised-ID citations: now all checked by collection; 4 rows cite them (W-06, W-08, C-05, C-07; 6 IDs), and all pass.
   - (d) Decision cells without status words: all 28 rows re-read; W-11, W-12, W-14 and W-15 fixed.
   - (e) Wrong premise text outside Appendix A: the ADR register has DR-002 (now noted, OQ-3). DR-021's source "v2.3 §15.6" was re-read; §15.6 p109 does speak of generated schematics, so it is correct.

## Owner question (new)

| ID | Question | Options | Recommendation | Blocking for |
|---|---|---|---|---|
| OQ-5 | Three WP4A §16.1 storage departures that no decision records: applicability rules inline (no `applicability_rule` entity with key and version); cell interlocks inside `object_type.content`; port-type members as JSON. Should they be recorded? Related legend question: should erratum rows use the intake-status rule (PR-CL04B-007)? | (a) The author lists them as N-items for approval in a small follow-up, then rows are added to CS-001; (b) record them now as interim (like N-37, until WP5 or S4); (c) treat them as implementation detail, no row | (b) for interlocks (they belong with N-37 constraints), (a) for the other two | D-07 full closure only |

## Not done

- No visual inspection of the round-2 PDF (text checks only).
- The fixed-values task (OQ-1) and the lost-capabilities follow-up (OQ-2) are separate tasks, not started.

## Addendum (OQ-5, owner answer 2026-12-07)

The owner answered OQ-5: "Interlocks interim now, others for approval (Recommended)" (`DECISIONS.md`).

- **Recorded now.** Row W-21: cell interlocks stored as neutral-AST JSON in `object_type.content` until S2. Not built in S1 as a table, so the row has no tests. The index test now expects W-01…W-21.
- **PROPOSED for a follow-up** (the author proposes, the owner approves):

| ID | Item | WP4A rule | PEEP as built | Proposal |
|---|---|---|---|---|
| P-01 | Applicability rules inline | §5.1 p13 ApplicabilityRule "Kept", identity "key + version", "Used by many entities"; §16.1 p60 table `applicability_rule` | AST stored on `slot_def.applicability` / `net_def.applicability` (migration 0002), no reusable rule entity | Record as an interim departure until a second package needs to share a rule (S4); then decide between a rule entity and inline ASTs |
| P-02 | Port-type members as JSON | §16.1 p59 table `port_type_member` | `wp4a.port_type.members` JSONB (migration 0002); roles are checked by the loader | Record as an interim departure; revisit when port types gain member attributes beyond role and domain |

**D-07 state to record at merge (unchanged in substance):** closed except row W-16 (closes with the fixed-values task, OQ-1) and the two open proposals P-01 and P-02 (close when the owner decides the follow-up). **D-16:** partly closed, as stated above.

## Round 2 review

`REVIEW_claude_r2.md`: ACCEPT_WITH_OBSERVATIONS (4 observations).
- **PR-CL04B-101:** answered in `evidence/BUILD_EVIDENCE.md`. The only differences from the `0ffaac5` build are RC-068's row range and the T.12 row text; no rebuild was done.
- **PR-CL04B-102:** the T.12 text now reads "RC-063…RC-069 and the DR-002 correction note"; registers regenerated. `tasks/HANDOFF.md` is left for the coordinator to update at merge.
- **PR-CL04B-103:** `DECISIONS.md` now states the source of the time (the coordinator's relay) and the commit bound `0ffaac5` (2026-12-07 00:11:54).
- **PR-CL04B-104:** optional and **not done**. The label check stays a prefix on the whole cell, so a second test listed after ";" in a `not enforced` row would not need the label. W-16 lists one test per side. Relabelling a row back to `code` cannot be detected by the test.
