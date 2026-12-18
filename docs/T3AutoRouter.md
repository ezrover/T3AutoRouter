# T3AutoRouter

Status: built on 2026-12-12 in `harness/`.

## 1. What it does

You send one message to the router. It picks a Claude model and effort, starts a new T3 Code thread with your message, and replies with the thread id and the reason.

## 2. How it works

The first automatic route starts one persistent engine per cache and port. Concurrent callers wait for startup. Use `t3-router --router-engine start` to warm it up, `status` to inspect it and `stop` to free memory. A new automatic request starts it again. The router leaves external servers alone.

`t3-router` is a single file made with `harnessify-skill`. It runs your installed `claude` with the router's instructions, one skill and two hooks. T3 runs it as a Claude provider instance through the instance's binary path setting.

1. Your message reaches the `UserPromptSubmit` hook.
2. An override such as `!opus` is used if present.
3. Otherwise the embedding classifier picks a tier.
4. Risk words raise it to at least `hard`.
5. The hook runs `t3 thread start`.
6. It blocks the message and shows the result.

- Routing and launching happen in code, in the `UserPromptSubmit` hook. It then blocks the message, so no model runs in the router chat; the report appears as a system notice. An earlier version asked Haiku to repeat the report, and it sometimes answered the message itself.
- A `PreToolUse` hook denies every tool as a second guard.
- It starts threads only from a Full access thread, because `t3 thread start` has no permission option and uses the project's default mode.
- One router chat starts one thread. A message beginning `!new` starts another.

## 3. Choosing the model and effort

The default uses unmodified Qwen3-Embedding-0.6B plus log prompt length. The packaged ridge head ranks Sonnet and Opus. Set `T3_ROUTER_CODEX_MODEL` to enable the GPT slot with an available Codex model. Medium is the default effort. The four-tier classifier is optional with `T3_ROUTER_POLICY=tiers`.

| Tier | Choose it when | Model, effort |
|-|-|-|
| trivial | One obvious step; a mistake is seen at once | Haiku 5.5, medium |
| standard | Clear goal and method; a test or a look confirms it | Sonnet 5.5, medium |
| hard | Cause unknown, parts interact, or a silent mistake costs money, data or security | Opus 5.5, medium |
| extreme | A whole system, proof or research with many dependent decisions | Fable 5.2, medium |

Overrides win. The risk floor still applies on automatic choices, including when the classifier is unavailable.

Use an override for higher effort. The saved study measured Fable at high only.

Choose the model first. Medium is the default for every tier. In the [outcome study](../evals/outcomes/README.md), Opus at medium matched high on 53 of 54 tasks and averaged 50 seconds against 89.

`!gemini` sends a message to Gemini 4 Neon. Automatic routing uses Claude only.

The table is in `harness/skill/t3-router/routes.json` and the examples in `examples.json`. The embedding model reads no instructions; the examples are what teach it.

## 4. Measurements

80 held-out prompts, 30 written per tier by Claude with 10 per tier used as examples. "Low" counts `hard` and `extreme` prompts sent to a lower tier; "high" counts prompts sent higher than needed. The range is the 95% interval.

| Setup | Exact | Low (of 40) | High |
|-|-|-|-|
| Qwen3-Embedding 0.6B, 40 examples | 84% (74-90%) | 4 | 4 |
| Same, with the risk floor (what is built) | 82% | 4 | 5 |
| Haiku 5.5, same 40 examples | 86% (77-92%) | 5 | 3 |
| Haiku 5.5, tier descriptions only | 90% (81-95%) | 7 | 0 |
| `d1-3B`, tier descriptions only | 86% (77-92%) | 7 | 4 |
| Prompt length alone | 66% (55-76%) | 7 | 18 |

- These results do not separate the embedding model from Haiku or `d1-3B`. It was kept for being local, fast (about 0.6 s) and competitive.
- Prompt length alone gets 66%, so the test set is easier than real use.
- Other models scored lower in the first round. Several were not tested fairly (failed endpoints, adapter warnings, or only three levels), and the `embeddinggemma-2` figure of 85% used a setting picked on the test prompts.
- Not tested: Jev (no key), Gemini 4 Hydrogen (out of quota).

## 4.1 Tuning sweep, 2026-12-12

504 settings (8 instruction wordings, 21 scoring methods, 3 risk-word rules), chosen by leave-one-out on the 120 old prompts. The winner was then scored once on 200 new prompts written by Claude Opus without seeing the old ones, with lengths balanced across tiers (`evals/holdout.json`). These replace the figures in section 4 as the measure of the router.

| Setup, 200 new prompts | Exact | Within one tier | Too low (of hard and extreme) | Too high |
|-|-|-|-|-|
| Before tuning | 78% | 92% | 9% | 16% |
| Tuned, as built | 90% | 99% | 6% | 6% |
| Prompt length alone | 26% | | | |

- What changed: all 120 prompts are examples (was 40), regression replaces the nearest tier average, and the broad risk words became a narrow list. The instruction wording stayed.
- Correct by tier: trivial 47/50, standard 43/50, hard 45/50, extreme 45/50.
- A second model labelled the new prompts blind and agreed with the writer on only 56%. It labelled 200 items in 9 seconds, so this is not a usable ceiling, and it does mean the tier labels have not been confirmed by a second judge.
- Both prompt sets were written by Claude models. Real prompts may score lower.

## 5. Verified

- Run `python3 -B tests/test_router.py` to check routing, cache recovery and the one-thread rule.
- Every Claude model (Haiku, Sonnet, Opus, Fable) at every effort (low to max) started a thread from the command line and answered a short task correctly: 20 of 20. All levels passed, so these tasks do not show which effort is enough.
- Inside T3 Code, the router provider started the expected thread for a classified prompt and for an override.
- On December 15, 2026, the packaged hook launched a live thread for each of the five overrides at low effort. Haiku, Sonnet, Opus, Fable and Gemini 4 Neon each returned the requested test string.

## 6. Not yet done

1. Score the router on your own prompts and add your corrections to the examples.
2. Then consider making it the default model. Per-project default models override the global one.

Limits: attachments are not passed on; automatic routing picks Claude models only; the router chat and the new thread both appear in the sidebar; only Full access threads can use it.

Undo the T3 setup: remove the "T3 Router" provider in Settings, Providers.
