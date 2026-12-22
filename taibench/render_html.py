"""HTML templates for the layouts that have no blank IRS PDF: SSA-1099, payroll-company W-2 sheets and brokerage statements.

Chrome (headless, build-time only; the app never ships it) turns each page into a PDF that pdfium then rasterizes.
"""
from __future__ import annotations

import html
import random
import subprocess
import tempfile
from pathlib import Path

from . import forms

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
STYLES = [("Georgia, serif", "#1b3a5c"), ("Arial, Helvetica, sans-serif", "#2d5d3a"), ("'Times New Roman', serif", "#5a1f2b"), ("Verdana, sans-serif", "#333")]


def esc(v) -> str:
    return "" if v is None else html.escape(str(v))


def to_pdf(doc: str) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        src, out = Path(td, "d.html"), Path(td, "d.pdf")
        src.write_text(doc, encoding="utf-8")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={td}/profile", f"--print-to-pdf={out}", src.as_uri()],
                       check=True, capture_output=True, timeout=120)
        return out.read_bytes()


def _page(body: str, css: str, size="Letter") -> str:
    return f"<!doctype html><meta charset='utf-8'><style>@page{{size:{size};margin:0.4in}}*{{box-sizing:border-box}}body{{margin:0;color:#111}}{css}</style><body>{body}</body>"


def ssa1099(t: dict, meta: dict, rng: random.Random) -> list[bytes]:
    font, accent = rng.choice(STYLES)
    css = f"""body{{font-family:{font};font-size:12pt}} h1{{font-size:20pt;margin:0}} .hd{{display:flex;justify-content:space-between;border-bottom:3px solid {accent};padding-bottom:8px;margin-bottom:12px}}
    .grid{{display:grid;grid-template-columns:1fr 1fr;border:1.5px solid #000}} .c{{border:1px solid #000;padding:6px 8px;min-height:70px}} .l{{font-size:8.5pt;font-weight:bold;text-transform:uppercase;color:{accent}}}
    .v{{font-family:'Courier New',monospace;font-size:14pt;margin-top:8px;font-weight:bold}} .wide{{grid-column:span 2}} small{{font-size:8.5pt}} td{{padding:3px 8px;border-bottom:1px dotted #888}}"""
    r = lambda k: esc(t[k]) if t[k] else ""
    money = lambda k: f"${r(k)}" if t[k] else ""
    addr = f"{esc(t['beneficiary_street'])}<br>{esc(t['beneficiary_city'])}, {esc(t['beneficiary_state'])} {esc(t['beneficiary_zip'])}"
    body = f"""<div class=hd><div><h1>SSA-1099</h1><div>Social Security Benefit Statement</div></div><div style='text-align:right'>Tax year 2026<br><small>Social Security Administration<br>Important tax information</small></div></div>
    <div class=grid><div class=c><div class=l>Box 1. Name</div><div class=v>{r('beneficiary_name').upper()}</div></div>
    <div class=c><div class=l>Box 2. Beneficiary's Social Security Number</div><div class=v>{r('beneficiary_ssn')}</div></div>
    <div class=c><div class=l>Box 3. Benefits Paid in 2026</div><div class=v>{money('box3_benefits_paid')}</div></div>
    <div class=c><div class=l>Box 4. Benefits Repaid to SSA in 2026</div><div class=v>{money('box4_benefits_repaid')}</div></div>
    <div class=c><div class=l>Box 5. Net Benefits for 2026 (Box 3 minus Box 4)</div><div class=v>{money('box5_net_benefits')}</div></div>
    <div class=c><div class=l>Box 6. Voluntary Federal Income Tax Withheld</div><div class=v>{money('box6_voluntary_withholding')}</div></div>
    <div class=c><div class=l>Box 7. Address</div><div class=v style='font-size:12pt'>{addr}</div></div>
    <div class=c><div class=l>Box 8. Claim Number (use this number if you need to contact SSA)</div><div class=v>{r('claim_number')}</div></div>
    <div class='c wide'><div class=l>Description of Amount in Box 3</div><table style='width:100%;margin-top:6px'><tr><td>Paid by check or direct deposit</td><td style='text-align:right'>{money('box3_benefits_paid')}</td></tr><tr><td>Medicare Part B premium deducted</td><td style='text-align:right'>(see your benefit letter)</td></tr></table></div></div>
    <p><small>Use the amount in Box 5 to figure whether any of your benefits are taxable. Keep this statement for your records.</small></p>"""
    return [to_pdf(_page(body, css))]


