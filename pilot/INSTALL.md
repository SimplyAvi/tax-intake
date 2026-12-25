# Tax intake pilot: install and first use

For one Mac at a 1040 firm. Client documents are read on this Mac by a local model; nothing about a client leaves it.

## What you need

- A Mac with Apple silicon and 48 GB of memory (the model `qwen3.8:27b` needs about 20 GB while it reads).
- **FileVault turned on** (System Settings, Privacy & Security, FileVault). The installer and the app both refuse to continue without it.
- A network connection **for the install only** (downloads uv, the Python packages and the model, about 17 GB).
- Homebrew, or uv and Ollama installed already.

## Install

1. Open Terminal in this folder and run `./install.sh`. It checks FileVault, installs uv and Ollama if missing (Ollama installed with Homebrew is started as a login service, so it comes back after a restart), pulls the model, installs the app into `~/Library/Application Support/TaxIntake/app`, and starts it at login.
2. Use `./install.sh --skip-model` when the model is already pulled, and `./install.sh --no-launchagent` to start the app yourself with `~/Library/Application Support/TaxIntake/start.sh`.
3. Installing again upgrades the app and never touches the data folder.

The data folder is `~/Library/Application Support/TaxIntake` (set `TAI_HOME` to move it). It holds `intake.db` (encrypted), `kdf.json` (a random salt, not secret), `config.json`, `reports/` and `inbox/`.

## First use

1. Double-click **Open Tax Intake.command** (or open `http://127.0.0.1:8765/`).
2. **Create the database.** Choose a database passphrase (12 characters or more) and the office administrator's user name and password. The administrator manages accounts and settings and cannot open client documents. The passphrase is typed again every time the app starts. It is held in memory only and is never saved: **if it is lost, the data cannot be opened.** Write it down and keep it in the firm's safe.
3. Scan the QR code with an authenticator app on the administrator's phone. Signing in needs the password and the six-digit code.
4. Add people under **People** (administrator only), each with one role: **preparer** (reads, corrects and hands off the documents of assigned clients), **reviewer** (the same, and the only role that approves or reopens a form), **auditor** (reads the audit log, no client documents) or **office administrator**. Each gets their own QR code. Then open **N clients, change** beside a preparer or reviewer and tick the clients they may open; a client a person is not assigned is invisible to them. A person who adds a document for a new client is assigned that client. Folders read from the watched folder wait for the administrator to assign them. The office always keeps one active administrator. There an administrator can also **Turn off** a person who has left (they are signed out at once) and issue a **New one-time-code key** to a person who lost their phone. The administrator chooses each account's password and clients, so the separation from client documents is checked through the log: the auditor reviews the account, role and assignment entries. The **Audit log** page (administrator and auditor) lists every sign-in, every time fields, page images or an entry sheet were opened, every export and every refused request, with typed values withheld.

## Every day

