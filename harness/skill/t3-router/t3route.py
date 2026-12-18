#!/usr/bin/env python3
"""Pick a model and effort for a prompt and start a T3 Code thread with them."""
import argparse, functools, hashlib, http.client, json, math, operator, os, re, shlex, shutil, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path
import tempfile
from urllib.parse import urlsplit
from contextlib import contextmanager
import routerlog

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("T3_ROUTER_CACHE", Path.home() / ".cache/t3-router"))
PORTS = {"0.6B": 8767, "4B": 8768, "custom": 8769}  # one each, so a server still running the other model is never reused
PREFIX = "Instruct: Classify how difficult this request is for an AI assistant\nQuery: "
TIERS = ["trivial", "standard", "hard", "extreme"]
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
EMBED_TIMEOUT = 60
ROUTES = json.loads((HERE / "routes.json").read_bytes())
COSTS_FILE = HERE / "costs.json"
LIB = HERE.parents[2] / "lib"
GGUF = "Qwen3-Embedding-0.6B-Q8_0.gguf"
GGUF_SHA = "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439"


def external():
    url = os.environ.get("T3_ROUTER_EMBED_URL")
    model = os.environ.get("T3_ROUTER_EMBED_MODEL")
    path = CACHE / "engine.json"
    if url is None and path.exists():
        config = json.loads(path.read_bytes())
        url, model = config["url"], config["model"]
    if url in (None, "local"):
        return None
    parts = urlsplit(url)
    if (parts.scheme not in ("http", "https") or parts.hostname not in ("localhost", "127.0.0.1", "::1")
            or parts.username or parts.password or parts.query or parts.fragment or not model):
        raise ValueError("set a loopback embedding URL and model ID")
    return url.rstrip("/"), model


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("embedding redirects disabled")


@contextmanager
def atomic_output(target):
    """Publish a complete file even when multiple processes share the cache."""
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        yield temp
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


def custom_model():
    """A GGUF you trained or chose yourself (see distill/README.md). It replaces the Qwen3-Embedding download."""
    path = os.environ.get("T3_ROUTER_MODEL_FILE")
    return Path(path).expanduser() if path else None


@functools.lru_cache(maxsize=None)
def model_size():
    if custom_model():
        return "custom"
    size = os.environ.get("T3_ROUTER_MODEL")
    if size in ("0.6B", "4B"):
        return size
    return "0.6B"


def model_file():
    if model_size() == "0.6B" and (LIB / GGUF).is_file():
        return LIB / GGUF
    return custom_model() or CACHE / f"Qwen3-Embedding-{model_size()}-Q8_0.gguf"


def model_tag():
    """Names the fitted weights, so a different model file never reuses another model's fit."""
    custom = custom_model()
    if not custom:
        return model_size()
    stat = custom.stat() if custom.exists() else None
    return "custom-" + hashlib.sha256(f"{custom.resolve()}{stat.st_size if stat else 0}".encode()).hexdigest()[:8]


ENGINE_WAIT = 90  # seconds an engine command from the command line may wait in all
HOOK_ENGINE_WAIT = 40  # the routing hook falls back to rules sooner, well inside its 120-second limit


def env_seconds(name, default):
    try:
        value = float(os.environ.get(name, default))
    except ValueError:
        return default
    return value if value > 0 else default


def port():
    bundled = model_size() == "0.6B" and (LIB / GGUF).is_file()
    return int(os.environ.get("T3_ROUTER_PORT") or (8770 if bundled else PORTS[model_size()]))


def base():
    return f"http://127.0.0.1:{port()}"


def same_model(served):
    """A custom model must match by full path when the server reports one; the Qwen files by name.
    Both sides resolve symbolic links, as macOS's /var does."""
    want = model_file()
    if custom_model() and Path(served).name != served:
        return os.path.normcase(os.path.realpath(served)) == os.path.normcase(os.path.realpath(want))
    return Path(served).name == want.name


LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # loopback never goes through a system proxy


def server_state(timeout=1):
    """'ours' when the port serves the selected model, 'none' when nothing answers, else 'foreign'."""
    try:
        with LOCAL.open(base() + "/v1/models", timeout=timeout) as response:
            ids = [m["id"] for m in json.load(response)["data"]]
    except urllib.error.HTTPError as error:  # something answers; only llama-server's "Loading model" 503 is ours
        try:
            loading = error.code == 503 and b"loading" in error.read(512).lower()
        except (OSError, http.client.HTTPException):
            loading = False
        return "none" if loading else "foreign"
    except OSError:
        return "none"
    except (ValueError, KeyError, TypeError, http.client.HTTPException):  # not HTTP, or a reply cut short
        return "foreign"
    return "ours" if len(ids) == 1 and isinstance(ids[0], str) and same_model(ids[0]) else "foreign"


def healthy():
    return server_state() == "ours"


