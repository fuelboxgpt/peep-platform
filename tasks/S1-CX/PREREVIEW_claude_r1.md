# Pre-review (step 6a): S1-CX, fixes for the Codex S1 stage review, round 1

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (did not see the authoring work) |
| Date | 2026-12-06 |
| Reviewed branch / commit | `task/S1-CX` / `417501b` (HEAD checked), diff `d1032bc..417501b` |
| Inputs read | CLAUDE.md; tasks/README.md; tasks/S1/REVIEW_codex_r1.md; tasks/S1-CX/RESULT_r1.md and DECISIONS.md; DCP-001 (§1–§10, with close reading of §3–§6, §8, §9 and §10); S_roadmap.md (S0, S5); register_data.py; build_registers.py; generated T_governance.md, Y_appendix_A.md and registers/csv/*.csv; docs/adr/DR-002, 010, 011, 016–019, 030, 031, 039, 045–049; F_topology.md, E_parameters.md, Z_appendices.md, 00_front.md; tests/contracts/test_registers_in_sync.py; pyproject.toml; .github/workflows/ci.yml; GitHub Actions run 47629489324 |
| Verdict | **REWORK_REQUIRED.** The two Codex findings are fixed correctly. But CI is red on 417501b because the new test needs `openpyxl`, which is not a declared dependency (PR-S1CX-001). The sweep also missed two items of the same defect class (PR-S1CX-002, -003). |

## Validation run

| Command | Result |
|---|---|
| `PYTHONPATH=src PEEP_TEST_DSN=… PEEP_REQUIRE_DB=1 python3 -m pytest -q` (local, PostgreSQL 16, openpyxl already installed) | **737 passed** in 66 s |
| `ruff check src tests migrations` | All checks passed |
| `python3 registers/build_registers.py`, run from docs/architecture | `recon 59 adr 49 decisions 33 issues 23`. `git status` shows only `PEEP_Registers.xlsx` changed (binary timestamp). No markdown or CSV change. |
| Clean venv with `pip install -e ".[dev]"`, then the new test file | **25 passed, 3 errors**: `ModuleNotFoundError: No module named 'openpyxl'` inside the generator subprocess |
| GitHub Actions run 47629489324 (head_sha 417501b8…) | **failure**: `734 passed, 3 errors`. The same 3 tests in `test_registers_in_sync.py` error with `CalledProcessError` |

## Closure of the Codex findings

| Finding | Closure | Evidence |
|---|---|---|
| CX-S1-D-001 (D-1 PROPOSED, D-2 TBD) | **CLOSED** | `register_data.py` D-1: "APPROVED (owner, 2026-12-05, DCP-001 GA-06): option (A) = DR-018". This matches §10 ("GA-01 … GA-06 … Approved as recommended") and GA-06's recommendation (A). D-2: "APPROVED (owner, 2026-12-05, DCP-001 GC-01): option (a) …", gate "GC (DCP-001 GC-01; Rev 3.0 planned GA)". This matches §5 GC-01 and §10. RC-025 and RC-026 were updated. T_governance.md and Y_appendix_A.md were regenerated and match. OD-01b stays OPEN, gate GD. |
| CX-S1-D-002 (DR-019 gate GB) | **CLOSED** | The DR-019 gate is "GC (DCP-001 GC-03; Rev 3.0 planned GB)" in register_data.py, docs/adr/DR-019.md, T_governance.md and ADR.csv. This matches §5 GC-03 ("(a) = DR-019") and §10 ("GC-01 … GC-06 … DR-019 APPROVED"). |

The OD-05 row matches DECISIONS.md: gate "S5 entry (owner deferral 2026-12-06; Rev 3.0 planned GB)", status "PROPOSED; DEFERRED to S5 (owner, 2026-12-06, tasks/S1-CX/DECISIONS.md): S1–S4 import no v2.3 data". It stays PROPOSED and is decided before S5. S_roadmap S5 scope ("migration of the legacy WP3 catalogue … (CP §4)") agrees with this. The DR-046 gate "GA (OD-01a); GD (OD-01b, OD-01c)" matches the gate column of DCP-001 §6.

## New findings

| ID | Severity | Location | Finding | Concrete failure scenario or quoted text | Recommended correction |
|---|---|---|---|---|---|
| PR-S1CX-001 | MAJOR | `tests/contracts/test_registers_in_sync.py` (fixture `regenerated`); `pyproject.toml`; RESULT_r1.md header | The new test runs `build_registers.py`, which imports `openpyxl` to write the xlsx. `openpyxl` is not in `dependencies` or in `dev`, and no other dependency pulls it in. CI on 417501b is red. RESULT_r1 reports "737 passed". tasks/README.md says "CI must be green on the branch before the result report is written". | Actions run 47629489324: `734 passed, 3 errors … ERROR tests/contracts/test_registers_in_sync.py::test_generated_markdown_matches_register_data[T_governance.md] - subprocess.CalledProcessError`. A clean venv with `.[dev]` reproduces it. | Add `openpyxl` to the `dev` extras, or let the generator skip the xlsx when a flag is set or openpyxl is missing. Re-run CI. Correct the suite line in RESULT so it cites the CI run. |
| PR-S1CX-002 | MINOR | `register_data.py` RC-056 (and the generated Y_appendix_A.md and Reconciliation.csv) | Same defect class, missed by the sweep. The consequence still says DR-046 is PROPOSED, but DCP-001 §10 says "OD-01a, OD-01c — Approved — DR-046 APPROVED". | RC-056 consequence: "Split into OD-01a/b/c (DCP-001 §6, DR-046 PROPOSED)" | Change to "… (DCP-001 §6; DR-046 APPROVED (owner, 2026-12-05, DCP-001 §10))" and regenerate. |
| PR-S1CX-003 | MINOR | `register_data.py` OPEN row OD-01 (owner column and closure gate) | DCP-001 §6 sets OD-01 accountability explicitly, and says the gate is GD. The OD-01 row in T.2 still carries the owner and gate that §6 says it replaces. DR-046 already uses the §6 owner. | DCP-001 §6: "The architecture owner is accountable for OD-01, WP5 delivers, and the gate is GD. This replaces the conflicting owner and gate statements in CP §2.9/§7, AIB §19 and Rev 3.0 T.2." The row has owner "WP5 owner" and gate "GA". | Owner: "Architecture owner (WP5 delivers)". Gate: either "GA (OD-01a); GD (OD-01b, OD-01c)" as in DR-046, or "GD (DCP-001 §6; Rev 3.0 planned GA)". Regenerate. Add it to the sweep table. |
| PR-S1CX-004 | MINOR | `docs/architecture/src/F_topology.md:32` and `:73` (not generated) | Architecture prose still gives the old status of D-1, DR-019 and OI-033. DCP-001 §8 keeps Rev 3.0 text unedited and records errata instead. Neither an erratum nor a note covers these two places, so a reader of Part F sees open decisions that are closed. | :32: "Revision 3.0 adopts S1 decision D-1 option A as PROPOSED (DR-018) … Until D-1 is approved the conflict remains open." :73: "Net identity after binding (OI-033, OPEN; S1 Q-06) … Revision 3.0 PROPOSES (DR-019) … The WP4A owner must decide." | Following the §8 convention, record a reconciliation/erratum row (like RC-057) saying CF-F1/D-1 is closed by GA-06 and OI-033/DR-019 by GC-03, both on 2026-12-05. Or add a dated status note, if the owner allows edits to Rev 3.0 text. Checked and not stale: Z_appendices.md:34 ("D-1/D-2 carried", a history of sources), E_parameters.md:185 (OD-05 "CP §4, PROPOSED", still true), S_roadmap S0 scope (a plan). |
| PR-S1CX-005 | MINOR | `test_registers_in_sync.py`, last assertion | The status check is a two-way substring test, `status.split(" ")[0].rstrip(":") in row[4] or row[4].split(" ")[0] in status`. It accepts real disagreements. | Revert check R8: ADR DR-039 status set to "PROPOSED" while the register says "ACCEPTED (OD-B option 3 …); DDL PROPOSED". 28 passed. R9: register DR-018 set to "NOT APPROVED" while the ADR says "APPROVED (…)". 28 passed. | Compare the leading status word exactly: `re.match(r"[A-Z_]+", s).group()` on both sides must be equal. |
| PR-S1CX-006 | MINOR | RESULT_r1 "Proof by revert"; self-check item 3 | The test only checks that the copies agree with each other: ADR file vs register, and generated files vs generator. Nothing pins the register to the owner record. If any fix is reverted consistently (register and ADR, then regenerate), the suite still passes. This applies to DR-019 (the Codex finding itself), D-1, D-2, OD-05 and DR-046. RESULT discloses this only for DR-046, and its revert proofs revert only one copy. So "a fix is proved by a test that fails without it" overstates what the test does. | R5: D-1/D-2/OD-05 restored in register_data.py and regenerated, 28 passed. R7: DR-019 restored to "GB" in the register and the ADR, then regenerated, 28 passed. | Add a small pinned table taken from DCP-001 §10 and S1-CX/DECISIONS.md (ID, expected status word, expected gate codes) for D-1, D-2, DR-019, DR-046, OD-01, OD-05 and OI-031…034, and assert it against the register rows. Or state the limit for every item, not only DR-046. |
| PR-S1CX-007 | OBSERVATION | RESULT_r1 sweep table, CSV row | The list of drifted CSV rows leaves out OD-TEN-4 in Open_decisions.csv ("OPEN" became "APPROVED (owner, 2026-12-05: V.4 rule)"). The change is correct: register_data.py at d1032bc already said so. It is just not reported. The xlsx is not checked by any test. | `git diff d1032bc 417501b -- docs/architecture/registers/csv/Open_decisions.csv` | Add OD-TEN-4 to the list. Optionally compare xlsx cell values with openpyxl. |
| PR-S1CX-008 | OBSERVATION | `regenerated` fixture | `capture_output=True` with `check=True` hides the generator's stderr. The CI failure therefore shows only "returned non-zero exit status 1", not the missing module. | CI log for run 47629489324 | Run without `check`, then assert `returncode == 0` with stderr in the message. |
| PR-S1CX-009 | OBSERVATION | OD-05 row | S0 acceptance requires "explicitly deferred with a mitigation". The recorded reason "S1–S4 import no v2.3 data" works as the mitigation. Note that S5 runs "parallel with S4" (S_roadmap §S5), so the reason holds only while S4 imports nothing. This is the owner's wording; no change is asked. | — | None. Keep it in mind at S4 planning. |

## Revert checks

Each change was made in my clone, the test file was run, and the clone was restored with `git checkout -- .`. `git status` was clean after every step.

| # | Change | Expected | Result |
|---|---|---|---|
| R1 | docs/adr/DR-019.md gate set back to "GB" | fail | 1 failed, 27 passed (as claimed) |
| R2 | Reconciliation.csv from d1032bc | fail | 1 failed (as claimed) |
| R3 | T_governance.md from d1032bc | fail | 1 failed (as claimed) |
| R4 | register_data.py from d1032bc, not regenerated | fail | 4 failed |
| R5 | D-1, D-2 and OD-05 rows reverted in register_data.py, then regenerated | ideally fail | **28 passed** (not caught; PR-S1CX-006) |
| R6 | DR-046 gate reverted in register and ADR, then regenerated | not caught (stated limit) | 28 passed. The limit is honest. ADR-only revert: also passes, because both versions name GA and GD |
| R7 | DR-019 gate reverted in register and ADR, then regenerated | ideally fail | **28 passed** (not caught) |
| R8 | DR-039 ADR status set to "PROPOSED" (register says ACCEPTED) | fail | **28 passed** (false pass; PR-S1CX-005) |
| R9 | DR-018 register status set to "NOT APPROVED" (ADR says APPROVED), regenerated | fail | **28 passed** (false pass) |
| R10 | DR-019 ADR status set to "PROPOSED" | fail | 1 failed (PROPOSED vs APPROVED is caught when the strings share no word) |
| R11 | Test run from `/tmp` (another working directory) | pass | 28 passed. The test uses `tmp_path_factory` and writes nothing in the repository; the generator writes its xlsx into the temporary copy. |

The test does use the real generator: it copies `registers/` and runs `build_registers.py` in a subprocess. It does not depend on the working directory.

## Generated files

Re-running the generator reproduces the committed T_governance.md, Y_appendix_A.md and all 13 CSVs byte for byte. Only the xlsx timestamp changes. In the commit's CSV diff, every changed row was either stale against register_data.py at d1032bc (RC-024, DR-047…049, OD-TEN-4, the RTM "T-TEN-01…10" row) or edited in this commit (DR-019, DR-046, OD-05, D-1, D-2, RC-025, RC-026). No other row changed, and the CRLF line endings are kept.

## Author self-check (RESULT_r1)

| # | Claim | Verdict |
|---|---|---|
| 1 | Requirements traced to sources; OD-05 put to the owner | True |
| 2 | Claims checked line by line | Mostly true. The OD-TEN-4 drift is not reported, and "737 passed" holds only in an environment that has openpyxl. CI shows 734 passed, 3 errors. |
| 3 | Tests through the real path; each fix fails without it | Partly false. The real generator is used, but the test cannot run in CI (PR-S1CX-001), and coherent reverts are not caught (PR-S1CX-006). |
| 4 | Owner decisions applied word for word | True for D-1, D-2, DR-019, DR-046 and OD-05 |
| 5 | Sweep across all DCP-001 items | Partly false. RC-056 (PR-S1CX-002) and OD-01 owner and gate (PR-S1CX-003) were missed. The F_topology.md prose (PR-S1CX-004) is outside the reported sweep. |

Sweep cross-check: DR-002, 010, 011, 016, 017, 018, 030, 031 and 045 are all APPROVED with gate GA, which agrees with GA-01…09 and §10. OD-02 and OD-04 are APPROVED at GB. OD-03 and OD-14 are APPROVED at GA. OI-031…034 are CLOSED at GC by GC-02, GC-04, GC-03 and GC-05 respectively. DR-047…049 are at GC. The ADR files agree with the register. DR-039 stays "ACCEPTED …; DDL PROPOSED"; §10 does not list it, so leaving it unchanged is correct.

## Status check (nothing APPROVED without the owner)

This commit adds no APPROVED status the owner did not give:
- D-1 and D-2 cite DCP-001 §10 (owner message, 2026-12-05 02:51 IST, "approve all except GC-07").
- DR-019's status is unchanged; only its gate metadata moved.
- OD-05 stays PROPOSED with an owner-recorded deferral (DECISIONS.md, question card of 2026-12-06).
- OD-01b stays OPEN.
- The OD-TEN-4 "APPROVED" that newly appears in the CSV was already in register_data.py before this commit; it was not introduced here.
