#!/usr/bin/env bash
# Build a native CPU engine and pack the verified Qwen GGUF into the provider.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${T3_ROUTER_BUILD_DIR:-${TMPDIR:-/tmp}/agents/T3AutoRouter/portable}"
mkdir -p "$work"
work="$(cd "$work" && pwd)"
assets="$(mktemp -d "$work/assets.XXXXXX")"
trap 'rm -rf "$assets"' EXIT
fetch() {
    if [[ ! -f "$2" ]]; then
        curl -fsSL "$1" -o "$2.part"
        mv "$2.part" "$2"
    fi
    python3 - "$2" "$3" <<'PY'
import hashlib, sys
h = hashlib.sha256()
with open(sys.argv[1], "rb") as f:
    for block in iter(lambda: f.read(1024*1024), b""):
        h.update(block)
if h.hexdigest() != sys.argv[2]:
    sys.exit("Checksum mismatch: " + sys.argv[1])
PY
}
fetch https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/b13435 "$work/src.tar.gz" e92b04d3a92f10f6728884f21d8787a417344e7d4b7874796e338f9de57bc0c7
src="$work/llama.cpp-b13435"
if [[ ! -d "$src" ]]; then tar -xzf "$work/src.tar.gz" -C "$work"; fi
blas=OFF
if [[ "$(uname)" == Darwin ]]; then blas=ON; fi
cmake -S "$src" -B "$work/build" -G Ninja -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF \
    -DLLAMA_CURL=OFF -DLLAMA_OPENSSL=OFF -DLLAMA_BUILD_TESTS=OFF -DGGML_METAL=OFF \
    -DLLAMA_USE_PREBUILT_UI=OFF -DLLAMA_UI_HUGGING_FACE=OFF -DLLAMA_BUILD_UI=OFF \
    -DGGML_BLAS="$blas" -DCMAKE_BUILD_TYPE=Release
cmake --build "$work/build" --target llama-server -j "${JOBS:-4}"
cp "$work/build/bin/llama-server" "$assets/"
cp "$src/LICENSE" "$assets/LICENSE-llama.cpp"
cp "$src"/licenses/LICENSE-* "$assets/"
for dir in "$src"/vendor/{cpp-httplib,wuffs,hash/*}; do
    for notice in "$dir"/LICENSE*; do
        if [[ -f "$notice" ]]; then cp "$notice" "$assets/LICENSE-$(basename "$dir")"; fi
    done
done
fetch https://www.apache.org/licenses/LICENSE-2.0.txt "$work/apache.txt" cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30
cp "$work/apache.txt" "$assets/LICENSE-Qwen"
cp "$root/LICENSE" "$assets/LICENSE-router"
model=Qwen3-Embedding-0.6B-Q8_0.gguf
cache="${T3_ROUTER_CACHE:-$HOME/.cache/t3-router}"
mkdir -p "$cache"
fetch "https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/main/$model" "$cache/$model" 06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439
cp "$cache/$model" "$assets/"
T3_ROUTER_ASSETS="$assets" bash "$root/build.sh" "${1:-$HOME/.local/bin/t3-router}"
