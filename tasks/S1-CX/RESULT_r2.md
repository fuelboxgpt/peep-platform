# S1-CX — result round 2 (answer to `PREREVIEW_claude_r1.md`)

| Field | Value |
|---|---|
| Author | Claude (Opus 5.5), 2026-12-06 |
| Branch / commit | `task/S1-CX` / `0f7f0ea` (fixes); this report is the next commit |
| CI | GitHub Actions run **47630242326** on `0f7f0ea`: success — `ruff` "All checks passed!", `pytest` **749 passed** (PostgreSQL 16, clean `pip install -e ".[dev]"`). Local run: 749 passed. |
| Correction to RESULT_r1 | Its "737 passed" held only where openpyxl was installed; CI on `417501b` (run 47629489324) had 734 passed, 3 errors. RESULT_r1 also left OD-TEN-4 out of the drifted-CSV list. |

## Responses

| Finding | Response | Fix |
|---|---|---|
| PR-S1CX-001 MAJOR (openpyxl undeclared; CI red) | ACCEPTED | `openpyxl>=3.1` added to the `dev` extras in `pyproject.toml`. CI green (run above). |
| PR-S1CX-002 MINOR (RC-056 says DR-046 PROPOSED) | ACCEPTED | RC-056 consequence: "Split into OD-01a/b/c (DCP-001 §6); DR-046 APPROVED (owner, 2026-12-05, DCP-001 §10)". |
| PR-S1CX-003 MINOR (OD-01 owner and gate) | ACCEPTED | OD-01 owner "Architecture owner (WP5 delivers; DCP-001 §6)"; gate "GA (OD-01a); GD (OD-01b, OD-01c) (DCP-001 §6; Rev 3.0 planned GA)", the same split as DR-046. Status unchanged (SPLIT; OD-01b OPEN). |
| PR-S1CX-004 MINOR (F_topology.md prose stale) | ACCEPTED, by the DCP-001 §8 convention (Rev 3.0 text not edited) | New reconciliation rows RC-060 (F.2 CF-F1 / D-1: closed by GA-06, DR-018 APPROVED) and RC-061 (F.3 OI-033 / DR-019: closed by GC-03), in Appendix A and `Reconciliation.csv`. |
| PR-S1CX-005 MINOR (status check too weak) | ACCEPTED | ADR-vs-register status now compares the leading status word exactly (`_word`). R8 and R9 now fail (below). |
| PR-S1CX-006 MINOR (nothing pins the register to the owner record) | ACCEPTED | New `test_register_rows_match_the_owner_record` (11 rows pinned from DCP-001 §3–§6/§10 and `S1-CX/DECISIONS.md`: D-1, D-2, DR-018, DR-019, DR-046, OD-01, OD-05, OI-031…034 — status word and gate codes) and `test_od01c_is_at_gate_gd`. A consistent revert of register + ADR + regenerated files now fails. |
| PR-S1CX-007 OBS (OD-TEN-4 not listed; xlsx untested) | ACCEPTED (listing) | OD-TEN-4 added to the drift list here: Open_decisions.csv had "OPEN"; `register_data.py` already said "APPROVED (owner, 2026-12-05: V.4 rule)". The xlsx stays untested (binary with a save timestamp; it is written from the same rows as the tested CSVs). |
| PR-S1CX-008 OBS (generator stderr hidden) | ACCEPTED | Fixture runs with `check=False` and asserts `returncode == 0` with stderr in the message. |
| PR-S1CX-009 OBS (OD-05 reason holds only while S4 imports nothing) | Noted, no change (owner's wording) | To be raised at S4 planning. |

## Revert checks (each restored afterwards; the generator re-run where the row changed)

| # | Change | Result |
|---|---|---|
| R5 | D-1, D-2, OD-05 rows from `d1032bc`, regenerated | 3 failed |
| R6 | DR-046 gate back to "GA (OD-01a, OD-01c); GD (OD-01b)" in register and ADR, regenerated | 1 failed (`test_od01c_is_at_gate_gd`) |
| R7 | DR-019 gate back to "GB" in register and ADR, regenerated | 1 failed |
| R8 | DR-039 ADR status "PROPOSED" (register ACCEPTED) | 1 failed |
| R9 | DR-018 register status "NOT APPROVED", regenerated | 2 failed |

Limit, stated for every pinned item: the pinned table checks the status **word** and the **gate codes**, not the
full text; text-only items (RC-025, RC-026, RC-056, RC-060, RC-061, the OD-01 owner column) are proved by reading only.

## Author self-check (tasks/README.md)

1. **Requirements vs sources.** Each change traced to DCP-001 §5, §6, §8, §10 and the reviewer's findings; no new owner question needed.
2. **Claims vs code.** Re-read against `git diff 417501b 0f7f0ea`; suite line cites the CI run, not only the local run.
3. **Tests through the real path.** The generator runs in a subprocess on a copy; each fix covered by a test fails when reverted consistently (table above); the remaining limit is stated.
4. **Owner decisions word for word.** Pinned values copied from DCP-001 §10 ("Approved as recommended", option letters) and the OD-05 card answer.
5. **Sweep.** RC-056, OD-01 and the F_topology prose added. Re-swept the reconciliation register for other "PROPOSED"/"open" consequences naming DR-016…019, DR-046, OD-01…05, OD-14, OI-031…034, D-1, D-2: none left besides those fixed (RC-042 and RC-044 describe their source's state, not the decision's).
