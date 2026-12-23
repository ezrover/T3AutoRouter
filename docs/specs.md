# Specs and what is verified

What the router must do, and what has been verified. Status words: **verified** (a check ran and passed, named in the row), **built** (code exists, no end-to-end proof yet), **not met** (a stated target that has not been reached).

Wording rule: nobody may call the shipped router "distilled" or "fine-tuned" until the TR-GATE row says **verified**.

## Routing

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| R1 | One message becomes one Claude model plus effort, chosen on this machine, and starts a T3 thread. | verified | `tests/test_router.py`; live use |
| R2 | The router chat runs no model: the hook blocks the message and `deny.py` denies every tool. | verified | `tests/test_router.py` hook cases |
| R3 | `!haiku`, `!sonnet`, `!opus`, `!fable`, `!gemini [effort]` override the classifier. | verified | `tests/test_router.py` |
| R4 | A risk word floors the tier at hard. A learned model may raise a tier, never lower it below the floor. | verified | `tests/test_router.py` |
| R5 | Classifier failure routes to standard. | verified | `tests/test_router.py` |
| R6 | Tier table lives in `routes.json`. Choose the model by task first. All four tiers default to medium effort. | verified | `evals/outcomes` (70 valid tasks; 12 settings on the first 54) |
| R7 | Optional four-tier classifier accuracy on the historic holdout was 180/200 (0.6B CPU), 191/200 (4B GPU). | verified | `T3_ROUTER_POLICY=tiers python3 evals/run.py` |
| R8 | The default head uses Qwen3-Embedding-0.6B plus log prompt length. It ranks the configured solver families and retains overrides and the risk floor. | verified | `tests/test_hybrid.py`, `evals/results/routing/runtime.json` |
| R9 | The portable CLI includes a CPU engine and embedding weights. An external loopback API can replace them. | verified on Intel macOS with llama.cpp | `evals/results/routing/portable.json`, `tests/check_bundle.py` |
| R10 | Concurrent requests start one local engine per cache and port. It stays warm across chats. Stop targets only the managed child. A killed helper takes its engine with it on Windows and Linux; an engine that stops answering is replaced. | verified on Intel macOS; Windows 11 and Linux (WSL) with a stand-in server; `check_engine.py` on Windows 11 with llama.cpp | `tests/check_engine.py`, `tests/test_hybrid.py`, `tests/test_engine.py` |
| R11 | The router does not escalate on failure. A stronger setting is not reliably a rescue: Haiku low to Sonnet medium rescues 5 tasks and harms 1 of 70; Sonnet to Opus medium rescues 1 and harms 3; Sonnet to Fable medium 1 and 1 of 68; raising effort rescues 0 of 54. | verified | `python3 evals/outcomes/rescue.py` on `evals/outcomes/results.jsonl` |
| R12 | With `cost_aware` on, a tier picks the cheapest declared peer by expected cost (run cost plus failure rate times `failure_cost_runs`), divided by quota left; a peer must not lose more than `peer_max_net_harm` tasks net to the tier's own setting; risky prompts use only the tier's own models, and any peer substitution is named in the decision reason and trace. **On, with Sonnet 5.6 at medium as the peer for the extreme tier; hard stays on Opus 5.6.** (`routes.json` targets `claude-sonnet-5-6` and `claude-opus-5-6`, using the recorded `5-5` grid rows as `EVIDENCE` in `evals/outcomes/costs.py` until `5-6` is re-measured.) Putting Sonnet in `peers.hard` sent every non-risky hard prompt to Sonnet, dropping `repository_policy.py` from 110 (109 with the small-edit rule) to 76 of 152 repository tasks and contradicting `SKILL.md`. On the saturated 70-task self-contained grid, author-tier `cost-aware` passes 68/70 at 1.49 sonnet-medium runs per task against `tier-map` 67/69 at 2.60 (with `peers.hard` removed; previously 69/70 at 0.87). Peers are limited to models priced from real tokens: Gemini leaves no token counts, and Astra and Sol are priced once the Codex quota returns (a run was scheduled for 2026-12-19 09:30, but `results-tokens.jsonl` holds no Astra or Sol row as of 2026-12-21; they join `peers` only after a run passes the same test). | verified on the recorded grid | `python3 evals/outcomes/costs.py --write`: `cost-aware` 68/70 at 1.49 sonnet-medium runs per task (`tier-map` 67/69 at 2.60); `hard` stays on `opus-medium` (restoring `repository_policy.py` from 76/152 to 109/152 with the small-edit rule, 110/152 head alone). `tests/test_router.py` CostAware. |
| R13 | `t3route.py --outcome THREAD pass\|fail\|rework` logs how a routed thread ended next to its launch row. `costs.py` replaces a setting's grid failure rate with the observed rate once 30 threads are tagged. | verified | `tests/test_router.py` CostAware, `tests/test_usage_cost.py` ObservedRates |
| R14 | `!plan [effort] task` starts the planner model (Opus) with `plan.md`: split the task, write failing-capable checks first, hand parts to the cheapest listed worker, verify each result independently, fix in up to three rounds and move a part up only after two identical failures. `routes.json` `plan.tiers` stays empty: plan mode does not pay. | verified (does not pay) | Outcome grid, 6 decomposable tasks plus 52 small ones: plan with an Opus planner 58 of 58 passed at $0.48-0.57 per task, no cheaper than Opus alone ($0.47-0.54); with a Sonnet planner 6 of 6 at $0.23, the same as Sonnet alone. It delegated on 2 of 64 runs. Haiku at medium passed the same 6 decomposable tasks at $0.03 each. `tests/test_router.py` PlanMode. |
| R15 | A short, fully specified edit with no risk word goes to Haiku. The default head only ranks Sonnet against Opus, so it could not reach the trivial tier: a typo fix went to Opus. The four-tier ridge model on `examples.json` now lowers a prompt to trivial when it says so, but only for a prompt no longer than its longest training example (it never saw longer ones). It never raises a tier; the risk floor and `!` overrides come first, and a failure leaves the head's answer. | verified | `tests/test_hybrid.py`; `python3 evals/run.py` trivial 0/50 to 32/50, too-high 93 to 59 of 200, hard or extreme too low unchanged at 55 of 100; `python3 evals/outcomes/repository_policy.py`: 152 repository tasks solved 110 by the head alone and 109 with the rule (1 task sent to Haiku, ungraded). An earlier version without the length limit sent 15 of 152 repository tasks to Haiku (95 solved) and was withdrawn. |
| R16 | `t3-router --router-swarm swarm.json [--run]` (opt-in, from a terminal) runs parts you delimit: each part is routed on its own (`!` overrides honoured, a risk word anywhere floors every member), runs in its own project copy, may change only the paths it owns, and is accepted only if its check and the integration check pass on the assembled tree. Two parts may not own overlapping paths. Nothing is written to your project; the assembled tree goes to a new folder. A cost preview comes first and `budget` refuses an over-budget plan. | built; **not shown to pay** | `tests/test_swarm.py` (mutation-checked: scope, risk floor, gate, overlap and write-back each fail a test when removed); `python3 evals/outcomes/swarm_gate.py`: 33 cases over g01-g06, 0 false accepts, 0 false rejects. Run live once on 2 Haiku-low parts (both checks and the integration check passed, project unchanged); no larger live run. Independent studies find coordinated coding agents cost 1.4 to 7 times more for the same pass rate; replaying the router on g01-g06 (27 parts; an earlier replay of 26 of them picked Sonnet medium for 25 and Haiku for 1), while Haiku medium alone passes each whole task for $0.03, so per-part routing has nothing to choose between on these tasks. Offline, Haiku low or medium with a test to pick the winner passes 59 of 60 against 57 for either alone, but failures follow the task, and a real swarm has no hidden test. |

