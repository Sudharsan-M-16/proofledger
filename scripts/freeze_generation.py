"""Freeze a scored development choice prior to held-out generation."""

import json
import subprocess
import argparse
from pathlib import Path
from urllib.request import urlopen
from proofledger.qa import MODEL
from proofledger.scoring import preflight, review_receipt, score
from proofledger.study import OUT, save, digest


def freeze(catalog):
    path = OUT / "generation-freeze.json"
    if path.exists():
        raise SystemExit("A freeze already exists. Preserve it as a separate study.")
    scored = json.loads((OUT / "scored.json").read_text())
    receipt = scored.pop("review_receipt", None)
    if not receipt:
        raise ValueError(
            "Score the completed 180-trial development review before freezing"
        )
    directory, worksheet = Path(receipt["directory"]), Path(receipt["worksheet"])
    if (
        not preflight(directory, worksheet)["ready_to_freeze"]
        or receipt != review_receipt(directory, worksheet)
        or scored != score(directory, worksheet, 180, "development")
    ):
        raise ValueError("Development scores or review inputs changed")
    from proofledger.generation import database, freeze_inputs

    tags = json.load(urlopen("http://127.0.0.1:11434/api/tags", timeout=10))
    model_digest = next(m["digest"] for m in tags["models"] if m["name"] == MODEL)
    runtime_version = json.load(
        urlopen("http://127.0.0.1:11434/api/version", timeout=10)
    )["version"]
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
                    or {json.loads(payload)["model_digest"] for _, payload in rows}
                    != {model_digest}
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
    save(
        path,
        {
            "retriever": method,
            "k": k,
            "latency": latency,
            "model_digest": model_digest,
            "runtime_version": runtime_version,
            "sample_sha256": digest((OUT / "finrank-sample.json").read_bytes()),
            "scores_sha256": digest((OUT / "scored.json").read_bytes()),
            "inputs": freeze_inputs(catalog),
            "catalog": catalog.as_posix(),
            "commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--catalog", type=Path, default=Path("data/work/catalog-v3.json")
    )
    freeze(parser.parse_args().catalog)
