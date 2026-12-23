"""Add router commands and optional offline assets to the Claude zipapp."""
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

target = Path(sys.argv[1])
assets = Path(sys.argv[2]) if len(sys.argv) > 2 else None
with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
    result = Path(tmp) / "router"
    result.write_bytes(b"#!/usr/bin/env python3\n")
    with zipfile.ZipFile(target) as src, zipfile.ZipFile(result, "a") as dst:
        meta = json.loads(src.read("meta.json"))
        digest = hashlib.sha256(meta["digest"].encode())
        for entry in src.infolist():
            if entry.filename not in ("__main__.py", "meta.json"):
                dst.writestr(entry, src.read(entry))
        code = src.read("__main__.py").rstrip()
        if not code.endswith(b"\nmain()"):
            sys.exit("unexpected harness launcher")
        commands = Path(__file__).with_name("router_cli.py").read_bytes()
        dst.writestr("__main__.py", code[:-6] + commands)
        if assets:
            for path in sorted(assets.iterdir()):
                digest.update(path.name.encode())
                with path.open("rb") as f:
                    for block in iter(lambda: f.read(1024*1024), b""):
                        digest.update(block)
                dst.write(path, "bundle/lib/" + path.name)
        meta["digest"] = digest.hexdigest()[:16]
        dst.writestr("meta.json", json.dumps(meta))
    result.chmod(0o755)
    os.replace(result, target)
