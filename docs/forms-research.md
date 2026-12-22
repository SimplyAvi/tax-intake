# Forms research: which federal, New York and neighbouring-state forms each tax situation needs (tax year 2026)

This is the research behind the persona data set in `personas/` and the rules in `taxsim/rules.py` and `taxsim/routing.py`.
Every fact comes from an official page or PDF on irs.gov, tax.ny.gov, nyc.gov, nj.gov or portal.ct.gov, read on 2026-12-21,
and is cited beside it; anything that could not be confirmed is marked **unconfirmed**. `taxsim/catalog.py` keeps one link per
form and its 2026 status, and `docs/coverage.md` shows which persona exercises which form.

Contents:

1. Found while building the personas (line numbers and rules checked against the 2026 forms after this research)
2. Federal individual income tax forms
3. New York State, New York City and Yonkers, with New Jersey and Connecticut commuter returns
4. Pennsylvania

## 1. Found while building the personas

These were checked against the 2026 form PDFs or HTML instructions while writing the answer keys, and the code uses them.

| Item | What the 2026 source says | Source |
|---|---|---|
| Schedule C lines 27a and 27b | 27a is the energy efficient commercial buildings deduction; other expenses (software, phone) go on 27b. | https://www.irs.gov/pub/irs-pdf/f1040sc.pdf |
| Schedule C Part IV (lines 43 to 44c) | Only for a vehicle when Form 4562 is not otherwise required. With a 4562 (section 179 equipment, as for the contractor persona), the vehicle goes on Form 4562 Part V, line 30(a). | https://www.irs.gov/pub/irs-pdf/f1040sc.pdf ; https://www.irs.gov/pub/irs-dft/f4562--dft.pdf |
| Schedule F 2026 numbering | Interest is lines 21a to 21c and rent or lease is 24a and 24b; depreciation 14, feed 16, labor 22, taxes 29. | https://www.irs.gov/pub/irs-pdf/f1040sf.pdf |
| Schedule E | Mortgage interest line 12, taxes 16, depreciation 18, other 19; other interest is split into 13a (vehicle loan) and 13b (other). | https://www.irs.gov/pub/irs-pdf/f1040se.pdf |
| Schedule 1-A columns | Line 4 tips by employer: (i) name, (ii) EIN, (iii) W-2 code TP. Line 6 self-employed tips: (vi) payer TIN, (vii) 1099-NEC box 1b. Line 16 overtime: W-2 code TT in the same three columns. Line 28 car loan: (i) VIN, (iii) interest. | https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf |
| Form 2441 | Providers on lines 1a to 1e; dependent care benefits (W-2 box 10) on line 12; the expense limit on line 27 stays $3,000 for one person and $6,000 for two or more. | https://www.irs.gov/pub/irs-pdf/f2441.pdf |
| Form 8863 Part III | Student name line 20, SSN line 21, institution line 22a(1). | https://www.irs.gov/pub/irs-pdf/f8863.pdf |
| Form 8889 | Coverage line 1, your contributions line 2, employer contributions (W-2 code W) line 9, distributions (1099-SA) line 14a, qualified medical expenses line 15. | https://www.irs.gov/pub/irs-pdf/f8889.pdf |
| Form 8959 | Line 1 is W-2 box 5 Medicare wages; line 19 is W-2 box 6 Medicare tax withheld. | https://www.irs.gov/pub/irs-pdf/f8959.pdf |
| Form 8962 | Annual totals from the 1095-A go on line 11 columns (a), (b) and (f). | https://www.irs.gov/pub/irs-pdf/f8962.pdf |
| IT-216 (NY child care credit) | Expenses paid through a dependent care benefit plan are excluded; full-year residents on IT-201 only. | H26 `it216i-2026.htm` |
| IT-214 (real property tax credit) | Line 7 lists each person 65 or older on January 1, 2027, which raises the most the credit can be from $75 to $375; line 8 is federal adjusted gross income, which must be $18,000 or less. | H26 `it214i-2026.htm` ; the 2025 form https://www.tax.ny.gov/pdf/2025/inc/it214_2025_fill_in.pdf for the line layout |
| IT-201 and IT-203 city tax lines | IT-201 line 47a New York City resident tax, line 50 part-year city resident tax, line 55 Yonkers resident surcharge; IT-203 line 51 part-year city resident tax. Withholding: IT-201 lines 72 to 74, IT-203 lines 62 to 64. | H26 `it201i-2026.htm` ; H26 `it203i-2026.htm` |
| Whole dollars on New York State forms | "When you enter amounts on your return, enter whole dollar amounts only. This includes amounts on any credit forms, schedules, or other forms you submit with your New York State return. Do not enter any cent amounts. We preprinted the zeros in that box." Under 50 cents drops ($1.39 becomes $1); 50 cents or more goes up ($2.50 becomes $3). IT-2, IT-1099-R and IT-214 print the same rule, so each W-2 and 1099-R record is rounded before its total reaches IT-201 lines 72 to 74 or IT-203 lines 62 to 64. | H26 `it201i-2026.htm` and `it203i-2026.htm` ; https://www.tax.ny.gov/pdf/2026/inc/it2_2026_fill_in.pdf ; https://www.tax.ny.gov/pdf/2026/inc/it1099r_2026_fill_in.pdf |
| IT-217 (farmers' school tax credit) | The 2026 form is published; line 10 is eligible school taxes paid. | https://www.tax.ny.gov/pdf/2026/inc/it217_2026_fill_in.pdf |
| NYC-202 | No 2026 form yet; the rules use the 2025 filing threshold of more than $95,000 gross income. | https://www.nyc.gov/assets/finance/downloads/pdf/25pdf/business_tax_forms/nyc-202_2025.pdf |

H26 is https://www.tax.ny.gov/forms/html-instructions/2026/it/ followed by the file name.

## 2. Federal individual income tax forms for tax year 2026 (returns filed in early 2027)

Research date: 2026-12-21. Every fact below comes from an irs.gov page or PDF that was downloaded on that date. Figures marked **unconfirmed** could not be found in an irs.gov source.

How to read this file:

- **Final** means the PDF at `https://www.irs.gov/pub/irs-pdf/<file>.pdf` was checked by extracting its text and is the 2026 revision.
- **Draft** means only `https://www.irs.gov/pub/irs-dft/<file>--dft.pdf` exists for 2026. Line numbers and wording can still change.
- Information returns (1099, 1098 and 5498 series) are now mostly "continuous use" forms. They carry a revision date such as "Rev. December 2026" instead of a tax year.
- Schedules 1, 1-A, 2, 3 and 3-A have no About page of their own; each of those URLs returns 404. They are covered by `https://www.irs.gov/forms-pubs/about-form-1040`.
- SSA-1099 is issued by the Social Security Administration. It has no irs.gov About page or PDF.

### Release status (as of 2026-12-21)

| Status | Forms |
|---|---|
| 2026 final posted | 1040, 1040-SR, Schedules 1, 1-A, 2, 3, B, C, D, E, EIC, H, SE, 8812; 1040-ES; 1095-A; 1116; 2441; 4137; 7206; 8582; 8829; 8863; 8889; 8959; 8960; 8962; W-2 (2026 copy is under irs-prior); W-2/W-3 General Instructions; 1099-NEC, 1099-MISC, 1099-K, 1099-G, 1099-R, 1098-VLI, 5498-SA (all Rev. Dec 2026 or 2026); 1098-T, 1098-E (2026) |
| Still only a 2026 draft (the irs-pdf copy is the 2025 form) | Schedule A, Form 4562, Form 8949, Form 8995, Form 8995-A, Form 2210, Form 1040 instructions (i1040gi) and most 2026 form instructions |
| Draft only, never released as a final | Schedule 3-A (new "Federal Public Benefit" schedule). `https://www.irs.gov/pub/irs-pdf/f1040s3a.pdf` returns 404 |
| No 2026 instructions at all (not even a draft) | Form 4562 instructions, Form 8949 instructions, Form 2210 instructions. The only versions are 2025 |
| Already 2027 at the irs-pdf URL | `https://www.irs.gov/pub/irs-pdf/fw2.pdf` (2027 W-2, adds box 14c "Saver's Match") and `https://www.irs.gov/pub/irs-pdf/f1099b.pdf`. Use the irs-prior `--2026` copies |
| Not yet released | Form 5498-TA (Trump account information return). IRB 2026-30 lists it as not yet released |

---

### Part 1: Forms by situation

#### 0. Core return (applies to every situation)

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1040 / 1040-SR | Must file if gross income reaches the Chart A amount in the 1040 instructions: single $16,100 (65+: $18,150); MFJ $32,200 / $33,850 / $35,500 (none, one or both spouses 65+); MFS $5; HOH $24,150 (65+: $26,200); QSS $32,200 (65+: $33,850). The return is due April 15, 2027. | https://www.irs.gov/forms-pubs/about-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040.pdf ; 1040-SR: https://www.irs.gov/pub/irs-pdf/f1040s.pdf ; 2026 instructions (draft only): https://www.irs.gov/pub/irs-dft/i1040gi--dft.pdf | New "Other Information" section with a citizenship / work-authorization question. New line 12f (charitable deduction for non-itemizers, $1,000 or $2,000 MFJ). Line 13a is now the Schedule 1-A deduction (line 44) and line 13b is the QBI deduction; 2025 had them the other way round. New lines 24a-24c (refer to Form 1062, not researched). Line 29 is now "Refundable American opportunity credit". New lines 32a-32c (Schedule 3-A). ACTC opt-out checkbox removed from line 28. The 65+ box reads "born before January 2, 1962". |
| Schedule 1 (Additional Income and Adjustments) | Required for any Schedule C, Schedule E or unemployment income, or for adjustments: HSA (line 13), deductible part of SE tax (15), SEP/SIMPLE (16), SE health insurance (17), student loan interest (21). | https://www.irs.gov/forms-pubs/about-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040s1.pdf | Line numbers are the same as 2025. Line 14 wording now includes the intelligence community. |
| Schedule 1-A (Additional Deductions) | Required to claim the tips, overtime, car loan interest or senior deduction. Total on line 44 goes to Form 1040 line 13a. | https://www.irs.gov/forms-pubs/about-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf | Total moved from line 38 (to 1040 line 13b) to line 44 (to 1040 line 13a). Tips and overtime parts now pull from specific boxes (W-2 code TP/TT; 1099-NEC 1b/1d; 1099-MISC 13a/14; 1099-K 1c). New vehicle original-use and U.S. final-assembly questions. |
| Schedule 2 (Additional Taxes) | Required for SE tax (line 4), NIIT (6), Additional Medicare tax on SE income (11), HSA additional tax (13c), tip tax from Form 4137 (16a), Schedule H (17a), Additional Medicare tax on wages (17b) or excess APTC repayment (1a). | https://www.irs.gov/forms-pubs/about-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040s2.pdf | Reorganized into Part I and Part II sections A, B and C. Additional Medicare tax is now split: SE income on line 11, wages/RRTA on line 17b. |
| Schedule 3 (Additional Credits and Payments) | Required for the foreign tax credit (line 1), Form 2441 (2), Form 8863 nonrefundable part (3), net PTC (9) or excess Social Security withheld (11). | https://www.irs.gov/forms-pubs/about-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040s3.pdf | Line 5b is now reserved. New line 13e (Form 1062). |
| **Schedule 3-A (Federal Public Benefit) (NEW)** | Required if claiming EIC, ACTC, refundable AOTC or the refundable adoption credit. The refunded part is a PRWORA "federal public benefit". Line 8 asks about U.S. citizen, national or qualified-alien status. | none (no About page) | Draft only: https://www.irs.gov/pub/irs-dft/f1040s3a--dft.pdf | New for 2026. No final PDF has been posted. |

#### 1. W-2 wage earner

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form W-2 (received) | Employer must furnish one if it withheld any income, Social Security or Medicare tax, or paid $2,000 or more in wages (the old $600 threshold rises to $2,000 for wages paid after 2025). Box 1 goes to 1040 line 1a; box 2 to line 25a. | https://www.irs.gov/forms-pubs/about-form-w-2 | 2026 form: https://www.irs.gov/pub/irs-prior/fw2--2026.pdf (the irs-pdf/fw2.pdf copy is now 2027); 2026 instructions: https://www.irs.gov/pub/irs-pdf/iw2w3.pdf | Box 14 split into 14a "Other" and 14b "Treasury Tipped Occupation Code(s)". New box 12 codes TP (cash tips), TT (qualified overtime) and TA (Trump account employer contribution). Social Security wage base is $184,500. The 2027 form adds box 14c. |
| Form 1040 line 1a and lines 25a-25d | Always, when there is a W-2. | https://www.irs.gov/forms-pubs/about-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040.pdf | Line numbers 1a-1z and 25a-25d are the same as 2025. |
| Form 8959 | See situation 18. Needed when Medicare wages (box 5) exceed the filing-status threshold. | https://www.irs.gov/forms-pubs/about-form-8959 | https://www.irs.gov/pub/irs-pdf/f8959.pdf | See situation 18. |

#### 2. Tipped worker and overtime (Schedule 1-A)

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| W-2 box 12 code TP | Cash tips reported to the employer (Schedule 1-A line 4). | https://www.irs.gov/forms-pubs/about-form-w-2 | https://www.irs.gov/pub/irs-prior/fw2--2026.pdf ; instructions https://www.irs.gov/pub/irs-pdf/iw2w3.pdf | New code for 2026. |
| W-2 box 12 code TT | Qualified overtime. The W-2/W-3 instructions say to report "only the "half" portion of "time-and-a-half"". Goes to Schedule 1-A line 16. | https://www.irs.gov/forms-pubs/about-form-w-2 | same as above | New code for 2026. |
| W-2 box 14b | Treasury Tipped Occupation Code(s), up to two codes. Code "000" if any tips came from an occupation that does not qualify. Code list: https://www.irs.gov/forms-pubs/occupations-that-customarily-and-regularly-received-tips-on-or-before-dec-31-2024 (for example 101 Bartenders, 102 Wait staff). | https://www.irs.gov/forms-pubs/about-form-w-2 | same as above | New box for 2026 (2025 had a single box 14). |
| 1099-NEC box 1b / 1c / 1d | 1b cash tips, 1c TTOC, 1d overtime compensation, for self-employed tipped workers. 1b and 1d go to Schedule 1-A lines 6 and 18. Issued at $2,000 or more. | https://www.irs.gov/forms-pubs/about-form-1099-nec | Rev. Dec 2026: https://www.irs.gov/pub/irs-pdf/f1099nec.pdf ; instructions https://www.irs.gov/pub/irs-pdf/i1099mec.pdf | New boxes. Rev. April 2025 had only box 1. |
| 1099-MISC box 13a / 13b / 14 | 13a cash tips, 13b TTOC, 14 overtime compensation. | https://www.irs.gov/forms-pubs/about-form-1099-misc | Rev. Dec 2026: https://www.irs.gov/pub/irs-pdf/f1099msc.pdf | New boxes. The FATCA checkbox (old box 13) moved to the top. |
| 1099-K box 1c / 1d | 1c cash tips and 1d TTOC through a payment platform. | https://www.irs.gov/forms-pubs/about-form-1099-k | Rev. Dec 2026: https://www.irs.gov/pub/irs-pdf/f1099k.pdf | New boxes. |
| Schedule 1-A Part II (tips) | Tip deduction is the smaller of qualified tips or $25,000. Reduced by $100 for each full $1,000 of MAGI over $150,000 ($300,000 MFJ); the form says to round the division down. Need a valid SSN. Not available to a self-employed SSTB or to employees of an SSTB employer. For the self-employed, capped at net income from that business. | https://www.irs.gov/forms-pubs/about-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf | Lines 4-15 (2026 layout). |
| Schedule 1-A Part III (overtime) | Smaller of qualified overtime or $12,500 ($25,000 MFJ). Same $150,000 / $300,000 phase-out, $100 per full $1,000 (rounded down). | https://www.irs.gov/forms-pubs/about-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf | Lines 16-27. |
| Form 4137 | Tips not reported to the employer, including allocated tips. Social Security and Medicare tax goes to Schedule 2 line 16a. Monthly-reporting trigger amount: **unconfirmed** (not checked). | https://www.irs.gov/forms-pubs/about-form-4137 | Final 2026: https://www.irs.gov/pub/irs-pdf/f4137.pdf | Line 7 Social Security base is $184,500. |

#### 3. Gig worker with 1099-K and 1099-NEC

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1099-K (received) | Third-party settlement organizations report when gross payments exceed $20,000 AND transactions exceed 200. Payment card transactions are reported at any amount. | https://www.irs.gov/forms-pubs/about-form-1099-k | Rev. Dec 2026: https://www.irs.gov/pub/irs-pdf/f1099k.pdf ; instructions https://www.irs.gov/pub/irs-pdf/i1099k.pdf | OBBBA restored the $20,000/200 threshold. The About page notes "dollar limit reverts to $20,000 -- 17-NOV-2025". New boxes 1c and 1d. |
| Form 1099-NEC (received) | Nonemployee compensation of $2,000 or more for payments made after 12/31/2025. Attorney fees are still $600. | https://www.irs.gov/forms-pubs/about-form-1099-nec | https://www.irs.gov/pub/irs-pdf/f1099nec.pdf | Threshold rose from $600 to $2,000. Box 1 is now 1a, plus new 1b-1d. |
| Form 1099-MISC (received) | Rents and other payments of $2,000 or more; royalties $10 or more. | https://www.irs.gov/forms-pubs/about-form-1099-misc | https://www.irs.gov/pub/irs-pdf/f1099msc.pdf | Threshold rose from $600 to $2,000. New 13a, 13b and 14. |
| Schedule C | Any trade or business or gig income, whether or not a 1099 was issued. Net profit goes to Schedule 1 line 3. | https://www.irs.gov/forms-pubs/about-schedule-c-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040sc.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1040sc--dft.pdf | New line 16b "Vehicle loan" interest (business-use part) and 16c "Other". Two mileage rates. The deduction for employer-provided meals is disallowed after 2025. |
| Schedule SE | Net SE earnings (line 4c) of $400 or more, or church employee income of $108.28 or more. Tax goes to Schedule 2 line 4; half is deducted on Schedule 1 line 15. | https://www.irs.gov/forms-pubs/about-schedule-se-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040sse.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1040sse--dft.pdf | Wage base $184,500 (line 7). Optional-method maximum $7,560 (2025: $7,240). |
| Form 1040-ES / Form 2210 | See situation 19. | | | |
| Form 8995 / 8995-A | See situation 6. | | | |

#### 4. Home office: Form 8829 or the simplified method

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 8829 (actual expenses) | Used by a Schedule C filer who deducts actual home expenses. "File only with Schedule C". Use a separate form for each home. Not needed with the simplified method (Schedule C line 30 says "Attach Form 8829 unless using the simplified method"). | https://www.irs.gov/forms-pubs/about-form-8829 | Final 2026: https://www.irs.gov/pub/irs-pdf/f8829.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8829--dft.pdf | No line changes noted in comparison with the 2025 form. |
| Simplified method (Schedule C line 30 worksheet) | Deduction is $5 per square foot of business area, and the area "cannot exceed 300 square feet". You enter the total and business square footage on line 30. | https://www.irs.gov/forms-pubs/about-schedule-c-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040sc.pdf ; worksheet in https://www.irs.gov/pub/irs-dft/i1040sc--dft.pdf | Unchanged. |

#### 5. Vehicle: 2026 standard mileage rate

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Standard mileage rate | Business: 72.5 cents per mile for Jan 1-Jun 30, 2026 (IR-2025-128) and 76 cents per mile for Jul 1-Dec 31, 2026 (Announcement 2026-11). Medical and moving: 20.5 cents, then 23.5 cents. Charity: 14 cents. Sources: https://www.irs.gov/newsroom/irs-sets-2026-business-standard-mileage-rate-at-725-cents-per-mile-up-25-cents , https://www.irs.gov/irb/2026-29_irb , https://www.irs.gov/tax-professionals/standard-mileage-rates | n/a | n/a | **The rate changed in the middle of the year.** The Schedule C, E and A instructions all show both rates. |
| Schedule C Part IV (vehicle information) | Complete "only if you are claiming car or truck expenses on line 9 and are not required to file Form 4562 for this business". | https://www.irs.gov/forms-pubs/about-schedule-c-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040sc.pdf | Line 16b now covers business vehicle loan interest. |
| Form 4562 Part V (listed property) | Needed instead of Schedule C Part IV when Form 4562 is otherwise required (depreciation of property placed in service in 2026, section 179, listed property, vehicles). | https://www.irs.gov/forms-pubs/about-form-4562 | irs-pdf copy is still 2025: https://www.irs.gov/pub/irs-pdf/f4562.pdf ; 2026 draft: https://www.irs.gov/pub/irs-dft/f4562--dft.pdf | 2026 final not released. Amortization moves to the new Form 4562-B (per the Schedule E instructions draft). |

#### 6. QBI deduction: Form 8995 or 8995-A

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 8995 (simplified) | Use if "Your 2026 taxable income before your QBI deduction is less than or equal to $403,500 if married filing jointly, $201,775 if married filing separately, and $201,750 for all other returns", and you are not a patron of an agricultural or horticultural cooperative. | https://www.irs.gov/forms-pubs/about-form-8995 | irs-pdf copy is still 2025: https://www.irs.gov/pub/irs-pdf/f8995.pdf ; 2026 draft: https://www.irs.gov/pub/irs-dft/f8995--dft.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8995--dft.pdf | 2026 final not released. New minimum deduction of $400 if QBI is at least $1,000. New ESBT checkbox. |
| Form 8995-A | Use when taxable income is above those thresholds, or for cooperative patrons. Phase-in range ends at $553,500 MFJ, $276,775 MFS and $276,750 for others (a range of $150,000 MFJ / $75,000 others, wider than before). | https://www.irs.gov/forms-pubs/about-form-8995-a | 2026 draft: https://www.irs.gov/pub/irs-dft/f8995a--dft.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8995a--dft.pdf | 2026 final not released. Wider phase-in range. |
| Form 1040 line 13b | The QBI deduction is entered here. | https://www.irs.gov/forms-pubs/about-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040.pdf | Was line 13a in 2025. |

#### 7. Landlord

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| 1099-MISC box 1 (rents), if issued | Rents of $2,000 or more paid in a trade or business. | https://www.irs.gov/forms-pubs/about-form-1099-misc | https://www.irs.gov/pub/irs-pdf/f1099msc.pdf | Threshold rose from $600 to $2,000. |
| Schedule E Part I | Income or loss from rental real estate. Goes to Schedule 1 line 5. | https://www.irs.gov/forms-pubs/about-schedule-e-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040se.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1040se--dft.pdf | Mileage 72.5 / 76 cents. 100% bonus depreciation made permanent. |
| Form 4562 | Attach "only if you are claiming: Depreciation on property first placed in service during 2026; Depreciation on listed property ... including a vehicle ...; or A section 179 expense deduction or amortization of costs that began in 2026" (Schedule E instructions draft). Rentals placed in service before 2026 with no vehicle need no 4562. | https://www.irs.gov/forms-pubs/about-form-4562 | 2025 final: https://www.irs.gov/pub/irs-pdf/f4562.pdf ; 2026 draft: https://www.irs.gov/pub/irs-dft/f4562--dft.pdf | 2026 final and instructions not released. Amortization moves to the new Form 4562-B. Section 179 limit $2,560,000, phase-out from $4,090,000. |
| Form 8582 | Required for a passive activity loss. Not required if all of these hold: only actively-participated rental real estate, total loss not more than $25,000 ($12,500 MFS), MAGI not more than $100,000, and no prior-year unallowed losses or credits. Above $100,000 MAGI, the special allowance "is limited to 50% of the difference between $150,000 ($75,000 if married filing separately) and your MAGI". Fully phased out at $150,000. | https://www.irs.gov/forms-pubs/about-form-8582 | Final 2026: https://www.irs.gov/pub/irs-pdf/f8582.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8582--dft.pdf | New 2026 rule on how the deductible part of SE tax enters MAGI. |

#### 8. Investor

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1099-B (received) | Every broker sale is reported, at any amount. | https://www.irs.gov/forms-pubs/about-form-1099-b | 2026: https://www.irs.gov/pub/irs-prior/f1099b--2026.pdf (irs-pdf/f1099b.pdf is now 2027) | Same boxes as 2025. |
| Form 1099-DIV / 1099-INT (received) | $10 or more. | https://www.irs.gov/forms-pubs/about-form-1099-div ; https://www.irs.gov/forms-pubs/about-form-1099-int | https://www.irs.gov/pub/irs-pdf/f1099div.pdf ; https://www.irs.gov/pub/irs-pdf/f1099int.pdf | Continuous-use Rev. January 2024. Unchanged. |
| Form 8949 | Required for capital asset sales. Exception: sales where the 1099-B shows basis reported to the IRS and no adjustments can go straight to Schedule D lines 1a/8a. | https://www.irs.gov/forms-pubs/about-form-8949 | 2025 final: https://www.irs.gov/pub/irs-pdf/f8949.pdf ; 2026 draft: https://www.irs.gov/pub/irs-dft/f8949--dft.pdf | 2026 final and instructions not released. |
| Schedule D | Required for any capital gain or loss other than capital gain distributions only (1040 line 7a instructions). | https://www.irs.gov/forms-pubs/about-schedule-d-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040sd.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1040sd--dft.pdf | New adjustment code F (QOF). QSBS changes. |
| Schedule B | "You had over $1,500 of taxable interest or ordinary dividends", or seller-financed mortgage interest, foreign accounts, etc. | https://www.irs.gov/forms-pubs/about-schedule-b-form-1040 | Final: https://www.irs.gov/pub/irs-pdf/f1040sb.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1040sb--dft.pdf | No change identified. |
| Form 1116 or the direct election | You may skip Form 1116 and claim the credit directly on Schedule 3 line 1 if all foreign income is passive and reported on 1099-INT/1099-DIV/K-1/K-3, "The total of your foreign taxes wasn't more than $300 (not more than $600 if married filing jointly)", and the holding period (16 days) is met. Otherwise file Form 1116. | https://www.irs.gov/forms-pubs/about-form-1116 | Final 2026: https://www.irs.gov/pub/irs-pdf/f1116.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1116--dft.pdf | Part II reformatted. |
| Form 8960 (NIIT) | 3.8% tax on net investment income when MAGI exceeds $250,000 MFJ/QSS, $125,000 MFS or $200,000 single/HOH. Goes to Schedule 2 line 6. | https://www.irs.gov/forms-pubs/about-form-8960 | Final 2026: https://www.irs.gov/pub/irs-pdf/f8960.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8960--dft.pdf | No threshold change found. |

#### 9. Retiree

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1099-R (received) | Distributions of $10 or more. IRA distributions go to 1040 lines 4a/4b; pensions and annuities to lines 5a/5b. | https://www.irs.gov/forms-pubs/about-form-1099-r | 2026: https://www.irs.gov/pub/irs-pdf/f1099r.pdf | Box 7 split into 7a (distribution codes), 7b (IRA/SEP/SIMPLE), 7c (Trump account) and 7d (earnings on excess contributions). Box 8 split into 8a (Other) and 8b (percentage of annuity contract). |
| SSA-1099 (received from SSA) | Social Security benefits go to 1040 lines 6a/6b. Use the Social Security Benefits Worksheet in the 1040 instructions. Benefits may be taxable when half the benefits plus other income and tax-exempt interest exceed $25,000 ($32,000 MFJ). Second tier at $9,000/$12,000; up to 85% taxable. | none (SSA form) | none on irs.gov; worksheet in https://www.irs.gov/pub/irs-dft/i1040gi--dft.pdf | No change to the base amounts. |
| Schedule 1-A Part V (senior deduction) | $6,000 for each person born before January 2, 1962 with a valid SSN. Reduced by 6% of MAGI over $75,000 ($150,000 MFJ). Lines 37-43. Applies 2025-2028. | https://www.irs.gov/forms-pubs/about-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf | Part V is lines 37-43 in 2026. The schedule total moved from line 38 (2025) to line 44 and now goes to 1040 line 13a. |
| Standard deduction add-on | $1,650 for each 65+/blind box, or $2,050 if unmarried and not a surviving spouse. 1040-SR may be used. | https://www.irs.gov/forms-pubs/about-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040s.pdf | Indexed amounts (see Part 2). |

#### 10. Unemployment

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1099-G (received) | Unemployment compensation or state refunds of $10 or more. Box 1 goes to Schedule 1 line 7. | https://www.irs.gov/forms-pubs/about-form-1099-g | Rev. Dec 2026: https://www.irs.gov/pub/irs-pdf/f1099g.pdf | New box 10 "Family leave benefits". State boxes renumbered 11a/11b/12. Previous revision was March 2024. |
| Schedule 1 line 7 | Any unemployment compensation. | https://www.irs.gov/forms-pubs/about-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040s1.pdf | Unchanged. |

#### 11. Education

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1098-T (received) | Issued by the school. Pub 1099 lists the threshold as "See form instructions" (no dollar amount confirmed). Generally required to claim AOTC/LLC. | https://www.irs.gov/forms-pubs/about-form-1098-t | 2026: https://www.irs.gov/pub/irs-pdf/f1098t.pdf | No box changes. |
| Form 8863 | Required to claim AOTC (up to $2,500 per student, 40% refundable, on 1040 line 29) or LLC (up to $2,000 per return). Phase-out: MAGI between $80,000 and $90,000 ($160,000 and $180,000 MFJ). | https://www.irs.gov/forms-pubs/about-form-8863 | Final 2026: https://www.irs.gov/pub/irs-pdf/f8863.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8863--dft.pdf | New 2026 requirement for an SSN to claim AOTC and LLC. Refundable AOTC now has its own 1040 line 29 and triggers Schedule 3-A. |
| Form 1098-E (received) | Lender issues it for $600 or more of student loan interest. Deduction up to $2,500 on Schedule 1 line 21. Phases out over MAGI $85,000-$100,000 ($175,000-$205,000 MFJ). | https://www.irs.gov/forms-pubs/about-form-1098-e | 2026: https://www.irs.gov/pub/irs-pdf/f1098e.pdf | No box changes. Phase-out amounts are indexed. |

#### 12. Mortgage

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1098 (received) | Mortgage interest of $600 or more. Box 5 is mortgage insurance premiums. | https://www.irs.gov/forms-pubs/about-form-1098 | Rev. April 2025: https://www.irs.gov/pub/irs-pdf/f1098.pdf | Same revision as before. |
| Schedule A | Itemize when the total beats the standard deduction. SALT on line 5e, capped at $40,400 ($20,200 MFS). The cap drops by 30% of MAGI over $505,000 ($252,500 MFS), but not below $10,000 ($5,000 MFS). Mortgage insurance premiums on line 8d: phase out when AGI is over $100,000 ($50,000 MFS), with no deduction above $109,000 ($54,500 MFS). | https://www.irs.gov/forms-pubs/about-schedule-a-form-1040 | irs-pdf copy is still 2025: https://www.irs.gov/pub/irs-pdf/f1040sa.pdf ; 2026 draft: https://www.irs.gov/pub/irs-dft/f1040sa--dft.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1040sca--dft.pdf | 2026 final not released. SALT cap $40,400 with the MAGI phase-down. Mortgage insurance premium deduction "made permanent" (draft line 8d). New 0.5%-of-AGI floor on itemized charitable gifts. New limit on itemized deductions: "If the amount on Form 1040 or 1040-SR line 11b (minus the amounts on lines 13a and 13b) is more than $384,350, your itemized deductions may be limited" (1040 instructions draft). Gambling losses limited to 90%. Medical mileage 20.5 / 23.5 cents. |

#### 13. HSA

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| W-2 box 12 code W | Employer HSA contributions, including pre-tax cafeteria-plan contributions. | https://www.irs.gov/forms-pubs/about-form-w-2 | https://www.irs.gov/pub/irs-prior/fw2--2026.pdf | Unchanged. |
| Form 1099-SA (received) | Any HSA distribution, at any amount. Box 1 goes to Form 8889 line 14a. | https://www.irs.gov/forms-pubs/about-form-1099-sa | Rev. April 2025: https://www.irs.gov/pub/irs-pdf/f1099sa.pdf | Unchanged. |
| Form 5498-SA (received) | Contributions at any amount. Pub 1099 lists it as due May 31. Informational only; not filed with the return. | https://www.irs.gov/forms-pubs/about-form-5498-sa | Rev. Dec 2026: https://www.irs.gov/pub/irs-pdf/f5498sa.pdf | Only year wording changed. |
| Form 8889 | Must file if "You, your employer, or someone else made contributions to your HSA" or "Your HSA made a distribution", or after failing the testing period. Limits: $4,400 self-only, $8,750 family, +$1,000 at age 55+. HDHP minimum deductible $1,700 / $3,400. Deduction goes to Schedule 1 line 13; additional taxes to Schedule 2 lines 13c/13d. | https://www.irs.gov/forms-pubs/about-form-8889 | Final 2026: https://www.irs.gov/pub/irs-pdf/f8889.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8889--dft.pdf | Notice 2026-5 expands HSA eligibility (bronze and catastrophic Marketplace plans, direct primary care). New lines 14b/14c for HSA-to-HSA rollovers. |

#### 14. Dependents

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Schedule 8812 | Required to claim the CTC ($2,200 per child under 17 with a valid SSN, line 5), the ODC ($500, line 7) or the ACTC (up to $1,700 per child; 15% of earned income over $2,500). Phase-out starts at $400,000 MFJ and $200,000 for others. | https://www.irs.gov/forms-pubs/about-schedule-8812-form-1040 | Final 2026: https://www.irs.gov/pub/irs-pdf/f1040s8.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1040s8--dft.pdf | CTC $2,200 (indexed); ACTC $1,700. Taxpayer SSN required. New lines 2b-2d (Forms 2555/4563) and 18b (combat pay). ACTC also triggers Schedule 3-A. |
| Form 2441 | Required to claim the child and dependent care credit, or whenever there are dependent care benefits in W-2 box 10. Expense limit $3,000 for one person, $6,000 for two or more. The credit rate now starts at 50% (up from 35%). It falls 1 point per $2,000 of AGI over $15,000, reaching 35% at $43,000. It holds at 35% until AGI reaches $150,000 MFJ or $75,000 for others. It then falls 1 point per $4,000 MFJ or $2,000 for others, reaching 20% above $206,000 MFJ or $103,000 for others. The excluded-benefits limit is $7,500 ($3,750 MFS) on line 21. | https://www.irs.gov/forms-pubs/about-form-2441 | Final 2026: https://www.irs.gov/pub/irs-pdf/f2441.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i2441--dft.pdf | Higher credit rate (OBBBA). Exclusion rises to $7,500 from $5,000. New provider layout on lines 1a-1e and new lines 9b/9c. |
| W-2 box 10 | Dependent care benefits; amounts over $7,500 are taxable (1040 line 1e). | https://www.irs.gov/forms-pubs/about-form-w-2 | https://www.irs.gov/pub/irs-prior/fw2--2026.pdf | The 2026 W-2/W-3 instructions wrongly say "$5,000 exclusion". The IRS posted a correction to $7,500 on 8-SEP-2026: https://www.irs.gov/forms-pubs/correction-to-the-dependent-care-benefits-exclusion-amount-in-the-2026-general-instructions-for-forms-w-2-and-w-3 |

#### 15. Earned income credit

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Schedule EIC | Attach when claiming the EIC with at least one qualifying child ("even if that child doesn't have a valid SSN"). No schedule is needed with no children. Investment income must not be more than $12,200. The credit goes to 1040 line 27a. | https://www.irs.gov/forms-pubs/about-schedule-eic-form-1040 | Final 2026: https://www.irs.gov/pub/irs-pdf/f1040sei.pdf | No change to the schedule found. The EIC now also requires Schedule 3-A. |
| EIC amounts | Maximum credit $664 / $4,427 / $7,316 / $8,231 for 0 / 1 / 2 / 3+ children. Full table in Part 2. | | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf | Indexed. |

#### 16. Marketplace insurance

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1095-A (received) | The Marketplace must send it by January 31, 2027. | https://www.irs.gov/forms-pubs/about-form-1095-a | 2026: https://www.irs.gov/pub/irs-pdf/f1095a.pdf | Same boxes as 2025. |
| Form 8962 | Must attach if advance payments of the premium tax credit were made, or to claim the PTC. Net PTC goes to Schedule 3 line 9; excess APTC to Schedule 2 line 1a. | https://www.irs.gov/forms-pubs/about-form-8962 | Final 2026: https://www.irs.gov/pub/irs-pdf/f8962.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8962--dft.pdf | Instructions draft: no PTC eligibility above 400% of the federal poverty line, and the limit on repaying excess APTC is eliminated (Rev. Proc. 2025-32 sec. 2.04: OBBBA "removes § 36B(f)(2)(B), which limited the tax increase from excess advance payments"). Also a change for lawfully present individuals under 100% FPL. |

#### 17. Self-employed health insurance and SEP-IRA

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Schedule 1 line 17 / Form 7206 | SE health insurance deduction. Use the worksheet in the 1040 instructions, or Form 7206 if there is more than one SE source, Form 2555 is filed, or long-term care premiums are included. | https://www.irs.gov/forms-pubs/about-form-7206 | Final 2026: https://www.irs.gov/pub/irs-pdf/f7206.pdf | Not compared with 2025. |
| Schedule 1 line 16 (SEP) | SEP contribution: the smaller of $72,000 or 25% of the participant's compensation (Pub 560 table). Compensation limit $360,000. The 20% effective rate for self-employed owners is **unconfirmed** (not checked). | https://www.irs.gov/forms-pubs/about-publication-560 | Pub 560 draft: https://www.irs.gov/pub/irs-dft/p560--dft.pdf | Limits indexed ($72,000 for 2026, $75,000 for 2027). Elective deferral limit $24,500. Roth catch-up rule for prior-year wages over $150,000. |
| Form 5498 (received) | IRA/SEP contributions reported by the trustee. | https://www.irs.gov/forms-pubs/about-form-5498 | https://www.irs.gov/pub/irs-pdf/f5498.pdf (URL returns 200; revision not checked) | **unconfirmed** |

#### 18. Additional Medicare Tax

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 8959 | 0.9% on Medicare wages plus SE income over $250,000 MFJ, $125,000 MFS, or $200,000 single/HOH/QSS ("aren't indexed for inflation"). File if any single W-2 box 5 is over $200,000 or the combined total is over your threshold. The employer withholds on wages over $200,000. | https://www.irs.gov/forms-pubs/about-form-8959 | Final 2026: https://www.irs.gov/pub/irs-pdf/f8959.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i8959--dft.pdf | The wage part now goes to Schedule 2 line 17b and the SE part to line 11. |

#### 19. Estimated payments

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1040-ES | Pay estimated tax if you "expect to owe at least $1,000 in tax for 2026" after withholding and credits, and withholding is below the smaller of 90% of 2026 tax or 100% of 2025 tax. Use 110% if 2025 AGI was over $150,000 ($75,000 MFS). Due dates: Apr 15, Jun 15 and Sep 15, 2026, and Jan 15, 2027. | https://www.irs.gov/forms-pubs/about-form-1040-es | Final 2026: https://www.irs.gov/pub/irs-pdf/f1040es.pdf | Correction to the SALT amount in the 2026 1040-ES posted 25-FEB-2026. EFTPS is being discontinued (1040 instructions draft). |
| Form 2210 | Underpayment penalty. The draft flowchart asks "Is line 4 or line 7 less than $1,000?". | https://www.irs.gov/forms-pubs/about-form-2210 | irs-pdf copy is still 2025: https://www.irs.gov/pub/irs-pdf/f2210.pdf ; 2026 draft: https://www.irs.gov/pub/irs-dft/f2210--dft.pdf | 2026 final and instructions not released. |

#### 20. Car loan interest

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Form 1098-VLI (received) | Lender issues it for $600 or more of interest per loan, to the payer of record. Box 1 interest; 2a-2d year, make, model and VIN; 3a/3b dates; 4 principal; 5 refund; 6 original use; 7 U.S. final assembly. | https://www.irs.gov/forms-pubs/about-form-1098-vli-vehicle-loan-interest-statement | Dec 2026: https://www.irs.gov/pub/irs-pdf/f1098vli.pdf ; instructions https://www.irs.gov/pub/irs-pdf/i1098vli.pdf | New form. Continuous use for 2026 and later. For 2025, lenders could send a statement instead (Notice 2025-57). |
| Schedule 1-A Part IV | Deduction up to $10,000. Reduced by $200 per $1,000 (rounded up) of MAGI over $100,000 ($200,000 MFJ). Loan originated after 12/31/2024, original use by the taxpayer, final assembly in the U.S., under 14,000 lb, personal use, VIN required. Lines 28-36. | https://www.irs.gov/forms-pubs/about-form-1040 | https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf | New questions on original use and U.S. final assembly; the form refers to "Form 1098-VLI, box 1". Business-use interest goes on Schedule C line 16b instead. |

#### 21. Trump account

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| W-2 box 12 code TA | Employer contributions to a Trump account of an employee or the employee's dependent. "Beginning July 4, 2026, employers may contribute up to $2,500 a year". The account limit is $5,000. | https://www.irs.gov/forms-pubs/about-form-w-2 | https://www.irs.gov/pub/irs-prior/fw2--2026.pdf | New code. |
| Form 4547 | Election to open a Trump account and request the $1,000 pilot contribution for a child born 2025-2028 (Schedule 8812 instructions draft). Can be filed with the return. | https://www.irs.gov/forms-pubs/about-form-4547 | Dec 2025 revision (current): https://www.irs.gov/pub/irs-pdf/f4547.pdf ; instructions https://www.irs.gov/pub/irs-pdf/i4547.pdf | New form. |
| Form 1099-R box 7c / Form 5498-TA | Trump account distributions (1099-R box 7c) and contributions (5498-TA, all amounts). | https://www.irs.gov/forms-pubs/about-form-1099-r | https://www.irs.gov/pub/irs-pdf/f1099r.pdf ; 5498-TA: not yet released | New. |

#### 22. Household employee (Schedule H, optional)

| Document or form | Condition | About-page URL | PDF URL | 2026 change |
|---|---|---|---|---|
| Schedule H | File if: (A) you paid any one household employee cash wages of $3,000 or more in 2026; (B) you withheld federal income tax; or (C) you paid $1,000 or more in any calendar quarter of 2025 or 2026 (FUTA). Rates in the instructions draft: 6.2% Social Security and 1.45% Medicare; Social Security wage base $184,500. Goes to Schedule 2 line 17a. | https://www.irs.gov/forms-pubs/about-schedule-h-form-1040 | Final 2026: https://www.irs.gov/pub/irs-pdf/f1040sh.pdf ; instructions draft https://www.irs.gov/pub/irs-dft/i1040sh--dft.pdf | $3,000 threshold (indexed). California is the only FUTA credit-reduction state. |
| W-2 issued by the household employer | Issued to the household employee; filing rules are in the Schedule H instructions (not separately verified). | https://www.irs.gov/forms-pubs/about-form-w-2 | https://www.irs.gov/pub/irs-prior/fw2--2026.pdf | Same W-2 changes as in situation 1. |

---

### Part 2: 2026 parameters

Key sources:

- **RP** = Rev. Proc. 2025-32, https://www.irs.gov/pub/irs-drop/rp-25-32.pdf
- **IR** = IR-2025-103, https://www.irs.gov/newsroom/irs-releases-tax-inflation-adjustments-for-tax-year-2026-including-amendments-from-the-one-big-beautiful-bill
- **WFTC** = https://www.irs.gov/newsroom/one-big-beautiful-bill-provisions-individuals-and-workers

| Parameter | Value | URL | Exact quoted phrase |
|---|---|---|---|
| Standard deduction | MFJ/QSS $32,200; HOH $24,150; single $16,100; MFS $16,100 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 4.14) | "Married Individuals Filing Joint Returns and Surviving Spouses (§ 1(j)(2)(A)) $32,200 Heads of Households (§ 1(j)(2)(B)) $24,150 Unmarried Individuals (other than Surviving Spouses and Heads of Households) (§ 1(j)(2)(C)) $16,100 Married Individuals Filing Separate Returns (§ 1(j)(2)(D)) $16,100" |
| Standard deduction for a dependent | greater of $1,350 or $450 + earned income | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf | "cannot exceed the greater of (1) $1,350, or (2) the sum of $450 and the individual's earned income" |
| 65+ / blind add-on | $1,650 each; $2,050 if unmarried and not a surviving spouse | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf | "the additional standard deduction amount under § 63(f) for the aged or the blind is $1,650. The additional standard deduction amount is increased to $2,050 if the individual is also unmarried and not a surviving spouse" |
| Brackets: single | 10% to $12,400; 12% to $50,400; 22% to $105,700; 24% to $201,775; 32% to $256,225; 35% to $640,600; 37% over $640,600 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 4.01 Table 3) | "Not over $12,400 10% of the taxable income Over $12,400 but not over $50,400 $1,240 plus 12% of the excess over $12,400 Over $50,400 but not over $105,700 $5,800 plus 22% of the excess over $50,400 Over $105,700 but not over $201,775 $17,966 plus 24% of the excess over $105,700 Over $201,775 but not over $256,225 $41,024 plus 32% of the excess over $201,775"; top: "Over $640,600 $192,979.25 plus 37% of" |
| Brackets: MFJ / QSS | 10% to $24,800; 12% to $100,800; 22% to $211,400; 24% to $403,550; 32% to $512,450; 35% to $768,700; 37% over $768,700 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (Table 1) | "Not over $24,800 10% of the taxable income"; "Over $24,800 but not over $100,800 $2,480 plus 12% of the excess over $24,800"; "Over $100,800 but not over $211,400 $11,600 plus 22% of the excess over $100,800"; "Over $211,400 but not over $403,550 $35,932 plus 24% of the excess over $211,400"; "Over $403,550 but not over $512,450 $82,048 plus 32% of the excess over $403,550"; "Over $512,450 but not over $768,700 $116,896 plus 35% of the excess over $512,450"; "Over $768,700 $206,583.50 plus 37% of the excess over $768,700" (PDF table cells joined) |
| Brackets: HOH | 10% to $17,700; 12% to $67,450; 22% to $105,700; 24% to $201,750; 32% to $256,200; 35% to $640,600; 37% over $640,600 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (Table 2) | "Not over $17,700 10% of the taxable income"; "Over $105,700 but not over $201,750 $16,155 plus 24% of the excess over $105,700 Over $201,750 but not over $256,200 $39,207 plus 32% of the excess over $201,750 Over $256,200 but not over $640,600 $56,631 plus 35% of the excess over $256,200 Over $640,600 $191,171 plus 37% of the excess over $640,600" |
| Brackets: MFS | Same as single up to $256,225; 35% to $384,350; 37% over $384,350 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (Table 4) | "Over $256,225 but not over $384,350 $58,448 plus 35% of the excess over $256,225"; "Over $384,350 $103,291.75 plus 37% of the excess over $384,350" (PDF table cells joined) |
| Capital gain 0% / 15% / 20% | Maximum 0% rate amount / maximum 15% rate amount: MFJ/QSS $98,900 / $613,700; MFS $49,450 / $306,850; HOH $66,200 / $579,600; single $49,450 / $545,500 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 4.03) | "Maximum Zero Rate Amount Maximum15% Rate Amount Married Individuals Filing Joint Returns and Surviving Spouse $98,900 $613,700 Married Individuals Filing Separate Returns $49,450 $306,850 Heads of Household $66,200 $579,600 All Other Individuals $49,450 $545,500" |
| Social Security wage base | $184,500 | https://www.irs.gov/pub/irs-pdf/iw2w3.pdf ; also Schedule SE line 7 https://www.irs.gov/pub/irs-pdf/f1040sse.pdf | "The total of boxes 3 and 7 cannot exceed $184,500 (2026 maximum social security wage base)" |
| SE tax rates | 92.35% of net SE earnings; 12.4% Social Security (up to the base); 2.9% Medicare | https://www.irs.gov/pub/irs-pdf/f1040sse.pdf | "multiply line 3 by 92.35% (0.9235)"; "Multiply the smaller of line 6 or line 9 by 12.4% (0.124)"; "Multiply line 6 by 2.9% (0.029)" |
| SE tax filing threshold | $400 net SE earnings; $108.28 church employee income | https://www.irs.gov/pub/irs-dft/i1040sse--dft.pdf | "You must file Schedule SE if: • The amount on line 4c of Schedule SE is $400 or more, or • You had church employee income of $108.28 or more." |
| Additional Medicare Tax | 0.9% over $250,000 MFJ; $125,000 MFS; $200,000 single, HOH, QSS | https://www.irs.gov/pub/irs-dft/i8959--dft.pdf | "aren't indexed for inflation. Filing status Threshold amount Married filing jointly $250,000 Married filing separately $125,000 Single $200,000 Head of household $200,000 Qualifying surviving spouse $200,000" |
| NIIT | 3.8%; $250,000 MFJ/QSS; $125,000 MFS; $200,000 single/HOH | https://www.irs.gov/pub/irs-dft/i8960--dft.pdf | "Married filing jointly or Qualifying surviving spouse is $250,000. • Married filing separately is $125,000. • Single or Head of household is $200,000." |
| Child tax credit | $2,200 per child | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 4.05) ; https://www.irs.gov/pub/irs-dft/i1040s8--dft.pdf | "24(a) is $2,200"; "The maximum amount of CTC for each qualifying child is $2,200." |
| Refundable ACTC cap | $1,700 per child | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf | "the amount used in § 24(d)(1)(A) to determine the amount of the credit under § 24 that may be refundable is $1,700" |
| CTC phase-out and ODC | $400,000 MFJ; $200,000 others; ODC $500 | https://www.irs.gov/pub/irs-pdf/f1040s8.pdf | "Married filing jointly—$400,000 • All other filing statuses—$200,000"; "Multiply line 6 by $500" |
| EITC table (one / two / three+ / no children) | Earned income amount $13,020 / $18,290 / $18,290 / $8,680. Maximum credit $4,427 / $7,316 / $8,231 / $664. Phase-out starts (MFJ) $31,160 / $31,160 / $31,160 / $18,140; ends (MFJ) $58,863 / $65,899 / $70,244 / $26,820. Phase-out starts (others) $23,890 / $23,890 / $23,890 / $10,860; ends (others) $51,593 / $58,629 / $62,974 / $19,540 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 4.06) ; https://www.irs.gov/newsroom/irs-releases-tax-inflation-adjustments-for-tax-year-2026-including-amendments-from-the-one-big-beautiful-bill | "The tax year 2026 maximum Earned Income Tax Credit (EITC) amount is $8,231 for qualifying taxpayers who have three or more qualifying children" (the other cells come from the RP table, which extracts as a grid with no single quotable sentence) |
| EITC investment income limit | $12,200 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf | "the earned income tax credit is not allowed under § 32(i) if the aggregate amount of certain investment income exceeds $12,200" |
| AOTC / LLC phase-out | MAGI $80,000-$90,000 ($160,000-$180,000 MFJ), applies to both credits; AOTC up to $2,500, 40% refundable; LLC up to $2,000 | https://www.irs.gov/pub/irs-dft/i8863--dft.pdf ; IR | "The amount of your credit is gradually reduced (phased out) if your MAGI is between $80,000 and $90,000 ($160,000 and $180,000 if you file a joint return)"; IR: "The Lifetime Learning Credit is phased out for taxpayers with MAGI between $80,000 and $90,000 ($160,000 and $180,000 for joint returns)." |
| Student loan interest | $2,500 maximum; phases out MAGI $85,000-$100,000 ($175,000-$205,000 MFJ) | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 4.29) | "the $2,500 maximum deduction for interest paid on qualified education loans under § 221 begins to phase out ... for taxpayers with modified adjusted gross income in excess of $85,000 ($175,000 for joint returns), and is completely phased out for taxpayers with modified adjusted gross income of $100,000 or more ($205,000 or more for jo[int returns])" |
| HSA contribution limits | $4,400 self-only; $8,750 family; +$1,000 catch-up at 55+ | https://www.irs.gov/pub/irs-drop/rp-25-19.pdf ; https://www.irs.gov/pub/irs-dft/i8889--dft.pdf | "If you have self-only coverage, your maximum contribution is $4,400. If you have family coverage, your maximum contribution is $8,750."; RP 2025-19: "for an individual with family coverage under a high deductible health plan is $8,750" |
| HDHP minimum deductible | $1,700 self-only / $3,400 family | https://www.irs.gov/pub/irs-drop/rp-25-19.pdf | "an annual deductible that is not less than $1,700 for self-only coverage or $3,400 for family coverage" |
| Dependent care FSA / DCAP exclusion | $7,500 ($3,750 MFS) | https://www.irs.gov/pub/irs-dft/i2441--dft.pdf ; https://www.irs.gov/pub/irs-dft/i1040gi--dft.pdf ; correction page above | "The maximum amount is increased to $7,500 (previously $5,000). For certain married employees filing separate returns, the maximum amount is increased to $3,750 (previously $2,500)." |
| Dependent care credit rate | 50% maximum; 20% floor not reached until AGI over $206,000 MFJ / $103,000 others | https://www.irs.gov/pub/irs-dft/i2441--dft.pdf | "the maximum percentage used to figure the credit for child and dependent care expenses is increased from 35% to 50%"; "For 2026, the 20% minimum percentage doesn't apply until adjusted gross income exceeds $206,000 for joint filers and $103,000 for other filers." |
| Health FSA (context) | $3,400 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf | "spending arrangements is $3,400" |
| SALT cap and phase-down | $40,400 ($20,200 MFS). Cap is reduced by 30% of MAGI over $505,000 ($252,500 MFS), with a floor of $10,000 ($5,000 MFS) | https://www.irs.gov/pub/irs-dft/i1040sca--dft.pdf | "The overall limit on the deduction for state and local income, sales, and property taxes has increased to $40,400 ($20,200 if married filing separately). The overall limit is reduced if your modified adjusted gross income is more than $505,000 ($252,500 if married filing separately) but will not be reduced below $10,000 ($5,000 if married filing separately)."; worksheet: "Multiply line 6 by 30% (0.30)" |
| Mortgage insurance premiums | Phase-out begins at AGI $100,000 ($50,000 MFS); none above $109,000 ($54,500 MFS) | https://www.irs.gov/pub/irs-dft/i1040sca--dft.pdf | "If the amount on Form 1040 or 1040-SR, line 11b, is more than $100,000 ($50,000 if married filing separately), your deduction is limited" |
| Senior deduction | $6,000 per eligible person; reduced by 6% of MAGI over $75,000 ($150,000 MFJ); born before 1/2/1962 | WFTC ; https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf | "individuals age 65 and older may claim an additional $6,000 deduction ... Phases out for taxpayers with modified adjusted gross income over $75,000 ($150,000 for joint filers)"; Schedule 1-A: "born before January 2, 1962" |
| No tax on tips | Up to $25,000; phase-out over $150,000 ($300,000 MFJ) | WFTC ; https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf | "Maximum annual deduction is $25,000 ... Phases out for taxpayers with modified adjusted gross income over $150,000 ($300,000 for joint filers)" |
| No tax on overtime | $12,500 ($25,000 MFJ); same phase-out | WFTC | "Maximum annual deduction is $12,500 ($25,000 for joint filers) Phases out for taxpayers with modified adjusted gross income over $150,000 ($300,000 for joint filers)" |
| Car loan interest | Up to $10,000; phase-out over $100,000 ($200,000 MFJ) | WFTC | "Maximum annual deduction is $10,000 Phases out for taxpayers with modified adjusted gross income over $100,000 ($200,000 for joint filers)" |
| Standard mileage rate (business) | 72.5 cents per mile Jan 1-Jun 30, 2026; 76 cents per mile Jul 1-Dec 31, 2026 | https://www.irs.gov/newsroom/irs-sets-2026-business-standard-mileage-rate-at-725-cents-per-mile-up-25-cents ; https://www.irs.gov/irb/2026-29_irb (Announcement 2026-11) | "72.5 cents per mile driven for business use, up 2.5 cents from 2025"; "The revised standard mileage rates are: (1) Business 76 cents per mile (2) Medical and moving 23.5 cents per mile"; "on or after July 1, 2026" |
| Standard mileage rate (medical / charity) | Medical 20.5 cents, then 23.5 cents from 7/1; charity 14 cents | same ; https://www.irs.gov/tax-professionals/standard-mileage-rates | "20.5 cents per mile driven for medical purposes"; "Charities: 14 cents/mile" |
| QBI threshold | $403,500 MFJ; $201,775 MFS; $201,750 others; phase-in ends $553,500 / $276,775 / $276,750 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 4.26) | "Married Individuals Filing Joint Returns $403,500 $553,500 Married Individuals Filing Separate Returns $201,775 $276,775 All Other Returns $201,750 $276,750" |
| QBI minimum deduction | $400 if active QBI is at least $1,000 | https://www.irs.gov/pub/irs-dft/i8995--dft.pdf ; also https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 2.12) | "There is a minimum qualified business income deduction of $400 for taxpayers whose aggregate active qualified business income for such tax year is at least $1,000" |
| 1099-K threshold | More than $20,000 AND more than 200 transactions (TPSO); payment cards at any amount | https://www.irs.gov/pub/irs-pdf/i1099k.pdf | "report payments in settlement of third party network transactions with any participating payee that exceed $20,000, and the total number of such transactions exceeds 200" |
| 1099-NEC / 1099-MISC threshold | $2,000 for payments made after 12/31/2025 (indexed for inflation for returns filed in 2027 and later). Attorneys stay at $600; royalties at $10 | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf (sec. 2.15) ; https://www.irs.gov/pub/irs-pdf/i1099mec.pdf | "For payments made after December 31, 2025, the base threshold under section 6041(a) is $2,000. This base threshold amount is adjusted for inflation for returns required to be filed in calendar year 2027."; i1099mec: "increased to $2,000 and may be adjusted for inflation beginning in calendar year 2027" |
| W-2 reporting threshold (no withholding) | $2,000 | https://www.irs.gov/pub/irs-pdf/iw2w3.pdf | "increases the wage reporting threshold from $600 to $2,000 if no federal income, social security, or Medicare tax was withheld" |
| Trump account | $5,000 annual limit; employer up to $2,500 | https://www.irs.gov/pub/irs-pdf/iw2w3.pdf | "Beginning July 4, 2026, employers may contribute up to $2,500 a year"; "annual contribution limit (including from employer contributions) of $5,000" |
| SEP / defined contribution limit | $72,000; compensation limit $360,000 | https://www.irs.gov/pub/irs-dft/p560--dft.pdf | "is $72,000 for 2026"; "For 2026, the maximum compensation used for figuring contributions and benefits is $360,000." |
| Estimated tax | Required if you expect to owe at least $1,000; 110% safe harbor if 2025 AGI over $150,000 ($75,000 MFS) | https://www.irs.gov/pub/irs-pdf/f1040es.pdf | "You expect to owe at least $1,000 in tax for 2026"; "If your adjusted gross income (AGI) for 2025 was more than $150,000 ($75,000 if your filing status for 2026 is married filing separately), substitute 110% for 100%" |
| Household employee threshold | $3,000 cash wages to one employee | https://www.irs.gov/pub/irs-pdf/f1040sh.pdf | "Did you pay any one household employee cash wages of $3,000 or more in 2026?" |
| Social Security taxability base | $25,000 ($32,000 MFJ) | https://www.irs.gov/pub/irs-dft/i1040gi--dft.pdf | "one-half of your social security benefits plus your other gross income and any tax-exempt interest is more than $25,000 ($32,000 if married filing jointly)" |
| Schedule B threshold | over $1,500 | https://www.irs.gov/pub/irs-dft/i1040sb--dft.pdf | "You had over $1,500 of taxable interest or ordinary dividends." |
| Foreign tax credit election | $300 ($600 MFJ) | https://www.irs.gov/pub/irs-dft/i1040gi--dft.pdf | "The total of your foreign taxes wasn't more than $300 (not more than $600 if married filing jointly)." |
| Passive loss allowance | $25,000; reduced by 50% of MAGI over $100,000; gone at $150,000 | https://www.irs.gov/pub/irs-dft/i8582--dft.pdf | "your special allowance is limited to 50% of the difference between $150,000 ($75,000 if married filing separately) and your MAGI" |
| Simplified home office | $5 per sq ft, maximum 300 sq ft | https://www.irs.gov/pub/irs-dft/i1040sc--dft.pdf | "The area you use to figure your deduction cannot exceed 300 square feet." |

