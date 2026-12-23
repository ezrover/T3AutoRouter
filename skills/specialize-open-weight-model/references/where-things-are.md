# Where things are

| Need | Path |
|---|---|
| The ladder of methods and the plan | `docs/router-training.md` |
| Requirements and their status | `SPECS.md` |
| Build the data | `distill/build_dataset.py` |
| Heads and controls | `distill/fit_heads.py` |
| LoRA fine-tune (GPU) | `distill/lora_finetune.py` |
| GGUF export and parity | `distill/export_gguf.py`, `distill/parity.py` |
| Weight-space edit arena | `distill/wsp.py` |
| Outcome study that supplies labels | `evals/outcomes/` |
| Router settings | `harness/skill/t3-router/routes.json` |
| Using a trained model | set `T3_ROUTER_MODEL_FILE`; optional `T3_ROUTER_POOLING` (default `last`) |
