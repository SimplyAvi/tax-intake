"""Fill every text widget of a page with its own field number and render it, so a person can read the box-to-field map off the picture."""
import re, sys
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter

src, page, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
r = PdfReader(src)
w = PdfWriter()
w.append(r, pages=[page])
vals = {}
for a in w.pages[0].get("/Annots") or []:
    a = a.get_object()
    n = str(a.get("/T"))
    m = re.search(r"_(\d+)$|(\d+)$", n.split("[")[0])
    if a.get("/FT") == "/Tx" or (a.get("/Parent") and a["/Parent"].get_object().get("/FT") == "/Tx"):
        vals[n] = re.sub(r"^\D*", "", n.split("[")[0]) or n
w.update_page_form_field_values(w.pages[0], vals, auto_regenerate=False)
w.set_need_appearances_writer(True)
w.write(out + ".pdf")
d = pdfium.PdfDocument(out + ".pdf")
d.init_forms()
d[0].render(scale=1.4, may_draw_forms=True).to_pil().save(out + ".png")