def engine_path(suffix):
    return CACHE / f"engine-{port()}.{suffix}"


@contextmanager
def file_lock(path, timeout=0):
    """Yield whether an exclusive lock was taken within timeout seconds. It is released explicitly,
    because Windows may release a lock some time after its file closes; the OS still frees it after a crash."""
    with path.open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            def acquire():
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            def release():
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            acquire = lambda: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            release = lambda: fcntl.flock(f, fcntl.LOCK_UN)
        deadline = time.monotonic() + timeout
        while True:
            try:
                acquire()
                break
            except OSError:
                if time.monotonic() >= deadline:
                    yield False
                    return
                time.sleep(.1)
        try:
            yield True
        finally:
            release()


def engine_lock(name, timeout=0):
    return file_lock(engine_path(name), timeout)


def managed():
    with engine_lock("owner") as free:
        return not free


def write_state(**record):
    with atomic_output(engine_path("json")) as temp:
        temp.write_text(json.dumps(record))


def read_state():
    try:
        record = json.loads(engine_path("json").read_bytes())
        return record if isinstance(record, dict) else {}
    except (OSError, ValueError):
        return {}


class Stopped(Exception):
    """A stop request arrived while the helper was still preparing the engine."""


def server_command():
    chosen = os.environ.get("T3_ROUTER_SERVER")
    if chosen:  # a Python script runs with this interpreter, as the tests do
        return [sys.executable, chosen] if chosen.endswith(".py") else [chosen]
    bundled = LIB / ("llama-server.exe" if os.name == "nt" else "llama-server")
    if bundled.is_file():
        return [str(bundled)]
    # Search PATH only: Windows would otherwise also run a llama-server found in the current folder.
    found = shutil.which("llama-server", path=os.environ.get("PATH", os.defpath))
    if not found:
        raise FileNotFoundError("llama-server is not installed or not on PATH")
    return [found]


def die_with_helper():
    """Linux: the kernel ends the engine when the helper dies, even from SIGKILL."""
    if not sys.platform.startswith("linux"):
        return None
    import ctypes, signal
    helper = os.getpid()
    libc = ctypes.CDLL(None, use_errno=True)
    def preexec():
        libc.prctl(1, signal.SIGTERM, 0, 0, 0)  # PR_SET_PDEATHSIG
        if os.getppid() != helper:  # the helper died before the request took effect
            os._exit(1)
    return preexec


def bind_to_helper(child):
    """Windows: a job that ends the engine when the helper's last handle closes, even when it is killed."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, flattened
        _fields_ = [("user_time", ctypes.c_int64 * 2), ("flags", wintypes.DWORD),
                    ("working_set", ctypes.c_size_t * 2), ("processes", wintypes.DWORD),
                    ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD * 2),
                    ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
    kernel.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD)
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    info = Limits(flags=0x2000)  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    job = kernel.CreateJobObjectW(None, None)
    if not (job and kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
            and kernel.AssignProcessToJobObject(job, int(child._handle))):
        print("could not bind the engine to its helper:", ctypes.WinError(ctypes.get_last_error()), flush=True)
    return job


def end_on_signals():
    """POSIX: a terminating signal still runs the helper's cleanup."""
    if os.name == "nt":
        return
    import signal
    signals = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)
    def leave(*_):
        for s in signals:
            signal.signal(s, signal.SIG_IGN)
        raise SystemExit(0)
    for s in signals:
        signal.signal(s, leave)


