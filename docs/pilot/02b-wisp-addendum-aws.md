# WISP addendum, cloud edition: the private AI server on AWS

> **DRAFT FOR ATTORNEY REVIEW. Not legal advice. Not for signature until a tax attorney has approved it.** Attach it to the Firm's own Written Information Security Plan (WISP). It adds the cloud server and the Software to that plan; it does not replace the Firm's plan. The Mac edition, [`02-wisp-addendum.md`](02-wisp-addendum.md), stays as it is for a Firm that keeps the Box in its office. **Nothing described here has been deployed to AWS.** Every statement about what the system does is a statement about the code and its tests in this repository; the tests ran against stand-ins (a local AWS imitation, a mocked provider, a test VPN), which section 5 lists. Every legal reading is marked **[Attorney: ...]**.

**Purpose.** The Firm is a "financial institution" under the FTC Safeguards Rule (16 CFR Part 314) because it prepares tax returns, and it must keep a written information security program. IRS Publication 4557 (*Safeguarding Taxpayer Data*) and Publication 5708 (*Creating a Written Information Security Plan for Your Tax and Accounting Practice*) describe what the IRS expects in that plan. This addendum records, element by element, how the cloud edition fits the Firm's program, what the Software and the infrastructure do, and what stays the Firm's job. **Where the system does not do something, this addendum says so.**

**Scope.** One GPU server (AWS `g6e.xlarge`) in a private subnet of the Firm's own AWS account, in one US region. It runs two programs for the Firm's staff: the intake app (`taipilot`, in server mode) and a private chat page (Open WebUI 0.14.3), both calling one local model server (Ollama) on the same machine. A small gateway server in the same account runs the Firm's VPN control server (Headscale) and its administration page (Headplane). Staff reach the servers only over the VPN. The code is in `deploy/aws` (the Firm's AWS side as OpenTofu code), `deploy/gateway` and `deploy/server`. Client documents and data stay on the GPU server's encrypted disk. The weekly counts report of the Mac pilot is out of scope here: the Firm does not send it.

**What is different from the Mac edition, in one place.** (1) The data sits on a machine in AWS's data center, not in the Firm's office. (2) The Provider, which runs the servers, can open an administrator shell on them through AWS Systems Manager Session Manager. The Mac addendum's statement that the Provider never has access to client data **does not carry over**; section 7 says what holds in its place. (3) The traffic crosses a network, so it is encrypted in transit. (4) Several people use it at once, each with their own account.

## 1. Who is responsible

| Item | Entry |
|---|---|
| Qualified Individual, 16 CFR 314.4(a) | [Firm names one person: name, role, phone]. The Firm keeps this role. The Provider does not take it. |
| Firm's AWS account owner | [Firm names the person who holds the AWS account's root sign-in with its multi-factor device]. The account is the Firm's, in the Firm's name; the Provider is given a limited role in it, never the root sign-in. [Attorney: whether the Firm's ownership of the account is the right line for 314.4(f) and 7216.] |
| Intake app administrator | [Firm names the same or another person]. Creates and turns off accounts, sets each account's role and assigns clients, and unlocks the database with the passphrase on the administrator port. It cannot open client documents with its own account. Because it also creates accounts and assigns clients, that limit rests on the audit log, which the auditor reviews (`add_account`, `change_role`, `assign_client`, `sign_in`). |
| VPN administrators | [Firm names them]. They are the people listed in `ADMIN_LOGINS` of the gateway's settings: they alone reach the administrator port (8443) and Headplane, where they delete a person's devices. |
| Chat page administrator | [Firm names one person]. The first person to sign in to the chat page; approves each new person (new people wait as `pending`) and removes people. |
| Provider's monitor role | [Provider names the person]. Does the routine work on `deploy/daily-tasks.html`: confirms the 7 AM start and 7 PM stop, receives GuardDuty and budget alerts, applies security updates weekly, restores the latest backup into a scratch volume monthly, reads warnings in the server logs weekly, renews Headplane's key every 90 days. |
| Provider's support role | [Provider names the person, who may be the same]. Acts when the Firm asks: starts the server outside hours, repairs a failed certificate, installs a change. Holds an AWS role with Session Manager and no way to read the Firm's key in the Firm's name beyond what that role allows. [Provider and attorney: the exact AWS permissions of the two roles are not yet written; this addendum cannot be signed until they are, because section 7's statement depends on them.] |
| Provider contact | [name, email, phone]. |
| Firm owner or senior officer, 314.4(i) | [name]. Receives the Qualified Individual's written annual report. |

