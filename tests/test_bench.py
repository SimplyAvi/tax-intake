"""Intent: the bench calls Ollama with the schema as `format`, temperature 0, thinking off, and reports per form, box and image quality
(brief). A local HTTP server stands in for Ollama; assertions are about what the bench sent and how the report scored the reply."""
import json

import pytest
from ollama_stub import Stub

from taibench import bench, forms, generate, report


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


def test_rerun_retries_calls_that_failed_because_ollama_was_down(dataset, tmp_path):
    """A call that failed because Ollama was down is retried on the next run, not resumed past."""
    log = tmp_path / "log.jsonl"
    args = ["--data", str(dataset), "--model", "m", "--out", str(log), "--qualities", "clean"]
    bench.main(args + ["--host", "http://127.0.0.1:9"])
    assert all(json.loads(line)["error"] for line in open(log))
    stub = Stub(lambda body: "{}")
    try:
        bench.main(args + ["--host", stub.url])
    finally:
        stub.close()
    rows = [json.loads(line) for line in open(log)]
    assert len(stub.requests) == 1 and len(rows) == 1 and not rows[0].get("error")


def test_report_drops_log_rows_outside_the_declared_sample(dataset, tmp_path):
    """Only the rows inside the sample a run declares (--rotate) are scored; rows an earlier, different run left in the log are not."""
    truth = truth_of(dataset, "0000-ssa1099_html")
    stub = Stub(lambda b: json.dumps(truth))
    log = tmp_path / "log.jsonl"
    try:
        bench.main(["--data", str(dataset), "--model", "m", "--host", stub.url, "--out", str(log), "--qualities", "clean,phone,fax", "--rotate"])
        bench.main(["--data", str(dataset), "--model", "m", "--host", stub.url, "--out", str(log), "--qualities", "clean,phone,fax"])  # fills the other two qualities
    finally:
        stub.close()
    assert sum(1 for _ in open(log)) == 3
    kept = report.load(dataset, [str(log)], rotate=True)["m"]
    assert [m["quality"] for m, _ in kept] == ["clean"]
    assert len(report.load(dataset, [str(log)])["m"]) == 3


def test_report_sample_option_keeps_exactly_the_rows_a_rotated_every_second_document_run_reads(dataset, tmp_path):
    """bench --rotate --every 2 reads documents 1, 3, ... in clean, phone, ...; report --sample m=2 must score those and nothing else."""
    rows = [json.loads(line) for line in open(dataset / "manifest.jsonl")]
    base = next(r for r in rows if r["split"] == "heldout")
    data = tmp_path / "data"
    data.mkdir()
    for d in dataset.iterdir():
        if d.is_dir():
            (data / d.name).symlink_to(d)
    clones = [{**base, "doc_id": base["doc_id"], "split": "heldout"}] + [{**base, "doc_id": f"{base['doc_id']}-copy{i}"} for i in range(1, 4)]
    (data / "manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in clones))
    truth = truth_of(dataset, base["doc_id"])
    stub = Stub(lambda b: json.dumps(truth))
    log = tmp_path / "log.jsonl"
    common = ["--data", str(data), "--model", "m", "--host", stub.url, "--out", str(log), "--qualities", "clean,phone,fax", "--rotate"]
    try:
        bench.main(common + ["--every", "2"])
        bench.main(common)  # a later run over every document leaves rows outside the first run's sample
    finally:
        stub.close()
    kept = report.load(data, [str(log)], rotate=True, samples={"m": 2})["m"]
    assert sorted((m["doc_id"].replace(base["doc_id"], "doc"), m["quality"]) for m, _ in kept) == [("doc", "clean"), ("doc-copy2", "phone")]
    assert len(report.load(data, [str(log)], rotate=True)["m"]) == 4
