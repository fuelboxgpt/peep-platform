"""Generates src/T_governance.md, src/Y_appendix_A.md and PEEP_Registers.xlsx from register_data.py."""
import csv, json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from register_data import *

def md_table(head, rows):
    esc = lambda x: str(x).replace("|", "\\|").replace("\n", " ")
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows]
    return "\n".join(out)

H = dict(
 RECON=["ID","Source / revision","Section","Subject","Existing statement","Status","Treatment","Reason","Consequence"],
 ADR=["ID","Title","Decision","Alternatives","Status","Owner","Source","Closure gate"],
 OPEN=["ID","Subject","Options","Trade-offs","Recommendation","Owner","Evidence needed","Closure gate","Status"],
 AS=["ID","Assumption","Used in","Owner","Retired by"],
 RK=["ID","Risk","Likelihood","Impact","Mitigation","Owner"],
 IF=["ID","Provider","Consumer","Scope","Specified in","First phase"],
 MOD=["Module","Name","Layer","Owner","Data owned (schemas/tables)"],
 RTM=["Architecture requirement","Subject","Parts","Modules","Interfaces","Tests","Gate"],
 VER=["Level","What","Tooling","Applies to","When"],
 MV=["Method","Subject","Model form","Key assumptions","Current validation evidence","Status","Next validation"],
 QG=["Review","Criterion","Scope examined","Result","Finding"],
)

decisions = [r for r in OPEN if not r[0].startswith("OI-")]
issues = [(r[0], r[1], r[5], r[7], r[8]) for r in OPEN if r[0].startswith("OI-")]

T = f"""# Part T — Governance registers

All registers in this part are generated from one data file (`registers/register_data.py`), which also generates `PEEP_Registers.xlsx`. The two cannot drift. Nothing in them is APPROVED: approval is a decision of the named owner at the named gate (DR-001).

## T.1 Architecture decision register (ADR)

{md_table(H['ADR'], ADR)}

Every ADR has a full record in the repository (`docs/adr/DR-nnn.md`; from ADR-089 on, `docs/adr/ADR-nnn-SLUG.md` in the same number space) with context, decision, consequences and the evidence behind it. This table is the index. ADR numbers not listed above are not allocated.

## T.2 Open decision register

Each unresolved decision is listed with its options, trade-offs, recommendation, owner, evidence needed and closure gate.

{md_table(H['OPEN'], decisions)}

## T.3 Open issues

{md_table(["ID","Subject","Owner","Closure gate","Status"], issues)}

## T.4 Assumptions

{md_table(H['AS'], ASSUMPTIONS)}

## T.5 Risk register

{md_table(H['RK'], RISKS)}

## T.6 Requirement traceability (architecture level)

The product RTM is a runtime view (P.7). The matrix below traces this document's own requirements to their design and verification.

{md_table(H['RTM'], RTM)}

## T.7 Verification matrix

{md_table(H['VER'], VERIF)}

## T.8 Model validation matrix

"VERIFIED (code)" means the implementation agrees with its mathematical definition and an independent oracle. It does **not** mean the model is validated against hardware. No method is VALIDATED against measurement in this revision.

{md_table(H['MV'], MODEL_VAL)}

## T.9 Interface register

{md_table(H['IF'], INTERFACES)}

## T.10 Module ownership register

Each entity, lifecycle, revision, evidence record, execution and contract has exactly one owner:

* entities and data: the module that owns the table (below);
* lifecycle and revisions: MOD-14;
* evidence: MOD-14 (MM-14.07);
* execution: MOD-06 for methods, MOD-16 for external tools, MOD-15 for jobs;
* contracts: the providing module of each interface (T.9).

{md_table(H['MOD'], MODULES)}

## T.11 Quality-gate self-review

Reviews 1–7 were run on this revision. The results are recorded as found, including conditional outcomes.

{md_table(H['QG'], QUALITY)}

## T.12 Revision history

| Revision | Date | Author | Change |
|---|---|---|---|
| v2.3 | — | PEEP team | Master design (source) |
| AIB 1.1 | 29-Nov-2026 | Architecture | Integration baseline (source) |
| CP | 29-Nov-2026 | Architecture | Closure pack OD-01/03/05/14 (source) |
| S1 0.2 | 29-Nov-2026 | Architecture | S1 readiness specification (source) |
| 3.0 | 29-Nov-2026 | Chief Architect (draft) | Complete reconstruction; this document |
| 3.1-delta (draft) | 05-Dec-2026 | Claude (task CL-01-02) | Part U (reuse library) and Part V (tenancy, identity, Windows-local-to-cloud deployment) |
| Register corrections (draft) | 06-Dec-2026 | Claude (task CL-04b) | Appendix A rows RC-003, 006, 028, 029, 030, 031, 033, 035, 040, 046 corrected in place; errata RC-063…RC-069 and the DR-002 correction note; WP4A change sheet CS-001 |
"""
open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","src","T_governance.md"), "w", encoding="utf-8", newline="\n").write(T)

