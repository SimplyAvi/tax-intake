# Results

Measured with each federal address asked as one line; the schemas now split addresses into street, city, state and ZIP, so the `*_address` rows below predate that change.

## qwen3-vl:8b-instruct: FAIL

Held-out set: 200 images. Core fields right: 1984/2221 = 89.33% (gate 99.5%). Values invented in blank boxes: 206 of 4067 blank boxes. Unparseable answers: 0.

### By form type

| form | images | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| 1098 | 18 | 81/81 (100.00%) | 202/210 (96.19%) | 2 of 110 | 18.4 |
| 1099div | 22 | 125/125 (100.00%) | 229/247 (92.71%) | 0 of 369 | 21.3 |
| 1099int | 22 | 95/95 (100.00%) | 216/224 (96.43%) | 0 of 304 | 18.9 |
| 1099nec | 28 | 103/104 (99.04%) | 211/258 (81.78%) | 0 of 220 | 16.6 |
| 1099r | 18 | 118/118 (100.00%) | 186/222 (83.78%) | 0 of 222 | 20.0 |
| ssa1099 | 12 | 41/41 (100.00%) | 77/77 (100.00%) | 0 of 19 | 16.3 |
| statement | 12 | 61/69 (88.41%) | 129/140 (92.14%) | 6 of 376 | 18.2 |
| w2 | 48 | 676/684 (98.83%) | 990/1098 (90.16%) | 12 of 951 | 28.7 |
| w2_sheet | 20 | 684/904 (75.66%) | 1132/1472 (76.90%) | 186 of 1496 | 79.5 |

### By image quality

| quality | images | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| clean | 67 | 701/736 (95.24%) | 1187/1310 (90.61%) | 83 of 1354 | 20.2 |
| fax | 66 | 626/727 (86.11%) | 1057/1287 (82.13%) | 14 of 1328 | 20.7 |
| phone | 67 | 657/758 (86.68%) | 1128/1351 (83.49%) | 109 of 1385 | 19.7 |

### By form type and image quality

| form / quality | images | core fields right | all filled right | invented in blank boxes | sec per page |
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
| 1099nec / clean | 9 | 31/32 (96.88%) | 66/81 (81.48%) | 0 of 74 | 16.5 |
| 1099nec / fax | 9 | 33/33 (100.00%) | 66/82 (80.49%) | 0 of 71 | 17.1 |
| 1099nec / phone | 10 | 39/39 (100.00%) | 79/95 (83.16%) | 0 of 75 | 16.4 |
| 1099r / clean | 6 | 44/44 (100.00%) | 69/81 (85.19%) | 0 of 67 | 20.0 |
| 1099r / fax | 6 | 36/36 (100.00%) | 58/70 (82.86%) | 0 of 79 | 20.7 |
| 1099r / phone | 6 | 38/38 (100.00%) | 59/71 (83.10%) | 0 of 76 | 19.9 |
| ssa1099 / clean | 4 | 12/12 (100.00%) | 24/24 (100.00%) | 0 of 8 | 16.2 |
| ssa1099 / fax | 4 | 16/16 (100.00%) | 28/28 (100.00%) | 0 of 4 | 17.2 |
| ssa1099 / phone | 4 | 13/13 (100.00%) | 25/25 (100.00%) | 0 of 7 | 15.9 |
| statement / clean | 4 | 25/25 (100.00%) | 47/47 (100.00%) | 1 of 125 | 18.3 |
| statement / fax | 4 | 19/22 (86.36%) | 41/47 (87.23%) | 2 of 125 | 18.4 |
| statement / phone | 4 | 17/22 (77.27%) | 41/46 (89.13%) | 3 of 126 | 17.4 |
| w2 / clean | 16 | 213/214 (99.53%) | 317/348 (91.09%) | 5 of 334 | 29.2 |
| w2 / fax | 16 | 231/236 (97.88%) | 334/374 (89.30%) | 3 of 308 | 29.3 |
| w2 / phone | 16 | 232/234 (99.15%) | 339/376 (90.16%) | 4 of 309 | 28.0 |
| w2_sheet / clean | 7 | 270/303 (89.11%) | 446/495 (90.10%) | 75 of 481 | 81.3 |
| w2_sheet / fax | 6 | 185/278 (66.55%) | 306/452 (67.70%) | 9 of 480 | 78.7 |
| w2_sheet / phone | 7 | 229/323 (70.90%) | 380/525 (72.38%) | 102 of 535 | 81.9 |

