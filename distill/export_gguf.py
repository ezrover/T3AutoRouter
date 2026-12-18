#!/usr/bin/env python3
"""Convert a merged Hugging Face model folder to a Q8_0 GGUF that llama-server can serve.

Runs on the machine that has the model (Colab after lora_finetune.py). It needs git and pip, not a llama.cpp build:
the converter script from llama.cpp writes Q8_0 directly.

  python3 export_gguf.py --merged out/merged --gguf out/router-embedding-Q8_0.gguf
"""
import argparse, hashlib, subprocess, sys, tempfile
from pathlib import Path


def run(cmd, **kw):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, check=True, **kw)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--merged", required=True)
    p.add_argument("--gguf", required=True)
    p.add_argument("--llama-cpp", help="an existing llama.cpp checkout (default: a shallow clone in a temp folder)")
    p.add_argument("--outtype", default="q8_0")
    args = p.parse_args(argv)
    root = Path(args.llama_cpp) if args.llama_cpp else Path(tempfile.mkdtemp()) / "llama.cpp"
    if not root.exists():
        run(["git", "clone", "--depth", "1", "https://github.com/ggml-org/llama.cpp", str(root)])
        run([sys.executable, "-m", "pip", "install", "-q", "-r", str(root / "requirements/requirements-convert_hf_to_gguf.txt")])
    Path(args.gguf).parent.mkdir(parents=True, exist_ok=True)
    run([sys.executable, str(root / "convert_hf_to_gguf.py"), args.merged, "--outfile", args.gguf, "--outtype", args.outtype])
    digest = hashlib.sha256(Path(args.gguf).read_bytes()).hexdigest()
    Path(args.gguf + ".sha256").write_text(f"{digest}  {Path(args.gguf).name}\n")
    print("wrote", args.gguf, digest)


if __name__ == "__main__":
    main()
