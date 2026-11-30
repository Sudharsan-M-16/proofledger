"""Generate the published retrieval figure directly from the aggregate artifact."""

import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    root = Path("results")
    summary = json.loads((root / "retrieval-summary.json").read_text())
    fig, ax = plt.subplots(figsize=(6.5, 3.8), layout="constrained")
    for method, label in [
        ("bm25", "BM25"),
        ("dense", "MiniLM"),
        ("hybrid", "Reciprocal rank fusion"),
    ]:
        row = summary["test/" + method]
        ax.plot(
            [3, 5, 10],
            [100 * row[f"recall@{k}"] for k in (3, 5, 10)],
            marker="o",
            label=label,
        )
    ax.set(
        xlabel="Passages retrieved (K)",
        ylabel="Mean gold evidence recovered (%)",
        title="FinRank pooled passage retrieval · 119 test questions",
        xticks=[3, 5, 10],
        ylim=(0, 40),
    )
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.2)
    fig.savefig(root / "retrieval.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