### By box

| box | right | wrong | missed | invented | blank ok |
|---|---|---|---|---|---|
| recipient_address | 32 | 58 | 0 | 0 | 0 |
| employee_address | 65 | 53 | 0 | 0 | 0 |
| payer_address | 40 | 50 | 0 | 0 | 0 |
| employer_address | 74 | 44 | 0 | 0 | 0 |
| box12a_code | 70 | 30 | 8 | 2 | 8 |
| box12a_amount | 78 | 7 | 23 | 1 | 9 |
| box13_retirement_plan | 35 | 26 | 0 | 1 | 56 |
| box17_state1_tax | 78 | 11 | 13 | 2 | 14 |
| box12b_code | 49 | 4 | 8 | 13 | 44 |
| state1_code | 79 | 9 | 14 | 2 | 14 |
| state1_employer_id | 79 | 10 | 13 | 2 | 14 |
| box16_state1_wages | 80 | 9 | 13 | 2 | 14 |
| employee_first_name | 95 | 23 | 0 | 0 | 0 |
| box12b_amount | 51 | 1 | 9 | 9 | 48 |
| box11_nonqualified_plans | 4 | 0 | 0 | 18 | 96 |
| box5_medicare_wages | 101 | 17 | 0 | 0 | 0 |
| box12c_code | 14 | 1 | 0 | 15 | 88 |
| control_number | 75 | 3 | 2 | 9 | 29 |
| box12d_code | 4 | 0 | 1 | 12 | 101 |
| box20_locality1 | 6 | 4 | 2 | 7 | 99 |
| employee_last_name | 106 | 12 | 0 | 0 | 0 |
| box18_local1_wages | 9 | 1 | 2 | 8 | 98 |
| box19_local1_tax | 9 | 1 | 2 | 8 | 98 |
| box2_federal_withheld | 108 | 10 | 0 | 0 | 0 |
| box10_dependent_care | 10 | 1 | 2 | 7 | 98 |
| box14a_other | 15 | 0 | 1 | 9 | 93 |
| employee_ssn | 109 | 9 | 0 | 0 | 0 |
| box1_wages | 109 | 9 | 0 | 0 | 0 |
| box3_ss_wages | 109 | 9 | 0 | 0 | 0 |
| box4_ss_tax | 109 | 9 | 0 | 0 | 0 |
| box6_medicare_tax | 109 | 9 | 0 | 0 | 0 |
| box12c_amount | 14 | 0 | 1 | 8 | 95 |
| box12d_amount | 4 | 0 | 1 | 8 | 105 |
| box16_state2_wages | 4 | 1 | 3 | 5 | 105 |
| box7_ss_tips | 3 | 0 | 0 | 8 | 107 |
| box8_allocated_tips | 2 | 0 | 0 | 8 | 108 |
| box14b_tipped_occupation_codes | 3 | 0 | 0 | 8 | 107 |
| box17_state2_tax | 5 | 0 | 3 | 5 | 105 |
| state2_code | 6 | 0 | 2 | 5 | 105 |
| state2_employer_id | 6 | 0 | 2 | 5 | 105 |
| borrower_address | 13 | 5 | 0 | 0 | 0 |
| box18_local2_wages | 0 | 0 | 0 | 4 | 114 |
| box19_local2_tax | 0 | 0 | 0 | 4 | 114 |
| box20_locality2 | 0 | 0 | 0 | 4 | 114 |
| box2_direct_sales | 2 | 0 | 0 | 4 | 22 |
| box13_statutory_employee | 0 | 0 | 0 | 3 | 115 |
| box13_third_party_sick_pay | 0 | 0 | 0 | 3 | 115 |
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
| employer_ein | 118 | 0 | 0 | 0 | 0 |
| employer_name | 118 | 0 | 0 | 0 | 0 |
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
| payer_phone | 28 | 0 | 0 | 0 | 0 |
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

