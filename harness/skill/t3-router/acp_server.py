"""Native Local ACP (Agent Client Protocol) server for T3AutoRouter.

Speaks newline-delimited JSON-RPC 2.0 over stdio so T3 Code can add T3AutoRouter
as a provider-agnostic Local ACP command (ACP Registry -> Local command) instead
of wrapping Claude Code. Advertises a single "Auto Router" model so T3 Code's
model picker shows only "Auto Router" with no Claude model names in front of it.
"""
import hashlib
import io
import json
import os
import re
import sys
import threading
import uuid

import engine
import t3route

VERSION = "1.0.0"
AUTO_MODEL_ID = "auto"
AUTO_MODEL_NAME = "Auto Router"
AUTO_MODEL_DESCRIPTION = (
    "Automatically picks the best available model across your enabled T3 Code providers."
)


def _model_config_options(protocol_version=2):
    id_key = "configId" if protocol_version >= 2 else "id"
    return [
        {
            id_key: "model",
            "name": "Model",
            "category": "model",
            "type": "select",
            "currentValue": AUTO_MODEL_ID,
            "options": [
                {
                    "value": AUTO_MODEL_ID,
                    "name": AUTO_MODEL_NAME,
                    "description": AUTO_MODEL_DESCRIPTION,
                }
            ],
        }
    ]


def _extract_prompt_text(prompt_blocks):
    """Extract plain text from an ACP prompt payload (list of ContentBlocks or str)."""
    if isinstance(prompt_blocks, str):
        return prompt_blocks, False
    if not isinstance(prompt_blocks, list):
        return "", False
    parts = []
    has_non_text = False
    for block in prompt_blocks:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict):
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                parts.append(block["text"])
            elif block.get("type") == "resource" and isinstance(block.get("resource"), dict):
                res = block["resource"]
                if isinstance(res.get("text"), str):
                    parts.append(res["text"])
                else:
                    has_non_text = True
            else:
                has_non_text = True
    return "\n".join(parts), has_non_text


def _lock_file(handle):
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_file(handle):
    if os.name == "nt":
        import msvcrt
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
    else:
        import fcntl
        try:
            fcntl.flock(handle, fcntl.LOCK_UN)
        except OSError:
            pass


def _utf8_stream(stream, is_output=False):
    buf = getattr(stream, "buffer", None)
    if buf is None:
        return stream
    if is_output:
        return io.TextIOWrapper(buf, encoding="utf-8", errors="replace", write_through=True, newline="\n")
    return io.TextIOWrapper(buf, encoding="utf-8", errors="replace")


