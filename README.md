# T3AutoRouter (t3-router)

Send one message. The router picks a model and effort across your enabled T3 Code providers, starts a new T3 Code thread with your message, and replies with the thread id and the reason.

**Documentation site** (live once the repository is public): https://ezrover.github.io/T3AutoRouter/

## Requirements

Python 3.9+ and the T3 Code CLI are required. The portable build includes Qwen3-Embedding-0.6B Q8 and a CPU build of llama.cpp. The small launcher works with an existing `llama-server` or a local embeddings API. The coding models run through your enabled T3 providers (Claude, Codex, Antigravity, etc.). Claude Code is only required if you use the legacy Claude provider wrapper instead of the Local ACP provider.

## Install

```sh
git clone https://github.com/ezrover/T3AutoRouter
cd T3AutoRouter
bash setup.sh  # On Windows use Git Bash and install llama-server separately
```

Check the installed CLI before adding it as a provider. First startup extracts the model and engine.

```sh
~/.local/bin/t3-router --router-check "your task"
~/.local/bin/t3-router --router-check --json "your task"
```

### Add it to T3 Code (Recommended: Local ACP — single `Auto Router` entry)

In T3 Code, open **Settings → Providers → Add provider → ACP Registry**:
- Set **ACP source** to **Local command**.
- Set **Executable override** to the full path of `~/.local/bin/t3-router-acp`.
- Name it `Auto Router`.

T3 Code's model picker will show a single **Auto Router** entry with no Claude model names in front of it, and the router will discover and route across all of your enabled T3 providers.

*(Legacy option: you can still add a Claude provider instance pointing to `~/.local/bin/t3-router`, though T3 Code will display Claude model names beside it.)*

## Use it in T3 Code

Pick **Auto Router** in a **Full access** thread and send your task. The reply is a notice naming the new thread, its provider/model, effort, and the reason.

| Start your message with | Effect |
|-|-|
| `!haiku`, `!sonnet`, `!opus`, `!fable`, `!codex`, `!astra`, `!gemini` | Use that model. Add `low`, `medium`, `high`, `xhigh` or `max` to set the effort. |
| `!new` | Start another thread from the same router chat. |

## Swarm several parts (opt-in)

Run from a terminal, not the router chat. You name the parts, the paths each owns and the command that checks each; the router picks a model for each part, and a risk word anywhere raises every part that has no model of its own. Each part runs in its own copy of the project, and a part may change only its own paths. The assembled result must pass every check before it counts, and it goes to a new folder, never into your project.

```sh
t3-router --router-swarm swarm.json          # the plan and its cost; starts nothing
t3-router --router-swarm swarm.json --run
```

```json
{"project": ".", "intent": "shared goal", "budget": 6,
 "parts": [{"id": "money", "prompt": "write money.py", "owns": ["money.py"], "check": "python -m pytest -q test_money.py", "model": "haiku", "effort": "low"}],
 "check": "python -m pytest -q"}
```

Do not expect it to save money. See SPECS R16 for the evidence.

## Keep the engine running

The first automatic route starts the local engine. Later commands and T3 chats share it, even when several arrive at once. Closing the terminal or finishing a task leaves the model in memory. You can also start it before the first task.

```sh
t3-router --router-engine start
t3-router --router-engine status
t3-router --router-engine stop
```

Repeated starts and stops are safe. Status never starts a server. Stop frees the local model until the next automatic route or explicit start. Overrides such as `!opus` skip the engine. Use the same port and cache as the running instance. [Engine controls](docs/_src/usage.md) also cover external servers.

## Choose an embedding engine

Use `bash build.sh` for the small launcher without a bundled engine. With either build, select a local OpenAI-compatible embeddings endpoint using the model ID your server exposes. Use Qwen3-Embedding-0.6B with 1,024 dimensions. The command tests the endpoint before saving it.

```sh
# LM Studio example
~/.local/bin/t3-router --router-engine http://127.0.0.1:1234/v1/embeddings text-embedding-qwen3-embedding-0.6b
# Ollama example
~/.local/bin/t3-router --router-engine http://127.0.0.1:11434/v1/embeddings qwen3-embedding:0.6b
# Return to the bundled or PATH engine
~/.local/bin/t3-router --router-engine local
```