def _mini_w2(t: dict, rng_style: tuple) -> str:
    g = lambda k: esc(t[k]) if t.get(k) else ""
    addr = lambda p: f"{g(p + '_street')}<br>{g(p + '_city')}, {g(p + '_state')} {g(p + '_zip')}" if t.get(p + "_street") else ""
    box = lambda label, key, cls="": f"<div class='b {cls}'><i>{label}</i><b>{g(key)}</b></div>"
    b12 = "".join(f"<div class=b12><i>12{s}</i><b>{g(f'box12{s}_code')}</b><b class=r>{g(f'box12{s}_amount')}</b></div>" for s in "abcd")
    tick = lambda k: "&#9746;" if t.get(k) else "&#9744;"
    states = "".join(f"<tr><td>{g(f'state{i}_code')}</td><td>{g(f'state{i}_employer_id')}</td><td>{g(f'box16_state{i}_wages')}</td><td>{g(f'box17_state{i}_tax')}</td><td>{g(f'box18_local{i}_wages')}</td><td>{g(f'box19_local{i}_tax')}</td><td>{g(f'box20_locality{i}')}</td></tr>" for i in (1, 2))
    return f"""<div class=w2><div class=row><div class='b w'><i>a Employee's social security number</i><b>{g('employee_ssn')}</b></div><div class='b w'><i>b Employer identification number (EIN)</i><b>{g('employer_ein')}</b></div></div>
    <div class=cols><div class=left>
      <div class=b><i>c Employer's name, address, and ZIP code</i><b>{g('employer_name')}<br>{addr('employer')}</b></div>
      <div class=b><i>d Control number</i><b>{g('control_number')}</b></div>
      <div class=b><i>e Employee's first name and initial &nbsp; Last name</i><b>{g('employee_first_name')} {g('employee_last_name')}</b></div>
      <div class=b><i>f Employee's address and ZIP code</i><b>{addr('employee')}</b></div></div>
    <div class=right><div class=pair>{box('1 Wages, tips, other comp.','box1_wages')}{box('2 Federal income tax withheld','box2_federal_withheld')}</div>
      <div class=pair>{box('3 Social security wages','box3_ss_wages')}{box('4 Social security tax withheld','box4_ss_tax')}</div>
      <div class=pair>{box('5 Medicare wages and tips','box5_medicare_wages')}{box('6 Medicare tax withheld','box6_medicare_tax')}</div>
      <div class=pair>{box('7 Social security tips','box7_ss_tips')}{box('8 Allocated tips','box8_allocated_tips')}</div>
      <div class=pair>{box('10 Dependent care benefits','box10_dependent_care')}{box('11 Nonqualified plans','box11_nonqualified_plans')}</div>
      <div class=b12s>{b12}</div>
      <div class=b><i>13 &nbsp; Statutory employee {tick('box13_statutory_employee')} &nbsp; Retirement plan {tick('box13_retirement_plan')} &nbsp; Third-party sick pay {tick('box13_third_party_sick_pay')}</i><i>14 Other</i><b>{g('box14a_other')}</b></div></div></div>
    <table class=st><tr><th>15 State</th><th>Employer's state ID</th><th>16 State wages</th><th>17 State income tax</th><th>18 Local wages</th><th>19 Local income tax</th><th>20 Locality</th></tr>{states}</table></div>"""


def w2_sheet(t: dict, meta: dict, rng: random.Random) -> list[bytes]:
    font, accent = rng.choice(STYLES)
    css = f"""body{{font-family:{font}}} .top{{display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px solid {accent};margin-bottom:6px}} .top h2{{margin:0;color:{accent};font-size:15pt}}
    .sheet{{display:grid;grid-template-columns:1fr 1fr;gap:8px 10px}} .w2{{border:1.5px solid #000;padding:3px;font-size:7pt;height:3.55in;overflow:hidden}} .w2 .tag{{display:none}}
    .row,.pair{{display:flex}} .row>div,.pair>div{{flex:1}} .cols{{display:flex}} .left{{flex:1}} .right{{flex:1.1}}
    .b{{border:1px solid #000;padding:1px 3px;min-height:30px;margin:-0.5px}} .b i{{display:block;font-style:normal;font-size:5.6pt;color:#333}} .b b{{font-family:'Courier New',monospace;font-size:8.5pt;display:block}}
    .b12s{{display:grid;grid-template-columns:1fr 1fr}} .b12{{border:1px solid #000;padding:1px 3px;display:flex;gap:4px;align-items:baseline;min-height:20px}} .b12 i{{font-style:normal;font-size:6pt}} .b12 b{{font-family:'Courier New',monospace;font-size:8.5pt}} .r{{margin-left:auto}}
    table.st{{width:100%;border-collapse:collapse}} .st th{{font-size:5.4pt;font-weight:normal;border:1px solid #000;text-align:left;padding:1px 2px}} .st td{{font-family:'Courier New',monospace;font-size:8pt;border:1px solid #000;height:16px;padding:0 2px}}"""
    cells = "".join(_mini_w2(item, STYLES[0]) for item in t["w2s"])
    body = f"<div class=top><h2>{esc(meta['company'])}</h2><div>Year-end tax forms &middot; Employee copies &middot; 2025 W-2 &middot; Page 1 of 1</div></div><div class=sheet>{cells}</div>"
    return [to_pdf(_page(body, css, "Letter landscape"))]


