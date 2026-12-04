import sys
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
d=Document(sys.argv[1])
def el(tag, **attrs):
    e=OxmlElement(tag)
    for k,v in attrs.items(): e.set(qn(k),v)
    return e
for t in d.tables:
    tblPr=t._tbl.tblPr
    for old in tblPr.findall(qn('w:tblBorders')): tblPr.remove(old)
    b=el('w:tblBorders')
    for side in ('top','left','bottom','right','insideH','insideV'):
        b.append(el(f'w:{side}', **{'w:val':'single','w:sz':'4','w:space':'0','w:color':'A6A6A6'}))
    tblPr.append(b)
    for old in tblPr.findall(qn('w:tblW')): tblPr.remove(old)
    tblPr.append(el('w:tblW', **{'w:w':'5000','w:type':'pct'}))
    ncol=len(t.columns)
    size=Pt(8) if ncol>=7 else Pt(9)
    for ri,row in enumerate(t.rows):
        if ri==0:
            trPr=row._tr.get_or_add_trPr(); trPr.append(el('w:tblHeader'))
        for cell in row.cells:
            if ri==0:
                tcPr=cell._tc.get_or_add_tcPr(); tcPr.append(el('w:shd', **{'w:val':'clear','w:color':'auto','w:fill':'1F3864'}))
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(1); p.paragraph_format.space_before=Pt(1)
                for r in p.runs:
                    r.font.size=size
                    if ri==0: r.font.bold=True; r.font.color.rgb=RGBColor(0xFF,0xFF,0xFF)
# header/footer
sec=d.sections[0]
hp=sec.header.paragraphs[0]; hp.text="PEEP-ARCH-MASTER-003 · Rev 3.0 · DRAFT FOR ARCHITECTURE REVIEW — nothing in this document is approved"
for r in hp.runs: r.font.size=Pt(8); r.font.name="Arial"; r.font.color.rgb=RGBColor(0x59,0x59,0x59)
fp=sec.footer.paragraphs[0]; fp.alignment=1
run=fp.add_run("Page "); run.font.size=Pt(8)
r=fp.add_run(); r.font.size=Pt(8)
r._r.append(el('w:fldChar', **{'w:fldCharType':'begin'})); it=el('w:instrText'); it.text="PAGE"; it.set(qn('xml:space'),'preserve'); r._r.append(it); r._r.append(el('w:fldChar', **{'w:fldCharType':'end'}))
d.save(sys.argv[2])
print("tables", len(d.tables))
