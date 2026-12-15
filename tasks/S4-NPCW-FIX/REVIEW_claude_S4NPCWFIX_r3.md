# Review — S4-NPCW-FIX — records fix round r2 (DR-079 item 1, OI-134, OI-195, OI-207) — round 3

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061); 2026-12-15 ~11:00 IST |
| Reviewed branch / commit | `task/S4-NPCW-FIX` at `3d9f1d7` (diff `598f958..3d9f1d7`, which includes the owner-answer commit `edfd594`); fresh worktree `/tmp/rev-S4NPCWFIX-r3` |
| Inputs read | the diff `598f958..3d9f1d7` and every file in it: `docs/adr/DR-079.md`, `docs/architecture/registers/register_data.py` (DR-079, OI-134, OI-195, OI-207 rows), the generated `registers/csv/ADR.csv`, `registers/csv/Open_issues.csv`, `src/T_governance.md`, `PEEP_Registers.xlsx`, `tasks/HANDOFF.md` (section 0-now), `tasks/S4-NPCW-FIX/DECISIONS.md` ("Card after review r2"), `tasks/S4-NPCW-FIX/RESPONSE_r2.md` (it is in the diff, so I saw it; I checked its claims only after my own runs below). Files the changes touch: `packages/fixtures/methods.npc@1.1.0.json`, `@1.2.0.json`, `@1.3.0.json` (the facts DR-079 item 1 and OI-207 state); `docs/architecture/registers/build_registers.py` (regenerates the registers); `tests/contracts/test_registers_in_sync.py` (register checks); `tools/ci/change_scope.sh`; `tools/dashboard/status.py`; the r2 review `REVIEW_claude_S4NPCWFIX_r2.md` (findings this round closes); `tasks/templates/REVIEW_TEMPLATE.md`. Nothing else |
| Outcome | **ACCEPT_WITH_OBSERVATIONS**. No CRITICAL, MAJOR or MINOR finding. PR-S4NPCWFIX-007, -008 and -010 are VERIFIED_CLOSED as the owner answered them; -009 stays an open observation by design; one new observation (-011). An AI review never approves; the owner decides and merges |

## Validation runs (quoted)

This is a records-only round (no code, package or test changed), so I ran the records checks of DR-087, not the full suite.

| # | Command | Real output |
|---|---|---|
| 1 | `bash tools/ci/change_scope.sh 598f958 3d9f1d7` | `records` (rc 0); `git diff --name-only` filtered for paths outside `tasks/`, `docs/`, `tools/dashboard/` and `*.md` returns nothing |
| 2 | `pytest -q tests/contracts tests/golden` (worktree at `3d9f1d7`) | `914 passed in 48.63s` |
| 3 | `python3 tools/dashboard/status.py /tmp/dash-r3` | exit 0; writes `blockers.json decisions.json gates.json graph.json phases.json reviews.json tasks.json` |
| 4 | register IDs: duplicates, every CSV in `registers/csv/` | `ADR.csv 87 dups []`, `Open_issues.csv 109 dups []`, `Open_decisions.csv 33 dups []`, `Reconciliation.csv 118 dups []`; the other nine tables have no duplicates either |
| 5 | regenerate: `python3 docs/architecture/registers/build_registers.py` | `recon 118 adr 87 decisions 33 issues 109`; CSV and `T_governance.md` byte-identical to the commit; the `.xlsx` bytes differ (zip metadata), but a cell-by-cell compare of all 13 sheets finds `cell diffs in 0` |
| 6 | ruff, openapi check, migration chain | not run: no file under `src/`, `tests/`, `migrations/`, `contracts/` or `tools/` (other than the dashboard) is changed |

## Known bug types (from the brief)

Not applicable to this records-only round: no shared test is changed. The register sync test is checked through the planted defects below.

## Probes (P1…P8, `tasks/README.md`) — records