A = f"""# Appendix A — Source reconciliation register

Every material statement taken from, changed in, or rejected from the six sources is listed here. The Status column records the status of the source statement when it was taken in (a PROPOSED source statement was not approved; a CONFLICT was open at intake). Whether a conflict has since been resolved, and by which owner decision, is stated in the Consequence column; a conflict is resolved only by the owner named in T.2.

{md_table(H['RECON'], RECON)}
"""
open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","src","Y_appendix_A.md"), "w", encoding="utf-8", newline="\n").write(A)

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
wb = Workbook(); wb.remove(wb.active)
sheets = [("README", ["Item","Value"], [("Document","PEEP-ARCH-MASTER-003 Rev 3.0 (DRAFT FOR ARCHITECTURE REVIEW)"),("Generated from","registers/register_data.py"),("Status note","Nothing in these registers is APPROVED"),("Date","2026-11-29")]),
 ("RTM", H['RTM'], RTM), ("ADR", H['ADR'], ADR), ("Open decisions", H['OPEN'], decisions),
 ("Open issues", ["ID","Subject","Owner","Closure gate","Status"], issues), ("Assumptions", H['AS'], ASSUMPTIONS),
 ("Risks", H['RK'], RISKS), ("Reconciliation", H['RECON'], RECON), ("Interfaces", H['IF'], INTERFACES),
 ("Modules", H['MOD'], MODULES), ("Verification", H['VER'], VERIF), ("Model validation", H['MV'], MODEL_VAL),
 ("Quality gates", H['QG'], QUALITY)]
for name, head, rows in sheets:
    ws = wb.create_sheet(name)
    ws.append(head)
    for r in rows: ws.append(list(r))
    for c in ws[1]:
        c.font = Font(name="Arial", bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F3864")
    for row in ws.iter_rows(min_row=2):
        for c in row: c.font = Font(name="Arial", size=10); c.alignment = Alignment(wrap_text=True, vertical="top")
    for i, h in enumerate(head, 1):
        width = max(len(str(h)), *(len(str(r[i-1])) for r in rows)) if rows else len(h)
        ws.column_dimensions[get_column_letter(i)].width = min(max(10, width * 0.9), 60)
    ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
wb.save(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","PEEP_Registers.xlsx"))
# CSV copies (registers/csv/<sheet>.csv) are written from the same rows, so they cannot drift either.
_csv_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "csv")
for name, head, rows in sheets:
    with open(os.path.join(_csv_dir, name.replace(" ", "_") + ".csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)  # default \r\n line ends, as in the existing files
        w.writerow(head)
        for r in rows: w.writerow(["" if v is None else v for v in r])
print("recon", len(RECON), "adr", len(ADR), "decisions", len(decisions), "issues", len(issues))
