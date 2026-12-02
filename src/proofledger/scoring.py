"""Blind label aggregation; unanswered questions stay in every overall denominator."""

import argparse
import csv
import json
from collections import Counter
from itertools import combinations
import numpy as np
from pathlib import Path

from .generation import database
from .study import OUT, save


def score(review_dir, worksheet=None, expected_trials=None):
    mapping = json.loads((review_dir / "private-key.json").read_text())
    if expected_trials is not None and (
        len(mapping) != expected_trials or len(set(mapping.values())) != expected_trials
    ):
        raise ValueError(
            f"Expected {expected_trials} distinct trials in the private assignment"
        )
    with (worksheet or review_dir / "review.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        reviews = list(csv.DictReader(f))
    review_by_id = {r["blind_id"]: r for r in reviews}
    if len(reviews) != len(review_by_id) or not review_by_id.keys() <= mapping.keys():
        raise ValueError("Review IDs differ from exported assignment")
    with database() as db:
        runs = {
            key: (split, qid, method, k, json.loads(payload))
            for key, split, qid, method, k, payload in db.execute(
                "SELECT * FROM trials"
            )
        }
    groups = {}
    for blind_id, key in mapping.items():
        row = review_by_id.get(blind_id, {})
        split, qid, method, k, run = runs[key]
        answered = run["status"] == "needs_review"
        if answered and (
            row.get("correct") not in ("0", "1")
            or row.get("fully_supported") not in ("0", "1")
        ):
            raise ValueError(
                "Complete the binary blinded labels for answered questions"
            )
        correct = int(answered and row["correct"] == "1")
        supported = int(answered and row["fully_supported"] == "1")
        citations = (
            sum(len(c["citations"]) for c in run.get("output", {}).get("claims", []))
            if answered
            else 0
        )
        citation_label = row.get("supported_citations", "")
        supported_citations = int(citation_label) if citation_label else None
        if supported_citations is not None and (
            not answered or not 0 <= supported_citations <= citations
        ):
            raise ValueError(
                "Supported citations must be within the number of cited claims"
            )
        abstention_label = row.get("justified_abstention", "")
        if abstention_label and (
            run["status"] != "abstained" or abstention_label not in ("0", "1")
        ):
            raise ValueError(
                "Abstention labels apply only to abstained rows and must be binary"
            )
        group = groups.setdefault((split, method, k), {})
        if qid in group:
            raise ValueError("Multiple revisions present; export one frozen revision")
        group[qid] = (
            answered,
            correct,
            supported,
            correct * supported,
            run["status"],
            citations,
            supported_citations,
            abstention_label,
        )
    metrics = {}
    for (split, method, k), group in groups.items():
        entries = list(group.values())
        a = np.array([row[:4] for row in entries])
        total_citations = sum(row[5] for row in entries)
        all_citations_reviewed = all(row[6] is not None for row in entries if row[5])
        abstained = [row[7] for row in entries if row[4] == "abstained"]
        metrics[f"{split}/{method}/{k}"] = dict(
            n=len(a),
            coverage=float(a[:, 0].mean()),
            accuracy=float(a[:, 1].mean()),
            grounded=float(a[:, 3].mean()),
            supported_rate=float(a[:, 2].mean()),
            conditional_accuracy=float(a[:, 1].sum() / a[:, 0].sum())
            if a[:, 0].sum()
            else None,
            statuses=dict(Counter(row[4] for row in entries)),
            citations=total_citations,
            citation_precision=sum(row[6] or 0 for row in entries) / total_citations
            if total_citations and all_citations_reviewed
            else None,
            abstentions_reviewed=sum(bool(label) for label in abstained),
            justified_abstentions=abstained.count("1"),
            unnecessary_abstentions=abstained.count("0"),
        )
    metrics["paired_grounded"] = paired_grounded(groups)
    return metrics


def paired_grounded(groups):
    results = {}
    for left, right in combinations(sorted(groups), 2):
        if left[0] != right[0] or groups[left].keys() != groups[right].keys():
            continue
        delta = np.array(
            [
                groups[right][qid][3] - groups[left][qid][3]
                for qid in sorted(groups[left])
            ]
        )
        rng = np.random.default_rng(42)
        estimates = rng.choice(delta, (10_000, len(delta))).mean(axis=1)
        results[f"{left[0]}/{right[1]}/{right[2]} minus {left[1]}/{left[2]}"] = {
            "n": len(delta),
            "difference": float(delta.mean()),
            "paired_percentile_95": np.quantile(estimates, [0.025, 0.975]).tolist(),
        }
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("review", type=Path)
    p.add_argument("--worksheet", type=Path)
    p.add_argument("--expected-trials", type=int)
    p.add_argument("--output", type=Path, default=OUT / "scored.json")
    args = p.parse_args()
    save(args.output, score(args.review, args.worksheet, args.expected_trials))
