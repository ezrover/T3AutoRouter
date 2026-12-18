# How it works

You type one message. In well under a second, on your own machine, the router decides which Claude model and how much effort the task deserves, starts a normal T3 Code thread with them, and tells you why. This page explains every step, which models are involved, what is and is not trained, and how you change the routes and rules.

[Install it](install.html){.button} [Change the rules](customize.html){.button .secondary}

The default uses unmodified Qwen3-Embedding-0.6B plus log prompt length. The packaged ridge head ranks Sonnet and Opus. Set `T3_ROUTER_CODEX_MODEL` to enable the GPT slot with an available Codex model. Medium is the default effort. The four-tier classifier is optional with `T3_ROUTER_POLICY=tiers`.

## The path of one message

```{=html}
<figure class="fig"><svg viewBox="0 0 780 320" role="img" aria-label="The path of one message, from your keystroke to a running thread"><defs><marker id="ar1" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="ah"/></marker></defs><rect x="10" y="20" width="170" height="64" rx="9" class="b"/><text x="95.0" y="39.5" text-anchor="middle" class="t" font-weight="600">You</text><text x="95.0" y="56.5" text-anchor="middle" class="t">message in a T3 Router</text><text x="95.0" y="73.5" text-anchor="middle" class="t">chat (Full access)</text><rect x="215" y="20" width="170" height="64" rx="9" class="b"/><text x="300.0" y="39.5" text-anchor="middle" class="t" font-weight="600">Hook</text><text x="300.0" y="56.5" text-anchor="middle" class="t">UserPromptSubmit</text><text x="300.0" y="73.5" text-anchor="middle" class="t">runs before any model</text><rect x="420" y="20" width="160" height="64" rx="9" class="b hl2"/><text x="500.0" y="48.0" text-anchor="middle" class="t" font-weight="600">1  Override?</text><text x="500.0" y="65.0" text-anchor="middle" class="t">!opus  !haiku  !gemini…</text><rect x="615" y="20" width="155" height="64" rx="9" class="b"/><text x="692.5" y="48.0" text-anchor="middle" class="t" font-weight="600">2  Classifier</text><text x="692.5" y="65.0" text-anchor="middle" class="t">local, no cloud call</text><rect x="615" y="140" width="155" height="76" rx="9" class="b"/><text x="692.5" y="165.5" text-anchor="middle" class="t" font-weight="600">3  Rules</text><text x="692.5" y="182.5" text-anchor="middle" class="t">explain-only demote,</text><text x="692.5" y="199.5" text-anchor="middle" class="t">risk-word floor</text><rect x="420" y="140" width="160" height="76" rx="9" class="b"/><text x="500.0" y="165.5" text-anchor="middle" class="t" font-weight="600">4  Tier table</text><text x="500.0" y="182.5" text-anchor="middle" class="t">routes.json:</text><text x="500.0" y="199.5" text-anchor="middle" class="t">model + effort</text><rect x="215" y="140" width="170" height="76" rx="9" class="b hl2"/><text x="300.0" y="165.5" text-anchor="middle" class="t" font-weight="600">5  t3 thread start</text><text x="300.0" y="182.5" text-anchor="middle" class="t">project, model,</text><text x="300.0" y="199.5" text-anchor="middle" class="t">effort, your prompt</text><rect x="10" y="140" width="170" height="76" rx="9" class="b hlb"/><text x="95.0" y="165.5" text-anchor="middle" class="t" font-weight="600">New T3 thread</text><text x="95.0" y="182.5" text-anchor="middle" class="t">runs your task on</text><text x="95.0" y="199.5" text-anchor="middle" class="t">the chosen model</text><rect x="215" y="255" width="170" height="50" rx="9" class="b"/><text x="300.0" y="276.0" text-anchor="middle" class="t" font-weight="600">Notice in router chat</text><text x="300.0" y="293.0" text-anchor="middle" class="t">thread id + reason</text><path d="M180 52L213 52" class="a" marker-end="url(#ar1)"/><path d="M385 52L418 52" class="a" marker-end="url(#ar1)"/><path d="M580 52L613 52" class="a" marker-end="url(#ar1)"/><text x="588" y="44" class="m">no</text><path d="M692 84L692 138" class="a" marker-end="url(#ar1)"/><path d="M613 178L582 178" class="a" marker-end="url(#ar1)"/><path d="M418 178L387 178" class="a" marker-end="url(#ar1)"/><path d="M213 178L182 178" class="a" marker-end="url(#ar1)"/><path d="M500 84L500 138" class="a" marker-end="url(#ar1)"/><text x="508" y="116" class="m">yes: skip 2 and 3</text><path d="M300 216L300 253" class="a" marker-end="url(#ar1)"/></svg><figcaption>The path of one message, from your keystroke to a running thread</figcaption></figure>
```

