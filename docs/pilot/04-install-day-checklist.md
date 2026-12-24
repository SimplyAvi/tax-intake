# Install-day checklist

> **DRAFT FOR ATTORNEY REVIEW** (steps that touch the agreement and the security addendum). Allow about two hours. Bring: the Box (a Mac mini with Apple silicon and 48 GB of memory), the install folder (`dist/pilot`), a printed pilot agreement and WISP addendum for signing, and the training video files. **Use made-up test documents only. We never look at a client's file.**

## Before the visit (a week ahead)
1. [ ] Agreement and WISP addendum signed by both sides; the Firm's Qualified Individual named.
2. [ ] The Firm confirms: a locked room for the Box, a power outlet, wired network if more than one computer will use it, the preparer champion's name, which tax software the Firm uses.
3. [ ] We load the install folder and the model onto the Box **at our office**, where the download is quick (about 17 GB). Nothing about the Firm is on it yet.
4. [ ] The Firm decides whether the preparers' computers will reach the app. If yes: one private address for the one computer (the office address setting).

## On site: the Box
5. [ ] Place the Box in the locked room and connect power.
6. [ ] System Settings, Privacy and Security: **turn FileVault on** and keep the recovery key with the Firm. (The installer and the app refuse to run without it.)
7. [ ] macOS is current. Automatic screen lock is on, and a password is required at wake.
8. [ ] Run `./install.sh --skip-model` in the install folder (skip the model if it is already on the Box). The installer must finish with "FileVault is on" and the app started.
9. [ ] Ollama answers on 127.0.0.1 only. `OLLAMA_HOST` is not set to another address.
10. [ ] Nothing is forwarded to the Box on the router.

## On site: the Firm creates its own secrets (we step out of the room or look away)
11. [ ] **The Firm takes over the Mac itself.** The Firm creates its own administrator account for the Mac and sets its own password, adds that account as a FileVault unlock user, signs out of our setup account, and deletes it. (We set up the Box at our office, so we know the password we used; it must not work afterwards.)
12. [ ] Open **Open Tax Intake.command**. On the setup page the Firm's Qualified Individual types the **database passphrase** (12 characters or more) twice, and the office administrator's user name and password (this account cannot open client documents).
13. [ ] The passphrase is written down by the Firm and put in the Firm's safe. **We do not see it and do not keep a copy.**
14. [ ] The administrator scans the QR code on their phone and signs in with the one-time code.
15. [ ] The administrator adds each person under **People** with a role (preparer, reviewer, auditor; own user name, password, own phone code), then assigns each preparer and reviewer their clients. At least one reviewer is needed: only a reviewer approves a form.

## On site: prove it works with made-up documents
16. [ ] Sign out, then sign in as a reviewer the administrator added (step 15). The administrator cannot open client documents. Drop three of our made-up test documents (a W-2, a 1099-INT, a phone photo of a W-2) under a new client named "Test Client" (a client made by uploading is assigned to the person who made it).
17. [ ] Wait for them to be read (a few minutes a page). Review one form together: move through the fields, find a flagged field, confirm it, correct a field, approve.
18. [ ] Open the entry sheet for the Firm's tax software and press Copy on one field and paste it into the software's screen.
19. [ ] Open Weekly counts and read the report aloud. Confirm it holds no names or amounts. Save the report.
20. [ ] Press Lock. Confirm the passphrase is needed again.
21. [ ] Restart the Box. Confirm the app comes back, asks for the passphrase and then asks for sign-in.
22. [ ] "Test Client" stays in the database, because the app has no per-client delete. Its made-up documents count in the first weekly report. The Firm notes in its own records that it is a test.

## Handover
23. [ ] Show the Firm the ten training videos, each to the people whose role it is for: lessons 1, 2 and 10 to the office administrator, 3 to 7 and 9 to preparers, and 3 to 9 to reviewers. Each person's viewing date goes on the Firm's training log.
24. [ ] Give the Firm: the agreement copy, the WISP addendum, this checklist with the boxes ticked and the date, our phone number and email.
25. [ ] Tell the Firm what to send: the weekly counts report only, by email, after reading it; never a screenshot, a client file or a document.
26. [ ] Tell the Firm what to do when something looks wrong: write down what happened without client names or numbers, and email or call us. **We will ask for no client data.**

## What we never do on site
- Open a client's document, ask for the passphrase, install remote-access or screen-sharing software, copy files off the Box, or photograph a screen that shows client data.

## End of the pilot (by April 30, 2027)
27. [ ] The Firm confirms in writing that anything it wants to keep is in its own tax software and encrypted backups.
28. [ ] Optional last report: save the final weekly counts and send it.
29. [ ] The Firm erases the Box: System Settings, General, Transfer or Reset, **Erase All Content and Settings** (Apple silicon). This removes the encrypted database, `kdf.json`, the reports and the Mac's user data.
30. [ ] The Firm signs the erase confirmation line below. We collect the Box only after this is signed.

Erase confirmed by: ____________________  Date: ____________  Serial number of the Box: ____________
