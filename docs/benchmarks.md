# Run the benchmarks on your computer

This kit answers one question: on your hardware, does another embedding model or device classify prompts better or faster than the default? It changes nothing in the router.

## What you need

- Python 3.9 or newer, `git` and `curl`
- `llama-server` from [llama.cpp](https://github.com/ggml-org/llama.cpp/releases)
- Free disk and memory for the models you pick

| Model (Q8) | Download | Memory used, measured |
|---|---|---|
| 0.6B (default without a large GPU) | 0.6 GB | 1.4 GB on CPU |
| 4B | 4.3 GB | 5 GB on CPU, 8.6 GB on a GPU |
| 8B | 8.0 GB | 8 GB on CPU, 14 GB on a GPU |

## Get llama-server

- **macOS:** `brew install llama.cpp`
- **Windows and Linux:** download a zip from the [releases page](https://github.com/ggml-org/llama.cpp/releases). The `vulkan` build runs on AMD, Intel and NVIDIA GPUs and also on the CPU. Pick a release at least a week old, and compare the file's SHA-256 with the digest GitHub shows next to it (`Get-FileHash file.zip` on Windows, `sha256sum file.zip` on Linux).

## Run it

```sh
git clone https://github.com/ezrover/T3AutoRouter && cd T3AutoRouter
python3 evals/local/bench.py --label my-pc --public
```

On Windows use `python`, and point at the server you unzipped:

```powershell
python evals/local/bench.py --label my-pc --public --server C:\path\to\llama-server.exe
```

By default this scores 0.6B and 4B, each on the CPU and the GPU. With `--public` it also checks each model once on public datasets, on the last device listed. Expect about half an hour for the default run on a fast laptop. Add `--models 0.6B 4B 8B` to include 8B, or `--devices cpu` to skip the GPU. The script downloads the official [Qwen](https://huggingface.co/Qwen) files, checks their SHA-256, and starts its own server on `127.0.0.1:8791`. Models and logs go to `~/.cache/t3-router-bench`; delete that folder to reclaim the space.

Name `--label` after the hardware, for example `m3-max-64gb`. Do not use your name or your computer's name.

Each run keeps its own logs and fitted weights under `--work/cache`. If you request only a GPU and the server lists none, the benchmark stops before downloading any models.

## Analyse your results

```sh
python3 evals/local/compare.py
```

prints every saved run, ours included. Read the columns in this order:

1. **Too low** is the costly mistake: a `hard` or `extreme` prompt sent to a smaller model. A model that gains exact answers but sends more prompts too low is not an upgrade.
2. **Exact** is the share of 200 prompts given the labelled tier.
3. **Median and p95 ms** are what you wait before a thread starts.
4. **RAM and GPU MB** are held for as long as the server runs. GPU memory is recorded on Windows only.

Then check whether a difference is more than chance:

```sh
python3 evals/local/compare.py evals/local/results/my-pc/0.6B-cpu.json evals/local/results/my-pc/4B-gpu.json
```

The comparison lists every prompt that only one run got right and reports a p-value from an exact McNemar test. A p-value above 0.05 leaves the difference uncertain.

New runs save a checksum of `holdout.json`. The comparison stops if the file has changed. Older runs have no checksum, so the script warns that it can check only the row count and labels. Confirm that both runs used the same prompts in the same order before relying on the comparison.

Before you trust a winner:

- You chose it by looking at this score, so the score flatters it a little. The `--public` numbers in each JSON file are a separate check: `overall` is agreement with a public strong-or-small dataset.
- Do not edit `evals/holdout.json` or tune `examples.json` against it.
- The labels come from one model and no person checked them. See [accuracy](accuracy.html).

## Our results

One computer: Ryzen 9 7940HS, Radeon 780M, 64 GB (16 GB set aside for the GPU), Windows 11, llama.cpp b13023. The raw files are in [results](https://github.com/ezrover/T3AutoRouter/tree/main/evals/local/results).

`compare.py` shows the table. In short, 4B on the GPU beat the default on both the 200 prompts and the public set, and took about twice as long per prompt as the default on the CPU. 8B was no better than 4B. The llama.cpp ROCm build listed no device on this GPU, so use Vulkan.

## Use a model that won

Set `T3_ROUTER_MODEL` to `0.6B` or `4B` where T3 Code starts the router. The router already picks 4B on a Vulkan GPU with 10 GB free.

## Share your results

Open a pull request that adds your `evals/local/results/<label>/` folder. The files hold your CPU, GPU, RAM size, operating system and scores, and no user or computer name. Read them before you send them. Turn on the privacy check first:

```sh
node scripts/privacy/privacy-gate.mjs --install-hooks
```

## If something fails

- **llama-server failed:** read the `server.log` named in the message. Too little GPU memory is the usual cause; try a smaller model or `--devices cpu`.
- **Port already in use:** pass `--port 8899`.
- **The public benchmark stops at agentlans.** Install the `zstd` command and rerun the benchmark. A failed public check stops the run before it saves that result.
