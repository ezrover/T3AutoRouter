---
name: improve-t3-router
description: "Use for the daily self-improvement pass of the T3 router, or when asked to review what the router did, find and fix its mistakes, or improve its model selection from its own logs. Reads the previous day's router log, checks the earlier day's changes against what happened since, fixes defects, and records every finding and change in the improvement journal. Not for retraining the classifier (use specialize-open-weight-model) or for editing routing without log evidence."
---

# Improve the T3 router from its own logs

The router writes one log per day. A daily pass reads yesterday's log, judges the changes made on earlier days, fixes what the evidence supports, and writes down what it did so tomorrow's pass can confirm or undo it. The loop is the point: every change carries a test that tomorrow can run.

## What is logged

`harness/skill/t3-router/routerlog.py` appends JSON lines to `<log dir>/YYYY-MM-DD.jsonl`. The log dir is `T3_ROUTER_LOG_DIR`, else `<T3_ROUTER_CACHE>/logs` (default `~/.cache/t3-router/logs`). Local date. `T3_ROUTER_LOG=off` disables logging; `T3_ROUTER_LOG_DAYS` (default 90) sets retention.

| kind | holds |
|---|---|
| `hook_call` | the raw message the hook received, permission mode, project, hashed session |
| `decision` | prompt, tier, model, effort, reason, the router's reasoning in `trace` (classifier scores or closest examples, risk word, raised/lowered tier, skipped models, override, classifier error), seconds |
| `decision_failed` | the prompt and the error |
| `tool` | each `t3` call: argv, return code, stdout, stderr, seconds |
| `launch` | thread id, model, effort, tier, project |
| `hook_reply` | the text the hook returned to the user |
| `result` | the routed thread's final state and its messages (written by `t3route.py --collect`) |
| `outcome` | pass, fail or rework, from `t3route.py --outcome THREAD RESULT` |
| `journal` | this skill's own record: `review`, `change` and `verdict` entries |

The logs hold private prompts. They stay outside the repository. Never copy a prompt, a reply, a path or a thread id into a repository file, a commit message or a fixture; describe the pattern in new words instead.

## The daily pass

Run from the repository root. `H` is `python3 skills/improve-t3-router/scripts/review.py`.

1. **Collect.** `python3 harness/skill/t3-router/t3route.py --collect` logs the final messages of threads that finished and prunes old logs. If `t3` is unreachable, say so in the review entry and continue with what is logged.
2. **Confirm earlier work first.** `H pending` lists changes whose `verify_on` date has come with no verdict. For each, compare the metric it named with the days since it landed (`H digest DAY` per day). Write a `verdict` entry: `confirmed` when the metric moved the right way and nothing regressed, `inconclusive` with a new `verify_on` when there is too little data (under 20 launches or no case of the pattern), or `reverted` after you undo the change with a patch edit and rerun the tests. A change that made things worse is reverted today, not kept for another day.
3. **Read yesterday.** `H digest` summarises counts, routes, failures and flagged decisions. Then read the raw events that matter with `H show DAY decision`, `H show DAY result` and `H show DAY tool`. A digest finds the places to look; the diagnosis comes from reading the prompt, the router's `trace` and the thread's reply together.
4. **Sort what you find.**
   - *Defect* (a tool call failed, the classifier was unavailable, a hook reply started nothing, a traceback, a wrong quota skip): fix where it first went wrong, add a test that fails without the fix.
   - *Log gap* (you could not tell why something happened): add the missing field to the log, with a test.
   - *Mis-route* (an override such as `!opus` right after a cheaper route, a thread that ran again or ended failing, or an outcome of `fail` or `rework`): needs evidence before any routing change. One day rarely suffices. Record it in the review entry as a candidate with a short paraphrase, and act when the same pattern appears on at least three launches or the cost of waiting is a defect.
   - *Cost or quota* (a model skipped for quota, a tier that always lands on its fallback): check `evals/outcomes/costs.py` and `routes.json`, then apply the evidence rules below.
5. **Tag outcomes you can prove.** Mark a thread with `t3route.py --outcome THREAD pass|fail|rework` only when its logged reply or a later thread shows the result (tests passed, the user restated the task, a fix followed). Do not guess; an untagged thread is better than a wrong tag, because `costs.py` switches to observed failure rates after 30 tagged threads.
6. **Change code, with proof.** Follow the repository rules in `AGENTS.md`:
   - A change to routing needs a before and after number from `python3 evals/run.py` or `evals/outcomes` (run `python3 evals/outcomes/analyze.py` first). Never tune on `evals/holdout.json`.
   - Keep the risk-word floor and the `!` overrides in code.
   - Say "distilled" or "fine-tuned" only as `SPECS.md` allows. A new classifier or head goes through `skills/specialize-open-weight-model`.
   - After any change: `python3 -B -m unittest discover -s tests`, then `bash build.sh` if `harness/` changed, then `python3 docs/_src/build.py` if docs changed, and `node scripts/privacy/privacy-gate.mjs` before any commit.
   - Do not commit or push. Leave changes in the working tree and preserve other uncommitted work. The owner commits when they ask.
7. **Journal.** Write one `change` entry per change and one `review` entry for the day, with `H journal '<json>'`:
   ```
   {"entry":"review","day":"YYYY-MM-DD","launched":N,"findings":["..."],"candidates":["..."],"verdicts":["id: confirmed"]}
   {"entry":"change","id":"YYYYMMDD-short-name","files":["..."],"why":"the logged pattern, paraphrased","metric":"what to count","baseline":"the number today","target":"the number that confirms it","verify_on":"YYYY-MM-DD","revert":"how to undo"}
   {"entry":"verdict","change_id":"...","result":"confirmed|reverted|inconclusive","evidence":"numbers from the days since"}
   ```
   Pick `verify_on` three days out, or later when traffic is light. A change with no metric that tomorrow can read is not finished.
8. **Report.** One short summary: the day's counts, verdicts on earlier changes, what you changed and where, what stays a candidate, and anything that needs the owner (a routing change that needs approval, an unreachable `t3`).

## Numbers worth watching

Read them from `H digest`; compare days, not single values.

- Classifier-unavailable rate. Above a few percent, the router is guessing `standard`.
- Override rate by alias. A user who retypes `!opus` after a cheaper route is a labelled mis-route.
- Threads with `runCount` above 1, and `rework` or `fail` outcomes, per model and tier.
- Skips for quota, and how often a tier lands on a fallback.
- `t3 thread start` failures and seconds; hook replies that started nothing.
- Spend per tier against `costs.json`, once outcomes pass 30 tagged threads.

## Limits

The log has the routed thread's messages, not its tool calls or reasoning. For those, the Claude transcripts that `evals/outcomes/usage_cost.py` reads cover tokens and cost. When a diagnosis needs more than the messages, say what is missing and add it to the log rather than guessing.
