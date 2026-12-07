"""Render the final held-out table after blinded scoring."""

import json
from pathlib import Path

from proofledger.generation import VARIANTS, heldout_progress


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
    for method in VARIANTS:
        row = scores[f"generation/{method}/{k}"]
        if row["n"] != 60:
            raise ValueError("Expected 60 questions per condition")
        failures = row["statuses"].get("runtime_failure", 0)
        lines.append(
            f"| {method} | 60 | {row['accuracy']:.1%} | {row['grounded']:.1%} | {row['coverage']:.1%} | {failures} |"
        )
    lines.extend(
        [
            "",
            "Abstentions and runtime failures remain in all 60-question denominators.",
            "Paired intervals and optional label metrics are in heldout-scored.json.",
        ]
    )
    (root / "heldout-report.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
