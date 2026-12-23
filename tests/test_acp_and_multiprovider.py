"""Tests for native Local ACP server (acp_server.py) and live multi-provider discovery."""
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
os.environ.setdefault("T3_ROUTER_CACHE", tempfile.mkdtemp(prefix="t3-router-acp-tests-"))
import acp_server
import engine
import t3route


SAMPLE_CAPABILITIES = {
    "runtimeMode": "full-access",
    "providers": [
        {
            "providerInstanceId": "codex",
            "driverKind": "codex",
            "displayName": "Codex",
            "models": [
                {
                    "id": "gpt-6.3-astra",
                    "options": [{"id": "reasoningEffort", "values": ["low", "medium", "high", "xhigh", "max"]}],
                }
            ],
            "canRunChildTask": True,
            "constraints": [],
        },
        {
            "providerInstanceId": "claudeAgent",
            "driverKind": "claudeAgent",
            "displayName": "Claude",
            "models": [
                {"id": "claude-haiku-5-5", "options": [{"id": "effort", "values": ["low", "medium", "high"]}]},
                {"id": "claude-sonnet-5-6", "options": [{"id": "effort", "values": ["low", "medium", "high", "max"]}]},
                {"id": "claude-opus-5-6", "options": [{"id": "effort", "values": ["low", "medium", "high", "max"]}]},
                {"id": "claude-fable-5-2", "options": [{"id": "effort", "values": ["low", "medium", "high", "max"]}]},
            ],
            "canRunChildTask": True,
            "constraints": [],
        },
        {
            "providerInstanceId": "antigravity",
            "driverKind": "antigravity",
            "displayName": "Antigravity",
            "models": [
                {
                    "id": "gemini-4-neon",
                    "options": [{"id": "thought_level", "values": ["low", "medium", "high", "xhigh"]}],
                }
            ],
            "canRunChildTask": True,
            "constraints": [],
        },
        {
            "providerInstanceId": "openrouter",
            "driverKind": "openrouter",
            "displayName": "OpenRouter",
            "models": [{"id": "openrouter/auto"}],
            "canRunChildTask": True,
            "constraints": [],
        },
        {
            "providerInstanceId": "claudeRouter",
            "driverKind": "claudeAgent",
            "displayName": "T3 Router",
            "models": [{"id": "claude-opus-5-6"}],
            "canRunChildTask": True,
            "constraints": [],
        },
        {
            "providerInstanceId": "claudeWork",
            "driverKind": "claudeAgent",
            "displayName": "Claude Work",
            "models": [{"id": "claude-opus-5-6"}],
            "canRunChildTask": True,
            "constraints": [],
        },
        {
            "providerInstanceId": "acp-auto-router",
            "driverKind": "acpRegistry",
            "displayName": "Auto Router",
            "models": [{"id": "auto"}],
            "canRunChildTask": True,
            "constraints": [],
        },
        {
            "providerInstanceId": "opencode",
            "driverKind": "opencode",
            "displayName": "OpenCode",
            "models": [],
            "canRunChildTask": False,
            "constraints": ["Provider instance is disabled."],
        },
    ],
}


def run_rpc(messages):
    stdin = io.StringIO("\n".join(json.dumps(m) for m in messages) + "\n")
    stdout = io.StringIO()
    acp_server.AcpServer(stdin=stdin, stdout=stdout).serve()
    return [json.loads(line) for line in stdout.getvalue().splitlines() if line.strip()]


