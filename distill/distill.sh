#!/usr/bin/env bash
# One entry point for building, training, exporting and scoring a router decision model.
# Read distill/README.md first. Stages that need no GPU run on this machine; training runs on a rented Colab GPU
# that is always released again (trap), whether the job succeeds or fails.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/.." && pwd)"
work="${DISTILL_WORK:-${TMPDIR:-/tmp}/t3-distill}"
gpu="${DISTILL_GPU:-T4}"
python="${PYTHON:-python3}"

usage() {
  cat <<'EOF'
usage: distill/distill.sh STAGE [options]

  doctor                      check what this machine has (python, numpy, llama-server, colab)
  data                        build dataset.jsonl, sealed.jsonl and manifest.json from the repository's own files
  heads                       fit heads on frozen embeddings and print them against the controls (no GPU)
  train [--fold N] [--control none|shuffle|uniform] [--epochs N] [--smoke]
                              LoRA fine-tune on a Colab GPU, merge, export a Q8_0 GGUF, download it, release the GPU
  parity                      check the downloaded GGUF reproduces the Hugging Face embeddings (no GPU)
  score                       fit heads on the trained model and compare with the shipped one (no GPU)
  wsp [--strength X]          gradient-free weight edit on a Colab GPU, then score before and after
  wsp-selftest                prove the weight-edit arena rules locally (numpy only)
  tiny|direct                 screen small encoders or chat models on development prompts
  probe                       compare small encoder edits on grouped folds on Colab
  correct                     test margin corrections on MiniLM-L12 on Colab
  tiny-score                  summarize development scores from the downloaded runs
  qwen_capture               capture Qwen's final projection on development prompts
  qwen_edit [--selective | --compare-full]  replay edits or check full-model predictions
  qwen_verify                verify the selective edit in the full Qwen model
  model_loop                 stop Qwen edits on the first tie or loss in solved tasks
  repositories               prepare paired CodeRouterBench outcomes in a separate workspace
  export-router              verify grouped predictions and refit the hybrid head
  repository_loop [--length | --profiles] compare Qwen edits with length or task profiles
  install-skill               link the agent skill into Claude Code, Codex and ~/.agents

Environment: DISTILL_WORK (default $TMPDIR/t3-distill), DISTILL_GPU (T4, L4, A100), PYTHON.
EOF
}

need() { command -v "$1" >/dev/null 2>&1 || { echo "missing: $1 ($2)" >&2; exit 1; }; }