def supervise(token):
    """Only the helper holding the live child handle may end the engine."""
    end_on_signals()
    # Wait briefly: a command that checks ownership holds this lock for a moment.
    with engine_lock("owner", timeout=5) as acquired:
        if not acquired or server_state() != "none":
            return
        stop = engine_path(token + ".stop")
        child = None
        try:
            write_state(token=token, helper=os.getpid(), pid=None)
            model = fetch_model(stop)
            command = [*server_command(), "-m", str(model.resolve()),
                       "--host", "127.0.0.1", "--port", str(port()), "--embedding",
                       "--pooling", os.environ.get("T3_ROUTER_POOLING", "last"),
                       "-c", "8192", "-b", "8192", "-ub", "8192"]
            if (LIB / ("llama-server.exe" if os.name == "nt" else "llama-server")).is_file() \
                    and not os.environ.get("T3_ROUTER_SERVER"):
                command.append("--no-ui")
            child = subprocess.Popen(command, stdin=subprocess.DEVNULL, preexec_fn=die_with_helper(),
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            job = bind_to_helper(child)  # held until this function returns
            write_state(token=token, helper=os.getpid(), pid=child.pid)
            watch(child, stop)
        except Stopped:
            pass
        finally:
            if child is not None and child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            engine_path("json").unlink(missing_ok=True)
            stop.unlink(missing_ok=True)


def watch(child, stop):
    """Run until stopped. End an engine that never answers, or stops answering, so the next start replaces it."""
    every = env_seconds("T3_ROUTER_HEALTH_INTERVAL", 5)
    limit = env_seconds("T3_ROUTER_STARTUP_LIMIT", 300)
    started, answered, misses, due = time.monotonic(), False, 0, 0
    while child.poll() is None and not stop.exists():
        now = time.monotonic()
        if now >= due:
            due = now + every
            if server_state(timeout=max(1, every)) == "ours":
                answered, misses = True, 0
            elif answered:
                misses += 1
                if misses >= 3:
                    print("engine stopped answering; ending it", flush=True)
                    return
            elif now - started > limit:
                print(f"engine did not answer within {limit:g} seconds; ending it", flush=True)
                return
        time.sleep(min(.5, every))


def fetch_model(stop):
    """Return the model file, downloading it once per cache. A stop request ends the download."""
    model = model_file()
    if model.exists():
        return model
    if custom_model():
        raise FileNotFoundError(f"T3_ROUTER_MODEL_FILE does not exist: {model}")
    while True:
        with file_lock(model.with_name(model.name + ".lock"), timeout=1) as locked:
            if locked:
                if not model.exists():
                    download(model, stop)
                return model
        if stop.exists():
            raise Stopped


def download(model, stop):
    # One fixed partial file per model, so an interrupted download is overwritten, never left beside another.
    part = model.with_name(model.name + ".part")
    for old in CACHE.glob("tmp*"):  # partial downloads left by earlier versions
        try:
            if time.time() - old.stat().st_mtime > 86400:
                old.unlink()
        except OSError:
            pass
    url = f"https://huggingface.co/Qwen/Qwen3-Embedding-{model_size()}-GGUF/resolve/main/{model.name}"
    h = hashlib.sha256()
    try:
        with urllib.request.urlopen(url, timeout=10) as response, part.open("wb") as out:
            for block in iter(lambda: response.read(1024*1024), b""):
                if stop.exists():
                    raise Stopped
                out.write(block)
                h.update(block)
        if model.name == GGUF and h.hexdigest() != GGUF_SHA:
            raise ValueError("Qwen model checksum mismatch")
        os.replace(part, model)
    finally:
        part.unlink(missing_ok=True)


def leftover(note):
    """A helper that was killed may leave its engine running (macOS has no parent-death signal).
    Report it; the router never signals a process found only in a saved record."""
    record = read_state()
    if not record:
        return note
    if server_state() == "none":
        engine_path("json").unlink(missing_ok=True)
        for stale in CACHE.glob(f"engine-{port()}.*.stop"):
            stale.unlink(missing_ok=True)
        return note
    pid = record.get("pid")
    if not isinstance(pid, int):
        return note
    return (f"{note}. Its router helper exited without stopping it: end process {pid} "
            "to free the port")


def engine_command(action, wait=ENGINE_WAIT):
    CACHE.mkdir(parents=True, exist_ok=True)
    if action != "stop" and external():
        return "External engine selected. Manage it in its own application."
    deadline = time.monotonic() + wait
    with engine_lock("command", timeout=wait) as locked:
        if not locked:
            raise TimeoutError("another engine command is still running")
        owned = managed()
        if action == "stop":
            return stop_engine() if owned else leftover("No router-managed engine running on " + base())
        found = server_state()
        if found == "foreign":
            message = (f"The router engine on port {port()} runs a different model. Run t3-router --router-engine stop, then start"
                       if owned else f"Port {port()} serves a different model. Stop that server or choose another T3_ROUTER_PORT")
            if action == "status":
                return message
            raise RuntimeError(message)
        if found == "ours":
            return "Already running on " + base() if owned else leftover("Reusing unmanaged server on " + base())
        if action == "status":
            return ("Starting or unavailable on " if owned else "Stopped on ") + base()
        return start_server(owned, deadline)


def stop_engine():
    # The helper records its token before anything else, but read again if this lands in between.
    for _ in range(50):
        token = read_state().get("token")
        if token is not None:
            break
        time.sleep(.1)
    if not isinstance(token, str) or not re.fullmatch("[a-f0-9]{32}", token):
        raise ValueError("invalid engine ownership record")
    engine_path(token + ".stop").touch()
    for _ in range(250):  # the helper allows 10 seconds for a graceful exit, then kills
        if not managed():
            return "Stopped router engine on " + base()
        latest = read_state().get("token")  # a new helper may have replaced a stale record since
        if isinstance(latest, str) and latest != token and re.fullmatch("[a-f0-9]{32}", latest):
            token = latest
            engine_path(token + ".stop").touch()
        time.sleep(.1)
    raise TimeoutError("engine shutdown has not completed")


def ensure_server():
    engine_command("start", wait=HOOK_ENGINE_WAIT)


def start_server(owned, deadline):
    model = model_file()
    if not model.exists() and custom_model():
        raise FileNotFoundError(f"T3_ROUTER_MODEL_FILE does not exist: {model}")
    worker = None if owned else spawn_helper()
    while server_state() != "ours":
        # The helper may have exited because another helper already owns the port: then keep waiting.
        if (worker is None or worker.poll() is not None) and not managed():
            raise RuntimeError("engine exited during startup, check llama-server.log")
        if time.monotonic() >= deadline:
            raise TimeoutError(f"the engine is still starting on {base()}. "
                               "Check it with t3-router --router-engine status")
        time.sleep(.5)
    return "Engine ready on " + base()


def spawn_helper():
    log_path = CACHE / "llama-server.log"
    try:
        if log_path.stat().st_size > 5 * 1024 * 1024:
            os.replace(log_path, log_path.with_name(log_path.name + ".1"))
    except OSError:  # missing, or another engine still writes to it
        pass
    with open(log_path, "a") as log:
        # Start in the cache folder, so nothing in the caller's folder is picked up.
        return subprocess.Popen(
            [sys.executable, "-B", str(HERE / "engine_worker.py"), os.urandom(16).hex()],
            cwd=CACHE, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))