class AcpServerTests(unittest.TestCase):
    def setUp(self):
        self.cache = Path(tempfile.mkdtemp())
        patcher = patch.object(engine, "CACHE", self.cache)
        patcher.start()
        self.addCleanup(patcher.stop)
        t3route.clear_capabilities_cache()

    def test_v2_initialize_and_single_auto_router_model_uses_configId(self):
        out = run_rpc([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 2}},
            {"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": "/workspace/demo"}},
        ])
        self.assertEqual(len(out), 2)
        init = out[0]["result"]
        self.assertEqual(init["protocolVersion"], 2)
        self.assertEqual(init["info"]["name"], "t3-auto-router")
        self.assertEqual(init["authMethods"], [])

        sess = out[1]["result"]
        self.assertTrue(sess["sessionId"].startswith("router-"))
        self.assertNotIn("models", sess)
        opts = sess["configOptions"]
        self.assertEqual(len(opts), 1)
        self.assertEqual(opts[0]["configId"], "model")
        self.assertNotIn("id", opts[0])
        self.assertEqual(opts[0]["category"], "model")
        self.assertEqual(opts[0]["currentValue"], "auto")
        self.assertEqual([o["value"] for o in opts[0]["options"]], ["auto"])
        self.assertEqual([o["name"] for o in opts[0]["options"]], ["Auto Router"])
        self.assertNotIn("claude", json.dumps(sess).lower())

    def test_v1_initialize_negotiates_down_and_supports_resume(self):
        out = run_rpc([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1}},
            {"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": "/workspace/demo"}},
        ])
        self.assertEqual(out[0]["result"]["protocolVersion"], 1)
        self.assertEqual(out[0]["result"]["agentInfo"]["name"], "t3-auto-router")
        self.assertTrue(out[0]["result"]["agentCapabilities"]["loadSession"])
        self.assertIn("resume", out[0]["result"]["agentCapabilities"]["sessionCapabilities"])
        self.assertEqual(out[1]["result"]["configOptions"][0]["id"], "model")
        self.assertEqual(out[1]["result"]["models"]["currentModelId"], "auto")

    def test_set_config_option_rejects_non_auto_model(self):
        out = run_rpc([
            {"jsonrpc": "2.0", "id": 1, "method": "session/set_config_option",
             "params": {"configId": "model", "value": "auto"}},
            {"jsonrpc": "2.0", "id": 2, "method": "session/set_config_option",
             "params": {"configId": "model", "value": "claude-opus-5-6"}},
        ])
        self.assertIn("result", out[0])
        self.assertEqual(out[0]["result"]["configOptions"][0]["configId"], "model")
        self.assertEqual(out[1]["error"]["code"], -32602)

    def test_v2_prompt_emits_messageId_and_idle_state_update(self):
        decision = {
            "tier": "hard",
            "model": "gpt-6.3-astra",
            "effort": "medium",
            "provider": "codex",
            "option": "reasoningEffort",
            "prompt": "Fix the race condition",
            "reason": "Qwen + prompt length, Codex preference",
        }
        stdin = io.StringIO()
        stdout = io.StringIO()
        server = acp_server.AcpServer(stdin=stdin, stdout=stdout)
        full_caps = {"models": {}, "by_driver": {}, "runtime_mode": "full-access"}
        with patch("t3route.live_capabilities", return_value=full_caps) as live, \
                patch("t3route.decide", return_value=decision) as decide, \
                patch("t3route.launch", side_effect=["thread-1", "thread-2"]) as launch:
            server.handle_message(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "session/new", "params": {"cwd": "/repo"}}))
            session_id = json.loads(stdout.getvalue().splitlines()[-1])["result"]["sessionId"]

            server.handle_message(json.dumps({
                "jsonrpc": "2.0", "id": 2, "method": "session/prompt",
                "params": {"sessionId": session_id, "prompt": [{"type": "text", "text": "Fix the race condition"}]},
            }))
            server.handle_message(json.dumps({
                "jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                "params": {"sessionId": session_id, "prompt": [{"type": "text", "text": "Another task"}]},
            }))
            server.handle_message(json.dumps({
                "jsonrpc": "2.0", "id": 4, "method": "session/prompt",
                "params": {"sessionId": session_id, "prompt": [{"type": "text", "text": "!new Another task"}]},
            }))

        frames = [json.loads(line) for line in stdout.getvalue().splitlines()]
        chunk_updates = [
            f["params"]["update"] for f in frames
            if f.get("method") == "session/update" and f["params"]["update"]["sessionUpdate"] == "agent_message_chunk"
        ]
        idle_updates = [
            f["params"]["update"] for f in frames
            if f.get("method") == "session/update" and f["params"]["update"]["sessionUpdate"] == "state_update"
        ]
        self.assertEqual(len(chunk_updates), 3)
        self.assertTrue(all(u.get("messageId") for u in chunk_updates))
        self.assertEqual(len(idle_updates), 3)
        self.assertTrue(all(u.get("state") == "idle" for u in idle_updates))
        self.assertIn("Started thread thread-1 with gpt-6.3-astra", chunk_updates[0]["content"]["text"])
        self.assertIn("already started a thread: thread-1", chunk_updates[1]["content"]["text"])
        self.assertIn("Started thread thread-2 with gpt-6.3-astra", chunk_updates[2]["content"]["text"])
        self.assertEqual(decide.call_count, 2)
        self.assertEqual(launch.call_count, 2)
        self.assertTrue(all(c.kwargs.get("force_refresh") is True for c in live.call_args_list))

    def test_t3_instruction_wrapper_anchored_and_preserves_inner_tags(self):
        wrapped = (
            "<t3_code_instructions>Never mention leaked secrets or take over production database here."
            "</t3_code_instructions>\n<user_request>\n!opus high Fix it\n</user_request>"
            "<runtime_info>running in T3 Code</runtime_info>"
            "<pull_request_linking>Link each PR you create, take over, or push to.</pull_request_linking>"
        )
        self.assertEqual(t3route.strip_notice(wrapped), "!opus high Fix it")
        d = t3route.decide(wrapped)
        self.assertEqual((d["model"], d["effort"], d["prompt"]), ("claude-opus-5-6", "high", "Fix it"))

        # Inner </user_request> inside wrapped user text must not truncate or drop risk words
        wrapped_inner = (
            "<t3_code_instructions>instructions</t3_code_instructions>"
            "<user_request>Fix parsing of </user_request> tags. There is data loss in the production database</user_request>"
        )
        with patch("t3route.classify", return_value=("standard", ["x"])):
            di = t3route.decide(wrapped_inner)
        self.assertEqual(di["tier"], "hard")
        self.assertIn("production database", di["prompt"])

        # Plain user prompt quoting <user_request>hi</user_request> must not be stripped
        plain = "Why does <user_request>hi</user_request> break the parser?"
        self.assertEqual(t3route.strip_notice(plain), plain)

    def test_fail_closed_full_access_check(self):
        for caps in (None, {"models": {}, "by_driver": {}, "runtime_mode": "approval-required"}, {"models": {}, "by_driver": {}, "runtime_mode": None}):
            with patch("t3route.live_capabilities", return_value=caps), patch("t3route.launch") as launch:
                out = run_rpc([
                    {"jsonrpc": "2.0", "id": 1, "method": "session/prompt", "params": {
                        "sessionId": "s-restricted",
                        "cwd": "/repo",
                        "prompt": [{"type": "text", "text": "Fix bug"}],
                    }},
                ])
            launch.assert_not_called()
            chunk = out[0]["params"]["update"]["content"]["text"]
            self.assertIn("only runs from a Full access thread", chunk)

    def test_concurrent_cancel_stops_launch_and_returns_cancelled(self):
        r_fd, w_fd = os.pipe()
        reader = os.fdopen(r_fd, "r", encoding="utf-8")
        writer = os.fdopen(w_fd, "w", encoding="utf-8")
        stdout = io.StringIO()
        started = threading.Event()
        release = threading.Event()

        def slow_decide(*_args, **_kwargs):
            started.set()
            release.wait(timeout=5)
            return {
                "tier": "standard", "model": "claude-sonnet-5-6", "effort": "medium",
                "provider": "claudeAgent", "option": "effort", "prompt": "Slow task", "reason": "ok",
            }

        full_caps = {"models": {}, "by_driver": {}, "runtime_mode": "full-access"}
        server = acp_server.AcpServer(stdin=reader, stdout=stdout)
        with patch("t3route.live_capabilities", return_value=full_caps), \
                patch("t3route.decide", side_effect=slow_decide), \
                patch("t3route.launch") as launch:
            t = threading.Thread(target=server.serve, daemon=True)
            t.start()
            writer.write(json.dumps({
                "jsonrpc": "2.0", "id": 1, "method": "session/prompt",
                "params": {"sessionId": "s-cancel", "cwd": "/repo", "prompt": [{"type": "text", "text": "Slow task"}]},
            }) + "\n")
            writer.flush()
            self.assertTrue(started.wait(timeout=5))
            writer.write(json.dumps({
                "jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": "s-cancel"},
            }) + "\n")
            writer.flush()
            writer.close()
            release.set()
            t.join(timeout=5)

        reader.close()
        launch.assert_not_called()
        frames = [json.loads(line) for line in stdout.getvalue().splitlines() if line.strip()]
        idle = [
            f["params"]["update"] for f in frames
            if f.get("method") == "session/update" and f["params"]["update"].get("sessionUpdate") == "state_update"
        ][0]
        self.assertEqual(idle["stopReason"], "cancelled")
        resp = [f for f in frames if f.get("id") == 1][0]
        self.assertEqual(resp["result"]["stopReason"], "cancelled")

    def test_error_handling_and_session_lifecycle(self):
        stdin = io.StringIO(
            "{not valid json}\n"
            + json.dumps({"jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": "s1"}}) + "\n"
            + json.dumps({"jsonrpc": "2.0", "id": 1, "method": "unknown/method", "params": {}}) + "\n"
            + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": "/repo"}}) + "\n"
            + json.dumps({"jsonrpc": "2.0", "id": 3, "method": "session/list", "params": {}}) + "\n"
        )
        stdout = io.StringIO()
        acp_server.AcpServer(stdin=stdin, stdout=stdout).serve()
        frames = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual(frames[0]["error"]["code"], -32700)
        self.assertEqual(frames[1]["error"]["code"], -32601)
        self.assertEqual(len(frames[3]["result"]["sessions"]), 1)

    def test_non_text_attachment_emits_note(self):
        decision = {
            "tier": "standard", "model": "claude-sonnet-5-6", "effort": "medium",
            "provider": "claudeAgent", "option": "effort", "prompt": "Check this", "reason": "ok",
        }
        full_caps = {"models": {}, "by_driver": {}, "runtime_mode": "full-access"}
        with patch("t3route.live_capabilities", return_value=full_caps), \
                patch("t3route.decide", return_value=decision), \
                patch("t3route.launch", return_value="thread-9"):
            out = run_rpc([
                {"jsonrpc": "2.0", "id": 1, "method": "session/prompt", "params": {
                    "sessionId": "s-attach",
                    "cwd": "/repo",
                    "prompt": [{"type": "text", "text": "Check this"}, {"type": "image", "data": "abc"}],
                }},
            ])
        update_text = out[0]["params"]["update"]["content"]["text"]
        self.assertIn("non-text attachments were not forwarded", update_text)
        self.assertEqual(out[1]["params"]["update"]["sessionUpdate"], "state_update")
        self.assertEqual(out[2]["result"]["stopReason"], "end_turn")


