#!/usr/bin/env bash
# Link the specialize-open-weight-model skill into the agent homes that exist on this machine.
set -euo pipefail
src="$(cd "$(dirname "$0")/../skills/specialize-open-weight-model" && pwd)"
for home in "$HOME/.claude/skills" "$HOME/.codex/skills" "$HOME/.agents/skills"; do
  [ -d "$(dirname "$home")" ] || continue
  mkdir -p "$home"
  target="$home/specialize-open-weight-model"
  if [ -e "$target" ] && [ ! -L "$target" ]; then echo "skipped $target: a real folder is already there"; continue; fi
  ln -sfn "$src" "$target" && echo "linked $target"
done
