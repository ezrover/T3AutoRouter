#!/usr/bin/env python3
"""Stream SHA-256-verified routing examples from uchicagobooth/SWE-Decision (Apache-2.0).

Uses the dataset's RELEASE_COMPLETE.json and manifest.json to verify every downloaded Parquet shard
before yielding examples, so training runs are pinned to an exact revision and content hash.
"""
import hashlib
import json
import random
import re

REPO_ID = "uchicagobooth/SWE-Decision"
REVISION = "f3becfe006f71916ec3738db199e8220ef7fa234"
MANIFEST_SHA256 = "4cf85cd71752794ab71e34a82f91eb22b768ee5fa90d282c0793d290dcd31d10"


def compact_option(text):
    """Compact a SWE-Decision option history into a short (~48-token) subject + outcome profile.

    Raw option texts span 3-8K chars of reference MCQ prose, so naive head-truncation drops the
    observed outcomes entirely. Extracting each reference's subject, assigned probability, and
    correctness preserves all k outcomes in ~48 tokens and increases deduplication.
    """
    subjects = re.findall(r"Subject:\s*(.+)", text)
    probs = re.findall(r"Probability assigned by this model to the correct answer:\s*([0-9.]+)", text)
    corrects = re.findall(r"Model's highest-probability answer was correct:\s*(Yes|No)", text, re.I)
    if subjects and len(probs) == len(subjects) and len(corrects) == len(subjects):
        parts = [f"{s.strip()} p={float(p):.2f} {c.lower()}" for s, p, c in zip(subjects, probs, corrects)]
        return "Candidate history: " + "; ".join(parts)
    return text[:400]


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_routing_subset(split="train", max_rows=50000, max_options=4, max_per_env=5, seed=0,
                        revision=REVISION, repo_id=REPO_ID, expected_manifest_sha256=MANIFEST_SHA256, token=None):
    """Download and verify Parquet shards across the split, sampling with a per-question cap.

    Shuffles shard order with `seed` and caps rows per distinct `env` (question) to `max_per_env`
    so a subset spans many distinct questions instead of clustering on the first few shards.
    Returns (rows, manifest_info).
    """
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download

    kw = dict(repo_id=repo_id, repo_type="dataset", revision=revision, token=token)
    with open(hf_hub_download(filename="RELEASE_COMPLETE.json", **kw), encoding="utf-8") as f:
        complete = json.load(f)
    mpath = hf_hub_download(filename="manifest.json", **kw)
    actual_manifest_sha = _sha256_file(mpath)
    if actual_manifest_sha != complete["manifest_sha256"]:
        raise ValueError("SWE-Decision manifest.json SHA-256 mismatch against RELEASE_COMPLETE.json")
    if expected_manifest_sha256 and revision == REVISION and actual_manifest_sha != expected_manifest_sha256:
        raise ValueError("SWE-Decision manifest.json SHA-256 mismatch against pinned MANIFEST_SHA256")
    with open(mpath, encoding="utf-8") as f:
        manifest = json.load(f)

    routing_shards = [s for s in manifest["files"] if s["split"] == split and s["task"] == "routing"]
    random.Random(seed).shuffle(routing_shards)

    rows = []
    shards_used = []
    env_counts = {}
    for shard in routing_shards:
        spath = hf_hub_download(filename=shard["path"], **kw)
        if _sha256_file(spath) != shard["sha256"]:
            raise ValueError(f"SWE-Decision shard SHA-256 mismatch: {shard['path']}")
        shards_used.append({"path": shard["path"], "sha256": shard["sha256"]})
        pf = pq.ParquetFile(spath)
        for batch in pf.iter_batches(batch_size=512, columns=["id", "env", "options", "target", "gold_label"]):
            for item in batch.to_pylist():
                opts = item["options"]
                if max_options and len(opts) > max_options:
                    continue
                env_key = hashlib.sha256(item["env"].encode("utf-8")).hexdigest()
                if max_per_env and env_counts.get(env_key, 0) >= max_per_env:
                    continue
                target = json.loads(item["target"]) if isinstance(item["target"], str) else item["target"]
                ids = [o["id"] for o in opts]
                probs = [float(target[i]) for i in ids]
                total = sum(probs)
                if total <= 0:
                    continue
                probs = [p / total for p in probs]
                if item["gold_label"] not in ids:
                    raise ValueError(f"SWE-Decision row {item['id']} has gold_label {item['gold_label']!r} not in {ids}")
                gold = ids.index(item["gold_label"])
                env_counts[env_key] = env_counts.get(env_key, 0) + 1
                rows.append({
                    "id": item["id"],
                    "env": item["env"],
                    "env_hash": env_key,
                    "options": [compact_option(o["text"]) for o in opts],
                    "probs": probs,
                    "gold_idx": gold,
                })
                if len(rows) >= max_rows:
                    return rows, {
                        "repo_id": repo_id,
                        "revision": revision,
                        "split": split,
                        "manifest_sha256": actual_manifest_sha,
                        "max_options": max_options,
                        "max_per_env": max_per_env,
                        "seed": seed,
                        "rows": len(rows),
                        "distinct_envs": len(env_counts),
                        "shards": shards_used,
                    }
    return rows, {
        "repo_id": repo_id,
        "revision": revision,
        "split": split,
        "manifest_sha256": actual_manifest_sha,
        "max_options": max_options,
        "max_per_env": max_per_env,
        "seed": seed,
        "rows": len(rows),
        "distinct_envs": len(env_counts),
        "shards": shards_used,
    }
