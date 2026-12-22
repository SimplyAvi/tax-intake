"""Intent: the whole workflow the persona set was made for, run "through the program in order to fill out whatever form" (the
request for this data set), start to finish the way a person runs it: render one household's packet, have a reader read every
page of it, and get the forms to file and the line routing back as a worksheet. Every change must pass an end-to-end walk of the
workflow it builds before it merges (standing direction).
Fixtures: persona 05's real documents rendered on the blank IRS forms and the client-sheet template. The vision model is the only
stand-in: a local server that answers Ollama's chat call with the rendered packet's own ground truth, so the journey does not
depend on a model's accuracy, which the bench measures."""
import base64
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from taibench import forms
from taxsim import persona as P, sources

PNG = b"\x89PNG\r\n\x1a\n"
CARLOS = "05-carlos-ibarra"


class PerfectReader(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        title = body["format"]["title"]
        self.server.calls.append((title, [base64.b64decode(i)[:8] for i in body["messages"][0]["images"]]))
        out = json.dumps({"message": {"content": json.dumps(self.server.answers[title])}, "done_reason": "stop"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


def run(*args):
    return subprocess.run([sys.executable, "-m", *args], cwd=P.ROOT, capture_output=True, text=True, timeout=900)


@pytest.fixture(scope="module")
def packet(tmp_path_factory):
    out = tmp_path_factory.mktemp("personas")
    r = run("taxsim.packet", "--only", "05", "--out", str(out))
    assert r.returncode == 0, r.stderr
    return out


def test_render_a_packet_then_read_it_into_forms_and_lines(packet, tmp_path):
    manifest = json.loads((packet / CARLOS / "packet.json").read_text())
    assert [d["form_type"] for d in manifest["documents"]] == ["1099k", "1099nec", "mileage_log", "business_ledger", "1095a"]
    for d in manifest["documents"]:
        for quality in ("clean", "phone", "fax"):
            assert d["images"][quality] and all((packet / path).stat().st_size > 10_000 for path in d["images"][quality])
    assert (packet / manifest["questionnaire"]["clean"][0]).exists()

    sources.register()
    answers = {forms.TITLES[d["form_type"]]: json.loads((packet / d["truth"]).read_text())["fields"] for d in manifest["documents"]}
    server = ThreadingHTTPServer(("127.0.0.1", 0), PerfectReader)
    server.calls, server.answers = [], answers
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        r = run("taxsim.simulate", "--only", "05", "--reader", "ollama", "--model", "stand-in", "--quality", "clean",
                "--host", f"http://127.0.0.1:{server.server_address[1]}", "--out", str(packet), "--log", str(tmp_path / "reads.jsonl"))
    finally:
        server.shutdown()
    assert r.returncode == 0, r.stdout + r.stderr

    # The reader was sent every rendered clean page of every document, as PNG images.
    sent = {title: heads for title, heads in server.calls}
    assert len(server.calls) == 5 and set(sent) == set(answers)
    assert all(heads and all(h == PNG for h in heads) for heads in sent.values())
    assert {forms.TITLES[d["form_type"]]: len(d["images"]["clean"]) for d in manifest["documents"]} == {t: len(h) for t, h in sent.items()}

    sheet = (packet / CARLOS / "worksheet.md").read_text()
    for row in ["| 1040 U.S. Individual Income Tax Return | required |", "| Schedule C Profit or Loss From Business | required |",
                "| 8962 Premium Tax Credit | required |", "| NYC-202 Unincorporated Business Tax Return for Individuals | required |",
                "| 1 | 118,200.00 | sum | `1099k-rideloop.box1a`, `1099nec-quickcrate.box1` |",
                "| 11(a) | 8,904.00 | copy | `1095a-nysoh.total_premium` |",
                "| 44a | 38,000 | sum | `mileage-log.business_miles_jan_jun`, `mileage-log.business_miles_jul_dec` |",
                "Forms and every expected line match the answer key."]:
        assert row in sheet, row
    result = json.loads((packet / CARLOS / "simulation.json").read_text())
    assert result["reader"] == "stand-in on clean scans"
    assert all(s["parsed"] and not s["wrong"] and s["filled_right"] == s["filled"] > 0 for s in result["reading"])
