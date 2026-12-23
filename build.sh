#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:-$HOME/.local/bin/t3-router}"
mkdir -p "$(dirname "$out")"
tmp="$(mktemp -d "$(dirname "$out")/.router.XXXXXX")"
trap 'rm -rf "$tmp"' EXIT
python3 "$here/vendor/harnessify/scripts/build.py" --agent claude --name t3-router \
  --out "$tmp/t3-router" --agents-md "$here/harness/AGENTS.md" \
  --skill "$here/harness/skill/t3-router" --hooks "$here/harness/hooks"
python3 "$here/scripts/pack.py" "$tmp/t3-router" ${T3_ROUTER_ASSETS:+"$T3_ROUTER_ASSETS"}
mv "$tmp/t3-router" "$out"
ln -sf "$(basename "$out")" "$(dirname "$out")/t3-router-acp"
echo "Installed $out (and $(dirname "$out")/t3-router-acp)"
