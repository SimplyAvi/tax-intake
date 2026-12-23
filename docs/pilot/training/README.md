# Training videos

Ten numbered, narrated lessons that take a preparer from the first screen to the hand-off. Watch them in order; the first nine take about 12 minutes, and the last is for the administrator. **Every person, number and document in them is made up** (the SSNs are in the range 987-65-4320 to 987-65-4329, which the Social Security Administration reserves for advertising use).

| # | Lesson | For | Length | File | Captions |
|---|---|---|---|---|---|
| 1 | Start the app and sign in | everyone | 1:36 | [`01-start-and-sign-in.mp4`](01-start-and-sign-in.mp4) | [`01-start-and-sign-in.vtt`](01-start-and-sign-in.vtt) |
| 2 | Add a client's documents | everyone | 1:28 | [`02-add-documents.mp4`](02-add-documents.mp4) | [`02-add-documents.vtt`](02-add-documents.vtt) |
| 3 | The review screen | preparers | 1:27 | [`03-the-review-screen.mp4`](03-the-review-screen.mp4) | [`03-the-review-screen.vtt`](03-the-review-screen.vtt) |
| 4 | Confirm flagged fields and fix mistakes | preparers | 1:18 | [`04-confirm-and-correct.mp4`](04-confirm-and-correct.mp4) | [`04-confirm-and-correct.vtt`](04-confirm-and-correct.vtt) |
| 5 | Approve a form | preparers | 1:37 | [`05-approve-a-form.mp4`](05-approve-a-form.mp4) | [`05-approve-a-form.vtt`](05-approve-a-form.vtt) |
| 6 | A page the app cannot read | preparers | 1:05 | [`06-manual-entry.mp4`](06-manual-entry.mp4) | [`06-manual-entry.vtt`](06-manual-entry.vtt) |
| 7 | Checks across a client's documents | preparers | 0:47 | [`07-checks-across-documents.mp4`](07-checks-across-documents.mp4) | [`07-checks-across-documents.vtt`](07-checks-across-documents.vtt) |
| 8 | Hand off to your tax software | preparers | 1:25 | [`08-hand-off-to-tax-software.mp4`](08-hand-off-to-tax-software.mp4) | [`08-hand-off-to-tax-software.vtt`](08-hand-off-to-tax-software.vtt) |
| 9 | Weekly counts, lock and sign out | everyone | 1:05 | [`09-weekly-counts-and-locking.mp4`](09-weekly-counts-and-locking.mp4) | [`09-weekly-counts-and-locking.vtt`](09-weekly-counts-and-locking.vtt) |
| 10 | Preparers, the audit log and settings | administrator | 1:48 | [`10-administrator.mp4`](10-administrator.mp4) | [`10-administrator.vtt`](10-administrator.vtt) |

Total: 13:38. Each video has the narration on screen as captions and in the `.vtt` file, which is also the narration script.

## How they were made

The videos are recordings of the real intake app (real server, encrypted database, headless Chrome) running a simulated week with four of the made-up households in `personas/`: Maria Alvarez, James Brennan, Rosa Delgado and Priya and Arjun Chowdhury. The documents are the generator's clean scans and phone photos (Maria's W-2 is a clean scan; the app's outline of where a value was read can sit on the wrong box on any page, so lesson 3 tells trainees to treat it as a guide only). The model readings are the real local model's (`qwen3.8:27b`), recorded once and replayed so a lesson does not wait minutes for a page. **Three things were altered on purpose** so the lessons can show a flagged field and a mistake that nothing flags: Maria's W-2 box 2 in the second reading, and two stray full stops in her employer name; Rosa's W-2 box 4; and James Brennan's 1099-INT phone photo, which is forced to the class "other" so lesson 6 can show manual entry. One more flag in the videos, box 14b on Rosa's W-2, is the model's own: its second reading was blank.

Narration is the Kokoro voice (open weights, Apache 2.0, runs on the Mac), captions are drawn on the page, and the red ring is the pointer.

Rebuild them after the screens change:

```
python -m taxsim.packet --only 01 02 03 17           # the households' documents (data/ is not in git)
python tools/make_training_videos.py --out docs/pilot/training --tts-python PATH_TO_PYTHON_WITH_MLX_AUDIO --cache tests/pilot/lesson_model_answers --work /tmp/pilot-demo
```

`tests/pilot/lesson_model_answers` holds the recorded model answers for the current lessons (a screen shows the working folder's path, so give `--work` a neutral one). `tests/pilot/test_training_lessons.py` runs every lesson against the app without a model or video. `--warm` fills the model-answer folder first (about 40 minutes on a 48 GB Mac). `tools/narrate_kokoro.py` needs `mlx-audio`, `misaki[en]` and `torch==2.8.0` in its own Python.

## Training log (the firm keeps its own copy)

| Preparer | Date viewed, lessons 1 to 9 | Lesson 10 (administrator) | Initials |
|---|---|---|---|
| | | | |

*Draft for attorney review: whether a signed training log is wanted is question 11 in `../05-attorney-questions.md`.*