colab_job() {  # colab_job NAME SCRIPT FILES... -- ARGS... ; leaves results in $work/NAME.tgz
  local name="$1" script="$2"; shift 2
  local files=() args=()
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do files+=("$1"); shift; done
  [ $# -gt 0 ] && shift
  args=("$@")
  need colab "uv tool install google-colab-cli, then sign in as described in the colab-operator skill"
  local session="t3-distill-$name-$$"
  trap 'colab stop -s "$session" >/dev/null 2>&1 || true' EXIT
  colab new -s "$session" --gpu "$gpu"
  colab install -s "$session" transformers peft accelerate sentencepiece numpy gguf pyarrow
  colab upload -s "$session" "$script" "/content/$(basename "$script")"
  for f in "${files[@]}"; do colab upload -s "$session" "$f" "/content/$(basename "$f")"; done
  colab exec -s "$session" --timeout 0 --env "ARGS=${args[*]-}" -f "$here/colab_runner.py"
  colab download -s "$session" /content/result.tgz "$work/$name.tgz"
  colab stop -s "$session"
  trap - EXIT
  echo "released $session; results in $work/$name.tgz"
}

stage="${1:-}"; shift || true
mkdir -p "$work"
case "$stage" in
  export-router)
    "$python" -B "$here/export_router.py" "$work" ;;
  repository_loop)
    "$python" -B "$here/repository_loop.py" "$work" "$@" ;;
  repositories)
    "$python" -B "$repo/evals/outcomes/repositories.py" "$work" ;;
  model_loop)
    "$python" -B "$here/model_loop.py" "$work" ;;
  qwen_edit)
    "$python" -B "$here/qwen_edit.py" "$work" "$@" ;;
  tiny-score)
    "$python" -B "$here/tiny_score.py" "$work" ;;
  tiny|direct|probe|correct|qwen_capture|qwen_verify)
    test -s "$work/data/dataset.jsonl"
    arm="${AGENTS_HOME:?}/skills/colab-operator/scripts/colab_autostop.py"
    test -s "$arm"
    session="tiny-router-$$"
    trap 'colab stop -s "$session"' EXIT
    colab new -s "$session" --gpu "$gpu"
    colab exec -s "$session" --timeout 60 -f "$arm" || colab exec -s "$session" --timeout 60 -f "$arm"
    colab upload -s "$session" "$work/data/dataset.jsonl" /content/dataset.jsonl
    colab upload -s "$session" "$here/wsp.py" /content/wsp.py
    if [ "$stage" != direct ] && [ "$stage" != qwen_capture ]; then
      for f in fit_heads.py tiny_score.py; do
        colab upload -s "$session" "$here/$f" "/content/$f"
      done
    fi
    script="$stage"
    if [ "$stage" = qwen_verify ]; then
      colab upload -s "$session" "$here/qwen_edit.py" /content/qwen_edit.py
      script=qwen_capture
    fi
    if [ "$stage" = correct ]; then script=probe; fi
    colab exec -s "$session" --timeout 0 --env "EXPERIMENT=$stage" -f "$here/$script.py"
    colab download -s "$session" "/content/$stage.npz" "$work/$stage.npz"
    colab stop -s "$session"
    trap - EXIT ;;
  doctor)
    for tool in "$python" llama-server colab git; do
      if command -v "$tool" >/dev/null 2>&1; then echo "ok       $tool"; else echo "missing  $tool"; fi
    done
    "$python" -c "import numpy; print('ok       numpy', numpy.__version__)" 2>/dev/null || echo "missing  numpy (pip install numpy)"
    echo "work folder: $work" ;;
  data)
    "$python" "$here/build_dataset.py" --out "$work/data" "$@" ;;
  heads)
    "$python" "$here/fit_heads.py" --data "$work/data" "$@" ;;
  train)
    [ -f "$work/data/dataset.jsonl" ] || { echo "run: distill/distill.sh data" >&2; exit 1; }
    colab_job train "$here/lora_finetune.py" "$work/data/dataset.jsonl" "$here/export_gguf.py" "$here/swe_decision.py" -- "$@"
    mkdir -p "$work/model" && tar xzf "$work/train.tgz" -C "$work/model"
    cat "$work/model/report.json"
    echo "model: $work/model/router-embedding-Q8_0.gguf"
    echo "next: distill/distill.sh parity && distill/distill.sh score" ;;
  parity)
    T3_ROUTER_MODEL_FILE="$work/model/router-embedding-Q8_0.gguf" "$python" "$here/parity.py" --reference "$work/model/reference_embeddings.json" ;;
  score)
    mkdir -p "$work/custom"
    cp "$work/data/dataset.jsonl" "$work/data/sealed.jsonl" "$work/custom/"
    T3_ROUTER_MODEL_FILE="$work/model/router-embedding-Q8_0.gguf" "$python" "$here/fit_heads.py" --data "$work/custom" "$@" ;;
  wsp)
    [ -f "$work/data/dataset.jsonl" ] || { echo "run: distill/distill.sh data" >&2; exit 1; }
    colab_job wsp "$here/wsp.py" "$work/data/dataset.jsonl" "$work/data/sealed.jsonl" -- "$@"
    mkdir -p "$work/wsp" && tar xzf "$work/wsp.tgz" -C "$work/wsp"
    for side in before after; do
      "$python" "$here/fit_heads.py" --data "$work/data" --embeddings "$work/wsp/embeddings_$side.npz" --out "$work/wsp"
    done
    echo "compare tier.sealed_exact and cheap_ok in $work/wsp/metrics-embeddings_before.json and ..._after.json" ;;
  wsp-selftest)
    "$python" "$here/wsp.py" selftest ;;
  install-skill)
    "$here/install-skill.sh" ;;
  ""|-h|--help|help)
    usage ;;
  *)
    usage >&2; exit 2 ;;
esac
