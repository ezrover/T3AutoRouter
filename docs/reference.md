# Technical reference

## Command line

| Installed CLI | Behavior |
|---|---|
| `t3-router --router-engine start` | Warm up local inference once. Concurrent starts share one launch. |
| `t3-router --router-engine status` | Report the active selection and local readiness without starting inference. |
| `t3-router --router-engine stop` | Release the managed local process for the selected cache and port, even in external mode. |
| `t3-router --router-engine local` | Select local inference. The next automatic request starts or reuses it. |
| `t3-router --router-engine URL MODEL_ID` | Check and save a loopback embeddings endpoint. |
| `t3-router --router-check [--json] "task"` | Preview a decision without creating a T3 thread. Add `--json` for structured output. |
| `t3-router --router-acp` / `t3-router-acp` | Run the native Local ACP JSON-RPC server over stdio for T3 Code's ACP Registry (Local command) provider. |

The source script also supports the following options.

```
python3 harness/skill/t3-router/t3route.py [--project DIR] [--dry-run] PROMPT
```

| Argument | Meaning |
|---|---|
| `PROMPT` | The task, or `-` to read it from standard input. |
| `--project DIR` | Project the thread starts in (default: current folder). |
| `--dry-run` | Show the choice without starting a T3 thread. Automatic routing may start the local model server. |

## Decision order

1. A leading T3 Code notice line is removed.
2. An override (`!name [effort]`) wins.
3. The hybrid scores the embedding and log character count. Above 6,000 characters it embeds the first 4,000 and last 2,000 while retaining the full length.
4. If the classifier cannot run, the tier is `standard`.
5. For a short request to explain or look up one thing, the router can lower `hard` or `extreme` to `standard`. This check skips requests with risk words and leaves lower tiers alone.
6. A risk word raises the tier to at least `hard`.

## Hooks

| Hook | File | What it does |
|---|---|---|
| `UserPromptSubmit` | `harness/hooks/route.py` | Routes, starts the thread and blocks the message with the report. Timeout 120 seconds. |
| `PreToolUse` | `harness/hooks/deny.py` | Denies every tool. |

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `T3_ROUTER_CACHE` | `~/.cache/t3-router` | Model, fitted weights, server log and per-chat state. |
| `T3_ROUTER_LOG_DIR` | `<cache>/logs` | Daily activity logs, one `YYYY-MM-DD.jsonl` per day: each prompt, the router's reasoning, each `t3` call, the started thread, its final messages and outcome. They hold your prompts, so keep them out of any repository. |
| `T3_ROUTER_LOG` | on | Set to `off` to stop writing the daily log. |
| `T3_ROUTER_LOG_DAYS` | `90` | Days of logs `t3route.py --collect` keeps. |
| `T3_ROUTER_PORT` | `8770` bundled, `8767` for 0.6B, `8768` for 4B | Local port for `llama-server`. |
| `T3_ROUTER_MODEL` | `0.6B` | `4B` selects the legacy tier model. |
| `T3_ROUTER_POLICY` | `hybrid` | `tiers` uses the example classifier with local inference. |
| `T3_ROUTER_CODEX_MODEL` | unset | Enable the GPT slot using this Codex model ID. |
| `T3_ROUTER_LIVE_CAPABILITIES` | unset | Set to `1` to query live T3 Code providers via `acp-mcp-call` outside ACP mode (ACP mode queries them automatically). |
| `T3_ROUTER_USE_T3_LIMITS` | unset | Set to `1` (or set `"use_t3_limits": true` in `routes.json`) to read cached subscription limits from `t3 usage limits`. |
| `T3_ROUTER_ALLOW_ANY_MODE` | unset | Set to `1` to allow the ACP server to route from threads that are not in Full access. |
| `T3_ROUTER_SELF_PROVIDER_ID` | unset | Explicit provider instance ID for the router itself to exclude from live capability discovery. |
| `T3_ROUTER_EMBED_URL` | saved engine | Full loopback embeddings URL or `local`. |
| `T3_ROUTER_EMBED_MODEL` | unset | Model ID for the URL override. |
| `T3_ROUTER_EMBED_KEY` | unset | Optional bearer token for the external server. |
| `T3_ROUTER_MODEL_FILE` | unset | Path to your own GGUF embedding model. It gets its own port (8769) and its own fitted head. A server on that port running a different file is reported, never reused. |
| `T3_ROUTER_POOLING` | `last` | Pooling for that model: `last`, `mean` or `cls`. |
| `T3_ROUTER_SERVER` | bundled, else `llama-server` on PATH | Full path of the `llama-server` to start. |
| `T3_ROUTER_STARTUP_LIMIT` | `300` | Seconds a newly started server may take to answer before its helper ends it. |
| `T3_ROUTER_HEALTH_INTERVAL` | `5` | Seconds between the helper's health checks. Three missed checks in a row end the server. |
| `T3_ROUTER_T3` | `t3` | The T3 command to run. |
| `AGENT_HARNESS_HOME` | `~/.agent-harness` | Where the built file unpacks. |

## Model

`Qwen3-Embedding-0.6B-Q8_0.gguf` or `Qwen3-Embedding-4B-Q8_0.gguf` from [Qwen on Hugging Face](https://huggingface.co/collections/Qwen/qwen3-embedding), served on `127.0.0.1` only. Its log is `llama-server.log` in the cache folder.

## Repository layout

| Path | Contents |
|---|---|
| `harness/` | Instructions, skill and hooks that make up the router. |
| `vendor/harnessify/` | The builder that packs them into one file. |
| `tests/` | Unit tests for routing and the hook. |
| `evals/` | Scoring scripts and holdout prompts. `evals/outcomes/` holds the outcome study: tasks, runner, results. |
| `bench/` | Model comparison scripts and saved results. |
| `docs/` | This site, and the design notes. |

The scripts in `bench/` ran from a scratch folder with downloaded models beside them. To rerun one, put the models it names in `bench/`.
