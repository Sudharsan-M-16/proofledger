"""Freeze a scored development choice prior to held-out generation."""

import json
import subprocess
from urllib.request import urlopen
from proofledger.qa import MODEL
from proofledger.study import OUT, save, digest


def main():
    path = OUT / "generation-freeze.json"
    if path.exists():
        raise SystemExit("A freeze already exists. Preserve it as a separate study.")
    scored = json.loads((OUT / "scored.json").read_text())
    from proofledger.generation import database, freeze_inputs

    with database() as db:
        configurations = []
        expected = set(
            json.loads((OUT / "finrank-sample.json").read_text())["development"]
        )
        for method in ["bm25", "dense", "hybrid"]:
            for k in [3, 10]:
                group = scored[f"development/{method}/{k}"]
                rows = list(
                    db.execute(
                        "SELECT qid,payload FROM trials WHERE split='development' AND method=? AND k=?",
                        (method, k),
                    )
                )
                if (
                    group["n"] != 20
                    or {q for q, _ in rows} != expected
                    or len(rows) != 20
                ):
                    raise ValueError(
                        "Incomplete or duplicate development configuration"
                    )
                times = [
                    sum(t["seconds"] for t in json.loads(r)["attempts"])
                    for _, r in rows
                ]
                configurations.append(
                    (-group["grounded"], sum(times) / len(times), method, k)
                )
    _, latency, method, k = min(configurations)
    tags = json.load(urlopen("http://127.0.0.1:11434/api/tags", timeout=10))
    model_digest = next(m["digest"] for m in tags["models"] if m["name"] == MODEL)
    save(
        path,
        {
            "retriever": method,
            "k": k,
            "latency": latency,
            "model_digest": model_digest,
            "sample_sha256": digest((OUT / "finrank-sample.json").read_bytes()),
            "scores_sha256": digest((OUT / "scored.json").read_bytes()),
            "inputs": freeze_inputs(),
            "commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
        },
    )


if __name__ == "__main__":
    main()
