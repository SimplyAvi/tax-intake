"""The ten training lessons keep working against the app (a screen change that broke a lesson would go
unnoticed until the next recording).

The lessons' own actions run in headless Chrome against the real app and a real encrypted database, with no narration, captions or video. The
documents are the made-up households of taxsim, built here; the model's answers are the real local model's, recorded once in
lesson_model_answers/ and replayed, so no model is needed and a request the recordings do not hold fails the test."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
CHROME = Path("/Applications/Google Chrome.app")
ROOT = Path(__file__).resolve().parents[2]
ANSWERS = Path(__file__).parent / "lesson_model_answers"


@pytest.fixture(scope="module")
def tool():
    spec = importlib.util.spec_from_file_location("make_training_videos", ROOT / "tools" / "make_training_videos.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_every_lesson_runs_against_the_app_and_leaves_its_work_in_the_database(tool, tmp_path):
    personas = tmp_path / "personas"
    subprocess.run([sys.executable, "-m", "taxsim.packet", "--only", "01", "02", "03", "17", "--out", str(personas)], cwd=ROOT, check=True, capture_output=True)
    tool.PERSONAS = personas
    # Port 9 refuses connections: a request without a recorded answer must fail the lesson, not reach a model.
    env = tool.Env(tmp_path / "work", tool.ReplayModel(ANSWERS, real_host="http://127.0.0.1:9"))
    try:
        assert tool.walk(env) == list(range(1, 11))
        audit = env.vault.q("SELECT action, doc_id, path, new FROM audit")
        done = {(a["action"], a["path"], a["new"]) for a in audit}
        assert ("correct_field", "employer_name", "Bronx Riverside Home Care Agency Inc") in done
        assert ("correct_field", "box4_ss_tax", "2,852.00") in done
        rosa = env.vault.one("SELECT id FROM clients WHERE name='Rosa Delgado'")["id"]
        assert [a for a in audit if a["action"] == "approve_document" and env.vault.one("SELECT client_id FROM docs WHERE id=?", (a["doc_id"],))["client_id"] == rosa]
        assert json.loads(env.vault.one("SELECT expected FROM clients WHERE id=?", (rosa,))["expected"]) == {"w2": 2, "1099nec": 1}
        assert env.vault.one("SELECT 1 FROM preparers WHERE username='jordan'")
        assert list(env.settings.reports_dir.glob("*"))
        james = env.vault.q("SELECT form_type, (SELECT COUNT(*) FROM fields WHERE doc_id=d.id) AS n FROM docs d WHERE client_id=(SELECT id FROM clients WHERE name='James Brennan')")
        assert sorted(d["form_type"] for d in james) == ["1099int", "w2"] and all(d["n"] > 0 for d in james)
    finally:
        env.close()
