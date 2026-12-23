"""Replay the old tier policy and default hybrid on identical recorded Q8 embeddings."""
import hashlib
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "harness/skill/t3-router"))
import engine, t3route

def main(folder):
    rows = [r for r in map(json.loads, (folder/"data/dataset.jsonl").read_text().splitlines()) if r.get("passes")]
    source = folder/"vectors-0.6B.json"
    vectors = json.loads(source.read_bytes()) if source.exists() else {}
    live = t3route.embed
    ensure = engine.ensure_server
    def embed(prompt):
        key = hashlib.sha256(prompt.encode()).hexdigest()
        if key not in vectors:
            ensure()
            vectors[key] = live(prompt)
        return vectors[key]
    aliases = {v:k for k,v in t3route.ROUTES["aliases"].items()}
    results = {}
    with patch.object(engine, "ensure_server"), patch.object(t3route, "embed", embed), \
            patch.dict(os.environ, T3_ROUTER_EMBED_URL="local", T3_ROUTER_CODEX_MODEL="",
                       T3_ROUTER_MODEL_FILE="", T3_ROUTER_MODEL="0.6B"):
        engine.model_size.cache_clear()
        for policy in ("tiers","hybrid"):
            os.environ["T3_ROUTER_POLICY"] = policy
            results[policy] = {}
            for row in rows:
                decision = t3route.decide(row["prompt"], strict=True)
                name = aliases[decision["model"]] + "-" + decision["effort"]
                results[policy][row["id"]] = [name, row["passes"].get(name)]
    common = [k for k in results["tiers"] if all(p[k][1] is not None for p in results.values())]
    for policy, picks in results.items():
        print(policy, "paired", sum(picks[k][1] for k in common), "/", len(common),
              "unmeasured", sum(v[1] is None for v in picks.values()), file=sys.stderr)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