1. After a restart, open the page and type the database passphrase (**Unlock**), then sign in.
2. Add documents by dropping PDF, JPG, PNG or HEIC files on the **Clients** page, or by copying them into the watched folder (`inbox/`). A folder named for a client inside `inbox/` files its documents to that client. Files are deleted from `inbox/` after they are stored. A file that cannot be opened is moved to `inbox/_failed/` with a note. Find a client by last name, first name, client number or "Last, First"; narrow the list by preparer, form, status (to review, has flags, ready to hand off, no documents) or the first letter of the last name; the list shows 12 clients a page. **Hand off** in the left-hand menu lists the same clients with the same search.
3. Each file is read page by page: classified, read twice at two image sizes, and checked by code (identification numbers, W-2 box 4 against boxes 3 and 7 up to the 2026 wage base of $184,500, tipped occupation codes, box 6 against box 5, box 12 and 1099-R codes, state codes, forms you said to expect). Reading takes three model calls per page (classify and two reads); the Mac's own text reader then finds each value on the page in under a second, so allow a few minutes per page; files are read in the background while preparers review earlier ones.
4. **Review.** The page image is on the left (**Fit**, **Zoom** and **Open original** above it), the values on the right, the current value outlined with its label where it is printed (the boxes a check used are outlined too, and press **Source** on any value to zoom the page to it; found by the Mac's text reader, not by the model; a value the reader cannot find shows **Not found on the page** with an **Open original** link, and a printed amount that matches neither reading is flagged with **Use the printed text**). Keys: `Tab` or the arrow keys move between fields, `N` jumps to the next flagged field, `F` fixes the current field (type, `Enter` saves, `Esc` leaves it as it was), `Enter` confirms a flagged field or, when none remain, a reviewer approves the form. Fields are flagged when the two reads differ or a check fails; beside each flagged value are **Keep**, **Use other reading**, **Use the printed text** (when the printed text differs) and **Correct**, and **Approve** stays disabled until every flag is settled. Only a preparer corrects values: **Correct** (and `F`, **Use other reading** and **Use the printed text**) is on every value of a preparer's screen, and the reviewer's screen offers **Keep**, Approve and Reopen only. While a form is open for review a preparer's double-click on any value opens it for typing in place, on the same form and with its outline kept. A corrected value's row then says who changed it, when, and what the model read, for the reviewer to see before approving. On the client page, **Show the boxes** beside a check opens each document it names with those boxes outlined. Every confirmation, correction and approval is written to the audit log with the preparer and the time.
   If the page is a different form from the one named at the top (for example a 1099-R shown as a 1099-INT), open **Not a 1099-INT?** beside the name, pick the right form and press **Read it again as this form**. The page is read again against that form's boxes, which takes a few minutes; what was read, confirmed or corrected under the wrong form is dropped, and the change is written to the audit log. An approved form is reopened first.
5. A page the model could not classify is marked **needs manual entry**: the **Form type** list opens on arrival (filter it, each form has a plain description); pick one, then **Read it as that form** to have the model read it, or **Type the boxes by hand**.
6. **Hand off.** On the client page choose the tax software and open the entry sheet. Only approved fields with a value appear, in that software's screen order. **Hand off** in the left-hand menu lists every client for this. Press **Source** beside a value for a crop of its page, with **Open in review** and **Open original**. Press **Copy** beside a field and paste it into the software, or download the PDF or CSV. The sheet holds full identification numbers, so delete it after entry.

## Settings

The watched folder must be one meant only for this app: files placed in it are read and then deleted, so the app refuses the data folder, any folder that holds it, and asks you to confirm a folder that already holds files. If the saved port or folder cannot be used, Settings refuses it before restarting.

Open **People**, then **Settings** (an administrator, on this Mac itself; the page is not served to the office address). It sets the office computer's address, the watched folder, the model, the text reader and the port. Saving restarts the app: type the database passphrase again and sign in again.

- The office address is one private address such as 192.168.1.50. The page is then served to that one computer as well as this Mac; every other address is refused. Empty means this Mac only. The setup, unlock and settings pages work from this Mac only; preparers sign in and work from the office computer too, which is how Copy reaches the tax software.
- Terminal still works: `~/Library/Application Support/TaxIntake/app/.venv/bin/python -m taipilot settings --office-address 192.168.1.50` (also `--clear-office-address`, `--watch-dir`, `--model`, `--port`), (a `--confirm-existing-files` flag is needed when the folder already holds files), then `launchctl kickstart -k gui/$(id -u)/com.taxintake.pilot`.

Auto-lock: a preparer is signed out after 10 idle minutes, and the database key is dropped from memory after 60 idle minutes, which needs the passphrase again. **Lock** in the left-hand menu does both at once.

The screen order of each tax software is built in. If your screens differ, copy `app/taipilot/profiles.json` to `profiles.json` in the data folder, keep only the lists you want to change, and restart. That file is never replaced by a reinstall. If it has a typo the app keeps the built-in orders and shows the problem on the hand-off page.

## Weekly counts

**Weekly counts** in the left-hand menu shows the last seven days as tiles and bars: files, pages, documents by form type, fields read, flagged, corrected (by form and box) and approved, and minutes from first upload to last approval for each client (no names). It holds no names, identification numbers or amounts. **Save this week's report** writes it to `reports/`. The app sends nothing anywhere; send the file yourself if the pilot agreement asks for it.

## Network and privacy

- The app listens on 127.0.0.1 only (and, if you set one, the one office address on your own network). Do not forward any port to it.
- The page uses plain HTTP. On this Mac that stays inside the machine; the one office address crosses your office network unencrypted, so use it only on a wired network you control.
- The model server is Ollama on 127.0.0.1. The app refuses a model address that is not on this Mac.
- There is no telemetry and no update check.
- Backups: copy `intake.db` and `kdf.json` together. The database is encrypted, so the copy is useless without the passphrase. Keep the backup disk encrypted anyway.

## Stop and remove

`launchctl bootout gui/$(id -u)/com.taxintake.pilot` stops it. To remove it, delete `~/Library/LaunchAgents/com.taxintake.pilot.plist` and the `app` folder. Delete the rest of the data folder only when the firm no longer needs the client records.
