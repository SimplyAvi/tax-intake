"""The instance metadata service of the VPN end-to-end test, at 169.254.169.254:80 on the server container: IMDSv2 only, like the AWS service with tokens required.
    python3 imds_standin.py INSTANCE_ID_FILE
It answers only the two reads the intake app's disk check makes. The instance ID is the one OpenTofu's network code made in LocalStack."""
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = "AQAEAHtestsessiontoken=="


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, body, code=200):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_PUT(self):
        ok = self.path == "/latest/api/token" and self.headers.get("X-aws-ec2-metadata-token-ttl-seconds")
        self.reply(TOKEN if ok else "", 200 if ok else 400)

    def do_GET(self):
        if self.headers.get("X-aws-ec2-metadata-token") != TOKEN:
            return self.reply("", 401)
        answers = {"/latest/meta-data/instance-id": open(sys.argv[1]).read().strip(), "/latest/meta-data/placement/region": "us-east-1"}
        self.reply(answers.get(self.path, ""), 200 if self.path in answers else 404)


ThreadingHTTPServer(("169.254.169.254", 80), H).serve_forever()
