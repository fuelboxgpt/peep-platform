from docx import Document
from docx.shared import Pt, RGBColor, Cm
d=Document("build/ref.docx")
by={s.name:s for s in d.styles}
for name in ["Normal","Body Text","First Paragraph","Compact","Title","Subtitle","Author","Date","Heading 1","Heading 2","Heading 3","Heading 4","Block Text","Caption","Image Caption","Table Caption","TOC Heading"]:
    if name in by: by[name].font.name="Arial"
for name in ("Normal","Body Text","First Paragraph","Compact","Block Text"):
    by[name].font.size=Pt(10.5)
for n,sz in {"Title":24,"Subtitle":14,"Heading 1":18,"Heading 2":14,"Heading 3":12,"Heading 4":11}.items():
    s=by[n]; s.font.size=Pt(sz); s.font.bold=True; s.font.color.rgb=RGBColor(0x1F,0x38,0x64)
    pf=s.paragraph_format; pf.keep_with_next=True; pf.space_before=Pt(12 if n.startswith("Heading") else 0); pf.space_after=Pt(6)
by["Heading 1"].paragraph_format.page_break_before=True
for n in ("Image Caption","Table Caption"): by[n].font.size=Pt(9); by[n].font.italic=True
for sec in d.sections:
    sec.page_width=Cm(21); sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(2); sec.top_margin=sec.bottom_margin=Cm(2)
d.save("build/ref.docx")
# remove theme font overrides so Arial applies to headings and title
from docx.oxml.ns import qn
d=Document("build/ref.docx")
for s in d.styles:
    rpr=s.element.find(qn('w:rPr'))
    if rpr is None: continue
    rf=rpr.find(qn('w:rFonts'))
    if rf is None: continue
    for a in ('w:asciiTheme','w:hAnsiTheme','w:eastAsiaTheme','w:cstheme'):
        if rf.get(qn(a)) is not None: del rf.attrib[qn(a)]
    if s.name not in ("Source Code","Verbatim Char") and rf.get(qn('w:ascii')) in (None,""):
        pass
d.save("build/ref.docx")
