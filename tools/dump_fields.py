"""Print each page-1 widget of a PDF: full name, type, tooltip, rect. Used to write field maps."""
import sys
from pypdf import PdfReader

r = PdfReader(sys.argv[1])
page = int(sys.argv[2]) if len(sys.argv) > 2 else 0
for a in r.pages[page].get("/Annots") or []:
    a = a.get_object()
    if a.get("/Subtype") != "/Widget":
        continue
    o, name = a, a.get("/T")
    while o.get("/Parent") is not None:
        o = o["/Parent"].get_object()
        if o.get("/T"):
            name = f"{o['/T']}.{name}"
    ft = a.get("/FT") or (a["/Parent"].get_object().get("/FT") if a.get("/Parent") else None)
    tu = a.get("/TU") or (a["/Parent"].get_object().get("/TU") if a.get("/Parent") else "")
    print(name, ft, [round(float(x)) for x in a["/Rect"]], str(tu)[:70])
