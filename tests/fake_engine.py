"""Stands in for llama-server in the engine lifecycle tests: answers /v1/models with the -m path.
FAKE_ENGINE_DELAY waits before listening; FAKE_ENGINE_HANG_FILE stops answering once that file exists (the test decides when; no timing or counting)."""
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

args = sys.argv[1:]
model, port = args[args.index("-m") + 1], int(args[args.index("--port") + 1])
hang_file = os.environ.get("FAKE_ENGINE_HANG_FILE", "")
time.sleep(float(os.environ.get("FAKE_ENGINE_DELAY", "0")))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if hang_file and os.path.exists(hang_file):
            time.sleep(3600)
        body = json.dumps({"data": [{"id": model}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


ThreadingHTTPServer.daemon_threads = True
ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