## Quota and exclusion

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| Q1 | `exclude` removes models from selection. | verified | `tests/test_router.py` Availability |
| Q2 | `limits.<model>.max_threads` per `per_hours` (default 24) skips a model that used its budget. Only real launches count. | verified | Availability tests |
| Q3 | `limits.<model>.remaining_command` + `min_remaining_percent` skips a model below the floor. The command runs without a shell, 10 s timeout, fails open, and runs at most once per model in one decision. | verified | Availability and CostAware tests |
| Q4 | A skipped tier falls to `fallbacks[tier]`, then to cheaper tiers high to low, respecting the risk floor. If nothing is available, the router says why and starts nothing. | verified | Availability tests |
| Q5 | `!` overrides bypass exclusion and limits. | verified | Availability tests |
| Q6 | `t3route.py --status` shows what is available and why. | built | none beyond the unit tests |

## Daily log and self-improvement (skill `improve-t3-router`)

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| L1 | Every router action is appended to `<log dir>/YYYY-MM-DD.jsonl` (default `<cache>/logs`, outside the repository): the hook call, the prompt, the decision with its reasoning trace (classifier scores or examples, risk word, tier raised or lowered, skipped models, override, classifier error), each `t3` call with return code, output and seconds, the launched thread, the hook reply and each outcome. A failing log never fails a launch. | verified | `tests/test_routerlog.py` Writing, Router |
| L2 | `t3route.py --collect` logs the final state and messages of finished routed threads once, retries running ones, survives an unreachable `t3`, and prunes logs past `T3_ROUTER_LOG_DAYS`. | verified with a stand-in `t3` | `tests/test_routerlog.py` Collecting |
| L3 | `skills/improve-t3-router/scripts/review.py` digests a day, appends `review`, `change` and `verdict` entries to the journal, and lists changes whose verification date has come with no verdict. | verified | `tests/test_routerlog.py` Review |
| L4 | A scheduled agent runs the skill each day: confirms or reverts earlier changes against the days since, fixes defects, records each change with a metric and a verification date, and never commits. | scheduled; first run pending | see Open |
| L5 | The log holds the routed thread's messages, not its tool calls or reasoning. | known limit | skill section Limits |

