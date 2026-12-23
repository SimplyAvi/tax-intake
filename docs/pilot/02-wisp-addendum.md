# WISP addendum: the intake Box and Software

> **DRAFT FOR ATTORNEY REVIEW. Not legal advice. Not for signature until a tax attorney has approved it.** Attach it to the Firm's own Written Information Security Plan (WISP). It adds the Box and the Software to that plan; it does not replace the Firm's plan.

**Purpose.** The Firm is a "financial institution" under the FTC Safeguards Rule (16 CFR Part 314) because it prepares tax returns, and it must keep a written information security program. IRS Publication 4557 (*Safeguarding Taxpayer Data*) and Publication 5708 (*Creating a Written Information Security Plan for Your Tax and Accounting Practice*) describe what the IRS expects in that plan. This addendum records, element by element, how the pilot Box and Software fit the Firm's program, what the Software does, and what stays the Firm's job. **Where the Software does not do something, this addendum says so.**

**Scope.** One Mac ("the Box") in the Firm's office, the Software on it (`taipilot`), a local model server on the same Mac, and the weekly counts report. Client documents and data stay on the Box. Provider never has access to them (pilot agreement, section 2).

## 1. Who is responsible

| Item | Entry |
|---|---|
| Qualified Individual, 16 CFR 314.4(a) | [Firm names one person: name, role, phone]. The Firm keeps this role. Provider does not take it. |
| Box administrator | [Firm names the same or another person]. The administrator account creates and turns off accounts, sets each account's role and assigns clients; it cannot open client documents with its own account. Because it also creates accounts, chooses their passwords and assigns clients, that limit rests on the audit log: the auditor reviews the account, role and assignment entries (`add_account`, `change_role`, `assign_client`, `sign_in`). |
| Provider contact for the pilot | [name, email, phone]. Provider hears about problems the Firm chooses to describe; it never needs client data to help. |
| Firm owner or senior officer, 314.4(i) | [name]. Receives the Qualified Individual's written annual report. |

## 2. What the Box holds

Inventory for 314.4(c)(2): the encrypted database (`intake.db`) with page images, the readings, the audit log and preparer accounts; a key-derivation salt file (`kdf.json`, not secret); `config.json` (settings, nothing secret); the `reports/` folder (weekly counts, no client data); the watched folder `inbox/` (a file is deleted once stored; **a file the app cannot open is moved, unencrypted, to `inbox/_failed/` with a note and stays there until the Firm deletes it, and sub-folders named for clients stay in place and name the client**); `app.log` in the data folder (written by the login service; it can hold the paths of watched-folder files, which include those client folder names); the source files of browser uploads, which stay wherever the preparer picked them from; and entry sheets the preparer downloads (PDF or CSV with full identification numbers, which the Firm deletes after use). The encrypted database is the only place the readings and page images are kept in encrypted form; the items above are outside it, and FileVault is the only protection they have. The Firm's tax software remains the record of each return.

## 3. Risk assessment (314.4(b))

Written risks for this pilot and how each is handled. The Firm adds its own office risks to its plan.

| Risk | Control | Who |
|---|---|---|
| Theft or loss of the Box | Whole-disk encryption (FileVault, required: the installer and the Software refuse to run without it) and an encrypted database; locked office | Software, Firm |
| Another person in the office opens client files | Password plus one-time code per preparer; idle sign-out; Lock button | Software, Firm |
| Provider knows the Mac's own login password because it prepares the Box | The Firm sets its own Mac account password and FileVault unlock user and removes Provider's account on install day (checklist step 11); Provider never keeps a copy | Firm |
| Data sent out by the Software | It makes one outbound connection only, to the model server on the same Mac; no telemetry, no update check; model address must be this Mac | Software |
| Network attack on the page | Listens on this Mac only, plus at most one named private office address; plain HTTP, so the Firm uses a wired network it controls and forwards no port | Software, Firm |
| Preparer enters a wrong value | Reading twice, fixed checks, every field reviewed beside its image, approval logged | Software, preparer |
| Leftover client data after the pilot | Erase procedure in the install-day checklist | Firm |

## 4. Safeguards, element by element

