# Result report — CL-01/CL-02 — round 2

| Field | Value |
|---|---|
| Task ID | CL-01, CL-02 |
| Round | 2 (answers `REVIEW_codex_r1.md`) |
| Branch / head commit | `task/CL-01-02`; this report is in the commit that follows `cd17193` (see `git log`) |
| status | **PARTIAL**: findings D-001…D-004 corrected and verified; D-005 awaits the owner decision PROC-2, so the branch is not ready to merge |
| CI result | GitHub Actions `ci` on the round-2 head (66 tests) |

## summary

All four technical findings are fixed and covered by new tests (66 tests pass, up from 39):
- tenant isolation (composite foreign keys, SYSTEM exception), also executed on PostgreSQL 16;
- full interface compatibility in C2 (type, direction, units, polarity);
- recipe-based, validated composition with a stage hold-up check;
- mandatory evidence references on every criterion result.

The packet matrix changes in one cell, FX-B3 × CTX-4 C2: T → F. The outcome is unchanged. This is recorded as packet rev 0.4. Details: `RESPONSE_r1.md`.

## files_changed_claimed (this round)

| Path | Change |
|---|---|
| `worksheets/reuse_applicability.py` | Evidence references; C2 dimensions; recipe-based composition with validation and stage requirement; composition after singles |
| `worksheets/fixtures/reuse_blocks.json` | Port direction/units/polarity; target port requirements; recipe `RCP-INV2L-3PH`; CTX-6 hold-up inputs |
| `tests/golden/test_reuse_applicability.py` | +27 tests (negative C2, composition, evidence references) |
| `contracts/schemas/domain/*.json` | `evidence_ref` required with pattern; `instance`, `composition_attempts`, `composition_criteria`; manifest `polarity` |
| `docs/architecture/src/V_tenancy_deployment.md` | V.3 rules and DDL; T-TEN-07…10; executed-evidence note; list formatting |
| `docs/architecture/src/U_reuse_library.md` | U.5 C2 rule and evidence-reference table; U.6 rule 3 and recipes; U.9 composite FKs; U.14 rows; list formatting |
| `docs/architecture/registers/register_data.py` (+ generated T, Appendix A, xlsx, csv) | T-TEN range updated |
| `tasks/CL-01-02/TASK_PACKET.md` | Rev 0.4 amendment record |
| `tasks/CL-01-02/RESPONSE_r1.md`, `RESULT_r2.md`, `evidence/*` | New / updated |

## acceptance_criteria (changes since round 1)

| AC | Round-1 reviewer status | Now | Evidence |
|---|---|---|---|
| U-AC-03 | PARTIAL | Claimed MET | C2 dimensions (D-002); evidence references (D-004); tests |
| U-AC-08 | PARTIAL | Claimed MET | Negative C2 and composition tests; matrix (amended cell) asserted |
| V-AC-02 | PARTIAL | Claimed MET | V.3 rules; PostgreSQL execution evidence |
| C-AC-04 | PARTIAL | Claimed MET with the known p. 187 layout defect | `evidence/BUILD_EVIDENCE.md` round 2 |
| C-AC-05 | PARTIAL | Open until PROC-2 is decided | Below |

## verification_performed

See `RESPONSE_r1.md` (verification table) and `evidence/BUILD_EVIDENCE.md` (round 2). Not performed: model validation, simulation, physical validation, any test on the owner's PC, or a full-schema database migration.

## human_decisions_required

| ID | Decision | Options | Recommendation | Blocking for |
|---|---|---|---|---|
| PROC-2 | Accept the out-of-scope dev dependency `jsonschema>=4.20` in `pyproject.toml` (finding D-005 / CL-CL0102-003) | Accept; reject (author removes it and replaces schema validation with a hand-written checker) | **Accept**: standard, maintained library; dev/test dependency only | Merge |
| PKT-2 | Acknowledge packet rev 0.4 amendment (FX-B3 × CTX-4 C2 T → F; outcome unchanged) | Acknowledge; reject | Acknowledge | Merge |
| OD-LIB-1…4, OD-TEN-1…4 | As listed in `RESULT_r1.md` | — | — | Later phases (not merge) |
