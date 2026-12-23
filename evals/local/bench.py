#!/usr/bin/env python3
"""Score the router with other embedding models and devices on your computer.

    python3 evals/local/bench.py --models 0.6B 4B --devices cpu gpu --label my-pc --public

Needs llama-server (llama.cpp) and curl. Nothing in the router is changed. Models, caches and logs
go to --work (default ~/.cache/t3-router-bench); one JSON file per run goes to evals/local/results/<label>/.
"""
import argparse, hashlib, json, os, platform, shutil, statistics, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SKILL = REPO / "harness/skill/t3-router"


def out(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def powershell(script):
    return out("powershell", "-NoProfile", "-Command", script)


def hardware(server):
    """CPU, RAM, OS and the GPUs llama-server can use. No host or user names."""
    system = platform.system()
    if system == "Windows":
        cpu = powershell("(Get-CimInstance Win32_Processor).Name")
        ram = powershell("(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory")
    elif system == "Darwin":
        cpu, ram = out("sysctl", "-n", "machdep.cpu.brand_string"), out("sysctl", "-n", "hw.memsize")
    else:
        info = Path("/proc/cpuinfo").read_text().splitlines()
        cpu = next((x.split(":", 1)[1] for x in info if x.startswith("model name")), platform.machine())
        ram = str(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    devices = [x.strip().split(" (")[0] for x in out(server, "--list-devices").splitlines()
               if x.startswith("  ") and x.strip() != "(none)"]
    return {"os": f"{system} {platform.release()}", "cpu": cpu.strip(), "gpu": devices,
            "ram_gb": round(int(ram or 0) / 2**30, 1)}


def fetch(size, folder):
    """Download one official Qwen3-Embedding Q8 file and check its SHA-256."""
    repo = f"Qwen/Qwen3-Embedding-{size}-GGUF"
    name = f"Qwen3-Embedding-{size}-Q8_0.gguf"
    target = folder / name
    tree = json.loads(out("curl", "-sfL", f"https://huggingface.co/api/models/{repo}/tree/main"))
    want = next(x["lfs"]["oid"] for x in tree if x["path"] == name)
    if not target.exists():
        print(f"downloading {name}", flush=True)
        part = target.with_suffix(".part")
        subprocess.run(["curl", "-fL", "-C", "-", "-o", str(part),
                        f"https://huggingface.co/{repo}/resolve/main/{name}"], check=True)
        part.rename(target)
    digest = hashlib.sha256()
    with open(target, "rb") as f:
        while block := f.read(1 << 22):
            digest.update(block)
    if digest.hexdigest() != want:
        sys.exit(f"{target}: checksum does not match Hugging Face, delete it and run again")
    return target, want


def memory(pid):
    """Peak RAM of the server in MB, plus GPU memory on Windows."""
    system = platform.system()
    if system == "Windows":
        text = powershell(
            f"$p=Get-Process -Id {pid}; $g=(Get-Counter '\\GPU Process Memory(pid_{pid}*)\\*Usage' -EA SilentlyContinue).CounterSamples;"
            "\"$([int]($p.PeakWorkingSet64/1MB))"
            " $([int](($g|?{$_.Path -like '*dedicated*'}|measure CookedValue -Sum).Sum/1MB))"
            " $([int](($g|?{$_.Path -like '*shared*'}|measure CookedValue -Sum).Sum/1MB))\"")
        values = [int(x) for x in text.split()]
        return dict(zip(("ram_mb", "gpu_dedicated_mb", "gpu_shared_mb"), values))
    if system == "Linux":
        status = Path(f"/proc/{pid}/status").read_text().splitlines()
        return {"ram_mb": next(int(x.split()[1]) // 1024 for x in status if x.startswith("VmHWM"))}
    return {"ram_mb": int(out("ps", "-o", "rss=", "-p", str(pid)) or 0) // 1024}


def score(args):
    """Child process: the router is already pointed at our server through the environment."""
    sys.path.insert(0, str(SKILL))
    sys.dont_write_bytecode = True
    import engine, t3route

    # the router would otherwise start its default model whenever our server is slow to answer
    engine.ensure_server = lambda: None

    started = time.time()
    t3route.trained_model()
    train = time.time() - started
    source = (REPO / "evals/holdout.json").read_text(encoding="utf-8")
    data = json.loads(source)
    tiers, rows, times = t3route.TIERS, [], []
    for item in data:
        started = time.perf_counter()
        got = t3route.decide(item["prompt"], strict=True)
        times.append(time.perf_counter() - started)
        rows.append([got["tier"], item["tier"]])
    big = [(g, t) for g, t in rows if t in tiers[2:]]
    result = {"exact": sum(g == t for g, t in rows), "n": len(rows),
              "holdout_sha256": hashlib.sha256(source.encode()).hexdigest(),
              "too_low": sum(tiers.index(g) < tiers.index(t) for g, t in big), "hard_or_extreme": len(big),
              "too_high": sum(tiers.index(g) > tiers.index(t) for g, t in rows),
              "median_ms": round(statistics.median(times) * 1000),
              "p95_ms": round(sorted(times)[int(0.95 * len(times))] * 1000),
              "example_fit_s": round(train, 1), "rows": rows}
    Path(args.score).write_text(json.dumps(result))


def public_sets():
    """Child process: run evals/external.py and fail if the classifier ever errored."""
    import runpy
    sys.path.insert(0, str(SKILL))
    sys.dont_write_bytecode = True
    import engine, t3route

    engine.ensure_server = lambda: None
    runpy.run_path(str(REPO / "evals/external.py"), run_name="__main__")
    print("classifier failures: 0")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", nargs="+", default=["0.6B", "4B"], choices=["0.6B", "4B", "8B"])
    parser.add_argument("--devices", nargs="+", default=["cpu", "gpu"], choices=["cpu", "gpu"])
    parser.add_argument("--label", default="my-computer", help="folder name for your results")
    parser.add_argument("--public", action="store_true", help="also run the public datasets (evals/external.py)")
    parser.add_argument("--server", default=shutil.which("llama-server"), help="path to llama-server")
    parser.add_argument("--work", type=Path, default=Path.home() / ".cache/t3-router-bench")
    parser.add_argument("--port", default="8791")
    parser.add_argument("--score", help=argparse.SUPPRESS)
    parser.add_argument("--score-public", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.label or args.label in (".", "..") or Path(args.label).name != args.label:
        parser.error("--label must be a single folder name")
    if args.score:
        return score(args)
    if args.score_public:
        return public_sets()
    if not args.server or not shutil.which("curl"):
        sys.exit("llama-server or curl not found; see evals/local/README.md")

    models, results = args.work / "models", HERE / "results" / args.label
    machine = hardware(args.server)
    if "gpu" in args.devices and not machine["gpu"]:
        args.devices = [d for d in args.devices if d != "gpu"]
        if not args.devices:
            sys.exit("llama-server lists no GPU. Use --devices cpu or install a GPU build.")
        print("llama-server lists no GPU, skipping the gpu runs")
    models.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    caches = args.work / "cache"
    caches.mkdir(exist_ok=True)
    version = subprocess.run([args.server, "--version"], capture_output=True, text=True)
    engine = next((x for x in (version.stderr + version.stdout).splitlines() if x.startswith("version")), "unknown")
    base = f"http://127.0.0.1:{args.port}"

    for size in args.models:
        model, digest = fetch(size, models)
        for device in args.devices:
            name = f"{size}-{device}"
            try:
                urllib.request.urlopen(base + "/health", timeout=1)
                sys.exit(f"port {args.port} is already in use; pass --port")
            except OSError:
                pass
            # Measure a fresh fit without removing logs or weights from another run.
            cache = Path(tempfile.mkdtemp(prefix=name + "-", dir=caches))
            offload = ["-ngl", "0", "--device", "none"] if device == "cpu" else ["-ngl", "99"]
            with open(cache / "server.log", "w") as log:
                server = subprocess.Popen(
                    [args.server, "-m", str(model), "--host", "127.0.0.1", "--port", args.port, "--embedding",
                     "--pooling", "last", "-c", "8192", "-b", "8192", "-ub", "8192", *offload],
                    stdout=log, stderr=log, stdin=subprocess.DEVNULL)
            try:
                started = time.time()
                while True:
                    if server.poll() is not None or time.time() - started > 600:
                        sys.exit(f"llama-server failed, see {cache / 'server.log'}")
                    try:
                        urllib.request.urlopen(base + "/health", timeout=1)
                        break
                    except OSError:
                        time.sleep(0.5)
                env = dict(os.environ, T3_ROUTER_CACHE=str(cache), T3_ROUTER_PORT=args.port, T3_ROUTER_MODEL=size,
                           T3_ROUTER_POLICY="tiers", T3_ROUTER_EMBED_URL="local",
                           PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
                scratch = cache / "score.json"
                print(f"scoring {name}", flush=True)
                subprocess.run([sys.executable, __file__, "--score", str(scratch)], env=env, check=True)
                result = {"name": name, "model": model.name, "sha256": digest, "device": device, "engine": engine,
                          "hardware": machine, **json.loads(scratch.read_text()), **memory(server.pid)}
                if args.public and device == args.devices[-1]:  # one device is enough: same model
                    child = subprocess.run([sys.executable, __file__, "--score-public"], env=env,
                                           stdout=subprocess.PIPE, encoding="utf-8")
                    if child.returncode:
                        sys.exit(child.stdout or "Public benchmark failed")
                    result["public"] = [x.strip() for x in child.stdout.splitlines()
                                        if x.strip().startswith(("overall", "needs", "small", "agentlans", "classifier"))
                                        or "FAILED" in x]
                (results / f"{name}.json").write_text(json.dumps(result, indent=1) + "\n")
                print(f"{name}: exact {result['exact']}/{result['n']}, too low {result['too_low']}, "
                      f"median {result['median_ms']} ms", flush=True)
            finally:
                server.kill()
                server.wait()
    print(f"\nResults are in {results}. Compare them: python3 evals/local/compare.py")


if __name__ == "__main__":
    main()
