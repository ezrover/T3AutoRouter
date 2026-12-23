# Install and set up

## Requirements

- macOS, Linux or Windows with Python 3.9 or newer. Windows needs [one more step](#windows).
- [Claude Code](https://claude.com/claude-code) (`claude`), signed in.
- The `t3` command from T3 Code v0.1.14 or newer on your PATH. Check that `t3 thread start --help` shows `--option`, which passes the selected reasoning effort. Set `T3_ROUTER_T3` to the full CLI path if an older version takes precedence.
- For a portable build on macOS or Linux, install CMake, Ninja, curl and a C++ compiler. The resulting file includes a native CPU engine and Qwen3-Embedding-0.6B Q8.
- The small build needs either `llama-server` on PATH or an existing local OpenAI-compatible embedding endpoint.
- A Claude provider with ID `claudeAgent` or a matching `provider` entry in `routes.json`.

## 1. Build

```sh
git clone https://github.com/ezrover/T3AutoRouter
cd T3AutoRouter
bash setup.sh
```

The portable build writes `~/.local/bin/t3-router` for the build machine’s operating system and CPU. Allow about 1.3 GB for the CLI and extracted files, plus temporary compiler output. To use a separate engine, `bash build.sh` creates a small launcher. Both commands accept a destination path.

### Windows

Run `bash setup.sh` in Git Bash with Python available as `python3`. The launcher always runs that same Python by its full path, so run setup again after you move or reinstall Python. Setup uses the .NET Framework 4 compiler to install the Windows launcher beside the small Python package. The Windows version uses a separate engine.

Use the full path of `t3-router.exe` as the binary path below. Put `llama-server.exe` from a llama.cpp `vulkan` release in `%LOCALAPPDATA%\Programs\llama.cpp` and add that folder to your PATH.

## 2. Choose an embedding engine

The portable CLI extracts the model on first use. The small CLI downloads it if you use a local `llama-server`. Configure an external endpoint first to skip both the download and server startup.

```sh
# Optional, using your server's actual Qwen3-Embedding-0.6B ID
# ~/.local/bin/t3-router --router-engine http://127.0.0.1:1234/v1/embeddings MODEL_ID
# ~/.local/bin/t3-router --router-engine http://127.0.0.1:11434/v1/embeddings qwen3-embedding:0.6b
~/.local/bin/t3-router --router-check "rename the variable usr to user"
```

The portable default uses port 8770. The small launcher uses 8767. Use `--router-engine local` to switch back. Only loopback endpoints are accepted. Use 1,024-dimensional Qwen3-Embedding-0.6B with last-token pooling. Matching vector size alone does not establish equivalence. For authenticated endpoints set `T3_ROUTER_EMBED_KEY` in the environment. Restart the router chat after changing providers.

The check leaves the engine ready for T3 Code. Later commands reuse it. You can warm it up with `t3-router --router-engine start` and inspect it with `t3-router --router-engine status`. See [engine controls](usage.html#keep-one-engine-running).

## 3. Add it to T3 Code

### Option A: Local ACP provider (Recommended)

1. In T3 Code, open **Settings**, then **Providers**, and add an **ACP Registry** provider instance named `Auto Router`.
2. Set **ACP source** to **Local command**.
3. Set **Executable override** to the full path of `~/.local/bin/t3-router-acp` (on Windows, `t3-router-acp.exe`).

This shows a single **Auto Router** entry in T3 Code's model picker without Claude model names, does not require Claude Code, and discovers all of your enabled T3 Code providers automatically. Use it from a **Full access** thread (the router refuses lower permission modes unless `T3_ROUTER_ALLOW_ANY_MODE=1` is set).

### Option B: Legacy Claude provider wrapper

1. In T3 Code, open Settings, then Providers, and add a Claude provider instance named `T3 Router`.
2. Set its binary path to the full path of `~/.local/bin/t3-router`.

## 4. Send a first task

Start a thread in your project with **Auto Router** (or the legacy `T3 Router` provider with Haiku 5.5 at low effort in **Full access**) and type your task. The reply names the new thread, its model and the reason.

## Update

To load a replacement engine binary or model, run `t3-router --router-engine stop` before updating. Otherwise the existing compatible server keeps running.

```sh
bash setup.sh  # or bash build.sh for a small Unix launcher
```

Restart any open router chat. A running session keeps the build it started with.

## Remove

1. Remove the `T3 Router` provider in Settings, Providers.
2. Run `t3-router --router-engine stop` for each local port and cache you used. Independently launched servers stay running.
3. To remove the launcher, downloaded models and chat records from the default locations, run the following in Bash or Git Bash.
   ```sh
   rm -f ~/.local/bin/t3-router ~/.local/bin/t3-router.exe
   rm -rf ~/.cache/t3-router ~/.agent-harness/t3-router
   ```
