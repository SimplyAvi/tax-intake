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
    """Each lesson is done by the role allowed to do it, as the client-scoped roles require: the office administrator adds the preparer and the
    reviewer and chooses their clients, the preparer corrects, and only the reviewer approves."""
    personas = tmp_path / "personas"
    subprocess.run([sys.executable, "-m", "taxsim.packet", "--only", "01", "02", "03", "17", "--out", str(personas)], cwd=ROOT, check=True, capture_output=True)
    tool.PERSONAS = personas
    # Port 9 refuses connections: a request without a recorded answer must fail the lesson, not reach a model.
    env = tool.Env(tmp_path / "work", tool.ReplayModel(ANSWERS, real_host="http://127.0.0.1:9"))
    try:
        assert tool.walk(env) == list(range(1, 11))
        db = env.vault
        assert {r["username"]: r["role"] for r in db.q("SELECT username, role FROM preparers")} == {"morgan": "admin", "avery": "preparer", "riley": "reviewer"}
        clients = lambda user: sorted(r["name"] for r in db.q(
            "SELECT c.name FROM clients c JOIN assignments a ON a.client_id=c.id JOIN preparers p ON p.id=a.preparer_id WHERE p.username=?", (user,)))
        households = ["James Brennan", "Priya and Arjun Chowdhury", "Rosa Delgado"]
        assert clients("riley") == households
        assert clients("avery") == sorted(households + ["Maria Alvarez"])
        assert clients("morgan") == []
        done = {(a["preparer"], a["action"], a["path"], a["new"]) for a in db.q("SELECT preparer, action, path, new FROM audit")}
        assert ("avery", "correct_field", "employer_name", "Bronx Riverside Home Care Agency Inc") in done
        assert ("avery", "correct_field", "box1_interest_income", "1,240.00") in done
        assert ("riley", "correct_field", "box4_ss_tax", "2,852.00") in done
        rosa_w2 = db.one("SELECT d.id, d.status FROM docs d JOIN clients c ON c.id=d.client_id WHERE c.name='Rosa Delgado' AND d.form_type='w2'")
        assert rosa_w2["status"] == "approved"
        assert db.one("SELECT preparer FROM audit WHERE action='approve_document' AND doc_id=?", (rosa_w2["id"],))["preparer"] == "riley"
        assert not db.q("SELECT 1 FROM audit WHERE action='approve_document' AND preparer<>'riley'")
        assert json.loads(db.one("SELECT expected FROM clients WHERE name='Rosa Delgado'")["expected"]) == {"w2": 2, "1099nec": 1}
        assert list(env.settings.reports_dir.glob("*"))
        james = db.q("SELECT form_type, (SELECT COUNT(*) FROM fields WHERE doc_id=d.id) AS n FROM docs d WHERE client_id=(SELECT id FROM clients WHERE name='James Brennan')")
        assert sorted(d["form_type"] for d in james) == ["1099int", "w2"] and all(d["n"] > 0 for d in james)
    finally:
        env.close()
