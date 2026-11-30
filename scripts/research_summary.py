"""Regenerate the aggregate tables, paired uncertainty and local timing observations."""

import json
import numpy as np

from proofledger.study import OUT, save


def main():
    rows = json.loads((OUT / "retrieval-rows.json").read_text())
    test = {
        m: {r["id"]: r for r in rows if r["split"] == "test" and r["method"] == m}
        for m in ("bm25", "dense", "hybrid")
    }
    pairs = {}
    for method in ("dense", "hybrid"):
        assert test[method].keys() == test["bm25"].keys()
        differences = np.array(
            [
                test[method][i]["recall@10"] - test["bm25"][i]["recall@10"]
                for i in sorted(test[method])
            ]
        )
        rng = np.random.default_rng(42)
        boot = rng.choice(differences, (10000, len(differences))).mean(axis=1)
        pairs[method] = {
            "difference": float(differences.mean()),
            "paired_percentile_95": np.quantile(boot, [0.025, 0.975]).tolist(),
        }
    save(OUT / "paired-recall.json", pairs)
    lines = [
        "# Retrieval results",
        "",
        "FinRank pooled passages, official random test partition.",
        "",
        "| Method | N | Recall@3 | Recall@5 | Recall@10 | MRR | Median ms | p95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method, records in test.items():
        vals = list(records.values())
        avg = [
            np.mean([r[k] for r in vals])
            for k in ("recall@3", "recall@5", "recall@10", "mrr")
        ]
        times = np.array([r["seconds"] for r in vals]) * 1000
        lines.append(
            f"| {method} | {len(vals)} | "
            + " | ".join(f"{x:.3f}" for x in avg)
            + f" | {np.median(times):.1f} | {np.percentile(times, 95):.1f} |"
        )
    (OUT / "retrieval.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
