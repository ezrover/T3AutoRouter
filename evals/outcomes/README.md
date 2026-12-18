# Outcome study: which model and effort is enough?

The router's tiers are opinions. This study measures outcomes: each task is run on each model and effort through T3 Code, and a hidden test says whether the result is right.

```sh
python3 evals/outcomes/grid.py 3            # all settings, all tasks, three threads at a time (resumable)
python3 evals/outcomes/grid.py 2 haiku-low,opus-medium a01_median
python3 evals/outcomes/analyze.py           # the table below, from results.jsonl
```

It needs the `t3` command and a running T3 Code with the Claude, Codex and Antigravity providers signed in. Each run gets its own throwaway project, so a thread cannot see another run's files, and the project and its thread are deleted as soon as the result is graded. A run of the full grid takes several hours; the shell tool may stop it at a time limit, and rerunning the same command continues where it stopped.

## What is here

- `tasks/<id>/`: `prompt.md` (the message sent), `files/` (starter project), `hidden_test.py` (grader, copied in only after the thread ends), `ref/` (a correct solution, proving the task is solvable). `tasks/manifest_*.json` gives each task's tier as its author judged it.
- 72 tasks: 36 small and fully specified (batches a to c), 20 multi-file bug and feature tasks (d, e), 10 harder tasks with rules in docstrings that cheap models often miss (f), and 6 large tasks of 4 or 5 independent parts (g). `python3 evals/outcomes/check_tasks.py` proves each starter fails its hidden tests and each reference passes them. The hidden tests are in this repository, so this is a development set, not a sealed test.
- `results.jsonl`: one row per run (task, setting, pass, seconds, exit status). Rows with `infra: true` are launch failures or timeouts and are not counted.
- `analyze.py` leaves out `b08_invoice_money` and `e01_item_paging`: their prompts contradict or under-specify their tests (b08 expects `ValueError` for `1e2` and `1.`, which the prompt never defines; e01 says `{}` returns all items and also that `limit` defaults to 20).

## Result

12 settings on 54 valid tasks, 647 of 648 cells graded (`a12_mini_regex` on `fable-high` timed out twice at 25 minutes).

| Setting | Pass | Mean seconds |
|---|---|---|
| gemini-high | 54/54 | 208 |
| gemini-medium | 54/54 | 125 |
| fable-high | 53/53 | 156 |
| astra-high | 53/54 | 103 |
| astra-medium | 53/54 | 62 |
| opus-high | 53/54 | 89 |
| opus-medium | 53/54 | 50 |
| sonnet-high | 53/54 | 65 |
| sonnet-medium | 53/54 | 42 |
| haiku-low | 52/54 | 46 |
| sol-medium | 52/54 | 76 |
| haiku-medium | 51/54 | 82 |

- The author-assigned tiers did not predict need. `haiku-low` passed all 9 trivial and all 14 extreme tasks.
- Only five tasks were failed by any setting: `a10_expr_eval` (1 setting), `c05_user_cache` (1), `c08_query_builder` (2), `c09_user_migration` (4), `d06_slug_registry` (5). c09 is borderline (it uses `None` emails the spec does not mention); d06 is valid, since the `registry.py` docstring fixes the expected value.
- Higher effort bought time, not passes: `opus-high` took 89 s against 50 s for `opus-medium` with the same score; `gemini-high` took 208 s for the same score as `gemini-medium`.

## Choose the model before effort

Run `python3 evals/outcomes/model_first.py` for paired outcomes. Pass a scratch directory as the first argument to fetch and verify the two external datasets. A rescue means the alternative passed a task the first setting failed. A loss means the reverse. These were independent attempts. Missing and infrastructure results never count as failures.

On 54 tasks Sonnet and Astra each gained one and lost one when substituted for the other at medium. High effort rescued neither failure. The migration grader has an ambiguous case, so this is weak evidence for predicting a switch. Fable medium has since been run on 68 tasks (below).