## qwen3.8:27b: FAIL

Held-out set: 100 images. Core fields right: 1099/1120 = 98.12% (gate 99.5%). Values invented in blank boxes: 2 of 2057 blank boxes. Unparseable answers: 0.

### By form type

| form | images | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| 1098 | 9 | 40/40 (100.00%) | 84/102 (82.35%) | 0 of 57 | 44.0 |
| 1099div | 11 | 61/61 (100.00%) | 100/123 (81.30%) | 0 of 185 | 53.5 |
| 1099int | 11 | 44/44 (100.00%) | 90/110 (81.82%) | 0 of 154 | 52.7 |
| 1099nec | 14 | 49/49 (100.00%) | 98/125 (78.40%) | 0 of 114 | 46.5 |
| 1099r | 9 | 61/61 (100.00%) | 95/113 (84.07%) | 0 of 108 | 52.8 |
| ssa1099 | 6 | 22/22 (100.00%) | 40/40 (100.00%) | 0 of 8 | 45.6 |
| statement | 6 | 32/32 (100.00%) | 64/64 (100.00%) | 0 of 194 | 45.0 |
| w2 | 24 | 346/346 (100.00%) | 499/555 (89.91%) | 0 of 469 | 60.4 |
| w2_sheet | 10 | 444/465 (95.48%) | 712/758 (93.93%) | 2 of 768 | 140.1 |

### By image quality

| quality | images | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| clean | 34 | 397/397 (100.00%) | 649/703 (92.32%) | 0 of 731 | 54.3 |
| fax | 33 | 343/363 (94.49%) | 549/646 (84.98%) | 2 of 656 | 52.7 |
| phone | 33 | 359/360 (99.72%) | 584/641 (91.11%) | 0 of 670 | 52.1 |

### By form type and image quality

