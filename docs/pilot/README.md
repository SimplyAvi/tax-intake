# Pilot kit

Everything needed to put the intake app (`taipilot/`) in front of two or three 1040 firms for the February 1 to April 15, 2027 pilot, and to get it approved first. **Every legal document here is a draft written by a non-lawyer, marked "draft for attorney review", and is not to be sent or signed until a tax attorney approves it.**

| # | File | For whom | Status |
|---|---|---|---|
| 1 | [`01-pilot-agreement.md`](01-pilot-agreement.md) | the firm signs | draft for attorney review |
| 2 | [`02-wisp-addendum.md`](02-wisp-addendum.md) | added to the firm's written information security plan | draft for attorney review |
| 2b | [`02b-wisp-addendum-aws.md`](02b-wisp-addendum-aws.md) | the cloud edition of 2: the private AI server on AWS; nothing deployed | draft for attorney review |
| 3 | [`03-pitch.md`](03-pitch.md), [`03b-outreach-email.md`](03b-outreach-email.md) | firms, sent by the project's sender | draft for attorney review |
| 4 | [`04-install-day-checklist.md`](04-install-day-checklist.md) | us, on site | draft for attorney review |
| 5 | [`05-attorney-questions.md`](05-attorney-questions.md) | the attorney | the agenda for the hour |
| 6 | [`training/`](training/README.md): ten numbered, narrated videos | each person at the firm with an account, the lessons for their role | recorded from a simulated run, fake people only |

## Order of work

1. Give the attorney the packet (1 to 5, `pilot/INSTALL.md`, the source and the security tests named in the addendum) a few days before the hour.
2. After the attorney's changes: update 1 to 4, then send the outreach email to the candidate firms (the project's sender does that).
3. For each firm that agrees: sign the agreement and addendum, send the videos, do the install day, collect the weekly counts report.
4. At the end: the erase and return steps in the checklist.

## What is deliberately not in the kit

- Real client data, real firm names or real people. Every person in the videos and examples is made up.
- Any claim of accuracy on real documents. The only measured accuracy is on made-up forms (`docs/results.md`).
- A decision on the points in `05-attorney-questions.md`. They are open until the attorney answers.

## Keeping the kit true to the app

The kit describes what the app does today. `tests/pilot/test_pilot_kit.py` fails when the report lines listed for the attorney differ from the report the app prints. The security claims in the addendum name the tests that support them; when the app changes, re-read the addendum's section 4. The videos record the screens as they are: re-record them with `tools/make_training_videos.py` after a change to a screen they show.
