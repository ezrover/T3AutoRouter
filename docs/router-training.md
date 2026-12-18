# Fine-tuning and distilling a small router for T3 Code

Research plan, 2026-12-16; pilot results added 2026-12-17. Nothing here was trained. The only measurement is the oracle check in section 2. Literature numbers come from the papers' own reports; some pages were read through a model-extracted summary, so check the figures before quoting them.

## 1. What an earlier fine-tuning project taught (and how it applies)

| Lesson from the thread | Router consequence |
|---|---|
| Distilled blend equalled plain label smoothing; replacing both teachers with uniform targets gave the same metrics. | Every distillation run needs a uniform-teacher control and a no-teacher control. A gain over them is the only evidence the teacher mattered. |
| Detector scored high because duration reproduced the labels. | The router's equivalent shortcut is prompt length. Router AUC on real coding tasks is 0.55 / 0.61 / 0.37 against length 0.56 / 0.57 / 0.33. Beat length, or the work is not done. |
| A shared ID leaked across splits; SigLIP scored 0.844 from neutral halves. | Group splits by repo, task family and near-duplicate prompt before training. Hash and check the manifest first. |
| Teacher agreement says nothing about truth. | The tier labels are Claude opinions. A second labeller agreed only 56%. 90% on the holdout is agreement with one labeller. Replace opinion labels with outcome labels. |
| Weight-Space Programming edit of Qwen3 rejected: 2 of 80 schema-valid, ARC and perplexity unchanged. | WSP is not the route for the router. The analytic equivalent already exists: the ridge head on frozen embeddings. Keep WSP as a low-priority arena entry only. |
| Deterministic safety stays outside weights. | Keep the risk-word floor and the `!override` prefixes in code. A learned model may raise a tier, never lower it below the floor. |
| Intermittent failures under load, runs not pooled, failures kept visible. | Report every run, with intervals over independent units, not prompts. |
| Release Colab machines, pin revisions and hashes, verify reload parity. | Same rules for every training job here (`colab-weight-finetune`, `colab-operator`). |

## 2. What "perfect" can mean

No router is perfect: the routing oracle is bounded by what the task needs, and the router sees only the first message.

Define the target as outcome regret. For each prompt and each candidate (provider, model, effort), the label is pass or fail on a verifiable check, plus tokens and wall time. The router picks the cheapest candidate whose predicted pass probability clears a threshold. Metrics:

- Pass rate at a fixed budget, against always-Opus and always-Haiku.
- Under-route rate (a cheaper config failed where a dearer one passed), the costly error.
- Cost regret against the oracle.
- Calibration of the pass probabilities.

Measured here, on the `crb-results.csv` already in `evals/external` (176 tasks, eight models, resolved flag and dollar cost per pair; these are other vendors' and older Claude versions, not T3's current models):

| Quantity | Value |
|---|---|
| Best single model solves | 113 of 176 (claude-opus-4-6 and gpt-5.4 each) |
| Oracle (any model) solves | 139 of 176 |
| No model solves | 37 |
| All eight solve | 1 |
| Solve rate range | 0.20 (kimi-k2.5) to 0.64 |

The oracle beats the best single model by 26 tasks. The headroom is in choosing *which model*, not only effort. The current router can only choose among four Claude models. The T3 catalog now also offers `gpt-6.3-astra` and `gpt-6.2-sol` (Codex, seven effort levels) and `gemini-4-neon` (four).

## 3. What the literature says

