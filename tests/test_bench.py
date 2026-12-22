"""Intent: the bench calls Ollama with the schema as `format`, temperature 0, thinking off, and reports per form, box and image quality
(brief). A local HTTP server stands in for Ollama; assertions are about what the bench sent and how the report scored the reply."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from taibench import bench, forms, generate, report


class Stub:
    """Ollama stand-in: records each request and answers with whatever `reply(request_body)` returns."""

    def __init__(self, reply):
        self.requests = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(body)
                payload = json.dumps({"message": {"content": reply(body)}, "total_duration": 1, "load_duration": 0, "prompt_eval_count": 5, "eval_count": 6}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *a):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    out = tmp_path_factory.mktemp("data")
    specs = [{"doc_id": "0000-ssa1099_html", "layout": "ssa1099_html", "form_type": "ssa1099", "split": "heldout"},
             {"doc_id": "0001-ssa1099_html", "layout": "ssa1099_html", "form_type": "ssa1099", "split": "train"}]
    rows = [generate.build_one((s, str(out), 3)) for s in specs]
    (out / "manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return out


def truth_of(data, doc_id):
    return json.loads((data / doc_id / "truth.json").read_text())["fields"]


def run(data, stub, tmp_path, model="m"):
    log = tmp_path / "log.jsonl"
    bench.main(["--data", str(data), "--model", model, "--host", stub.url, "--out", str(log), "--qualities", "clean,fax"])
    return log


def test_request_carries_schema_as_format_with_temperature_zero_and_thinking_off(dataset, tmp_path):
    stub = Stub(lambda body: "{}")
    try:
        run(dataset, stub, tmp_path)
    finally:
        stub.close()
    assert len(stub.requests) == 2  # one held-out document, two qualities; the training document is skipped
    req = stub.requests[0]
    assert req["format"] == forms.schema_for("ssa1099")
    assert req["options"]["temperature"] == 0 and req["think"] is False and req["stream"] is False
    assert len(req["messages"][0]["images"]) == 1


def test_rerunning_skips_images_already_logged(dataset, tmp_path):
    stub = Stub(lambda body: "{}")
    try:
        run(dataset, stub, tmp_path)
        run(dataset, stub, tmp_path)
    finally:
        stub.close()
    assert len(stub.requests) == 2


def test_report_passes_a_model_that_reads_the_truth_and_fails_one_that_invents_a_value(dataset, tmp_path):
    truth = truth_of(dataset, "0000-ssa1099_html")
    blank_box = next((k for k, v in truth.items() if v is None), None)
    assert blank_box, "the fixture document needs a blank box to invent into"
    good, bad = Stub(lambda b: json.dumps(truth)), Stub(lambda b: json.dumps({**truth, blank_box: "1,000.00"}))
    try:
        (tmp_path / "g").mkdir()
        (tmp_path / "b").mkdir()
        glog = run(dataset, good, tmp_path / "g", "good")
        blog = run(dataset, bad, tmp_path / "b", "bad")
    finally:
        good.close(), bad.close()
    _, summary = report.build(report.load(dataset, [str(glog), str(blog)]))
    assert summary["good"]["gate"]["pass"] is True
    assert summary["bad"]["gate"]["pass"] is False and summary["bad"]["totals"]["invented"] == 2  # clean and fax both invented it
    assert summary["good"]["by_form"]["ssa1099"]["core_right"] == summary["good"]["by_form"]["ssa1099"]["core_filled"] > 0
