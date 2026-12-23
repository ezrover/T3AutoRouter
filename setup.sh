#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out="${1:-$HOME/.local/bin/t3-router}"
case "$(uname -s)" in
  MINGW*|MSYS*)
    out="${out%.exe}"
    mkdir -p "$(dirname "$out")"
    compiler="$(cygpath -u "$WINDIR")/Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    tmp="$(mktemp -d "$(dirname "$out")/.setup.XXXXXX")"
    trap 'rm -rf "$tmp"' EXIT
    bash build.sh "$tmp/t3-router"
    # The launcher runs this exact interpreter, never a "python" found by searching.
    python3 -c 'import sys; open(sys.argv[1], "w", encoding="utf-8").write(
        "partial class Shim { const string Python = @\"%s\"; }\n" % sys.executable.replace(chr(34), chr(34) * 2))' \
      "$(cygpath -aw "$tmp/python.cs")"
    MSYS2_ARG_CONV_EXCL='*' "$compiler" /nologo "/out:$(cygpath -aw "$tmp/t3-router.exe")" \
      "$(cygpath -aw scripts/windows/t3-router-shim.cs)" "$(cygpath -aw "$tmp/python.cs")"
    "$tmp/t3-router.exe" --router-engine status
    python3 -c 'import os, sys; os.replace(*sys.argv[1:])' "$(cygpath -aw "$tmp/t3-router")" "$(cygpath -aw "$out")"
    if ! cmp -s "$tmp/t3-router.exe" "$out.exe"; then
      python3 -c 'import os, sys; os.replace(*sys.argv[1:])' "$(cygpath -aw "$tmp/t3-router.exe")" "$(cygpath -aw "$out.exe")"
    fi
    if ! cmp -s "$out.exe" "$(dirname "$out")/t3-router-acp.exe" 2>/dev/null; then
      cp -f "$out.exe" "$(dirname "$out")/t3-router-acp.exe"
    fi
    echo "Installed $out.exe (and $(dirname "$out")/t3-router-acp.exe)"
    ;;
  *) bash scripts/portable.sh "$out" ;;
esac
