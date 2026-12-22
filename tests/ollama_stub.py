"""A local HTTP server standing in for Ollama's /api/chat."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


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