def embed(text):
    endpoint = external()
    url, model = endpoint or (base() + "/v1/embeddings", model_file().name)
    headers = {"Content-Type": "application/json"}
    if endpoint and os.environ.get("T3_ROUTER_EMBED_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["T3_ROUTER_EMBED_KEY"]
    request = urllib.request.Request(url, json.dumps({"input": PREFIX + text, "model": model}).encode(), headers)
    send = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open if endpoint else LOCAL.open
    with send(request, timeout=EMBED_TIMEOUT) as response:
        vector = json.load(response)["data"][0]["embedding"]
    norm = math.sqrt(sum(x * x for x in vector))
    if not norm or not math.isfinite(norm):
        raise ValueError("invalid embedding")
    return [x / norm for x in vector]


def solve(matrix, targets):
    """Gauss-Jordan elimination with partial pivoting: return X where matrix X = targets."""
    n = len(matrix)
    rows = [matrix[i] + targets[i] for i in range(n)]
    for column in range(n):
        pivot = max(range(column, n), key=lambda r: abs(rows[r][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        lead = rows[column][column]
        rows[column] = [x / lead for x in rows[column]]
        for r in range(n):
            if r != column and rows[r][column]:
                factor = rows[r][column]
                rows[r] = [x - factor * y for x, y in zip(rows[r], rows[column])]
    return [row[n:] for row in rows]


def fit(vectors, labels, ridge=0.3):
    """Ridge regression from prompt vectors to tiers. Return (mean, one weight vector per tier)."""
    mean = [sum(c) / len(vectors) for c in zip(*vectors)]
    centred = [[x - m for x, m in zip(v, mean)] for v in vectors]
    gram = [[sum(map(operator.mul, a, b)) + (ridge if i == j else 0) for j, b in enumerate(centred)]
            for i, a in enumerate(centred)]
    targets = [[(label == t) - 1 / len(TIERS) for t in range(len(TIERS))] for label in labels]
    alpha = solve(gram, targets)
    weights = [[sum(map(operator.mul, column, (a[t] for a in alpha))) for column in zip(*centred)]
               for t in range(len(TIERS))]
    return mean, weights


def trained_model():
    source = (HERE / "examples.json").read_bytes()
    cached = CACHE / f"ridge-{model_tag()}-{hashlib.sha256(source).hexdigest()[:12]}.json"
    try:
        return json.loads(cached.read_bytes())
    except (FileNotFoundError, ValueError):
        pass
    examples = [(p, TIERS.index(tier)) for tier, prompts in json.loads(source).items() for p in prompts]
    vectors = [embed(p) for p, _ in examples]
    mean, weights = fit(vectors, [label for _, label in examples])
    model = {"mean": mean, "weights": weights, "examples": [[p, v] for (p, _), v in zip(examples, vectors)]}
    with atomic_output(cached) as temp:
        temp.write_text(json.dumps(model))
    return model


def classify(prompt):
    """Return (tier, closest examples): the tier the fitted regression scores highest."""
    ensure_server()
    if external() or (model_size() == "0.6B" and os.environ.get("T3_ROUTER_POLICY", "hybrid") == "hybrid"):
        head = json.loads((HERE / "hybrid.json").read_bytes())
        query = embed(prompt[:4000] + prompt[-2000:] if len(prompt) > 6000 else prompt)
        return hybrid_choice(head, query, prompt)
    model = trained_model()
    query = embed(prompt[:4000] + prompt[-2000:] if len(prompt) > 6000 else prompt)
    if len(query) != len(model["mean"]):
        raise ValueError("embedding dimension differs from the fitted model")
    centred = [x - m for x, m in zip(query, model["mean"])]
    scores = [sum(map(operator.mul, centred, w)) for w in model["weights"]]
    closest = sorted(((sum(map(operator.mul, query, v)), p) for p, v in model["examples"]), reverse=True)
    return TIERS[scores.index(max(scores))], [p for _, p in closest[:3]]


def hybrid_choice(head, vector, prompt):
    features = vector + [math.log1p(len(prompt))]
    if any(len(w) != len(features) for w in head["weights"]):
        raise ValueError("the hybrid requires Qwen3-Embedding-0.6B with 1024 dimensions")
    scores = {name: bias + sum(map(operator.mul, features, weights))
              for name, bias, weights in zip(head["models"], head["bias"], head["weights"])}
    tiers = {"claude-sonnet-4-6": "standard", "claude-opus-4-6": "hard"}
    winner = max(tiers, key=scores.__getitem__)
    return tiers[winner], {"hybrid": winner, "scores": scores}


def small_edit(prompt):
    """True when the four-tier ridge model on the example prompts calls this prompt trivial.
    The default head only ranks Sonnet against Opus, so it cannot reach the trivial tier by itself.
    The model saw only short prompts: a longer one is outside what it can judge, so it gets no vote."""
    model = trained_model()
    if len(prompt) > max(len(text) for text, _ in model["examples"]):
        return False
    query = embed(prompt[:4000] + prompt[-2000:] if len(prompt) > 6000 else prompt)
    if len(query) != len(model["mean"]):
        return False
    centred = [x - m for x, m in zip(query, model["mean"])]
    scores = [sum(map(operator.mul, centred, w)) for w in model["weights"]]
    return TIERS[scores.index(max(scores))] == "trivial"


def strip_notice(prompt):
    """Drop the notice line T3 puts before messages that arrive through its tools."""
    return re.sub(r"^\s*\[T3 Code:[^\]]*\]\s*", "", prompt).strip()


def effective_effort(model, effort):
    other = ROUTES["other_providers"].get(model)
    if other and effort not in other["efforts"]:
        return other["efforts"][-1]
    return effort


def bounded_question(prompt):
    """Recognize a single lookup or explanation after optional background."""
    if len(prompt) > 700 or prompt.count("?") > 1 or len(prompt.splitlines()) > 3:
        return False
    # Do not discount action requests, investigations, proofs or sensitive decisions
    # just because they end with a request for an explanation.
    if re.search(
        r"\b(?:proof|prove|disprove|derive|research|investigate|design|architect\w*|implement\w*|"
        r"build|deploy\w*|migrat\w*|debug|fix|diagnos\w*|root cause|fail\w*|intermittent|"
        r"secur\w*|auth\w*|encryption|production|database|distributed|algorithm\w*|optimal\w*|"
        r"update|change|delete|remove|write|execute|run|install|configure|refactor|calculate|"
        r"patient|symptoms?|medical|legal|laws?|payment\w*|financial|safety|risk\w*|duty|abuse)\b|"
        r"https?://|[{}]|\\(?:begin|frac|sum)\b", prompt, re.I
    ):
        return False
    return bool(re.search(
        r"(?:^|[.!]\s+)(?:please |briefly )?(?:"
        r"(?:what (?:is the (?:meaning|definition|difference)|does .+? mean)|who wrote)\b[^?!.]*\?$|"
        r"(?:explain|define|identify|name|list|summarize|translate)\b[^.!?]*[.?]?$)",
        prompt, re.I))


def worker_table():
    """The models a planner may hand work to, cheapest expected cost first, from costs.json."""
    try:
        costs = json.loads(COSTS_FILE.read_bytes())["tiers"]
    except (OSError, ValueError, KeyError):
        costs = {}
    best = {}
    for tier in TIERS:
        for row in costs.get(tier, []) or [{"model": ROUTES["tiers"][tier][0], "effort": ROUTES["tiers"][tier][1],
                                            "expected": float("inf")}]:
            key = (row["model"], row["effort"])
            if quota(row["model"])[0] and key not in best:
                best[key] = row["expected"]
    ranked = sorted(best, key=best.__getitem__)
    return "\n".join(f"- {m}, effort {e}" + ("" if best[m, e] == float("inf") else f" (expected cost {best[m, e]:.2f} Sonnet-medium runs)")
                     for m, e in ranked)


def planned(task, effort=None):
    """A decision that starts the planner model with the plan instructions and the worker table."""
    model, tier_effort = ROUTES.get("plan", {}).get("planner", ROUTES["tiers"]["hard"])
    text = (HERE / "plan.md").read_text(encoding="utf-8").replace("{workers}", worker_table())
    return {"model": model, "effort": effective_effort(model, effort or tier_effort), "prompt": text + task,
            "reason": "plan mode: " + model + " plans, cheaper agents do and are verified"}


def event(kind, **data):
    """Add one event to today's daily log (routerlog.py). Never raises."""
    return routerlog.write(CACHE, kind, **data)


def decide(prompt, *, strict=False, trace=None):
    """Return the decision for a prompt: override, then classifier, then risk floor.
    `trace`, when given, collects the router's reasoning steps for the daily log."""
    started = time.time()
    trace = {} if trace is None else trace
    try:
        decision = _decide(prompt, strict, trace)
    except Exception as error:
        event("decision_failed", prompt=prompt, error=f"{type(error).__name__}: {error}", trace=trace)
        raise
    event("decision", prompt=prompt, tier=decision.get("tier"), model=decision["model"], effort=decision["effort"],
          provider=decision.get("provider"), reason=decision["reason"], trace=trace,
          routed_prompt=decision["prompt"] if decision["prompt"] != strip_notice(prompt) else None,
          seconds=round(time.time() - started, 2))
    return decision


def _decide(prompt, strict, trace):
    prompt = strip_notice(prompt)
    if not prompt:
        raise ValueError("the message has no task")
    match = re.match(r"!(\w+)(?:[ \t]+(" + "|".join(EFFORTS) + r"))?(?=\s|$)", prompt)
    if match and match.group(1) == "plan" and "plan" not in ROUTES["aliases"]:
        task = prompt[match.end():].strip()
        if not task:
            raise ValueError("the message has no task")
        return {**planned(task, match.group(2)), "reason": "your override: plan mode"}
    if match and match.group(1) in ROUTES["aliases"]:
        task = prompt[match.end():].strip()
        if not task:
            raise ValueError("the message has no task")
        model = ROUTES["aliases"][match.group(1)]
        trace["override"] = match.group(1)
        return {"model": model, "effort": effective_effort(model, match.group(2) or "medium"),
                "prompt": task, "reason": "your override"}
    closest = None
    try:
        tier, closest = classify(prompt)
        trace["classifier_tier"] = tier
        trace["classifier"] = closest
        if isinstance(closest, dict):
            reason = "Qwen + prompt length, preferred " + tier + " tier"
        else:
            reason = "closest examples: " + "; ".join(f'"{c}"' for c in closest)
    except Exception as error:  # the router must still answer when the model is unavailable
        if strict:
            raise
        tier, reason = "standard", f"classifier unavailable ({type(error).__name__}), used the default"
        trace["classifier_error"] = f"{type(error).__name__}: {error}"
    risk = re.search(ROUTES["risk"], prompt, re.I)
    trace["risk_word"] = risk.group(0) if risk else None
    trace["prompt_chars"] = len(prompt)
    codex = os.environ.get("T3_ROUTER_CODEX_MODEL")
    if (codex and not risk and not bounded_question(prompt)
            and isinstance(closest, dict) and max(closest["scores"], key=closest["scores"].get) == "gpt-5.4"
            and model_available(codex)[0]):
        return {"tier": tier, "model": codex, "effort": "medium", "prompt": prompt,
                "provider": "codex", "reason": "Qwen + prompt length, Codex preference"}
    if not risk and isinstance(closest, dict) and tier != "trivial":
        try:
            small = small_edit(prompt)
        except Exception as error:  # the default head's answer stands
            small = False
            trace["small_edit_error"] = f"{type(error).__name__}: {error}"
        if small:
            trace["lowered_from"] = tier
            tier, reason = "trivial", "small, fully specified edit (four-tier model); no risk word"
    if not risk and tier in ("hard", "extreme") and bounded_question(prompt):
        trace["lowered_from"] = tier
        tier, reason = "standard", "one explanation or lookup with limited scope"
    if risk and TIERS.index(tier) < TIERS.index("hard"):
        trace["raised_from"] = tier
        tier, reason = "hard", f'risk word "{risk.group(0)}" sets the minimum to hard'
    if not risk and tier in ROUTES.get("plan", {}).get("tiers", []):
        try:
            return {**planned(prompt), "tier": tier, "reason": reason + f"; {tier} work runs in plan mode"}
        except (OSError, ValueError):
            pass  # no plan text or no usable planner: route as usual
    model, effort, skipped = choose(tier, risky=bool(risk))
    trace["skipped"] = skipped
    if skipped:
        reason += f"; skipped {', '.join(skipped)}"
    return {"tier": tier, "model": model, "effort": effective_effort(model, effort), "prompt": prompt, "reason": reason}


USAGE_FILE = "usage.jsonl"


def threads_started(model, hours):
    """How many threads this router started with the model in the last `hours` hours."""
    cutoff, count = time.time() - hours * 3600, 0
    try:
        for line in (CACHE / USAGE_FILE).read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("model") == model and row.get("t", 0) >= cutoff:
                count += 1
    except OSError:
        pass
    return count


def record_use(model, **detail):
    """Log one started thread: model plus tier, effort and thread id, so a later outcome can be matched to it."""
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        with open(CACHE / USAGE_FILE, "a") as f:
            f.write(json.dumps({"t": round(time.time()), "model": model, **detail}) + "\n")
    except OSError:
        pass  # the count is advice for later choices; never fail a launch over it


OUTCOMES = ("pass", "fail", "rework")


def record_outcome(thread, outcome):
    """Log how a routed thread turned out: pass, fail, or rework (usable, but someone had to fix it)."""
    if outcome not in OUTCOMES:
        raise ValueError("outcome must be one of " + ", ".join(OUTCOMES))
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(CACHE / USAGE_FILE, "a") as f:
        f.write(json.dumps({"t": round(time.time()), "thread": thread, "outcome": outcome}) + "\n")
    event("outcome", thread=thread, outcome=outcome)


def quota(model):
    """Return (usable, why not, fraction of quota left or None). A model is skipped when excluded, when its
    local thread budget is spent, or when its remaining_command reports less than min_remaining_percent.
    A failing command never blocks."""
    if model in ROUTES.get("exclude", []):
        return False, "excluded in routes.json", None
    limit = ROUTES.get("limits", {}).get(model)
    if not limit:
        return True, "", None
    left = None
    if "max_threads" in limit:
        hours = limit.get("per_hours", 24)
        used = threads_started(model, hours)
        if used >= limit["max_threads"]:
            return False, f"{used} of {limit['max_threads']} threads used in the last {hours} h", None
        left = 1 - used / limit["max_threads"]
    if limit.get("remaining_command"):
        try:
            out = subprocess.run(shlex.split(limit["remaining_command"]), capture_output=True, text=True, timeout=10).stdout
            remaining = float(out.strip().split()[0])
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            return True, "", left
        if remaining < limit.get("min_remaining_percent", 0):
            return False, f"{remaining:g}% remaining, below {limit.get('min_remaining_percent', 0)}%", None
        left = min(left, remaining / 100) if left is not None else remaining / 100
    return True, "", left


def model_available(model):
    """Return (usable, why not)."""
    return quota(model)[:2]


def cost_ranked(tier):
    """The tier's setting and its declared peers, cheapest first, or None when cost-aware choice is off.

    Order = expected cost / quota left: a model with half its quota left costs twice as much to use, so
    scarce quota is spared for work that needs it. Expected cost comes from costs.json (evals/outcomes/costs.py)
    and only counts entries routes.json still lists for the tier."""
    if not ROUTES.get("cost_aware"):
        return None
    try:
        rows = json.loads(COSTS_FILE.read_bytes())["tiers"][tier]
    except (OSError, ValueError, KeyError):
        return None
    allowed = {tuple(ROUTES["tiers"][tier])} | {tuple(x) for x in ROUTES.get("peers", {}).get(tier, [])}
    ranked = []
    for row in rows:
        entry = (row["model"], row["effort"])
        if entry in allowed:
            ranked.append((row["expected"] / max(quota(row["model"])[2] or 1.0, 0.05), entry))
    return [entry for _, entry in sorted(ranked)] or None


def choose(tier, *, risky=False):
    """Return (model, effort, skipped) for a tier: its own entry, then its fallbacks, then cheaper tiers."""
    chain = (cost_ranked(tier) or [tuple(ROUTES["tiers"][tier])]) + [tuple(x) for x in ROUTES.get("fallbacks", {}).get(tier, [])]
    chain += [tuple(ROUTES["tiers"][t]) for t in reversed(TIERS[:TIERS.index(tier)])]
    floor = {ROUTES["tiers"][t][0] for t in ("hard", "extreme")}  # peers are measured on ordinary work, not on risk
    skipped = []
    for model, effort in chain:
        if risky and model not in floor:
            skipped.append(f"{model} (below risk floor)")
            continue
        usable, why = model_available(model)
        if usable:
            return model, effort, skipped
        if f"{model} ({why})" not in skipped:
            skipped.append(f"{model} ({why})")
    raise ValueError("no model is available: " + "; ".join(skipped))


def thread_args(decision):
    """The provider, model and effort options of `t3 thread start` for a decision."""
    other = ROUTES["other_providers"].get(decision["model"], {})
    if decision.get("provider") == "codex":
        other = {"provider": "codex", "option": "reasoningEffort"}
    return ["--provider", other.get("provider", ROUTES["provider"]), "--model", decision["model"],
            "--option", f"{other.get('option', 'effort')}={decision['effort']}"]


def t3_command():
    """The t3 executable. which() finds t3.cmd on Windows; an explicit PATH keeps it from also searching the current folder."""
    t3 = os.environ.get("T3_ROUTER_T3", "t3")
    return shutil.which(t3, path=os.environ.get("PATH", os.defpath)) or t3


def launch(decision, project):
    effort = decision["effort"]
    command = [t3_command(), "thread", "start", project, "-", *thread_args(decision), "--json"]
    if command[0].lower().endswith((".cmd", ".bat")) and any(set("&|<>^%") & set(a) for a in command[1:]):
        raise RuntimeError("the project path has a character that the Windows command shell would run")
    began = time.time()
    try:
        result = subprocess.run(command, input=decision["prompt"], capture_output=True, encoding="utf-8", timeout=90)
    except Exception as error:
        event("tool", name="t3 thread start", argv=command[1:], model=decision["model"], effort=effort,
              error=f"{type(error).__name__}: {error}", seconds=round(time.time() - began, 2))
        raise
    event("tool", name="t3 thread start", argv=command[1:], model=decision["model"], effort=effort,
          returncode=result.returncode, stdout=result.stdout, stderr=result.stderr,
          seconds=round(time.time() - began, 2))
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[:500])
    thread = json.loads(result.stdout[result.stdout.index("{"):])["threadId"]
    if not isinstance(thread, str) or not thread.strip():
        raise ValueError("T3 returned no thread ID")
    event("launch", thread=thread, model=decision["model"], effort=effort, tier=decision.get("tier"), project=project)
    record_use(decision["model"], tier=decision.get("tier"), effort=effort, thread=thread)
    return thread


def thread_snapshot(thread, messages=40):
    """The thread's state and latest messages from `t3 thread show --json`, or an error note."""
    t3 = os.environ.get("T3_ROUTER_T3", "t3")
    command = [shutil.which(t3, path=os.environ.get("PATH", os.defpath)) or t3, "thread", "show", thread,
               "--messages", str(messages), "--json"]
    began = time.time()
    try:
        out = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=60)
        event("tool", name="t3 thread show", argv=command[1:], returncode=out.returncode,
              stderr=out.stderr, seconds=round(time.time() - began, 2))
        if out.returncode:
            return {"error": (out.stderr or out.stdout).strip()[:500]}
        data = json.loads(out.stdout[out.stdout.index("{"):])
    except Exception as error:
        return {"error": f"{type(error).__name__}: {error}"}
    state = data.get("thread", {})
    keep = ("status", "model", "runCount", "itemCount", "settled", "settledAt", "createdAt", "updatedAt", "title")
    return {"state": {k: state.get(k) for k in keep}, "messages": data.get("messages", [])}


def collect(days_back=3):
    """Log the final state and messages of routed threads that have settled and whose result is not logged yet.
    Returns how many results were logged. Threads that are still running are looked at again next time."""
    done, started = set(), {}
    for day in routerlog.days(CACHE)[-(days_back + 1):]:
        for e in routerlog.read_day(CACHE, day):
            if e.get("kind") == "result" and e.get("settled"):
                done.add(e.get("thread"))
            elif e.get("kind") == "launch":
                started[e["thread"]] = e
    logged = 0
    for thread in started:
        if thread in done:
            continue
        snap = thread_snapshot(thread)
        settled = bool(snap.get("state", {}).get("settled"))
        event("result", thread=thread, settled=settled, **snap)
        logged += settled
    return logged


def describe(decision):
    tier = decision.get("tier", "override")
    return f"{decision['model']}, effort {decision['effort']} ({tier}).\nWhy: {decision['reason']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", help="the task, or - to read stdin")
    parser.add_argument("--status", action="store_true", help="show which models the router can use right now")
    parser.add_argument("--project", default=os.getcwd())
    parser.add_argument("--dry-run", action="store_true", help="show the choice, start nothing")
    parser.add_argument("--collect", action="store_true",
                        help="log the final messages of routed threads that finished, and drop day logs past the retention")
    parser.add_argument("--outcome", nargs=2, metavar=("THREAD", "RESULT"),
                        help="record how a routed thread turned out: pass, fail or rework")
    args = parser.parse_args()
    if args.status:
        for tier in TIERS:
            for model, effort in [ROUTES["tiers"][tier]] + ROUTES.get("fallbacks", {}).get(tier, []):
                usable, why = model_available(model)
                print(f"{tier:9s} {model} {effort}: {'available' if usable else 'skipped, ' + why}")
        return
    if args.collect:
        print(f"Logged {collect()} finished thread result(s); pruned {len(routerlog.prune(CACHE))} old day log(s).")
        return
    if args.outcome:
        try:
            record_outcome(*args.outcome)
        except ValueError as error:
            parser.error(str(error))
        return
    if not args.prompt:
        parser.error("give a task, or use --status or --outcome")
    try:
        decision = decide(sys.stdin.read() if args.prompt == "-" else args.prompt, strict=args.dry_run)
    except ValueError as error:
        parser.error(str(error))
    print(describe(decision))
    if not args.dry_run:
        print("Thread:", launch(decision, args.project))


if __name__ == "__main__":
    main()