class AcpServer:
    """Minimal ACP v1/v2 JSON-RPC 2.0 server over newline-delimited UTF-8 stdio."""

    def __init__(self, stdin=None, stdout=None):
        self.stdin = stdin if stdin is not None else _utf8_stream(sys.stdin, is_output=False)
        self.stdout = stdout if stdout is not None else _utf8_stream(sys.stdout, is_output=True)
        self.protocol_version = 2
        self.sessions = {}
        self._write_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._cancel_events = {}
        self._workers = []

    def send(self, payload):
        line = json.dumps(payload, separators=(",", ":")) + "\n"
        with self._write_lock:
            self.stdout.write(line)
            self.stdout.flush()

    def send_result(self, req_id, result):
        self.send({"jsonrpc": "2.0", "id": req_id, "result": result})

    def send_error(self, req_id, code, message, data=None):
        err = {"code": code, "message": message}
        if data is not None:
            err["data"] = data
        self.send({"jsonrpc": "2.0", "id": req_id, "error": err})

    def send_update(self, session_id, text):
        update = {
            "sessionUpdate": "agent_message_chunk",
            "content": {"type": "text", "text": text},
        }
        if self.protocol_version >= 2:
            update["messageId"] = f"msg-{uuid.uuid4().hex[:12]}"
        self.send(
            {
                "jsonrpc": "2.0",
                "method": "session/update",
                "params": {"sessionId": session_id, "update": update},
            }
        )

    def send_idle(self, session_id, stop_reason="end_turn"):
        if self.protocol_version >= 2:
            self.send(
                {
                    "jsonrpc": "2.0",
                    "method": "session/update",
                    "params": {
                        "sessionId": session_id,
                        "update": {
                            "sessionUpdate": "state_update",
                            "state": "idle",
                            "stopReason": stop_reason,
                        },
                    },
                }
            )

    def _session_setup_payload(self, session_id=None):
        payload = {"configOptions": _model_config_options(self.protocol_version)}
        if session_id is not None:
            payload["sessionId"] = session_id
        if self.protocol_version < 2:
            payload["models"] = {
                "currentModelId": AUTO_MODEL_ID,
                "availableModels": [
                    {
                        "modelId": AUTO_MODEL_ID,
                        "name": AUTO_MODEL_NAME,
                        "description": AUTO_MODEL_DESCRIPTION,
                    }
                ],
            }
        return payload

    def _handle_initialize(self, params):
        requested = params.get("protocolVersion", 2) if isinstance(params, dict) else 2
        try:
            requested_int = int(requested)
        except (TypeError, ValueError):
            requested_int = 2
        self.protocol_version = 2 if requested_int >= 2 else 1
        if self.protocol_version >= 2:
            return {
                "protocolVersion": 2,
                "info": {"name": "t3-auto-router", "version": VERSION},
                "capabilities": {"session": {"delete": {}}},
                "authMethods": [],
            }
        return {
            "protocolVersion": 1,
            "agentInfo": {"name": "t3-auto-router", "version": VERSION},
            "agentCapabilities": {
                "loadSession": True,
                "sessionCapabilities": {"resume": {}, "delete": {}},
            },
            "authMethods": [],
        }

    def _handle_session_new(self, params):
        cwd = (params.get("cwd") if isinstance(params, dict) else None) or os.getcwd()
        session_id = f"router-{uuid.uuid4().hex[:16]}"
        with self._state_lock:
            self.sessions[session_id] = {"cwd": cwd, "mode": None}
        return self._session_setup_payload(session_id)

    def _handle_session_resume(self, params):
        if not isinstance(params, dict) or not isinstance(params.get("sessionId"), str):
            raise _RpcError(-32602, "sessionId is required")
        session_id = params["sessionId"]
        with self._state_lock:
            prev = self.sessions.get(session_id, {})
            cwd = params.get("cwd") or prev.get("cwd") or os.getcwd()
            self.sessions[session_id] = {"cwd": cwd, "mode": prev.get("mode")}
        return self._session_setup_payload()

    def _handle_session_list(self, _params):
        with self._state_lock:
            items = [{"sessionId": sid, "cwd": meta["cwd"]} for sid, meta in self.sessions.items()]
        return {"sessions": items}

    def _handle_session_delete(self, params):
        if isinstance(params, dict) and isinstance(params.get("sessionId"), str):
            sid = params["sessionId"]
            with self._state_lock:
                self.sessions.pop(sid, None)
                events = self._cancel_events.pop(sid, ())
            for ev in events:
                ev.set()
        return {}

    def _handle_set_mode(self, params):
        if isinstance(params, dict) and isinstance(params.get("sessionId"), str):
            mode = params.get("modeId") or params.get("mode")
            with self._state_lock:
                sess = self.sessions.setdefault(params["sessionId"], {"cwd": os.getcwd(), "mode": None})
                if isinstance(mode, str):
                    sess["mode"] = mode
        return {}

    def _handle_set_config_option(self, params):
        if not isinstance(params, dict):
            raise _RpcError(-32602, "params must be an object")
        config_id = params.get("configId") or params.get("id")
        value = params.get("value")
        if config_id == "model" and value != AUTO_MODEL_ID:
            raise _RpcError(-32602, f"Unsupported model '{value}'; only '{AUTO_MODEL_ID}' is available.")
        return {"configOptions": _model_config_options(self.protocol_version)}

    def _check_full_access(self, session_id, caps):
        """Fail closed: refuse unless T3 Code confirms Full access (or T3_ROUTER_ALLOW_ANY_MODE=1)."""
        if os.environ.get("T3_ROUTER_ALLOW_ANY_MODE") == "1":
            return None
        mode = (caps or {}).get("runtime_mode")
        if not mode:
            with self._state_lock:
                mode = self.sessions.get(session_id, {}).get("mode")
        if mode not in ("full-access", "bypassPermissions"):
            return (
                "Nothing was started. The router starts threads with your project's default "
                "permission mode, so it only runs from a Full access thread."
            )
        return None

    def _route_prompt(self, session_id, prompt_text, cwd, cancel_event, has_non_text=False):
        cleaned = t3route.strip_notice(prompt_text)
        cleaned, is_new = re.subn(r"^!new(?:\s+|$)", "", cleaned)
        if not cleaned:
            return "Nothing was started. The message has no task.", "end_turn"

        # Read fresh capabilities on every launch so permission mode downgrades are never stale.
        caps = t3route.live_capabilities(force_refresh=True)
        denied = self._check_full_access(session_id, caps)
        if denied:
            return denied, "end_turn"

        if cancel_event.is_set():
            return None, "cancelled"

        engine.CACHE.mkdir(parents=True, exist_ok=True)
        session_key = hashlib.sha256(session_id.encode()).hexdigest()[:16]
        state = engine.CACHE / f"acp-session-{session_key}.json"
        lock_path = state.with_suffix(".lock")

        with lock_path.open("a+b") as lock:
            try:
                _lock_file(lock)
            except OSError:
                return "Nothing was started for this message. This chat is busy. Check the sidebar.", "end_turn"
            try:
                if state.exists() and not is_new:
                    try:
                        thread = json.loads(state.read_bytes())["thread"]
                        if not isinstance(thread, str) or not thread.strip():
                            raise ValueError
                    except (ValueError, KeyError, TypeError):
                        return (
                            "The previous launch could not be confirmed. "
                            "Check the sidebar before using !new."
                        ), "end_turn"
                    return (
                        f"This chat already started a thread: {thread}. Continue there, "
                        "or begin a message with !new to start another."
                    ), "end_turn"

                try:
                    decision = t3route.decide(cleaned, capabilities=caps)
                except ValueError as error:
                    return f"Nothing was started. {error}.", "end_turn"

                if cancel_event.is_set():
                    return None, "cancelled"

                with engine.atomic_output(state) as temp:
                    temp.write_text('{"pending":true}')

                try:
                    thread = t3route.launch(decision, cwd)
                except Exception as error:
                    return (
                        f"Check the sidebar before retrying with !new. "
                        f"{t3route.describe(decision)}\nT3 error: {error}"
                    ), "end_turn"

                try:
                    with engine.atomic_output(state) as temp:
                        temp.write_text(json.dumps({"thread": thread}))
                except OSError:
                    return (
                        f"Started thread {thread}. The router could not save the thread ID. "
                        "Continue there."
                    ), "end_turn"

                note = (
                    "\nNote: non-text attachments were not forwarded to the new thread."
                    if has_non_text
                    else ""
                )
                return f"Started thread {thread} with {t3route.describe(decision)}{note}", "end_turn"
            finally:
                _unlock_file(lock)

    def _run_prompt_request(self, req_id, has_id, params):
        try:
            if not isinstance(params, dict) or not isinstance(params.get("sessionId"), str):
                raise _RpcError(-32602, "sessionId is required")
            session_id = params["sessionId"]
            cancel_event = threading.Event()
            with self._state_lock:
                self._cancel_events.setdefault(session_id, set()).add(cancel_event)
                session = self.sessions.setdefault(session_id, {"cwd": os.getcwd(), "mode": None})
                cwd = params.get("cwd") or session["cwd"]
            try:
                prompt_text, has_non_text = _extract_prompt_text(params.get("prompt"))
                t3route.event(
                    "acp_prompt",
                    prompt=prompt_text,
                    project=cwd,
                    session=hashlib.sha256(session_id.encode()).hexdigest()[:16],
                )
                reply, stop_reason = self._route_prompt(
                    session_id, prompt_text, cwd, cancel_event, has_non_text=has_non_text
                )
                t3route.event("acp_reply", reply=reply, stop_reason=stop_reason)
                if reply:
                    self.send_update(session_id, reply)
                self.send_idle(session_id, stop_reason=stop_reason)
                if has_id:
                    self.send_result(req_id, {"stopReason": stop_reason})
            finally:
                with self._state_lock:
                    active = self._cancel_events.get(session_id)
                    if active is not None:
                        active.discard(cancel_event)
                        if not active:
                            self._cancel_events.pop(session_id, None)
        except _RpcError as error:
            if has_id:
                self.send_error(req_id, error.code, error.message)
        except Exception as error:
            t3route.event("acp_error", method="session/prompt", error=f"{type(error).__name__}: {error}")
            if has_id:
                self.send_error(req_id, -32603, f"Internal error: {error}")

    def handle_message(self, raw_line, *, async_prompt=False):
        raw_line = raw_line.strip()
        if not raw_line:
            return
        try:
            msg = json.loads(raw_line)
        except ValueError as error:
            self.send_error(None, -32700, f"Parse error: {error}")
            return
        if not isinstance(msg, dict) or not isinstance(msg.get("method"), str):
            req_id = msg.get("id") if isinstance(msg, dict) else None
            if req_id is not None:
                self.send_error(req_id, -32600, "Invalid Request")
            return

        method = msg["method"]
        params = msg.get("params")
        has_id = "id" in msg and msg["id"] is not None
        req_id = msg.get("id")

        if method == "session/cancel":
            if isinstance(params, dict) and isinstance(params.get("sessionId"), str):
                with self._state_lock:
                    events = tuple(self._cancel_events.get(params["sessionId"], ()))
                for ev in events:
                    ev.set()
            return

        if method == "session/prompt":
            if async_prompt:
                worker = threading.Thread(
                    target=self._run_prompt_request,
                    args=(req_id, has_id, params if params is not None else {}),
                    daemon=True,
                )
                self._workers.append(worker)
                worker.start()
            else:
                self._run_prompt_request(req_id, has_id, params if params is not None else {})
            return

        handlers = {
            "initialize": self._handle_initialize,
            "authenticate": lambda _p: {},
            "auth/login": lambda _p: {},
            "auth/logout": lambda _p: {},
            "logout": lambda _p: {},
            "session/new": self._handle_session_new,
            "session/resume": self._handle_session_resume,
            "session/load": self._handle_session_resume,
            "session/list": self._handle_session_list,
            "session/delete": self._handle_session_delete,
            "session/close": self._handle_session_delete,
            "session/set_config_option": self._handle_set_config_option,
            "session/set_model": lambda _p: {},
            "session/set_mode": self._handle_set_mode,
        }

        handler = handlers.get(method)
        if handler is None:
            if has_id:
                self.send_error(req_id, -32601, f"Method not found: {method}")
            return

        try:
            result = handler(params if params is not None else {})
        except _RpcError as error:
            if has_id:
                self.send_error(req_id, error.code, error.message)
        except Exception as error:
            t3route.event("acp_error", method=method, error=f"{type(error).__name__}: {error}")
            if has_id:
                self.send_error(req_id, -32603, f"Internal error: {error}")
        else:
            if has_id:
                self.send_result(req_id, result)

    def serve(self):
        for line in self.stdin:
            self.handle_message(line, async_prompt=True)
        for worker in self._workers:
            worker.join()


class _RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def serve(stdin=None, stdout=None):
    AcpServer(stdin=stdin, stdout=stdout).serve()


if __name__ == "__main__":
    serve()