## Own decision model

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| M1 | `T3_ROUTER_MODEL_FILE` (and `T3_ROUTER_POOLING`) swaps in a GGUF embedding model, with its own port and ridge-head cache. | verified | Availability test; served a trained GGUF through the router |
| M2 | A converted GGUF must match its source model before it is measured (mean cosine ≥ 0.98). | verified | `distill.sh parity`: mean 0.9995, min 0.9976 on a smoke-trained model |

## Training toolkit (`distill/`, skill `specialize-open-weight-model`)

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| T1 | Dataset builder: grouped folds, sealed set kept apart, overlap with the sealed set dropped, SHA-256 manifest. | verified | `tests/test_distill.py`; run on real data (171 pool, 200 sealed) |
| T2 | Head fitting with controls (majority class, prompt length, shuffled labels) and grouped cross-validation. | verified | real run: ridge 0.731 exact grouped CV vs majority 0.304 and length 0.345; sealed 0.930 |
| T2b | The head's score gap is a usable confidence signal. Grouped cross-validation, 186 pool prompts, split into thirds by the gap between the top two scores: exact tier 53%, 71%, 90%; hard or extreme prompts sent too low 9, 7, 2. | verified (pool only) | `python3 distill/build_dataset.py --out DIR`, then `python3 distill/fit_heads.py --data DIR`, `reliability_by_margin`. The gap rule itself was tried and rejected (T2c). |
| T2c | Sending prompts with a small score gap up one tier (gap below 0.139, the lower-third edge from T2b, fixed before testing) was tried on the four-tier policy and **not adopted**. Holdout, one run each: exact 178 to 171 of 200, hard or extreme sent too low 7 to 5 of 100, too high 13 to 23 of 200. It buys two fewer under-routes for ten more over-routes. | verified (rejected) | `T3_ROUTER_MARGIN_UP=0.139 T3_ROUTER_POLICY=tiers python3 evals/run.py` against the same without the variable, on the code as of 2026-12-18; the knob was removed. |
| T3 | LoRA fine-tune on a Colab GPU, merge, export Q8_0 GGUF, parity, reference embeddings. | built | smoke run (one epoch, 8 s) completed on a T4 and passed parity. It is **not** a trained model. A full run with controls has not been done. |
| T4 | Weight-space edit arena: no gradients, forward-pass budget, locked tensors, sparse hashed diff, base check, rollback. | verified | `distill.sh wsp-selftest`; `tests/test_distill.py` |
| T5 | A weight-space edit run on a GPU, scored on the sealed set. | built | one rank-1 edit ran end to end. Sealed exact 0.930 before, 0.925 after: no effect. Report as a null result, not a finding. |
| T6 | Every Colab machine started by a stage is released, including on failure. | verified | trap in `distill.sh`; `colab sessions` empty after each run, including three failed runs |
| T7 | Training labels that discriminate: the cheapest setting must fail some tasks. | built, thin | After adding 16 harder and decomposable tasks (`f01`-`f10`, `g01`-`g06`), haiku-low fails 5 of 68 graded tasks. A head trained on that label does not beat its controls: AUC 0.21 against length 0.58 and shuffled-label 95th percentile 0.47 (`fit_heads.py`, `cheap_ok`). Five negatives are too few to learn from. |
| T8 | Calibrated per-prompt pass-probability heads and per-prompt expected-cost ranking (`fit_heads.py`, `t3route.py`, `costs.py`). | built, inactive (gate not met) | `tests/test_distill.py`, `tests/test_router.py`. On the 152 repository tasks, uncalibrated AUC was 0.503/0.723/0.617 (Opus/Sonnet/GPT-5.4) against length 0.506/0.731/0.582, and inner-fold Platt calibration worsened CE/ECE/AUC on all three models. `hybrid.json` ships without `calibration`; `t3route.py` uses per-prompt probabilities only when every tier candidate has an exact-ID probability and `run` cost. |
| T9 | `SWE-Decision` Routing Soft-CE LoRA pre-training pilot (`swe_decision.py`, `lora_finetune.py`). | verified (rejected) | 50k rows across 10,004 distinct questions (`f3becfe006` / manifest `4cf85cd717`), `Qwen3-Embedding-0.6B@97b0c614be`, 777 s on Colab. In-domain val improved (CE `1.1215 -> 0.9690` bits, ECE `13.66% -> 2.33%`, gold acc `53.2% -> 67.0%`) and GGUF parity passed (`mean_cosine 0.99903`, `min 0.99816`), but T3 transfer degraded: grouped CV `0.629` vs frozen `0.704`, sealed `0.785` vs frozen `0.920`. Not installed; frozen base retained. |

