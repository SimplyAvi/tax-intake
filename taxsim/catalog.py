"""Every return form and schedule the personas need, with its official page, its PDF and where its 2026 version stood.

Statuses were read from irs.gov, tax.ny.gov, nyc.gov, nj.gov and portal.ct.gov in December 2026; docs/forms-research.md
holds the quoted evidence. `final` means the 2026 form is posted; `draft` means irs.gov has only a 2026 draft (the main PDF
path still serves the 2025 form); `instructions only` means the 2026 instructions are out but the form PDF is a placeholder;
`2025 form` means only last year's form is posted; `not located` means no 2026 PDF link was found on the issuer's forms page.
"""
from __future__ import annotations

from dataclasses import dataclass

IRS_ABOUT = "https://www.irs.gov/forms-pubs/about-"
IRS_PDF = "https://www.irs.gov/pub/irs-pdf/"
IRS_DRAFT = "https://www.irs.gov/pub/irs-dft/"
NY_PDF = "https://www.tax.ny.gov/pdf/2026/inc/"
NY_HTML = "https://www.tax.ny.gov/forms/html-instructions/2026/it/"
NY_LIST_FULL = "https://www.tax.ny.gov/forms/income_fullyear_forms.htm"
NY_LIST_CREDIT = "https://www.tax.ny.gov/forms/income_credit_forms.htm"
NJ = "https://www.nj.gov/treasury/taxation/pdf/current/"
CT = "https://portal.ct.gov/-/media/drs/forms/2026/income/"


@dataclass(frozen=True)
class Form:
    id: str
    title: str
    issuer: str
    about: str
    pdf: str | None
    status: str


def _irs(id, title, slug, pdf, status="final"):
    return Form(id, title, "IRS", IRS_ABOUT + slug, (IRS_DRAFT if status == "draft" else IRS_PDF) + pdf, status)


def _ny(id, title, stem, status="final", instructions=None):
    pdf = NY_PDF + f"{stem}_2026_fill_in.pdf"
    about = NY_HTML + f"{instructions}-2026.htm" if instructions else NY_LIST_CREDIT
    return Form(id, title, "New York State", about, pdf, status)


