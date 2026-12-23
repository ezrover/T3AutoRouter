"""UserPromptSubmit: route the message, start one thread, and block the model with the result."""
import hashlib, json, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "t3-router"))
sys.dont_write_bytecode = True


def respond(text, **detail):
    # Stopping the turn runs no model and avoids Claude Code's "UserPromptSubmit operation blocked by hook" banner.
    print(json.dumps({"continue": False, "stopReason": text}))
    try:
        t3route.event("hook_reply", reply=text, **detail)
    except Exception:
        pass  # the log is a record, never a reason to fail the hook


def main():
    event = json.load(sys.stdin.buffer)
    prompt = t3route.strip_notice(event.get("prompt", ""))
    t3route.event("hook_call", prompt=prompt, permission_mode=event.get("permission_mode"), project=event.get("cwd"),
                  session=hashlib.sha256(str(event.get("session_id")).encode()).hexdigest()[:16])
    # A CLI-started thread runs with the project's default mode, so only route
    # from a thread that already has Full access.
    if event.get("permission_mode") != "bypassPermissions":
        return respond("Nothing was started. The router starts threads with your project's default "
                       "permission mode, so it only runs from a Full access thread.")
    engine.CACHE.mkdir(parents=True, exist_ok=True)
    if not event.get("session_id"):
        return respond("Nothing was started. T3 did not provide a session ID.")
    session = hashlib.sha256(event["session_id"].encode()).hexdigest()[:16]
    state = engine.CACHE / f"session-{session}.json"
    # The OS releases this lock if the hook is interrupted. Keep the lock file
    # so concurrent processes always lock the same inode.
    with state.with_suffix(".lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return respond("Nothing was started for this message. This chat is busy. Check the sidebar.")
        route(prompt, state, event.get("cwd") or os.getcwd())


def route(prompt, state, project):
    prompt, new = re.subn(r"^!new(?:\s+|$)", "", prompt)
    if state.exists() and not new:
        try:
            thread = json.loads(state.read_bytes())["thread"]
            if not isinstance(thread, str) or not thread.strip():
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return respond("The previous launch could not be confirmed. Check the sidebar before using !new.")
        return respond(f"This chat already started a thread: {thread}. Continue there, "
                       "or begin a message with !new to start another.")
    try:
        decision = t3route.decide(prompt)
    except ValueError as error:
        return respond(f"Nothing was started. {error}.")
    # A timeout can happen after T3 has accepted the task.
    with engine.atomic_output(state) as temp:
        temp.write_text('{"pending":true}')
    try:
        thread = t3route.launch(decision, project)
    except Exception as error:
        return respond(f"Check the sidebar before retrying with !new. {t3route.describe(decision)}\nT3 error: {error}")
    try:
        with engine.atomic_output(state) as temp:
            temp.write_text(json.dumps({"thread": thread}))
    except OSError:
        return respond(f"Started thread {thread}. The router could not save the thread ID. Continue there.")
    respond(f"Started thread {thread} with {t3route.describe(decision)}", thread=thread)


if __name__ == "__main__":
    try:
        import engine, t3route
    except Exception as error:
        respond(f"Nothing was started. The router could not load ({type(error).__name__}). "
                "Check routes.json and rebuild the router.")
    else:
        try:
            main()
        except Exception as error:
            respond(f"Router error ({type(error).__name__}). Check the sidebar before retrying.")
