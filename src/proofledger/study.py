"""FinRank pooled-text retrieval; scoring labels stay in this module."""

import hashlib
import json
import math
import random
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from .retrieval import Encoder, Sparse, fusion, order

VENDOR = Path("data/vendor/FinRank")
OUT = Path("results")
WORK = Path("data/work")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf8")
    tmp.replace(path)


def records():
    return [
        json.loads(s)
        for s in (VENDOR / "FinRank.jsonl").read_text(encoding="utf8").splitlines()
        if s
    ]


def sample(rows, n):
    groups = defaultdict(list)
    for r in sorted(rows, key=lambda x: x["id"]):
        groups[r["reasoning_type"], r["passage_type"]].append(r["id"])
    target = {g: n * len(items) / len(rows) for g, items in groups.items()}
    counts = {g: math.floor(x) for g, x in target.items()}
    for g in sorted(groups, key=lambda g: (counts[g] - target[g], g))[
        : n - sum(counts.values())
    ]:
        counts[g] += 1
    rng = random.Random(42)
    return [i for g in sorted(groups) for i in rng.sample(groups[g], counts[g])]


def metrics(ranking, gold):
    ranks = [i + 1 for i, doc in enumerate(ranking) if doc in gold]
    result = {"mrr": 1 / min(ranks) if ranks else 0}
    for k in [3, 5, 10]:
        hits = sum(r <= k for r in ranks)
        result.update(
            {
                f"recall@{k}": hits / len(gold),
                f"hit@{k}": int(hits > 0),
                f"complete@{k}": int(hits == len(gold)),
            }
        )
    return result


def evaluate():
    rows = records()
    by_id = {r["id"]: r for r in rows}
    splits_file = VENDOR / "baselines/splits.json"
    splits = json.loads(splits_file.read_text())["random"]
    texts = list(
        dict.fromkeys(
            p["text"]
            for r in rows
            for p in r["passages"] + r["hard_negatives"]
            if p["text"].strip()
        )
    )
    ids = {t: i for i, t in enumerate(texts)}
    selected = {
        s: sample([by_id[i] for i in splits[p]], n)
        for s, p, n in [("development", "train", 20), ("generation", "test", 60)]
    }
    manifest = {
        **selected,
        "retrieval_test": splits["test"],
        "seed": 42,
        "dataset_sha256": digest((VENDOR / "FinRank.jsonl").read_bytes()),
        "split_sha256": digest(splits_file.read_bytes()),
        "corpus_size": len(texts),
        "strata": {
            s: dict(
                Counter(
                    by_id[i]["reasoning_type"] + " / " + by_id[i]["passage_type"]
                    for i in values
                )
            )
            for s, values in selected.items()
        },
    }
    manifest_path = OUT / "finrank-sample.json"
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != manifest:
        raise ValueError("Sample changed; use a new study directory")
    save(manifest_path, manifest)
    WORK.mkdir(parents=True, exist_ok=True)
    cache_key = digest(
        json.dumps([manifest["dataset_sha256"], "minilm256-v1"]).encode()
    )[:16]
    db = sqlite3.connect(WORK / f"retrieval-{cache_key}.sqlite3")
    db.execute(
        "CREATE TABLE IF NOT EXISTS scores (split, q, method, payload, PRIMARY KEY(split,q,method))"
    )
    sparse = Sparse(texts)
    encoder = Encoder()
    blocks = []
    for start in range(0, len(texts), 128):
        path = WORK / f"minilm-{cache_key}-{start}.npy"
        if not path.exists():
            block = encoder.encode(texts[start : start + 128])
            tmp = path.with_suffix(".part.npy")
            np.save(tmp, block)
            tmp.replace(path)
        blocks.append(np.load(path))
    corpus = np.concatenate(blocks)
    for split, questions in [
        ("development", selected["development"]),
        ("test", splits["test"]),
    ]:
        for qid in questions:
            if (
                db.execute(
                    "SELECT count(*) FROM scores WHERE split=? AND q=?", (split, qid)
                ).fetchone()[0]
                == 3
            ):
                continue
            r = by_id[qid]
            start = time.perf_counter()
            a = sparse.rank(r["question"])
            middle = time.perf_counter()
            b = order(corpus @ encoder.encode([r["question"]])[0])
            dense_end = time.perf_counter()
            c = fusion(a, b)
            end = time.perf_counter()
            gold = {ids[p["text"]] for p in r["passages"] if p["text"].strip()}
            for method, ranking, elapsed in [
                ("bm25", a, middle - start),
                ("dense", b, dense_end - middle),
                ("hybrid", c, end - start),
            ]:
                payload = {
                    **metrics(ranking, gold),
                    "seconds": elapsed,
                    "top10": ranking[:10].tolist(),
                }
                db.execute(
                    "INSERT OR REPLACE INTO scores VALUES(?,?,?,?)",
                    (split, qid, method, json.dumps(payload)),
                )
            db.commit()
    all_rows = [
        {"split": s, "id": q, "method": m, **json.loads(v)}
        for s, q, m, v in db.execute("SELECT * FROM scores ORDER BY split,q,method")
    ]
    save(OUT / "retrieval-rows.json", all_rows)
    db.close()
    report()


def report():
    rows = json.loads((OUT / "retrieval-rows.json").read_text())
    summary = {}
    for split, method in sorted({(r["split"], r["method"]) for r in rows}):
        group = [r for r in rows if (r["split"], r["method"]) == (split, method)]
        summary[f"{split}/{method}"] = {
            k: float(np.mean([r[k] for r in group]))
            for k in group[0]
            if k not in {"split", "method", "id", "top10"}
        }
        summary[f"{split}/{method}"].update(
            n=len(group),
            p95_seconds=float(np.percentile([r["seconds"] for r in group], 95)),
        )
    save(OUT / "retrieval-summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    evaluate()