- Routing is usually trained on a per-query matrix of success and cost per model. RouterBench and LLMRouterBench (ACL Findings 2026) supply cached matrices. [RouteLLM](https://github.com/lm-sys/RouteLLM) trains BERT, matrix-factorisation and small-causal-LM routers on preference data.
- [Scout Before You Route](https://arxiv.org/html/2611.09028v1): a frozen Qwen3-4B reads the prompt once; linear probes on its activations predict per-candidate success and log output length. Savings of 9.4 to 33.0% on eight of nine datasets, 0.4% on BigCodeBench. That dataset is code, which is our domain. Savings depended on one cheap candidate; removing it cut one dataset's savings from 27.8% to 6.5%.
- [When LLM Routers Overpay](https://arxiv.org/html/2602.03478v2): about 94.7% of RouterBench queries have equal-quality options at different prices. Learned routers keep a premium-model bias. Training must handle ties explicitly.
- [Pretrain Once, Route Anywhere](https://arxiv.org/html/2609.37362v1) (RouteFM): 12.78M-parameter head over frozen embeddings; the advantage shrinks to 0.07 points when plenty of observations exist. A small head on good embeddings is competitive.
- [When the Cheapest Feasible Router Fails](https://arxiv.org/html/2611.20417v1): the cheapest router that passes an audit set failed in 32.22% of deployments. Zero observed failures is a sample result. Hold out an audit split separate from the test split.
- [Whose turn is it?](https://arxiv.org/html/2610.19292v1): zero-shot per-turn routing between models of different size, effort or provider gave 28.3% against 27.7% expensive-only on 112 tasks. Small samples, no variance. Per-turn escalation is plausible but unproven.
- The Arch-Router paper could not be read in this pass, so its claims are not used.

## 4. Design

### Targets and features
- Label vector per prompt: pass (0/1) and tokens for each candidate config, from real runs with a grader. Where a grader is impossible, use a blind two-judge rubric and mark the label as weak.
- Add cheap non-prompt features the router can know at launch: project language, repository size, whether the prompt names files, and thread history length. Prompt text alone is a documented weak signal.
- Keep tiers as a derived output: tier = cheapest config above threshold.

### Model ladder (stop at the first rung that clears the gates)

| Rung | Model | Trains on | Notes |
|---|---|---|---|
| 0 | Current Qwen3-Embedding-0.6B or 4B, ridge on 120 examples | laptop | Baseline. Add length, TF-IDF + logistic and kNN baselines. |
| 1 | Same frozen embeddings, per-config pass-probability and cost heads | laptop | Cheapest honest upgrade. Needs outcome labels. |
| 2 | Scout-style probes on hidden states of a frozen 1.7B to 4B decoder | Colab T4 or L4 | Tests whether a bigger reader beats the embedding. |
| 3 | LoRA fine-tune of Qwen3-Embedding-0.6B or a ModernBERT-size encoder, multi-head output | Colab T4 or L4 | Check for overfit against rung 1 on grouped folds. |
| 4 | Generative SLM (Qwen3.5 0.8B to 1.7B) emitting constrained JSON, distilled from a teacher | Colab L4 | Slow on the i9 CPU (seconds per prompt in earlier tests). Only if rungs 1 to 3 fail and a GPU host is available. |
| WSP | Gradient-free edit | Colab | Not recommended; one failed trial in an earlier fine-tuning project. |

Distillation done correctly: the teacher supplies rationale features or soft labels only on top of outcome labels. Teachers are run at a pinned revision, each logged, and every student is compared with uniform and no-teacher controls.

### Deployment
- Rungs 0 and 1 are a JSON weight file next to `examples.json`; no export step.
- Rungs 3 and 4 convert to GGUF for `llama-server` (pooling `last` for embedding models). After export, reload and compare predictions with the in-memory model, then rerun the baseline on the exported runtime.
- Budget: cold start under 120 s (the T3 provider limit), median latency under 1 s on the 2019 i9 without GPU, memory under 2 GB.

## 5. Data plan

1. **Public outcome matrices:** CodeRouterBench (in repo, 176 tasks, 8 models), RouterBench, LLMRouterBench, SWE-bench Verified and Terminal-Bench 2.1 tasks (already sampled in `evals/external`). Check each licence and revision before use.
2. **Own outcome runs:** run each T3 candidate headlessly (`t3 thread start --provider --model --option effort=... --wait --json`, or `claude -p`) on a pinned task set with a deterministic grader. These consume subscription usage. Estimate the count before starting: tasks x configs x repeats. Not measured.
3. **Real prompts:** the user's own first messages from T3 threads (`t3 thread list`). Private. Keep them local, never in the repository, and never upload to Colab or an external service without explicit approval. Treat later overrides (`!opus`) and rerouted threads as weak labels.
4. **Synthetic prompts:** teacher-written, used for coverage only and never for the sealed test. Group by generator and seed.
5. **Sealed set:** at least 150 tasks from repos absent from training, outcome-labelled, held by the evaluator. No tuning on it.

## 6. Experiment queue

| ID | Question | Exit criterion |
|---|---|---|
| R0 | What is the current router's real accuracy with intervals, and how does it compare with length, TF-IDF + logistic and kNN? | Table with grouped bootstrap intervals. Router must beat length by a stated margin or rung 1 starts immediately. |
| R1 | Label audit: two blind judges plus human adjudication on 100 prompts. | Inter-labeller agreement above 56%, or tiers are retired as the target. |
| R2 | Pass and cost heads on frozen embeddings, trained on CodeRouterBench with task-grouped folds. | AUC for "cheap model passes" above length baseline, and cost saving above the cheapest-sufficient oracle floor. |
| R3 | Scout-style probes (Qwen3-4B hidden states) vs R2. | Gain over R2 larger than the fold-to-fold interval. |
| R4 | LoRA multi-head fine-tune vs R2 and R3, Colab T4 or L4. | Same, plus parity after GGUF export. |
| R5 | SLM generative router with teacher distillation, uniform-teacher and no-teacher controls. | Teacher run beats both controls, or the rung is dropped. |
| R6 | Calibration, abstain and escalate rule (low confidence goes up one tier, risk floor intact). | Under-route rate below a threshold the owner sets, at a stated saving. |
| R7 | Add Codex and Gemini candidates once outcome data exist. | Oracle headroom from cross-provider choice is shown on T3's own models. |
| R8 | Shadow mode: log router choice and the override, outcome, cost for two weeks without acting. | Online agreement and regret against the offline estimate. |

Every Colab job: pinned model revision and dataset hash, checkpoint saved before teardown, SHA-256 of artifacts, machine released and `colab sessions` checked afterwards.

## 7. Risks

- Outcome labels cost subscription usage and are noisy: one run per config is a single sample. Plan repeats for borderline tasks.
- 37 of 176 tasks are solved by no model; these carry no routing signal and distort accuracy. Report them separately.
- Router under-routes silently. Keep the risk floor and the override prefixes.
- Model versions change. A router trained on outcome labels from one model release degrades when the model updates; schedule refits and keep the label-generation harness.
- The first message is not the whole task. Mid-thread escalation (start cheap, move up on failure signals) may beat any single-shot router. Test it in R8.

## 8. Open decisions for the owner

1. Whether outcome runs may spend subscription usage, and how much.
2. Whether real T3 prompts may be used for training, and where they may be processed.
3. Whether to add Codex and Gemini candidates to automatic routing.

## 9. Pilot grid results (2026-12-17)

36 self-contained Python tasks (9 each trivial, standard, hard, extreme; written by three agents, each checked: starter fails, reference passes) run on 12 settings through `t3 thread start`, graded by hidden tests. 431 of 432 cells valid. Files: ``evals/outcomes/`.

| Setting | Pass | Mean time |
|---|---|---|
| gemini-medium | 36/36 | 114 s |
| astra-high, astra-medium, opus-high, opus-medium, sonnet-medium, gemini-high | 35/36 | 59–189 s |
| fable-high | 34/35 (a12 timed out twice at 25 min) | 111 s |
| sol-medium, sonnet-high | 34/36 | 75 s, 50 s |
| haiku-low | 33/36 | 41 s |
| haiku-medium | 32/36 | 72 s |

Findings:
- Difficulty tiers written by Claude did not predict need. Haiku low solved 9/9 extreme tasks. The only tasks that separated settings were c08 and c09 (hard) and b08.
- b08_invoice_money failed on 10 of 12 settings on one `ValueError` case the prompt does not define; treat it as a defective test and exclude it. c09 failures by Sonnet and Sol look like ambiguity too (assertion on record contents); inspect before use.
- On fully specified, self-contained tasks the cheapest setting is almost always sufficient. Routing them to Opus or Fable high costs time (Fable high timed out on a12) without a pass-rate gain. This does not carry over to vague, repository-scale tasks; those need the SWE-style tasks.
- Per-run token usage is not exposed by the CLI; only wall time is recorded.
- The set is too easy to train a router on. It can fit a cheapest-sufficient label, but with 2 informative tasks there is no signal. Next data needed: tasks where Haiku low fails about half the time.

### 9b. Harder set (20 tasks, d and e), 206 of 240 cells (run hit the 2 h limit; not resumed)

Haiku low 17/18, haiku medium 17/18, sonnet medium 18/18, sonnet high 17/17, gemini 17/17 both, opus medium 16/18, opus high 15/17, fable high 15/16, astra 14/16 and 15/17, sol 15/17. Multi-file bug and feature tasks with hidden tests still do not separate the settings, and the largest model settings fail slightly more often, which is within noise at this sample size. Pass rates are uninformative for routing here; time is the only visible cost (Haiku low 41 s average on the first set vs Gemini high 189 s).

Task audit after the d/e grid: e01_item_paging is defective (prompt says `list_items(store, {})` returns all items and also says `limit` defaults to 20; the test expects 20), so it is excluded with b08. d06_slug_registry is valid: the `registry.py` docstring fixes the expected value, and five stronger settings missed it while Haiku passed. c09 remains borderline (None-valued email is not in its spec). Exclusions are applied in analysis, not by editing results.jsonl.

## 10. Choose the model first

Choose the model most likely to solve the task. Default to medium effort unless the user overrides it or paired outcomes justify a change.

Applied to the routing table (`harness/skill/t3-router/routes.json`):

| Tier | Before | Now | Why |
|---|---|---|---|
| trivial | Haiku 5.5, low | Haiku 5.5, medium | Policy default. Medium passed 51/54 against 52/54 at low. |
| standard | Sonnet 5.5, medium | unchanged | Fastest setting measured (42 s), 53/54. |
| hard | Opus 5.5, high | **Opus 5.5, medium** | Same score as high (53/54) in 50 s against 89 s. |
| extreme | Fable 5.2, high | Fable 5.2, medium | Policy default. The original grid measured only high. |

`!` overrides still reach every model and effort, including `xhigh` and `max`.

Not changed, and why: no classifier was retrained. The study shows the labels the classifier learns from (author-judged tiers) do not predict which setting passes, so retraining on them would not help. Section 8 lists what is needed first.

## 11. Toolkit and status (updated)

The plan above now has code: `distill/` (stages in `distill/distill.sh`) and the agent skill `skills/specialize-open-weight-model`. `SPECS.md` holds the verified status of each piece and the TR-GATE that must pass before anyone writes "distilled" or "fine-tuned".

Run so far, on real data (171 pooled examples in 157 theme groups, 200 sealed):

| Item | Result |
|---|---|
| Ridge head, grouped 5-fold | 0.731 exact, 0.947 within one. Majority 0.304, length rule 0.345. |
| Ridge head, sealed set | 0.930 exact, 0.990 within one. Majority 0.250. |
| "Is the cheapest setting enough" head | Not fitted: Sonnet medium passes 52 of 53 outcome rows. |
| LoRA smoke job on a T4 (1 epoch) | Ran, merged, exported to Q8 GGUF; parity mean cosine 0.9995. This only proves the pipeline; it is not a trained model. |
| Weight-space edit (rank 1, layer 27, strength 0.5) | Sealed exact 0.930 before, 0.925 after. No effect. Not a finding. |

Issues the smoke run exposed and fixed: a 16 GB T4 ran out of memory at batch 8 without gradient checkpointing; a re-saved tokenizer config broke llama.cpp's converter, so the base tokenizer files are copied unchanged; an empty argument list was an unbound variable in the macOS shell.

Overlap check: two training examples were also in the holdout and were dropped by `build_dataset.py`.