## 2. What the system holds

Inventory for 314.4(c)(2). The Firm adds the servers, the VPN devices and the AWS account to its device list.

| Item | Where | Protection |
|---|---|---|
| Intake database `intake.db`: page images, readings, audit log, preparer accounts | GPU server, `/var/lib/taxintake` | SQLCipher, key from the administrator's passphrase (scrypt), never written to disk; the disk itself is encrypted under the Firm's KMS key and the app refuses setup or unlock when it cannot confirm that |
| Intake app's other files: `kdf.json`, `config.json`, the app log, any file the app could not open | same folder | Disk encryption only. **Outside the encrypted database.** The app log can hold file names. |
| Chat page data: accounts, the chat history each person keeps, uploaded settings | GPU server, `/var/lib/firm-chat` | **Not in the encrypted database.** Disk encryption under the Firm's KMS key is its only at-rest protection. Attachments are off, so client documents are not meant to enter it, but a person can still type client details into a chat. [Attorney and Qualified Individual: whether chat text that may hold client information needs a written rule for staff; section 6 proposes one.] |
| Chat page audit log | `/var/lib/firm-chat/audit.log` | Metadata only (who did what, not what was said) |
| Models | `/var/lib/ollama/models` | Open-weight models; no client data |
| Disks and snapshots | The GPU server's 250 GB disk and the nightly AWS Backup snapshots (kept 35 days in a locked vault) | Encrypted under the Firm's KMS key |
| The Firm's KMS key | AWS KMS, rotation on | Policy gives the account's administrators control and the log services what they need. Anyone in the Firm's account with KMS permission can use it: that is the Firm's to limit. |
| Logs | A private S3 bucket under the same key: VPC flow logs (all traffic, metadata), CloudTrail (every AWS API call, with log file validation), GuardDuty findings in the console | **The bucket has no expiry rule and no retention rule today**, so the logs stay until the Firm deletes them. [Attorney: how long the Firm must or may keep them.] |
| VPN state | Gateway server: device list, people's firm-account names, the policy | Gateway disk, encrypted by AWS's default disk encryption setting under the Firm's key |
| Secrets | `/etc/firm-ai/secrets` on the server (chat sign-in secret); `secrets/` on the gateway | Files readable by root and the one program that needs them |
| People's devices | Each person's own computer or phone with the VPN app | **Not controlled by this system.** A browser on a person's laptop can hold a page's content, a downloaded entry sheet or a screenshot. The Firm's own device rules apply. |

## 3. Risk assessment (314.4(b))

Written risks for this deployment. The Firm adds its own risks to its plan.

| Risk | Control | Who |
|---|---|---|
| The server is reached from the internet | No public address on the GPU server; its security group has no TCP rule, only the VPN's UDP tunnel port from the gateway's subnet; a host firewall (nftables, default drop) admits TCP 443 and 8443 from the VPN interface only; no SSH, administrators use Session Manager, which the server reaches outward | Infrastructure code |
| Someone outside the Firm joins the VPN | Sign-in only through the Firm's own Microsoft or Google account, limited to the Firm's domain and optionally one group; a verified email; devices must sign in again every 90 days; the Firm deletes a person's devices when they leave | Software, Firm |
| A signed-in person reaches the administrator pages | Two checks: the VPN policy opens 8443 to the admins group only, and the app asks the VPN client who the caller is and serves the pages only to a configured administrator | Software |
| A person borrows another's address or sends a forged forwarded address | The app trusts a forwarded address only from the web front end on the same machine, which overwrites any such header | Software |
| Theft of a disk or snapshot | Encryption under the Firm's KMS key; the database is encrypted again; the app refuses to run if a disk is unencrypted or under another key | Infrastructure code, Software |
| Someone with AWS access reads the data | Nitro System design and AWS's stated policy (section 6); the Provider's role limited and logged in CloudTrail; Session Manager sessions are recorded as AWS API calls | AWS, Provider, Firm |
| Wrong person opens a client's file | Per-person accounts with roles, password plus a one-time code, idle sign-out, assigned clients only | Software |
| Client data typed into the chat page | Attachments off; people sign in through the Firm's account and are approved; metadata audit log; the Firm's rule for staff (section 6). **The chat page keeps what people type, outside the encrypted database.** | Software, Firm |
| Data sent out by the apps | The apps make one outbound call, to the model on the same machine; chat page offline mode, outside connections, web search and code execution off. The server itself reaches out for security updates, the VPN and certificates. | Software, Provider |
| Loss of the server or the disk | Nightly backup kept 35 days in a locked vault; monthly restore test | Provider |
| Surprise cost or runaway use | Budget alert at $600 a month, emailed to the address the Firm sets; the server stops at 7 PM and starts at 7 AM on workdays | Infrastructure code |
| Provider error while changing the system | Changes through the code and the installer, run outside working hours; the Firm approves a change in writing and keeps the date | Provider, Firm |
| Preparer enters a wrong value | Reading twice, fixed checks, every field reviewed beside its image, approval logged | Software, preparer |