| Probe | What was tried | Real output | Defect? |
|---|---|---|---|
| P3 record vs package (PR-007) | method lists of the packages | `1.1.0 [('wave.npc3l_carrier_based','1.0.0'), ('loss.conduction_npc3l','1.0.0'), ('loss.switching_npc3l','1.0.0'), ('loss.position_total_npc3l','1.0.0'), ('thermal.foster_network_npc3l','1.0.0'), ('ripple.dc_current_3l','1.0.0')]`; `1.3.0 [('loss.switching_npc3l','2.0.0')]`. DR-079 item 1 now says: "S4-NPCW-FIX adds `methods.npc` 1.3.0 (only `loss.switching_npc3l` 2.0.0; the other five NPC methods and `loss.switching_npc3l` 1.0.0 stay in `methods.npc` 1.1.0)". Same text in the register Decision, `ADR.csv`, Part T and the xlsx | no |
| P3 OI-207 description | `register_data.py` OI-207 | "ripple.dc_current_3l (methods.npc 1.1.0; methods.npc 1.3.0 holds only loss.switching_npc3l 2.0.0)". True: `ripple.dc_current_3l` is only in 1.1.0. The description is not one of the generated columns (CSV/Part T/xlsx show Subject, Owner, gate, Status only), so only `register_data.py` changes; correct | no |
| P3 OI-134 (PR-008) | gate and status | gate `S5 planning (re-gated from S4, owner S4-NPCW-FIX card after review r2, PR-S4NPCWFIX-008 a, 2026-12-15)`; status keeps the old text and adds "re-gated to S5 planning (… PR-S4NPCWFIX-008): the S5 stage planner proposes a stage for it on one owner card", the R2 wording the owner asked for | no |
| P3 OI-195 (PR-010) | status | adds "(owner S4-NPCW-FIX card after review r2 a, 2026-12-15, PR-S4NPCWFIX-010) two gaps of tests/contracts/test_registers_in_sync.py: (i) … compare the full gate string, normalised; (ii) … assert unique IDs per table". Both gaps of r2 named, with the fix; gate unchanged (`S5 entry`) | no |
| P4 scope of the change | rows changed in the CSVs and in `register_data.py` | CSV: `DR-079`, `OI-134`, `OI-195` (one `-`/`+` each); `register_data.py`: those three plus OI-207 (description only). No other register row changed | no |
| P6 OPEN issues still gated to S4 alone | every Open_issues row whose gate contains "S4" and not "S5" | OI-152, OI-153, OI-155, OI-156, OI-159, OI-178, OI-196, all with status starting `CLOSED`. Every row with OPEN in its status and S4 in its gate now has an `S5 planning (re-gated …)` gate (OI-082 … OI-187, OI-134). OI-159 matches the word OPEN only in "earlier OPEN — recorded by S4-TOPO" inside a CLOSED status | no |
| P8 status words | DR-079 file and register | both start `PROPOSED (built to the owner answers Q1-Q7 a of 2026-12-14…`; closure gate in the file equals the register's exactly ("S4-NPCW merge (items 1-5 as first built); S4-NPCW-FIX merge and S4-REVIEW round 2 approval (…)"). No word APPROVED leads anything changed in this round. OI-134 (b) stays "OPEN"; DECISIONS.md records the owner answers as owner answers | no |
| P8 owner record | `DECISIONS.md` "Card after review r2" vs the changes | -007 (a) correct DR-079 item 1 → done; OI-134 (b) (a) re-gate S5 planning, R2 wording → done; -010 (a) add to OI-195 → done. Nothing beyond the card changed | no |

## Planted defects (reviewer's own, records; each alone in a clean copy, then `pytest -q tests/contracts tests/golden`)

| # | Defect planted | Tests run | KILLED / SURVIVED | First failing test / note |
|---|---|---|---|---|
| 1 | DR-079 file item 1 back to "(`methods.npc` 1.1.0 plus `loss.switching_npc3l` 2.0.0)" (file only) | contracts + golden | SURVIVED (`914 passed`) | no test compares the ADR file's Decision text with the register (PR-S4NPCWFIX-011) |
| 2 | Register DR-079 item 1 back to the old text, regenerate | contracts + golden | SURVIVED (`914 passed`) | prose facts are not pinned (-011) |
| 3 | Register OI-134 gate back to `S4`, regenerate | contracts + golden | SURVIVED (`914 passed`) | owner re-gates are not pinned in `test_register_rows_match_the_owner_record`; the nine R2 re-gates are not pinned either (-011) |
| 4 | Register DR-079 status `PROPOSED` → `APPROVED`, regenerate | contracts + golden | KILLED (`1 failed, 913 passed`) | ADR file vs register status check |
| 5 | DR-079 file status `PROPOSED` → `APPROVED` (file only) | contracts + golden | KILLED (`1 failed`) | ADR file vs register status check |
| 6 | `Open_issues.csv` OI-134 gate edited to `S4` without regenerating | contracts + golden | KILLED (`1 failed`) | `test_csv_copies_match_register_data` |
| 7 | `T_governance.md` OI-195 text edited without regenerating | contracts + golden | KILLED (`1 failed`) | `test_generated_markdown_matches_register_data` |
| 8 | Register OI-195: the PR-010 addition removed, regenerate | contracts + golden | SURVIVED (`914 passed`) | prose not pinned (-011) |
| 9 | Register OI-207 description back to "(methods.npc 1.1.0/1.3.0)", regenerate | contracts + golden | SURVIVED (`914 passed`) | prose not pinned (-011) |
| 10 | DR-079 file closure gate cut back to `S4-NPCW merge` | contracts + golden | SURVIVED (`914 passed`) | the known gap (i) now recorded in OI-195 (PR-010) |
| 11 | OI-134 row duplicated in `register_data.py`, regenerate | contracts + golden | SURVIVED (`914 passed`) | the known gap (ii) now recorded in OI-195 (PR-010) |

