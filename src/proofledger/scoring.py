"""Blind label aggregation; unanswered questions stay in every overall denominator."""

import argparse
import csv
import json
import numpy as np
from pathlib import Path

from .generation import database
from .study import OUT, save


def score(review_dir):
    mapping = json.loads((review_dir / "private-key.json").read_text())
    with (review_dir / "review.csv").open(encoding="utf-8-sig", newline="") as f:
        reviews = list(csv.DictReader(f))
    if len(reviews) != len(mapping) or {r["blind_id"] for r in reviews} != set(mapping):
        raise ValueError("Review IDs differ from exported assignment")
    with database() as db:
        runs = {
            key: (split, qid, method, k, json.loads(payload))
            for key, split, qid, method, k, payload in db.execute(
                "SELECT * FROM trials"
            )
        }
    groups = {}
    for row in reviews:
        split, qid, method, k, run = runs[mapping[row["blind_id"]]]
        answered = run["status"] == "needs_review"
        if answered and (
            row["correct"] not in ("0", "1") or row["fully_supported"] not in ("0", "1")
        ):
            raise ValueError(
                "Complete the binary blinded labels for answered questions"
            )
        correct = int(answered and row["correct"] == "1")
        supported = int(answered and row["fully_supported"] == "1")
        group = groups.setdefault((split, method, k), {})
        if qid in group:
            raise ValueError("Multiple revisions present; export one frozen revision")
        group[qid] = (answered, correct, supported, correct * supported)
    metrics = {}
    for (split, method, k), group in groups.items():
        a = np.array(list(group.values()))
        metrics[f"{split}/{method}/{k}"] = dict(
            n=len(a),
            coverage=float(a[:, 0].mean()),
            accuracy=float(a[:, 1].mean()),
            grounded=float(a[:, 3].mean()),
            supported_rate=float(a[:, 2].mean()),
            conditional_accuracy=float(a[:, 1].sum() / a[:, 0].sum())
            if a[:, 0].sum()
            else None,
        )
    return metrics


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("review", type=Path)
    args = p.parse_args()
    save(OUT / "scored.json", score(args.review))
