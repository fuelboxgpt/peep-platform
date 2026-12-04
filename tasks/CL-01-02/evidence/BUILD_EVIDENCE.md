# Build and verification evidence — CL-01/CL-02, round 1

| Item | Value |
|---|---|
| Source commit built | `54751f1` (branch `task/CL-01-02`), plus the build-script change committed with this evidence |
| Date | 2026-12-05 |
| Environment | Claude cloud workspace: pandoc 3.1.3, LibreOffice (headless, with Math), Python 3, jsonschema 4.26 |

## Commands run

| Step | Command | Result |
|---|---|---|
| Tests | `pytest -q` (repository root) | 39 passed (2 worksheet gates + 37 reuse-applicability tests) |
| Lint | `ruff check src tests` and `ruff check worksheets/reuse_applicability.py` | All checks passed |
| Reference example | `cd worksheets && python3 reuse_applicability.py` | Outcomes: CTX-1 REUSE, CTX-2 ADAPT, CTX-3 REUSE (UNRESOLVED), CTX-4 CREATE, CTX-5a REUSE, CTX-5b CREATE, CTX-6 COMPOSE, CTX-7 MANIFEST_INVALID |
| Schemas | `Draft202012Validator.check_schema` on the three files in `contracts/schemas/domain/` | All valid |
| Registers | `python3 docs/architecture/registers/build_registers.py` | recon 55, adr 44, decisions 33, issues 23; T_governance.md, Y_appendix_A.md, PEEP_Registers.xlsx regenerated |
| Register CSV | One-off export of every xlsx sheet to `docs/architecture/registers/csv/<sheet>.csv` with openpyxl (`build_registers.py` does not write CSV) | 13 CSV files regenerated |
| Master build | `bash docs/architecture/build/build.sh` | DOCX and PDF produced in 21 s |
| CI (GitHub Actions) | workflow `ci` on push | success on every push of this branch, latest run 47415466548 |

## Master document checks (C-AC-04)

| Check | Result |
|---|---|
| PDF page count (`pdfinfo`) | **223** pages (Rev 3.0 alone: 192) |
| Parts U and V present | Yes: TOC lists Part U at p. 188 and Part V at p. 203 |
| Diagram references in source vs images in DOCX | 34 references (34 unique files) in `src/*.md`; 34 inline images (`<pic:pic>`) in the DOCX: equal |
| New diagrams placed | D30 on p. 192, D31 on p. 195, D32 on p. 206 |
| Pages with fewer than 25 words | One: **p. 187** (24 words). It is **not** a diagram page: it holds the last row of the generated T.12 revision-history table after a page break. Layout defect only; no content missing (self-finding CL-CL0102-006) |
| Unresolved cross-reference markers ("Error! Reference") | 0 |
| First page (p. 1) and last page (p. 223) rendered and inspected | Title page intact; last page is the end of the diagram index (rows D18–D32) |
| Pages 189, 192, 195, 203, 206 rendered and inspected | Tables, diagrams D30–D32 and Part V heading render; D30 is tall and narrow but legible |

## Not performed

- No model validation, simulation or physical validation.
- No test on the owner's Windows PC (Part V PT-01…09 are planned, not run).
- DOCX opened with python-docx and LibreOffice only, not with Microsoft Word.


## Round 2 (after deliverable review r1)

| Check | Result |
|---|---|
| Tests | `pytest -q`: **66 passed** (2 worksheet gates + 64 reuse-applicability tests, including negative C2, composition and evidence-reference tests) |
| Lint | `ruff check src tests worksheets/reuse_applicability.py`: all checks passed |
| Schemas | Three domain schemas re-validated against the Draft 2020-12 meta-schema; `evidence_ref` now required |
| Tenancy rules on a real database | `psql -X -f tasks/CL-01-02/evidence/tenancy_ddl_check.sql` on PostgreSQL 16.15: every expected outcome observed (output: `tenancy_ddl_check_output.md`). Representative subset of the PROPOSED DDL only |
| Master build | `bash docs/architecture/build/build.sh`: **225 pages**; TOC Part U p. 188, Part V p. 205; 34 diagram references = 34 images in DOCX; D30 p. 192, D31 p. 196, D32 p. 208; only low-text page p. 187 (same T.12 table tail as round 1, not a diagram page); 0 unresolved references |
| Pages inspected | p. 204 (end of Part U), pp. 205–206 (V.3 rules and DDL) rendered and checked; list rendering defect found and fixed before this build |
