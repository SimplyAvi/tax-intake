# Results

## qwen3-vl:8b-instruct: FAIL

Held-out set: 215 images. Core fields right: 2190/2427 = 90.23% (gate 99.5%). Values invented in blank boxes: 226 of 4397 blank boxes. Unparseable answers: 0.

### By form type

| form | docs | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| 1098 | 18 | 81/81 (100.00%) | 202/210 (96.19%) | 2 of 110 | 18.4 |
| 1099div | 22 | 125/125 (100.00%) | 229/247 (92.71%) | 0 of 369 | 21.3 |
| 1099int | 22 | 95/95 (100.00%) | 216/224 (96.43%) | 0 of 304 | 18.9 |
| 1099nec | 28 | 103/104 (99.04%) | 197/244 (80.74%) | 14 of 234 | 16.6 |
| 1099r | 18 | 118/118 (100.00%) | 186/222 (83.78%) | 0 of 222 | 20.0 |
| ssa1099 | 12 | 41/41 (100.00%) | 77/77 (100.00%) | 0 of 19 | 16.3 |
| statement | 12 | 61/69 (88.41%) | 129/140 (92.14%) | 6 of 376 | 18.2 |
| w2 | 63 | 882/890 (99.10%) | 1286/1425 (90.25%) | 18 of 1267 | 29.0 |
| w2_sheet | 20 | 684/904 (75.66%) | 1132/1472 (76.90%) | 186 of 1496 | 79.5 |

### By image quality

| quality | docs | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| clean | 72 | 776/811 (95.68%) | 1291/1424 (90.66%) | 92 of 1455 | 21.2 |
| fax | 71 | 694/795 (87.30%) | 1148/1389 (82.65%) | 19 of 1440 | 20.8 |
| phone | 72 | 720/821 (87.70%) | 1215/1448 (83.91%) | 115 of 1502 | 20.4 |

### By form type and image quality

| form / quality | docs | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| 1098 / clean | 6 | 25/25 (100.00%) | 64/68 (94.12%) | 2 of 39 | 18.5 |
| 1098 / fax | 6 | 30/30 (100.00%) | 68/71 (95.77%) | 0 of 36 | 18.4 |
| 1098 / phone | 6 | 26/26 (100.00%) | 70/71 (98.59%) | 0 of 35 | 17.9 |
| 1099div / clean | 8 | 51/51 (100.00%) | 87/97 (89.69%) | 0 of 127 | 21.5 |
| 1099div / fax | 7 | 43/43 (100.00%) | 80/83 (96.39%) | 0 of 113 | 22.5 |
| 1099div / phone | 7 | 31/31 (100.00%) | 62/67 (92.54%) | 0 of 129 | 20.7 |
| 1099int / clean | 7 | 30/30 (100.00%) | 67/69 (97.10%) | 0 of 99 | 19.0 |
| 1099int / fax | 8 | 33/33 (100.00%) | 76/80 (95.00%) | 0 of 112 | 19.6 |
| 1099int / phone | 7 | 32/32 (100.00%) | 73/75 (97.33%) | 0 of 93 | 18.5 |
| 1099nec / clean | 9 | 31/32 (96.88%) | 61/76 (80.26%) | 5 of 79 | 16.5 |
| 1099nec / fax | 9 | 33/33 (100.00%) | 62/78 (79.49%) | 4 of 75 | 17.1 |
| 1099nec / phone | 10 | 39/39 (100.00%) | 74/90 (82.22%) | 5 of 80 | 16.4 |
| 1099r / clean | 6 | 44/44 (100.00%) | 69/81 (85.19%) | 0 of 67 | 20.0 |
| 1099r / fax | 6 | 36/36 (100.00%) | 58/70 (82.86%) | 0 of 79 | 20.7 |
| 1099r / phone | 6 | 38/38 (100.00%) | 59/71 (83.10%) | 0 of 76 | 19.9 |
| ssa1099 / clean | 4 | 12/12 (100.00%) | 24/24 (100.00%) | 0 of 8 | 16.2 |
| ssa1099 / fax | 4 | 16/16 (100.00%) | 28/28 (100.00%) | 0 of 4 | 17.2 |
| ssa1099 / phone | 4 | 13/13 (100.00%) | 25/25 (100.00%) | 0 of 7 | 15.9 |
| statement / clean | 4 | 25/25 (100.00%) | 47/47 (100.00%) | 1 of 125 | 18.3 |
| statement / fax | 4 | 19/22 (86.36%) | 41/47 (87.23%) | 2 of 125 | 18.4 |
| statement / phone | 4 | 17/22 (77.27%) | 41/46 (89.13%) | 3 of 126 | 17.4 |
| w2 / clean | 21 | 288/289 (99.65%) | 426/467 (91.22%) | 9 of 430 | 29.4 |
| w2 / fax | 21 | 299/304 (98.36%) | 429/480 (89.38%) | 4 of 416 | 29.3 |
| w2 / phone | 21 | 295/297 (99.33%) | 431/478 (90.17%) | 5 of 421 | 28.0 |
| w2_sheet / clean | 7 | 270/303 (89.11%) | 446/495 (90.10%) | 75 of 481 | 81.3 |
| w2_sheet / fax | 6 | 185/278 (66.55%) | 306/452 (67.70%) | 9 of 480 | 78.7 |
| w2_sheet / phone | 7 | 229/323 (70.90%) | 380/525 (72.38%) | 102 of 535 | 81.9 |