## 3. New York State, New York City and Yonkers personal income tax for tax year 2026, plus NJ and CT commuter returns

Checked on 2026-12-21. Every fact below comes from the official page or PDF cited beside it, and every PDF was downloaded and its text extracted. Anything that could not be confirmed on an official page is marked **unconfirmed**.

Shorthand used for URLs that repeat:

- `T26` = `https://www.tax.ny.gov/pdf/2026/inc/` (2026 tax-year form PDFs)
- `H26` = `https://www.tax.ny.gov/forms/html-instructions/2026/it/` (2026 tax-year HTML instructions)
- `T25` = `https://www.tax.ny.gov/pdf/2025/inc/` (2025 fallbacks)

The fully expanded URL is the shorthand followed directly by the file name, e.g. `T26` + `it213_2026_fill_in.pdf` = https://www.tax.ny.gov/pdf/2026/inc/it213_2026_fill_in.pdf.

---

### 0. Which 2026 New York forms and instructions are published

**Key finding:** the four main forms (IT-201, IT-203, IT-196, IT-214) still return a one-page placeholder PDF that says "This form is not yet available for the 2026 tax year". But the **2026 HTML instructions for them are already published**, including all 2026 rate schedules, the standard deduction and the credit tables:

- IT-201-I, "Updated: December 16, 2026"
- IT-203-I, "Updated: December 16, 2026"
- IT-196-I, "Updated: December 18, 2026"
- IT-214-I, "Updated: December 17, 2026"