## 4. Safeguards, element by element

Evidence names a test that exists in this repository. A test that ran against a stand-in is marked as such; section 5 says what each stand-in is.

| Requirement | What the system does | What the Firm does | Evidence in this repository |
|---|---|---|---|
| Access controls, 314.4(c)(1): the apps | Per-person accounts with one role each (office administrator without client content, preparer, reviewer who alone approves, auditor); preparers and reviewers open only assigned clients; the chat page admits only approved people from the Firm's domain | Creates accounts for staff who need them; turns off an account when someone leaves; approves chat people | `tests/pilot/test_roles.py::test_a_preparer_works_on_assigned_clients_and_cannot_tell_other_clients_from_missing_ones`, `test_the_office_administrator_manages_people_and_assignments_and_can_open_no_client_content`; the chat sign-in and approval walk in `deploy/server/tests/browser_test.py` (stand-in sign-in provider) |
| Access controls, 314.4(c)(1): the network | VPN with the Firm's sign-in; policy gives staff 443 and administrators also 8443; administrator pages answer only on the administrator port to a configured administrator; the app trusts forwarded addresses only from the local front end | Adds and removes VPN administrators in the gateway settings; deletes a leaver's devices the same day | `tests/pilot/test_server_mode.py::test_a_caller_is_served_only_when_the_proxy_saw_a_vpn_address`, `test_x_forwarded_for_is_trusted_only_from_the_proxy_on_127_0_0_1`, `test_a_staff_peer_cannot_borrow_an_administrators_address_with_a_header`, `test_the_admin_pages_answer_only_on_the_admin_port_to_a_configured_administrator`; `deploy/gateway/tests/run.sh` (a person from another domain and a person outside the group are refused; `BREAK=staff-8443` and `BREAK=any-group` must fail) |
| Host firewall and no public address, 314.4(c)(1) | nftables default drop, TCP 443 and 8443 from the VPN interface only; no public address; a security group with no TCP rule | Does not add rules | `deploy/server/tests/run.sh` (firewall probes: 4 closed, VPN side open; `BREAK=firewall` must fail); `deploy/aws/tests/mocked.tftest.hcl` run `firm_stack_on_real_aws_settings`; `deploy/aws/tests/negative.sh` |
| Encryption at rest, 314.4(c)(3) | KMS key with rotation; default disk encryption on; the 250 GB disk, snapshots, log bucket and trail under the key; SQLCipher database; the app refuses setup and unlock unless every attached volume is encrypted under the Firm's key | Keeps the key; limits who in the account may use it; stores the passphrase in the Firm's safe | `tests/pilot/test_disk_check_localstack.py::test_an_unencrypted_data_volume_fails_and_is_named`, `test_a_volume_under_another_key_fails_and_is_named`, `test_setup_and_unlock_refuse_on_the_real_answer_and_open_on_a_good_one`; `tests/pilot/test_security.py::test_the_database_file_holds_no_readable_client_data_and_no_plain_sqlite_can_open_it`, `test_nothing_on_disk_holds_the_passphrase_or_the_key`; `deploy/aws/tests/mocked.tftest.hcl` run `firm_stack_on_real_aws_settings` (AWS's own key setting and CloudTrail's encryption need the mocked provider because the free local imitation lacks them) |
| Encryption in transit, 314.4(c)(3) | HTTPS on both ports with Let's Encrypt certificates; sessions cookies marked secure and pages send HSTS; the VPN tunnel is encrypted as well; between the front end and each app the connection stays inside the machine | Does not click through a certificate warning | `tests/pilot/test_server_mode.py::test_the_session_cookie_is_secure_and_pages_send_hsts`; `deploy/server/tests/run.sh` (both apps walked in a browser through the HTTPS front end; stand-in: Caddy's own certificate authority instead of Let's Encrypt). **Not tested: a real Let's Encrypt certificate.** |
| Multi-factor authentication, 314.4(c)(5) | Intake app: password (12 characters or more) plus a one-time code each sign-in, five failures lock the account for 15 minutes. VPN: the Firm's Microsoft or Google account, with whatever multi-factor rule the Firm sets there. Chat page: the same Firm account. **The VPN and chat page have no multi-factor of their own; they inherit the Firm account's.** | Turns on multi-factor in the Firm's Microsoft or Google account for every person, and for the AWS root account and every AWS administrator | `tests/pilot/test_security.py::test_sign_in_needs_the_password_and_a_fresh_one_time_code_and_does_not_say_which_was_wrong`, `test_five_failed_sign_ins_lock_the_account_even_for_the_right_password_and_code`. [Attorney: whether 314.4(c)(5) is met for the VPN and chat page by a rule the Firm sets elsewhere; the code cannot prove it.] |
| Monitoring and logging, 314.4(c)(8) | Intake audit log, hash-chained, records sign-ins, failures, opening of fields, images and sheets, exports, settings and role changes; chat page metadata audit log; VPC flow logs; CloudTrail with log file validation; GuardDuty on. **Nobody is alerted by the apps' logs; GuardDuty and the budget send alerts.** | Reads the intake audit page weekly; asks the Provider for the chat log if something looks wrong | `tests/pilot/test_roles.py::test_every_read_of_fields_images_and_hand_off_sheets_and_every_export_is_in_the_audit_log`, `test_the_audit_log_withholds_typed_values_from_the_administrator_and_the_auditor`; `tests/pilot/test_review.py::test_the_audit_log_shows_when_an_entry_is_changed_or_removed`; `deploy/aws/tests/mocked.tftest.hcl` run `firm_stack_on_real_aws_settings` (flow logs `ALL`, trail validation, detector on); `deploy/server/tests/run.sh` (chat audit log holds metadata and no request bodies) |
| Session limits | Intake sign-out after 10 idle minutes; the database key is dropped after 60 idle minutes; Lock does both. The server's nightly schedule (stop at 7 PM) also ends the day. A stopped server loses the key from memory, so an administrator unlocks it each morning. | Unlocks each morning; locks at the end of the day if it stays on | `tests/pilot/test_security.py::test_a_session_ends_after_the_idle_limit`, `test_the_database_key_is_dropped_after_the_key_idle_limit`; `tests/pilot/test_server_mode.py::test_only_an_office_administrator_can_lock_the_firm_in_server_mode` |
| Secure development, 314.4(c)(4) | Tests in the project's suite; locked dependencies; versions pinned; a careful independent review of the server mode, the infrastructure code and the installer before this edition ships | Not applicable | `tests/pilot/`, `deploy/server/tests`, `deploy/aws/tests`, `deploy/gateway/tests` |
| Secure disposal, 314.4(c)(6) | See section 9. **No per-client delete and no automatic two-year disposal.** | Decides how long records stay; follows section 9 at the end | Section 9 |
| Change management, 314.4(c)(7) | One component at a time, versions pinned in the installer and the gateway's compose file; the installer is safe to run again and sets the settings back to the Firm's settings file; no update check in the apps | Approves each change in writing, keeps the date | `deploy/server/tests/run.sh` (a second install changes no file and restarts nothing; `BREAK=idempotent` must fail); `tests/pilot/test_server_mode.py::test_the_systemd_unit_runs_as_its_own_user_locked_down_and_comes_back_after_a_clean_exit` |
| Data inventory and devices, 314.4(c)(2) | Section 2 | Adds the servers and the VPN's devices to its list | This addendum |
| Availability | Server on a schedule; nightly backup, 35 days, locked vault; restore tested monthly | Knows who to call when it is off hours | `deploy/aws/tests/mocked.tftest.hcl` run `firm_stack_on_real_aws_settings` (schedule 7 AM and 7 PM, workdays; backup plan and lock). **A restore has never been tried on real AWS.** |

