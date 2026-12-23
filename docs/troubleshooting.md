# Troubleshooting

| What you see | What to do |
|---|---|
| "it only runs from a Full access thread" | Switch the router chat to Full access and send again. |
| "This chat already started a thread" | Continue in that thread, or begin your message with `!new`. |
| "classifier unavailable" in the reason | Check that `llama-server` is installed and read `~/.cache/t3-router/llama-server.log`. The router uses `standard` meanwhile. |
| "T3 error" or "could not be confirmed" | Look for the thread in the sidebar. If it is missing, check that the project is in T3 Code and retry with `!new`. |
| "This chat is busy" | Wait for the first message to finish. Send the other task with `!new` if you still need a separate thread. |
| "'claude' is not installed or not on PATH" | Install Claude Code, or add it to the PATH that T3 Code uses. |
| A model answered in the router chat | The hook did not run. Pick another model for that task and rebuild with `bash build.sh`. |
| Port 8770, 8767, 8768 or 8769 is in use | Check `t3-router --router-engine status`. If another model owns the port, select a free `T3_ROUTER_PORT`. |
| The first message is slow | Run `t3-router --router-engine start` once to load the model before opening a chat. |
| "the engine is still starting" | The model is still downloading or loading in the background. Check `t3-router --router-engine status` and `llama-server.log`. Messages use `standard` until it is ready. |
| "serves a different model" | Another server, or a router engine for another model file, owns the port. Run `t3-router --router-engine stop` if the router started it, or select a free `T3_ROUTER_PORT`. |
| "Its router helper exited without stopping it" | End the process the message names. The router never ends a process it no longer owns. |
| An unmanaged server is running | The router can reuse a compatible server from an older build or another application. Stop it at its source if you want the router to manage the next launch. |
| The engine stays in memory | Run `t3-router --router-engine stop` with the same cache and port. A later automatic request starts it again. |
