# Rules for working in this repository

Agent-facing. `SPECS.md` lists what the router must do and what has been verified. `harness/AGENTS.md` is the router's own runtime instruction; do not merge the two.

## Decide by evidence

- Choose the model first. Default to medium effort. Raise effort only after a measured failure or an explicit override. Run `python3 evals/outcomes/analyze.py` before changing `harness/skill/t3-router/routes.json`.
- A change to routing needs a before and after number from `evals/run.py` or `evals/outcomes`, and from `evals/outcomes/repository_policy.py` (real repository tasks): the outcome grid is saturated and cannot show a repository regression. Do not tune on `evals/holdout.json`.
- State the objective before tuning: maximise pass rate minus a cost term (seconds or dollars), with the risk floor as a hard constraint. A router that wins on accuracy alone can still overpay.
- Weigh cost with quality: among models you judge equally capable, choose the lowest expected cost (run cost plus failure rate times the follow-on work), divided by the quota left. `evals/outcomes/costs.py` computes it and `routes.json` `peers` declares who competes: only models priced from real tokens, and not for a tier where repository evidence on the same model generation disagrees with the self-contained grid. R8's repository grades are for the 4.6 models, so they cannot rank the 5.5 models; do not cite them for a 5.5 choice. Measure tokens, not seconds: price times seconds overstated Fable at medium by three times (`evals/outcomes/usage_cost.py`). List prices alone mislead: Fable 5.2 and GPT-6.3 Astra list at the same price, so the saving comes from effort and tokens used.
- Do not add automatic escalation, retry on a stronger model or a cascade until `python3 evals/outcomes/rescue.py` shows rescues clearly beating harms for that pair. A cascade also pays for the cheap attempt, so it saves money only when the escalation rate stays below 1 minus the cheap-to-strong price ratio.
- Judge a classifier on a set where cheap settings fail. Where every setting passes (T7 in `SPECS.md`), accuracy against author-assigned tiers measures opinion, not need. Keep the length-only and majority-class controls beside any feature that tracks prompt size.
- Say "distilled" only when a teacher signal was the training target, and "fine-tuned" only when base weights were trained. The shipped router uses neither; see `docs/router-training.md`. Do not write otherwise in docs, the site or the README until `SPECS.md` says TR-GATE has passed.

## Change code

- While working, run only the test files the change touches (`python3 -B -m unittest tests/test_<name>.py`). Once, after every task is finished, one independent review is done and its fixes are rechecked (owner, 2026-12-25): `QA_FULL_RUN="final run, all tasks reviewed" python3 -B -m unittest discover -s tests`, then `bash build.sh` if `harness/` changed, then `python3 docs/_src/build.py` if docs changed.
- Routing and quota behaviour lives in `harness/skill/t3-router/t3route.py`. Keep the risk-word floor and the `!` overrides in code; a learned model may raise a tier, never lower it below the floor. Tier changes go in `TIER_RULES`, with the risk floor last. Within a decision, ask about quota only through its one `quota_checker()`.
- The embedding engine (model files, ports, locks, start and stop) lives in `engine.py`, the only owner of `CACHE`. Patch `engine.X` in tests; `t3route` does not re-export it.
- The privacy gate must pass before any commit: `node scripts/privacy/privacy-gate.mjs --staged`. Use `example.com` for fixture emails and placeholders for paths.
- Never commit or push without an explicit request.

## Train or edit a model

Load `skills/specialize-open-weight-model/SKILL.md` and use `distill/distill.sh`. Non-negotiable:

- Splits are grouped by theme. The sealed set is never trained on or used to choose settings.
- Every training claim is shown next to its controls: majority class, prompt length, shuffled labels, uniform targets.
- Pin base model revisions, record SHA-256 of data and artifacts, and pass `distill.sh parity` before measuring a GGUF.
- Release every Colab machine you start and confirm with `colab sessions`. Never stop one you did not start.
- Weight-space edits stay inside `distill/wsp.py`'s arena. Report a pass as a finding to repeat.
- Private prompts stay out of the repository and off cloud machines unless the owner approves.