def _section(title: str, fields: list[forms.F], vals: dict | None, accent: str) -> str:
    if vals is None:
        return f"<h3>{title}</h3><p class=none>No reportable amounts for this tax year.</p>"
    rows = "".join(f"<tr><td>{esc(f.label)}</td><td class=n>{esc(vals.get(f.key))}</td></tr>" for f in fields)
    return f"<h3>{title}</h3><table class=tx>{rows}</table>"


def statement(t: dict, meta: dict, rng: random.Random) -> list[bytes]:
    font, accent = rng.choice(STYLES)
    css = f"""body{{font-family:{font};font-size:10pt}} .hdr{{background:{accent};color:#fff;padding:10px 14px;display:flex;justify-content:space-between}} .hdr h1{{margin:0;font-size:16pt}}
    h3{{color:{accent};border-bottom:1px solid {accent};padding-bottom:3px}} table{{width:100%;border-collapse:collapse}} .tx td{{padding:4px 6px;border-bottom:1px solid #ddd}} .n{{text-align:right;font-family:'Courier New',monospace;width:28%}}
    .none{{color:#666;font-style:italic}} .box{{border:1px solid #999;padding:8px;margin:10px 0}} .pb{{page-break-after:always}} small{{color:#555}} th{{text-align:left;font-size:9pt;border-bottom:2px solid {accent}}}"""
    per = meta["recipient"]
    head = f"<div class=hdr><h1>{esc(t['broker_name'])}</h1><div style='text-align:right'>Consolidated Form 1099 Tax Statement<br>Tax year {esc(t['tax_year'])}</div></div>"
    div_first = rng.random() < 0.7
    pg = {"div": 2 if div_first else 3, "int": 3 if div_first else 2}
    p1 = f"""{head}<div class=box><b>{esc(t['recipient_name'])}</b><br>{esc(per['addr_street'])}<br>{esc(per['addr_line2'])}<br><br>Account number: <b>{esc(t['account_number'])}</b><br>Recipient's TIN: <b>{esc(t['recipient_tin'])}</b></div>
    <h3>Tax information summary</h3><table class=tx><tr><td>Form 1099-DIV, Dividends and Distributions</td><td class=n>{'Page %d' % pg['div'] if t['form_1099_div'] else 'None'}</td></tr><tr><td>Form 1099-INT, Interest Income</td><td class=n>{'Page %d' % pg['int'] if t['form_1099_int'] else 'None'}</td></tr><tr><td>Form 1099-B, Proceeds from Broker Transactions</td><td class=n>None</td></tr></table>
    <h3>Account value at December 31</h3><table class=tx><tr><td>Total account value</td><td class=n>{forms.m(rng.uniform(20000, 900000))}</td></tr><tr><td>Cash and money market</td><td class=n>{forms.m(rng.uniform(500, 40000))}</td></tr></table>
    <p><small>This is important tax information and is being furnished to the Internal Revenue Service. Amounts are in U.S. dollars. A blank line means no amount was reported for that box.</small></p>"""
    p2 = f"{head}<div class=box>Account {esc(t['account_number'])} &middot; Page {pg['div']}</div>" + _section("Form 1099-DIV &mdash; Dividends and Distributions", forms.STATEMENT_DIV, t["form_1099_div"], accent)
    p3 = f"{head}<div class=box>Account {esc(t['account_number'])} &middot; Page {pg['int']}</div>" + _section("Form 1099-INT &mdash; Interest Income", forms.STATEMENT_INT, t["form_1099_int"], accent)
    rows = "".join(f"<tr><td>{esc(n)}</td><td class=n>{q:,.3f}</td><td class=n>{forms.m(q * rng.uniform(8, 160))}</td></tr>" for n, q in meta["positions"])
    p4 = f"{head}<div class=box>Account {esc(t['account_number'])} &middot; Page 4</div><h3>Holdings at December 31 (not tax reporting amounts)</h3><table class=tx><tr><th>Description</th><th class=n>Quantity</th><th class=n>Market value</th></tr>{rows}</table>"
    pages = [p1, p2, p3, p4] if div_first else [p1, p3, p2, p4]
    body = "".join(f"<div class={'pb' if i < len(pages) - 1 else ''}>{p}</div>" for i, p in enumerate(pages))
    return [to_pdf(_page(body, css))]


RENDERERS = {"ssa1099_html": ssa1099, "payroll_sheet": w2_sheet, "brokerage_statement": statement}