class MultiProviderTests(unittest.TestCase):
    def setUp(self):
        self.routes = json.loads(json.dumps(t3route.ROUTES))
        self.routes["cost_aware"] = False
        self.cache = Path(tempfile.mkdtemp())
        t3route.clear_capabilities_cache()
        for owner, target, value in ((t3route, "ROUTES", self.routes), (engine, "CACHE", self.cache)):
            patcher = patch.object(owner, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_parse_capabilities_unwraps_mcp_envelope_keeps_openrouter_and_prefers_canonical(self):
        enveloped = {"structuredContent": SAMPLE_CAPABILITIES, "content": [{"type": "text", "text": "{}"}]}
        caps = t3route._parse_capabilities(enveloped)
        self.assertEqual(caps["runtime_mode"], "full-access")
        self.assertEqual(caps["models"]["claude-opus-5-6"]["provider"], "claudeAgent")
        self.assertIn("openrouter/auto", caps["models"])
        self.assertIn("gpt-6.3-astra", caps["models"])
        self.assertIn("gemini-4-neon", caps["models"])
        self.assertNotIn("auto", caps["models"])
        self.assertNotIn("opencode", caps["by_driver"])

        # Empty models list still preserves runtime_mode so fail-closed check sees it
        no_models = {"runtimeMode": "approval-required", "providers": []}
        self.assertEqual(t3route._parse_capabilities(no_models)["runtime_mode"], "approval-required")

    def test_live_capabilities_caches_and_uses_devnull_stdin(self):
        enveloped = {"structuredContent": SAMPLE_CAPABILITIES}
        with patch.dict(os.environ, {"T3_ACP_MCP_NODE": "/fake/node"}, clear=False), \
                patch("t3route.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(enveloped)
            caps1 = t3route.live_capabilities()
            caps2 = t3route.live_capabilities()
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.kwargs.get("stdin"), t3route.subprocess.DEVNULL)
        self.assertEqual(caps1, caps2)
        self.assertIn("gpt-6.3-astra", caps1["models"])

    def test_falls_back_across_providers_when_claude_unavailable_but_preserves_risk_floor(self):
        no_claude = {
            "runtimeMode": "full-access",
            "providers": [p for p in SAMPLE_CAPABILITIES["providers"] if p["driverKind"] != "claudeAgent"],
        }
        caps = t3route._parse_capabilities(no_claude)
        with patch("t3route.classify", return_value=("hard", ["x"])):
            d = t3route.decide("Fix a complex bug", capabilities=caps)
            self.assertEqual(d["model"], "gemini-4-neon")
            self.assertEqual(d["provider"], "antigravity")
            self.assertIn("not available in enabled T3 providers", d["reason"])
            with self.assertRaisesRegex(ValueError, "no model is available"):
                t3route.decide("Fix production database data loss", capabilities=caps)
            self.routes["risk_floor_models"] = ["gpt-6.3-astra"]
            dr = t3route.decide("Fix production database data loss", capabilities=caps)
            self.assertEqual((dr["provider"], dr["model"]), ("codex", "gpt-6.3-astra"))

    def test_codex_slot_stays_opt_in_even_with_live_capabilities(self):
        caps = t3route._parse_capabilities(SAMPLE_CAPABILITIES)
        hybrid_detail = {"hybrid": "claude-sonnet-4-6", "scores": {"claude-sonnet-4-6": 0.1, "claude-opus-4-6": 0.2, "gpt-5.4": 0.9}}
        with patch.dict(os.environ, {}, clear=False), \
                patch("t3route.small_edit", return_value=False), \
                patch("t3route.classify", return_value=("standard", hybrid_detail)):
            os.environ.pop("T3_ROUTER_CODEX_MODEL", None)
            d = t3route.decide("Write a parser for the config format", capabilities=caps)
            self.assertEqual(d["model"], "claude-sonnet-5-6")
            os.environ["T3_ROUTER_CODEX_MODEL"] = "gpt-6.3-astra"
            d2 = t3route.decide("Write a parser for the config format", capabilities=caps)
            self.assertEqual((d2["provider"], d2["model"], d2["option"]), ("codex", "gpt-6.3-astra", "reasoningEffort"))

    def test_explicit_decision_provider_and_codex_max_effort_preserved(self):
        caps = t3route._parse_capabilities(SAMPLE_CAPABILITIES)
        dm = t3route.decide("!codex max Deep audit", capabilities=caps)
        self.assertEqual((dm["provider"], dm["model"], dm["effort"]), ("codex", "gpt-6.3-astra", "max"))
        d = {"model": "gpt-6.3-astra", "effort": "medium", "provider": "codex_work", "option": "reasoningEffort", "reason": "ok"}
        self.assertEqual(t3route.thread_args(d), ["--provider", "codex_work", "--model", "gpt-6.3-astra", "--option", "reasoningEffort=medium"])
        self.assertEqual(t3route.decision_json(d)["provider"], "codex_work")
        no_opt = {"model": "plain-model", "effort": "medium", "provider": "custom", "option": None, "reason": "ok"}
        self.assertEqual(t3route.thread_args(no_opt), ["--provider", "custom", "--model", "plain-model"])

    def test_t3_usage_limits_windows_and_zero_percent_exhaustion(self):
        self.routes["use_t3_limits"] = True
        self.routes["fallbacks"] = {"hard": [["gpt-6.3-astra", "medium"]]}
        # seven_day_opus=0 blocks Opus, NOT Sonnet; min_remaining_percent defaults to 0 so 0% is skipped
        opus_only_zero = {
            "accounts": [
                {"driver": "claudeAgent", "limits": {"windows": [
                    {"id": "seven_day", "remainingPercent": 80},
                    {"id": "seven_day_opus", "remainingPercent": 0},
                ]}},
                {"driver": "codex", "limits": {"windows": [{"id": "primary", "remainingPercent": 80}]}},
                {"driver": "broken", "limits": ["not-a-dict"]},
            ]
        }
        with patch("t3route.subprocess.run") as run, \
                patch("t3route.classify", return_value=("hard", ["x"])):
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(opus_only_zero)
            d = t3route.decide("Investigate flaky build")
        self.assertEqual(d["model"], "gpt-6.3-astra")
        self.assertIn("0% remaining", d["reason"])
        with patch("t3route.subprocess.run") as run, \
                patch("t3route.classify", return_value=("standard", ["x"])):
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(opus_only_zero)
            ds = t3route.decide("Add a unit test")
        self.assertEqual(ds["model"], "claude-sonnet-5-6")

        # Overall seven_day=0 blocks Fable too
        overall_zero = {
            "accounts": [
                {"driver": "claudeAgent", "limits": {"windows": [
                    {"id": "seven_day", "remainingPercent": 0},
                    {"id": "seven_day_fable", "remainingPercent": 90},
                ]}},
            ]
        }
        self.assertEqual(t3route._account_remaining_percent("claude-fable-5-2", "claudeAgent", overall_zero["accounts"][0]["limits"]["windows"] and {"seven_day": 0, "seven_day_fable": 90}), 0)


if __name__ == "__main__":
    unittest.main()
