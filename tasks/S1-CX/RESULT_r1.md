# S1-CX — result round 1 (answer to `tasks/S1/REVIEW_codex_r1.md`)

| Field | Value |
|---|---|
| Author | Claude (Opus 5.5), 2026-12-06 |
| Branch | `task/S1-CX`, stacked on `review/S1-codex-r1` (PR #15, the Codex review file) |
| Codex review | ACCEPT_WITH_OBSERVATIONS, 2 MINOR findings (CX-S1-D-001, CX-S1-D-002) |
| Suite | `PEEP_REQUIRE_DB=1 pytest -q` (PostgreSQL 16): **737 passed** (709 before + 28 new); `ruff check src tests migrations` clean |

## Responses to the findings

| Finding | Response | Fix |
|---|---|---|
| CX-S1-D-001 MINOR — D-1 PROPOSED and D-2 TBD although DCP-001 §10 approves them | **ACCEPTED** | `register_data.py`: D-1 status "APPROVED (owner, 2026-12-05, DCP-001 GA-06): option (A) = DR-018"; D-2 status "APPROVED (owner, 2026-12-05, DCP-001 GC-01): option (a) …". RC-025 and RC-026 consequences now say D-1/D-2 closed (RC-026 treatment `deferred` → `refined`). OD-01b stays OPEN and separate. |
| CX-S1-D-002 MINOR — DR-019 closure gate GB, DCP-001 closes it at GC-03 | **ACCEPTED** | DR-019 closure gate "GC (DCP-001 GC-03; Rev 3.0 planned GB)" in `register_data.py` and `docs/adr/DR-019.md`. The Rev 3.0 planned gate is kept in brackets so the history is not lost. |

## Sweep of the defect class ("a decision record disagrees with the owner's record")

Every item in DCP-001 §3–§6 and §10, plus every `docs/adr/DR-*.md`, was compared with its register row
(status and closure gate). Found and fixed in addition to the two findings:

| Item | Defect | Fix |
|---|---|---|
| D-2 closure gate | Register said GA; DCP-001 decides D-2 at GC-01 | "GC (DCP-001 GC-01; Rev 3.0 planned GA)" |
| DR-046 closure gate | Register and ADR said "GA (OD-01a, OD-01c); GD (OD-01b)"; DCP-001 §6 gives OD-01c gate GD | "GA (OD-01a); GD (OD-01b, OD-01c)" in register and ADR |
| OD-05 legacy key mapping | Still PROPOSED at gate GB. S_roadmap S0 scope lists it to close, S0 acceptance needs "APPROVED or explicitly deferred with a mitigation", and DCP-001 never put it to the owner | Put to the owner (question card); **owner chose "Defer to S5"** (`tasks/S1-CX/DECISIONS.md`). Row now "S5 entry …", "PROPOSED; DEFERRED to S5 … S1–S4 import no v2.3 data" |
| `registers/csv/*.csv` | Not written by `build_registers.py`, so they had drifted: RC-024 still said "DR-019 PROPOSED … OI-033 open", DR-047…DR-049 missing, OD-05/RTM rows old | `build_registers.py` now writes the CSV copies from the same rows (CRLF, as before). All regenerated; only the drifted rows changed |

Checked and consistent (no change): DR-002, DR-010, DR-011, DR-016, DR-017, DR-018, DR-030, DR-031, DR-045 (GA);
OD-02, OD-04 (GB, APPROVED); OD-03, OD-14 (GA, APPROVED); OI-031…OI-034 (GC, CLOSED); DR-047…DR-049 (GC).

## New test

`tests/contracts/test_registers_in_sync.py` (28 cases):
- runs the real generator on a copy of `registers/` and requires `src/T_governance.md`, `src/Y_appendix_A.md` and every
  CSV to equal the committed files byte for byte;
- requires each `docs/adr/DR-*.md` to have a register row whose closure gate (first code and all GA…GF codes) and
  status word agree with the file.

Proof by revert (each restored afterwards): DR-019 ADR gate back to GB → fails; old `Reconciliation.csv` → fails;
old `T_governance.md` → fails. **Limit:** the DR-046 change (OD-01c moved from GA to GD) is not caught, because
both versions name GA and GD; that fix is proved by text only. The test compares ADR files with the register, not the
register with DCP-001 — that comparison was done by hand in the sweep above.

## Author self-check (tasks/README.md)

1. **Requirements vs sources.** Each change traced to DCP-001 §3–§6 and §10 (quoted IDs above) and S_roadmap S0 scope
   and acceptance. The one item that could not be settled from the records (OD-05) was put to the owner before review.
2. **Claims vs code.** Diff re-read row by row (`git diff docs/architecture/registers/register_data.py`); generated
   files regenerated twice with no further change.
3. **Tests through the real path.** The test runs the real generator script; it fails without each fix it covers
   (see limit for DR-046).
4. **Owner decisions word for word.** DCP-001 §10 wording ("Approved as recommended", option letters) and the OD-05
   card answer are copied, not reworded; Rev 3.0 planned gates are kept in brackets, not deleted.
5. **Sweep.** Done across all DCP-001 items and all ADR files (table above); the CSV drift was found by the sweep.

No code under `src/` or `migrations/` changed.
