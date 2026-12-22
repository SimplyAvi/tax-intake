"""Intent: the workflow the README gives, start to finish, the way a person runs it (captain's standing direction: an end-to-end test of the
workflow a change built): generate a federal and a New York set, bench both against a stand-in Ollama that reads each page correctly,
and read the written reports. Fixtures: the real IRS and New York blanks and the real HTML and PDF renderers."""
import json

from ollama_stub import Stub

from taibench import bench, generate, report


def run_pack(data, tmp_path, pack):
    manifest = [json.loads(line) for line in open(data / "manifest.jsonl")]
    held = [d for d, _ in bench.selection(manifest, "heldout", pack, 1, False, ["clean"])]
    assert held, f"the {pack} set needs held-out documents"
    truths = iter(json.loads((data / d["truth"]).read_text())["fields"] for d in held)
    stub = Stub(lambda body: json.dumps(next(truths)))
    log = tmp_path / f"{pack}.jsonl"
    try:
        bench.main(["--data", str(data), "--model", "stand-in", "--host", stub.url, "--out", str(log), "--qualities", "clean", "--pack", pack])
    finally:
        stub.close()
    out = tmp_path / f"{pack}.md"
    report.main(["--data", str(data), "--runs", str(log), "--pack", pack, "--out", str(out), "--json", str(tmp_path / f"{pack}.json")])
    return held, json.loads((tmp_path / f"{pack}.json").read_text())["stand-in"], out.read_text()


def test_generate_bench_and_report_for_a_federal_and_a_new_york_set(tmp_path):
    data = tmp_path / "data"
    generate.main(["--out", str(data), "--count", "100", "--only", "ssa1099_html", "--jobs", "1"])
    generate.main(["--out", str(data), "--count", "0", "--ny-households", "5", "--jobs", "2"])

    held, fed, fed_md = run_pack(data, tmp_path, "federal")
    assert [d["form_type"] for d in held] == ["ssa1099"]
    assert fed["gate"]["pass"] is True and fed["totals"]["core_filled"] > 0 and "PASS" in fed_md

    held, ny, ny_md = run_pack(data, tmp_path, "ny")
    assert {"it201", "it2"} <= {d["form_type"] for d in held}
    assert ny["gate"]["pass"] is True and ny["totals"]["invented"] == 0 and "(ny pack)" in ny_md
    assert {"it201", "it2"} <= set(ny["by_form"]) and ny["by_form"]["it201"]["core_filled"] > 0
