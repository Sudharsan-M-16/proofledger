"""Blind label aggregation; unanswered questions stay in every overall denominator."""

import argparse
import csv
import json
from collections import Counter
from contextlib import closing
from itertools import combinations
import numpy as np
from pathlib import Path

from .generation import database, heldout_progress, validate_heldout_review
from .study import OUT, digest, records, save


def read_review(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def reviewer_agreement(primary, independent, original_review):
    """Compare independent first-pass judgments before any adjudication."""
    from .review_workbench import sample_drafts

    def unique_rows(path):
        rows = read_review(path)
        indexed = {row["blind_id"]: row for row in rows}
        if len(rows) != len(indexed) or not rows:
            raise ValueError("Expected nonempty review with unique blind IDs")
        return indexed

    original = {
        row["blind_id"]: row for row in sample_drafts(read_review(original_review))
    }
    first = unique_rows(primary)
    second = unique_rows(independent)
    if original.keys() != second.keys() or not original.keys() <= first.keys():
        raise ValueError("Independent review must cover the complete selected subset")
    result = {}
    for label in ("correct", "fully_supported"):
        disagreements = []
        for blind_id, item in original.items():
            for row in (first[blind_id], second[blind_id]):
                if any(
                    row[k] != item[k]
                    for k in ("question", "reference", "candidate", "excerpts")
                ):
                    raise ValueError(
                        "Independent review content differs from the selected subset"
                    )
                if row[label] not in ("0", "1"):
                    raise ValueError("Resolve missing independent binary labels")
            if first[blind_id][label] != second[blind_id][label]:
                disagreements.append(blind_id)
        result[label] = {
            "n": len(original),
            "agreement": (len(original) - len(disagreements)) / len(original),
            "disagreements": disagreements,
        }
    return result


def preflight(review_dir, worksheet):
    mapping = json.loads((review_dir / "private-key.json").read_text())
    original = read_review(review_dir / "review.csv")
    labeled = read_review(worksheet) if worksheet.exists() else original
    assessed = {row["blind_id"]: row for row in labeled}
    with closing(database()) as db:
        trials = {
            key: (qid, json.loads(payload))
            for key, qid, payload in db.execute(
                "SELECT key,qid,payload FROM trials WHERE split='development'"
            )
        }
    if (
        len(mapping) != 180
        or len(set(mapping.values())) != 180
        or set(mapping.values()) != set(trials)
    ):
        raise ValueError(
            "Review key must cover exactly the 180 saved development trials"
        )
    reference = {row["id"]: row for row in records()}
    answers = {
        blind_id
        for blind_id, key in mapping.items()
        if trials[key][1]["status"] == "needs_review"
    }
    if (
        len(original) != len(answers)
        or {row["blind_id"] for row in original} != answers
    ):
        raise ValueError(
            "Original worksheet must cover all reviewable development drafts"
        )
    if len(labeled) != len(assessed) or assessed.keys() != answers:
        raise ValueError("Completed review must preserve all blinded row IDs")
    pending = set()
    for row in original:
        blind_id = row["blind_id"]
        qid, trial = trials[mapping[blind_id]]
        item = reference[qid]
        if (
            row["question"] != item["question"]
            or row["reference"] != item["answer"]
            or json.loads(row["candidate"]) != trial["output"]
            or json.loads(row["excerpts"]) != trial["shown"]
        ):
            raise ValueError("Original blinded row differs from its saved trial")
        submitted = assessed[blind_id]
        if any(
            row[field] != submitted[field]
            for field in ("question", "reference", "candidate", "excerpts")
        ):
            raise ValueError(
                "Submitted answers or evidence differ from the original review"
            )
        if any(
            submitted.get(field) not in {"0", "1"}
            for field in ("correct", "fully_supported")
        ):
            pending.add(blind_id)
    return {
        "trials": len(mapping),
        "reviewable": len(answers),
        "pending": len(pending),
        "worksheet_exists": worksheet.exists(),
        "ready_to_freeze": worksheet.exists() and not pending,
    }


def score(review_dir, worksheet=None, expected_trials=None, expected_split=None):
    mapping = json.loads((review_dir / "private-key.json").read_text())
    if expected_trials is not None and (
        len(mapping) != expected_trials or len(set(mapping.values())) != expected_trials
    ):
        raise ValueError(
            f"Expected {expected_trials} distinct trials in the private assignment"
        )
    original = review_dir / "review.csv"
    reviews = read_review(worksheet or original)
    review_by_id = {r["blind_id"]: r for r in reviews}
    if len(reviews) != len(review_by_id) or not review_by_id.keys() <= mapping.keys():
        raise ValueError("Review IDs differ from exported assignment")
    if worksheet is not None and worksheet.resolve() != original.resolve():
        fields = (
            "question",
            "reference",
            "candidate",
            "excerpts",
            "abstention_eligible",
        )
        originals = {r["blind_id"]: r for r in read_review(original)}
        if review_by_id.keys() != originals.keys() or any(
            row.get(field) != originals[blind_id].get(field)
            for blind_id, row in review_by_id.items()
            for field in fields
        ):
            raise ValueError(
                "Completed labels must preserve the original blinded rows and evidence"
            )
    with closing(database()) as db:
        runs = {
            key: (split, qid, method, k, json.loads(payload))
            for key, split, qid, method, k, payload in db.execute(
                "SELECT * FROM trials"
            )
        }
    groups = {}
    telemetry = {}
    numerical = {}
    assessed_splits = {runs[key][0] for key in mapping.values()}
    if expected_split and assessed_splits != {expected_split}:
        raise ValueError("Review assignment has the wrong split")
    if "generation" in assessed_splits:
        if assessed_splits != {"generation"}:
            raise ValueError("Score only a complete isolated held-out batch")
        validate_heldout_review(review_dir)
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
        numeric_label = row.get("numerical_correct", "")
        if numeric_label:
            if not answered or numeric_label not in ("0", "1"):
                raise ValueError(
                    "Numerical correctness labels apply only to answered drafts and must be binary"
                )
            numerical.setdefault((split, method, k), []).append(int(numeric_label))
        attempts = run.get("attempts", [])
        performance = telemetry.setdefault((split, method, k), [])
        if attempts:
            performance.append(
                {
                    "seconds": sum(attempt["seconds"] for attempt in attempts)
                    + run.get("verification_seconds", 0)
                    if all(attempt.get("seconds") is not None for attempt in attempts)
                    else None,
                    **{
                        key: sum(attempt[key] for attempt in attempts)
                        if all(attempt.get(key) is not None for attempt in attempts)
                        else None
                        for key in ("prompt_tokens", "output_tokens")
                    },
                }
            )
    metrics = {}
    for (split, method, k), group in groups.items():
        entries = list(group.values())
        a = np.array([row[:4] for row in entries])
        total_citations = sum(row[5] for row in entries)
        all_citations_reviewed = all(row[6] is not None for row in entries if row[5])
        abstained = [row[7] for row in entries if row[4] == "abstained"]
        performance = telemetry[(split, method, k)]
        statuses = Counter(row[4] for row in entries)
        numeric_labels = numerical.get((split, method, k), [])
        baseline = groups.get((split, "calculator", k), {})
        valid_drafts = (
            [qid for qid, value in baseline.items() if value[3]]
            if method in {"excerpt", "independent"} and group.keys() == baseline.keys()
            else []
        )
        rejected = sum(group[qid][4] == "abstained" for qid in valid_drafts)
        performance_summary = {}
        for key in ("seconds", "prompt_tokens", "output_tokens"):
            values = [item[key] for item in performance if item[key] is not None]
            performance_summary[key] = {
                "n": len(values),
                "mean": float(np.mean(values)) if values else None,
            }
        metrics[f"{split}/{method}/{k}"] = dict(
            n=len(a),
            coverage=float(a[:, 0].mean()),
            accuracy=float(a[:, 1].mean()),
            grounded=float(a[:, 3].mean()),
            accepted_grounded_accuracy=float(a[:, 3].sum() / a[:, 0].sum())
            if a[:, 0].sum()
            else None,
            supported_rate=float(a[:, 2].mean()),
            conditional_accuracy=float(a[:, 1].sum() / a[:, 0].sum())
            if a[:, 0].sum()
            else None,
            unsupported_answer_rate=float((a[:, 0] - a[:, 2]).mean()),
            abstention_rate=statuses["abstained"] / len(a),
            runtime_failure_rate=statuses["runtime_failure"] / len(a),
            numerical_accuracy=sum(numeric_labels) / len(numeric_labels)
            if numeric_labels
            else None,
            numerical_reviewed=len(numeric_labels),
            false_rejection_rate=rejected / len(valid_drafts) if valid_drafts else None,
            false_rejection_denominator=len(valid_drafts),
            performance=performance_summary,
            statuses=dict(statuses),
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


def review_receipt(directory, worksheet):
    paths = [directory / "review.csv", directory / "private-key.json", worksheet]
    return {
        "directory": directory.resolve().as_posix(),
        "worksheet": worksheet.resolve().as_posix(),
        "sha256": {
            path.resolve().as_posix(): digest(path.read_bytes()) for path in paths
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("review", type=Path)
    p.add_argument("--worksheet", type=Path)
    p.add_argument("--expected-trials", type=int)
    p.add_argument("--split", choices=["development", "generation"])
    p.add_argument("--preflight", action="store_true")
    p.add_argument("--second-review", type=Path)
    p.add_argument("--first-review", type=Path)
    p.add_argument("--output", type=Path, default=OUT / "scored.json")
    args = p.parse_args()
    if args.second_review or args.first_review:
        if not (
            args.split == "generation" and args.first_review and args.second_review
        ):
            p.error("Provide both first-pass review files with --split generation")
        if args.first_review.samefile(args.second_review):
            p.error("First and second reviews must be separate files")
    if args.preflight:
        print(
            json.dumps(
                preflight(
                    args.review, args.worksheet or args.review / "review.completed.csv"
                ),
                indent=2,
            )
        )
        raise SystemExit(0)
    if args.split == "development":
        readiness = preflight(args.review, args.worksheet or args.review / "review.csv")
        if not readiness["ready_to_freeze"]:
            raise ValueError(
                "Export the completed worksheet after resolving all required labels"
            )
    result = score(args.review, args.worksheet, args.expected_trials, args.split)
    if args.split == "development":
        result["review_receipt"] = review_receipt(
            args.review, args.worksheet or args.review / "review.csv"
        )
    elif args.split == "generation":
        result["freeze_sha256"] = heldout_progress()["freeze_sha256"]
        if args.second_review:
            result["reviewer_agreement"] = reviewer_agreement(
                args.first_review,
                args.second_review,
                args.review / "review.csv",
            )
    save(args.output, result)
