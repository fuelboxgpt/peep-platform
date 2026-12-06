# Pre-review (step 6a), round 2: S1-CX, re-check of the fixes for PR-S1CX-001…009

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (did not write the work; reviewed only, no edits or commits) |
| Date | 2026-12-06 |
| Branch / commit | `task/S1-CX` / `48cf2e5` (HEAD checked). Fix diff `417501b..48cf2e5`. `0f7f0ea..48cf2e5` adds only `tasks/S1-CX/RESULT_r2.md` |
| Inputs read | CLAUDE.md; tasks/README.md; tasks/S1-CX/PREREVIEW_claude_r1.md, RESULT_r2.md, DECISIONS.md; DCP-001 §3–§10; `git diff 417501b 48cf2e5`; register_data.py; build_registers.py; generated T_governance.md, Y_appendix_A.md, csv/*.csv; docs/adr/DR-018, 019, 039, 046; F_topology.md (F.2, F.3, F.5); tests/contracts/test_registers_in_sync.py; pyproject.toml; GitHub Actions run 47630242326 (metadata and log) |
| Verdict | **ACCEPT_WITH_OBSERVATIONS.** All eight actionable findings are closed, and the closures are backed by evidence. CI is green. The new rows match DCP-001, and nothing is marked APPROVED that the owner did not approve. There are three new findings, all minor. PR-S1CX-101 (wrong section cited in RC-061) is a one-token correction and should be made before merge; it does not need another review round. |

## Validation run

| Command | Result |
|---|---|
| `PYTHONPATH=src PEEP_TEST_DSN=… PEEP_REQUIRE_DB=1 python3 -m pytest -q` (local, PostgreSQL 16) | **749 passed** in 58 s |
| `ruff check src tests migrations` | All checks passed |
| GitHub Actions run 47630242326 | head_sha `0f7f0ea`, conclusion **success**. The log shows `pip install -e ".[dev]"` collecting `openpyxl>=3.1`, ruff "All checks passed!" and `749 passed in 110.21s`. The runs on `48cf2e5` (47630649348, 47630652754) were still in progress when checked. That commit adds only the RESULT markdown file. |
| `python3 registers/build_registers.py`, run from docs/architecture | `recon 61 adr 49 decisions 33 issues 23`. `git status` shows only `PEEP_Registers.xlsx` modified. No markdown or CSV change. Restored afterwards. |
| Test file run from `/tmp` | 40 passed (the result does not depend on the working directory) |

## Closure of PR-S1CX-001…009

| Finding | Claimed | Verified | Evidence |
|---|---|---|---|
| PR-S1CX-001 MAJOR (openpyxl undeclared, CI red) | Fixed | **CLOSED** | `pyproject.toml` dev extras now include `"openpyxl>=3.1"`. CI run 47630242326 installs it from a clean `.[dev]` and passes 749 tests. RESULT_r2 corrects the earlier "737 passed" and cites run 47629489324. |
| PR-S1CX-002 MINOR (RC-056 says DR-046 PROPOSED) | Fixed | **CLOSED** | The consequence is now "Split into OD-01a/b/c (DCP-001 §6); DR-046 APPROVED (owner, 2026-12-05, DCP-001 §10)". This matches §10 ("OD-01a, OD-01c — Approved — DR-046 APPROVED"). It is regenerated in Y_appendix_A.md and Reconciliation.csv. |
| PR-S1CX-003 MINOR (OD-01 owner and gate) | Fixed | **CLOSED** | Owner is now "Architecture owner (WP5 delivers; DCP-001 §6)" and gate is "GA (OD-01a); GD (OD-01b, OD-01c) (DCP-001 §6; Rev 3.0 planned GA)". This matches the §6 accountability text and the §6 gate column, and is the same split as DR-046. Status is unchanged (SPLIT; OD-01b OPEN). Regenerated in T_governance.md and Open_decisions.csv. |
| PR-S1CX-004 MINOR (F_topology prose stale) | Fixed by RC-060/061 | **CLOSED, with one error (PR-S1CX-101)** | F_topology.md is not edited, so the DCP-001 §8 convention is kept. RC-060 covers F.2 CF-F1 / D-1, and the section it cites is correct (line 32 is in F.2). RC-061 covers the OI-033 paragraph but cites "F.3". That paragraph (line 73) is in **F.5**. |
| PR-S1CX-005 MINOR (status check too weak) | Fixed | **CLOSED** | `_word` makes the comparison exact. R8 and R9 now fail as expected. A narrower residual gap remains (PR-S1CX-102). |
| PR-S1CX-006 MINOR (nothing pins the register to the owner record) | Fixed | **CLOSED** | `OWNER_RECORD` (11 rows) and `test_od01c_is_at_gate_gd` were added. Consistent reverts R5, R6 and R7 now fail. I checked every pinned value against DCP-001 myself (see the status check below). The limit for text-only rows is stated in RESULT_r2. |
| PR-S1CX-007 OBS (OD-TEN-4 not listed; xlsx untested) | Listed | **CLOSED** | OD-TEN-4 is listed in RESULT_r2. The reason for not testing the xlsx is stated and acceptable: it is written from the same rows as the tested CSVs. |
| PR-S1CX-008 OBS (generator stderr hidden) | Fixed | **CLOSED** | Probe: I broke the openpyxl import in build_registers.py. The failure message now shows `ModuleNotFoundError: No module named 'openpyxl_missing'`. Restored afterwards. |
| PR-S1CX-009 OBS (OD-05 reason holds only while S4 imports nothing) | Noted | **Noted** | This is the owner's wording, so no change. It stays on the list for S4 planning. |

## New findings

| ID | Severity | Location | Finding | Failure scenario | Correction |
|---|---|---|---|---|---|
| PR-S1CX-101 | MINOR | `register_data.py` RC-061, Section column (and the generated Y_appendix_A.md:67 and Reconciliation.csv) | RC-061 cites "F.3 net identity (OI-033)". The paragraph "Net identity after binding (OI-033, OPEN; S1 Q-06)" is at F_topology.md:73, and that line falls under "## F.5 Electrical connectivity and net templates" (headings are at line 59 for F.5 and line 75 for F.6). F.3 covers terminals and ports. | A reader who follows the erratum to F.3 does not find the text it supersedes. | Change the Section column to "F.5 net identity (OI-033)" and regenerate. |
| PR-S1CX-102 | MINOR | `test_registers_in_sync.py`, `_word` | `_word` returns the first upper-case word of three or more letters anywhere in the string. A lower-case negation or qualifier before it is therefore ignored. The check is not anchored to the start of the status. | Probe R12: D-1 status set to "Not APPROVED (owner declined)" and regenerated: **40 passed**. Probe R19: DR-046 ADR status set to "Withdrawn; was APPROVED" while the register says APPROVED: **40 passed**. Both are false passes. The register's own style (upper-case word first) makes this unlikely in practice. | Anchor the match and allow the one known prefix, for example `re.match(r"(?:Items [^:]*: )?([A-Z][A-Z_]{2,})\b", s)`, and fail when there is no match. I checked all 49 ADR register rows: every status starts with an upper-case word. Among the ADR files, only DR-0xx "Items 1–6: APPROVED …" has a prefix. |
| PR-S1CX-103 | MINOR (pre-existing; I missed it in r1) | `register_data.py` RECON Status column: RC-024 and RC-025 ("CONFLICT"), RC-026 ("TBD") | This is the same defect class as the Codex finding, in a column the sweep did not read. The legend of Appendix A says "A CONFLICT item is still open: it is resolved only by the owner named in T.2". Yet the consequences of these rows say "OI-033 CLOSED", "D-1 closed" and "D-2 closed". RESULT_r2 self-check 5 swept only the consequences. RC-009 and RC-012 ("PROPOSED" for OD-14 and OD-03, both APPROVED by GA-01 and GA-05) are similar, if the legend's "A PROPOSED item is not approved" applies to them. | Appendix A shows RC-024 and RC-025 as open conflicts, by its own definition, after the owner closed them on 2026-12-05. | Pick one convention and state it. Either (a) the Status column records the source statement's status at intake: add that sentence to the legend in build_registers.py and leave the rows. Or (b) update RC-024/025/026 to a closed status from the existing vocabulary (for example SUPERSEDED, as RC-060/061 use), citing DCP-001 GC-03, GA-06 and GC-01. Do not use APPROVED, which is not a reconciliation status. This can be done in this task or in CL-04b. It does not block S1. |

Checked and not a finding: the OD-01 gate gives GA for OD-01a, while the §6 accountability sentence says "the gate is GD" for OD-01 as a whole. The row follows the §6 table, which the owner approved item by item, and it matches DR-046. RC-060/061 use status SUPERSEDED/refined rather than REJECTED/refined (the RC-055…057 errata use REJECTED). This fits, because the Rev 3.0 text was right when written and later decisions superseded it.

## Revert checks

For each change I edited my clone, regenerated where marked, ran `tests/contracts/test_registers_in_sync.py` (40 tests), then ran `git checkout -- .`. `git status` was empty after every step.

| # | Change | Expected | Result |
|---|---|---|---|
| R5 | D-1, D-2, OD-05 rows from `d1032bc`, regenerated | fail | 3 failed (owner record D-1, D-2, OD-05), as claimed |
| R6 | DR-046 gate back to "GA (OD-01a, OD-01c); GD (OD-01b)" in register and ADR, regenerated | fail | 1 failed (`test_od01c_is_at_gate_gd`), as claimed |
| R7 | DR-019 gate back to "GB" in register and ADR, regenerated | fail | 1 failed (owner record DR-019), as claimed |
| R8 | DR-039 ADR status "PROPOSED" (register says ACCEPTED) | fail | 1 failed, as claimed |
| R9 | DR-018 register status "NOT APPROVED", regenerated | fail | 2 failed (ADR match, owner record), as claimed |
| R12 | D-1 status "Not APPROVED (owner declined)", regenerated | fail | **40 passed**: false pass (PR-S1CX-102) |
| R13 | DR-019 status "PROPOSED" in register and ADR, regenerated | fail | 1 failed |
| R14 | OI-033 status "OPEN", regenerated | fail | 1 failed |
| R15 | OD-01 owner back to "WP5 owner", regenerated | not caught (stated text-only limit) | 40 passed. The limit is disclosed. |
| R16 | RC-060 consequence replaced by "CF-F1 open", regenerated | not caught (stated text-only limit) | 40 passed. The limit is disclosed. |
| R17 | Y_appendix_A.md RC-061 edited by hand, not regenerated | fail | 1 failed (generated markdown) |
| R18 | Open_decisions.csv OD-01 owner reverted by hand | fail | 1 failed (CSV copies) |
| R19 | DR-046 ADR status "Withdrawn; was APPROVED" | fail | **40 passed**: false pass (PR-S1CX-102) |
| R20 | Generator import broken (`openpyxl_missing`) | fail, with a readable message | Fails, and stderr shows the ModuleNotFoundError (PR-S1CX-008) |

## Generator

From docs/architecture, `python3 registers/build_registers.py` changes only `PEEP_Registers.xlsx` (its save timestamp). T_governance.md, Y_appendix_A.md and all CSVs are reproduced byte for byte. The round-2 CSV and markdown diff contains only the OD-01, RC-056, RC-060 and RC-061 rows. No other row changed.

## Status check (nothing APPROVED without the owner; Rev 3.0 not edited)

- **Pinned OWNER_RECORD against DCP-001:** all 11 rows are correct. D-1 is APPROVED at GA (GA-06, §3). D-2 is APPROVED at GC (GC-01, §5). DR-018 is APPROVED at GA (GA-06, §10). DR-019 is APPROVED at GC (GC-03, §10). DR-046 is APPROVED, at GA for OD-01a and GD for OD-01b/c (§6, §10). OD-01 is SPLIT, at GA/GD (§6). OD-05 stays PROPOSED at S5 entry (DECISIONS.md, 2026-12-06). OI-031, 032, 033 and 034 are CLOSED at GC (GC-02, GC-04, GC-03 and GC-05 respectively; §10 "OI-031…OI-034 CLOSED"). The history codes ("Rev 3.0 planned GA/GB") are pinned in order, so swapping the current gate and the planned gate would be caught.
- **New APPROVED wording:** RC-056 (DR-046), RC-060 (D-1 option (A), DR-018) and RC-061 (DR-019, OI-033 CLOSED) each cite an owner approval in DCP-001 §10 (owner message, 2026-12-05 02:51 IST). No new APPROVED status was introduced. OD-01b stays OPEN and OD-05 stays PROPOSED.
- **Rev 3.0 text:** F_topology.md and every other hand-written file under `docs/architecture/src/` are unchanged. Only the generated T_governance.md and Y_appendix_A.md changed, through register_data.py, which is the DCP-001 §8 convention.

## Author self-check (RESULT_r2)

| # | Claim | Verdict |
|---|---|---|
| CI line | 749 passed on run 47630242326 | True (log checked) |
| 1 | Changes traced to DCP-001 §5, §6, §8, §10 | True |
| 2 | Claims checked against the diff | True, except that the RC-061 section is wrong (PR-S1CX-101) |
| 3 | Each fix fails when reverted consistently; limit stated | True. R5–R9 reproduce exactly. The text-only limit is disclosed. The `_word` gap remains (PR-S1CX-102). |
| 4 | Owner decisions word for word | True |
| 5 | Re-sweep found nothing else | Partly true. The consequences column is clean. The Status column still has CONFLICT or TBD for closed items (PR-S1CX-103, pre-existing). |
