# Using the router

## Send a task

In a `T3 Router` chat with Full access, type the task as you would anywhere. The router starts a thread in the same project and shows a notice with the thread id, the model, the effort and why.

No model answers in the router chat itself. Continue the work in the new thread.

## Keep one engine running

The first automatic task starts the local embedding engine. Later tasks reuse the loaded model across terminals and T3 Code chats. You can also warm it up before sending a task. Run these in a terminal.

| Command | Result |
|---|---|
| `t3-router --router-engine start` | Starts the local engine or reports that it is already running. |
| `t3-router --router-engine status` | Checks the current selection without starting a server or opening a thread. |
| `t3-router --router-engine stop` | Stops only the router-managed local engine on this port. A second stop does nothing. |

Closing a chat or terminal leaves the engine running. There is no idle timeout. After a stop, crash or reboot, the next automatic task starts it again. An explicit model override skips the engine.

Switching to an external endpoint leaves any warm local engine alone. You can still use `stop` to free its memory. In external mode, `start` and `status` report the selection. Use `t3-router --router-check "Fix the failing test"` to test the actual endpoint. Manage LM Studio, Ollama and other independently started servers in their own applications.

## Override the choice

Put one of these at the start of the message, optionally followed by an effort (`low`, `medium`, `high`, `xhigh`, `max`). Without an effort, `medium` is used.

| Override | Model |
|---|---|
| `!haiku` | Haiku 5.5 |
| `!sonnet` | Sonnet 5.5 |
| `!opus` | Opus 5.5 |
| `!fable` | Fable 5.2 |
| `!codex` / `!astra` | GPT-6.3 Astra (Codex) |
| `!gemini` | Gemini 4 Neon (efforts up to `xhigh`) |

```
!opus xhigh
Find why nightly exports sometimes contain duplicate rows.
```

## Start another thread

One router chat starts one thread. To start another, put `!new` on its own line or follow it with a space and the task. You can combine it with an override.

```
!new !sonnet low
Add a test for an empty export.
```

If two messages arrive together, the router handles one and asks you to check the sidebar for the other. If T3 times out or returns no thread ID, check the sidebar before retrying with `!new`. The thread may already exist.

## When does the router refuse a task?

- The chat is not in Full access. `t3 thread start` has no permission option and uses the project's default mode, so the router refuses anything lower.
- The message held no task.
- The router has no session ID to track which chat started the thread.

## Limits

Attachments are not passed on. Automatic routing picks Claude models only. Both the router chat and the new thread appear in the sidebar.
