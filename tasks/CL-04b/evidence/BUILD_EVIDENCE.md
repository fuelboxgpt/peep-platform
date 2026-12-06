# CL-04b — Master build evidence (AC-10)

| Field | Value |
|---|---|
| Built from | `task/CL-04b` at `8c68d37`, a copy of `docs/architecture` in `/tmp/build04b`. Generated PDF/DOCX not committed (DOC-1) |
| Command | `bash docs/architecture/build/build.sh` (pandoc, LibreOffice through `uno_update.py`), exit code 0 |
| PDF SHA-256 (first 16 hex) | `c1c14a5f9c8b180b` (local file, not stored) |

## Checks (same method as `tasks/CL-01-02/evidence/BUILD_EVIDENCE.md`)

| Check | Result |
|---|---|
| PDF page count | 232 (CL-01-02 round 2: 225; the difference is register text added since) |
| Pages with fewer than 25 words (`pdftotext -layout`, per page) | **None.** In CL-01-02 the only one was p. 187: the tail of the T.12 table after a page break (CL-CL0102-006) |
| T.12 position | Heading and all rows on p. 188, no page break inside the table. Rows "3.1-delta (draft)" and "Register corrections (draft)" present. Page rendered at 60 dpi and checked visually |
| Images in the DOCX (`word/media` in raw, post and LibreOffice DOCX) | 34 / 34 / 34, unchanged from CL-01-02 (34) |
| "Error! Reference" markers in the PDF text | 0 |

## How the p. 187 defect was resolved, and its limit

No layout code was changed. The defect went away because T.12 gained its two missing rows (§7 F-3 of the packet), and the build's page breaks moved. **The fix is therefore incidental and fragile**: any later register change can bring back a one-row page tail. A lasting fix would need table-row "keep together" or "repeat header" handling in `build/post.py`. That was not needed for AC-10 and was not done.

## Not performed

- The DOCX was not opened in Microsoft Word.
- Only p. 188 was inspected visually. The other pages were checked by text extraction only.
