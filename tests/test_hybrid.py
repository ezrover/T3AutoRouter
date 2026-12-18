import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
import t3route


class Hybrid(unittest.TestCase):
    def test_stop_ignores_stale_pid_even_when_it_is_the_calling_process(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(t3route, "CACHE", Path(tmp)):
            t3route.engine_path("json").write_text(json.dumps({"pid":os.getpid(), "token":"a"*32}))
            self.assertIn("No router-managed", t3route.engine_command("stop"))
            self.assertFalse(list(Path(tmp).glob("*.stop")))

    def test_external_start_never_launches_a_server(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(t3route, "CACHE", Path(tmp)), \
                patch.dict(os.environ, T3_ROUTER_EMBED_URL="http://localhost:1234/v1/embeddings",
                           T3_ROUTER_EMBED_MODEL="qwen"), patch.object(t3route, "start_server") as start:
            self.assertIn("External", t3route.engine_command("start"))
            self.assertIn("External", t3route.engine_command("status"))
            self.assertIn("No router-managed", t3route.engine_command("stop"))
            start.assert_not_called()

    def test_length_can_change_the_winner_and_bad_vectors_are_rejected(self):
        head = {"models": ["claude-sonnet-4-6", "claude-opus-4-6"],
                "weights": [[1, 0], [0, 1]], "bias": [2, 0]}
        self.assertEqual(t3route.hybrid_choice(head, [1], "x")[0], "standard")
        self.assertEqual(t3route.hybrid_choice(head, [1], "x"*100)[0], "hard")
        with self.assertRaisesRegex(ValueError, "1024"):
            t3route.hybrid_choice(head, [1, 0], "x")

    def test_external_embedding_uses_only_the_selected_endpoint(self):
        calls = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                calls.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"data":[{"embedding":[1]+[0]*1023}]}).encode())
            def log_message(self, *args):
                pass
        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory() as tmp:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with patch.object(t3route, "CACHE", Path(tmp)), patch.dict(os.environ,
                        T3_ROUTER_EMBED_URL=f"http://127.0.0.1:{server.server_port}/v1/embeddings",
                        T3_ROUTER_EMBED_MODEL="qwen3-embedding:0.6b"), \
                        patch.object(t3route.subprocess, "Popen", side_effect=AssertionError), \
                        patch.object(t3route.urllib.request, "urlretrieve", side_effect=AssertionError):
                    result = t3route.decide("Stop data loss", strict=True)
                    self.assertEqual(result["model"], "claude-opus-5-5")
                    self.assertEqual(calls, [("/v1/embeddings", {"model":"qwen3-embedding:0.6b",
                                                                "input":t3route.PREFIX+"Stop data loss"})])
            finally:
                server.shutdown()
                worker.join()

    def test_remote_endpoint_rejected_before_sending(self):
        with patch.dict(os.environ, T3_ROUTER_EMBED_URL="https://example.com/v1/embeddings",
                        T3_ROUTER_EMBED_MODEL="qwen"):
            with self.assertRaisesRegex(ValueError, "loopback"):
                t3route.decide("check this", strict=True)

    def test_small_edit_reaches_haiku_but_never_past_the_risk_floor_or_a_failure(self):
        head = {"hybrid": "claude-opus-4-6", "scores": {}}
        with patch.object(t3route, "classify", return_value=("hard", head)):
            with patch.object(t3route, "small_edit", return_value=True):
                route = t3route._decide("Fix a typo in the README", False, {})
                self.assertEqual((route["tier"], route["model"]), ("trivial", "claude-haiku-5-5"))
                self.assertEqual(t3route._decide("Fix data loss in the README", False, {})["tier"], "hard")
                self.assertEqual(t3route._decide("!opus Fix a typo", False, {})["model"], "claude-opus-5-5")
            with patch.object(t3route, "small_edit", return_value=False):
                self.assertEqual(t3route._decide("Fix a typo in the README", False, {})["tier"], "hard")
            with patch.object(t3route, "small_edit", side_effect=OSError("no engine")):
                trace = {}
                self.assertEqual(t3route._decide("Fix a typo in the README", False, trace)["tier"], "hard")
                self.assertIn("small_edit_error", trace)

    def test_small_edit_gives_no_vote_on_a_prompt_longer_than_anything_it_was_fitted_on(self):
        model = {"mean": [0.0], "weights": [[0.0], [0.0], [0.0], [1.0]], "examples": [["fix typo", [0.0]], ["rename x", [0.0]]]}
        with patch.object(t3route, "trained_model", return_value=model), patch.object(t3route, "embed", return_value=[-1.0]):
            self.assertFalse(t3route.small_edit("x" * 9))  # longer than the longest example
            self.assertTrue(t3route.small_edit("x" * 8))

    def test_codex_slot_requires_opt_in_and_obeys_risk(self):
        scores = {"hybrid":"claude-sonnet-4-6", "scores":{"gpt-5.4":1, "claude-sonnet-4-6":0}}
        with patch.object(t3route, "classify", return_value=("standard", scores)), \
                patch.dict(os.environ, T3_ROUTER_CODEX_MODEL=""):
            self.assertEqual(t3route.decide("Fix tests")["model"], "claude-sonnet-5-5")
            os.environ["T3_ROUTER_CODEX_MODEL"] = "gpt-6.3-astra"
            route = t3route.decide("Fix tests")
            self.assertEqual(route["model"], "gpt-6.3-astra")
            self.assertEqual(t3route.decide("Fix data loss")["tier"], "hard")
            with patch.object(t3route, "record_use"), patch.object(t3route.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = '{"threadId":"ok"}'
                t3route.launch(route, ".")
                self.assertIn("reasoningEffort=medium", run.call_args.args[0])
                self.assertIn("codex", run.call_args.args[0])