## 5. Testing and monitoring (314.4(d))

The Safeguards Rule asks for continuous monitoring, or annual penetration testing and vulnerability scans at least every six months. **[Attorney: 314.4(d)(2) text and whether the Firm's size excuses it; section 9 below.]**

1. **Scan every six months.** The Provider runs a vulnerability scan with a free open-source scanner (OpenVAS, from the Greenbone Community Edition, GPL; the plan names it, the Firm may pick another) and a configuration audit of the GPU server with Lynis (GPL). The scan runs from an administrator's device on the VPN, because that is the only place the server answers. It is a scan of the server's web ports and packages; it cannot test the AWS account's own settings. The Provider gives the Qualified Individual the report; each finding has an owner and a date. The Firm keeps the reports.
2. **Annual penetration test.** A person independent of the Provider tests the VPN's sign-in, the administrator port and the apps, once a year. [Attorney and Qualified Individual: whether the Firm needs this or relies on the small-firm exception, section 9.] Whether AWS needs prior notice for a test of this kind changes over time; the tester checks AWS's current penetration testing policy first.
3. **Continuous signals.** GuardDuty findings, CloudTrail, flow logs, the weekly warning read of the server logs, and the Firm's weekly audit page review.
4. **What exists today.** The repository's own tests are the build-time evidence: `tests/pilot` (the apps), `deploy/server/tests/run.sh`, `deploy/gateway/tests/run.sh`, `deploy/aws/run-lab-test.sh` and `tofu test` for the infrastructure. They ran against stand-ins: a local AWS imitation (LocalStack 4.14.0, which lacks CloudTrail, GuardDuty, AWS Backup, Budgets and the default-key setting, so a mocked provider covers those), a small sign-in provider in place of Microsoft or Google, a bridge and two network spaces in place of the VPN's client, and Caddy's own certificate authority. The VPN itself was proved with real Headscale 0.29.9 and Tailscale 1.106.6 in containers (administrator reached 443 and 8443, staff reached 443 only, an outsider got no answer). **The NVIDIA driver step, Let's Encrypt through Route 53, a real Microsoft or Google sign-in, AWS Backup and a restore have not run anywhere. A first deployment starts with a test on made-up documents, per section 7's rule on test data.**

## 6. People (314.4(e)), the shared responsibility split, and the AWS reports

**Staff.** Each person with an account watches the training for their role (the Mac pilot's videos show the intake screens; they do not cover the VPN or the chat page, which need a new page of instructions the Firm writes). The Firm records the date. Rules for the Firm to adopt: do not type a client's name, identification number or amounts into the chat page; delete a downloaded entry sheet after use; leave the VPN app signed in only on the person's own device.

**Shared responsibility.** AWS describes its split as security *of* the cloud (AWS) and security *in* the cloud (the customer). Here:

| Layer | AWS | Provider | Firm |
|---|---|---|---|
| Data centers, hardware, hypervisor | Yes | | |
| Isolation of the machine from AWS staff (Nitro) | Yes | | |
| The AWS account's sign-ins and multi-factor | | | Yes |
| Network settings, firewall, key policy | | Writes and applies them from the code | Approves; owns the account |
| Operating system updates, apps, VPN software | | Yes | Approves changes |
| Accounts in the apps and the VPN | | | Yes |
| What people type, where they open it | | | Yes |

**AWS's reports.** The Qualified Individual downloads AWS's current SOC 2 report from AWS Artifact in the Firm's own AWS account (a free service in the console) and files it with the Firm's service provider records. **The Firm and the attorney read it and check that the services used here are in its scope: EC2, EBS, KMS, S3, CloudTrail, GuardDuty, AWS Backup, VPC, Systems Manager and Route 53. This addendum does not state what the report says.** [Attorney: 314.4(f) asks the Firm to select and oversee providers that keep appropriate safeguards; whether AWS's report and terms meet that.]

**AWS's Nitro statement.** AWS states, in its Nitro System security design documentation, that the system has no technical means for AWS operators to access a customer's instance memory or data on locally attached storage. **The Firm and attorney read that statement in AWS's current documentation and cite its version here before signing: [version and date].** It speaks for AWS's staff, not for the Provider, the Firm's own AWS administrators or anyone holding the Firm's credentials.

## 7. Service providers (314.4(f)), IRC 7216 and the Provider as a contractor

**Providers in this edition.** (a) AWS, as host; (b) the Provider, who runs the servers and holds a Session Manager role; (c) Let's Encrypt, which sees certificate requests for the Firm's names but no client data; (d) Microsoft or Google, which sign people in and see that a person signed in; (e) the makers of the free software, who receive no data (Ollama, Open WebUI and Headscale make no outbound calls with client data in this setup; the chat page's offline mode is on, with its first downloads done at install).

**The Provider can in principle reach client data.** Section 2 of the Mac pilot agreement promises that the Provider never accesses client data. In this edition the Provider's role can open a shell on the server. **A new agreement or amendment is needed; it is not drafted here.** The controls the Firm relies on instead: the Provider's AWS role is limited and named (section 1); every session is in CloudTrail; the database is encrypted with a passphrase the Provider never holds, so a shell on the server shows an encrypted file, though not the chat page's data, the unencrypted files in section 2, or memory while the database is unlocked; the Provider uses made-up documents for tests and support; the Provider reports at once any client data it sees.

**IRC 7216 and 26 CFR 301.7216.** **[Attorney: all of this subsection is a reading for you to confirm or correct.]** Our reading, in plain steps:
1. Tax return information stays in one US AWS region. The code sets one region as a variable; the Firm picks a US region and the plan never replicates data to another one. Backups stay in the same region. [Attorney: confirm that processing and storage only in the United States avoids the rule on disclosure outside the United States, 301.7216-3(b)(4), and whether the Firm needs any consent.]
2. Putting the Firm's data on AWS's machines, which the Firm owns the account for, we read as the Firm using a vendor for storage and processing, which 301.7216-2(d) lets a preparer do for software or equipment used in return preparation, only as necessary, with a written notice of sections 6713 and 7216 and their penalties for each recipient. We read AWS as covered by the same reading and the Provider as a contractor with the same notice. [Attorney: whether AWS and the Provider are each "under contract" for 301.7216-2(d)(2); whether AWS's standard terms count as the notice; the exact wording the Provider's agreement needs; and who signs for the Provider's people.]
3. The Provider's staff are "tax return preparers" under that rule if they get the information; the Provider's people therefore receive the written notice before they get any role in the account. [Attorney: confirm.]
4. The chat page is the Firm's own tool for the Firm's own staff and shows no client data to anyone else. We read it as covered by the same reasoning as the intake app. [Attorney: whether the Mac edition's answer to question 3 in `05-attorney-questions.md` carries over and whether a notice to clients that the Firm uses AI-assisted software, hosted by a US cloud vendor, is required or merely wise.]
5. The weekly counts report is not part of this edition. If the Provider wants one, question 1 of `05-attorney-questions.md` applies as it does for the Mac.

## 8. Incident response (314.4(h))

The Firm's written incident response plan covers the cloud edition. In addition, the first moves, in order, each doable by the Firm's administrators or the Provider within minutes. **[Qualified Individual: confirm each, and that each person knows how.]**

| Event | Steps |
|---|---|
| A person's device is lost or a person leaves | 1. In Headplane, delete the person's devices (a signed-in device keeps working until its key runs out, 90 days, unless deleted). 2. Turn off the person's Microsoft or Google account. 3. Turn off the account in the intake app (signs the person out at once) and remove them in the chat page. 4. Review the audit logs for the person's last 30 days. |
| Suspected misuse by a preparer | Turn the account off; preserve the audit log; do not change anything else until the Qualified Individual has copied the log. |
| An administrator's account or the Provider's role is suspected to be taken | 1. Remove the person from the admins group and delete their VPN devices. 2. Turn off the AWS role or user and its access keys. 3. Rotate the sign-in app's client secrets and the VPN's keys. 4. Lock the intake database. 5. Read CloudTrail for the whole period. |
| The server or the key may be exposed | 1. Stop the instance. 2. Create a new KMS key, restore the latest clean backup into new volumes under the new key, and start a new server from the code. 3. Disable the old key, then schedule its deletion (7 to 30 days; section 9) once no copy of it is needed. 4. Treat the intake database as accessed only if the passphrase may also be exposed. |
| Ransom, damage or loss of the disk | Restore from the latest snapshot in the locked vault into new volumes. The vault's lock means nobody, including a person with the account's sign-in, can delete the snapshots before their 35 days end once the lock has become permanent, so a thief with the account cannot erase the backups. |
| GuardDuty finding | The Provider reads it the same day, tells the Qualified Individual, and records what was done. |

**Notification.** If a security event involves unencrypted customer information of 500 or more consumers, 314.4(j) requires notice to the FTC within 30 days of discovery. **[Attorney: whether data encrypted under the Firm's key and then encrypted again in the database counts as "unencrypted" if the key was also exposed.]** State breach laws, including New York's, and IRS reporting (the Stakeholder Liaison for data theft) are the Firm's. The Provider tells the Firm at once. The Provider is told of an incident only with a description that holds no client data.

## 9. Disposal (314.4(c)(6)), evaluation (314.4(g)) and small-firm exceptions

**Disposal at the end, in order.**
1. The Firm first moves anything it needs into its own tax software and backups.
2. Stop the instance; delete the instance and its volumes.
3. Delete the AWS Backup recovery points. **Once the backup vault's lock has become permanent (after `vault_lock_cooling_days`, default 3), AWS does not allow deleting a recovery point before its 35 days are up, even for the account owner.** Disposal is therefore complete 35 days after the last nightly backup, not on the day of the request. The Firm must see this before it turns the lock on. [Attorney: whether that delay is acceptable for a client's request that data be deleted.]
4. Delete the log bucket's contents (flow logs, CloudTrail) when the Firm's retention rule allows. **No retention rule is set today.**
5. **Schedule the KMS key's deletion** (a waiting period of 7 to 30 days; the key can be saved during that time). When the key is gone, every disk, snapshot and log under it is unreadable even if a copy remains. This is the Firm's last step and cannot be undone.
6. Delete the VPN's gateway data and the AWS account's roles the Provider used; remove the Provider's access.
7. Record the dates.

During use: the Software has no per-client delete and no automatic two-year disposal, as on the Mac. The Firm's tax software is the record of each return.

**Evaluation and adjustment (314.4(g)).** The Qualified Individual reviews this addendum at least yearly, and when the software, the AWS design or the Provider changes. **Small-firm exceptions.** Under 16 CFR 314.6 a firm that holds customer information about fewer than 5,000 consumers is excused from the written risk assessment criteria in 314.4(b)(1), the testing in (d)(2), the written incident response plan in (h) and the board report in (i). **This addendum assumes the Firm does not rely on that exception.** [Attorney: confirm, and whether the Firm that does rely on it can drop section 5's penetration test.]

## 10. IRS Publication 4557 and 5708 cross-reference

| Publication topic | Where it is handled |
|---|---|
| Know what data you hold (4557, 5708) | Section 2 |
| Assess risks (5708) | Section 3 |
| Protect the computer: updates, encryption, backups, malware (4557) | Sections 3, 4 and 5; the Provider applies updates weekly, the Firm holds the key and the backups are locked |
| Strong authentication (4557) | Section 4, multi-factor row |
| Limit access, train staff (4557, 5708) | Sections 4 and 6 |
| Use a service provider carefully (5708) | Sections 6 and 7 |
| Plan for an incident, report data theft to the IRS (4557, 5708) | Section 8 |
| Dispose of data safely (4557) | Section 9 |
| Keep your plan up to date and test it (5708) | Sections 5 and 9 |

## 11. What cloud costs the Firm

For about ten people on the `g6e.xlarge` server running workdays 7 AM to 7 PM, with the gateway, storage, backups and logs: about **$547 a month** (the figure from the plan this edition is built on; AWS prices change, so the Firm checks the AWS pricing calculator before it signs). The chat page adds nothing because both apps share the GPU. Software is free and open source. The Firm adds a domain (about $15 a year) if it has none, and the Provider's fee, which is not set here.

## 12. Signatures

| Qualified Individual | Firm owner or officer |
|---|---|
| Name, date: | Name, date: |