| Step | What happens | Where it lives |
|---|---|---|
| Hook | T3 Code runs a `UserPromptSubmit` hook before the Haiku model in the router chat sees your text. The hook answers with a block, so that model never runs. A second hook denies every tool call as a backstop. | `harness/hooks/route.py`, `deny.py` |
| Guards | It only runs in a **Full access** chat (a CLI-started thread uses the project's default permission mode, so anything lower is refused). One router chat starts one thread; `!new` starts another. A lock stops two messages racing. | `route.py` |
| 1 Override | A first word like `!opus high` skips everything else. | `decide()` in `t3route.py` |
| 2 Classifier | The hybrid ranks eligible solver families. | `classify()` |
| 3 Rules | One-line "explain this" questions can drop to standard; risk words lift to at least hard. | `bounded_question()`, `routes.json` |
| 4 Table | The tier becomes a model and effort. Effort is clamped to what that model accepts. | `routes.json` `tiers` |
| 5 Launch | `t3 thread start <project> - --provider … --model … --option effort=…`, with your prompt on standard input. The project is the folder of the router chat. | `launch()` |
| Notice | The router chat shows the thread id, model, effort, tier and reason. | `describe()` |

If the launch times out or T3 returns no thread id, the router tells you to look in the sidebar before retrying, because the thread may already exist.

## Models: what runs where

A file lock serializes local startup and shutdown for a cache and port. A background helper downloads the model if needed, then owns the server until it exits or you run `t3-router --router-engine stop`. Other commands reuse the healthy server. The helper ends a server that never answers or stops answering, so the next request starts a fresh one. On Windows and Linux the server also ends when its helper is killed. The helper stops only its own child and never signals a process based on a saved PID. On macOS a killed helper can leave its server running; `status` and `stop` then name the process to end. See [engine controls](usage.html#keep-one-engine-running).

| Piece | What it is | Runs on | Cost to you |
|---|---|---|---|
| Embedding model | Qwen3-Embedding **0.6B** Q8 | Bundled CPU engine or external loopback server | Local inference |
| Ridge head | Relative success by solver family, fitted from 152 public tasks | Plain Python | Included |
| Router chat model | Haiku 5.5, low effort, in the `T3 Router` provider | Not used: the hook blocks the message first | None |
| Task thread | The model the router picked | Whatever provider you normally use | Normal usage for that model |

Your prompt is classified locally. It leaves your machine only as the first message of the thread T3 Code starts, exactly as if you had typed it there.

How it was chosen: about a dozen options were compared on one laptop, from encoder routers to 1 to 3 billion parameter chat models and Claude Haiku. The embedding model was the best mix of accuracy, speed (about 0.6 s on a 2019 CPU, 0.16 s on a newer one) and not needing a GPU. The full table is on [models and hardware](models.html).

```{=html}
<figure class="fig"><svg viewBox="0 0 780 284" role="img" aria-label="Inside step 2: embedding model, then a small fitted ridge head"><defs><marker id="ar2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="ah"/></marker></defs><rect x="10" y="30" width="130" height="66" rx="9" class="b"/><text x="75.0" y="50.5" text-anchor="middle" class="t" font-weight="600">Your prompt</text><text x="75.0" y="67.5" text-anchor="middle" class="t">(first 4,000 + last</text><text x="75.0" y="84.5" text-anchor="middle" class="t">2,000 chars if long)</text><rect x="175" y="30" width="170" height="66" rx="9" class="b hlb"/><text x="260.0" y="50.5" text-anchor="middle" class="t" font-weight="600">Qwen3-Embedding</text><text x="260.0" y="67.5" text-anchor="middle" class="t">0.6B or 4B (Q8)</text><text x="260.0" y="84.5" text-anchor="middle" class="t">via llama-server</text><rect x="380" y="30" width="110" height="66" rx="9" class="b"/><text x="435.0" y="50.5" text-anchor="middle" class="t" font-weight="600">Vector</text><text x="435.0" y="67.5" text-anchor="middle" class="t">one point in</text><text x="435.0" y="84.5" text-anchor="middle" class="t">meaning space</text><rect x="525" y="30" width="130" height="66" rx="9" class="b hl2"/><text x="590.0" y="50.5" text-anchor="middle" class="t" font-weight="600">Ridge head</text><text x="590.0" y="67.5" text-anchor="middle" class="t">4 weight vectors</text><text x="590.0" y="84.5" text-anchor="middle" class="t">from 120 examples</text><rect x="690" y="30" width="80" height="66" rx="9" class="b"/><text x="730.0" y="50.5" text-anchor="middle" class="t" font-weight="600">Tier</text><text x="730.0" y="67.5" text-anchor="middle" class="t">highest</text><text x="730.0" y="84.5" text-anchor="middle" class="t">score wins</text><path d="M140 63L173 63" class="a" marker-end="url(#ar2)"/><path d="M345 63L378 63" class="a" marker-end="url(#ar2)"/><path d="M490 63L523 63" class="a" marker-end="url(#ar2)"/><path d="M655 63L688 63" class="a" marker-end="url(#ar2)"/><text x="525" y="130" class="m">example scores for one prompt</text><text x="525" y="152" class="t">trivial</text><rect x="605" y="140" width="16" height="14" rx="3" class="bar"/><text x="525" y="174" class="t">standard</text><rect x="605" y="162" width="35" height="14" rx="3" class="bar"/><text x="525" y="196" class="t">hard</text><rect x="605" y="184" width="93" height="14" rx="3" class="hl"/><text x="525" y="218" class="t">extreme</text><rect x="605" y="206" width="48" height="14" rx="3" class="bar"/><rect x="10" y="150" width="150" height="70" rx="9" class="b"/><text x="85.0" y="172.5" text-anchor="middle" class="t" font-weight="600">examples.json</text><text x="85.0" y="189.5" text-anchor="middle" class="t">30 prompts per tier</text><text x="85.0" y="206.5" text-anchor="middle" class="t">(120 in all)</text><rect x="195" y="150" width="150" height="70" rx="9" class="b hlb"/><text x="270.0" y="172.5" text-anchor="middle" class="t" font-weight="600">Embed each once</text><text x="270.0" y="189.5" text-anchor="middle" class="t">same model, same</text><text x="270.0" y="206.5" text-anchor="middle" class="t">instruction prefix</text><rect x="380" y="150" width="110" height="70" rx="9" class="b hl2"/><text x="435.0" y="172.5" text-anchor="middle" class="t" font-weight="600">Fit ridge</text><text x="435.0" y="189.5" text-anchor="middle" class="t">closed form,</text><text x="435.0" y="206.5" text-anchor="middle" class="t">no training loop</text><path d="M160 185L193 185" class="a" marker-end="url(#ar2)"/><path d="M345 185L378 185" class="a" marker-end="url(#ar2)"/><path d="M435 150L435 100" class="a" stroke-dasharray="4 3" marker-end="url(#ar2)"/><text x="10" y="250" class="m">Fitting runs the first time and again whenever examples.json changes (the cache is keyed on the file hash).</text><text x="10" y="268" class="m">Nothing is fine-tuned: the embedding model never changes; only the small ridge head on top is fitted.</text></svg><figcaption>Inside step 2: embedding model, then a small fitted ridge head</figcaption></figure>
```

## Is anything fine-tuned?

**Not yet.** The router's local expert is an open-weights embedding model, Qwen3-Embedding, plus a small fitted head. That is the honest description today. "Distilled" and "fine-tuned" are the target, and the project's rule is to use those words only after a trained model beats this one on a sealed test set (the TR-GATE in the [specs](specs.html)). No model weights were changed or trained for this router. Two things are fitted, and both are small:

- **The ridge head.** The default ships in `hybrid.json`. The example classifier uses `examples.json` only in legacy mode.
- **Nothing else.** The embedding model is used as downloaded. The risk words and the explain-only check are hand-written rules.

The [outcome study](outcomes.html) compares the unedited hybrid with the weight-programmed variant. Both solved 121 of 152 tasks in grouped evaluation. No single edited checkpoint earned promotion.

### Historical results for the optional tier classifier

| Test | Result |
|---|---|
| 200 new short coding prompts written by Claude Opus | 90% exact tier (0.6B, CPU), 191 of 200 with 4B on a GPU. 99% within one tier. |
| Public strong-or-small dataset (285 prompts) | 93% |
| Real coding tasks (SWE-bench Verified, Terminal-Bench 2.1, CodeRouterBench) | About as good as judging by prompt length (AUC 0.55, 0.61 and 0.37 against 0.56, 0.57 and 0.33 for length alone) |

Read the first row carefully: it measures agreement with one labeller. A second model labelling the same prompts blind agreed with those labels only 56% of the time. On long, vague issue reports the router does not judge difficulty. See [accuracy](accuracy.html).

### What was measured instead

Because the labels are opinions, the repository also contains an **outcome study**: 12 model and effort settings, each run on 54 graded coding tasks through T3 Code, with a hidden test deciding pass or fail.

```{=html}
<figure class="fig"><svg viewBox="0 0 780 344" role="img" aria-label="Measured: 12 model and effort settings on 54 graded tasks. Highlighted bars are routed to by default"><defs><marker id="ar4" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="ah"/></marker></defs><text x="150" y="14" class="m">mean seconds per run</text><text x="140" y="39" text-anchor="end" class="t">sonnet-medium</text><rect x="150" y="26" width="94" height="18" rx="3" class="hl"/><text x="252" y="39" class="m">42 s · 53/54 passed</text><text x="140" y="65" text-anchor="end" class="t">haiku-low</text><rect x="150" y="52" width="105" height="18" rx="3" class="hl"/><text x="263" y="65" class="m">46 s · 52/54 passed</text><text x="140" y="91" text-anchor="end" class="t">opus-medium</text><rect x="150" y="78" width="113" height="18" rx="3" class="hl"/><text x="271" y="91" class="m">50 s · 53/54 passed</text><text x="140" y="117" text-anchor="end" class="t">astra-medium</text><rect x="150" y="104" width="140" height="18" rx="3" class="bar"/><text x="298" y="117" class="m">62 s · 53/54 passed</text><text x="140" y="143" text-anchor="end" class="t">sonnet-high</text><rect x="150" y="130" width="147" height="18" rx="3" class="bar"/><text x="305" y="143" class="m">65 s · 53/54 passed</text><text x="140" y="169" text-anchor="end" class="t">sol-medium</text><rect x="150" y="156" width="173" height="18" rx="3" class="bar"/><text x="331" y="169" class="m">76 s · 52/54 passed</text><text x="140" y="195" text-anchor="end" class="t">haiku-medium</text><rect x="150" y="182" width="186" height="18" rx="3" class="bar"/><text x="344" y="195" class="m">82 s · 51/54 passed</text><text x="140" y="221" text-anchor="end" class="t">opus-high</text><rect x="150" y="208" width="202" height="18" rx="3" class="bar"/><text x="360" y="221" class="m">89 s · 53/54 passed</text><text x="140" y="247" text-anchor="end" class="t">astra-high</text><rect x="150" y="234" width="233" height="18" rx="3" class="bar"/><text x="391" y="247" class="m">103 s · 53/54 passed</text><text x="140" y="273" text-anchor="end" class="t">gemini-medium</text><rect x="150" y="260" width="283" height="18" rx="3" class="bar"/><text x="441" y="273" class="m">125 s · 54/54 passed</text><text x="140" y="299" text-anchor="end" class="t">fable-high</text><rect x="150" y="286" width="353" height="18" rx="3" class="bar"/><text x="511" y="299" class="m">156 s · 53/53 passed</text><text x="140" y="325" text-anchor="end" class="t">gemini-high</text><rect x="150" y="312" width="470" height="18" rx="3" class="bar"/><text x="628" y="325" class="m">208 s · 54/54 passed</text></svg><figcaption>Measured: 12 model and effort settings on 54 graded tasks. Highlighted bars are routed to by default</figcaption></figure>
```

What it shows:

- On specified, test-graded tasks the cheapest setting passed almost everything: Haiku at low effort solved all 9 trivial and all 14 extreme tasks. The tiers someone assigns by feel did not predict which tasks needed a bigger model.
- More effort bought time, not passes: Opus at high took 89 s against 50 s at medium for the same score.
- The tasks are small and fully specified. They say nothing about vague, repository-sized work, so the `extreme` tier stays on Fable.

**Choose a suitable model first. Default to medium effort.** The `hard` tier moved from Opus high to Opus medium on that evidence. Details, tasks and the runner are in [the outcome study](outcomes.html).

### What a fine-tuned router would take

```{=html}
<figure class="fig"><svg viewBox="0 0 780 210" role="img" aria-label="The path toward a trained router, one rung at a time"><defs><marker id="ar6" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="ah"/></marker></defs><rect x="10" y="20" width="138" height="150" rx="9" class="hl2"/><text x="79" y="46" text-anchor="middle" class="t" font-weight="700">Rung 0 (now)</text><text x="79" y="74" text-anchor="middle" class="t">Embedding +</text><text x="79" y="92" text-anchor="middle" class="t">ridge head on</text><text x="79" y="110" text-anchor="middle" class="t">120 examples</text><text x="79" y="150" text-anchor="middle" class="m">90% on own holdout</text><path d="M148 95L160 95" class="a" marker-end="url(#ar6)"/><rect x="162" y="20" width="138" height="150" rx="9" class="b"/><text x="231" y="46" text-anchor="middle" class="t" font-weight="700">Rung 1</text><text x="231" y="74" text-anchor="middle" class="t">Pass and cost</text><text x="231" y="92" text-anchor="middle" class="t">heads on the</text><text x="231" y="110" text-anchor="middle" class="t">same embedding</text><text x="231" y="150" text-anchor="middle" class="m">needs outcome labels</text><path d="M300 95L312 95" class="a" marker-end="url(#ar6)"/><rect x="314" y="20" width="138" height="150" rx="9" class="b"/><text x="383" y="46" text-anchor="middle" class="t" font-weight="700">Rung 2</text><text x="383" y="74" text-anchor="middle" class="t">Probes on a 4B</text><text x="383" y="92" text-anchor="middle" class="t">model's hidden</text><text x="383" y="110" text-anchor="middle" class="t">states</text><text x="383" y="150" text-anchor="middle" class="m">only if 1 plateaus</text><path d="M452 95L464 95" class="a" marker-end="url(#ar6)"/><rect x="466" y="20" width="138" height="150" rx="9" class="b"/><text x="535" y="46" text-anchor="middle" class="t" font-weight="700">Rung 3</text><text x="535" y="74" text-anchor="middle" class="t">LoRA fine-tune</text><text x="535" y="92" text-anchor="middle" class="t">of the embedding</text><text x="535" y="110" text-anchor="middle" class="t">model</text><text x="535" y="150" text-anchor="middle" class="m">only if 2 beats 1</text><path d="M604 95L616 95" class="a" marker-end="url(#ar6)"/><rect x="618" y="20" width="138" height="150" rx="9" class="b"/><text x="687" y="46" text-anchor="middle" class="t" font-weight="700">Rung 4</text><text x="687" y="74" text-anchor="middle" class="t">Small generative</text><text x="687" y="92" text-anchor="middle" class="t">router distilled</text><text x="687" y="110" text-anchor="middle" class="t">from a teacher</text><text x="687" y="150" text-anchor="middle" class="m">needs control runs</text><text x="10" y="196" class="m">Move up a rung only when the one before it is not enough.</text></svg><figcaption>The path toward a trained router, one rung at a time</figcaption></figure>
```

Editing weights without training (weight-space programming) is in the toolkit as a guarded arena. One edit has been run on this router's model and changed nothing measurable (sealed score 0.930 before, 0.925 after), so it is a tool to try, not a result. A trained router needs labels that say what actually worked, not what someone guessed. The plan, with controls (a no-teacher run and a uniform-teacher run, so a distillation gain cannot be confused with simple label smoothing), is in [training a router](training.html). The next data it needs is tasks where the small models fail about half the time, or labels from your own thread history.

## The rules, in order

```{=html}
<figure class="fig"><svg viewBox="0 0 780 326" role="img" aria-label="The decision order: first match wins at step 2, later steps can only move the tier up or down once"><defs><marker id="ar3" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="ah"/></marker></defs><circle cx="26" cy="32" r="14" class="hl"/><text x="26" y="37" text-anchor="middle" class="hlt">1</text><rect x="52" y="10" width="716" height="44" rx="9" class="b"/><text x="68" y="29" class="t" font-weight="600">Strip T3 notice, refuse an empty message</text><text x="68" y="46" class="m">stops: nothing to route</text><circle cx="26" cy="84" r="14" class="hl"/><text x="26" y="89" text-anchor="middle" class="hlt">2</text><rect x="52" y="62" width="716" height="44" rx="9" class="b"/><text x="68" y="81" class="t" font-weight="600">Override  !alias [effort]</text><text x="68" y="98" class="m">wins outright; effort defaults to medium</text><circle cx="26" cy="136" r="14" class="hl"/><text x="26" y="141" text-anchor="middle" class="hlt">3</text><rect x="52" y="114" width="716" height="44" rx="9" class="b"/><text x="68" y="133" class="t" font-weight="600">Classifier picks a tier</text><text x="68" y="150" class="m">if it cannot run: standard, and the notice says so</text><circle cx="26" cy="188" r="14" class="hl"/><text x="26" y="193" text-anchor="middle" class="hlt">4</text><rect x="52" y="166" width="716" height="44" rx="9" class="b"/><text x="68" y="185" class="t" font-weight="600">One explanation or lookup?  hard/extreme → standard</text><text x="68" y="202" class="m">only lowers; skipped when a risk word is present</text><circle cx="26" cy="240" r="14" class="hl"/><text x="26" y="245" text-anchor="middle" class="hlt">5</text><rect x="52" y="218" width="716" height="44" rx="9" class="b"/><text x="68" y="237" class="t" font-weight="600">Risk word?  tier becomes at least hard</text><text x="68" y="254" class="m">only raises</text><circle cx="26" cy="292" r="14" class="hl"/><text x="26" y="297" text-anchor="middle" class="hlt">6</text><rect x="52" y="270" width="716" height="44" rx="9" class="b"/><text x="68" y="289" class="t" font-weight="600">Tier table → model + effort</text><text x="68" y="306" class="m">clamped to the model's own effort levels</text></svg><figcaption>The decision order: first match wins at step 2, later steps can only move the tier up or down once</figcaption></figure>
```

**Risk words** raise the tier to at least `hard`. The current expression matches: double charge, leak (and leaked, leaks, leaking), breach, data loss, corrupt, race condition, vulnerab(ility, le), takeover or take over, production database. They are deliberately narrow, because broad words such as "security" pushed ordinary tasks up.

**The explain-only check** lowers `hard` or `extreme` to `standard` for a single short lookup or explanation ("what does this error mean?"). It skips anything over 700 characters, with more than one question mark or more than three lines, and anything that mentions fixing, building, deploying, debugging, security, production, payments, medical or legal matters, and similar action or high-stakes words. It never lowers a prompt with a risk word.

**If the classifier fails** (no `llama-server`, download not finished), the tier is `standard` and the notice says "classifier unavailable". The risk floor still applies.

**Available routes and overrides** (`routes.json`)

| Tier | Choose it when | Model, effort |
|---|---|---|
| trivial | One obvious step; a mistake is seen at once | Haiku 5.5, medium |
| standard | Clear goal and method; a test or a look confirms it | Sonnet 5.5, medium |
| hard | Cause unknown, parts interact, or a silent mistake costs money, data or security | Opus 5.5, medium |
| extreme | A whole system, proof or research with many dependent decisions | Fable 5.2, medium |

## Using it day to day

You are in a `T3 Router` chat in a project, with Full access. A few habits make it work well:

| You want | Type |
|---|---|
| Let the router decide | Just describe the task. |
| A specific model | `!haiku`, `!sonnet`, `!opus`, `!fable` or `!gemini`, then the task. |
| A specific effort too | `!opus high` (`low`, `medium`, `high`, `xhigh` or `max`). Without one, medium is used. |
| A second thread from the same chat | `!new` on its own line or before the task. |
| To see the choice without starting anything | `python3 harness/skill/t3-router/t3route.py --dry-run "your task"` |

The notice identifies the chosen model, effort and reason. The optional tier classifier also shows the closest examples.

Habits that help:

- Override upward for work where a silent mistake is expensive and the words do not trigger a risk rule (auth changes, billing logic, migrations). Override downward for chores you know are mechanical.
- Put the goal, the failing behaviour and the location in the first message. The router sees only that message, not your repository.
- Retry safely: if T3 times out, check the sidebar for the thread before sending `!new`.
- Limits to remember: attachments are not forwarded, automatic routing picks Claude models only (use `!gemini` by hand), and both the router chat and the new thread appear in the sidebar.

## How you improve the routes and rules

Everything is in `harness/skill/t3-router/`. After a change, run the tests and rebuild:

```sh
python3 -B -m unittest discover -s tests
bash build.sh
```

```{=html}
<figure class="fig"><svg viewBox="0 0 780 150" role="img" aria-label="The loop for improving the router"><defs><marker id="ar5" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="ah"/></marker></defs><rect x="10" y="30" width="138" height="64" rx="9" class="b"/><text x="79.0" y="58.0" text-anchor="middle" class="t" font-weight="600">1  Spot it</text><text x="79.0" y="75.0" text-anchor="middle" class="t">read the notice</text><path d="M148 62L160 62" class="a" marker-end="url(#ar5)"/><rect x="162" y="30" width="138" height="64" rx="9" class="b hl2"/><text x="231.0" y="58.0" text-anchor="middle" class="t" font-weight="600">2  Add the prompt</text><text x="231.0" y="75.0" text-anchor="middle" class="t">to examples.json</text><path d="M300 62L312 62" class="a" marker-end="url(#ar5)"/><rect x="314" y="30" width="138" height="64" rx="9" class="b"/><text x="383.0" y="58.0" text-anchor="middle" class="t" font-weight="600">3  Score it</text><text x="383.0" y="75.0" text-anchor="middle" class="t">evals/run.py</text><path d="M452 62L464 62" class="a" marker-end="url(#ar5)"/><rect x="466" y="30" width="138" height="64" rx="9" class="b"/><text x="535.0" y="58.0" text-anchor="middle" class="t" font-weight="600">4  Test, rebuild</text><text x="535.0" y="75.0" text-anchor="middle" class="t">build.sh</text><path d="M604 62L616 62" class="a" marker-end="url(#ar5)"/><rect x="618" y="30" width="138" height="64" rx="9" class="b"/><text x="687.0" y="58.0" text-anchor="middle" class="t" font-weight="600">5  Dry-run</text><text x="687.0" y="75.0" text-anchor="middle" class="t">--dry-run</text><path d="M691 96L691 128L79 128L79 98" class="a" fill="none" stroke-dasharray="4 3" marker-end="url(#ar5)"/><text x="230" y="122" class="m">repeat on the next misroute; never tune on evals/holdout.json</text></svg><figcaption>The loop for improving the router</figcaption></figure>
```

| Symptom | Change | File |
|---|---|---|
| A tier uses too much or too little model | Edit the model and effort for that tier. Prefer evidence: rerun `python3 evals/outcomes/analyze.py` and look at pass rate against time for the setting. | `routes.json` → `tiers` |
| An example-based route is wrong | In local `tiers` mode, update `examples.json` and rebuild. |
| A dangerous kind of task is under-routed and has distinctive words | Add the words to the `risk` expression. Keep it narrow and test with `--dry-run`. | `routes.json` → `risk` |
| You want a shortcut for another model | Add it to `aliases`. A model served by another provider also needs `other_providers`, with the provider id, its effort option name and the efforts it accepts. | `routes.json` |
| You want the table to use another provider's model automatically | Point a tier at it and add the same `other_providers` entry. Test with `--dry-run` and one real start first; automatic routing has only been used with Claude models. | `routes.json` |
| You do not want a model used at all, or want a different effort | Add the model to `exclude`, or change the effort in `tiers`. See [limit a model's quota](#limit-a-models-quota-or-leave-it-out). | `routes.json` |
| Short explain-only questions are over- or under-routed | Adjust the word list in `bounded_question()`, then add tests. | `t3route.py` |

How to know a change helped:

1. `python3 evals/run.py` scores the 200 held-out prompts. Do not tune on `evals/holdout.json`; once you do, its score means nothing. Keep your own corrections as a separate list.
2. `python3 evals/external.py` and `python3 evals/coding.py` check public and real coding data. Expect small movement.
3. `python3 evals/outcomes/grid.py` measures what models actually pass. Add tasks of your own as folders under `evals/outcomes/tasks/` (a prompt, starter files, a hidden test and a reference solution) and rerun `analyze.py`.
4. `python3 evals/local/bench.py` repeats the model comparison on your hardware.

For the hybrid, compare actual solver outcomes before changing the scoring layer. The [outcome study](outcomes.html) explains how to reproduce the head.

## Limit a model's quota or leave it out

Three optional keys in `routes.json` keep the router from draining a model. Nothing changes until you add them.

```json
{
  "exclude": ["claude-fable-5-2"],
  "fallbacks": { "extreme": [["claude-opus-5-5", "high"]] },
  "limits": {
    "claude-opus-5-5": { "max_threads": 20, "per_hours": 24 },
    "claude-sonnet-5-5": {
      "remaining_command": "/path/to/my-quota-script",
      "min_remaining_percent": 30
    }
  }
}
```

- **`exclude`** removes a model from automatic choices.
- **`limits.<model>.max_threads`** is a budget of threads the router will start on that model within `per_hours` hours (24 if left out). Only real launches count, not `--dry-run`.
- **`limits.<model>.remaining_command`** is a program you supply that prints the percent of quota left. The router runs it without a shell (10-second limit). If the number is below `min_remaining_percent`, the model is skipped. If the command fails or prints something else, the router carries on as if nothing was wrong.
- **`fallbacks`** lists, per tier, the `[model, effort]` pairs to try next. Then it tries cheaper tiers in descending order. A risk word restricts all automatic choices to the hard and extreme models. If nothing is available it says why and starts nothing.

Your explicit `!opus`-style overrides ignore exclusions and limits, because you asked for that model. `python3 harness/skill/t3-router/t3route.py --status` shows what is available now and why a model was skipped. The reason is also added to the decision line, so you can see it in the thread.

## Make your own decision model

The `distill/` folder and the skill `skills/specialize-open-weight-model` give an agent everything needed to train and check a replacement for the shipped model. Install the skill into your agent with `distill/distill.sh install-skill`, then ask it to specialize the router's model. The stages, each runnable alone:

| Stage | What it does |
|---|---|
| `distill.sh data` | Builds the labelled pool and a sealed test set that is never trained on. Splits are grouped by theme so near-copies cannot leak. |
| `distill.sh heads` | Fits the cheap heads and prints their controls: majority class, prompt length, shuffled labels. |
| `distill.sh train` | LoRA fine-tune on a Colab GPU, merge, convert to a Q8 GGUF. Releases the machine when done, even on failure. |
| `distill.sh parity` | Proves the GGUF matches the trained model (mean cosine at least 0.98). |
| `distill.sh score` | Scores the trained model on the sealed set next to its controls. |
| `distill.sh wsp` | Weight-space edit with no training, inside a guarded arena: forward-pass budget, locked tensors, sparse hashed diff, rollback. |

To use the result, point the router at the GGUF with `T3_ROUTER_MODEL_FILE=/path/to/model.gguf` (and `T3_ROUTER_POOLING` if it does not pool on the last token). It gets its own port and its own fitted head.

**Words to use.** A *distilled* model learned from a teacher's outputs or from measured outcomes. A *fine-tuned* model had its base weights trained (LoRA counts). A *fitted head* trains only a small layer on frozen embeddings, which is what ships today. A *weight-space edit* changes weights by calculation, with no training. The umbrella word that is always accurate is *specialize*, which is why the skill is called `specialize-open-weight-model`.

**What has run so far.** The pipeline has run end to end on a smoke-sized job (one epoch on a T4, GGUF parity 0.9995). A full run with controls has not, because the outcome data has nothing to learn from yet: the cheapest setting passed 52 of 53 tasks. The next step is harder tasks, or labels from your own thread history.

## What it cannot do yet

- It cannot see your repository, only the first message, so a vague prompt about a hard problem is routed as vague.
- Tier labels are opinions, so the 90% score is agreement with one labeller, not proof of the right model.
- It picks Claude models automatically. Codex and Gemini models work only by override, although the outcome study ran both and they solved the same tasks.
- There is no learning from outcomes yet. That is the training plan above.

Next: [change the routing](customize.html), [technical reference](reference.html) and [troubleshooting](troubleshooting.html).
