# Models and hardware

## The short answer

The default uses unmodified Qwen3-Embedding-0.6B plus log prompt length. The packaged ridge head ranks Sonnet and Opus. Set `T3_ROUTER_CODEX_MODEL` to enable the GPT slot with an available Codex model. Medium is the default effort. The four-tier classifier is optional with `T3_ROUTER_POLICY=tiers`. The earlier comparisons below measure the example classifier.

## The machine we had

| Part | What it was |
|---|---|
| Computer | 2019 MacBook Pro |
| Processor | Intel Core i9-9980HK, x86_64, 8 cores (16 threads), AVX2 but no AVX-512 |
| Memory | 32 GB |
| Model server | llama.cpp `llama-server` 0.9.0 |

That processor shaped the choice. Several engines support only Apple silicon, Linux or NVIDIA on new releases, and generating even a few tokens with a 1 to 3 billion parameter model took seconds per prompt.

## What we tried

First round: 80 test prompts, four tiers. "Too low" counts `hard` and `extreme` prompts sent to a smaller model, the costly mistake. Times are the median per prompt on the machine above.

| Model | Exact tier | Too low (of 40) | Time |
|---|---|---|---|
| Claude Haiku 5.5, low effort, tier descriptions only (cloud) | 90% | 7 | 2.5 s |
| Claude Haiku 5.5 with 40 examples (cloud) | 86% | 5 | not timed |
| d1-3B (Q4) | 86% | 7 to 8 | 3.0 to 3.4 s |
| **Qwen3-Embedding 0.6B (Q8) with 40 examples** | **84%** | **4** | about 0.6 s |
| gliclass-v4-edge | 80% | 11 | 0.6 s |
| Arch-Router 1.5B (Q4) | 71% | 16 | 3.3 s |
| d1-2B (Q4 and Q8) | 68 to 71% | 14 to 17 | 1.9 to 2.2 s |
| d1-omni-600M (Q8) | 51 to 61% | 9 to 16 | 0.5 to 0.6 s |
| Qwen3.5 0.8B (Q4) | 57% | 11 | 2.1 s |
| Qwen3.5 2B (Q4) | 56% | 24 | 4.7 s |
| LFM2.5 encoder 350M | 54% | 9 | 0.3 s |
| LFM3 1.7B (Q4) | 48% | 31 | 6.0 s |
| LFM2.5 1.2B Instruct (Q4) | 28% | 38 | 2.3 s |

A `brick` complexity model scored 30%, but it has only three levels, so it was not a fair test. EmbeddingGemma 2 reached 85% with a setting picked on the test prompts, which flatters it. Its result and the 0.6 s timing were noted during the work and have no saved result file.

**Could not be tested here:** StartLux (0.8B and 2B), Nexus and OpenThai returned "not implemented" from our `llama-server`; T-Decision and Dune did not start. These results say nothing about their quality. Jev (no key) and Gemini 4 Hydrogen (out of quota) were not scored.

## Why the current setup

After the first round the embedding setup was tuned: all 120 labelled prompts became examples, and a ridge regression replaced "nearest tier average". On 200 new prompts it went from 78% to 90% exact. See [accuracy](accuracy.html) for the limits of that number.

The model and effort behind each tier follow Anthropic's published guidance: more judgment calls for a bigger model, and more checking calls for more effort.

## On a stronger machine

Measured on a Ryzen 9 7940HS with a Radeon 780M and 64 GB, using llama.cpp b13023 on 200 prompts:

| Qwen3-Embedding (Q8) | Runs on | Exact tier | Too low (of 100) | Median time |
|---|---|---|---|---|
| 0.6B (default) | CPU | 180 | 6 | 0.16 s |
| **4B** | GPU (Vulkan) | **191** | 4 | 0.31 s |
| 8B | GPU (Vulkan) | 187 | 3 | 0.46 s |

The 4B model also did better on a public strong-or-small dataset (279 of 285, against 266). It was picked from three by looking at the 200-prompt score, which flatters it a little. It holds about 8.6 GB of memory.

[Run the same benchmarks on your computer](benchmarks.html).

Still untested:

| You have | Try | Why |
|---|---|---|
| Apple silicon, or a GPU that llama.cpp supports | d1-3B as the classifier | It scored 86% with no examples; its weakness on the old laptop was speed. |
| A newer llama.cpp | StartLux, Nexus, OpenThai, T-Decision, Dune | They failed to run on the old laptop, so they are unmeasured. |
| No local capacity at all | A small cloud model such as Haiku | It scored well, but your prompt leaves your machine twice and each route costs usage. |

### Choose the model

Set `T3_ROUTER_MODEL` to `0.6B` or `4B`. Each model has its own port and fitted weights, so switching needs no cleanup.

For another model, edit `model_file()` and the download address in `harness/skill/t3-router/t3route.py`, check the pooling setting (`--pooling last`) on its model card, score it with `python3 evals/run.py`, then run `bash build.sh`. A chat or generation model such as d1-3B needs new classification code. `bench/` shows how each one was called.

### Engines on that machine

| Engine | Result |
|---|---|
| llama.cpp, Vulkan | Works on the Radeon 780M |
| llama.cpp, ROCm | Lists no GPU; cause not diagnosed |
| RustingStrata 1.8.6 | Ran both Qwen3.6 models on Windows 11 with Vulkan |
| NPU (XDNA1) | Unused: the language-model engines checked need XDNA2 |

### Qwen3.6 generation on the Radeon 780M

On Windows 11 with a Ryzen 9 7940HS and 48 GB of RAM, Vulkan gave the fastest RustingStrata results for both models. If you need to run on the CPU, use `--fast-cpu` without `--gpu`. It increased decode speed about 7.6 times on 27B and 4.2 times on 35B-A3B.

Each cell shows mean decode speed in tokens per second over two 64-token runs with the same counting prompt and temperature zero. Both engines read the same GGUF files.

| Engine and mode | Qwen3.6 27B Q4_K_S | Qwen3.6 35B-A3B UD-Q4_K_S |
|---|---:|---:|
| LM Studio 0.4.14, llama.cpp Vulkan AVX2 2.87.1 | 3.94 | 19.78 |
| RustingStrata 1.8.6, Vulkan | 3.55 | 19.23 |
| RustingStrata 1.8.6, `--fast-cpu` | 2.52 | 10.96 |
| RustingStrata 1.8.6, default CPU | 0.33 | 2.60 |

LM Studio spent all 64 tokens on reasoning in each timed run. RustingStrata returned the requested numbers. LM Studio also counted correctly when we explicitly ended the reasoning section, but that endpoint reported only streamed chunks, so we excluded those runs. The small difference between Vulkan results tells us little about how quickly each engine delivers a useful answer. These tests measured text generation, not the router's embedding speed or classification accuracy.
