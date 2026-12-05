# Review — CL-11c — deliverables — round 4

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | `main` / `8795b1d7b2a5892c75eac1c07ed1133f4d804a14` (merge of PR #7) |
| Inputs read | `tasks/CL-11c/REVIEW_codex_r3.md`; `tasks/CL-11c/DECISIONS.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/CL-11c/TASK_PACKET.md` (R-13); `tasks/CL-11c/RESULT_r1.md`, `RESULT_r2.md`; scoped comparison `24f7c8a..438d306`; `packages/fixtures/topo.dclinks@1.0.0.json`; relevant sections of `tests/db/test_structure.py` and `tests/golden/test_reuse_applicability.py`; CI runs 47536848969 and 47540049170. |
| Outcome | ACCEPT_WITH_OBSERVATIONS |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11c-D-006 | OBSERVATION | `tasks/CL-11c/DECISIONS.md:6-13`; `packages/fixtures/topo.dclinks@1.0.0.json:7` | The owner decisions requested by round 3 are recorded and implemented consistently. GC-07 itself remains PROPOSED, exactly as R-13 requires the fixture to say. This leaves the separate S1-exit prerequisite open, but does not block acceptance of this deliverable. | N-47 (package default), N-54 (refuse same-direction bindings), N-56 (DC_2W per S1 §4.1), and approvals for N-44…N-46, N-48…N-53, N-55, N-57…N-59 appear in DECISIONS.md. The decision record and fixture both explicitly preserve GC-07 as unapproved/proposed. | No CL-11c change. Obtain the WP4A owner’s GC-07 decision before claiming S1 exit. | — | STILL_OPEN |

No new defect was identified in the scoped post-round-three change. Round-three findings CX-CL-11c-D-001…D-005 were already recorded VERIFIED_CLOSED in REVIEW_codex_r3.md; this diff does not reopen them.

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | No migration changes in the scoped diff; round 3 recorded the structure tables, composite constraints, and terminal-index key as met. |
| R-02 | MET | No registry changes in scope; the five entity kinds remain as previously reviewed. |
| R-03 | MET | No RLS, write-role, or DRAFT-mutability changes in scope. |
| R-04 | MET | No evaluator changes in scope; prior review’s K3 and applicability evidence is unaffected. |
| R-05 | MET | No instantiation/applicability changes in scope; prior review confirmed ERROR/UNKNOWN handling. |
| R-06 | MET | No net expansion changes in scope. |
| R-07 | MET | The fixture rename does not alter the port member mapping; `DC_2W` still maps `pos` to P and `neg` to N. |
| R-08 | MET | No oracle or structure-generation changes in scope; CI passed for the change and the merged main head. |
| R-09 | MET | Binding semantics are unchanged. The dclink binding test now uses the approved `DC_2W` name. |
| R-10 | MET | Validation rules and finding behavior are unchanged in the scoped diff. |
| R-11 | MET | NC declaration behavior is unchanged. |
| R-12 | MET | Lockfile/hash behavior is unchanged. |
| R-13 | MET | The package remains labeled `PROPOSED — GC-07 NOT APPROVED`, and the dcl.2w port is now consistently named `DC_2W` per the owner’s N-56 decision and S1 §4.1. R-13 asks for a proposed fixture, not approval of GC-07. |

## Scoped change checks

- **Decision record:** `DECISIONS.md:6-12` records the requested choices: N-47 uses the package default; N-54 refuses same-direction IN/IN or OUT/OUT bindings as built; N-56 selects `DC_2W`; and N-44 (restated), N-45, N-46, N-48…N-53, N-55, N-57…N-59 are approved. Lines 13 states GC-07 remains proposed and is needed before S1 exit.
- **Rename consistency:** `topo.dclinks@1.0.0.json:7,25` uses `DC_2W` in both the fixture label and the port definition. `tests/db/test_structure.py:171,204,251,446,462,470,528,557` uses the renamed port in relevant paths; line 462 expects `sys#neg[dclink-1-DC_2W]` and `sys#pos[dclink-1-DC_2W]`. The test at lines 443–462 also checks equivalent names with reversed binding argument order and independent UUIDs.
- **Unrelated reuse fixture:** `tests/golden/test_reuse_applicability.py:229-230` still mentions `DC_OUT` in recipe mutation cases for the separate reuse-library fixture (a destination path that is tested as exceeding slot count or having an unknown role). It is not a reference to the `topo.dclinks` fixture and should not be renamed as part of N-56.
- **Scope:** GitHub comparison `24f7c8a..438d306` contains exactly three paths: the dclinks fixture, `DECISIONS.md`, and `tests/db/test_structure.py`. The main commit resolves to `8795b1d7b2a5892c75eac1c07ed1133f4d804a14` and is the PR #7 merge.

## Validation-claims check

GitHub Actions run 47536848969 passed for `438d306`; run 47540049170 passed on main for `8795b1d`. I verified the run status and head commits. I did not rerun `pytest -q` locally; this review used repository access without a local PostgreSQL test environment. The scope diff contains no test or implementation logic beyond the fixture-name updates and decision record.

## Items the reviewer could not verify

- I did not execute `pytest -q` or independently reproduce the PostgreSQL tests; CI is the available test evidence.
- I did not independently validate the underlying controlled S1/WP4A source documents. The round-four checks apply the task packet’s explicit R-13 wording and the owner decision record.
- GC-07 is still PROPOSED, so its technical oracle and the separate S1-exit approval remain outside this acceptance decision.
