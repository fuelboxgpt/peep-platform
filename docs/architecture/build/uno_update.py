import sys, os, time, subprocess, uno
from com.sun.star.beans import PropertyValue
def pv(n,v):
    p=PropertyValue(); p.Name=n; p.Value=v; return p
src,out_docx,out_pdf=[os.path.abspath(a) for a in sys.argv[1:4]]
proc=subprocess.Popen(["soffice","--headless","--invisible","--norestore","--accept=socket,host=localhost,port=2002;urp;"])
ctx=None
for _ in range(60):
    try:
        local=uno.getComponentContext()
        res=local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver",local)
        ctx=res.resolve("uno:socket,host=localhost,port=2002;urp;StarOffice.ComponentContext"); break
    except Exception: time.sleep(1)
desk=ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop",ctx)
doc=desk.loadComponentFromURL(uno.systemPathToFileUrl(src),"_blank",0,(pv("Hidden",True),))
idx=doc.getDocumentIndexes()
for i in range(idx.getCount()): idx.getByIndex(i).update()
doc.refresh()
idx=doc.getDocumentIndexes()
for i in range(idx.getCount()): idx.getByIndex(i).update()
doc.storeToURL(uno.systemPathToFileUrl(out_docx),(pv("FilterName","MS Word 2007 XML"),))
doc.storeToURL(uno.systemPathToFileUrl(out_pdf),(pv("FilterName","writer_pdf_Export"),))
print("indexes", idx.getCount())
doc.close(True)
try: desk.terminate()
except Exception: pass
proc.wait(timeout=60)