4 KILLED, 7 SURVIVED. The survivors are prose content of records (1, 2, 3, 8, 9), which the suite was never built to check,
and the two gaps the owner has just sent to OI-195 (10, 11). None is a defect of this round's change; see -011.

## Author's pre-hand-over check re-run

| Author entry (commit message / `RESPONSE_r2.md`) | Re-run result | Reproduces? |
|---|---|---|
| "pytest -q tests/contracts tests/golden -> 914 passed in 45.98s" | `914 passed in 48.63s` | yes |
| "Register ID duplicate check …: no duplicates (ADR 87, Open_issues 109, Reconciliation 118, Open_decisions 33)" | same counts, `dups []` in each | yes |
| "Scan after the change: no OPEN row of Open_issues has a gate with "S4" and without "S5"" | probe P6 above: only CLOSED rows remain gated to S4 | yes |

Also reproduced: the package facts quoted in the RESPONSE_r2 PR-007 row, and `python3 tools/dashboard/status.py` exit 0.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4NPCWFIX-007 | MINOR | DR-079 item 1, file and register | Now says `methods.npc` 1.3.0 holds only `loss.switching_npc3l` 2.0.0 and the other five methods and 1.0.0 stay in 1.1.0; matches the packages. The same error in OI-207's description is also fixed | probe P3 (method lists of 1.1.0 and 1.3.0) | none | PR-S4NPCWFIX-007 | VERIFIED_CLOSED |
| PR-S4NPCWFIX-008 | OBSERVATION | Open_issues OI-134 | (b) re-gated to S5 planning with the R2 wording, as the owner answered; no OPEN row is now gated to S4 alone | probe P3, P6 | none | PR-S4NPCWFIX-008 | VERIFIED_CLOSED |
| PR-S4NPCWFIX-009 | OBSERVATION | DR-079 status / closure gate | Unchanged by design: DR-079 stays PROPOSED until the merge and the S4-REVIEW round 2 approval | probe P8 | none; the owner decides DR-079 at S4-REVIEW round 2 | PR-S4NPCWFIX-009 | STILL_OPEN (by design) |
| PR-S4NPCWFIX-010 | OBSERVATION | Open_issues OI-195 | Both register-test gaps recorded with their fixes, as the owner answered. Plants 10 and 11 still pass, as expected until the OI-195 task | probe P3; plants 10, 11 | none in this task (OI-195 carries it) | PR-S4NPCWFIX-010 | VERIFIED_CLOSED (recorded) |
| PR-S4NPCWFIX-011 | OBSERVATION | `tests/contracts/test_registers_in_sync.py` (not in the change set) | The register checks pin status words, generated-copy equality and some owner-recorded gates, but no check would catch the exact errors this round fixed: DR-079 item 1 back to the old text (file or register), OI-134 back to gate `S4`, OI-207's text back. Owner-answered re-gates (OI-134 and the nine R2 re-gates) are not in `test_register_rows_match_the_owner_record` | plants 1, 2, 3, 8, 9 SURVIVED (`914 passed`) | Optional: in the OI-195 test-maintenance task, add the owner-answered re-gates (OI-134 and the nine of R2) to the owner-record test. Prose facts stay a review check. No change in this task | — | NEW |

Cosmetic, not a finding: the corrected DR-079 item 1 line in `docs/adr/DR-079.md` (line 18) was not re-wrapped (184 characters).

## Acceptance-criteria check (this round)

| AC | Status | Note |
|---|---|---|
| PR-S4NPCWFIX-007 closed in both the ADR file and the register, true to the packages | MET | probe P3 |
| OI-134 (b) re-gated to S5 planning as answered | MET | probe P3 |
| OI-195 lists both register-test gaps | MET | probe P3 |
| No other register row changed | MET | probe P4 (OI-207 description only, the same correction, named in RESPONSE_r2) |
| Status words match; no duplicate IDs | MET | probe P8; run 4 |
| Records-only scope | MET | run 1 |
| No OPEN issue gated to S4 alone | MET | probe P6 |

## Validation-claims check

The commit message and RESPONSE_r2 claim the DR-087 records checks and a duplicate-ID check; all reproduce (section above). No test, simulation or physical-validation claim is made.

## Items the reviewer could not verify

None for this round.

## Decisions the reviewer believes need the owner

1. **PR-S4NPCWFIX-011, pin owner re-gates in a test.** (a) Recommended: add OI-134 and the nine R2 re-gates to
   `test_register_rows_match_the_owner_record` in the OI-195 test-maintenance task, so a later edit that moves them back to
   S4 fails. Costs a few lines in a later task. (b) Leave it as a review check only; nothing changes now. Neither option
   blocks opening the PR.