External mode skips engine startup and model downloads. It leaves existing server processes alone. See [installation](docs/_src/install.md).

## How it chooses

The default is the **unedited Qwen + log prompt length hybrid**. A small ridge head scores solver families. It maps Sonnet to standard and Opus to hard. Set `T3_ROUTER_CODEX_MODEL` in the provider environment to enable the GPT slot with a model available to your Codex provider. Risk words still enforce the hard floor. Overrides win. The four-tier example classifier is available with `T3_ROUTER_POLICY=tiers`.

**Routes and overrides**

| Tier | Choose it when | Model, effort |
|-|-|-|
| trivial | One obvious step; a mistake is seen at once | Haiku 5.5, medium |
| standard | Clear goal and method; a test or a look confirms it | Sonnet 5.5, medium |
| hard | Cause unknown, parts interact, or a silent mistake costs money, data or security | Opus 5.5, medium |
| extreme | A whole system, proof or research with many dependent decisions | Fable 5.2, medium |

In [grouped development evaluation](evals/outcomes/README.md), both the hybrid and a weight-edited variant solved 121 of 152 tasks. At least one historical solver passed 125. The packaged head was refitted on all 152 rows. The 121 result belongs to the five held-out folds with three historical solvers. Current T3 model IDs, eligibility rules and context truncation can change the result.

## Quota, exclusions and your own model

`routes.json` can leave a model out (`exclude`), cap threads per window or read a remaining-quota command (`limits`), and name `fallbacks`; see `docs/how-it-works.html`. `distill/` and `skills/specialize-open-weight-model` train and check a replacement decision model. Today the router uses Qwen3-Embedding as downloaded plus a fitted head: it is **not** distilled or fine-tuned, and `SPECS.md` says what has been proven.

## Models and hardware

The default head requires the 0.6B embedding space. Explicit 4B or custom GGUF selection uses the example classifier. See [historical comparisons](docs/models.md).

To repeat the model tests on your own computer and share the results, follow [the benchmark kit](evals/local/README.md).

## Development

- Run `python3 -B -m unittest discover -s tests` for routing and benchmarks, then `node --test tests/privacy.test.mjs` for the Git privacy scan.
- Design and measurements: [docs/T3AutoRouter.md](docs/T3AutoRouter.md)
- Which model and effort is enough, measured: [evals/outcomes](evals/outcomes/README.md). Plan for training a router: [docs/router-training.md](docs/router-training.md)
- Documentation site: edit `docs/_src/`, then run `python3 docs/_src/build.py` (needs pandoc). The site also includes `evals/README.md`, `docs/T3AutoRouter.md` and `vendor/harnessify/SKILL.md`.

## Layout

- `harness/`: the router's instructions, skill and hooks
- `vendor/harnessify/`: the builder that packs them into one file
- `tests/`: unit tests for routing and the hook
- `evals/`: the scoring scripts and holdout prompts; `evals/outcomes/` holds the outcome study
- `bench/`: the model comparison scripts, prompts and saved results. They ran from a scratch folder; to rerun one, put the models it names in `bench/`.
- `docs/`: the documentation site, design notes

## Security checks

A privacy and secret gate blocks keys, tokens, private keys, personal email addresses, home-folder paths, private IP addresses, real IDs and private repository names. Turn it on once in every clone (needs Node 22 or newer):

```sh
node scripts/privacy/privacy-gate.mjs --install-hooks
```

It then checks every commit, commit message and push. `node scripts/privacy/privacy-gate.mjs --repo` scans the files and history at any time. GitHub Actions runs the same scan, plus [gitleaks](https://github.com/gitleaks/gitleaks), on every push and pull request, so a skipped hook is still caught. Allowed addresses and repositories are listed in `.privacy-gate.json`.

## License

Copyright © 2026 [HMI2.com](https://HMI2.com).

[MIT](LICENSE). The [Qwen3-Embedding](https://huggingface.co/collections/Qwen/qwen3-embedding) models (Apache-2.0), [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT) and the public datasets used in the evals keep their own licenses.
