"""Source documents the persona packets need beyond the bench's catalog: nine more IRS information returns and five client sheets.

Each joins the bench's catalog through `forms.register_form` and `render_pdf.register`, so it gets one schema, is scored by
`score.score_doc` and renders through the same fill, rasterize and degrade path as the bench's own forms.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from taibench import forms, render_html, render_pdf
from taibench.forms import BOOL, CODE, MONEY, TIN, F, addr_fields

IRS = render_pdf.IRS

PAYER = [F("payer_name", "Payer's name"), *addr_fields("payer", "Payer's"), F("payer_phone", "Payer's telephone number"), F("payer_tin", "Payer's TIN", TIN)]
RECIP = [F("recipient_name", "Recipient's name"), *addr_fields("recipient", "Recipient's"), F("recipient_tin", "Recipient's TIN", TIN)]
ACCT = [F("account_number", "Account number")]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]

K1099 = [F("filer_name", "Filer's name"), *addr_fields("filer", "Filer's"), F("filer_phone", "Filer's telephone number"), F("filer_tin", "Filer's TIN", TIN),
         F("filer_is_pse", "Filer is a payment settlement entity (PSE)", BOOL), F("filer_is_epf", "Filer is an electronic payment facilitator (EPF) or other third party", BOOL),
         F("payment_card", "Transactions reported are payment card", BOOL), F("third_party_network", "Transactions reported are third party network", BOOL),
         F("payee_name", "Payee's name"), *addr_fields("payee", "Payee's"), F("payee_tin", "Payee's TIN", TIN), F("pse_name_phone", "PSE's name and telephone number"),
         F("account_number", "Account number"), F("box1a_gross_amount", "Box 1a gross amount of payment card/third party network transactions", MONEY),
         F("box1b_card_not_present", "Box 1b card not present transactions", MONEY), F("box1c_cash_tips", "Box 1c cash tips", MONEY), F("box1d_ttoc", "Box 1d TTOC"),
         F("box2_mcc", "Box 2 merchant category code", CODE), F("box3_number_of_transactions", "Box 3 number of payment transactions"),
         F("box4_federal_withheld", "Box 4 federal income tax withheld", MONEY)]
K1099 += [F(f"box5{c}_{m}", f"Box 5{c} {m.title()}", MONEY) for c, m in zip("abcdefghijkl", MONTHS)]
K1099 += [F("box6_state_tax", "Box 6 state income tax withheld", MONEY), F("box7_state_id", "Box 7 state identification number"), F("box8_state", "Box 8 state")]

B1099 = PAYER + RECIP + ACCT + [
    F("cusip", "CUSIP number"), F("form_8949_box", "Applicable checkbox on Form 8949", CODE), F("box1a_description", "Box 1a description of property"),
    F("box1b_date_acquired", "Box 1b date acquired"), F("box1c_date_sold", "Box 1c date sold or disposed"), F("box1d_proceeds", "Box 1d proceeds", MONEY),
    F("box1e_cost_basis", "Box 1e cost or other basis", MONEY), F("box1f_accrued_market_discount", "Box 1f accrued market discount", MONEY),
    F("box1g_wash_sale_disallowed", "Box 1g wash sale loss disallowed", MONEY), F("box2_short_term", "Box 2 short-term gain or loss", BOOL),
    F("box2_long_term", "Box 2 long-term gain or loss", BOOL), F("box2_ordinary", "Box 2 ordinary", BOOL), F("box3_collectibles", "Box 3 proceeds from collectibles", BOOL),
    F("box3_qof", "Box 3 proceeds from QOF", BOOL), F("box4_federal_withheld", "Box 4 federal income tax withheld", MONEY),
    F("box5_noncovered", "Box 5 noncovered security", BOOL), F("box6_gross_proceeds", "Box 6 reported to IRS: gross proceeds", BOOL),
    F("box6_net_proceeds", "Box 6 reported to IRS: net proceeds", BOOL), F("box7_loss_not_allowed", "Box 7 loss not allowed based on amount in 1d", BOOL),
    F("box8_profit_closed_contracts", "Box 8 profit or (loss) realized on closed contracts", MONEY),
    F("box9_unrealized_prior", "Box 9 unrealized profit or (loss) on open contracts, prior year", MONEY),
    F("box10_unrealized_current", "Box 10 unrealized profit or (loss) on open contracts, this year", MONEY),
    F("box11_aggregate", "Box 11 aggregate profit or (loss) on contracts", MONEY), F("box12_basis_reported", "Box 12 basis reported to IRS", BOOL),
    F("box13_bartering", "Box 13 bartering", MONEY), F("box14_state", "Box 14 state name"), F("box15_state_id", "Box 15 state identification number"),
    F("box16_state_tax", "Box 16 state tax withheld", MONEY)]

G1099 = PAYER + RECIP + ACCT + [
    F("box1_unemployment", "Box 1 unemployment compensation", MONEY), F("box2_state_refund", "Box 2 state or local income tax refunds, credits, or offsets", MONEY),
    F("box3_tax_year", "Box 3 box 2 amount is for tax year"), F("box4_federal_withheld", "Box 4 federal income tax withheld", MONEY),
    F("box5_rtaa", "Box 5 RTAA payments", MONEY), F("box6_taxable_grants", "Box 6 taxable grants", MONEY), F("box7_agriculture_payments", "Box 7 agriculture payments", MONEY),
    F("box8_trade_or_business", "Box 8 box 2 is trade or business income", BOOL), F("box9_market_gain", "Box 9 market gain", MONEY),
    F("box10_family_leave", "Box 10 family leave benefits", MONEY), F("box11a_state", "Box 11a state"), F("box11b_state_id", "Box 11b state identification number"),
    F("box12_state_tax", "Box 12 state income tax withheld", MONEY)]

T1098 = [F("filer_name", "Filer's name"), *addr_fields("filer", "Filer's"), F("filer_phone", "Filer's telephone number"), F("filer_ein", "Filer's employer identification number", TIN),
         F("student_name", "Student's name"), *addr_fields("student", "Student's"), F("student_tin", "Student's TIN", TIN), F("account_number", "Service provider/account number"),
         F("box1_payments", "Box 1 payments received for qualified tuition and related expenses", MONEY), F("box4_prior_year_adjustments", "Box 4 adjustments made for a prior year", MONEY),
         F("box5_scholarships", "Box 5 scholarships or grants", MONEY), F("box6_prior_year_scholarship_adjustments", "Box 6 adjustments to scholarships or grants for a prior year", MONEY),
         F("box7_next_year_period", "Box 7 box 1 includes amounts for an academic period beginning January-March of next year", BOOL),
         F("box8_half_time", "Box 8 at least half-time student", BOOL), F("box9_graduate", "Box 9 graduate student", BOOL),
         F("box10_insurance_refund", "Box 10 insurance contract reimbursement/refund", MONEY)]

E1098 = [F("lender_name", "Recipient's/lender's name"), *addr_fields("lender", "Recipient's/lender's"), F("lender_phone", "Lender's telephone number"),
         F("lender_tin", "Recipient's TIN", TIN), F("borrower_name", "Borrower's name"), *addr_fields("borrower", "Borrower's"), F("borrower_tin", "Borrower's TIN", TIN),
         F("account_number", "Account number"), F("box1_student_loan_interest", "Box 1 student loan interest received by lender", MONEY),
         F("box2_excludes_fees", "Box 2 box 1 does not include loan origination fees and/or capitalized interest", BOOL)]

SA1099 = [F("payer_name", "Trustee's/payer's name"), *addr_fields("payer", "Trustee's/payer's"), F("payer_phone", "Payer's telephone number"), F("payer_tin", "Payer's TIN", TIN)] + RECIP + ACCT + [
    F("box1_gross_distribution", "Box 1 gross distribution", MONEY), F("box2_earnings_on_excess", "Box 2 earnings on excess contributions", MONEY),
    F("box3_distribution_code", "Box 3 distribution code", CODE), F("box4_fmv_date_of_death", "Box 4 FMV on date of death", MONEY),
    F("box5_hsa", "Box 5 HSA", BOOL), F("box5_archer_msa", "Box 5 Archer MSA", BOOL), F("box5_ma_msa", "Box 5 MA MSA", BOOL)]

SA5498 = [F("trustee_name", "Trustee's name"), *addr_fields("trustee", "Trustee's"), F("trustee_phone", "Trustee's telephone number"), F("trustee_tin", "Trustee's TIN", TIN),
          F("participant_name", "Participant's name"), *addr_fields("participant", "Participant's"), F("participant_tin", "Participant's TIN", TIN), F("account_number", "Account number"),
          F("box1_archer_contributions", "Box 1 employee's or self-employed person's Archer MSA contributions", MONEY),
          F("box2_total_contributions", "Box 2 total contributions made in the calendar year", MONEY),
          F("box3_next_year_contributions", "Box 3 total contributions made in the subsequent year for the calendar year", MONEY),
          F("box4_rollover", "Box 4 rollover contributions", MONEY), F("box5_fmv", "Box 5 fair market value of HSA, Archer MSA, or MA MSA", MONEY),
          F("box6_hsa", "Box 6 HSA", BOOL), F("box6_archer_msa", "Box 6 Archer MSA", BOOL), F("box6_ma_msa", "Box 6 MA MSA", BOOL)]

A1095 = [F("box1_marketplace_id", "Line 1 marketplace identifier"), F("box2_policy_number", "Line 2 marketplace-assigned policy number"), F("box3_issuer", "Line 3 policy issuer's name"),
         F("box4_recipient_name", "Line 4 recipient's name"), F("box5_recipient_ssn", "Line 5 recipient's SSN", TIN), F("box6_recipient_dob", "Line 6 recipient's date of birth"),
         F("box7_spouse_name", "Line 7 recipient's spouse's name"), F("box8_spouse_ssn", "Line 8 recipient's spouse's SSN", TIN), F("box9_spouse_dob", "Line 9 recipient's spouse's date of birth"),
         F("box10_policy_start", "Line 10 policy start date"), F("box11_policy_end", "Line 11 policy termination date"), F("box12_street", "Line 12 street address"),
         F("box13_city", "Line 13 city or town"), F("box14_state", "Line 14 state or province"), F("box15_country_zip", "Line 15 country and ZIP or foreign postal code")]
for _r in range(1, 6):
    A1095 += [F(f"covered{_r}_name", f"Line {15 + _r} covered individual name"), F(f"covered{_r}_ssn", f"Line {15 + _r} covered individual SSN", TIN),
              F(f"covered{_r}_dob", f"Line {15 + _r} covered individual date of birth"), F(f"covered{_r}_start", f"Line {15 + _r} coverage start date"),
              F(f"covered{_r}_end", f"Line {15 + _r} coverage termination date")]
for _i, _m in enumerate(MONTHS):
    A1095 += [F(f"{_m}_premium", f"Line {21 + _i} {_m.title()} column A monthly enrollment premium", MONEY),
              F(f"{_m}_slcsp", f"Line {21 + _i} {_m.title()} column B second lowest cost silver plan premium", MONEY),
              F(f"{_m}_aptc", f"Line {21 + _i} {_m.title()} column C advance payment of premium tax credit", MONEY)]
A1095 += [F("total_premium", "Line 33 annual total, column A", MONEY), F("total_slcsp", "Line 33 annual total, column B", MONEY), F("total_aptc", "Line 33 annual total, column C", MONEY)]

VLI1098 = [F("lender_name", "Recipient's/lender's name"), *addr_fields("lender", "Lender's"), F("lender_phone", "Lender's telephone number"), F("lender_tin", "Lender's TIN", TIN),
           F("payer_name", "Payer of record's name"), *addr_fields("payer", "Payer of record's"), F("payer_tin", "Payer of record's TIN", TIN), F("account_number", "Account number"),
           F("box1_interest", "Box 1 vehicle loan interest received by lender", MONEY), F("box2a_year", "Box 2a vehicle year"), F("box2b_make", "Box 2b make"),
           F("box2c_model", "Box 2c model"), F("box2d_vin", "Box 2d VIN", CODE), F("box3a_origination_date", "Box 3a loan origination date"),
           F("box3b_acquisition_date", "Box 3b loan acquisition date"), F("box4_outstanding_principal", "Box 4 outstanding principal", MONEY),
           F("box5_refund", "Box 5 refund of overpaid interest", MONEY), F("box6_original_use", "Box 6 original use of the vehicle began with the payer of record", BOOL),
           F("box7_us_final_assembly", "Box 7 final assembly occurred within the United States", BOOL)]

# Client sheets: what a client brings when no information return exists. Amounts are the client's yearly totals.
RENT_LEDGER = [F("owner_name", "Owner's name"), F("property_address", "Rental property address"), F("rented_days", "Days rented at fair rental price"),
               F("personal_days", "Days of personal use"), F("rents_received", "Rents received", MONEY), F("advertising", "Advertising", MONEY),
               F("cleaning_maintenance", "Cleaning and maintenance", MONEY), F("insurance", "Insurance", MONEY), F("legal_professional", "Legal and other professional fees", MONEY),
               F("management_fees", "Management fees", MONEY), F("repairs", "Repairs", MONEY), F("supplies", "Supplies", MONEY), F("taxes", "Property taxes", MONEY),
               F("utilities", "Utilities", MONEY), F("hoa_fees", "Condominium or HOA fees", MONEY), F("depreciation", "Depreciation from the prior-year schedule", MONEY)]
MILEAGE_LOG = [F("driver_name", "Driver's name"), F("vehicle", "Vehicle year, make and model"), F("placed_in_service", "Date placed in service for business"),
               F("business_miles_jan_jun", "Business miles January 1 to June 30"), F("business_miles_jul_dec", "Business miles July 1 to December 31"),
               F("commuting_miles", "Commuting miles"), F("other_miles", "Other personal miles"), F("total_miles", "Total miles driven"),
               F("parking_tolls", "Business parking fees and tolls", MONEY)]
CARE_STATEMENT = [F("provider_name", "Care provider's name"), F("provider_address", "Care provider's address"), F("provider_tin", "Care provider's taxpayer identification number", TIN),
                  F("parent_name", "Parent or payer's name"), F("care_recipient", "Name of the person cared for"), F("care_period", "Period of care"),
                  F("amount_paid", "Total amount paid for care", MONEY)]
BUSINESS_LEDGER = [F("owner_name", "Owner's name"), F("business_name", "Business name"), F("principal_activity", "Principal business or profession"),
                   F("business_code", "Principal business code", CODE), F("receipts_not_on_1099", "Gross receipts not reported on a 1099", MONEY),
                   F("returns_allowances", "Returns and allowances", MONEY), F("inventory_begin", "Inventory at beginning of year", MONEY),
                   F("purchases", "Purchases of goods for resale", MONEY), F("inventory_end", "Inventory at end of year", MONEY),
                   F("advertising", "Advertising", MONEY), F("commissions_fees", "Commissions and fees", MONEY), F("contract_labor", "Contract labor", MONEY),
                   F("insurance", "Business insurance", MONEY), F("legal_professional", "Legal and professional services", MONEY), F("office_expense", "Office expense", MONEY),
                   F("equipment_rent", "Rent of vehicles, machinery and equipment", MONEY), F("other_rent", "Rent of other business property", MONEY),
                   F("repairs", "Repairs and maintenance", MONEY), F("supplies", "Supplies", MONEY), F("taxes_licenses", "Taxes and licenses", MONEY),
                   F("travel", "Travel", MONEY), F("meals", "Business meals (full amount)", MONEY), F("utilities", "Utilities", MONEY),
                   F("software_subscriptions", "Software and subscriptions", MONEY), F("phone_internet", "Phone and internet (business share)", MONEY),
                   F("equipment_purchases", "Equipment bought and placed in service this year", MONEY),
                   F("health_insurance", "Health insurance premiums paid for self and family", MONEY), F("sep_contribution", "SEP-IRA contribution for the year", MONEY),
                   F("home_total_sqft", "Home total square feet"), F("office_sqft", "Square feet used regularly and only for business")]
FARM_LEDGER = [F("owner_name", "Owner's name"), F("farm_name", "Farm name"), F("principal_product", "Principal crop or activity"), F("business_code", "Agricultural activity code", CODE),
               F("sales_raised", "Sales of livestock, produce and grain raised", MONEY), F("custom_hire_income", "Custom hire (machine work) income", MONEY),
               F("chemicals", "Chemicals", MONEY), F("feed", "Feed", MONEY), F("fertilizers", "Fertilizers and lime", MONEY), F("freight", "Freight and trucking", MONEY),
               F("fuel", "Gasoline, fuel and oil", MONEY), F("insurance", "Insurance (other than health)", MONEY), F("labor_hired", "Labor hired", MONEY),
               F("repairs", "Repairs and maintenance", MONEY), F("seeds", "Seeds and plants", MONEY), F("supplies", "Supplies", MONEY), F("taxes", "Taxes", MONEY),
               F("utilities", "Utilities", MONEY), F("veterinary", "Veterinary, breeding and medicine", MONEY), F("depreciation", "Depreciation from the prior-year schedule", MONEY),
               F("school_taxes_paid", "School district property taxes paid on qualified agricultural property", MONEY),
               F("qualified_acres", "Acres of qualified agricultural property")]

SOURCES = {
    "1099k": (K1099, "Form 1099-K Payment Card and Third Party Network Transactions"),
    "1099b": (B1099, "Form 1099-B Proceeds From Broker and Barter Exchange Transactions"),
    "1099g": (G1099, "Form 1099-G Certain Government Payments"),
    "1098t": (T1098, "Form 1098-T Tuition Statement"),
    "1098e": (E1098, "Form 1098-E Student Loan Interest Statement"),
    "1099sa": (SA1099, "Form 1099-SA Distributions From an HSA, Archer MSA, or Medicare Advantage MSA"),
    "5498sa": (SA5498, "Form 5498-SA HSA, Archer MSA, or Medicare Advantage MSA Information"),
    "1095a": (A1095, "Form 1095-A Health Insurance Marketplace Statement"),
    "1098vli": (VLI1098, "Form 1098-VLI Vehicle Loan Interest Statement"),
    "rent_ledger": (RENT_LEDGER, "a landlord's yearly rental income and expense summary for one property"),
    "mileage_log": (MILEAGE_LOG, "a vehicle mileage log summary for one year"),
    "care_statement": (CARE_STATEMENT, "a child or dependent care provider's yearly statement of amounts paid"),
    "business_ledger": (BUSINESS_LEDGER, "a sole proprietor's yearly income and expense summary"),
    "farm_ledger": (FARM_LEDGER, "a farmer's yearly income and expense summary"),
}
SHEETS = {"rent_ledger": "Rental income and expenses", "mileage_log": "Vehicle mileage log", "care_statement": "Dependent care provider statement",
          "business_ledger": "Business income and expenses", "farm_ledger": "Farm income and expenses"}

# Layouts: blank PDF, zero-based Copy B page, share of the page height the copy fills, and its "for calendar year" widget.
# The 1099-B, 1098-T, 1098-E and 1095-A copies at irs-pdf are being replaced by 2027 revisions; the irs-prior copies stay 2026.
BLANKS = {
    "irs_1099k": (IRS + "irs-pdf/f1099k.pdf", [3], 0.5, "f2_1"),
    "irs_1099b_2026": (IRS + "irs-prior/f1099b--2026.pdf", [3], 0.5, None),
    "irs_1099g": (IRS + "irs-pdf/f1099g.pdf", [3], 0.5, "f2_1"),
    "irs_1098t_2026": (IRS + "irs-prior/f1098t--2026.pdf", [2], 0.5, None),
    "irs_1098e_2026": (IRS + "irs-prior/f1098e--2026.pdf", [2], 0.5, None),
    "irs_1099sa": (IRS + "irs-pdf/f1099sa.pdf", [1], 0.5, "f1_1"),
    "irs_5498sa": (IRS + "irs-pdf/f5498sa.pdf", [1], 0.5, "f1_1"),
    "irs_1095a_2026": (IRS + "irs-prior/f1095a--2026.pdf", [0], 1.0, None),
    "irs_1098vli": (IRS + "irs-pdf/f1098vli.pdf", [2], 0.5, "f2_1"),
}
LAYOUT_OF = {"1099k": "irs_1099k", "1099b": "irs_1099b_2026", "1099g": "irs_1099g", "1098t": "irs_1098t_2026", "1098e": "irs_1098e_2026",
             "1099sa": "irs_1099sa", "5498sa": "irs_5498sa", "1095a": "irs_1095a_2026", "1098vli": "irs_1098vli",
             "rent_ledger": "client_sheet", "mileage_log": "client_sheet", "care_statement": "client_sheet", "business_ledger": "client_sheet", "farm_ledger": "client_sheet"}


def _put(d, widget, value):
    if value not in (None, "", False):
        d[widget] = str(value)


def _party(d, p, widgets):
    """Fill a name/street/room/city/phone/state/country/ZIP block from a meta party; `widgets` names them in that order (None skips)."""
    for w, v in zip(widgets, (p["name"], p["addr_street"], p.get("addr_room"), p["addr_city"], p.get("phone"), p["addr_state"], None, p["addr_zip"])):
        if w:
            _put(d, w, v)


def _map(d, t, pairs):
    for key, w in pairs.items():
        _put(d, w, t.get(key))


def _1099k_values(t, meta, layout):
    d, checks = {}, set()
    _party(d, meta["payer"], ["f2_2", "f2_3", "f2_4", "f2_5", "f2_6", "f2_7", None, "f2_9"])
    r = meta["recipient"]
    d.update({"f2_13": r["addr_street"], "f2_15": r["addr_city"], "f2_16": r["addr_state"], "f2_18": r["addr_zip"]})
    _map(d, t, {"filer_tin": "f2_10", "payee_tin": "f2_11", "payee_name": "f2_12", "pse_name_phone": "f2_19", "account_number": "f2_20",
                "box1a_gross_amount": "f2_21", "box1b_card_not_present": "f2_22", "box1c_cash_tips": "f2_23", "box1d_ttoc": "f2_24", "box2_mcc": "f2_26",
                "box3_number_of_transactions": "f2_27", "box4_federal_withheld": "f2_28", "box6_state_tax": "f2_41", "box7_state_id": "f2_43", "box8_state": "f2_45"})
    for i, (c, m) in enumerate(zip("abcdefghijkl", MONTHS)):
        _put(d, f"f2_{29 + i}", t.get(f"box5{c}_{m}"))
    for key, w in (("filer_is_pse", "c2_2"), ("filer_is_epf", "c2_3"), ("payment_card", "c2_4"), ("third_party_network", "c2_5")):
        if t.get(key):
            checks.add(w)
    return d, checks


_B = "topmostSubform[0].CopyB[0].RightCol[0]."


def _1099b_values(t, meta, layout):
    d, checks = {}, set()
    p, r = meta["payer"], meta["recipient"]
    d.update({"f2_1": p["name"], "f2_2": p["addr_street"], "f2_4": p["addr_city"], "f2_5": p["phone"], "f2_6": p["addr_state"], "f2_8": p["addr_zip"],
              "f2_12": r["addr_street"], "f2_14": r["addr_city"], "f2_15": r["addr_state"], "f2_17": r["addr_zip"]})
    _map(d, t, {"payer_tin": "f2_9", "recipient_tin": "f2_10", "recipient_name": "f2_11", "account_number": "f2_18", "cusip": "f2_19", "form_8949_box": "f2_20",
                "box1a_description": "f2_21", "box1b_date_acquired": "f2_22", "box1c_date_sold": "f2_23", "box1d_proceeds": "f2_24", "box1e_cost_basis": "f2_25",
                "box1f_accrued_market_discount": "f2_26", "box1g_wash_sale_disallowed": "f2_27", "box4_federal_withheld": "f2_28", "box8_profit_closed_contracts": "f2_29",
                "box9_unrealized_prior": "f2_30", "box10_unrealized_current": "f2_31", "box11_aggregate": "f2_32", "box13_bartering": "f2_33",
                "box14_state": "f2_34", "box15_state_id": "f2_36", "box16_state_tax": "f2_38"})
    # Sibling check boxes share a short name (c2_4[0..2]), so each is named in full to mark only its own box.
    for key, w in (("box2_short_term", _B + "Box2[0].c2_4[0]"), ("box2_long_term", _B + "Box2[0].c2_4[1]"), ("box2_ordinary", _B + "Box2[0].c2_4[2]"),
                   ("box3_collectibles", _B + "c2_5[0]"), ("box3_qof", _B + "c2_5[1]"), ("box5_noncovered", "c2_6"), ("box6_gross_proceeds", _B + "Box6[0].c2_7[0]"),
                   ("box6_net_proceeds", _B + "Box6[0].c2_7[1]"), ("box7_loss_not_allowed", "c2_8"), ("box12_basis_reported", "c2_9")):
        if t.get(key):
            checks.add(w)
    return d, checks


def _1099g_values(t, meta, layout):
    d, checks = {}, set()
    p, r = meta["payer"], meta["recipient"]
    d.update({"f2_2": p["name"], "f2_3": p["addr_street"], "f2_5": p["addr_city"], "f2_6": p["addr_state"], "f2_8": p["addr_zip"], "f2_9": p["phone"],
              "f2_13": r["addr_street"], "f2_15": r["addr_city"], "f2_16": r["addr_state"], "f2_18": r["addr_zip"]})
    _map(d, t, {"payer_tin": "f2_10", "recipient_tin": "f2_11", "recipient_name": "f2_12", "account_number": "f2_19", "box1_unemployment": "f2_20",
                "box2_state_refund": "f2_21", "box3_tax_year": "f2_22", "box4_federal_withheld": "f2_23", "box5_rtaa": "f2_24", "box6_taxable_grants": "f2_25",
                "box7_agriculture_payments": "f2_26", "box9_market_gain": "f2_27", "box10_family_leave": "f2_28", "box11a_state": "f2_29", "box11b_state_id": "f2_31",
                "box12_state_tax": "f2_33"})
    if t.get("box8_trade_or_business"):
        checks.add("c2_3")
    return d, checks


def _1098t_values(t, meta, layout):
    d, checks = {}, set()
    p, r = meta["payer"], meta["recipient"]
    d.update({"f2_1": p["name"], "f2_2": p["addr_street"], "f2_4": p["addr_city"], "f2_5": p["addr_state"], "f2_7": p["addr_zip"], "f2_8": p["phone"],
              "f2_12": r["addr_street"], "f2_14": r["addr_city"], "f2_15": r["addr_state"], "f2_17": r["addr_zip"]})
    _map(d, t, {"filer_ein": "f2_9", "student_tin": "f2_10", "student_name": "f2_11", "account_number": "f2_18", "box1_payments": "f2_19",
                "box4_prior_year_adjustments": "f2_20", "box5_scholarships": "f2_21", "box6_prior_year_scholarship_adjustments": "f2_22", "box10_insurance_refund": "f2_23"})
    for key, w in (("box7_next_year_period", "c2_3"), ("box8_half_time", "c2_4"), ("box9_graduate", "c2_5")):
        if t.get(key):
            checks.add(w)
    return d, checks


def _1098e_values(t, meta, layout):
    d, checks = {}, set()
    p, r = meta["payer"], meta["recipient"]
    d.update({"f2_1": p["name"], "f2_2": p["addr_street"], "f2_4": p["addr_city"], "f2_5": p["addr_state"], "f2_7": p["addr_zip"], "f2_8": p["phone"],
              "f2_12": r["addr_street"], "f2_14": r["addr_city"], "f2_15": r["addr_state"], "f2_17": r["addr_zip"]})
    _map(d, t, {"lender_tin": "f2_9", "borrower_tin": "f2_10", "borrower_name": "f2_11", "account_number": "f2_18", "box1_student_loan_interest": "f2_19"})
    if t.get("box2_excludes_fees"):
        checks.add("c2_2")
    return d, checks


def _1099sa_values(t, meta, layout):
    d, checks = {}, set()
    p, r = meta["payer"], meta["recipient"]
    d["f1_2"] = "\n".join([p["name"], p["addr_street"], f"{p['addr_city']}, {p['addr_state']} {p['addr_zip']}", p["phone"]])
    d.update({"f1_6": r["addr_street"], "f1_7": f"{r['addr_city']}, {r['addr_state']} {r['addr_zip']}"})
    _map(d, t, {"payer_tin": "f1_3", "recipient_tin": "f1_4", "recipient_name": "f1_5", "account_number": "f1_8", "box1_gross_distribution": "f1_9",
                "box2_earnings_on_excess": "f1_10", "box3_distribution_code": "f1_11", "box4_fmv_date_of_death": "f1_12"})
    for key, i in (("box5_hsa", 0), ("box5_archer_msa", 1), ("box5_ma_msa", 2)):
        if t.get(key):
            checks.add(f"Form1099-SA[0].CopyB[0].RightCol[0].c1_2[{i}]")
    return d, checks


def _5498sa_values(t, meta, layout):
    d, checks = {}, set()
    p, r = meta["payer"], meta["recipient"]
    d.update({"f1_2": p["name"], "f1_3": p["addr_street"], "f1_5": p["addr_city"], "f1_6": p["addr_state"], "f1_8": p["addr_zip"], "f1_9": p["phone"],
              "f1_13": r["addr_street"], "f1_15": r["addr_city"], "f1_16": r["addr_state"], "f1_18": r["addr_zip"]})
    _map(d, t, {"trustee_tin": "f1_10", "participant_tin": "f1_11", "participant_name": "f1_12", "account_number": "f1_19", "box1_archer_contributions": "f1_20",
                "box2_total_contributions": "f1_21", "box3_next_year_contributions": "f1_22", "box4_rollover": "f1_23", "box5_fmv": "f1_24"})
    for key, i in (("box6_hsa", 0), ("box6_archer_msa", 1), ("box6_ma_msa", 2)):
        if t.get(key):
            checks.add(f"topmostSubform[0].CopyB[0].RightCol[0].c1_2[{i}]")
    return d, checks


def _1095a_values(t, meta, layout):
    d = {}
    keys = [f.key for f in A1095]
    for i, key in enumerate(keys[:15]):
        _put(d, f"f1_{i + 1}", t.get(key))
    for r in range(5):
        for j, part in enumerate(("name", "ssn", "dob", "start", "end")):
            _put(d, f"f1_{16 + 5 * r + j}", t.get(f"covered{r + 1}_{part}"))
    for i, mo in enumerate(MONTHS):
        for j, part in enumerate(("premium", "slcsp", "aptc")):
            _put(d, f"f1_{41 + 3 * i + j}", t.get(f"{mo}_{part}"))
    for j, part in enumerate(("premium", "slcsp", "aptc")):
        _put(d, f"f1_{77 + j}", t.get(f"total_{part}"))
    return d, set()


def _1098vli_values(t, meta, layout):
    d, checks = {}, set()
    _party(d, meta["payer"], ["f2_2", "f2_3", "f2_4", "f2_5", "f2_6", "f2_7", None, "f2_9"])
    r = meta["recipient"]
    d.update({"f2_13": r["addr_street"], "f2_15": r["addr_city"], "f2_16": r["addr_state"], "f2_18": r["addr_zip"]})
    _map(d, t, {"lender_tin": "f2_10", "payer_tin": "f2_11", "payer_name": "f2_12", "account_number": "f2_19", "box1_interest": "f2_20", "box2a_year": "f2_21",
                "box2b_make": "f2_22", "box2c_model": "f2_23", "box2d_vin": "f2_24", "box3a_origination_date": "f2_25", "box3b_acquisition_date": "f2_26",
                "box4_outstanding_principal": "f2_27", "box5_refund": "f2_28"})
    for key, w in (("box6_original_use", "c2_2"), ("box7_us_final_assembly", "c2_3")):
        if t.get(key):
            checks.add(w)
    return d, checks


VALUES = {"irs_1099k": _1099k_values, "irs_1099b_2026": _1099b_values, "irs_1099g": _1099g_values, "irs_1098t_2026": _1098t_values,
          "irs_1098e_2026": _1098e_values, "irs_1099sa": _1099sa_values, "irs_5498sa": _5498sa_values, "irs_1095a_2026": _1095a_values,
          "irs_1098vli": _1098vli_values}


def client_sheet(t: dict, meta: dict, rng: random.Random) -> list[bytes]:
    """A client's own summary sheet: a titled table of label and amount, in one of the bench's print styles."""
    font, accent = rng.choice(render_html.STYLES)
    fields = SOURCES[meta["form_type"]][0]
    esc = render_html.esc
    head = "".join(f"<tr><th>{esc(f.label)}</th><td>{esc(t[f.key])}</td></tr>" for f in fields if f.kind != MONEY)
    rows = "".join(f"<tr><td>{esc(f.label)}</td><td class=n>{'$' + esc(t[f.key]) if t[f.key] else '&mdash;'}</td></tr>" for f in fields if f.kind == MONEY)
    css = f"""body{{font-family:{font};font-size:11pt}} h1{{color:{accent};font-size:17pt;margin:0 0 4px}} .sub{{color:#555;margin-bottom:14px}}
    table{{width:100%;border-collapse:collapse;margin-bottom:16px}} th{{text-align:left;width:45%;font-weight:normal;color:#444;padding:4px 6px;border-bottom:1px solid #ccc}}
    td{{padding:5px 6px;border-bottom:1px solid #ddd}} .n{{text-align:right;font-family:'Courier New',monospace;width:30%}} .note{{font-size:9pt;color:#555}}"""
    body = (f"<h1>{esc(SHEETS[meta['form_type']])} &mdash; 2026</h1><div class=sub>Prepared by {esc(meta.get('prepared_by', 'the client'))} for the tax preparer</div>"
            f"<table>{head}</table><table>{rows}</table><p class=note>Totals for January 1 to December 31, 2026. Receipts and statements are kept on file.</p>")
    return [render_html.to_pdf(render_html._page(body, css))]


def _schema(form_type):
    fields, title = SOURCES[form_type]
    return lambda: {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": f"tax-intake/{form_type}", **forms._obj(fields, title)}


def _leaves(fields):
    return lambda t: ((f.key, t[f.key], f) for f in fields)


def register():
    """Add the source types to the bench's catalog; safe to call more than once."""
    for ft, (fields, title) in SOURCES.items():
        forms.register_form(ft, title, _schema(ft), _leaves(fields), None, fields)
    # The bench refuses a blank whose SHA-256 is not pinned, because irs.gov repoints its current URLs at a new year;
    # these pins are the copies the packets were built and checked on.
    render_pdf.BLANK_HASHES.update(json.loads((Path(__file__).parent / "blanks.json").read_text()))
    for layout, (url, pages, crop, year) in BLANKS.items():
        render_pdf.register(layout, url, pages, crop, VALUES[layout], year)
    render_html.RENDERERS["client_sheet"] = client_sheet