| form / quality | images | core fields right | all filled right | invented in blank boxes | sec per page |
|---|---|---|---|---|---|
| 1098 / clean | 3 | 12/12 (100.00%) | 27/33 (81.82%) | 0 of 20 | 42.5 |
| 1098 / fax | 3 | 14/14 (100.00%) | 29/35 (82.86%) | 0 of 17 | 45.1 |
| 1098 / phone | 3 | 14/14 (100.00%) | 28/34 (82.35%) | 0 of 20 | 44.0 |
| 1099div / clean | 4 | 22/22 (100.00%) | 34/42 (80.95%) | 0 of 70 | 56.3 |
| 1099div / fax | 3 | 13/13 (100.00%) | 23/29 (79.31%) | 0 of 55 | 50.3 |
| 1099div / phone | 4 | 26/26 (100.00%) | 43/52 (82.69%) | 0 of 60 | 53.5 |
| 1099int / clean | 3 | 10/10 (100.00%) | 21/27 (77.78%) | 0 of 45 | 50.0 |
| 1099int / fax | 4 | 15/15 (100.00%) | 30/38 (78.95%) | 0 of 58 | 55.1 |
| 1099int / phone | 4 | 19/19 (100.00%) | 39/45 (86.67%) | 0 of 51 | 55.5 |
| 1099nec / clean | 5 | 16/16 (100.00%) | 32/43 (74.42%) | 0 of 43 | 46.9 |
| 1099nec / fax | 5 | 20/20 (100.00%) | 40/48 (83.33%) | 0 of 37 | 46.9 |
| 1099nec / phone | 4 | 13/13 (100.00%) | 26/34 (76.47%) | 0 of 34 | 44.8 |
| 1099r / clean | 3 | 24/24 (100.00%) | 37/43 (86.05%) | 0 of 31 | 56.8 |
| 1099r / fax | 3 | 18/18 (100.00%) | 28/34 (82.35%) | 0 of 39 | 52.8 |
| 1099r / phone | 3 | 19/19 (100.00%) | 30/36 (83.33%) | 0 of 38 | 52.1 |
| ssa1099 / clean | 2 | 6/6 (100.00%) | 12/12 (100.00%) | 0 of 4 | 43.2 |
| ssa1099 / fax | 2 | 7/7 (100.00%) | 13/13 (100.00%) | 0 of 3 | 45.6 |
| ssa1099 / phone | 2 | 9/9 (100.00%) | 15/15 (100.00%) | 0 of 1 | 49.2 |
| statement / clean | 2 | 14/14 (100.00%) | 26/26 (100.00%) | 0 of 60 | 44.2 |
| statement / fax | 2 | 9/9 (100.00%) | 19/19 (100.00%) | 0 of 67 | 47.2 |
| statement / phone | 2 | 9/9 (100.00%) | 19/19 (100.00%) | 0 of 67 | 45.0 |
| w2 / clean | 8 | 110/110 (100.00%) | 160/177 (90.40%) | 0 of 163 | 65.8 |
| w2 / fax | 8 | 118/118 (100.00%) | 170/189 (89.95%) | 0 of 154 | 60.7 |
| w2 / phone | 8 | 118/118 (100.00%) | 169/189 (89.42%) | 0 of 152 | 59.2 |
| w2_sheet / clean | 4 | 183/183 (100.00%) | 300/300 (100.00%) | 0 of 295 | 140.3 |
| w2_sheet / fax | 3 | 129/149 (86.58%) | 197/241 (81.74%) | 2 of 226 | 152.5 |
| w2_sheet / phone | 3 | 132/133 (99.25%) | 215/217 (99.08%) | 0 of 247 | 132.4 |

### By box

