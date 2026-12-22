# Results (ny pack)

## qwen3-vl:8b-instruct: FAIL

Held-out set: 71 images. Core fields right: 890/908 = 98.02% (gate 99.5%). Values invented in blank boxes: 184 of 1483 blank boxes. Unparseable answers: 0.

### By form type

| form | docs | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| 1099div | 5 | 28/28 (100.00%) | 53/57 (92.98%) | 0 of 83 | 24.4 |
| 1099int | 8 | 35/35 (100.00%) | 82/82 (100.00%) | 0 of 110 | 21.5 |
| 1099nec | 2 | 6/6 (100.00%) | 14/14 (100.00%) | 2 of 20 | 21.2 |
| 1099r | 11 | 80/80 (100.00%) | 132/154 (85.71%) | 0 of 121 | 23.2 |
| it1099r | 7 | 81/82 (98.78%) | 122/124 (98.39%) | 34 of 125 | 34.7 |
| it2 | 12 | 160/171 (93.57%) | 263/283 (92.93%) | 136 of 258 | 46.2 |
| it201 | 12 | 281/287 (97.91%) | 293/299 (97.99%) | 8 of 529 | 32.7 |
| w2 | 14 | 219/219 (100.00%) | 329/360 (91.39%) | 4 of 237 | 31.7 |

### By image quality

| quality | docs | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| clean | 24 | 312/318 (98.11%) | 485/519 (93.45%) | 106 of 448 | 33.0 |
| fax | 23 | 298/301 (99.00%) | 408/430 (94.88%) | 40 of 527 | 31.7 |
| phone | 24 | 280/289 (96.89%) | 395/424 (93.16%) | 38 of 508 | 29.8 |

### By form type and image quality

| form / quality | docs | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| 1099div / fax | 3 | 15/15 (100.00%) | 28/29 (96.55%) | 0 of 55 | 24.9 |
| 1099div / phone | 2 | 13/13 (100.00%) | 25/28 (89.29%) | 0 of 28 | 23.9 |
| 1099int / clean | 2 | 11/11 (100.00%) | 23/23 (100.00%) | 0 of 25 | 21.4 |
| 1099int / fax | 2 | 7/7 (100.00%) | 18/18 (100.00%) | 0 of 30 | 22.3 |
| 1099int / phone | 4 | 17/17 (100.00%) | 41/41 (100.00%) | 0 of 55 | 21.5 |
| 1099nec / clean | 1 | 3/3 (100.00%) | 7/7 (100.00%) | 1 of 10 | 20.3 |
| 1099nec / fax | 1 | 3/3 (100.00%) | 7/7 (100.00%) | 1 of 10 | 21.2 |
| 1099r / clean | 3 | 22/22 (100.00%) | 35/41 (85.37%) | 0 of 34 | 24.1 |
| 1099r / fax | 4 | 29/29 (100.00%) | 50/58 (86.21%) | 0 of 43 | 23.6 |
| 1099r / phone | 4 | 29/29 (100.00%) | 47/55 (85.45%) | 0 of 44 | 22.3 |
| it1099r / clean | 2 | 24/24 (100.00%) | 37/37 (100.00%) | 5 of 31 | 36.0 |
| it1099r / fax | 1 | 14/15 (93.33%) | 22/23 (95.65%) | 14 of 23 | 35.1 |
| it1099r / phone | 4 | 43/43 (100.00%) | 63/64 (98.44%) | 15 of 71 | 34.7 |
| it2 / clean | 7 | 98/104 (94.23%) | 163/175 (93.14%) | 98 of 173 | 45.7 |
| it2 / fax | 2 | 25/27 (92.59%) | 41/43 (95.35%) | 23 of 33 | 47.6 |
| it2 / phone | 3 | 37/40 (92.50%) | 59/65 (90.77%) | 15 of 52 | 43.7 |
| it201 / clean | 1 | 26/26 (100.00%) | 27/27 (100.00%) | 0 of 42 | 40.6 |
| it201 / fax | 6 | 143/143 (100.00%) | 149/149 (100.00%) | 0 of 265 | 34.0 |
| it201 / phone | 5 | 112/118 (94.92%) | 117/123 (95.12%) | 8 of 222 | 32.0 |
| w2 / clean | 8 | 128/128 (100.00%) | 193/209 (92.34%) | 2 of 133 | 31.3 |
| w2 / fax | 4 | 62/62 (100.00%) | 93/103 (90.29%) | 2 of 68 | 32.4 |
| w2 / phone | 2 | 29/29 (100.00%) | 43/48 (89.58%) | 0 of 36 | 32.7 |

