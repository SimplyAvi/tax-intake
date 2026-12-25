# tax-intake accuracy bench and intake app

This repository holds two things: `taibench/` (the accuracy bench, below) and `taipilot/` (the intake app that reads, checks, reviews and hands off client tax documents; see [The intake app](#the-intake-app)).

Yardstick and model pick for the tax intake app: a generator of synthetic filled client tax documents and a bench that scores local vision models field by field.

Everything here uses fake people only. SSNs are 987-65-4320 to 987-65-4329 (reserved by SSA for advertising use); employers, banks and payers are fictional, and every EIN starts with a prefix the IRS assigns (irs.gov, "How EINs are assigned and valid EIN prefixes").

The AWS side of the private edition (OpenTofu code for the VPN gateway, the GPU server and their guard rails, with a local test against LocalStack) is in [`deploy/aws/`](deploy/aws/README.md). The server's install script and settings are in [`deploy/server/`](deploy/server/README.md), the VPN gateway's in [`deploy/gateway/`](deploy/gateway/README.md), and the firm's daily tasks are on one page, [`deploy/daily-tasks.html`](deploy/daily-tasks.html).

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
| `it2` | `ny_it2`: Form IT-2, summary of up to two W-2s per page (tax.ny.gov blank, 2026; box 8b, tipped occupation codes, is left empty) |
| `it1099r` | `ny_it1099r`: Form IT-1099-R, summary of up to two federal 1099-Rs per page (tax.ny.gov blank, 2026) |
| `it201` | `ny_it201`: Form IT-201 lines 1 to 61 on pages 2 and 3, including NYC resident tax lines 47 to 58 (the 2025 blank; the 2026 form is not published yet) |

A household is one fake New York taxpayer whose W-2s, 1099s, IT-2, IT-1099-R and IT-201 agree, so the IT-201 totals can be checked against the documents that feed them. To add a state, write a pack that fills `forms.STATE_HOOKS` while it builds a household, calls `forms.register_form` for its forms and `render_pdf.register` for its blank PDFs. Build the New York set with `--count 0 --ny-households 60`; its ids start at 1000 so federal ids never change. Bench and report take `--pack federal|ny|all` and default to `federal`.

Each document is rendered three ways: `clean` (200 dpi scan), `phone` (tilt, uneven light, blur, JPEG) and `fax` (1,728 pixels wide, 1 bit, banding, speckle).

## Run

The commands that produced the reports in `docs/` (Ollama running, both models pulled):

```
python3 -m venv --copies .venv && .venv/bin/pip install -e '.[test]'
.venv/bin/python -m taibench.schemas                                  # write schemas/*.schema.json
.venv/bin/python -m taibench.generate --out data --count 1000 --seed 2026
.venv/bin/python -m taibench.generate --out data --count 0 --ny-households 60 --seed 2026

# one image quality per held-out document, rotating clean, phone, fax; the 27B reads every second document
M=.venv/bin/python
$M -m taibench.bench --data data --model qwen3-vl:8b-instruct --rotate --out runs/qwen3-vl-8b-instruct.jsonl
$M -m taibench.bench --data data --model qwen3-vl:8b-instruct --rotate --pack ny --out runs/ny-qwen3-vl-8b-instruct.jsonl
$M -m taibench.bench --data data --model qwen3.8:27b --rotate --every 2 --out runs/qwen3.8-27b.jsonl
$M -m taibench.bench --data data --model qwen3.8:27b --rotate --every 2 --pack ny --out runs/ny-qwen3.8-27b.jsonl

$M -m taibench.report --data data --rotate --sample qwen3.8:27b=2 --runs runs/qwen3-vl-8b-instruct.jsonl runs/qwen3.8-27b.jsonl --out docs/results.md --json docs/results.json
$M -m taibench.report --data data --rotate --sample qwen3.8:27b=2 --pack ny --runs runs/ny-qwen3-vl-8b-instruct.jsonl runs/ny-qwen3.8-27b.jsonl --out docs/results-ny.md --json docs/results-ny.json
$M -m pytest
```

Without `--rotate` the bench reads all three qualities of every held-out document. `report --rotate --sample` scores only the rows the declared sample covers, so rows left in a log by a stopped run are not counted. Blank forms are downloaded on first use and checked against the SHA-256 in `taibench/blanks.json`; a different file means the issuer published a new revision.

`data/`, `runs/` and `assets/` (blank IRS PDFs, downloaded on first use) stay out of git.

## Design notes

- **Schemas** (`schemas/`): one per form type, the contract the app reuses. Every box is a required key; a blank box is `null`. Each address is four keys (`*_street`, `*_city`, `*_state`, `*_zip`), as an entry screen asks for it. Amounts and identifiers are strings, because qwen3-vl:8b drops decimal points when asked for numbers.
- **Ollama call**: schema as `format`, temperature 0, `think: false`. Use `qwen3-vl:8b-instruct`; the default `qwen3-vl:8b` tag is a thinking model that never answers.
- **Core fields** are amounts, taxpayer identification numbers and codes. Names, addresses, other text and check boxes are scored and reported but are not in the core rate. A value invented in any blank box, text boxes included, counts toward the invented total that the gate requires to be zero; only check boxes are left out of that total.
- **Pass gate**: at least 99.5% of filled core fields right on the held-out set and no value invented in a blank box. Every fifth document of every layout is held out (200 of 1,000).
- **Licenses**: filling uses pypdf, rendering uses pdfium (pypdfium2) and Pillow; none is AGPL. Headless Chrome renders the HTML templates at build time and is never shipped.

## Results (details in `docs/results.md`, `docs/results-ny.md`)

Held-out documents, one image quality per document, amounts as text, temperature 0, thinking off. Gate: 99.5% of filled core fields right and no invented value.

| Model | Set | Images | Core fields right | Invented | Gate |
|---|---|---|---|---|---|
| qwen3-vl:8b-instruct | federal | 200 | 89.33% | 206 | fail |
| qwen3-vl:8b-instruct | New York | 71 | 98.44% | 11 | fail |
| qwen3.8:27b | federal (every second held-out document) | 100 | 98.12% | 2 | fail |
| qwen3.8:27b | New York (every second held-out document) | 36 | 98.67% | 0 | fail |

These results were measured before addresses were split into street, city, state and ZIP keys: the models were asked for each federal address on one line, so the `*_address` rows in `docs/results.md` and `docs/results-ny.md` are not comparable with the current schemas. Only the answers' address keys differ; the images are unchanged, and address scores need the next model run. They were also measured before box 3 of a W-2 with box 7 tips stopped counting those tips a second time: three held-out W-2s now print a lower box 3, and no other printed value changed. Box 12 code TP and box 14b on 2026 W-2s now appear only with box 7 tips, TP for exactly those tips, so ten held-out W-2s (eight federal, two New York) and one held-out IT-2 print different box 12 or box 14b entries; their other values are unchanged. Box 1c of a Rev. December 2026 1099-NEC now holds only codes on the IRS list of tipped occupations: two held-out 1099-NECs print 506 where they printed 511, which is not on that list, and no other printed value changed. Every generated EIN now starts with a prefix the IRS assigns: 34 held-out documents (22 federal, 12 New York) print different first two digits in an employer, payer or lender EIN, and no other printed value changed. The 12 held-out IT-2s and 7 held-out IT-1099-Rs were read from earlier copies of those blanks; they are now drawn on the 2026 forms New York publishes, whose IT-2 splits box 8 into 8a (allocated tips) and 8b (tipped occupation codes, left empty). Their printed values are unchanged, and their scores need the next model run.

The 27B misses are concentrated: payroll W-2 sheets read from the fax copy, and the two-letter box 12 code in the IT-2 comb box. Scoring treats a bare `.00`, and on state forms a zero, in an empty amount box as blank because those forms print the cents themselves.

## Persona simulation (`taxsim/`)

Twenty-five made-up New York households (`personas/*.toml`) across different industries, income types and tax situations: wage earners, gig workers and freelancers, landlords, investors, retirees, families with credits, students, homeowners, an HSA holder, someone laid off, commuters from New Jersey and Connecticut, a mid-year mover, a Yonkers resident and a dairy farm. Each file lists the people, their residency, intake answers no document shows, and the source documents they would bring, with a hand-written answer key of the forms they must file and selected line values.

```
.venv/bin/python -m taxsim.packet                 # render every document (clean, phone, fax) and an intake questionnaire into data/personas/
.venv/bin/python -m taxsim.simulate               # forms each household needs and the line each box lands on, checked against the answer keys
.venv/bin/python -m taxsim.simulate --only 05 --show
.venv/bin/python -m taxsim.simulate --reader ollama --model qwen3-vl:8b-instruct --quality clean   # read the rendered packets instead
.venv/bin/python -m taxsim.coverage               # rewrite docs/coverage.md
.venv/bin/python -m taxsim.schemas                # write the schemas of the new source types
```

The simulation stops at routing: it lists the forms, copies, sums, shares or caps each box onto its 2026 line, and lists the lines that need tax computed without computing them. Amounts on New York State forms are whole dollars, rounded half up as their instructions require; federal lines keep cents. New source types (1099-K, 1099-B, 1099-G, 1098-T, 1098-E, 1099-SA, 5498-SA, 1095-A, 1098-VLI and five client-made sheets) join the bench's catalog the same way the bench's own forms do. `docs/coverage.md` maps each situation to its forms and personas; `docs/forms-research.md` cites the irs.gov and tax.ny.gov source of every form, threshold and line number used, and `taxsim/catalog.py` keeps each form's link and whether its 2026 version is final, a draft or not yet posted.

## The intake app

`taipilot/` is a FastAPI page on localhost with an encrypted SQLite database (SQLCipher) and Ollama on 127.0.0.1. It reuses the bench's form schemas (`schemas/`) and prompt wording. Install and use are in `pilot/INSTALL.md`; `python tools/build_dist.py` copies the app, the schemas, a dependency lock, `install.sh` and `INSTALL.md` into `dist/pilot`, which is what goes to the firm's Mac. `dist/` is built, never committed, so the app source exists once; the lock is `pilot/uv.lock`.

Pipeline (`taipilot/pipeline.py`): intake by drop or watched folder (`imaging.py`, `worker.py`) splits PDF, JPG, PNG and HEIC into pages; each page is classified; each document is read twice at two image sizes (`scales`, default 2,000 and 1,400 pixels on the long side) and fields where the reads differ are flagged; the on-device text reader (Apple Vision on a Mac, `ocr.py` and `ocr.swift`, compiled once with `swiftc`; RapidOCR or Tesseract on Linux, `ocr_linux.py`; the `text_reader` setting picks one) reads every page and `anchor.py` places each value on its printed text, so the review screen outlines it and keeps its page, box and match (found, printed text differs, not found); `checks.py` runs the plain-code rules; `review.py` holds confirm, correct (a preparer's double-click on a value, **Correct** or `F`; a reviewer corrects nothing) and approve, each written to a hash-chained audit log, and a corrected value's row names who changed it, when and what the model read; a preparer who sees the wrong form type picks the right one on the review screen and the page is read again as that form (`pipeline.change_type`); `handoff.py` writes the entry sheet (PDF and CSV) in the screen order of a tax software (`profiles.json`); `report.py` writes the weekly counts.

Roles (`taipilot/roles.py`): each account has one role. **Office administrator**: accounts, roles, client assignment and settings, and no client content (no documents, fields, page images or entry sheets). **Preparer**: reads, corrects and hands off the documents of assigned clients. **Reviewer**: the same, and the only role that approves or reopens a document. **Auditor**: reads the audit log (typed values withheld) and nothing else. A client that is not assigned to the signed-in person answers exactly like a client that does not exist (uploading under the name of someone else's client is refused with a message that the name exists), and every refusal is audited, as is every read of a document's fields, a page image or an entry sheet and every export. The office always keeps one active administrator. `tests/pilot/test_roles.py` and `test_roles_browser.py` walk one journey per role.

Server mode (`taipilot settings --network-mode server`, `taipilot/disk.py`, `deploy/server/`): the same app on a Linux server that staff reach only over the firm's Headscale VPN, beside the Mac edition. The app listens on 127.0.0.1 on a staff port and an admin port, with Caddy in front (`deploy/server/files/Caddyfile`). It trusts `X-Forwarded-For` only from 127.0.0.1, takes the last address in it as the caller and refuses a caller outside 100.64.0.0/10 and fd7a:115c:a1e0::/48. Only the configured server names are served, the session cookie is Secure and pages send HSTS. Setup, unlock and settings answer on the admin port alone, and only when `tailscale whois` names the caller as one of the configured administrator logins. While the database is locked, staff pages show a notice naming those administrators. The disk check is `filevault` (the Mac, as built), `aws-ebs` (instance ID through IMDSv2, then `ec2:DescribeVolumes`: every attached volume Encrypted under the configured KMS key; needs `pip install '.[server]'` for boto3) or `luks` (the data folder sits on dm-crypt); setup and unlock refuse when it fails. `deploy/server/files/taxintake.service` runs it as its own user with `ProtectSystem=strict`, `PrivateTmp`, `NoNewPrivileges` and `Restart=always`, so a settings save, which ends the app cleanly, restarts it. `tests/pilot/test_disk_check_localstack.py` runs the AWS check against LocalStack 4.14.0 in Docker; nothing is deployed to AWS.

Development:

```
uv venv --python 3.12 && uv pip install -e '.[test,pilot,linux-reader]'   # or: python3.12 -m venv .venv && .venv/bin/pip install -e '.[test,pilot,linux-reader]'
.venv/bin/python -m pytest tests/pilot          # the app's tests (browser tests need Google Chrome)
.venv/bin/python tools/build_dist.py            # build dist/pilot from the current source (the folder is not committed; `--relock` re-resolves the lock inside the built folder, which needs the network; copy that `uv.lock` to `pilot/` to keep it)
.venv/bin/python tools/live_check.py --data data --doc-id 0005-w2_2026 --out /tmp/live   # one document through the real model
```

Tests use a scripted stand-in for Ollama (`tests/pilot/model_stub.py`); it proves the app's handling of answers, not the model's reading, which the bench and `tools/live_check.py` measure.

### Text readers

Apple Vision does not exist on Linux, so `ocr.read_lines(bin_dir, image, suffix, reader)` also runs RapidOCR (PP-OCR models through ONNX Runtime, `pip install rapidocr onnxruntime`, extra `linux-reader`) or Tesseract (`apt install tesseract-ocr`, TSV word boxes joined into lines). All return the same lines with boxes in thousandths of the page, origin top left. The setting `text_reader` is `auto` (Vision on a Mac, RapidOCR on Linux), `vision`, `rapidocr` or `tesseract`; the account-wide lock in `ocr.taking_turns` is Vision's only.

Measured with `tools/bench_ocr.py` over the 200 held-out documents of a 1,000-document bench (seed 2026; 236 pages in each quality), taking the bench's true values as the values read and asking `anchor.place` to find each on the page: share found (printed text differs / not found in brackets), and seconds a page on CPU. Vision ran natively on a MacBook Pro; RapidOCR 3.10 and Tesseract 5.5 ran in a linux/arm64 Docker container on the same Mac (Docker Desktop, shared with another running container, so their seconds are an upper bound).

| Reader | clean | phone | fax | seconds a page |
|---|---|---|---|---|
| Apple Vision (yardstick) | 96.1% (98 / 108) | 92.4% (169 / 228) | 85.7% (38 / 715) | 0.2 |
| RapidOCR, the Linux default | 98.4% (69 / 13) | 96.0% (196 / 13) | 94.3% (67 / 232) | 4.5 to 5.0 |
| Tesseract | 89.4% (122 / 436) | 80.1% (29 / 1,014) | 80.7% (47 / 964) | 0.7 |

RapidOCR finds more values than Tesseract in every quality (and more than Vision) and is the default; it is about seven times slower on CPU. Each page of a document is read once, after the model's two reads, so a four-page document adds about 20 s.
