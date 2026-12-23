# Questions for the tax attorney

> **DRAFT FOR ATTORNEY REVIEW.** Everything in this folder is a draft written by a non-lawyer. This list says what we need decided before anything is sent to a firm. We would like about one hour of an attorney's time, with the facts below and the other drafts in this folder read in advance.

## The facts in one paragraph

We lend a Mac to a small 1040 firm. A local AI model on that Mac reads the firm's clients' W-2s and 1099s; the preparer reviews every field and signs the return; the firm's own tax software calculates and files. Client data never leaves the Mac. We never access it. We visit to install, using made-up documents. Each week the firm may email us a counts report whose exact lines are listed under question 1 (pages, documents, fields read, flagged, corrected and approved, counts by form type and by box, manual-entry pages, failed files, sign-ins, exports, and minutes per client without a name). The pilot is free, February 1 to April 15, 2027, and the Mac is erased or returned at the end. The firms are in New York; we are in [state].

## The four questions we know we have

### 1. Does the counts report fit 26 CFR 301.7216-2(o)?

(o) lets a preparer use tax return information to produce a statistical compilation, and disclose it to another person only if it is anonymous as to taxpayer identity, does not disclose an aggregate figure containing data from **fewer than ten tax returns**, and directly supports the preparer's own business or bona fide research or public policy discussions concerning state or federal taxation.
- The report's contents are listed in `taipilot/report.py` and in the table below. Does it count as a "statistical compilation of data" under 301.7216-1(b)(3)(i)(B)?
- Our purpose is to evaluate and improve our own software. Is that "internal management or support of the tax return preparer's tax return preparation business"? If not, is the pilot "bona fide research"? Or does the firm need a taxpayer consent before it sends the report?
- A single firm in a single week may have fewer than ten returns behind a figure (for example one client's minutes, or the count of corrected 1099-R box 7 codes). Do we need to suppress or merge small counts, send the report less often, or send it only after at least ten returns are included? We can change the report if so.
- The firm, not we, is the preparer making the disclosure. Does the agreement need to say more about who is the "tax return preparer" for the report? Does our use, such as keeping and comparing reports across firms, stay inside (o)(2)'s limits on sale, exchange and other use?

The report's lines, exactly as the Software prints them (the test `tests/pilot/test_pilot_kit.py` fails when this list and the report differ):

<!-- report-lines:start -->
- week ending
- files received
- pages received
- documents by form
- pages sent to manual entry
- fields read
- fields flagged
- fields corrected
- fields corrected by form and box
- minutes per approved client
- fields approved
- documents approved
- files failed
- sign ins
- failed sign ins
- exports
<!-- report-lines:end -->

Every line is a whole number, a date, or a list of `name: number` pairs. "Documents by form" has the form's name and a count. "Fields corrected by form and box" looks like `W-2 box2_federal_withheld: 2`. "Minutes per approved client" looks like `client 1: 45`, a rank by duration, not a name or an id.

### 2. Do install visits make us a contractor under 26 CFR 301.7216-2(d)?

(d)(2) lets a preparer disclose tax return information to a person under contract for "programming, maintenance, repair, testing, or procurement of equipment or software used for tax return preparation" only as necessary, if each recipient first gets written notice of sections 6713 and 7216 and their penalties. Contractors in that position are themselves "tax return preparers".
- We design the install to avoid any access: made-up documents only, the firm types its own passphrase, no remote access, no copies. Does that avoid (d)(2) altogether, or are we a contractor because we install and could in theory see data, and do we need the written notice anyway?
- If we need the notice, what exact wording should the agreement carry, and who signs for our people?
- Does lending the Mac and software for a free pilot change the answer (we "procure" equipment)?
- What happens if an installer sees a screen with client data by accident? Is the "report it at once" clause in the agreement enough?

### 3. Do pilot clients need a Rev. Proc. 2013-14 consent?

Rev. Proc. 2013-14 sets the form and content of consents to use or disclose tax return information under 301.7216-3.
- Is a consent needed from the firm's clients, because the document is read by software on a computer in the firm's office? Our view is no, because the firm is not disclosing to anyone and the software is the firm's own tool in the firm's own office; we want you to confirm.
- Does the answer change when the model is open-source software that we supplied rather than the firm's own purchase?
- If a consent is needed, does the weekly counts report require it, or only any use beyond (o)?
- Should the firm's engagement letter or privacy notice say that it uses AI-assisted software on the firm's own computer? Is any notice required, or merely wise?

### 4. The liability cap

Section 6 of the agreement caps our liability at [$ amount] and excludes consequential loss. The firm remains responsible for each return.
- Is a cap enforceable for a free pilot, and what amount is reasonable? What can never be capped (for example fraud, gross negligence, or confidentiality breaches)?
- Do we need an indemnity from the firm, for example for a preparer who skips the review? Do we owe the firm one?
- Can the agreement bind the firm against claims by the firm's clients (they are not parties)? What exposure could we have to a client directly?
- Does an "as is, evaluation only" statement help, and is the statement that the preparer reviews every field strong enough that the tool does not make us a preparer?
- Which insurance should we hold before the pilot: general liability, technology errors and omissions, cyber?

## Other approvals and decisions we think we need

5. **Are we a "tax return preparer" or an "auxiliary service" provider under section 7701(a)(36) or the 7216 regulations**, even with no data access, and do preparer penalties (6694, 6695) reach us?
6. **No tax advice.** Is the statement in the agreement and the pitch enough? Do the screens' words (flags such as "does not fit") cross into advice? Does Circular 230 apply to us or only to the firm?
7. **FTC Safeguards Rule and the WISP addendum.** Is the addendum enough for the firm to say the pilot is covered by its program? Are we a "service provider" under 314.4(f) with no data access, and does the addendum's honest statement of gaps (no per-client delete, no automatic two-year disposal, unencrypted office-address HTTP) expose the firm or us?
8. **State law.** The firms are in New York. Does New York's SHIELD Act, General Business Law 899-bb, or New York tax-preparer rules add duties on us or the firm? Does New York restrict disclosure of return information beyond the federal rules?
9. **Marketing claims.** The pitch gives two lab results on made-up forms: all 363 fields right on 24 documents, and 98.12% of core fields right (1099 of 1120) with 2 invented values on 100 held-out documents, which is below our own 99.5% bar. Is stating both, with the caveat that no real client was used, safe under FTC Act section 5, or should the accuracy paragraph be dropped or reworded?
10. **Open-source licenses.** The model (qwen3.8, Apache 2.0) and the Python packages we ship: do we need notices in the package, and is lending the Box with them a distribution?
11. **Recording and training videos.** The videos use made-up people only. Do we need anything else before the firms view them, and should the firm sign a training log?
12. **Entity and signatures.** Which entity signs for us, and does it need a business license or a registration to lend equipment and software in the firm's state?
13. **Records retention.** The firm's tax software is the record of each return (section 6107(b) three-year copy). Does keeping a copy on the Box, then erasing it, raise any retention issue?
14. **Our own recordkeeping.** We keep the weekly reports. How long, and where, so that we meet the same anonymity limits?
15. **Pilot-to-product.** What must we revisit before charging money or running a second season?

## What we will send you
The 01 to 04 drafts in this folder, `pilot/INSTALL.md`, the Software's source (`taipilot/`) and the passing security tests listed in the addendum.