### By box

| box | right | wrong | missed | invented | blank ok |
|---|---|---|---|---|---|
| employer_address | 1 | 13 | 0 | 0 | 0 |
| box11_nonqualified_plans | 2 | 0 | 0 | 13 | 13 |
| recipient_address | 13 | 13 | 0 | 0 | 0 |
| employee_address | 2 | 12 | 0 | 0 | 0 |
| payer_address | 25 | 12 | 0 | 0 | 0 |
| box12d_amount | 0 | 0 | 0 | 11 | 17 |
| box14c_amount | 0 | 0 | 0 | 11 | 3 |
| box14d_amount | 0 | 0 | 0 | 11 | 3 |
| box16b_other_state_wages | 0 | 0 | 0 | 11 | 3 |
| box17b_other_state_tax | 0 | 0 | 0 | 11 | 3 |
| box18b_local_wages | 0 | 0 | 0 | 11 | 3 |
| box19b_local_tax | 0 | 0 | 0 | 11 | 3 |
| box8_allocated_tips | 2 | 0 | 0 | 10 | 16 |
| box10_dependent_care | 6 | 0 | 0 | 9 | 13 |
| box13_retirement_plan | 9 | 9 | 0 | 0 | 10 |
| box12c_amount | 8 | 0 | 0 | 8 | 12 |
| box13_third_party_sick_pay | 0 | 0 | 0 | 7 | 21 |
| box12a_code | 18 | 6 | 0 | 0 | 4 |
| box14a_other | 8 | 5 | 0 | 0 | 1 |
| box3_capital_gain | 2 | 0 | 0 | 5 | 15 |
| box9b_total_employee_contributions | 0 | 0 | 0 | 5 | 17 |
| box10_irr_amount | 0 | 0 | 0 | 5 | 17 |
| box17b_local_tax | 0 | 0 | 0 | 5 | 6 |
| box19b_local_distribution | 0 | 0 | 0 | 5 | 6 |
| box12b_code | 16 | 4 | 0 | 0 | 8 |
| box12b_amount | 20 | 0 | 0 | 4 | 4 |
| box14b_amount | 9 | 0 | 0 | 4 | 1 |
| box17a_local_tax | 1 | 0 | 0 | 4 | 6 |
| box19a_local_distribution | 1 | 0 | 0 | 4 | 6 |
| box18a_local_wages | 11 | 0 | 0 | 3 | 0 |
| box19a_local_tax | 11 | 0 | 0 | 3 | 0 |
| line59_sales_or_use_tax | 9 | 0 | 3 | 0 | 0 |
| box12a_amount | 24 | 0 | 0 | 2 | 2 |
| box12c_code | 7 | 1 | 0 | 1 | 19 |
| box15b_other_state | 0 | 0 | 0 | 2 | 12 |
| line43_total_nys_credits | 0 | 0 | 0 | 2 | 10 |
| payer_phone | 0 | 0 | 0 | 2 | 0 |
| employee_first_name | 13 | 1 | 0 | 0 | 0 |
| box12d_code | 0 | 0 | 0 | 1 | 27 |
| box14b_tipped_occupation_codes | 1 | 0 | 0 | 1 | 12 |
| box2a_taxable_amount | 16 | 0 | 0 | 1 | 5 |
| box2b_total_distribution | 5 | 1 | 0 | 0 | 16 |
| box14a_amount | 13 | 0 | 0 | 1 | 0 |
| box20b_locality | 0 | 0 | 0 | 1 | 13 |
| box7_distribution_codes | 10 | 1 | 0 | 0 | 0 |
| line9_taxable_ira_distributions | 5 | 0 | 0 | 1 | 6 |
| line10_taxable_pensions_annuities | 1 | 0 | 1 | 0 | 10 |
| line12_rental_real_estate_included_in_11 | 0 | 0 | 0 | 1 | 11 |
| line18_federal_adjustments | 4 | 0 | 0 | 1 | 7 |
| line27_taxable_social_security_subtraction | 0 | 0 | 0 | 1 | 11 |
| line28_us_government_bond_interest | 1 | 1 | 0 | 0 | 10 |
| line29_pension_annuity_exclusion | 5 | 0 | 1 | 0 | 6 |
| line58_total_nyc_yonkers_mctmt | 10 | 0 | 0 | 1 | 1 |
| line60_voluntary_contributions | 0 | 0 | 0 | 1 | 11 |
| box8_foreign_country | 0 | 0 | 1 | 0 | 4 |
| box2_direct_sales | 0 | 0 | 0 | 1 | 1 |
| employee_ssn | 28 | 0 | 0 | 0 | 0 |
| employer_ein | 28 | 0 | 0 | 0 | 0 |
| employer_name | 28 | 0 | 0 | 0 | 0 |
| control_number | 9 | 0 | 0 | 0 | 5 |
| employee_last_name | 14 | 0 | 0 | 0 | 0 |
| box1_wages | 28 | 0 | 0 | 0 | 0 |
| box2_federal_withheld | 14 | 0 | 0 | 0 | 0 |
| box3_ss_wages | 14 | 0 | 0 | 0 | 0 |
| box4_ss_tax | 14 | 0 | 0 | 0 | 0 |
| box5_medicare_wages | 14 | 0 | 0 | 0 | 0 |
| box6_medicare_tax | 14 | 0 | 0 | 0 | 0 |
| box7_ss_tips | 0 | 0 | 0 | 0 | 14 |
| box13_statutory_employee | 0 | 0 | 0 | 0 | 28 |
| state1_code | 14 | 0 | 0 | 0 | 0 |
| state1_employer_id | 14 | 0 | 0 | 0 | 0 |
| box16_state1_wages | 14 | 0 | 0 | 0 | 0 |
| box17_state1_tax | 14 | 0 | 0 | 0 | 0 |
| box18_local1_wages | 11 | 0 | 0 | 0 | 3 |
| box19_local1_tax | 11 | 0 | 0 | 0 | 3 |
| box20_locality1 | 11 | 0 | 0 | 0 | 3 |
| state2_code | 0 | 0 | 0 | 0 | 14 |
| state2_employer_id | 0 | 0 | 0 | 0 | 14 |
| box16_state2_wages | 0 | 0 | 0 | 0 | 14 |
| box17_state2_tax | 0 | 0 | 0 | 0 | 14 |
| box18_local2_wages | 0 | 0 | 0 | 0 | 14 |
| box19_local2_tax | 0 | 0 | 0 | 0 | 14 |
| box20_locality2 | 0 | 0 | 0 | 0 | 14 |
| payer_name | 37 | 0 | 0 | 0 | 0 |
| payer_tin | 26 | 0 | 0 | 0 | 0 |
| recipient_name | 26 | 0 | 0 | 0 | 0 |
| recipient_tin | 26 | 0 | 0 | 0 | 0 |
| account_number | 28 | 0 | 0 | 0 | 9 |
| box1_interest_income | 8 | 0 | 0 | 0 | 0 |
| box2_early_withdrawal_penalty | 0 | 0 | 0 | 0 | 8 |
| box3_us_savings_bond_interest | 2 | 0 | 0 | 0 | 6 |
| box4_federal_withheld | 7 | 0 | 0 | 0 | 19 |
| box5_investment_expenses | 1 | 0 | 0 | 0 | 7 |
| box6_foreign_tax_paid | 0 | 0 | 0 | 0 | 8 |
| box7_foreign_country | 0 | 0 | 0 | 0 | 8 |
| box8_tax_exempt_interest | 3 | 0 | 0 | 0 | 5 |
| box9_private_activity_bond_interest | 1 | 0 | 0 | 0 | 7 |
| box10_market_discount | 0 | 0 | 0 | 0 | 8 |
| box11_bond_premium | 0 | 0 | 0 | 0 | 8 |
| box12_bond_premium_treasury | 0 | 0 | 0 | 0 | 8 |
| box13_bond_premium_tax_exempt | 0 | 0 | 0 | 0 | 8 |
| box14_cusip | 1 | 0 | 0 | 0 | 7 |
| box15_state | 3 | 0 | 0 | 0 | 5 |
| box16_state_id | 3 | 0 | 0 | 0 | 5 |
| box17_state_tax | 3 | 0 | 0 | 0 | 5 |
| box1_gross_distribution | 22 | 0 | 0 | 0 | 0 |
| box2b_taxable_amount_not_determined | 2 | 0 | 0 | 0 | 20 |
| box5_employee_contributions | 0 | 0 | 0 | 0 | 11 |
| box6_nua | 0 | 0 | 0 | 0 | 11 |
| box7a_distribution_codes | 11 | 0 | 0 | 0 | 0 |
| box7b_ira_sep_simple | 7 | 0 | 0 | 0 | 4 |
| box8_other | 0 | 0 | 0 | 0 | 11 |
| box9a_percentage_of_total | 0 | 0 | 0 | 0 | 22 |
| box14_state_tax | 20 | 0 | 0 | 0 | 2 |
| box15_state_id | 12 | 0 | 0 | 0 | 4 |
| box16_state_distribution | 20 | 0 | 0 | 0 | 2 |
| box17_local_tax | 1 | 0 | 0 | 0 | 10 |
| box18_locality | 1 | 0 | 0 | 0 | 10 |
| box19_local_distribution | 1 | 0 | 0 | 0 | 10 |
| employer_street | 14 | 0 | 0 | 0 | 0 |
| employer_city | 14 | 0 | 0 | 0 | 0 |
| employer_state | 14 | 0 | 0 | 0 | 0 |
| employer_zip | 14 | 0 | 0 | 0 | 0 |
| box14a_description | 13 | 0 | 0 | 0 | 1 |
| box14b_description | 9 | 0 | 0 | 0 | 5 |
| box14c_description | 0 | 0 | 0 | 0 | 14 |
| box14d_description | 0 | 0 | 0 | 0 | 14 |
| box16a_nys_wages | 14 | 0 | 0 | 0 | 0 |
| box17a_nys_tax | 14 | 0 | 0 | 0 | 0 |
| box20a_locality | 11 | 0 | 0 | 0 | 3 |
| taxpayer_name | 19 | 0 | 0 | 0 | 0 |
| taxpayer_ssn | 19 | 0 | 0 | 0 | 0 |
| recipient_ssn | 11 | 0 | 0 | 0 | 0 |
| payer_ein | 11 | 0 | 0 | 0 | 0 |
| box11_first_year_roth | 0 | 0 | 0 | 0 | 11 |
| box18a_locality | 1 | 0 | 0 | 0 | 10 |
| box18b_locality | 0 | 0 | 0 | 0 | 11 |
| line1_wages_salaries_tips | 12 | 0 | 0 | 0 | 0 |
| line2_taxable_interest | 8 | 0 | 0 | 0 | 4 |
| line3_ordinary_dividends | 5 | 0 | 0 | 0 | 7 |
| line4_taxable_refunds | 0 | 0 | 0 | 0 | 12 |
| line5_alimony_received | 0 | 0 | 0 | 0 | 12 |
| line6_business_income | 2 | 0 | 0 | 0 | 10 |
| line7_capital_gain | 3 | 0 | 0 | 0 | 9 |
| line8_other_gains | 0 | 0 | 0 | 0 | 12 |
| line11_rental_royalty_partnership_income | 0 | 0 | 0 | 0 | 12 |
| line13_farm_income | 0 | 0 | 0 | 0 | 12 |
| line14_unemployment_compensation | 0 | 0 | 0 | 0 | 12 |
| line15_taxable_social_security | 0 | 0 | 0 | 0 | 12 |
| line16_other_income | 0 | 0 | 0 | 0 | 12 |
| line17_total_federal_income | 12 | 0 | 0 | 0 | 0 |
| line19_federal_agi | 12 | 0 | 0 | 0 | 0 |
| line20_interest_on_other_state_bonds | 0 | 0 | 0 | 0 | 12 |
| line21_public_employee_414h | 0 | 0 | 0 | 0 | 12 |
| line22_ny_529_distributions | 0 | 0 | 0 | 0 | 12 |
| line23_other_additions | 0 | 0 | 0 | 0 | 12 |
| line24_total_additions | 12 | 0 | 0 | 0 | 0 |
| line25_taxable_refunds_subtraction | 0 | 0 | 0 | 0 | 12 |
| line26_government_pensions | 0 | 0 | 0 | 0 | 12 |
| line30_ny_529_deduction | 0 | 0 | 0 | 0 | 12 |
| line31_other_subtractions | 0 | 0 | 0 | 0 | 12 |
| line32_total_subtractions | 6 | 0 | 0 | 0 | 6 |
| line33_ny_agi | 12 | 0 | 0 | 0 | 0 |
| line34_standard_or_itemized_deduction | 12 | 0 | 0 | 0 | 0 |
| line35_income_after_deduction | 12 | 0 | 0 | 0 | 0 |
| line36_dependent_exemption | 4 | 0 | 0 | 0 | 8 |
| line37_taxable_income | 12 | 0 | 0 | 0 | 0 |
| line38_taxable_income_page3 | 12 | 0 | 0 | 0 | 0 |
| line39_nys_tax | 12 | 0 | 0 | 0 | 0 |
| line40_nys_household_credit | 0 | 0 | 0 | 0 | 12 |
| line41_resident_credit | 0 | 0 | 0 | 0 | 12 |
| line42_other_nys_credits | 0 | 0 | 0 | 0 | 12 |
| line44_nys_tax_after_credits | 12 | 0 | 0 | 0 | 0 |
| line45_net_other_nys_taxes | 0 | 0 | 0 | 0 | 12 |
| line46_total_nys_taxes | 12 | 0 | 0 | 0 | 0 |
| line47_nyc_taxable_income | 10 | 0 | 0 | 0 | 2 |
| line47a_nyc_resident_tax | 10 | 0 | 0 | 0 | 2 |
| line48_nyc_household_credit | 0 | 0 | 0 | 0 | 12 |
| line49_nyc_tax_after_household_credit | 10 | 0 | 0 | 0 | 2 |
| line50_part_year_nyc_resident_tax | 0 | 0 | 0 | 0 | 12 |
| line51_other_nyc_taxes | 0 | 0 | 0 | 0 | 12 |
| line52_nyc_subtotal | 10 | 0 | 0 | 0 | 2 |
| line53_nyc_nonrefundable_credits | 0 | 0 | 0 | 0 | 12 |
| line54_net_nyc_resident_tax | 10 | 0 | 0 | 0 | 2 |
| line54a_mctmt_base_zone1 | 0 | 0 | 0 | 0 | 12 |
| line54b_mctmt_base_zone2 | 0 | 0 | 0 | 0 | 12 |
| line54c_mctmt_zone1 | 0 | 0 | 0 | 0 | 12 |
| line54d_mctmt_zone2 | 0 | 0 | 0 | 0 | 12 |
| line54e_total_mctmt | 0 | 0 | 0 | 0 | 12 |
| line55_yonkers_resident_surcharge | 0 | 0 | 0 | 0 | 12 |
| line56_yonkers_nonresident_earnings_tax | 0 | 0 | 0 | 0 | 12 |
| line57_part_year_yonkers_tax | 0 | 0 | 0 | 0 | 12 |
| line61_total_ny_taxes | 12 | 0 | 0 | 0 | 0 |
| box1a_ordinary_dividends | 5 | 0 | 0 | 0 | 0 |
| box1b_qualified_dividends | 5 | 0 | 0 | 0 | 0 |
| box2a_capital_gain | 3 | 0 | 0 | 0 | 2 |
| box2b_unrecaptured_1250 | 0 | 0 | 0 | 0 | 5 |
| box2c_section_1202 | 0 | 0 | 0 | 0 | 5 |
| box2d_collectibles_gain | 0 | 0 | 0 | 0 | 5 |
| box2e_section_897_ordinary | 0 | 0 | 0 | 0 | 5 |
| box2f_section_897_capital_gain | 0 | 0 | 0 | 0 | 5 |
| box3_nondividend_distributions | 0 | 0 | 0 | 0 | 5 |
| box5_section_199a | 1 | 0 | 0 | 0 | 4 |
| box6_investment_expenses | 0 | 0 | 0 | 0 | 5 |
| box7_foreign_tax_paid | 1 | 0 | 0 | 0 | 4 |
| box9_cash_liquidation | 0 | 0 | 0 | 0 | 5 |
| box10_noncash_liquidation | 0 | 0 | 0 | 0 | 5 |
| box12_exempt_interest_dividends | 0 | 0 | 0 | 0 | 5 |
| box13_private_activity_bond_dividends | 0 | 0 | 0 | 0 | 5 |
| box14_state | 2 | 0 | 0 | 0 | 3 |
| box16_state_tax | 2 | 0 | 0 | 0 | 3 |
| box1_nonemployee_compensation | 2 | 0 | 0 | 0 | 0 |
| box1b_cash_tips | 0 | 0 | 0 | 0 | 2 |
| box1c_ttoc | 0 | 0 | 0 | 0 | 2 |
| box1d_overtime_compensation | 0 | 0 | 0 | 0 | 2 |
| box3_golden_parachute | 0 | 0 | 0 | 0 | 2 |
| box5_state_tax | 0 | 0 | 0 | 0 | 2 |
| box6_state_no | 0 | 0 | 0 | 0 | 2 |
| box7_state_income | 0 | 0 | 0 | 0 | 2 |
