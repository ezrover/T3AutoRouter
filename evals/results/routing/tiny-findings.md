# Small-model routing experiment

Keep the existing router. The best direct weight edit got 86 of 171 tiers right. Qwen3-Embedding-0.6B with its fitted classifier got 125 right on the same development prompts. A serious miss means choosing at least two tiers too low.

## Standalone screen

We used 171 repository prompts in 157 groups. We kept the 200 sealed prompts out of these experiments. Each encoder picked the closest of four fixed descriptions. The chat models chose among four letter tokens. The results depend on this wording and scoring method.

| Candidate | Correct | Serious misses |
|---|---:|---:|
| MiniLM L3 | 56 | 21 |
| MiniLM L6 | 62 | 31 |
| MiniLM L12 | 67 | 23 |
| BGE Small | 53 | 50 |
| SmolLM2 135M | 37 | 15 |
| SmolLM2 360M | 43 | 0 |
| Qwen2.5 0.5B Instruct | 40 | 40 |
| GLiClass Edge v3.0 | 46 | 42 |
| Tamarillo Tiny EN | 60 | 0 |

The last two checks ran locally. GLiClass used the same four descriptions. Tamarillo used its published strong-model probability cutoffs of 0.14855, 0.32023 and 0.57906 as tier boundaries. It selected Extreme 124 times. SmolLM2 360M chose Extreme 170 times.

GLiClass revision df03993a2ed98e5e4a0d2dd7efbbd105abe874cf, model SHA-256 ed2600439be991eaab06d831b259e99057a69242acf3a26a61b053695b1b979c.

Tamarillo revision 49969fdff97691d9a52c1836f40cbddd0d042a0a, model SHA-256 486e4f4cda89c9360588baf4b06e08b06119431b27b0469ff27b063a8d2f5ece.

## Weight edits

Astra selected changes to the last feed-forward projection using activations from the other four folds. Each fold used its own edit. The saved fold-zero differences support replay and are unsuitable for deployment. Fixed label vectors came from the original model. Each GPU edit experiment used 32 of 35 forward passes per model, including a replay. The repeated contrast edit produced identical predictions on both MiniLM runs.

| MiniLM L12 method | Correct | Serious misses |
|---|---:|---:|
| Original | 67 | 23 |
| Contrast | 81 | 13 |
| Standardized contrast | 80 | 18 |
| Ordinal contrast | 79 | 14 |
| Error correction | 79 | 3 |
| Decorrelated error correction | 86 | 17 |
| Shuffled targets for decorrelated correction | 37 | 38 |
| Uniform targets | 67 | 23 |

The majority and length controls scored 52 and 59. The grouped bootstrap 95% interval for the best edit was 42.8–57.8%, versus 65.9–79.8% for the Qwen baseline. These development intervals do not correct for model selection. BGE Small reached 114 correct with a separate fitted head, with 10 serious misses.

On 53 tasks with measured outcomes, replaying the default tier table on contrast predictions would pass 53 but send 31 to Fable. The cheapest single setting passed 52. This replay excludes risk overrides and quotas. It cannot establish optimal model or effort choices.

The initial CPU experiment failed its uniform control because the saved tensor shared storage. Its scores were discarded. The corrected GPU runs checked snapshots, rollback, replay and unchanged uniform predictions. One Colab connection failed before the correction job and was released. The retry completed. The direct screen returned a shell parsing error after downloading its results and shutting down during an edit to the runner. All three sets of logits were verified locally. All GPU sessions were released.
