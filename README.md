# tax-intake accuracy bench

Yardstick and model pick for the tax intake app: a generator of synthetic filled client tax documents and a bench that scores local vision models field by field.

Everything here uses fake people only. SSNs are 987-65-4320 to 987-65-4329 (reserved by SSA for advertising use); employers, banks and payers are fictional.

## What it covers

| Form type | Layouts |
|---|---|
| `w2` | `w2_2026` (box 12 codes TA, TP, TT, box 14b; the irs-prior 2026 blank) and `w2_2025` |
| `w2_sheet` | `payroll_sheet`: a payroll company's page of two to four W-2s |
| `1099int`, `1099div`, `1099r`, `1098` | the blank IRS PDF, Copy B |
| `1099nec` | `nec_dec2026` (Rev. December 2026) and `nec_apr2025` (the prior revision) |
| `ssa1099` | `ssa1099_html` (SSA publishes no fillable PDF) |
| `statement` | `brokerage_statement`: four pages with 1099-DIV and 1099-INT sections |

### State packs

State rules live in `taibench/states/<xx>.py`, registered in `taibench/states/__init__.py`. New York (`ny.py`) is the first:

| Form type | What it is |
|---|---|
| `w2`, `1099r`, `1099nec` (federal layouts) | NY boxes filled for a NY household: state `NY`, NYC or Yonkers locality and tax, box 14 NYPFL and NYSDI |
| `it2` | `ny_it2`: Form IT-2, summary of up to two W-2s per page (tax.ny.gov blank, 2026) |
| `it1099r` | `ny_it1099r`: Form IT-1099-R, summary of up to two federal 1099-Rs per page (blank, 2025) |
| `it201` | `ny_it201`: Form IT-201 lines 1 to 61 on pages 2 and 3, including NYC resident tax lines 47 to 58 (the 2025 blank; the 2026 form is not published yet) |

A household is one fake New York taxpayer whose W-2s, 1099s, IT-2, IT-1099-R and IT-201 agree, so the IT-201 totals can be checked against the documents that feed them. To add a state, write a pack that fills `forms.STATE_HOOKS` while it builds a household, calls `forms.register_form` for its forms and `render_pdf.register` for its blank PDFs. Build the New York set with `--count 0 --ny-households 40`; its ids start at 1000 so federal ids never change. Bench and report take `--pack federal|ny|all` and default to `federal`.

Each document is rendered three ways: `clean` (200 dpi scan), `phone` (tilt, uneven light, blur, JPEG) and `fax` (1,728 pixels wide, 1 bit, banding, speckle).

## Run

```
python3 -m venv --copies .venv && .venv/bin/pip install -e '.[test]'
.venv/bin/python -m taibench.schemas                       # write schemas/*.schema.json
.venv/bin/python -m taibench.generate --out data --count 1000 --seed 2026
.venv/bin/python -m taibench.bench --data data --model qwen3.8:27b --split heldout --out runs/qwen3.8-27b.jsonl
.venv/bin/python -m taibench.report --data data --runs runs/*.jsonl --out docs/results.md --json docs/results.json
.venv/bin/python -m pytest
```

`data/`, `runs/` and `assets/` (blank IRS PDFs, downloaded on first use) stay out of git.

## Design notes

- **Schemas** (`schemas/`): one per form type, the contract the app reuses. Every box is a required key; a blank box is `null`. Amounts and identifiers are strings, because qwen3-vl:8b drops decimal points when asked for numbers.
- **Ollama call**: schema as `format`, temperature 0, `think: false`. Use `qwen3-vl:8b-instruct`; the default `qwen3-vl:8b` tag is a thinking model that never answers.
- **Core fields** are amounts, taxpayer identification numbers and codes. Names, addresses and check boxes are scored and reported but not gated.
- **Pass gate**: at least 99.5% of filled core fields right on the held-out set and no value invented in a blank box. Every fifth document of every layout is held out (200 of 1,000).
- **Licenses**: filling uses pypdf, rendering uses pdfium (pypdfium2) and Pillow; none is AGPL. Headless Chrome renders the HTML templates at build time and is never shipped.

## Results (details in `docs/results.md`, `docs/results-ny.md`)

Held-out documents, one image quality per document, amounts as text, temperature 0, thinking off. Gate: 99.5% of filled core fields right and no invented value.

| Model | Set | Images | Core fields right | Invented | Gate |
|---|---|---|---|---|---|
| qwen3-vl:8b-instruct | federal | 215 | 90.23% | 212 | fail |
| qwen3-vl:8b-instruct | New York | 71 | 98.44% | 11 | fail |
| qwen3.8:27b | federal (every second held-out document) | 122 | 98.52% | 2 | fail |
| qwen3.8:27b | New York (every second held-out document) | 36 | 98.67% | 0 | fail |

The 27B misses are concentrated: payroll W-2 sheets read from the fax copy, and the two-letter box 12 code in the IT-2 comb box. Scoring treats a bare `.00`, and on state forms a zero, in an empty amount box as blank because those forms print the cents themselves.
