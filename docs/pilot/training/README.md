# Training videos

Ten numbered, narrated lessons, each done by the person whose role allows it. The office administrator sets the app up, adds people and chooses which clients each may open, and never sees a client's documents. A preparer adds documents, decides flagged values and corrects mistakes. Only a reviewer approves a form. Each person watches the lessons for their role, in order: the office administrator lessons 1, 2 and 10; a preparer lessons 3 to 7 and 9; a reviewer lessons 3 to 9. An auditor reads only the audit log, which lesson 10 shows. **Every person, number and document in them is made up** (the SSNs are in the range 987-65-4320 to 987-65-4329, which the Social Security Administration reserves for advertising use).

| # | Lesson | For | Length | File | Captions |
|---|---|---|---|---|---|
| 1 | Set up the app | the office administrator | 1:48 | [`01-set-up-the-app.mp4`](01-set-up-the-app.mp4) | [`01-set-up-the-app.vtt`](01-set-up-the-app.vtt) |
| 2 | Add your staff and choose their clients | the office administrator | 1:20 | [`02-add-staff-and-clients.mp4`](02-add-staff-and-clients.mp4) | [`02-add-staff-and-clients.vtt`](02-add-staff-and-clients.vtt) |
| 3 | Sign in and add a client's documents | preparers and reviewers | 1:22 | [`03-sign-in-and-add-documents.mp4`](03-sign-in-and-add-documents.mp4) | [`03-sign-in-and-add-documents.vtt`](03-sign-in-and-add-documents.vtt) |
| 4 | The review screen | preparers and reviewers | 1:09 | [`04-the-review-screen.mp4`](04-the-review-screen.mp4) | [`04-the-review-screen.vtt`](04-the-review-screen.vtt) |
| 5 | Decide flagged values and fix mistakes | preparers and reviewers | 1:15 | [`05-decide-and-correct.mp4`](05-decide-and-correct.mp4) | [`05-decide-and-correct.vtt`](05-decide-and-correct.vtt) |
| 6 | A page the app cannot read | preparers and reviewers | 1:16 | [`06-manual-entry.mp4`](06-manual-entry.mp4) | [`06-manual-entry.vtt`](06-manual-entry.vtt) |
| 7 | Checks across a client's documents | preparers and reviewers | 1:00 | [`07-checks-across-documents.mp4`](07-checks-across-documents.mp4) | [`07-checks-across-documents.vtt`](07-checks-across-documents.vtt) |
| 8 | Approve a form | reviewers | 1:25 | [`08-approve-a-form.mp4`](08-approve-a-form.mp4) | [`08-approve-a-form.vtt`](08-approve-a-form.vtt) |
| 9 | Hand off to your tax software | preparers and reviewers | 1:29 | [`09-hand-off-and-lock.mp4`](09-hand-off-and-lock.mp4) | [`09-hand-off-and-lock.vtt`](09-hand-off-and-lock.vtt) |
| 10 | Weekly counts and the audit log | the office administrator | 1:24 | [`10-counts-and-audit-log.mp4`](10-counts-and-audit-log.mp4) | [`10-counts-and-audit-log.vtt`](10-counts-and-audit-log.vtt) |

Total: 13:28. Each video has the narration on screen as captions and in the `.vtt` file, which is also the narration script.

## How they were made

The videos are recordings of the real intake app (real server, encrypted database, headless Chrome) running a simulated week with four of the made-up households in `personas/`: Maria Alvarez, James Brennan, Rosa Delgado and Priya and Arjun Chowdhury. The made-up office has one account per role: `morgan`, the office administrator; `avery`, a preparer; and `riley`, a reviewer. Three households arrive through the watched folder, so nobody may open them until the administrator chooses their people in lesson 2; Maria's documents are added by the preparer in lesson 3. The documents are the generator's clean scans and phone photos (Maria's W-2 is a clean scan; James Brennan's 1099-INT is a phone photo). The model readings are the real local model's (`qwen3.8:27b`), recorded once and replayed so a lesson does not wait minutes for a page. **Three things were altered on purpose** so the lessons can show a flagged field and a mistake that nothing flags: Maria's W-2 box 2 in the second reading, and two stray full stops in her employer name; Rosa's W-2 box 4; and James Brennan's 1099-INT phone photo, which is forced to the class "other" so lesson 6 can show manual entry. One more flag in the videos, box 14b on Rosa's W-2, is the model's own: its second reading was blank.

Narration is the Kokoro voice (open weights, Apache 2.0, runs on the Mac), captions are drawn on the page, and the red ring is the pointer.

Rebuild them after the screens change:

```
python -m taxsim.packet --only 01 02 03 17           # the households' documents (data/ is not in git)
python tools/make_training_videos.py --out docs/pilot/training --tts-python PATH_TO_PYTHON_WITH_MLX_AUDIO --cache tests/pilot/lesson_model_answers --work /tmp/pilot-demo
```

`tests/pilot/lesson_model_answers` holds the recorded model answers for the current lessons (a screen shows the working folder's path, so give `--work` a neutral one). `tests/pilot/test_training_lessons.py` runs every lesson against the app without a model or video. `--warm` fills the model-answer folder first (about 40 minutes on a 48 GB Mac). `tools/narrate_kokoro.py` needs `mlx-audio`, `misaki[en]` and `torch==2.8.0` in its own Python.

## Training log (the firm keeps its own copy)

| Person | Role | Lessons for the role, date viewed | Initials |
|---|---|---|---|
| | | | |

*Draft for attorney review: whether a signed training log is wanted is question 11 in `../05-attorney-questions.md`.*
