"""A stand-in for Ollama that answers the app's three kinds of question from a script of synthetic documents.

It proves the app's handling of the model's answers, not the model's own reading; the live check with the real model covers that."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


class ScriptedModel:
    """docs: list of dicts {form, truth, b_changes}. Each page's classification takes the next doc. The app classifies every page of a file
    before it reads any, so reads answer from the most recently classified doc: in a file of several pages every read returns the last page's
    truth. The first read after a classification returns the truth, the second returns it with b_changes applied (the way two image scales
    can disagree). A doc may hold read_as, a form type's answer for reads against that form's schema, for a page a preparer gives another type.
    Tests that need each page's own values use one page per file. `before`, when set, is called with each request before it is answered: a test
    uses it to act the way a preparer would while the app waits for the model."""

    def __init__(self, docs, boxes=True, fail_reads=False):
        self.docs, self.boxes, self.fail_reads = list(docs), boxes, fail_reads
        self.i, self.reads, self.requests, self.before = -1, 0, [], None
        self.lock = threading.Lock()
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if outer.before:
                    outer.before(body)
                with outer.lock:
                    outer.requests.append(body)
                    content, status = outer.answer(body)
                payload = json.dumps({"message": {"content": content}}).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *a):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def answer(self, body):
        props = body["format"].get("properties", {})
        if list(props) == ["form"]:
            self.i += 1
            self.reads = 0
            return json.dumps({"form": self.docs[self.i]["form"] if self.i < len(self.docs) else "other"}), 200
        if "f0" in props:
            return json.dumps({k: ([100, 20 + 30 * n, 400, 45 + 30 * n] if self.boxes else None) for n, k in enumerate(props)}), 200
        if self.fail_reads:
            return "{}", 500
        doc = self.docs[self.i]
        self.reads += 1
        asked = body["format"].get("$id", "").rsplit("/", 1)[-1]
        t = json.loads(json.dumps(doc.get("read_as", {}).get(asked, doc["truth"])))
        if self.reads == 2:
            for path, v in doc.get("b_changes", {}).items():
                t[path] = v
        return json.dumps(t), 200

    def close(self):
        self.server.shutdown()