| Requirement | What the Software does | What the Firm does | Evidence in this repository |
|---|---|---|---|
| Access controls, 314.4(c)(1) | Each person has an account with one role (office administrator without client content, preparer, reviewer who alone approves, auditor); preparers and reviewers open only their assigned clients, and another client answers as if it did not exist; administrator and auditor pages for accounts and the log; the office always keeps one active administrator; setup, unlock and settings pages are served to the Box itself only | Creates accounts only for staff who need access; turns off an account when someone leaves | `tests/pilot/test_roles.py` (a journey per role), `tests/pilot/test_security.py` (account turn off, settings page, loopback and office address) |
| Encryption at rest, 314.4(c)(3) | SQLCipher database; key derived from the passphrase with scrypt; the passphrase and key are never written to disk; FileVault required | Keeps FileVault on; stores the passphrase in the firm's safe | `test_the_database_file_holds_no_readable_client_data...`, `test_nothing_on_disk_holds_the_passphrase_or_the_key` |
| Encryption in transit, 314.4(c)(3) | Nothing leaves the Box. On the Box the page is plain HTTP inside the machine. If an office address is set, that one connection crosses the office network unencrypted | Uses the office address only on a wired network it controls; otherwise works on the Box itself. The attorney and Qualified Individual decide whether this needs a written compensating control | `test_the_app_has_no_outbound_call_other_than_the_model_server` |
| Multi-factor authentication, 314.4(c)(5) | Password (12 characters or more, Argon2) plus a six-digit one-time code per sign-in; a code works once; five failures lock the account for 15 minutes | Gives each preparer a phone with an authenticator app. Enrolls a lost phone through the administrator | `test_sign_in_needs_the_password_and_a_fresh_one_time_code...`, `test_five_failed_sign_ins_lock_the_account...` |
| Monitoring and logging, 314.4(c)(8) | A hash-chained audit log records sign-ins and failures, uploads, confirmations, corrections, approvals, exports (downloads), locks, settings changes, role and client-assignment changes, every opening of a document's fields, of a page image and of an entry sheet, and every refused request, with person and time (typed values are withheld from the log page). The Audit log page says whether the chain is intact | Reviews the log; the Software does not alert anyone. **The log records who opened which client's fields, images and entry sheets, not what they saw** | `tests/pilot/test_review.py`, `test_security.py` |
| Session limits | Sign-out after 10 idle minutes; the database key is dropped from memory after 60 idle minutes; Lock does both at once | Locks at the end of every day | `test_a_session_ends_after_the_idle_limit`, `test_the_database_key_is_dropped_after_the_key_idle_limit` |
| Secure development, 314.4(c)(4) | Tests run in the project's suite, including real-browser tests and an independent code review of the app before the pilot | Not applicable | `tests/pilot/` |
| Secure disposal, 314.4(c)(6) | Files in the watched folder are deleted once stored, **except unreadable files, which are kept unencrypted in `inbox/_failed/`**. **The Software has no per-client delete and no automatic two-year disposal.** Disposal is by deleting the data folder or erasing the Box | Decides how long client records are kept on the Box; empties `inbox/_failed/` and the empty client sub-folders weekly; deletes downloaded sheets and the original upload files; at pilot end, erases the Box | Install-day checklist, "End of the pilot" |
| Change management, 314.4(c)(7) | The Software has no update check. It changes only when the Firm runs the installer from Provider's package; the data folder is never touched by a reinstall | Approves any reinstall in writing and keeps the date | `pilot/INSTALL.md` |
| Data inventory and devices, 314.4(c)(2) | See section 2 | Adds the Box to its device list | This addendum |

## 5. Testing and monitoring (314.4(d))

The Safeguards Rule asks for continuous monitoring, or annual penetration testing and vulnerability scans at least every six months. **The pilot is about ten weeks and the Software has no scanning of its own.** [Attorney and Qualified Individual: confirm what the Firm records for a pilot this short, for example a macOS and Ollama update check at install and mid-pilot, and the audit log review described below.] The Firm's Qualified Individual reviews the audit log chain status and failed sign-ins each week, when the Firm saves the weekly counts report, which also counts failed sign-ins.

## 6. People (314.4(e))

Before using the Box, each person with an account watches the training videos for their role (the ten lessons take about 13 minutes in total) and the Firm records the date. The training covers locking, the passphrase, one-time codes, deleting downloaded entry sheets, and the preparer's duty to review every field. The Firm keeps its own security awareness training for the wider plan.

## 7. Service providers (314.4(f))

Provider is a service provider to the Firm for this pilot because it supplies the Box and the Software. Provider is not given client data, so what the Firm must oversee is limited to the Software's design, listed in section 4. The Firm may re-read the evidence column, and may ask Provider for the source of the Software. The model is an open-weight model (Apache 2.0) run locally; no data is sent to its maker. The pilot agreement is the contract for 314.4(f)(2). [Attorney: whether more is needed.]

## 8. Incident response (314.4(h))

The Firm's written incident response plan covers the Box. In addition: **lost or stolen Box**: the Box is not reachable, so accounts cannot be turned off from it (and the Software refuses to turn off the account that is signed in). The Qualified Individual records the date, uses the Mac's own remote-lock or erase service if the Firm enabled one, and treats the database as accessed only if the passphrase may also have been exposed. FileVault and the encrypted database are two separate barriers; the `inbox/_failed/` files, `app.log` and original upload files sit behind FileVault alone. **If the Box is reachable**, the administrator turns off the preparer accounts, which signs them out at once. **Suspected misuse by a preparer**: the administrator turns the account off, which signs it out at once, and preserves the audit log. **Notification**: if a security event involves unencrypted customer information of 500 or more consumers, 314.4(j) requires notice to the FTC within 30 days of discovery. State breach laws and IRS reporting rules (for example reporting to IRS Stakeholder Liaison for a data theft) are the Firm's to apply. **Provider** is told of an incident only with a description that holds no client data.

## 9. Evaluation and adjustment (314.4(g)); small-firm exceptions

The Qualified Individual reviews this addendum at the end of the pilot and whenever the Software or office setup changes. Under 16 CFR 314.6 a firm that holds customer information about fewer than 5,000 consumers is excused from the written risk assessment criteria in 314.4(b)(1), the testing in (d)(2), the written incident response plan in (h) and the board report in (i). **This addendum assumes the Firm does not rely on that exception**, because it gives the pilot a clear record; the attorney may tell the Firm otherwise.

## 10. IRS Publication 4557 and 5708 cross-reference

| Publication topic | Where it is handled |
|---|---|
| Know what data you hold (4557, 5708) | Section 2 |
| Assess risks (5708) | Section 3 |
| Protect the computer: updates, encryption, backups, malware (4557) | Section 4; the Firm keeps macOS updated, FileVault on, backups encrypted |
| Strong authentication (4557) | Section 4, MFA row |
| Limit access, train staff (4557, 5708) | Sections 4 and 6 |
| Plan for an incident, report data theft to the IRS (4557, 5708) | Section 8 |
| Dispose of data safely (4557) | Section 4, secure disposal row |

## 11. Signatures

| Qualified Individual | Firm owner or officer |
|---|---|
| Name, date: | Name, date: |
