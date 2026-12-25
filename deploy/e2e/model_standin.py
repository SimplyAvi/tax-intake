"""The model stand-in of the VPN end-to-end test: answers the Ollama calls the intake app and the chat page make, on 127.0.0.1:11434 in place of Ollama.
    python3 model_standin.py TRUTH.json [--forward http://host:11434]

Intake app: a page's classification answers "w2"; a read answers the W-2 fixture's true values (TRUTH.json), so what the test proves is the app, not a model's reading.
Chat page: lists one model and streams a short scripted answer a few words at a time, so two people's chats visibly overlap; every request's start and end go
to /var/log/model-standin.jsonl. With --forward every call goes to a real Ollama instead (the optional real-model run) and nothing is scripted."""
import http.client
import json
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TRUTH = json.load(open(sys.argv[1]))
FORWARD = sys.argv[sys.argv.index("--forward") + 1] if "--forward" in sys.argv else None
MODEL = "qwen3.8:27b"
LOG = open("/var/log/model-standin.jsonl", "a", buffering=1)
LOCK = threading.Lock()
WORDS_PAUSE = 0.35


def log(**kw):
    with LOCK:
        LOG.write(json.dumps({"t": time.time(), **kw}) + "\n")


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send_json(self, obj, status=200):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        n = int(self.headers.get("content-length") or 0)
        return self.rfile.read(n) if n else b""

    def forward(self, raw):
        u = urllib.parse.urlparse(FORWARD)
        c = http.client.HTTPConnection(u.hostname, u.port, timeout=1800)
        c.request(self.command, self.path, body=raw or None, headers={"Content-Type": "application/json"})
        r = c.getresponse()
        self.send_response(r.status)
        self.send_header("Content-Type", r.getheader("Content-Type", "application/json"))
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        while chunk := r.read1(65536):
            self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
        self.wfile.write(b"0\r\n\r\n")

    def do_GET(self):
        if FORWARD:
            return self.forward(b"")
        if self.path.startswith("/api/tags"):
            self.send_json({"models": [{"name": MODEL, "model": MODEL, "modified_at": "2026-01-01T00:00:00Z", "size": 1, "digest": "stand-in",
                                        "details": {"family": "qwen", "parameter_size": "27B", "format": "gguf"}}]})
        elif self.path.startswith("/api/version"):
            self.send_json({"version": "0.40.25"})
        elif self.path.startswith("/api/ps"):
            self.send_json({"models": []})
        else:
            self.send_json({}, 404)

    def do_POST(self):
        raw = self.body()
        if FORWARD:
            return self.forward(raw)
        if self.path.startswith("/api/show"):
            return self.send_json({"details": {"family": "qwen"}, "capabilities": ["completion"], "model_info": {}})
        if not self.path.startswith("/api/chat"):
            return self.send_json({}, 404)
        req = json.loads(raw)
        fmt = req.get("format")
        who = self.headers.get("X-Request-Source", "")
        if isinstance(fmt, dict) and list(fmt.get("properties", {})) == ["form"]:
            log(kind="intake-classify")
            return self.send_json({"model": MODEL, "message": {"role": "assistant", "content": json.dumps({"form": "w2"})}, "done": True})
        if isinstance(fmt, dict) and fmt.get("$id", "").rsplit("/", 1)[-1] == "w2":
            log(kind="intake-read")
            return self.send_json({"model": MODEL, "message": {"role": "assistant", "content": json.dumps(TRUTH)}, "done": True})
        if fmt:  # the chat page's own background questions (a title, tags)
            return self.send_json({"model": MODEL, "message": {"role": "assistant", "content": json.dumps({"title": "Private chat", "tags": ["chat"]})}, "done": True})
        last = next((m["content"] for m in reversed(req.get("messages", [])) if m.get("role") == "user"), "")
        if isinstance(last, list):
            last = " ".join(p.get("text", "") for p in last)
        reply = f"This is the test's stand-in model, not a real one. You wrote: {last[:80]}"
        start = time.time()
        if not req.get("stream", True):
            return self.send_json({"model": MODEL, "message": {"role": "assistant", "content": reply}, "done": True})
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()

        def chunk(obj):
            d = (json.dumps(obj) + "\n").encode()
            self.wfile.write(b"%x\r\n%s\r\n" % (len(d), d))
            self.wfile.flush()
        for w in reply.split(" "):
            chunk({"model": MODEL, "created_at": "2026-01-01T00:00:00Z", "message": {"role": "assistant", "content": w + " "}, "done": False})
            time.sleep(WORDS_PAUSE)
        chunk({"model": MODEL, "created_at": "2026-01-01T00:00:00Z", "message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop",
               "total_duration": 1, "eval_count": len(reply.split()), "eval_duration": 1, "prompt_eval_count": 1})
        self.wfile.write(b"0\r\n\r\n")
        log(kind="chat", start=start, end=time.time(), prompt=last[:40])


ThreadingHTTPServer(("127.0.0.1", 11434), H).serve_forever()
