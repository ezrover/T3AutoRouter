# Change the routing

All routing settings are in `harness/skill/t3-router/`. After any change, run the tests and rebuild:

```sh
python3 -B tests/test_router.py
bash build.sh
```

## Change which model serves a tier

Choose the model first and default to medium effort. Check `python3 evals/outcomes/analyze.py` before raising a tier; the [outcome study](outcomes.html) explains what it shows. The [How it works](how-it-works.html#how-you-improve-the-routes-and-rules) page covers the whole improvement loop.

Edit `tiers` in `routes.json`. Each entry is `[model id, effort]`:

```json
"standard": ["claude-sonnet-5-6", "medium"]
```

`provider` names the T3 provider instance used for these models.

## Limit a model or leave it out

To spare a model's quota, add `exclude`, `fallbacks` or `limits` to `routes.json`. Examples and the exact rules are in [How it works](how-it-works.html#limit-a-models-quota-or-leave-it-out). `t3route.py --status` shows what is available.

## Add or change overrides

`aliases` maps the word after `!` to a model id. A model served by a different provider also needs an entry in `other_providers` with its `provider`, the name of its effort `option` and the `efforts` it accepts.

## Change the risk words

`risk` is a regular expression. A match raises the tier to at least `hard`.

## Change the optional tier classifier

Set `T3_ROUTER_POLICY=tiers` for local inference before using the instructions below.

Add your own prompts to `examples.json` under the tier they belong to. The classifier is fitted again the next time it runs, because the cache is keyed on the file's contents. Corrections from real use help most.

Score your change with `python3 evals/run.py`. Do not tune on `evals/holdout.json`, or its score stops meaning anything.
