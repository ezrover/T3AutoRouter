"""Engine lifecycle with real helper processes and a stand-in server on an unused port."""
import json
import os
import signal
import socket
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
import t3route

FAKE = Path(__file__).with_name("fake_engine.py")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def eventually(condition, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(.1)
    return False


class Engine(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # a Windows engine may release its log late
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name)
        self.model = self.cache / "models" / "router.gguf"
        self.model.parent.mkdir()
        self.model.write_bytes(b"gguf")
        self.env = dict(T3_ROUTER_CACHE=str(self.cache), T3_ROUTER_PORT=str(free_port()),
                        T3_ROUTER_MODEL_FILE=str(self.model), T3_ROUTER_SERVER=str(FAKE),
                        T3_ROUTER_EMBED_URL="local")
        for patcher in (patch.dict(os.environ, self.env), patch.object(t3route, "CACHE", self.cache)):
            patcher.start()
            self.addCleanup(patcher.stop)
        t3route.model_size.cache_clear()
        self.addCleanup(t3route.model_size.cache_clear)
        self.addCleanup(self.stop_quietly)

    def stop_quietly(self):
        try:
            t3route.engine_command("stop")
        except Exception:
            pass

    def kill(self, pid, sig):
        try:
            os.kill(pid, sig)
        except OSError:
            pass

    def test_start_reuse_and_stop(self):
        self.assertTrue(t3route.engine_command("start").startswith("Engine ready"))
        self.assertTrue(t3route.engine_command("status").startswith("Already running"))
        record = t3route.read_state()
        self.assertIsInstance(record["pid"], int)
        self.assertTrue(t3route.engine_command("stop").startswith("Stopped router"))
        self.assertEqual(t3route.server_state(), "none")
        self.assertFalse(t3route.engine_path("json").exists())
        self.assertTrue(t3route.engine_command("stop").startswith("No router-managed"))

    def test_killed_helper_does_not_leave_an_unstoppable_engine(self):
        t3route.engine_command("start")
        record = t3route.read_state()
        self.kill(record["helper"], getattr(signal, "SIGKILL", signal.SIGTERM))
        self.assertTrue(eventually(lambda: not t3route.managed()))
        if sys.platform == "darwin":  # no parent-death signal: the leftover engine is reported, not signalled
            self.addCleanup(self.kill, record["pid"], signal.SIGKILL)
            self.assertIn(f"end process {record['pid']}", t3route.engine_command("stop"))
            return
        self.assertTrue(eventually(lambda: t3route.server_state() == "none"), "engine outlived its helper")
        self.assertTrue(t3route.engine_command("start").startswith("Engine ready"))
        self.assertNotEqual(t3route.read_state()["token"], record["token"])

    @unittest.skipIf(os.name == "nt", "POSIX signal handling")
    def test_terminated_helper_cleans_up(self):
        t3route.engine_command("start")
        record = t3route.read_state()
        self.kill(record["helper"], signal.SIGTERM)
        self.assertTrue(eventually(lambda: not t3route.engine_path("json").exists()))
        self.assertEqual(t3route.server_state(), "none")

    def test_engine_that_stops_answering_is_replaced(self):
        hang = self.cache / "hang"
        with patch.dict(os.environ, FAKE_ENGINE_HANG_FILE=str(hang), T3_ROUTER_HEALTH_INTERVAL="0.3"):
            self.assertTrue(t3route.engine_command("start").startswith("Engine ready"))
            first = t3route.read_state()["token"]
            time.sleep(1.5)  # several health intervals: the helper must have seen it answer before it can see it stop
            hang.touch()
            self.assertTrue(eventually(lambda: not t3route.managed(), 20), "hung engine was kept")
        self.assertTrue(t3route.engine_command("start").startswith("Engine ready"))
        self.assertNotEqual(t3route.read_state()["token"], first)

    def test_engine_that_never_answers_is_ended(self):
        with patch.dict(os.environ, FAKE_ENGINE_DELAY="60", T3_ROUTER_STARTUP_LIMIT="1",
                        T3_ROUTER_HEALTH_INTERVAL="0.3"):
            with self.assertRaisesRegex(RuntimeError, "exited during startup"):
                t3route.engine_command("start", wait=20)
        self.assertFalse(t3route.managed())

    def test_stop_during_startup(self):
        with patch.dict(os.environ, FAKE_ENGINE_DELAY="5"):
            t3route.spawn_helper()
            self.assertTrue(eventually(t3route.managed))
            self.assertTrue(t3route.engine_command("stop").startswith("Stopped router"))
        self.assertFalse(list(self.cache.glob("*.stop")))

    def test_a_different_model_on_the_port_is_reported(self):
        class Other(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"data": [{"id": str(self.server.model)}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", t3route.port()), Other)
        server.model = self.cache / "elsewhere" / self.model.name  # same file name, other model
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.assertIn("serves a different model", t3route.engine_command("status"))
        with self.assertRaisesRegex(RuntimeError, "different model"):
            t3route.engine_command("start")
        server.model = self.model
        self.assertTrue(t3route.engine_command("status").startswith("Reusing unmanaged"))

    def test_an_error_reply_on_the_port_is_another_server(self):
        class Refuse(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", t3route.port()), Refuse)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.assertIn("serves a different model", t3route.engine_command("status"))
        with self.assertRaisesRegex(RuntimeError, "different model"):
            t3route.engine_command("start")

    def test_stop_follows_a_new_helper_that_replaced_a_stale_record(self):
        old, new = "a" * 32, "b" * 32
        t3route.write_state(token=old, helper=0, pid=None)  # left behind by a helper that was killed
        seen = []

        def helper():
            with t3route.engine_lock("owner", timeout=5) as held:
                self.assertTrue(held)
                time.sleep(.5)  # the new helper takes the lock before it rewrites the record
                t3route.write_state(token=new, helper=0, pid=None)
                seen.append(eventually(lambda: t3route.engine_path(new + ".stop").exists(), 10))

        thread = threading.Thread(target=helper)
        thread.start()
        self.addCleanup(thread.join)
        time.sleep(.2)
        self.assertTrue(t3route.engine_command("stop").startswith("Stopped router"))
        thread.join()
        self.assertEqual(seen, [True], "the new helper never received its stop request")

    def test_waiting_for_another_command_is_bounded(self):
        with t3route.engine_lock("command") as held:
            self.assertTrue(held)
            began = time.monotonic()
            with self.assertRaisesRegex(TimeoutError, "still running"):
                t3route.engine_command("start", wait=1)
            self.assertLess(time.monotonic() - began, 5)
        with t3route.engine_lock("command") as again:
            self.assertTrue(again, "lock still held after release")

    def test_hook_waits_less_than_its_timeout(self):
        hooks = json.loads((ROOT / "harness/hooks/hooks.json").read_text())
        limit = hooks["hooks"]["UserPromptSubmit"][0]["hooks"][0]["timeout"]
        self.assertLess(t3route.HOOK_ENGINE_WAIT + t3route.EMBED_TIMEOUT + 5, limit)


class Download(unittest.TestCase):
    def test_stopped_download_leaves_no_partial_file(self):
        class Stream:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, size):
                return b"x" * 10

        with tempfile.TemporaryDirectory() as tmp, patch.object(t3route, "CACHE", Path(tmp)), \
                patch.dict(os.environ, T3_ROUTER_MODEL="4B", T3_ROUTER_MODEL_FILE=""), \
                patch.object(t3route.urllib.request, "urlopen", return_value=Stream()) as opened:
            t3route.model_size.cache_clear()
            try:
                stop = Path(tmp) / "x.stop"
                stop.touch()
                with self.assertRaises(t3route.Stopped):
                    t3route.fetch_model(stop)
                # A stalled read must end well inside stop's 25 seconds, or stop reports a failure.
                self.assertLessEqual(opened.call_args.kwargs["timeout"], 10)
                self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()),
                                 ["Qwen3-Embedding-4B-Q8_0.gguf.lock", "x.stop"])
            finally:
                t3route.model_size.cache_clear()


class HttpStatus(unittest.TestCase):
    def state(self, status, body=b""):
        class Reply(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", free_port()), Reply)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with patch.object(t3route, "base", return_value=f"http://127.0.0.1:{server.server_port}"):
            return t3route.server_state()

    def raw(self, payload):
        """A listener that sends bytes that are not a complete HTTP reply, then closes."""
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(5)
        self.addCleanup(listener.close)

        def serve():
            while True:
                try:
                    peer, _ = listener.accept()
                except OSError:
                    return
                with peer:
                    peer.recv(4096)
                    peer.sendall(payload)

        threading.Thread(target=serve, daemon=True).start()
        with patch.object(t3route, "base", return_value=f"http://127.0.0.1:{listener.getsockname()[1]}"):
            return t3route.server_state()

    def test_another_program_answering_an_error_is_foreign(self):
        self.assertEqual(self.state(404), "foreign")

    def test_a_loading_engine_is_not_foreign(self):
        self.assertEqual(self.state(503, b'{"error":{"message":"Loading model","code":503}}'), "none")

    def test_another_program_answering_503_is_foreign(self):
        self.assertEqual(self.state(503), "foreign")

    def test_a_program_that_does_not_speak_http_is_foreign(self):
        self.assertEqual(self.raw(b"SSH-2.0-OpenSSH_9.6\r\n"), "foreign")

    def test_a_reply_cut_short_is_foreign(self):
        self.assertEqual(self.raw(b"HTTP/1.1 200 OK\r\nContent-Length: 500\r\n\r\n{"), "foreign")


class SameModel(unittest.TestCase):
    def test_custom_models_match_by_path_when_the_server_reports_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "a" / "router.gguf"
            with patch.dict(os.environ, T3_ROUTER_MODEL_FILE=str(model)):
                t3route.model_size.cache_clear()
                try:
                    self.assertTrue(t3route.same_model(str(model)))
                    self.assertTrue(t3route.same_model("router.gguf"))
                    self.assertFalse(t3route.same_model(str(Path(tmp) / "b" / "router.gguf")))
                finally:
                    t3route.model_size.cache_clear()

    def test_a_symbolic_link_names_the_same_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real"
            real.mkdir()
            (real / "router.gguf").write_bytes(b"gguf")
            link = Path(tmp) / "link"
            try:
                link.symlink_to(real, target_is_directory=True)
            except OSError:
                self.skipTest("symbolic links need extra rights here")
            for configured, served in ((link, real), (real, link)):
                with patch.dict(os.environ, T3_ROUTER_MODEL_FILE=str(configured / "router.gguf")):
                    t3route.model_size.cache_clear()
                    try:
                        self.assertTrue(t3route.same_model(str(served / "router.gguf")))
                    finally:
                        t3route.model_size.cache_clear()


if __name__ == "__main__":
    unittest.main()