The ten original cases in `scenarios.json` exercise task scope, model eligibility, exclusion, provider overrides and effort. They use fixed classifier outputs to isolate policy. They adapt ideas from [OpenRouter](https://openrouter.ai/docs/guides/routing/routers/auto-router) and [Arch-Router](https://huggingface.co/katanemo/Arch-Router-1.5B). Reports of unexpected provider switches motivate explicit pins. Keep repeat attempts separate and check usage coverage before drawing cost conclusions.

- [RouteLLM GSM8K](https://github.com/lm-sys/RouteLLM/blob/0b64fdafe049e596a3f5657c219329f24af24198/routellm/evals/gsm8k/gsm8k_responses.csv) supplies 1,319 paired outcomes. Switching from Mixtral to GPT-4 rescued 383 and lost 95.
- [Switchyard DeepSWE](https://github.com/NVIDIA-NeMo/Switchyard/blob/298889963e29d8324c69d220c4b8da6513bcff4d/benchmark/deepswe-v11-composite-results.json) reports 240/339 composite passes and 243/339 baseline passes across three repeats. Only 331 baseline attempts have priced usage. Neither dataset measures T3 models on this project.

After `distill.sh qwen_capture`, run `bash distill/distill.sh model_loop` in the same workspace. Five theme-grouped folds predict the tier. Among fully measured Claude models at medium, prefer fewer failures on the five nearest training tasks and break ties with the tier choice. Opus stands in for unmeasured Fable only in this experiment. The report separately counts actual configured routes with available outcomes. Stop at the first tie or decline in tasks solved.

On 53 paired tasks both the original and edited Qwen solved 52. Majority, length, shuffled labels and uniform targets solved 52, 52, 51 and 50 respectively. On 171 development prompts the corresponding tier counts were 126, 127, 52, 44, 38 and 38. The edit did not earn promotion.

## Real repository tasks

The [CodeRouterBench OOD set](https://huggingface.co/datasets/Lance1573/CodeRouterBench) supplies public tasks and recorded grades. The earlier difficulty check used aggregate failures. This development experiment asks which solver succeeds on each task. It uses Claude Sonnet 4.6, Claude Opus 4.6 and GPT-5.4, the three models with the most graded results. It cannot establish the best effort or model for current T3 providers.

Set `DISTILL_WORK` to a fresh scratch directory and `AGENTS_HOME` to the shared agent tools directory. The capture step uses a Colab GPU. Run the following stages in order.

```sh
bash distill/distill.sh repositories
bash distill/distill.sh wsp-selftest
bash distill/distill.sh qwen_capture
colab sessions
bash distill/distill.sh repository_loop
```

The importer checks both source hashes and drops 24 of 176 tasks missing a grade. The remaining 152 include 49 FeatureBench tasks, 14 LongCLI exercises, one SWE-CI task and 88 older issues. The models split on 70 tasks, all passed 55 and all failed 27. Five folds separate 25 repository or course groups. Django supplies 74 tasks, so the report also averages success rates across groups with equal weight.

Qwen3-Embedding-0.6B sees up to 1,024 tokens including the instruction. A ridge head predicts relative solver success from training folds. The first intervention edits the final MLP projection using differences in solver outcomes. Each fold reloads its own sparse edit and verifies rollback. A tie or loss in total solves ends the search.

| Development method | Solved out of 152 | Equal group weight |
|---|---:|---:|
| Original Qwen | 118 | 90.7% |
| Outcome edit | 117 | 90.7% |
| Most successful training solver | 90 | 63.9% |
| Log prompt length | 120 | 86.7% |
| Shuffled targets | 92 | 66.7% |
| Uniform targets, first model on ties | 107 | 64.8% |

The best fixed solver passed 107. Perfect selection could reach 125. The edit changed 11 choices and lost Django issue 11490. Its paired 95% group bootstrap interval spans −1.08 to 0 percentage points. Keep the original weights. Prompt length won on raw count, and its advantage over Qwen remains uncertain.

### Combining prompt length and embeddings

Run `bash distill/distill.sh repository_loop --length` against the same capture. The head gets one extra feature, the natural logarithm of one plus the full prompt’s character count. Each fold centers features using its training rows. The first edit still uses the relative solver outcomes.

The combination solved 121/152 before editing and 119 after. The loop stopped at that decline. Embeddings alone solved 118, length alone 120, training majority 90, shuffled targets 93 and uniform targets 107. All three additional solves over embeddings came from Django. Compared with length alone the combination gained four and lost three. Its paired 95% group bootstrap interval against length spans −1.66 to +5.06 percentage points. This is a development result on historical solvers. Production routing remains unchanged.

### Task characteristics and solver strengths

Run `bash distill/distill.sh repository_loop --profiles` with the same capture. Ten prompt signals cover debugging, features, tests, persistence, APIs, concurrency, numerical work, compatibility, code samples and constraints. Each training fold estimates how these traits change each solver’s relative success, with a ridge penalty of 10. Qwen and log length predict the remaining differences. The first weight edit targets those residuals. The next tests selective centering from the original weights.

The profile baseline solved 120 tasks. The first edit solved 121 by recovering one LongCLI task. The next solved 120, ending the search. The best edit tied the previous hybrid, gaining two and losing two Django issues. Embeddings alone solved 118, length 120, training majority 90, shuffled targets 91 and uniform targets 107. Keep the simpler hybrid as the reference. The reports under `evals/results/routing` include all predictions, fold coefficients, intervals and edit hashes.

## Swarm gate

`python3 evals/outcomes/swarm_gate.py` scores the swarm's acceptance gate with no model: for each decomposable task (g01-g06) it must accept the reference and reject every variant with one module reverted. Last run: 33 cases, 0 false accepts, 0 false rejects. It measures the gate, not whether a swarm pays; that needs coupled tasks whose parts share an interface, which this grid does not have.

## Repository check for any routing change

`python3 evals/outcomes/repositories.py WORK` builds the 152 repository tasks once; `python3 evals/outcomes/repository_policy.py WORK` replays the router's decision on them against the recorded Sonnet 4.6 and Opus 4.6 grades. `python3 evals/outcomes/costs.py --shipped` does the same on the 70 grid tasks with the setting the router really picks. Read both: the grid is saturated and cannot show a repository regression. On the repository tasks the head alone solves 110, always-Opus 107 and always-Sonnet 75. The four-tier policy as the default solves 65, with 18 tasks sent to ungraded Haiku. The head's Opus-minus-Sonnet gap does not rank tasks: under grouped folds Opus's real advantage is 0.18, 0.24 and 0.22 across the gap's lower, middle and upper thirds, so a cost threshold on the gap has nothing to stand on.

## Packaged default

The selected run is `history[0]` in `evals/results/routing/hybrid.json`. The first edit in `profiles.json` tied it, with five different fold-specific patches. The simpler model needs no patches. After the repository capture, `bash distill/distill.sh export-router` checks every fold choice against the tracked report and writes `hybrid.json` in the experiment workspace. The packaged copy in `harness/skill/t3-router` is a full-data refit. It uses the original 1,024 Qwen values plus log character count and a ridge penalty of 0.3.

The original candidates were Claude Sonnet 4.6, Claude Opus 4.6 and GPT-5.4. T3 maps the first two to the standard and hard routes. The third requires an explicit `T3_ROUTER_CODEX_MODEL`. Automatic routing also respects risk, scope and availability. The 121/125 figure is conditional on at least one historical solver succeeding. Across all tasks that was 121/152. Production accuracy for current providers is unknown.

Run `python3 evals/outcomes/runtime.py "$DISTILL_WORK"` with the original 53-task development workspace from `distill.sh data`. This checks both policies against saved solver grades, using cached Q8 vectors or embedding missing prompts locally. Both passed 34 of 35 paired tasks. The old tier policy selected ungraded Fable Medium for 18 others. The hybrid passed 52 of all 53. Results are in `evals/results/routing/runtime.json`.

## Limits

- Tasks are small, self-contained and fully specified, and every grader is a test the prompt describes. They say nothing about vague, repository-scale work, where the router's real difficulty lies (see [accuracy](../README.md)).
- One run per cell. A 1-in-54 difference is noise.
- The CLI does not report tokens or cost, so only wall time is recorded.
- Tasks were written by Claude models. Real prompts differ.

## Does a stronger setting rescue a failure?

`python3 evals/outcomes/rescue.py` counts, for each pair of settings, the tasks the first failed and the second passed (rescues) and the reverse (harms). On the 70 tasks: haiku-low to sonnet-medium 5 rescues, 1 harm; sonnet-medium to opus-medium 1 and 3; sonnet-medium to fable-medium 1 and 1 (68 tasks); raising effort on sonnet or opus 0 and 0 (54 tasks). Failures follow the task (`c09`, `d06`, `f07`), not the tier, so escalating on failure would mostly pay twice. Moving up from the cheapest model helps; moving up past Sonnet does not, on these tasks.

## What does each setting cost, and where does the router overpay?

`python3 evals/outcomes/usage_cost.py` reads the token usage in each Claude run's transcript (and Codex rollouts, when present) and prices it with `prices.json` (OpenRouter list prices read 2026-12-18). `python3 evals/outcomes/costs.py` uses those dollars where they exist and price times seconds elsewhere, in units of one sonnet-medium run, and adds the failure rate times `failure_cost_runs` (5) from `routes.json`.

Re-run on one machine on 2026-12-18. The 52 original tasks that every setting finished (all passed):

| Setting | Pass | Mean $ per task | Mean seconds |
|---|---|---|---|
| sonnet-medium | 52/52 | 0.20 | 30 |
| opus-medium | 52/52 | 0.47 | 73 |
| plan-opus (plan mode) | 52/52 | 0.48 | 69 |
| fable-medium | 52/52 | 0.94 | 152 |

The 16 new tasks (10 harder `f`, 6 decomposable `g`), where models finally differ:

| Setting | Pass | Mean $ per task | Failed |
|---|---|---|---|
| haiku-low | 13/16 | 0.03 | f05, f07, g02 |
| haiku-medium (g only) | 6/6 | 0.03 | none |
| sonnet-medium | 16/16 | 0.24 | none |
| opus-medium | 14/16 | 0.54 | f02, f07 |
| fable-medium | 15/16 | 1.15 | f07 |
| plan-opus (g only) | 6/6 | 0.57 | none |
| plan-sonnet (g only) | 6/6 | 0.23 | none |

Findings:

- A stronger setting is not a better one. Over all 70 tasks Sonnet at medium passes 69, Opus 67 and Fable 67 of 68. Going from Haiku low up to Sonnet rescues five tasks and harms one. Going from Sonnet up to Opus rescues one and harms three (`d06`, `f02`, `f07`); up to Fable, one and one. Opus costs about 2.4 and Fable about 4.8 Sonnet runs, so the extra money buys no pass rate here.
- Plan mode does not pay. It solved nearly every task itself (it delegated on 2 of 64 runs), so it cost what its planner costs: Opus alone $0.48 to $0.57, Sonnet $0.23. Haiku at medium solved the six decomposable tasks for $0.03 each.
- Every thread carries about 53,000 tokens of fixed cache-write overhead (about $0.54 on Fable), which dominates trivial tasks.
- Price times seconds overstated Fable at medium about three times, because it generates slowly. Gemini leaves no token counts in its logs, so it cannot be priced from tokens; Astra and Sol are priced from Codex logs once the quota returns.
- These tasks are self-contained and small. The default head's repository evidence (R8, 152 repository tasks) favours Opus over Sonnet, so the router lets Sonnet compete only for the extreme tier, not for hard.