### By box

| box | right | wrong | missed | invented | blank ok |
|---|---|---|---|---|---|
| employee_address | 65 | 68 | 0 | 0 | 0 |
| employer_address | 74 | 59 | 0 | 0 | 0 |
| recipient_address | 32 | 58 | 0 | 0 | 0 |
| payer_address | 40 | 50 | 0 | 0 | 0 |
| box12a_code | 85 | 30 | 8 | 2 | 8 |
| box12a_amount | 93 | 7 | 23 | 1 | 9 |
| box13_retirement_plan | 48 | 26 | 0 | 1 | 58 |
| box17_state1_tax | 89 | 11 | 13 | 2 | 18 |
| box12b_code | 60 | 4 | 8 | 13 | 48 |
| state1_code | 90 | 9 | 14 | 2 | 18 |
| state1_employer_id | 90 | 10 | 13 | 2 | 18 |
| employee_first_name | 109 | 24 | 0 | 0 | 0 |
| box11_nonqualified_plans | 4 | 0 | 0 | 24 | 105 |
| box16_state1_wages | 91 | 9 | 13 | 2 | 18 |
| box12b_amount | 62 | 1 | 9 | 9 | 52 |
| box5_medicare_wages | 116 | 17 | 0 | 0 | 0 |
| box12c_code | 17 | 1 | 0 | 15 | 100 |
| control_number | 84 | 3 | 2 | 9 | 35 |
| payer_phone | 14 | 0 | 0 | 14 | 0 |
| box12d_code | 4 | 0 | 1 | 12 | 116 |
| box20_locality1 | 8 | 4 | 2 | 7 | 112 |
| employee_last_name | 121 | 12 | 0 | 0 | 0 |
| box18_local1_wages | 11 | 1 | 2 | 8 | 111 |
| box19_local1_tax | 11 | 1 | 2 | 8 | 111 |
| box2_federal_withheld | 123 | 10 | 0 | 0 | 0 |
| box10_dependent_care | 12 | 1 | 2 | 7 | 111 |
| box14a_other | 15 | 0 | 1 | 9 | 108 |
| employee_ssn | 124 | 9 | 0 | 0 | 0 |
| box1_wages | 124 | 9 | 0 | 0 | 0 |
| box3_ss_wages | 124 | 9 | 0 | 0 | 0 |
| box4_ss_tax | 124 | 9 | 0 | 0 | 0 |
| box6_medicare_tax | 124 | 9 | 0 | 0 | 0 |
| box12c_amount | 17 | 0 | 1 | 8 | 107 |
| box12d_amount | 4 | 0 | 1 | 8 | 120 |
| box16_state2_wages | 4 | 1 | 3 | 5 | 120 |
| box7_ss_tips | 3 | 0 | 0 | 8 | 122 |
| box8_allocated_tips | 2 | 0 | 0 | 8 | 123 |
| box14b_tipped_occupation_codes | 3 | 0 | 0 | 8 | 122 |
| box17_state2_tax | 5 | 0 | 3 | 5 | 120 |
| state2_code | 6 | 0 | 2 | 5 | 120 |
| state2_employer_id | 6 | 0 | 2 | 5 | 120 |
| borrower_address | 13 | 5 | 0 | 0 | 0 |
| box18_local2_wages | 0 | 0 | 0 | 4 | 129 |
| box19_local2_tax | 0 | 0 | 0 | 4 | 129 |
| box20_locality2 | 0 | 0 | 0 | 4 | 129 |
| box2_direct_sales | 2 | 0 | 0 | 4 | 22 |
| box13_statutory_employee | 0 | 0 | 0 | 3 | 130 |
| box13_third_party_sick_pay | 0 | 0 | 0 | 3 | 130 |
| lender_address | 15 | 3 | 0 | 0 | 0 |
| box8_property_address | 4 | 0 | 0 | 2 | 12 |
| form_1099_int.box16_state_id | 4 | 1 | 1 | 0 | 6 |
| form_1099_div.box1b_qualified_dividends | 5 | 1 | 1 | 0 | 5 |
| form_1099_div.box2a_capital_gain | 3 | 1 | 0 | 1 | 7 |
| form_1099_div.box4_federal_withheld | 1 | 0 | 0 | 2 | 9 |
| form_1099_div.box5_section_199a | 1 | 0 | 2 | 0 | 9 |
| payer_tin | 89 | 1 | 0 | 0 | 0 |
| form_1099_int.box1_interest_income | 11 | 1 | 0 | 0 | 0 |
| form_1099_int.box14_cusip | 2 | 0 | 0 | 1 | 9 |
| form_1099_int.box15_state | 5 | 1 | 0 | 0 | 6 |
| form_1099_int.box17_state_tax | 5 | 1 | 0 | 0 | 6 |
| form_1099_div.box1a_ordinary_dividends | 10 | 0 | 1 | 0 | 1 |
| form_1099_div.box2b_unrecaptured_1250 | 0 | 0 | 0 | 1 | 11 |
| form_1099_div.box6_investment_expenses | 1 | 0 | 0 | 1 | 10 |
| employer_ein | 133 | 0 | 0 | 0 | 0 |
| employer_name | 133 | 0 | 0 | 0 | 0 |
| payer_name | 90 | 0 | 0 | 0 | 0 |
| recipient_name | 102 | 0 | 0 | 0 | 0 |
| recipient_tin | 102 | 0 | 0 | 0 | 0 |
| account_number | 79 | 0 | 0 | 0 | 41 |
| box1_interest_income | 22 | 0 | 0 | 0 | 0 |
| box2_early_withdrawal_penalty | 4 | 0 | 0 | 0 | 18 |
| box3_us_savings_bond_interest | 5 | 0 | 0 | 0 | 17 |
| box4_federal_withheld | 13 | 0 | 0 | 0 | 77 |
| box5_investment_expenses | 1 | 0 | 0 | 0 | 21 |
| box6_foreign_tax_paid | 2 | 0 | 0 | 0 | 20 |
| box7_foreign_country | 2 | 0 | 0 | 0 | 20 |
| box8_tax_exempt_interest | 4 | 0 | 0 | 0 | 18 |
| box9_private_activity_bond_interest | 1 | 0 | 0 | 0 | 21 |
| box10_market_discount | 0 | 0 | 0 | 0 | 22 |
| box11_bond_premium | 2 | 0 | 0 | 0 | 20 |
| box12_bond_premium_treasury | 0 | 0 | 0 | 0 | 22 |
| box13_bond_premium_tax_exempt | 0 | 0 | 0 | 0 | 22 |
| box14_cusip | 1 | 0 | 0 | 0 | 21 |
| box15_state | 10 | 0 | 0 | 0 | 12 |
| box16_state_id | 10 | 0 | 0 | 0 | 12 |
| box17_state_tax | 10 | 0 | 0 | 0 | 12 |
| box1a_ordinary_dividends | 22 | 0 | 0 | 0 | 0 |
| box1b_qualified_dividends | 20 | 0 | 0 | 0 | 2 |
| box2a_capital_gain | 12 | 0 | 0 | 0 | 10 |
| box2b_unrecaptured_1250 | 8 | 0 | 0 | 0 | 14 |
| box2c_section_1202 | 0 | 0 | 0 | 0 | 22 |
| box2d_collectibles_gain | 0 | 0 | 0 | 0 | 22 |
| box2e_section_897_ordinary | 0 | 0 | 0 | 0 | 22 |
| box2f_section_897_capital_gain | 0 | 0 | 0 | 0 | 22 |
| box3_nondividend_distributions | 2 | 0 | 0 | 0 | 20 |
| box5_section_199a | 5 | 0 | 0 | 0 | 17 |
| box6_investment_expenses | 0 | 0 | 0 | 0 | 22 |
| box7_foreign_tax_paid | 1 | 0 | 0 | 0 | 21 |
| box8_foreign_country | 1 | 0 | 0 | 0 | 21 |
| box9_cash_liquidation | 1 | 0 | 0 | 0 | 21 |
| box10_noncash_liquidation | 0 | 0 | 0 | 0 | 22 |
| box12_exempt_interest_dividends | 0 | 0 | 0 | 0 | 22 |
| box13_private_activity_bond_dividends | 0 | 0 | 0 | 0 | 22 |
| box14_state | 8 | 0 | 0 | 0 | 14 |
| box15_state_id | 16 | 0 | 0 | 0 | 24 |
| box16_state_tax | 8 | 0 | 0 | 0 | 14 |
| box1_nonemployee_compensation | 28 | 0 | 0 | 0 | 0 |
| box1b_cash_tips | 3 | 0 | 0 | 0 | 25 |
| box1c_ttoc | 3 | 0 | 0 | 0 | 25 |
| box1d_overtime_compensation | 6 | 0 | 0 | 0 | 22 |
| box3_golden_parachute | 0 | 0 | 0 | 0 | 28 |
| box5_state_tax | 5 | 0 | 0 | 0 | 23 |
| box6_state_no | 5 | 0 | 0 | 0 | 23 |
| box7_state_income | 5 | 0 | 0 | 0 | 23 |
| box1_gross_distribution | 18 | 0 | 0 | 0 | 0 |
| box2a_taxable_amount | 14 | 0 | 0 | 0 | 4 |
| box2b_taxable_amount_not_determined | 0 | 0 | 0 | 0 | 18 |
| box2b_total_distribution | 4 | 0 | 0 | 0 | 14 |
| box3_capital_gain | 1 | 0 | 0 | 0 | 17 |
| box5_employee_contributions | 3 | 0 | 0 | 0 | 15 |
| box6_nua | 0 | 0 | 0 | 0 | 18 |
| box7a_distribution_codes | 18 | 0 | 0 | 0 | 0 |
| box7b_ira_sep_simple | 8 | 0 | 0 | 0 | 10 |
| box8_other | 0 | 0 | 0 | 0 | 18 |
| box9a_percentage_of_total | 0 | 0 | 0 | 0 | 18 |
| box9b_total_employee_contributions | 0 | 0 | 0 | 0 | 18 |
| box10_irr_amount | 0 | 0 | 0 | 0 | 18 |
| box14_state_tax | 8 | 0 | 0 | 0 | 10 |
| box16_state_distribution | 8 | 0 | 0 | 0 | 10 |
| box17_local_tax | 1 | 0 | 0 | 0 | 17 |
| box18_locality | 1 | 0 | 0 | 0 | 17 |
| box19_local_distribution | 1 | 0 | 0 | 0 | 17 |
| lender_name | 18 | 0 | 0 | 0 | 0 |
| lender_tin | 18 | 0 | 0 | 0 | 0 |
| borrower_name | 18 | 0 | 0 | 0 | 0 |
| borrower_tin | 18 | 0 | 0 | 0 | 0 |
| box1_mortgage_interest | 18 | 0 | 0 | 0 | 0 |
| box2_outstanding_principal | 18 | 0 | 0 | 0 | 0 |
| box3_origination_date | 18 | 0 | 0 | 0 | 0 |
| box4_refund_of_overpaid_interest | 2 | 0 | 0 | 0 | 16 |
| box5_mortgage_insurance_premiums | 7 | 0 | 0 | 0 | 11 |
| box6_points_paid | 0 | 0 | 0 | 0 | 18 |
| box7_same_address | 14 | 0 | 0 | 0 | 4 |
| box9_number_of_properties | 2 | 0 | 0 | 0 | 16 |
| box10_other | 0 | 0 | 0 | 0 | 18 |
| box11_acquisition_date | 2 | 0 | 0 | 0 | 16 |
| beneficiary_name | 12 | 0 | 0 | 0 | 0 |
| beneficiary_address | 12 | 0 | 0 | 0 | 0 |
| beneficiary_ssn | 12 | 0 | 0 | 0 | 0 |
| box3_benefits_paid | 12 | 0 | 0 | 0 | 0 |
| box4_benefits_repaid | 1 | 0 | 0 | 0 | 11 |
| box5_net_benefits | 12 | 0 | 0 | 0 | 0 |
| box6_voluntary_withholding | 4 | 0 | 0 | 0 | 8 |
| claim_number | 12 | 0 | 0 | 0 | 0 |
| broker_name | 12 | 0 | 0 | 0 | 0 |
| tax_year | 12 | 0 | 0 | 0 | 0 |
| form_1099_int.box2_early_withdrawal_penalty | 2 | 0 | 0 | 0 | 10 |
| form_1099_int.box3_us_savings_bond_interest | 0 | 0 | 0 | 0 | 12 |
| form_1099_int.box4_federal_withheld | 0 | 0 | 0 | 0 | 12 |
| form_1099_int.box5_investment_expenses | 0 | 0 | 0 | 0 | 12 |
| form_1099_int.box6_foreign_tax_paid | 1 | 0 | 0 | 0 | 11 |
| form_1099_int.box7_foreign_country | 1 | 0 | 0 | 0 | 11 |
| form_1099_int.box8_tax_exempt_interest | 0 | 0 | 0 | 0 | 12 |
| form_1099_int.box9_private_activity_bond_interest | 0 | 0 | 0 | 0 | 12 |
| form_1099_int.box10_market_discount | 0 | 0 | 0 | 0 | 12 |
| form_1099_int.box11_bond_premium | 0 | 0 | 0 | 0 | 12 |
| form_1099_int.box12_bond_premium_treasury | 0 | 0 | 0 | 0 | 12 |
| form_1099_int.box13_bond_premium_tax_exempt | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box2c_section_1202 | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box2d_collectibles_gain | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box2e_section_897_ordinary | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box2f_section_897_capital_gain | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box3_nondividend_distributions | 1 | 0 | 0 | 0 | 11 |
| form_1099_div.box7_foreign_tax_paid | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box8_foreign_country | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box9_cash_liquidation | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box10_noncash_liquidation | 0 | 0 | 0 | 0 | 12 |
| form_1099_div.box12_exempt_interest_dividends | 2 | 0 | 0 | 0 | 10 |
| form_1099_div.box13_private_activity_bond_dividends | 2 | 0 | 0 | 0 | 10 |
| form_1099_div.box14_state | 4 | 0 | 0 | 0 | 8 |
| form_1099_div.box15_state_id | 4 | 0 | 0 | 0 | 8 |
| form_1099_div.box16_state_tax | 4 | 0 | 0 | 0 | 8 |
