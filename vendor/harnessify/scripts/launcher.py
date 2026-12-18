"""Runs inside the built harness: unpack the bundle, then exec the agent."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

KEEP_SECONDS = 7 * 24 * 3600
HELD = []  # Windows: open in-use markers, kept for the life of this launcher


def unpack(archive, dest):
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if info.filename.startswith("bundle/") and not info.is_dir():
                target = dest / info.filename[len("bundle/"):]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(info))
                target.chmod((info.external_attr >> 16) & 0o777 or 0o644)


def lock(bundle, flags):
    """Lock a build. The descriptor survives exec, so a live session keeps holding it."""
    fd = os.open(bundle.parent / f"{bundle.name}.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, flags)
    except OSError:
        os.close(fd)
        return None
    os.set_inheritable(fd, True)
    return fd


def hold(bundle):
    """Mark a build in use. POSIX: a shared lock that survives exec. Windows: an open marker,
    which no other process can rename away while this launcher lives."""
    if fcntl:
        lock(bundle, fcntl.LOCK_SH)
    else:
        HELD.append(open(bundle.parent / f"{bundle.name}.lock", "a"))


@contextmanager
def exclusive(path):
    """One installer at a time for a build, so a repair never moves another launch's fresh copy."""
    with open(path, "a+b") as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
        else:
            while True:
                try:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(.1)
        try:
            yield
        finally:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_UN)
            else:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def retire(build):
    """Windows: remove a build unless a live launcher holds its marker open. Files a running
    program still uses (an engine started from the build) stay in the trash folder, which a
    later prune removes once it is old and free."""
    marker = build.parent / f"{build.name}.lock"
    trash = Path(tempfile.mkdtemp(prefix=".trash-", dir=build.parent))
    try:
        if marker.exists():
            os.replace(marker, trash / "marker")
        build.rename(trash / "build")
    except OSError:
        shutil.rmtree(trash, ignore_errors=True)
        return
    shutil.rmtree(trash, ignore_errors=True)


def prune(current):
    for other in current.parent.iterdir():
        try:
            if other == current or not other.is_dir() or time.time() - other.stat().st_mtime < KEEP_SECONDS:
                continue
        except OSError:  # renamed or removed by a parallel launch
            continue
        if fcntl:
            fd = lock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if fd is None:
                continue
            shutil.rmtree(other, ignore_errors=True)
            os.close(fd)
        else:
            retire(other)
        (other.parent / f"{other.name}.install").unlink(missing_ok=True)


def install(archive, bundle):
    bundle.parent.mkdir(parents=True, exist_ok=True)
    hold(bundle)
    with exclusive(bundle.parent / f"{bundle.name}.install"):
        if not (bundle / ".complete").exists():
            # Unpack beside the target and rename, so a parallel launch never sees half a bundle.
            staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=bundle.parent))
            unpack(archive, staging)
            (staging / ".complete").touch()
            if bundle.exists():  # leftovers of a damaged build
                bundle.rename(tempfile.mkdtemp(prefix=".damaged-", dir=bundle.parent) + "/old")
            staging.rename(bundle)
    os.utime(bundle)
    prune(bundle)


def link(path, source):
    """Point path at source, atomically. A real file there is the agent's own and is kept aside."""
    if source == path:  # a nested harness inherits this home; never link a file to itself
        return
    if path.exists() and not path.is_symlink():
        path.rename(path.with_name(f"{path.name}.replaced-{int(time.time())}"))
    if source.exists():
        temp = path.with_name(f".{path.name}.{os.getpid()}")
        temp.symlink_to(source)
        os.replace(temp, path)
    elif path.is_symlink():
        path.unlink(missing_ok=True)


