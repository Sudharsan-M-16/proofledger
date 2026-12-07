"""Run a fixed, development-only reranker comparison using cached embeddings."""

import argparse
import json
import time
from collections import defaultdict

import numpy as np

from proofledger.rerank import REVISION, CrossEncoder, rerank
from proofledger.retrieval import Encoder, Sparse, fusion, order
from proofledger.study import OUT, WORK, digest, metrics, records, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool-size", type=int, default=20)
    args = parser.parse_args()
    manifest = json.loads((OUT / "finrank-sample.json").read_text())
    release = records()
    by_id = {row["id"]: row for row in release}
    texts = list(
        dict.fromkeys(
            p["text"]
            for row in release
            for p in row["passages"] + row["hard_negatives"]
            if p["text"].strip()
        )
    )
    ids = {text: i for i, text in enumerate(texts)}
    cache_key = digest(
        json.dumps([manifest["dataset_sha256"], "minilm256-v1"]).encode()
    )[:16]
    start = time.perf_counter()
    matrix = np.concatenate(
        [
            np.load(WORK / f"minilm-{cache_key}-{i}.npy")
            for i in range(0, len(texts), 128)
        ]
    )
    sparse = Sparse(texts)
    index_seconds = time.perf_counter() - start
    dense, cross = Encoder(), CrossEncoder()
    observations = defaultdict(list)
    hard_negatives = []
    for qid in manifest["development"]:
        row = by_id[qid]
        question = row["question"]
        gold = {ids[p["text"]] for p in row["passages"] if p["text"].strip()}
        start = time.perf_counter()
        a = sparse.rank(question)
        bm25_time = time.perf_counter() - start
        start = time.perf_counter()
        b = order(matrix @ dense.encode([question])[0])
        dense_time = time.perf_counter() - start
        start = time.perf_counter()
        hybrid = fusion(a, b)
        hybrid_time = bm25_time + dense_time + time.perf_counter() - start
        base = {
            "bm25": (a, bm25_time),
            "dense": (b, dense_time),
            "hybrid": (hybrid, hybrid_time),
        }
        for method, (ranking, elapsed) in base.items():
            record(observations[method], qid, ranking, gold, elapsed, 0)
            start = time.perf_counter()
            ranked, _ = rerank(cross, question, texts, ranking, args.pool_size)
            record(
                observations[method + "_cross"],
                qid,
                ranked,
                gold,
                elapsed,
                time.perf_counter() - start,
            )
        negatives = {
            ids[p["text"]] for p in row["hard_negatives"] if p["text"].strip()
        } - gold
        if negatives:
            candidates = [int(i) for i in hybrid if i in gold or i in negatives]
            ranked, _ = rerank(
                cross, question, texts, candidates, min(len(candidates), 100)
            )
            hard_negatives.append(
                {
                    "id": qid,
                    "hybrid_first_gold": candidates[0] in gold,
                    "cross_first_gold": ranked[0] in gold,
                }
            )
    summary = {
        method: {
            key: float(np.mean([r[key] for r in rows]))
            for key in rows[0]
            if key != "id"
        }
        for method, rows in observations.items()
    }
    result = {
        "revision": REVISION,
        "pool_size": args.pool_size,
        "questions": len(manifest["development"]),
        "index_seconds": index_seconds,
        "dense_index_bytes": matrix.nbytes,
        "summary": summary,
        "rows": observations,
        "hard_negatives": hard_negatives,
    }
    save(OUT / f"rerank-development-v1-k{args.pool_size}.json", result)
    print(json.dumps(summary, indent=2))


def record(output, qid, ranking, gold, retrieval_seconds, rerank_seconds):
    ideal = sum(1 / np.log2(i + 2) for i in range(min(10, len(gold))))
    gain = sum(1 / np.log2(i + 2) for i, doc in enumerate(ranking[:10]) if doc in gold)
    output.append(
        {
            "id": qid,
            **metrics(ranking, gold),
            "ndcg@10": gain / ideal,
            "retrieval_seconds": retrieval_seconds,
            "rerank_seconds": rerank_seconds,
        }
    )


if __name__ == "__main__":
    main()
