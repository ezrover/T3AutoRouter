#!/usr/bin/env python3
"""Check that the GGUF the router will load reproduces the Hugging Face model's embeddings.

reference_embeddings.json is written by lora_finetune.py from the merged model. This script embeds the same prompts
through llama-server using T3_ROUTER_MODEL_FILE and compares. A mean cosine below 0.98 means the conversion, the
pooling mode or the instruction prefix differs, and the router's results would not match what you measured.

  T3_ROUTER_MODEL_FILE=out/router-embedding-Q8_0.gguf python3 parity.py --reference out/reference_embeddings.json
"""
import argparse, json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness/skill/t3-router"))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--reference", required=True)
    p.add_argument("--min-cosine", type=float, default=0.98)
    args = p.parse_args(argv)
    import engine, t3route
    ref = json.loads(Path(args.reference).read_text())
    engine.ensure_server()
    cosines = [float(np.dot(t3route.embed(t), np.array(v))) for t, v in zip(ref["prompts"], ref["vectors"])]
    mean, low = float(np.mean(cosines)), float(min(cosines))
    print(json.dumps({"prompts": len(cosines), "mean_cosine": round(mean, 5), "min_cosine": round(low, 5)}))
    if mean < args.min_cosine:
        sys.exit(f"parity failed: mean cosine {mean:.4f} < {args.min_cosine}")


if __name__ == "__main__":
    main()