The 2026 PDF instruction booklets are not published. Most `T26…i_2026.pdf` paths return 404, and IT-196-I and IT-214-I return the placeholder. https://www.tax.ny.gov/pdf/current_forms/it/it201i.pdf is still the 2025 booklet ("What's new for 2025").

| Form | 2026 URL checked | Status on 2026-12-21 |
|---|---|---|
| IT-201 | T26 `it201_2026_fill_in.pdf` (also https://www.tax.ny.gov/pdf/current_forms/it/it201_fill_in.pdf) | **NOT YET AVAILABLE**: the PDF text is "This form is not yet available for the 2026 tax year". 2025 fallback: T25 `it201_2025_fill_in.pdf` |
| IT-203 | T26 `it203_2026_fill_in.pdf` | **NOT YET AVAILABLE** (same placeholder). Fallback: T25 `it203_2025_fill_in.pdf` |
| IT-196 | T26 `it196_2026_fill_in.pdf`; T26 `it196i_2026.pdf` | **NOT YET AVAILABLE** (form and PDF instructions are placeholders). The HTML instructions H26 `it196i-2026.htm` are published. Fallback: T25 `it196_2025_fill_in.pdf` |
| IT-214 | T26 `it214_2026_fill_in.pdf`; T26 `it214i_2026.pdf` | **NOT YET AVAILABLE** (placeholders). The HTML instructions H26 `it214i-2026.htm` are published. Fallback: T25 `it214_2025_fill_in.pdf` |
| IT-370 (extension) | T26 `it370_2026_fill_in.pdf` | **NOT YET AVAILABLE** (placeholder) |
| IT-201-X, IT-203-X | T26 `it201x_2026_fill_in.pdf`, `it203x_2026_fill_in.pdf` | **NOT YET AVAILABLE** (placeholders) |
| IT-201-I, IT-203-I (PDF booklets) | T26 `it201i_2026.pdf`, `it203i_2026.pdf` | 404. The HTML versions are published: H26 `it201i-2026.htm`, H26 `it203i-2026.htm` |
| IT-203-A, IT-201-V, IT-203-F | T26 `it203a_2026_fill_in.pdf`, `it201v_2026_fill_in.pdf`, `it203f_2026_fill_in.pdf` | 404 at the guessed path. Whether they are published elsewhere is **unconfirmed** |
| IT-2105 for 2027 estimates | `https://www.tax.ny.gov/pdf/2027/inc/it2105_2027_fill_in.pdf` | 404. The estimated-tax listing still shows "IT-2105 (Fill-in) (2026)" |
| **Published 2026 PDFs** (the barcode contains "26", e.g. "213001260099") | T26 + `it2`, `it112r`, `it112c`, `it195`, `it201att`, `it203att`, `it203b`, `it209`, `it213`, `it213att`, `it215`, `it216`, `it219`, `it225`, `it227`, `it270`, `it272`, `it360_1`, `it653`, `it1099r`, `nyc210`, `y203`, `it2105` (each `_2026_fill_in.pdf`); also T26 `it2105i_2026.pdf` | **PUBLISHED** |
| **Published 2026 HTML instructions** | H26 + `it201i`, `it203i` (includes IT-195, IT-201-ATT, IT-203-ATT and IT-203-B instructions), `it196i`, `it112ri`, `it209i`, `it213i`, `it214i`, `it215i`, `it216i`, `it219i`, `it225i`, `it272i`, `it360-1i`, `nyc210i`, `y203i` (each `-2026.htm`) | **PUBLISHED** (each is dated "Updated" between Sept 3 and Dec 18, 2026) |
| NYC-202 / NYC-202S (NYC Department of Finance) | https://www.nyc.gov/assets/finance/downloads/pdf/26pdf/business_tax_forms/nyc-202_2026.pdf (and the `-instr_2026` file) | **NOT PUBLISHED** (404). The nyc.gov UBT page lists only "2026 Unincorporated business tax - NYC-5UB, NYC-5UBTI" (estimated tax) and "2025 unincorporated business tax (UBT) forms". 2025: https://www.nyc.gov/assets/finance/downloads/pdf/25pdf/business_tax_forms/nyc-202_2025.pdf |
| NJ-1040, NJ-1040NR, Schedule NJ-COJ | https://www.nj.gov/treasury/taxation/pdf/current/1040.pdf, …/1040nr.pdf, …/schedulenjcoj.pdf | **PUBLISHED for 2026** (the instruction booklets are headed "2026 Form NJ-1040" and "2026 Form NJ-1040NR"; all three PDFs are 2026 versions) |
| CT-1040, CT-1040NR/PY | https://portal.ct.gov/-/media/drs/forms/2026/income/ct-1040_1226.pdf, …/ct-1040nrpy_1226.pdf, …/2026-ct-1040-instructions_1226.pdf, …/2026-ct-1040nrpy-instructions_1226.pdf | **PUBLISHED for 2026** (Rev. 12/26) |

Form listing pages: https://www.tax.ny.gov/forms/income_fullyear_forms.htm, https://www.tax.ny.gov/forms/income_partyear_forms.htm, https://www.tax.ny.gov/forms/income_nonresident_forms.htm, https://www.tax.ny.gov/forms/income_credit_forms.htm, https://www.tax.ny.gov/forms/income_estimated_forms.htm. Several forms (IT-2, IT-196, IT-201, IT-203, IT-213, IT-214, IT-360.1, IT-1099-R, NYC-210) are linked through "e-file first" pages such as https://www.tax.ny.gov/pit/ads/efile_addit201.htm rather than straight to the PDF.

What's new for 2026, from the Department: https://www.tax.ny.gov/guidance/new/2026/income.htm ("Updated: December 1, 2026").

The IT-201 and IT-203 line numbers below come from the 2026 HTML instructions. The 2026 forms themselves are not published, so the line numbers are as the instructions state them.

---

### Part 1. Forms by situation

#### 1.1 Full-year resident vs nonresident and part-year resident

| Form | Exact trigger | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-201 | Full-year NYS resident **and** any of: "You must file a federal return."; "your federal adjusted gross income for 2026 plus New York additions was more than $4,000 ($3,100 if you are single and can be claimed as a dependent on another taxpayer's federal return)"; you want a refund of NYS/NYC/Yonkers withholding; you want refundable or carryover credits. "If you moved into New York State on any day other than January 1, or moved out of New York State on any day other than December 31," do not use IT-201. | H26 `it201i-2026.htm` | T26 `it201_2026_fill_in.pdf` | Form not yet available; instructions published |
| IT-203 | Nonresident or part-year resident with "income from a New York State source … and your New York adjusted gross income (Federal amount column) is more than your New York State standard deduction". Also required to claim a refund of withholding, to claim refundable or carryover credits, for a lump-sum separate tax (IT-230), or for a NYS-only NOL. Part-year residents report all income for the resident period plus NY-source income for the nonresident period. | H26 `it203i-2026.htm` | T26 `it203_2026_fill_in.pdf` | Form not yet available; instructions published |
| IT-203-B | "If you earned salary or wages both inside and outside of New York State, you must complete Schedule A on Form IT-203-B." Allocation is by work days. "normal work days spent at home are considered days worked in New York State" unless the assigned office is outside NY or the home office is a "bona fide employer office" (convenience of the employer rule, TSB-M-06(5)I). Schedule C is the college tuition itemized deduction for IT-203 filers. | H26 `it203i-2026.htm` (IT-203-B section) | T26 `it203b_2026_fill_in.pdf` | Published |
| IT-203-ATT | "If you are claiming any nonrefundable credits, complete the appropriate credit forms and Form IT-203-ATT"; also for other NYS taxes (IT-203 line 49 comes from "Form IT-203-ATT, line 33"). | H26 `it203i-2026.htm` | T26 `it203att_2026_fill_in.pdf` | Published |
| IT-201 / IT-203 for mixed-residence couples | "If one of you was a New York State resident and the other was a nonresident or part-year resident, you must each file a separate New York return … However, if you both choose to file a joint New York State return, use Form IT-201". | H26 `it201i-2026.htm` | n/a | n/a |

#### 1.2 New York City resident tax and city credits (all on IT-201; on IT-203 for part-year city residents)

NYC residency: "your domicile is New York City; or you have a permanent place of abode there and you spend 184 days or more in the city. All city residents' income, no matter where it is earned, is subject to New York City personal income tax." Source: https://www.tax.ny.gov/pit/file/nonresident-faqs.htm

| Item | Line / form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|---|
| NYC resident tax | IT-201 line 47a | Full-year NYC resident who must file NYS. "Is line 47 (your New York City taxable income) less than $65,000? If Yes, find your New York City resident tax using the 2026 New York City Tax Table … If No, … New York City tax rate schedule". Part-year: line 50 via IT-360.1. | H26 `it201i-2026.htm`; https://www.tax.ny.gov/pit/file/nyc_yonkers_residents.htm; https://www.tax.ny.gov/pit/file/tax-tables/2026.htm | T26 `it201_2026_fill_in.pdf` | Form not yet available |
| NYC school tax credit (fixed amount) | IT-201 line 69 (IT-203 line 60) | NYC resident or part-year resident, not claimable as a dependent, and "income" ≤ $250,000. Income means federal AGI minus IRA distributions. Full-year residents: "$63" (filing status 1, 3 or 4) or "$125" (filing status 2 or 5). Part-year residents use the proration chart ($5 to $63, or $10 to $125, by months). Non-filers claim it on NYC-210. | H26 `it201i-2026.htm`; H26 `nyc210i-2026.htm` | T26 `nyc210_2026_fill_in.pdf` | NYC-210 published |
| NYC school tax credit (rate reduction amount) | IT-201 line 69a (IT-203 line 60a) | NYC resident or part-year resident, not a dependent, "income" ≤ $500,000. Formula in Part 2. | H26 `it201i-2026.htm` | (on IT-201) | Instructions published |
| NYC household credit | IT-201 line 48 | NYC resident, not claimable as a dependent. Single: FAGI ≤ $12,500 ($15, or $10 if over $10,000). Filing status 2/4/5: FAGI ≤ $22,500, $30 down to $10 per person. MFS: table 6. | H26 `it201i-2026.htm` | (on IT-201) | Instructions published |
| NYC earned income credit | IT-215 Worksheet C → IT-201 line 70 | "If you were a full-year or part-year resident of New York City, you also qualify for the New York City EIC" (you must have claimed the federal EIC). Rate is 10% to 30% of the federal EIC by NYAGI (Part 2). | H26 `it215i-2026.htm` | T26 `it215_2026_fill_in.pdf` | Published |
| NYC child and dependent care credit | IT-216 lines 17–27 → IT-201 line 64 | You must qualify for the NYS credit, have been an NYC resident at any time in the year, "have FAGI of $30,000 or less", and be "claiming a qualifying individual under 4 years of age as of December 31". | H26 `it216i-2026.htm` | T26 `it216_2026_fill_in.pdf` | Published |
| NYC income tax elimination credit | IT-270 → IT-201 line 70a (IT-203 line 60b) | Full-year or part-year NYC resident who "claims one or more dependents, has a federal adjusted gross income (FAGI) within an applicable income threshold, does not claim a … PTET credit, and has investment income of $10,000 or less". FAGI thresholds by number of dependents are in the 2026 IT-270 instructions, line 2 (H26 `it270i-2026.htm`): MFJ or QSS $37,765 for one dependent up to $94,340 for seven or more; single, HOH or MFS $32,339 for one up to $90,705 for eight or more. Investment income over $10,000 disqualifies (line D). | https://www.tax.ny.gov/legal/2025/pit-corp-changes.htm | T26 `it270_2026_fill_in.pdf` | Published |
| NYC UBT credit | IT-219 → IT-201-ATT line 10 → IT-201 line 53 | See 1.8. | H26 `it219i-2026.htm` | T26 `it219_2026_fill_in.pdf` | Published |

#### 1.3 New Jersey or Connecticut resident commuting into NYC

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| **No NYC tax** | "If you are a nonresident, you are not liable for New York City personal income tax but may be subject to Yonkers nonresident earning tax if your income is sourced to the city of Yonkers." | https://www.tax.ny.gov/pit/file/nonresident-faqs.htm | n/a | n/a |
| NY IT-203 | NY-source income (wages for services performed in NYS) and NYAGI (Federal amount column) above the NY standard deduction. See 1.1. | H26 `it203i-2026.htm` | T26 `it203_2026_fill_in.pdf` | Not yet available |
| NY IT-203-B Schedule A | Needed when wages were earned partly inside and partly outside NY. Work-from-home days count as NY days unless they are a necessity of the employer (convenience rule). | H26 `it203i-2026.htm` | T26 `it203b_2026_fill_in.pdf` | Published |
| IT-2 | Required with a paper return for every W-2 (see 1.20). | https://www.tax.ny.gov/forms/income_nonresident_forms.htm | T26 `it2_2026_fill_in.pdf` | Published |
| NJ-1040 + **Schedule NJ-COJ** (NJ resident) | NJ-1040 is required if "your gross income from everywhere for the entire year was more than the filing threshold": $10,000 for single or MFS, $20,000 for MFJ, HOH or qualifying widow(er). Schedule NJ-COJ: "Complete this schedule only if you had income from outside New Jersey that was taxed by another jurisdiction and subject to New Jersey Income Tax in the same tax year. … It is not necessarily a dollar-for-dollar credit." | https://www.nj.gov/treasury/taxation/prntgit.shtml | https://www.nj.gov/treasury/taxation/pdf/current/1040.pdf ; https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf ; https://www.nj.gov/treasury/taxation/pdf/current/schedulenjcoj.pdf | 2026 published |
| CT-1040 + **Schedule 2** (CT resident) | "If all or part of the income reported on this return is subject to income tax in a qualifying jurisdiction and you have filed a return and paid income taxes to that jurisdiction, complete Form CT‑1040, Schedule 2, and enter the amount from Line 59 here [Line 7]. … You must attach a copy of your return filed with the qualifying jurisdiction(s) or the credit will be disallowed." | https://portal.ct.gov/drs/drs-forms/current-year-forms/individual-income-tax-forms | https://portal.ct.gov/-/media/drs/forms/2026/income/ct-1040_1226.pdf ; https://portal.ct.gov/-/media/drs/forms/2026/income/2026-ct-1040-instructions_1226.pdf | 2026 published |

#### 1.4 NY resident who works part of the year in another state, or owns rental property in another state

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-201 line 41 + **IT-112-R** | Use it "if you had income sourced to and taxed by another state, a local government within another state, or the District of Columbia, and you were: a full-year or part-year resident of New York State". The credit is limited to "the portion of the tax that applies to income sourced to and taxed by the other taxing authority while you were a New York State resident". Use one IT-112-R per state. There is no credit for tax on interest or dividends from intangibles unless they come from a business in that state. Canada uses IT-112-C. | H26 `it112ri-2026.htm` | T26 `it112r_2026_fill_in.pdf` | Published |
| IT-225 A-220 | "If you claimed the New York State resident credit for any pass-through entity tax paid to other jurisdictions … enter the total amount of tax paid to the other states used to calculate such credits". | H26 `it225i-2026.htm` | T26 `it225_2026_fill_in.pdf` | Published |
| NJ-1040NR | "You must file a nonresident return if you received income from a New Jersey source while you were a nonresident and your income for the entire year (not just your period of nonresidency) was more than the filing threshold" ($10,000 or $20,000). This covers NJ wages and NJ rental property. | https://www.nj.gov/treasury/taxation/prntgit.shtml | https://www.nj.gov/treasury/taxation/pdf/current/1040nr.pdf ; https://www.nj.gov/treasury/taxation/pdf/current/1040nri.pdf | 2026 published |
| CT-1040NR/PY | Nonresident "with Connecticut-sourced income who meets the Gross Income Test" (or had CT withholding, estimated payments, a PE tax credit, or federal AMT). Gross income test for 2026: "$12,000 and you are married filing separately; $15,000 and you are filing single; $19,000 and you are filing head of household; or $24,000 and you are married filing jointly or qualifying surviving spouse." | https://portal.ct.gov/drs/individuals/nonresident-part-year/tax-information | https://portal.ct.gov/-/media/drs/forms/2026/income/ct-1040nrpy_1226.pdf ; https://portal.ct.gov/-/media/drs/forms/2026/income/2026-ct-1040nrpy-instructions_1226.pdf | 2026 published |

#### 1.5 Moving into or out of New York State or NYC during the year

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-203 (part-year resident) | You moved into or out of NYS on a day other than Jan 1 / Dec 31. NY-source income = "all income reported on your federal return for the period you are a resident of New York State; and the New York source income for the period you were a nonresident". Special accruals apply. | H26 `it203i-2026.htm` | T26 `it203_2026_fill_in.pdf` | Not yet available |
| IT-360.1 | "If during the tax year you had a New York City or Yonkers change of resident status, you must complete Form IT‑360.1. If you changed your New York City or Yonkers residence, but not your New York State residence, submit Form IT‑360.1 with Form IT‑201 … If you changed both your New York State residence and New York City or Yonkers residence during the same tax year, you must complete both Form IT‑203 … and Form IT‑360.1." The result goes on IT-201 line 50 (NYC) or line 57 (Yonkers), or IT-203 line 51 or 54. | H26 `it360-1i-2026.htm` | T26 `it360_1_2026_fill_in.pdf` | Published |
| Y-203 (Yonkers part-year) | "You may also have to file Form Y-203 … to report any wages or net earnings from self-employment that you received from Yonkers sources during your Yonkers nonresident period." | H26 `it360-1i-2026.htm`; H26 `y203i-2026.htm` | T26 `y203_2026_fill_in.pdf` | Published |
| NJ-1040 / CT-1040NR/PY part-year | The NJ part-year return covers the NJ residence period and prorates exemptions and deductions. CT part-year residents file CT-1040NR/PY if they meet the gross income test. | (NJ and CT URLs in 1.3 and 1.4) | | 2026 published |

#### 1.6 Yonkers resident surcharge and Yonkers nonresident earnings tax

| Item | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| Yonkers resident surcharge, IT-201 line 55 | "If you were a resident of Yonkers, did you enter an amount that is more than 0 on line 46? … complete the Yonkers worksheet". The worksheet subtracts certain refundable credits from line 46, then applies "Yonkers resident tax rate (16.75%)". | H26 `it201i-2026.htm`; https://www.tax.ny.gov/pit/file/nyc_yonkers_residents.htm | (on IT-201) | Instructions published |
| Y-203, Yonkers nonresident earnings tax (IT-201 line 56 / IT-203 line 53) | "if you file or are required to file a New York State return, and you are a nonresident of Yonkers who earns wages or carries on a trade or business there, or are a member of a partnership that carries on a trade or business there". Not required if Yonkers wages were "not more than $3,000", or if there was one employer and the correct tax was withheld. Each spouse files a separate Y-203. | H26 `y203i-2026.htm` | T26 `y203_2026_fill_in.pdf` | Published |

#### 1.7 MCTMT for self-employed individuals in the MCTD

| Item | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-201 lines 54a–54e; IT-203 lines 52b–52f | "If an individual's net earnings from self-employment allocated to either zone exceed $150,000 for the tax year, then you are subject to the MCTMT. The $150,000 threshold is calculated on an individual basis, even if you file a joint income tax return." Zone 1 is Bronx, Kings, New York, Queens, Richmond. Zone 2 is Dutchess, Nassau, Orange, Putnam, Rockland, Suffolk, Westchester. "Only enter an amount on line 54a if your net earnings from self-employment allocated to Zone 1 exceed $150,000". Lines: 54c = 54a × 0.60%, 54d = 54b × 0.34%, 54e = total. Threshold history: "$50,000 for tax years 2025 and prior. $150,000 for tax year 2026 and after." START-UP NY owners use IT-6-SNY. Estimated payments are required for "any amount" of MCTMT. | H26 `it201i-2026.htm`; H26 `it203i-2026.htm`; https://www.tax.ny.gov/pit/file/nyc_yonkers_residents.htm | T26 `it201_2026_fill_in.pdf` / T26 `it203_2026_fill_in.pdf` | Forms not yet available |

#### 1.8 NYC unincorporated business tax (sole proprietors)

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| NYC-202 / NYC-202S (filed with NYC DOF, not with the state return) | "any individual or unincorporated entity that carries on or liquidates a trade, business, profession or occupation wholly or partly within New York City and has a total gross income from all business regardless of where carried on of more than $95,000 (prior to any deduction for cost of goods sold or services performed) must file an Unincorporated Business Tax Return" (2025 instructions). "Individuals must file on Form NYC-202 or NYC-202S. Single-member LLCs must file on Form NYC-202." NYC-202S applies only if you do not allocate income, have no investment capital or income, do not modify depreciation, owe no estimated-tax penalty, etc. IT-201-I adds: "Since New York State does not administer the New York City unincorporated business tax, do not file your Form NYC-202 or NYC-202S with your state return." | https://nyc.gov/site/finance/business/business-unincorporated-business-tax-ubt.page | 2025: https://www.nyc.gov/assets/finance/downloads/pdf/25pdf/business_tax_forms/nyc-202_2025.pdf ; https://www.nyc.gov/assets/finance/downloads/pdf/25pdf/business_tax_forms/nyc-202-instr_2025.pdf ; https://www.nyc.gov/assets/finance/downloads/pdf/25pdf/business_tax_forms/nyc-202s_2025.pdf | **2026 NYC-202 not published** (404). Only the 2026 estimated form NYC-5UBTI is up: https://www.nyc.gov/assets/finance/downloads/pdf/26pdf/business_tax_forms/nyc-5ubti_2026.pdf. Whether the $95,000 threshold carries to 2026 is **unconfirmed** |
| IT-219 (UBT credit against NYC personal income tax) | "A New York City resident individual … or a New York City part-year resident individual … may be eligible for a credit … for New York City unincorporated business tax (UBT) imposed." The credit percentage depends on NYC taxable income (Part 2). It is nonrefundable and cannot be carried over. It flows to IT-201-ATT (then IT-201 line 53) or to IT-360.1. | H26 `it219i-2026.htm` | T26 `it219_2026_fill_in.pdf` | Published |

#### 1.9 New York itemized deductions (IT-196) and SALT

| Item | Exact rule | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-196 | "You can choose to itemize your deductions for New York State income tax purposes whether or not you itemized your deductions on your federal income tax return." IT-201 line 34: "enter the larger of the Standard or Itemized deduction". "If you choose the itemized deduction, you must submit Form IT-196". MFS: "both of you must take the standard deduction unless both of you choose to itemize". IT-201 Item B records whether you itemized federally. | H26 `it196i-2026.htm`; H26 `it201i-2026.htm` | T26 `it196_2026_fill_in.pdf` | **Form not yet available**; HTML instructions published |
| SALT: federal cap does not apply | "For federal income tax purposes, the deduction for state and local taxes is generally limited to $40,400 ($20,200 if married filing separately). … Your New York State itemized deduction for state and local taxes you paid is not subject to this federal limit and you can deduct foreign taxes paid on real estate." If you did not itemize federally, compute taxes "as if you had, using the 2017 instructions for federal Schedule A". | H26 `it196i-2026.htm` | | |
| SALT: income-tax add-back (line 41 subtraction) | "New York does not allow certain itemized deductions, such as the deduction for state and local income taxes (or general sales tax, if applicable)". Line 41 subtracts "State and local income taxes (or general sales tax, if applicable) from Form IT-196, line 5 and any foreign income taxes included on line 8." High-income limits: line 46 is a reduction computed by worksheet for NYAGI over $100,000 (Worksheet 3 up to $475,000, Worksheet 4 up to $525,000, 50% of line 45 up to $1,000,000). At line 47, NYAGI "more than $1,000,000, but not more than $10,000,000, enter 50% (0.50) of line 19; more than $10,000,000, enter 25% (0.25) of line 19" (line 19 = charitable contributions). | H26 `it196i-2026.htm` | | |
| PTET add-backs | IT-225 A-219 (NYS PTET credit claimed), A-220 (PTET paid to other states used for IT-112-R), A-222 (NYC PTET). | H26 `it225i-2026.htm` | T26 `it225_2026_fill_in.pdf` | Published |

#### 1.10 IT-225 New York modifications

| Item | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-225 | "To report any New York State additions and subtractions to federal adjusted gross income that do not have their own line on your return, complete Form IT-225". Totals go to IT-201 line 23 (additions) and line 31 (subtractions). New for 2026: **S-145** qualified tips, "not to exceed $25,000, to the extent allowed as a federal deduction pursuant to IRC § 224"; **S-146** IRC § 962 CFC distributions. IT-203 filers report the 529 deduction and distributions as S-103 and S-104. | H26 `it225i-2026.htm`; https://www.tax.ny.gov/guidance/new/2026/income.htm | T26 `it225_2026_fill_in.pdf` | Published |

#### 1.11 IT-201-ATT (and IT-203-ATT)

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-201-ATT | "If you are claiming any nonrefundable credits, complete the appropriate credit forms and Form IT-201-ATT" (line 42). "If you are subject to any other taxes, complete … Part 2 of Form IT-201-ATT" (line 45). Other NYC taxes come from Part 3, line 34 (line 51). NYC nonrefundable credits come from Section C, line 10 (line 53). "Other refundable credits from Form IT-201-ATT, Part 1, Section D, line 18" (line 71). | H26 `it201i-2026.htm` | T26 `it201att_2026_fill_in.pdf` | Published |
| IT-203-ATT | Same triggers for IT-203 (lines 47 and 49). | H26 `it203i-2026.htm` | T26 `it203att_2026_fill_in.pdf` | Published |

#### 1.12 NY earned income credit and noncustodial parent credit

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-215 (NYS and NYC EIC) | "Generally, if you claimed the federal earned income tax credit, you qualify for the New York State earned income credit (EIC)." "If your investment income is more than $12,200, you cannot claim the New York State and New York City EIC." The NYS EIC is reduced by the household credit. Lines: IT-201 line 65, IT-203 line 43, NYC EIC IT-201 line 70. | H26 `it215i-2026.htm` | T26 `it215_2026_fill_in.pdf` | Published |
| **IT-209** (noncustodial parent EIC; IT-215 is the general New York earned income credit, the noncustodial parent version is IT-209) | You must be a full-year NYS resident, a noncustodial parent, "at least 18 years of age", and have paid child support through a NYS Support Collection Unit. The credit is "the greater of: 20% of the federal EIC you could have claimed if the noncustodial child met the definition of a qualifying child … or 2.5 times the federal EIC you could have claimed … as if you had no qualifying children." You may claim the noncustodial EIC or the NYS EIC on IT-215: "You may not claim both." IT-201 line 66. | H26 `it209i-2026.htm` | T26 `it209_2026_fill_in.pdf` | Published |

#### 1.13 Empire State child credit (IT-213)

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-213 → IT-201 line 63 | "The Empire State child credit is available to full year residents who have at least one qualifying child." A qualifying child "is under 17 years old on December 31" and is a citizen, national or ITIN holder. "Submit Form IT-213 with your Form IT-201." Use IT-213-ATT for more than six children. Amounts and phase-out are in Part 2. | H26 `it213i-2026.htm`; https://www.tax.ny.gov/pit/credits/empire_state_child_credit.htm | T26 `it213_2026_fill_in.pdf`; T26 `it213att_2026_fill_in.pdf` | Published |

#### 1.14 NY child and dependent care credit (IT-216), **rewritten for 2026**

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-216 → IT-201 line 64 | "a New York State resident who is required to file Form IT-201", who directly paid qualifying expenses "so you could work or attend school full-time", is not a dependent, and is not MFS (with exceptions). From What's new: "taxpayers may claim an enhanced and simplified credit that is no longer based on the federal credit. … the credit is now limited to New York State residents filing an IT-201". A qualifying individual is under 13 or incapable of self-care. **Nonresidents and part-year residents (IT-203) can no longer claim the NYS credit.** | H26 `it216i-2026.htm`; https://www.tax.ny.gov/guidance/new/2026/income.htm | T26 `it216_2026_fill_in.pdf` | Published |

#### 1.15 College tuition credit or itemized deduction (IT-272)

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-272 → IT-201 line 68 (or IT-196 deduction) | "Full-year New York State residents only." You do not qualify if you "are claimed as a dependent on another person's New York State tax return; or file Form IT-203". Undergraduate tuition only. You may claim the credit or the deduction, "but not both". IT-203 filers may take only the itemized deduction, on IT-203-B Schedule C. | H26 `it272i-2026.htm` | T26 `it272_2026_fill_in.pdf` | Published |

#### 1.16 Pension and annuity exclusion; Social Security

| Item | Exact rule | Page URL | PDF URL |
|---|---|---|---|
| IT-201 line 29 (IT-203 line 28): pension, annuity and IRA exclusion | "If Yes, and you were 59½ or older before January 1, 2026, enter the qualifying pension, annuity, and IRA income included in your 2026 federal adjusted gross income, but not more than $20,000. If you became 59½ during 2026, enter only the amount you received after you became 59½". Each qualifying spouse gets $20,000 of their own; the unused part cannot be shared. The total with the S-124 disability exclusion is capped at $20,000. | H26 `it201i-2026.htm` | (on IT-201) |
| IT-201 line 26 (IT-203 line 25): NYS, local and federal government pensions | Subtracted in full: "If you received a pension or other distribution from a New York State or local government pension plan or federal government pension plan, you may subtract the amount of distribution that was included in your federal adjusted gross income, regardless of your age or of the form the payment(s) take." | H26 `it201i-2026.htm`; https://www.tax.ny.gov/pit/file/information_for_seniors.htm | |
| Social Security, IT-201 line 27 / IT-203 line 26 | "Social security benefits that are included in federal adjusted gross income may be subtracted from your federal adjusted gross income when computing your New York adjusted gross income." IT-203-I line 15: "Also enter this amount on line 26." | https://www.tax.ny.gov/pit/file/information_for_seniors.htm; H26 `it203i-2026.htm` | |

#### 1.17 New York 529 College Savings Program

| Item | Exact rule | Page URL |
|---|---|---|
| IT-201 line 30 (IT-203 filers: IT-225 S-103) | "as an account owner, made contributions, enter the amount up to $5,000 ($10,000 for married taxpayers filing a joint return)". Nonqualified withdrawals are added back on IT-201 line 22. IT-203 filers enter S-103 "in the Total amount column only". Refunds can be deposited to NYS 529 accounts with IT-195 (line 78a). | H26 `it201i-2026.htm`; H26 `it225i-2026.htm` |

#### 1.18 Real property tax credit (IT-214)

| Form | Exact eligibility | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-214 → IT-201 line 67 (can be filed alone) | You must meet all of these: "Your federal adjusted gross income was $18,000 or less. You occupied the same New York residence for six months or more. You were a New York State resident for all of 2026. You could not be claimed as a dependent … Your residence was not completely exempted from real property taxes. The current market value of all real property you owned … was $85,000 or less." Renters: "The average monthly rent … was $450 or less". The maximum credit is "$75" if everyone is under 65, or "$375" if anyone is 65+. Changed by the 2025 law: "eligibility for the credit is based on federal adjusted gross income (FAGI) instead of household income". | H26 `it214i-2026.htm`; https://www.tax.ny.gov/legal/2025/pit-corp-changes.htm | T26 `it214_2026_fill_in.pdf` | **Form not yet available**; HTML instructions published |

#### 1.19 Household credit

| Item | Exact rule | Page URL |
|---|---|---|
| NYS household credit, IT-201 line 40 (IT-203 line 39) | Not allowed if Item C (dependent) = Yes. Table 1 (single): $75 down to $20, then "28,000 \| No credit is allowed; do not make an entry on Form IT-201, line 40." Table 2 (filing status 2, 4, 5): by FAGI and household size, e.g. ≤$5,000 with 1 person = $90, plus $15 per extra person; FAGI over $32,000 gets no credit. Table 3 is for MFS. | H26 `it201i-2026.htm` |
| NYC household credit, IT-201 line 48 | See 1.2. | H26 `it201i-2026.htm` |

#### 1.20 IT-2 and IT-1099-R

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-2 | "Complete Form IT-2, Summary of W-2 Statements, for all federal Forms W-2 (or W-2c) you received. You must complete a W-2 record for each W-2 you receive, even if it does not show any New York State, New York City (NYC), or Yonkers wages or tax withheld." Also required for foreign income without a W-2. "Do not send federal Form W-2". | H26 `it201i-2026.htm` | T26 `it2_2026_fill_in.pdf` | Published |
| IT-1099-R | "If you had New York State, New York City, or Yonkers tax withheld from annuities, pensions, retirement pay, or IRA payments, you must complete Form IT-1099-R". | H26 `it201i-2026.htm` | T26 `it1099r_2026_fill_in.pdf` | Published |

#### 1.21 Unemployment (NY Department of Labor Form 1099-G)

| Item | Exact rule | Page URL |
|---|---|---|
| Taxable by NY: yes | "If you received unemployment benefits in 2026, you must report the information from Department of Labor (DOL) Form 1099-G … on your federal and New York State returns". There is no NYS subtraction except railroad unemployment insurance (S-122). The tax.ny.gov 1099-G "does not include unemployment compensation". Withholding is optional: "If you choose to withhold state taxes, 2.5% will be deducted from your weekly benefit payment" (federal is 10%). Nonresidents (IT-203 line 14) allocate the NY-source portion. | H26 `it201i-2026.htm`; https://www.tax.ny.gov/pit/file/1099g.htm; https://dol.ny.gov/node/67756; H26 `it203i-2026.htm` |

#### 1.22 Estimated tax (IT-2105)

| Form | Exact condition | Page URL | PDF URL | 2026 status |
|---|---|---|---|---|
| IT-2105 | "Generally, you must pay estimated tax if you expect to owe at least $300 of New York State or New York City or Yonkers income tax after deducting tax withheld and credits you are entitled to claim, or any amount of metropolitan commuter transportation mobility tax." 2026 installments are due April 15, June 15 and Sept 15, 2026, plus Jan 15, 2027. Safe harbor is 100% of the prior-year tax, or "110% … if … the NYAGI … shown on that return is more than $150,000 [$75,000 if married filing separately for 2026]". | H26 `it201i-2026.htm`; https://www.tax.ny.gov/pit/ads/it2105mn.htm | T26 `it2105_2026_fill_in.pdf`; T26 `it2105i_2026.pdf` | 2026 form published; 2027 form not yet (404) |

#### 1.23 One-time payments in 2025–2026

| Payment | Facts | Taxable? | URL |
|---|---|---|---|
| Inflation refund checks (mailed fall 2025) | Under the 2025 IT-201-I, line 25: "If you received an inflation refund check from the Tax Department and included the check amount in the calculation of federal adjusted gross income reported on line 19, then enter that amount on line 25. Checks were mailed in the fall of 2025." | **Not taxed by NY**: it is subtracted on line 25 if it was in federal AGI. Federal treatment is **unconfirmed** (not on an official page I read). The tax.ny.gov program page https://www.tax.ny.gov/pit/inflation-refund-checks.htm now returns **404**. | https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf |
| **POWER energy rebate check** (fall 2026) | "The 2026-2027 New York State budget established an energy rebate check program". Eligibility: "timely filed a New York State Resident Income Tax Return, Form IT-201, for tax year 2024; reported income within the qualifying thresholds below; and were not claimed as a dependent". Amounts by 2024 NYAGI (IT-201 line 33): "Single Head of household Married filing separate $150,000 or less $100 Married filing joint Qualifying surviving spouse $150,000 or less $200 more than $150,000, but not more than $300,000 $150". | **Unconfirmed** for both NY and federal. The POWER page, the 2026 IT-201-I and IT-225-I say nothing about its tax treatment. | https://www.tax.ny.gov/pit/energy-rebate-check.htm |

---

### Part 2. Tax year 2026 parameters

How quotes are written: whitespace is collapsed, "…" marks text left out (including the source's ditto marks and dot leaders), and in the IT-2105-I rate-schedule quotes "/" marks a row break. Every quoted phrase was matched against the text extracted from the cited page or PDF on 2026-12-21.

| Parameter | Value (2026) | URL | Exact quoted phrase |
|---|---|---|---|
| NYS rate cut (FY2026 budget) | Rates are cut on taxable income up to $323,200 MFJ, $269,300 HOH and $215,400 single/MFS. The cut is phased in over 2026–2027. Top temporary rates are extended through 2032. Enacted by Part B of Ch. 59, L. 2025. | https://www.tax.ny.gov/guidance/new/2026/income.htm | "Beginning in tax year 2026, tax rates are reduced for taxable income up to; $323,200, if married filing jointly or surviving spouse; $269,300, if filing head of household; and $215,400 if single or married filing separate. These rate reductions will be phased in over a two-year period and fully implemented by 2027. The temporary top tax rates, previously scheduled to expire after tax year 2027, are extended through tax year 2032." |
| NYS schedule, **Single / MFS** | $0–8,500: 3.9%. 8,500–11,700: $332 + 4.4%. 11,700–13,900: $473 + 5.15%. 13,900–80,650: $586 + 5.4%. 80,650–215,400: $4,191 + 5.9%. 215,400–1,077,550: $12,141 + 6.85%. 1,077,550–5,000,000: $71,198 + 9.65%. 5,000,000–25,000,000: $449,714 + 10.3%. Over 25,000,000: $2,509,714 + 10.9% (each rate applies to the excess over the bracket floor). | H26 `it201i-2026.htm` (table "Single and married filing separately—filing status ① and ③"); T26 `it2105i_2026.pdf` p.10 | IT-2105-I (2026): "$ 0 $8,500 3.90% of line 5 / 8,500 11,700 $ 332 plus 4.40% of the excess over $8,500 / 11,700 13,900 473 plus 5.15% … / 13,900 80,650 586 plus 5.40% … / 80,650 215,400 4,191 plus 5.90% … / 215,400 1,077,550 12,141 plus 6.85% … / 1,077,550 5,000,000 71,198 plus 9.65% … / 5,000,000 25,000,000 449,714 plus 10.3% … / 25,000,000 .................. 2,509,714 plus 10.9%" |
| NYS schedule, **MFJ / QSS** | $0–17,150: 3.9%. 17,150–23,600: $669 + 4.4%. 23,600–27,900: $953 + 5.15%. 27,900–161,550: $1,174 + 5.4%. 161,550–323,200: $8,391 + 5.9%. 323,200–2,155,350: $17,928 + 6.85%. 2,155,350–5,000,000: $143,430 + 9.65%. 5M–25M: $417,939 + 10.3%. Over 25M: $2,477,939 + 10.9%. | same | "$ 0 $17,150 3.90% of line 5 / 17,150 23,600 $ 669 plus 4.40% of the excess over $17,150 / 23,600 27,900 953 plus 5.15% … / 27,900 161,550 1,174 plus 5.40% … / 161,550 323,200 8,391 plus 5.90% … / 323,200 2,155,350 17,928 plus 6.85% … / 2,155,350 5,000,000 143,430 plus 9.65% … / 5,000,000 25,000,000 417,939 plus 10.3% … / 25,000,000 … 2,477,939 plus 10.9%" |
| NYS schedule, **HOH** | $0–12,800: 3.9%. 12,800–17,650: $499 + 4.4%. 17,650–20,900: $712 + 5.15%. 20,900–107,650: $879 + 5.4%. 107,650–269,300: $5,564 + 5.9%. 269,300–1,616,450: $15,101 + 6.85%. 1,616,450–5M: $107,381 + 9.65%. 5M–25M: $433,894 + 10.3%. Over 25M: $2,493,894 + 10.9%. | same | "$ 0 $12,800 3.90% of line 5 / 12,800 17,650 $ 499 plus 4.40% of the excess over $12,800 / 17,650 20,900 712 plus 5.15% … / 20,900 107,650 879 plus 5.40% … / 107,650 269,300 5,564 plus 5.90% … / 269,300 1,616,450 15,101 plus 6.85% … / 1,616,450 5,000,000 107,381 plus 9.65% … / 5,000,000 25,000,000 433,894 plus 10.3% … / 25,000,000 … 2,493,894 plus 10.9%" |
| When to use table, schedule or worksheet | NYAGI ≤ $107,650: tax table (taxable income < $65,000) or rate schedule. NYAGI > $107,650: tax computation worksheets. | https://www.tax.ny.gov/pit/file/tax-tables/2026.htm; H26 `it201i-2026.htm` | "Is line 33 (your New York adjusted gross income) $107,650 or less? If Yes, find your New York State tax using the 2026 New York State Tax Table …; or if line 38 is $65,000 or more, use the New York State tax rate schedule below. … If No, see Tax computation – New York adjusted gross income of more than $107,650" |
| Supplemental tax ("tax table benefit recapture"), flat-rate phase-in | If NYAGI > $107,650 and taxable income is below the first recapture bracket (MFJ ≤ $161,550; single ≤ $215,400; HOH ≤ $269,300), compute tax at the flat rate (MFJ 5.4%; single and HOH 5.9%). Take the difference from the scheduled tax × (NYAGI − 107,650)/50,000, with the full flat rate applying once NYAGI ≥ $157,650. | H26 `it201i-2026.htm` (worksheets 1, 7, 12) | "If your New York adjusted gross income (line 33) is more than $107,650, but not more than $25,000,000, and your taxable income (line 38) is $215,400 or less … 3. Multiply line 2 by 5.9% (0.059) (Stop: If the line 1 amount is $157,650 or more, skip lines 4 through 8 and enter the line 3 amount on line 9)"; MFJ: "Multiply line 2 by 5.4% (0.054)" |
| Supplemental tax, higher brackets | Tax = scheduled tax + Recapture Base + Incremental Benefit × min(NYAGI − bracket floor, 50,000)/50,000. **MFJ**: TI 161,550–323,200: base 333 / benefit 807. 323,200–2,155,350: 1,140 / 3,071. 2,155,350–5M: 4,211 / 60,350. 5M–25M: 64,561 / 32,500. **Single**: 215,400–1,077,550: 567 / 2,047. 1,077,550–5M: 2,614 / 30,172. 5M–25M: 32,786 / 32,500. **HOH**: 269,300–1,616,450: 787 / 2,559. 1,616,450–5M: 3,346 / 45,260. 5M–25M: 48,606 / 32,500. NYAGI > $25M: flat 10.9% on all taxable income. | H26 `it201i-2026.htm`; T26 `it2105i_2026.pdf` pp.3–7 | "4. Recapture Base amount … 567 / 5. Incremental Benefit amount … 2,047 / 6. Enter the excess of line 1 over $215,400 / 7. Enter the lesser of line 6 or $50,000 / 8. Divide line 7 by $50,000 and round the result to the fourth decimal place"; "If your New York adjusted gross income (line 33) is more than $25,000,000 … Multiply line 1 by 10.9% (0.109)"; also "The tax table benefit recapture provisions are also amended to conform with these rate reductions." |
| NYS standard deduction | Single (dependent) $3,100. Single $8,000. MFJ $16,050. MFS $8,000. HOH $11,200. QSS $16,050. | H26 `it201i-2026.htm`; T26 `it2105i_2026.pdf` | "① Single and you marked item C Yes \| $3,100 \| ① Single and you marked item C No \| $8,000 \| ② Married filing joint return \| $16,050 \| ③ Married filing separate return \| $8,000 \| ④ Head of household (with qualifying person) \| $11,200 \| ⑤ Qualifying surviving spouse \| $16,050" |
| Dependent exemption | $1,000 per dependent (none for yourself or your spouse) | H26 `it201i-2026.htm` | "The value of each New York State dependent exemption is $1,000." |
| NYC rate schedule, Single / MFS | $0–12,000: 3.078%. 12,000–25,000: $369 + 3.762%. 25,000–50,000: $858 + 3.819%. Over 50,000: $1,813 + 3.876%. | H26 `it201i-2026.htm`; T26 `it2105i_2026.pdf` p.10 | "$ 0 $12,000 3.078% of line 7 / 12,000 25,000 $ 369 plus 3.762% of the excess over $12,000 / 25,000 50,000 858 plus 3.819% … 25,000 / 50,000 ................ 1,813 plus 3.876% … 50,000" |
| NYC rate schedule, MFJ / QSS | $0–21,600: 3.078%. 21,600–45,000: $665 + 3.762%. 45,000–90,000: $1,545 + 3.819%. Over 90,000: $3,264 + 3.876%. | same | "$ 0 $21,600 3.078% of line 7 / 21,600 45,000 $ 665 plus 3.762% of the excess over $21,600 / 45,000 90,000 1,545 plus 3.819% … / 90,000 ... 3,264 plus 3.876%" |
| NYC rate schedule, HOH | $0–14,400: 3.078%. 14,400–30,000: $443 + 3.762%. 30,000–60,000: $1,030 + 3.819%. Over 60,000: $2,176 + 3.876%. NYC table if NYC taxable income < $65,000. | same | "$ 0 $14,400 3.078% of line 7 / 14,400 30,000 $ 443 plus 3.762% of the excess over $14,400 / 30,000 60,000 1,030 plus 3.819% … / 60,000 ... 2,176 plus 3.876%" |
| NYC school tax credit, fixed amount | $63 (single, MFS, HOH); $125 (MFJ, QSS); income ≤ $250,000 | H26 `it201i-2026.htm` | "Single, filing status ①, or Married filing separate return, filing status ③, or Head of household, filing status ④ \| $250,000 or less \| $63 \| Married filing joint return, filing status ② Qualifying surviving spouse, filing status ⑤ \| $250,000 or less \| $125" |
| NYC school tax credit, rate reduction | MFJ/QSS: 0.171% of NYC taxable income up to $21,600, then $37 + 0.228% of the excess up to $500,000. Single/MFS: 0.171% to $12,000, then $21 + 0.228%. HOH: 0.171% to $14,400, then $25 + 0.228%. Income over $500,000 gets no credit. | H26 `it201i-2026.htm` | "$0 \| $21,600 \| 0.171% of taxable income \| 21,600 \| 500,000 \| $37 plus 0.228% of the excess over $21,600"; "If your income is over $500,000, you do not qualify for this credit." (IT-2105-I) |
| Yonkers resident surcharge | 16.75% of net NYS tax (after the worksheet credits) | H26 `it201i-2026.htm`; T26 `it2105i_2026.pdf` | "Yonkers resident tax rate (16.75%)"; "The current rate for Yonkers is 16.75% (.1675)." |
| Yonkers nonresident earnings tax | 0.5% of Yonkers wages and self-employment earnings after the exclusion. Exclusion for a full 12 months of Yonkers nonresidence: $3,000 if total ≤ $10,000; $2,000 if ≤ $20,000; $1,000 if ≤ $30,000; none above $30,000. It is prorated by months for part-year Yonkers nonresidence (e.g. 6 months: $1,500 / $1,000 / $500). | H26 `y203i-2026.htm`; T26 `y203_2026_fill_in.pdf` | "Figure the tax by multiplying the amount on line 5 by the rate of 0.5% (0.005)."; form: "If line 3b (total wages and net earnings)* is: over $0 over $10,000 over $20,000 but not over $10,000 but not over $20,000 but not over $30,000 Exclusion amount is: … 12 $3,000 $2,000 $1,000 … 6 1,500 1,000 500"; "exceeds $30,000 for the year, there is no exclusion amount." |
| NY EITC | 30% of the federal EIC, less the NYS household credit. Investment-income cap $12,200. | T26 `it215_2026_fill_in.pdf`; H26 `it215i-2026.htm` | "11 New York State earned income credit (NYS EIC) rate 30% (0.30)"; "If your investment income is more than $12,200, you cannot claim the New York State and New York City EIC." |
| NYC EITC | By NYAGI: < $5,000: 30%. $5,000–7,500: phases 30%→25% (rate = 0.30 − 0.00002 × (NYAGI − 4,999)). $7,500–15,000: 25%. $15,000–17,500: phase-down. $17,500–20,000: 20%. $20,000–22,500: phase-down. $22,500–40,000: 15%. $40,000–42,500: phase-down. ≥ $42,500: 10%. | H26 `it215i-2026.htm` | "\| $5,000 \| Skip lines 2 though 5 \| 0.30 \| $5,000 \| $7,500 \| $4,999 \| 0.30 \| \| $7,500 \| $15,000 \| Skip lines 2 through 5 \| 0.25 \| $15,000 \| $17,500 \| $14,999 \| 0.25 \| \| $17,500 \| $20,000 \| Skip lines 2 through 5 \| 0.20 \| $20,000 \| $22,500 \| $19,999 \| 0.20 \| \| $22,500 \| $40,000 \| Skip lines 2 through 5 \| 0.15 \| $40,000 \| $42,500 \| $39,999 \| 0.15 \| \| $42,500 \| \| Skip lines 2 through 5 \| 0.10" ("though" is in the source); "Multiply line 3 by 0.00002" |
| Empire State child credit | $1,000 per qualifying child under 4; $500 per child aged 4–16. Reduced by $16.50 per $1,000 (1.65%) of FAGI (rounded down to $1,000) over $110,000 MFJ, $75,000 single/HOH/QSS, $55,000 MFS. Full-year residents only; refundable. | H26 `it213i-2026.htm`; T26 `it213_2026_fill_in.pdf`; https://www.tax.ny.gov/guidance/new/2026/income.htm | "The credit is equal to: $1,000 per qualifying child under four years old, and $500 per qualifying child at least four years old but less than 17 years old. The credit amount will be reduced by $16.50 for every $1,000 your federal adjusted gross income exceeds the income threshold for your filing status below: married filing joint return - $110,000; single, head of household, or qualifying surviving spouse - $75,000; or married filing a separate return - $55,000." Also "The credit has increased from $330 to $500 for each qualifying child at least age 4 but less than 17 years old". (2025 was $330, per https://www.tax.ny.gov/legal/2025/pit-corp-changes.htm) |
| NY child and dependent care credit (new 2026 formula) | Expense cap by number of qualifying individuals: 1 = $3,000, 2 = $6,000, 3 = $7,500, 4 = $8,500, 5+ = $9,000 (also limited by each spouse's earned income). Credit rate = 55% if NYAGI ≤ $15,000; otherwise 55% − 0.0000025 × (NYAGI − 15,000), floor 4%. The credit falls by $20 per full $1,000 of NYAGI over $750,000. IT-201 filers only. | T26 `it216_2026_fill_in.pdf`; https://www.tax.ny.gov/guidance/new/2026/income.htm | "Qualifying individuals 1 2 3 4 5 or more / Amount to enter on line 3 $3,000 $6,000 $7,500 $8,500 $9,000"; "If line 7 is $15,000 or less, skip lines 8 and 9, and enter 0.55 on line 10. … 9 Multiply line 8 by 0.00025% (0.0000025) … 10 Subtract line 9 from 55% (0.55) (If the result is less than 4% (0.04), enter 0.04)"; "12 Subtract $750,000 from line 7 … 15 Multiply line 14 by 20"; "credit percentages ranging from 55% to 4% … The total credit begins to phase out for taxpayers with New York adjusted gross income over $750,000." |
| NYC child and dependent care credit | NYS credit × share of expenses for children under 4 × a limitation factor. The factor is 0.750 for FAGI ≤ $25,000, 0.735 for $25,000–25,200, then falls 0.030 per $200 step to 0.015 at $29,800–30,000, and is 0 above $30,000. | H26 `it216i-2026.htm` | "Enter on line 20 \| $ \| 25,000** \| 0.750 \| 25,000 \| 25,200 \| 0.735 \| 25,200 \| 25,400 \| 0.705 … 29,800 \| 30,000 \| 0.015 \| 30,000 \| No limit \| 0.000" |
| College tuition credit / deduction | Credit = 4% of allowable expenses (up to $10,000 per student), so at most $400 per student. Form line 4 "Credit limitation ($200)" is the minimum credit for smaller expenses. Alternative itemized deduction up to $10,000 per student, which is reduced to zero when NYAGI (IT-201 line 33) is over $1,000,000. Full-year residents only (credit). | H26 `it272i-2026.htm`; T26 `it272_2026_fill_in.pdf` | "The college tuition credit is limited to $400 per eligible student and available to full-year New York State residents only."; "The maximum deduction is $10,000 for each eligible student."; "If the amount on Form IT-201, line 33, is more than $1,000,000 … your college tuition itemized deduction is reduced to zero."; form: "7 Multiply line 6 by 4% (0.04). This is your college tuition credit"; "4 Credit limitation ($200)" |
| MCTMT (self-employed) | Zone 1: 0.60%. Zone 2: 0.34%. Each applies to the whole zone amount once that zone's net earnings exceed $150,000 (per individual). Was $50,000 for 2025 and prior. | https://www.tax.ny.gov/guidance/new/2026/income.htm; https://www.tax.ny.gov/pit/file/nyc_yonkers_residents.htm; H26 `it201i-2026.htm` | "Beginning in tax year 2026, the MCTMT rates on net earnings from self-employment … are: 0.60% (0.0060) of the net earnings attributable to the MCTD within Zone 1, if such earnings exceed $150,000 for the tax year, and 0.34% (0.0034) of the net earnings attributable to the MCTD within Zone 2, if such earnings exceed $150,000 for the tax year."; "$50,000 for tax years 2025 and prior. $150,000 for tax year 2026 and after." |
| NYC UBT rate | 4% | https://nyc.gov/site/finance/business/business-unincorporated-business-tax-ubt.page | "A 4% tax rate is charged for taxable income allocated to New York City." |
| NYC UBT exemption, threshold and business tax credit | $5,000 exemption. Filing threshold: total business gross income > $95,000. Business tax credit: full if tax ≤ $3,400; none if tax ≥ $5,400; partial between. **From the 2025 NYC-202 instructions; the 2026 version is unpublished, so 2026 values are unconfirmed.** | https://www.nyc.gov/assets/finance/downloads/pdf/25pdf/business_tax_forms/nyc-202-instr_2025.pdf | "An unincorporated business exemption of $5,000 is allowed against net income"; "has a total gross income from all business regardless of where carried on of more than $95,000"; "If the amount entered on line 17 is $3,400 or less, your credit is the entire amount of tax on line 17." "If the amount entered on line 17 is $5,400 or over, no credit is allowable" |
| NYC UBT credit on IT-219 | NYC taxable income ≤ $42,000: 100%. $42,001–141,999: 100%→23%. $142,000–999,999: 23%. $1,000,000–1,249,999: 23%→15%. ≥ $1,250,000: 15%. | H26 `it219i-2026.htm` | "$42,000 or less \| 100% \| $42,001 - $141,999 \| 100% - 23% \| $142,000 - $999,999 \| 23% \| $1,000,000 - $1,249,999 \| 23% - 15% \| $1,250,000 or more \| 15%" |
| Pension, annuity and IRA exclusion | Up to $20,000 per qualifying person aged 59½+ | H26 `it201i-2026.htm` | "you were 59½ or older before January 1, 2026, enter the qualifying pension, annuity, and IRA income … but not more than $20,000" |
| NY 529 subtraction | Up to $5,000 per account owner; $10,000 MFJ | H26 `it201i-2026.htm` | "cannot exceed $5,000 for an individual, head of household, married taxpayers filing separately, or qualifying surviving spouse, or $10,000 for married taxpayers filing a joint return" |
| Qualified tips subtraction (new) | Up to $25,000 (S-145), to the extent of the federal IRC § 224 deduction | H26 `it225i-2026.htm`; https://www.tax.ny.gov/guidance/new/2026/income.htm | "Beginning in tax year 2026, taxpayers may subtract up to $25,000 of qualified tips from New York adjusted gross income, to the extent the amount is allowed as a federal deduction under IRC § 224." |
| Real property tax credit limits | FAGI ≤ $18,000; property value ≤ $85,000; rent ≤ $450/month; max $75 (under 65) / $375 (65+) | H26 `it214i-2026.htm` | "Your federal adjusted gross income was $18,000 or less."; "was $85,000 or less"; "The average monthly rent … was $450 or less"; "the credit can be as much as $75 … the credit can be as much as $375" |
| Federal SALT cap (as stated by NY) | $40,400 ($20,200 MFS). Does not limit the NY itemized deduction. | H26 `it196i-2026.htm` | "the deduction for state and local taxes is generally limited to $40,400 ($20,200 if married filing separately)" |
| NJ 2026 resident rates (optional) | **Single / MFS**: 1.4% to $20k. 1.75% $20k–35k. 3.5% $35k–40k. 5.525% $40k–75k. 6.37% $75k–500k. 8.97% $500k–1M. 10.75% over $1M. **MFJ / HOH / QW**: 1.4% to $20k. 1.75% to $50k. 2.45% to $70k. 3.5% to $80k. 5.525% to $150k. 6.37% to $500k. 8.97% to $1M. 10.75% above. Filing threshold $10,000 / $20,000. | https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf (2026 NJ-1040 instructions, "2026 NJ-1040 Tax Rate Schedules", near the end of the booklet) | Table A: "$ 0 $ 20,000 [×] .014 = – $ 0 = $ 20,000 $ 35,000 [×] .0175 = – $ 70.00 = $ 35,000 $ 40,000 [×] .035 = – $ 682.50 = $ 40,000 $ 75,000 [×] .05525 = – $ 1,492.50 = $ 75,000 $ 500,000 [×] .0637 = – $ 2,126.25 = $ 500,000 $ 1,000,000 [×] .0897 = – $ 15,126.25 = $ 1,000,000 and over [×] .1075 = – $ 32,926.25"; Table B: "$ 50,000 $ 70,000 [×] .0245 = – $ 420.00 = $ 70,000 $ 80,000 [×] .035 = – $ 1,154.50 = $ 80,000 $ 150,000 [×] .05525 = – $ 2,775.00 = $ 150,000 $ 500,000 [×] .0637 = – $ 4,042.50 = $ 500,000 $ 1,000,000 [×] .0897 = – $ 17,042.50 = $ 1,000,000 and over [×] .1075 = – $ 34,842.50" ([×] stands for the PDF's private-use multiply glyph U+F035) |
| CT 2026 resident rates (optional; initial tax, Table B only) | **Single / MFS**: 2% to $10k. $200 + 4.5% to $50k. $2,000 + 5.5% to $100k. $4,750 + 6.0% to $200k. $10,750 + 6.5% to $250k. $14,000 + 6.9% to $500k. $31,250 + 6.99% above. **MFJ / QSS**: 2% to $20k. $400 + 4.5% to $100k. $4,000 + 5.5% to $200k. $9,500 + 6.0% to $400k. $21,500 + 6.5% to $500k. $28,000 + 6.9% to $1M. $62,500 + 6.99% above. **HOH**: 2% to $16k. $320 + 4.5% to $80k. $3,200 + 5.5% to $160k. $7,600 + 6.0% to $320k. $17,200 + 6.5% to $400k. $22,400 + 6.9% to $800k. $50,000 + 6.99% above. The CT personal exemption, the 2% phase-out add-back (Table C) and benefit recapture (Table D) were **not captured**. | https://portal.ct.gov/-/media/drs/forms/2026/income/2026-ct-1040-instructions_1226.pdf | "Less than or equal to: … $ 10,000 …2.00% More than $10,000, but less than or equal to … $ 50,000 …$200 plus 4.5% of the excess over $10,000 More than $50,000, but less than or equal to … $100,000 …$2,000 plus 5.5% of the excess over $50,000 More than $100,000, but less than or equal to … $200,000 …$4,750 plus 6.0% of the excess over $100,000 More than $200,000, but less than or equal to … $250,000 …$10,750 plus 6.5% of the excess over $200,000 More than $250,000, but less than or equal to … $500,000 …$14,000 plus 6.9% of the excess over $250,000 More than $500,000 …$31,250 plus 6.99% of the excess over" (… replaces dot leaders) |

---

### Unconfirmed or not researched

- Whether the 2026 IT-201 and IT-203 form line numbers match the line numbers in the 2026 HTML instructions. The forms themselves are not published.
- Tax treatment of the 2026 POWER energy rebate checks, for NY and federal. Federal treatment of the 2025 inflation refund checks.
- NYC UBT 2026 values (the $95,000 filing threshold, the $5,000 exemption, the $3,400/$5,400 business tax credit). Only the 2025 instructions exist; the 4% rate is on the current nyc.gov page.
- The 2027 NYS rates (second step of the phase-in).
- CT exemption, phase-out and recapture tables (only the CT initial-rate Table B was captured).
- Whether IT-203-A, IT-201-V and IT-203-F 2026 versions are published (404 at the guessed 2026 path).

### Surprises

1. The **2026 HTML instructions for IT-201, IT-203, IT-196 and IT-214 are live** (Dec 16–18, 2026), with full 2026 rate schedules, recapture amounts, standard deduction and credit tables. Only the fill-in PDFs (and the PDF booklets) are missing.
2. The **NY child and dependent care credit is entirely new for 2026**. It is a 55%→4% sliding rate on NYAGI, has its own expense caps ($3,000–$9,000), phases out above $750,000, and is **limited to IT-201 residents**. Nonresidents and part-year residents lose the NYS credit.
3. The **MCTMT self-employment threshold rose from $50,000 to $150,000** per zone per individual for 2026. Rates stayed at 0.60% and 0.34%.
4. There is a **new NY subtraction for qualified tips** (S-145, up to $25,000) and IRC § 962 CFC distributions (S-146), from the 2026 legislature (Ch. 59, L. 2026). STAR advance-payment reconciliation on the PIT return (IT-119) was eliminated effective May 28, 2026.
5. The **2026 POWER energy rebate checks** ($100/$150/$200, based on 2024 IT-201) are a new one-time payment. The 2025 inflation-refund tax.ny.gov page is now 404.
6. The noncustodial parent earned income credit is claimed on **IT-209**, not IT-215. The ESCC, college tuition credit and real property tax credit are all **full-year-resident only**. The ESCC 4–16 amount rose to $500 for 2026.
7. **NJ and CT 2026 resident and nonresident returns are already published** (NJ-1040/NJ-1040NR/NJ-COJ 2026; CT-1040 and CT-1040NR/PY Rev. 12/26), while the main NY returns are not.
8. IT-196-I says the federal SALT cap for 2026 is **$40,400** ($20,200 MFS) and that it does not apply to the NY itemized deduction.

## 4. Pennsylvania

The part-year persona who moved from Philadelphia files a PA-40 for the months before the move. The Department of Revenue's
forms page (https://www.pa.gov/agencies/revenue/forms-and-publications) was read on 2026-12-21, but no 2026 PA-40 PDF link was
found on it, so `taxsim/catalog.py` lists PA-40 with status `not located` and no PDF link. Philadelphia's own wage tax on a
resident's pay is withheld by the employer and is not part of this data set.