FORMS = {f.id: f for f in [
    _irs("1040", "U.S. Individual Income Tax Return", "form-1040", "f1040.pdf"),
    _irs("Schedule 1", "Additional Income and Adjustments to Income", "form-1040", "f1040s1.pdf"),
    _irs("Schedule 1-A", "Additional Deductions (tips, overtime, car loan interest, seniors)", "form-1040", "f1040s1a.pdf"),
    _irs("Schedule 2", "Additional Taxes", "form-1040", "f1040s2.pdf"),
    _irs("Schedule 3", "Additional Credits and Payments", "form-1040", "f1040s3.pdf"),
    _irs("Schedule 3-A", "Federal Public Benefit", "form-1040", "f1040s3a--dft.pdf", "draft"),
    _irs("Schedule A", "Itemized Deductions", "schedule-a-form-1040", "f1040sa--dft.pdf", "draft"),
    _irs("Schedule B", "Interest and Ordinary Dividends", "schedule-b-form-1040", "f1040sb.pdf"),
    _irs("Schedule C", "Profit or Loss From Business", "schedule-c-form-1040", "f1040sc.pdf"),
    _irs("Schedule D", "Capital Gains and Losses", "schedule-d-form-1040", "f1040sd.pdf"),
    _irs("Schedule E", "Supplemental Income and Loss", "schedule-e-form-1040", "f1040se.pdf"),
    _irs("Schedule F", "Profit or Loss From Farming", "schedule-f-form-1040", "f1040sf.pdf"),
    _irs("Schedule SE", "Self-Employment Tax", "schedule-se-form-1040", "f1040sse.pdf"),
    _irs("Schedule EIC", "Earned Income Credit", "schedule-eic-form-1040", "f1040sei.pdf"),
    _irs("Schedule 8812", "Credits for Qualifying Children and Other Dependents", "schedule-8812-form-1040", "f1040s8.pdf"),
    _irs("1116", "Foreign Tax Credit", "form-1116", "f1116.pdf"),
    _irs("2441", "Child and Dependent Care Expenses", "form-2441", "f2441.pdf"),
    _irs("4562", "Depreciation and Amortization", "form-4562", "f4562--dft.pdf", "draft"),
    _irs("8606", "Nondeductible IRAs", "form-8606", "f8606.pdf"),
    _irs("8863", "Education Credits", "form-8863", "f8863.pdf"),
    _irs("8889", "Health Savings Accounts", "form-8889", "f8889.pdf"),
    _irs("8949", "Sales and Other Dispositions of Capital Assets", "form-8949", "f8949--dft.pdf", "draft"),
    _irs("8959", "Additional Medicare Tax", "form-8959", "f8959.pdf"),
    _irs("8960", "Net Investment Income Tax", "form-8960", "f8960.pdf"),
    _irs("8962", "Premium Tax Credit", "form-8962", "f8962.pdf"),
    _irs("8995", "Qualified Business Income Deduction Simplified Computation", "form-8995", "f8995--dft.pdf", "draft"),
    _irs("8995-A", "Qualified Business Income Deduction", "form-8995-a", "f8995a--dft.pdf", "draft"),
    _ny("IT-201", "Resident Income Tax Return", "it201", "instructions only", "it201i"),
    _ny("IT-203", "Nonresident and Part-Year Resident Income Tax Return", "it203", "instructions only", "it203i"),
    _ny("IT-196", "New York Resident, Nonresident, and Part-Year Resident Itemized Deductions", "it196", "instructions only", "it196i"),
    _ny("IT-214", "Claim for Real Property Tax Credit", "it214", "instructions only", "it214i"),
    _ny("IT-2", "Summary of W-2 Statements", "it2", instructions="it201i"),
    _ny("IT-1099-R", "Summary of Federal Form 1099-R Statements", "it1099r", instructions="it201i"),
    _ny("IT-201-ATT", "Other Tax Credits and Taxes", "it201att", instructions="it201i"),
    _ny("IT-203-B", "Nonresident and Part-Year Resident Income Allocation and College Tuition Itemized Deduction Worksheet", "it203b", instructions="it203i"),
    _ny("IT-112-R", "New York State Resident Credit", "it112r", instructions="it112ri"),
    _ny("IT-213", "Claim for Empire State Child Credit", "it213", instructions="it213i"),
    _ny("IT-215", "Claim for Earned Income Credit", "it215", instructions="it215i"),
    _ny("IT-216", "Claim for Child and Dependent Care Credit", "it216", instructions="it216i"),
    _ny("IT-217", "Claim for Farmers' School Tax Credit", "it217", instructions="it217i"),
    _ny("IT-219", "Credit for New York City Unincorporated Business Tax", "it219", instructions="it219i"),
    _ny("IT-225", "New York State Modifications", "it225", instructions="it225i"),
    _ny("IT-270", "New York City Income Tax Elimination Credit", "it270", instructions="it270i"),
    _ny("IT-272", "Claim for College Tuition Credit or Itemized Deduction", "it272", instructions="it272i"),
    _ny("IT-360.1", "Change of City Resident Status", "it360_1", instructions="it360-1i"),
    _ny("NYC-210", "Claim for New York City School Tax Credit", "nyc210", instructions="nyc210i"),
    Form("NYC-202", "Unincorporated Business Tax Return for Individuals", "New York City",
         "https://nyc.gov/site/finance/business/business-unincorporated-business-tax-ubt.page",
         "https://www.nyc.gov/assets/finance/downloads/pdf/25pdf/business_tax_forms/nyc-202_2025.pdf", "2025 form"),
    Form("NJ-1040", "New Jersey Resident Income Tax Return", "New Jersey", "https://www.nj.gov/treasury/taxation/prntgit.shtml", NJ + "1040.pdf", "final"),
    Form("Schedule NJ-COJ", "Credit for Income or Wage Taxes Paid to Other Jurisdiction", "New Jersey", "https://www.nj.gov/treasury/taxation/prntgit.shtml",
         NJ + "schedulenjcoj.pdf", "final"),
    Form("NJ-1040NR", "New Jersey Nonresident Income Tax Return", "New Jersey", "https://www.nj.gov/treasury/taxation/prntgit.shtml", NJ + "1040nr.pdf", "final"),
    Form("CT-1040", "Connecticut Resident Income Tax Return", "Connecticut",
         "https://portal.ct.gov/drs/drs-forms/current-year-forms/individual-income-tax-forms", CT + "ct-1040_1226.pdf", "final"),
    Form("PA-40", "Pennsylvania Personal Income Tax Return", "Pennsylvania", "https://www.pa.gov/agencies/revenue/forms-and-publications", None,
         "not located"),
]}
