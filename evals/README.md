# Evals

The deployed hybrid selects solver families. Its paired results are in [the outcome study](outcomes/README.md). To reproduce the historical four-tier measurements below, set `T3_ROUTER_POLICY=tiers` and `T3_ROUTER_EMBED_URL=local`.

Run these after changing `routes.json`, `examples.json`, `t3route.py` or `engine.py`. Both need `llama-server` and the embedding model. If the classifier fails, the evaluation exits with an error. It never counts the router’s fallback as a prediction.

```bash
python3 evals/run.py                # own holdout, or pass another JSON list of {"prompt", "tier"}
python3 evals/external.py           # public datasets, downloaded on first run (agentlans needs zstd)
```

## Own holdout

`holdout.json` has 200 coding prompts, 50 per tier, written by Claude Opus without seeing the router's examples. Prompt length is balanced across tiers. The labels are Opus's own and no person has checked them.

Do not tune on this file. Once you do, its score stops meaning anything.

One prompt, “add pagination to the /users endpoint”, also appears in the training examples. The table keeps all 200 prompts for comparison with earlier runs. Excluding that match, the saved 0.6B CPU run scored 179/199 and the 4B GPU run scored 190/199. `evals/run.py` reports both scores when it finds an exact match.

| Measure | Before tuning | Current |
|---|---|---|
| Exact tier | 78% | 90% (180/200) |
| Too low on hard or extreme | 9% | 6% (6/100) |
| Too high | 16% | 6% (12/200) |

A second model labelling the same prompts blind agreed with these labels only 56% of the time, so treat 90% as agreement with one labeller.

## Public datasets

| Dataset | License | What it shows | Result |
|---|---|---|---|
| [Tamarillo/prompt-routing-complexity-2026](https://huggingface.co/datasets/Tamarillo/prompt-routing-complexity-2026) | Apache-2.0 | Strong or small model (English, ties left out; hard or extreme counts as strong) | 93% (265/285): strong 149/156, small 116/129 |
| [AutoBench/router-benchmark-2026-10](https://huggingface.co/datasets/AutoBench/router-benchmark-2026-10) | CC-BY-4.0 | Five difficulty levels | Weak. Over-routes: even "simple" questions mostly go to extreme |
| [agentlans/prompt-difficulty](https://huggingface.co/datasets/agentlans/prompt-difficulty) | CC-BY-4.0 | Difficulty 0 to 1, 300 sampled prompts | Rank correlation 0.41 |

None of these three is made of coding-agent tasks, so read them as a sanity check. The AutoBench result suggests the router sends specialist knowledge questions to a bigger model than they need.

The 0.6B router now checks for short requests to explain or look up one thing. On AutoBench, it sent 30 of 56 “simple” questions to `extreme`, down from 33, and 10 of 50 “very simple” questions, down from 11. No “difficult” or “very difficult” assignments changed. We used AutoBench to develop this rule, so these counts show how it handles those examples. Performance on new questions may differ.

## Real coding tasks

```bash
python3 -u evals/coding.py   # about an hour; results are cached, so a rerun resumes
```

The score is AUC: the chance that a harder task gets a higher tier than an easier one. 0.50 is a coin flip. Prompt length is scored the same way as a baseline.

| Dataset | What "hard" means | Router | Length |
|---|---|---|---|
| SWE-bench Verified (MIT), 165 sampled | Human estimate of fix time | 0.55 | 0.56 |
| Terminal-Bench 2.1 (Apache-2.0), 89 | Task author's rating | 0.61 | 0.57 |
| CodeRouterBench OOD (MIT), 176 | How many of 8 models failed | 0.37 | 0.33 |

**The router does not judge the difficulty of real coding tasks.** It is about as good as prompt length. On CodeRouterBench it ranks worse than a coin flip: most tasks that nearly every model solves still go to extreme. The 90% on our own holdout does not carry over to long issue reports.