### TR-GATE: may the router be called distilled or fine-tuned?

All of these must hold, each next to its controls:

1. A teacher signal (outcome labels or teacher output) is the training target.
2. Base weights were trained (LoRA or full), on grouped folds, with shuffled-label and uniform-target controls run.
3. The trained model beats the shipped router on the sealed set, and beats its controls.
4. The GGUF passed parity.
5. Tests, build and the outcome study pass with it installed.

Status: **not met**. Today's router is Qwen3-Embedding 0.6B (4B on a Vulkan GPU) used as downloaded, plus a ridge head fitted on 120 examples. Nothing is distilled or fine-tuned.

## Documentation

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| D1 | Site, README and docs describe the shipped router as embedding model plus fitted head, and name the distilled/fine-tuned model as a target. | built | `docs/_src/how-it-works.md` |
| D2 | `python3 docs/_src/build.py` succeeds after doc edits; `bash build.sh` after `harness/` edits. | verified | last run |
| D3 | The privacy gate passes before any commit. | verified per commit | `node scripts/privacy/privacy-gate.mjs --staged` |

## Open

- L4: the daily review agent has not run yet; its first run is the test of the loop. It needs a live `t3` server for `--collect`.
- T3, T5, TR-GATE: T7 now has labels where the cheapest setting fails (5 of 68), but too few to train on. A full trained run with controls needs many more such tasks, from SWE-bench-style work or your own T3 thread history.
- Astra and Sol token costs: the run scheduled for 2026-12-19 09:30 left no result in `results-tokens.jsonl` as of 2026-12-21. Check the Codex quota, then rerun the grid for those two models and record the rows. Gemini cannot be priced from tokens.
