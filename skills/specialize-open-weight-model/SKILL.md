---
name: specialize-open-weight-model
description: "Use when asked to improve, retrain, distill, fine-tune or weight-edit the small open-weights model behind the T3 router, or any small open-weights model for one narrow job. Picks the lightest method, builds leak-free data, runs the controls and reports whether the result beats the baselines. Not for prompt tuning or ordinary application code."
---

# Specialize an open-weights model

Make a small open-weights model better at one narrow job with the lightest method that works, and prove it beat the baselines. In this repository the job is routing a prompt to a model and effort. The code is in `distill/`; run everything through `distill/distill.sh`.

## Words

Use these terms exactly; they are different methods.

| Term | Meaning here |
|---|---|
| fit a head | Train only a small layer on frozen embeddings. No base weights change. |
| distill | Train a student to match a teacher's outputs or measured outcomes. Needs a named teacher. |
| fine-tune (LoRA) | Train low-rank adapters on the base weights from labelled data. |
| weight-space edit | Change weights directly in closed form, no training. Experimental. |
| specialize | The umbrella word for all of the above. |

Call something "distilled" only when a teacher signal was the training target. Call something "fine-tuned" only when base weights were trained. Never describe the shipped router as either until a run in `distill/` has passed the gates below.

## Choose the method

Go up one rung only when the rung below is measured and not enough.

1. Fit a head (`distill.sh heads`). No GPU, minutes.
2. Fine-tune with LoRA (`distill.sh train`). Colab GPU, then GGUF.
3. Weight-space edit (`distill.sh wsp`). Experimental; run it only as a comparison.

## Steps

1. Read `SPECS.md` and `docs/router-training.md`. State the task, the baseline, the exit criterion and the licence of the base model before spending anything.
2. `distill/distill.sh doctor`, then `distill/distill.sh data`. Read `manifest.json`: counts, dropped rows, warnings. If it warns the label is almost constant, stop and say what data is missing; do not train.
3. `distill/distill.sh heads`. A head that does not beat the majority class, prompt length and the shuffled-label control has learned nothing.
4. To fine-tune: run `distill/distill.sh train --fold 0 --control none`, then the same with `--control shuffle` and `--control uniform`, and over several folds. Compare held-out accuracy. A gain counts only if it survives the controls.
5. `distill/distill.sh parity` must pass before any router measurement. Then `distill/distill.sh score` and compare the sealed-set accuracy with the shipped model.
6. Install only if it wins: set `T3_ROUTER_MODEL_FILE` to the GGUF. Do not change `examples.json` or the sealed set to make a number look better.

## Gates (a run fails if any is missing)

- Splits are grouped by theme (`build_dataset.py` does this). Never split by row.
- The sealed set (`sealed.jsonl`, from `evals/holdout.json`) is never trained on or used to choose settings. Tune on folds.
- Labels come from outcomes (`evals/outcomes`) where possible, not from opinion.
- Report intervals over independent groups, every run including failures, and what was not measured.
- Pin the base model revision (`--revision`), record SHA-256 of data and artifacts, reload the artifact and compare outputs (`parity`).
- Release every Colab machine: `distill.sh` does it with a trap; confirm with `colab sessions`. Never stop a session you did not start.
- Keep private prompts out of the repository and off cloud machines unless the owner approves.
- Keep the router's risk-word floor and `!` overrides in code. A learned model may raise a tier, never lower it below the floor.

## Weight-space edits

`distill/wsp.py` enforces the arena rules in code: no training, a forward-pass budget (35 for a new skill, 20 for habit removal), `embed_tokens`, `lm_head` and the final norm locked, sparse diff with SHA-256, verified rollback. Run `distill.sh wsp-selftest` first. Score the edit with `fit_heads.py --embeddings`, against the unedited model. One similar edit failed on a structured-output task, so treat a pass as a finding to repeat, not a result.

## Report

Say: method, base model and revision, data counts and dropped rows, scores next to every control, parity result, artifact hashes, cost and time, Colab release check, and what remains unverified. If it did not beat the baselines, say so first.
