"""Render the final held-out table after blinded scoring."""

import json
import re
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from proofledger.generation import VARIANTS, heldout_progress


def percent(value):
    return "Unavailable" if value is None else f"{value:.1%}"


def plot(path, rows):
    figure = Figure(figsize=(9, 4), layout="constrained")
    FigureCanvasAgg(figure)
    ax = figure.subplots()
    for offset, key, label in [
        (-0.18, "accuracy", "Correct"),
        (0.18, "grounded", "Correct and supported"),
    ]:
        ax.bar(
            [i + offset for i in range(len(rows))],
            [row[key] for row in rows],
            width=0.36,
            label=label,
        )
    ax.set(
        xticks=range(len(rows)),
        xticklabels=VARIANTS,
        ylim=(0, 1),
        ylabel="Share of 60 questions",
    )
    ax.legend()
    figure.savefig(path)


def main():
    progress = heldout_progress()
    if not progress["complete"]:
        raise SystemExit("All 480 frozen slots are required")
    root = Path("results")
    scores = json.loads((root / "heldout-scored.json").read_text())
    if scores.get("freeze_sha256") != progress["freeze_sha256"]:
        raise ValueError("Scores do not belong to this completed freeze")
    k = json.loads((root / "generation-freeze.json").read_text())["k"]
    lines = [
        "# Blinded held-out results",
        "",
        "| Condition | N | Correct | Grounded | Answer coverage | Runtime failures |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    rows = []
    for method in VARIANTS:
        row = scores[f"generation/{method}/{k}"]
        if row["n"] != 60:
            raise ValueError("Expected 60 questions per condition")
        failures = row["statuses"].get("runtime_failure", 0)
        rows.append(row)
        lines.append(
            f"| {method} | 60 | {row['accuracy']:.1%} | {row['grounded']:.1%} | {row['coverage']:.1%} | {failures} |"
        )
    lines.extend(
        [
            "",
            "Abstentions and runtime failures remain in all 60-question denominators.",
            "Correct is also correct-answer coverage over all selected questions. Answer coverage is the share with reviewable answers.",
            "",
            "![Held-out correctness and grounded accuracy](heldout-report.png)",
            "",
            "## Outcome diagnostics",
            "",
            "| Condition | Correct among answered | Grounded among answered | Unsupported over all | Abstention rate | Failure rate | Citation precision | Numerical accuracy | Valid drafts rejected |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    keys = (
        "conditional_accuracy",
        "accepted_grounded_accuracy",
        "unsupported_answer_rate",
        "abstention_rate",
        "runtime_failure_rate",
        "citation_precision",
        "numerical_accuracy",
        "false_rejection_rate",
    )
    for method, row in zip(VARIANTS, rows):
        values = [percent(row.get(key)) for key in keys]
        if row.get("numerical_reviewed"):
            values[-2] += f" (N={row['numerical_reviewed']})"
        if row.get("false_rejection_denominator"):
            values[-1] += f" (N={row['false_rejection_denominator']})"
        lines.append("| " + " | ".join([method, *values]) + " |")
    lines.extend(
        [
            "",
            "Valid-draft rejection uses matched calculator proposals labeled correct and fully supported. Numerical accuracy uses only drafts with explicit numerical labels and reports that denominator.",
            "",
            "## Performance and optional abstention labels",
            "",
            "| Condition | Mean seconds (N) | Mean prompt tokens (N) | Mean output tokens (N) | Reviewed abstentions | Justified | Unnecessary |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for method, row in zip(VARIANTS, rows):
        values = []
        for key in ("seconds", "prompt_tokens", "output_tokens"):
            measurement = row.get("performance", {}).get(key, {})
            mean = measurement.get("mean")
            values.append(
                "Unavailable" if mean is None else f"{mean:.2f} ({measurement['n']})"
            )
        reviewed = row.get("abstentions_reviewed", 0)
        counts = [
            str(row[key]) if reviewed else "Unavailable"
            for key in ("justified_abstentions", "unnecessary_abstentions")
        ]
        lines.append(
            "| " + " | ".join([method, *values, str(reviewed), *counts]) + " |"
        )
    lines.extend(
        [
            "",
            "Performance includes recorded attempts only. Verifier conditions reuse the calculator's recorded inference cost and add measured replay latency.",
            "",
            "## Paired grounded-accuracy differences",
            "",
            "Question-level percentile bootstrap, 10,000 resamples. Intervals are descriptive and do not adjust for multiple comparisons or issuer clustering.",
            "",
            "| Difference | Paired questions | Estimate | 95% interval |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for name, pair in scores.get("paired_grounded", {}).items():
        low, high = pair["paired_percentile_95"]
        lines.append(
            f"| {name} | {pair['n']} | {pair['difference']:+.1%} | [{low:+.1%}, {high:+.1%}] |"
        )
    lines.extend(["", "## Independent first-pass agreement", ""])
    if scores.get("reviewer_agreement"):
        for label, agreement in scores["reviewer_agreement"].items():
            lines.append(
                f"- {label.replace('_', ' ').capitalize()} agreement was {percent(agreement['agreement'])} "
                f"across {agreement['n']} overlapping drafts, with {len(agreement['disagreements'])} disagreements."
            )
    else:
        lines.append("Independent reviewer agreement is unavailable.")
    mapping = Path("data/work/full-filing-development.json")
    if mapping.exists():
        coverage = json.loads(mapping.read_bytes())
        lines.extend(
            [
                "",
                "## Separate full-filing development diagnostic",
                "",
                f"{coverage['evaluated']}/{coverage['selected']} development evidence assignments validated. Assignment Recall@10 is {percent(coverage['recall@10'])}. This diagnostic is separate from held-out generation and prospective question-level retrieval evaluation.",
            ]
        )
    narrative = Path("EXPERIMENTS.md").read_text(encoding="utf8")
    narrative = re.sub(r"\]\((?!https?://)([^)]+)\)", r"](../\1)", narrative)
    lines.extend(
        [
            "",
            "## Pre-evaluation research report",
            "",
            "The following checkpoint describes the experiments and limitations recorded before blinded held-out scoring.",
            "",
            narrative,
        ]
    )
    plot(root / "heldout-report.png", rows)
    (root / "heldout-report.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