def claude(meta, root, bundle, env):
    # A one-shot run otherwise kills background subagents after ten minutes.
    env.setdefault("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS", "0")
    # The user's own notes and the skills shipped with Claude Code; set to 0 to get them back.
    env.setdefault("CLAUDE_CODE_DISABLE_AUTO_MEMORY", "1")
    env.setdefault("CLAUDE_CODE_DISABLE_BUNDLED_SKILLS", "1")
    # Inherited from a parent session, this loads the user's own mods past --setting-sources "".
    env.pop("CLAUDE_CODE_PLUGIN_DIRS", None)
    args = []
    for key in ("model", "effort"):
        if key in meta:
            args += [f"--{key}", meta[key]]
    if (bundle / "context").is_dir():
        # A host such as T3 Code replaces --append-system-prompt; a CLAUDE.md folder survives it.
        env["CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD"] = "1"
        args += ["--add-dir", str(bundle / "context")]
    # The fixed flags come last, so a list-valued one above cannot swallow the user's prompt.
    return [*args, *meta.get("args", []), "--setting-sources", "", "--plugin-dir", str(bundle / "plugin"),
            "--strict-mcp-config"]


def codex(meta, root, bundle, env):
    home = root / "codex-home"  # persists sessions and hook trust across rebuilds
    skills = home / "skills"
    home.mkdir(parents=True, exist_ok=True)
    if skills.is_symlink():  # layout of earlier launchers
        skills.unlink()
    skills.mkdir(exist_ok=True)  # real, because Codex adds its own .system folder
    wanted = {p.name: p for p in (bundle / "plugin" / "skills").glob("*")}
    for old in skills.iterdir():
        if old.is_symlink() and old.name not in wanted:
            old.unlink(missing_ok=True)
    for name, source in wanted.items():
        link(skills / name, source)
    link(home / "AGENTS.md", bundle / "context" / "AGENTS.md")
    link(home / "hooks.json", bundle / "plugin" / "hooks" / "hooks.json")
    login(home, Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")))
    env["CODEX_HOME"] = str(home)
    args = [f"--model={meta['model']}"] if "model" in meta else []
    if "effort" in meta:
        args.append(f"--config=model_reasoning_effort={json.dumps(meta['effort'])}")
    return args + meta.get("args", [])


def pi(meta, root, bundle, env):
    home = root / "pi-home"
    home.mkdir(parents=True, exist_ok=True)
    user = Path(os.environ.get("PI_CODING_AGENT_DIR", Path.home() / ".pi" / "agent"))
    login(home, user)
    if (user / "models.json").exists():
        link(home / "models.json", user / "models.json")
    env["PI_CODING_AGENT_DIR"] = str(home)
    args = ["--no-extensions", "--no-skills", "--no-prompt-templates", "--no-context-files", "--no-approve"]
    for skill in sorted((bundle / "plugin" / "skills").glob("*")):
        args += ["--skill", str(skill)]
    for extension in sorted((bundle / "plugin" / "hooks").glob("*.[jt]s")):
        args += ["--extension", str(extension)]
    if (bundle / "context").is_dir():
        args += ["--append-system-prompt", str(bundle / "context" / "AGENTS.md")]
    for key, flag in (("model", "--model"), ("effort", "--thinking")):
        if key in meta:
            args += [flag, meta[key]]
    return args + meta.get("args", [])


def login(home, user):
    """Share the user's login, unless the harness has one of its own."""
    auth = home / "auth.json"
    if auth.is_symlink() or not auth.exists():
        link(auth, user / "auth.json")


def main():
    archive = Path(sys.argv[0]).resolve()
    with zipfile.ZipFile(archive) as z:
        meta = json.loads(z.read("meta.json"))
    agent = meta["agent"]
    # An explicit PATH: on Windows which() would otherwise also search the current folder.
    binary = shutil.which(agent, path=os.environ.get("PATH", os.defpath))
    if not binary:
        sys.exit(f"{meta['name']}: '{agent}' is not installed or not on PATH")

    root = Path(os.environ.get("AGENT_HARNESS_HOME", Path.home() / ".agent-harness")) / meta["name"]
    bundle = root / "builds" / meta["digest"]
    install(archive, bundle)
    env = dict(os.environ, HARNESS_ROOT=str(bundle), HARNESS_HOOKS=str(bundle / "plugin" / "hooks"))
    # Launcher arguments come first, so a flag given at run time wins.
    args = {"claude": claude, "codex": codex, "pi": pi}[agent](meta, root, bundle, env)
    command = [binary, *args, *sys.argv[1:]]
    if os.name == "nt":  # exec on Windows returns to the host at once and drops its pipes
        sys.exit(subprocess.run(command, env=env).returncode)
    os.execve(binary, command, env)


main()
