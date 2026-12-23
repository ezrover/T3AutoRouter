"""The local embedding engine: which model to serve, and one shared server started, watched and stopped safely.

This module is the only owner of CACHE and of the engine's names. Callers and tests use `engine.X`; t3route does not
re-export them, so a patch aimed at the old place fails instead of silently doing nothing."""
import functools, hashlib, http.client, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("T3_ROUTER_CACHE", Path.home() / ".cache/t3-router"))
PORTS = {"0.6B": 8767, "4B": 8768, "custom": 8769}  # one each, so a server still running the other model is never reused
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
