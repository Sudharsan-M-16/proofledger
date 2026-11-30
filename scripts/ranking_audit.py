"""Score curated in-record candidate ranking and compare official BM25 tie behavior."""

import json
import re
import numpy as np
from rank_bm25 import BM25Okapi
from proofledger.retrieval import Encoder, fusion, order
from proofledger.study import OUT, WORK, records, digest, metrics, save


def main():
    rs = records()
    manifest = json.loads((OUT / "finrank-sample.json").read_text())
    ids = set(manifest["retrieval_test"])
    corpus = list(
        dict.fromkeys(
            p["text"]
            for r in rs
            for p in r["passages"] + r["hard_negatives"]
            if p["text"].strip()
        )
    )
    index = {t: i for i, t in enumerate(corpus)}
    tokenizer = lambda s: re.findall(r"\w+", s.lower())  # noqa: E731
    bm = BM25Okapi([tokenizer(t) for t in corpus])
    cache_key = digest(
        json.dumps([manifest["dataset_sha256"], "minilm256-v1"]).encode()
    )[:16]
    matrix = np.concatenate(
        [
            np.load(WORK / f"minilm-{cache_key}-{i}.npy")
            for i in range(0, len(corpus), 128)
        ]
    )
    encoder = Encoder()
    rows = []
    for r in rs:
        if r["id"] not in ids:
            continue
        gold = {index[p["text"]] for p in r["passages"] if p["text"].strip()}
        negatives = {
            index[p["text"]] for p in r["hard_negatives"] if p["text"].strip()
        } - gold
        candidates = sorted(gold | negatives)
        # Stable corpus ID tie order, independent of relevance labels.
        sparse = bm.get_scores(tokenizer(r["question"]))
        dense = matrix @ encoder.encode([r["question"]])[0]
        a, b = order(sparse[candidates]), order(dense[candidates])
        for name, ranks in [("bm25", a), ("dense", b), ("hybrid", fusion(a, b))]:
            ranked = [candidates[i] for i in ranks]
            gains = [
                1 / np.log2(i + 2) for i, doc in enumerate(ranked[:5]) if doc in gold
            ]
            ideal = sum(1 / np.log2(i + 2) for i in range(min(len(gold), 5)))
            rows.append(
                {
                    "id": r["id"],
                    "method": name,
                    "sector": r["industry"],
                    "form": r["doc_type"],
                    "ndcg@5": sum(gains) / ideal,
                    "mrr": metrics(ranked, gold)["mrr"],
                    "published_harness_pool_recall@10": metrics(
                        np.argsort(-sparse), gold
                    )["recall@10"],
                }
            )
    save(OUT / "in-record-ranking.json", rows)
    print(
        {
            m: np.mean([r["ndcg@5"] for r in rows if r["method"] == m])
            for m in ["bm25", "dense", "hybrid"]
        }
    )


if __name__ == "__main__":
    main()