| box | right | wrong | missed | invented | blank ok |
|---|---|---|---|---|---|
| payer_address | 2 | 43 | 0 | 0 | 0 |
| recipient_address | 2 | 43 | 0 | 0 | 0 |
| employer_address | 36 | 24 | 0 | 0 | 0 |
| employee_address | 36 | 24 | 0 | 0 | 0 |
| state1_employer_id | 44 | 2 | 7 | 0 | 7 |
| box17_state1_tax | 44 | 2 | 7 | 0 | 7 |
| lender_address | 0 | 9 | 0 | 0 | 0 |
| borrower_address | 0 | 9 | 0 | 0 | 0 |
| state1_code | 46 | 0 | 7 | 0 | 7 |
| box16_state1_wages | 46 | 0 | 7 | 0 | 7 |
| employee_first_name | 54 | 6 | 0 | 0 | 0 |
| box13_retirement_plan | 24 | 6 | 0 | 0 | 30 |
| box14a_other | 5 | 2 | 0 | 0 | 53 |
| box19_local1_tax | 6 | 2 | 0 | 0 | 52 |
| box20_locality1 | 6 | 2 | 0 | 0 | 52 |
| employee_last_name | 59 | 1 | 0 | 0 | 0 |
| box10_dependent_care | 7 | 0 | 1 | 0 | 52 |
| box12a_code | 54 | 0 | 1 | 0 | 5 |
| box12a_amount | 54 | 0 | 1 | 0 | 5 |
| box12b_code | 29 | 0 | 0 | 1 | 30 |
| box12b_amount | 29 | 0 | 0 | 1 | 30 |
| box8_foreign_country | 0 | 0 | 1 | 0 | 10 |
| box2_direct_sales | 0 | 1 | 0 | 0 | 13 |
| employee_ssn | 60 | 0 | 0 | 0 | 0 |
| employer_ein | 60 | 0 | 0 | 0 | 0 |
| employer_name | 60 | 0 | 0 | 0 | 0 |
| control_number | 41 | 0 | 0 | 0 | 19 |
| box1_wages | 60 | 0 | 0 | 0 | 0 |
| box2_federal_withheld | 60 | 0 | 0 | 0 | 0 |
| box3_ss_wages | 60 | 0 | 0 | 0 | 0 |
| box4_ss_tax | 60 | 0 | 0 | 0 | 0 |
| box5_medicare_wages | 60 | 0 | 0 | 0 | 0 |
| box6_medicare_tax | 60 | 0 | 0 | 0 | 0 |
| box7_ss_tips | 2 | 0 | 0 | 0 | 58 |
| box8_allocated_tips | 2 | 0 | 0 | 0 | 58 |
| box11_nonqualified_plans | 3 | 0 | 0 | 0 | 57 |
| box12c_code | 7 | 0 | 0 | 0 | 53 |
| box12c_amount | 7 | 0 | 0 | 0 | 53 |
| box12d_code | 2 | 0 | 0 | 0 | 58 |
| box12d_amount | 2 | 0 | 0 | 0 | 58 |
| box13_statutory_employee | 0 | 0 | 0 | 0 | 60 |
| box13_third_party_sick_pay | 0 | 0 | 0 | 0 | 60 |
| box14b_tipped_occupation_codes | 2 | 0 | 0 | 0 | 58 |
| box18_local1_wages | 8 | 0 | 0 | 0 | 52 |
| state2_code | 4 | 0 | 0 | 0 | 56 |
| state2_employer_id | 4 | 0 | 0 | 0 | 56 |
| box16_state2_wages | 4 | 0 | 0 | 0 | 56 |
| box17_state2_tax | 4 | 0 | 0 | 0 | 56 |
| box18_local2_wages | 0 | 0 | 0 | 0 | 60 |
| box19_local2_tax | 0 | 0 | 0 | 0 | 60 |
| box20_locality2 | 0 | 0 | 0 | 0 | 60 |
| payer_name | 45 | 0 | 0 | 0 | 0 |
| payer_tin | 45 | 0 | 0 | 0 | 0 |
| recipient_name | 51 | 0 | 0 | 0 | 0 |
| recipient_tin | 51 | 0 | 0 | 0 | 0 |
| account_number | 42 | 0 | 0 | 0 | 18 |
| box1_interest_income | 11 | 0 | 0 | 0 | 0 |
| box2_early_withdrawal_penalty | 1 | 0 | 0 | 0 | 10 |
| box3_us_savings_bond_interest | 2 | 0 | 0 | 0 | 9 |
| box4_federal_withheld | 6 | 0 | 0 | 0 | 39 |
| box5_investment_expenses | 0 | 0 | 0 | 0 | 11 |
| box6_foreign_tax_paid | 1 | 0 | 0 | 0 | 10 |
| box7_foreign_country | 1 | 0 | 0 | 0 | 10 |
| box8_tax_exempt_interest | 1 | 0 | 0 | 0 | 10 |
| box9_private_activity_bond_interest | 0 | 0 | 0 | 0 | 11 |
| box10_market_discount | 0 | 0 | 0 | 0 | 11 |
| box11_bond_premium | 1 | 0 | 0 | 0 | 10 |
| box12_bond_premium_treasury | 0 | 0 | 0 | 0 | 11 |
| box13_bond_premium_tax_exempt | 0 | 0 | 0 | 0 | 11 |
| box14_cusip | 0 | 0 | 0 | 0 | 11 |
| box15_state | 5 | 0 | 0 | 0 | 6 |
| box16_state_id | 5 | 0 | 0 | 0 | 6 |
| box17_state_tax | 5 | 0 | 0 | 0 | 6 |
| box1a_ordinary_dividends | 11 | 0 | 0 | 0 | 0 |
| box1b_qualified_dividends | 10 | 0 | 0 | 0 | 1 |
| box2a_capital_gain | 6 | 0 | 0 | 0 | 5 |
| box2b_unrecaptured_1250 | 4 | 0 | 0 | 0 | 7 |
| box2c_section_1202 | 0 | 0 | 0 | 0 | 11 |
| box2d_collectibles_gain | 0 | 0 | 0 | 0 | 11 |
| box2e_section_897_ordinary | 0 | 0 | 0 | 0 | 11 |
| box2f_section_897_capital_gain | 0 | 0 | 0 | 0 | 11 |
| box3_nondividend_distributions | 0 | 0 | 0 | 0 | 11 |
| box5_section_199a | 1 | 0 | 0 | 0 | 10 |
| box6_investment_expenses | 0 | 0 | 0 | 0 | 11 |
| box7_foreign_tax_paid | 1 | 0 | 0 | 0 | 10 |
| box9_cash_liquidation | 1 | 0 | 0 | 0 | 10 |
| box10_noncash_liquidation | 0 | 0 | 0 | 0 | 11 |
| box12_exempt_interest_dividends | 0 | 0 | 0 | 0 | 11 |
| box13_private_activity_bond_dividends | 0 | 0 | 0 | 0 | 11 |
| box14_state | 4 | 0 | 0 | 0 | 7 |
| box15_state_id | 10 | 0 | 0 | 0 | 10 |
| box16_state_tax | 4 | 0 | 0 | 0 | 7 |
| payer_phone | 14 | 0 | 0 | 0 | 0 |
| box1_nonemployee_compensation | 14 | 0 | 0 | 0 | 0 |
| box1b_cash_tips | 0 | 0 | 0 | 0 | 14 |
| box1c_ttoc | 0 | 0 | 0 | 0 | 14 |
| box1d_overtime_compensation | 2 | 0 | 0 | 0 | 12 |
| box3_golden_parachute | 0 | 0 | 0 | 0 | 14 |
| box5_state_tax | 2 | 0 | 0 | 0 | 12 |
| box6_state_no | 2 | 0 | 0 | 0 | 12 |
| box7_state_income | 2 | 0 | 0 | 0 | 12 |
| box1_gross_distribution | 9 | 0 | 0 | 0 | 0 |
| box2a_taxable_amount | 6 | 0 | 0 | 0 | 3 |
| box2b_taxable_amount_not_determined | 0 | 0 | 0 | 0 | 9 |
| box2b_total_distribution | 1 | 0 | 0 | 0 | 8 |
| box3_capital_gain | 1 | 0 | 0 | 0 | 8 |
| box5_employee_contributions | 2 | 0 | 0 | 0 | 7 |
| box6_nua | 0 | 0 | 0 | 0 | 9 |
| box7a_distribution_codes | 9 | 0 | 0 | 0 | 0 |
| box7b_ira_sep_simple | 4 | 0 | 0 | 0 | 5 |
| box8_other | 0 | 0 | 0 | 0 | 9 |
| box9a_percentage_of_total | 0 | 0 | 0 | 0 | 9 |
| box9b_total_employee_contributions | 0 | 0 | 0 | 0 | 9 |
| box10_irr_amount | 0 | 0 | 0 | 0 | 9 |
| box14_state_tax | 6 | 0 | 0 | 0 | 3 |
| box16_state_distribution | 6 | 0 | 0 | 0 | 3 |
| box17_local_tax | 0 | 0 | 0 | 0 | 9 |
| box18_locality | 0 | 0 | 0 | 0 | 9 |
| box19_local_distribution | 0 | 0 | 0 | 0 | 9 |
| lender_name | 9 | 0 | 0 | 0 | 0 |
| lender_tin | 9 | 0 | 0 | 0 | 0 |
| borrower_name | 9 | 0 | 0 | 0 | 0 |
| borrower_tin | 9 | 0 | 0 | 0 | 0 |
| box1_mortgage_interest | 9 | 0 | 0 | 0 | 0 |
| box2_outstanding_principal | 9 | 0 | 0 | 0 | 0 |
| box3_origination_date | 9 | 0 | 0 | 0 | 0 |
| box4_refund_of_overpaid_interest | 1 | 0 | 0 | 0 | 8 |
| box5_mortgage_insurance_premiums | 3 | 0 | 0 | 0 | 6 |
| box6_points_paid | 0 | 0 | 0 | 0 | 9 |
| box7_same_address | 6 | 0 | 0 | 0 | 3 |
| box8_property_address | 3 | 0 | 0 | 0 | 6 |
| box9_number_of_properties | 0 | 0 | 0 | 0 | 9 |
| box10_other | 0 | 0 | 0 | 0 | 9 |
| box11_acquisition_date | 0 | 0 | 0 | 0 | 9 |
| beneficiary_name | 6 | 0 | 0 | 0 | 0 |
| beneficiary_address | 6 | 0 | 0 | 0 | 0 |
| beneficiary_ssn | 6 | 0 | 0 | 0 | 0 |
| box3_benefits_paid | 6 | 0 | 0 | 0 | 0 |
| box4_benefits_repaid | 1 | 0 | 0 | 0 | 5 |
| box5_net_benefits | 6 | 0 | 0 | 0 | 0 |
| box6_voluntary_withholding | 3 | 0 | 0 | 0 | 3 |
| claim_number | 6 | 0 | 0 | 0 | 0 |
| broker_name | 6 | 0 | 0 | 0 | 0 |
| tax_year | 6 | 0 | 0 | 0 | 0 |
| form_1099_int.box1_interest_income | 6 | 0 | 0 | 0 | 0 |
| form_1099_int.box2_early_withdrawal_penalty | 1 | 0 | 0 | 0 | 5 |
| form_1099_int.box3_us_savings_bond_interest | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box4_federal_withheld | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box5_investment_expenses | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box6_foreign_tax_paid | 1 | 0 | 0 | 0 | 5 |
| form_1099_int.box7_foreign_country | 1 | 0 | 0 | 0 | 5 |
| form_1099_int.box8_tax_exempt_interest | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box9_private_activity_bond_interest | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box10_market_discount | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box11_bond_premium | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box12_bond_premium_treasury | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box13_bond_premium_tax_exempt | 0 | 0 | 0 | 0 | 6 |
| form_1099_int.box14_cusip | 1 | 0 | 0 | 0 | 5 |
| form_1099_int.box15_state | 1 | 0 | 0 | 0 | 5 |
| form_1099_int.box16_state_id | 1 | 0 | 0 | 0 | 5 |
| form_1099_int.box17_state_tax | 1 | 0 | 0 | 0 | 5 |
| form_1099_div.box1a_ordinary_dividends | 5 | 0 | 0 | 0 | 1 |
| form_1099_div.box1b_qualified_dividends | 2 | 0 | 0 | 0 | 4 |
| form_1099_div.box2a_capital_gain | 3 | 0 | 0 | 0 | 3 |
| form_1099_div.box2b_unrecaptured_1250 | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box2c_section_1202 | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box2d_collectibles_gain | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box2e_section_897_ordinary | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box2f_section_897_capital_gain | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box3_nondividend_distributions | 1 | 0 | 0 | 0 | 5 |
| form_1099_div.box4_federal_withheld | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box5_section_199a | 2 | 0 | 0 | 0 | 4 |
| form_1099_div.box6_investment_expenses | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box7_foreign_tax_paid | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box8_foreign_country | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box9_cash_liquidation | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box10_noncash_liquidation | 0 | 0 | 0 | 0 | 6 |
| form_1099_div.box12_exempt_interest_dividends | 1 | 0 | 0 | 0 | 5 |
| form_1099_div.box13_private_activity_bond_dividends | 1 | 0 | 0 | 0 | 5 |
| form_1099_div.box14_state | 2 | 0 | 0 | 0 | 4 |
| form_1099_div.box15_state_id | 2 | 0 | 0 | 0 | 4 |
| form_1099_div.box16_state_tax | 2 | 0 | 0 | 0 | 4 |
