"""Runs on the Colab VM (uploaded and executed by distill.sh). Reads the job from ARGS, writes /content/result.tgz.

Jobs are chosen by the first argument:  train ... | wsp ...
Files uploaded next to this script: lora_finetune.py or wsp.py, export_gguf.py, dataset.jsonl, sealed.jsonl.
"""
import os, shlex, shutil, subprocess, sys, tarfile
os.chdir("/content")
args = shlex.split(os.environ.get("ARGS", ""))


def run(*cmd):
    """Run a command and stream its output into this cell, so a failure shows its real error."""
    print("+", " ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        print(line, end="", flush=True)
    if proc.wait():
        raise SystemExit(f"command failed with exit {proc.returncode}: {' '.join(cmd)}")


out = "/content/out"
if os.path.exists("/content/lora_finetune.py") and not os.path.exists("/content/wsp.py"):
    run(sys.executable, "lora_finetune.py", "--data", "dataset.jsonl", "--out", out, *args)
    run(sys.executable, "export_gguf.py", "--merged", f"{out}/merged", "--gguf", f"{out}/router-embedding-Q8_0.gguf")
    shutil.rmtree(f"{out}/merged")  # the GGUF replaces it; keep the download small
else:
    os.makedirs("data", exist_ok=True)
    for f in ("dataset.jsonl", "sealed.jsonl"):
        shutil.copy(f, f"data/{f}")
    run(sys.executable, "wsp.py", "run", "--data", "data", "--out", out, *args)
with tarfile.open("/content/result.tgz", "w:gz") as tar:
    tar.add(out, arcname=".")
print("packed /content/result.tgz")
