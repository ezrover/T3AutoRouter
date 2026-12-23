---
name: t3-router
description: Explains and tests how this harness routes a prompt to a model and effort. Use when asked why a model was chosen or how to change routing.
---

# T3 router

Automatic routes reuse one local engine per cache and port. Use `t3-router --router-engine start`, `status` or `stop` to manage it. Never stop external servers or kill a saved PID.

Use the packaged hybrid head in `hybrid.json` by default. It scores Qwen3-Embedding-0.6B plus log prompt length. Standard and hard map to Sonnet and Opus. Only enable the GPT slot when `T3_ROUTER_CODEX_MODEL` is configured. The example-based tier classifier is optional.

The routing code is `t3route.py`, the local embedding engine is `engine.py`, the tiers and risk words are in `routes.json`, and the labelled examples are in `examples.json`, all beside this file.

Preview a decision without starting a thread: `python3 t3route.py --dry-run "the prompt"`.

A first line of `!haiku`, `!sonnet`, `!opus`, `!fable` or `!gemini`, optionally followed by an effort, overrides the choice. `!new` starts another thread from the same router chat.

Optional `routes.json` keys `exclude`, `fallbacks` and `limits` skip models you want to spare; `--status` shows why. Choose the model first. Default to medium effort. `routes.json` follows `evals/outcomes` (hard uses Opus at medium, not high). Raise a tier only after a measured failure, and rerun `python3 evals/outcomes/analyze.py` after changing any setting.

Cost-aware choice (`cost_aware` in `routes.json`, on): a tier lists its own setting plus `peers`, models measured to do the same work. `costs.json` holds each one's expected cost from `evals/outcomes/costs.py` (measured token dollars, plus failure rate times `failure_cost_runs`). The router picks the lowest expected cost divided by quota left, so scarce quota is spared. Today only Sonnet at medium competes, for the extreme tier; hard stays on Opus. Risk-word prompts never go to a peer. After changing prices, peers or results, run `python3 evals/outcomes/costs.py --write`, then `bash build.sh`. Tell the router how a thread ended with `t3route.py --outcome THREAD pass|fail|rework`; with 30 tagged threads a setting's observed failure rate replaces the grid's.

Daily log: every decision, its reasoning, each `t3` call, the started thread and (after `t3route.py --collect`) its final messages go to `<cache>/logs/YYYY-MM-DD.jsonl` (`T3_ROUTER_LOG_DIR`, `T3_ROUTER_LOG=off`). The logs hold prompts; never copy them into the repository. The skill `skills/improve-t3-router` reviews them each day.

Plan mode: `!plan [effort] task` starts the planner model with `plan.md` (worker table filled from `costs.json`). It plans, hands parts to cheaper agents, verifies each result and runs a do/fix loop. Measured, it does not pay (SPECS R14), so `plan.tiers` in `routes.json` stays empty.
