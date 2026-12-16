"""Freeze a scored development choice prior to held-out generation."""

import json
import subprocess
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from proofledger.qa import MODEL
from proofledger.scoring import preflight, review_receipt, score
from proofledger.study import OUT, VENDOR, WORK, save, digest


def original_inputs(catalog):
    baseline = json.loads((OUT / "release-baseline.json").read_bytes())
    paths = {
        "results/finrank-sample.json": OUT / "finrank-sample.json",
        "results/retrieval-rows.json": OUT / "retrieval-rows.json",
        "data/work/catalog-v3.json": catalog,
    }
    for name, path in paths.items():
        raw = path.read_bytes()
        if baseline["inputs"][name] not in {
            digest(raw),
            digest(raw.replace(b"\r\n", b"\n")),
        }:
            raise ValueError(
                f"Original study input differs from its checkpoint: {name}"
            )
    sample = json.loads(paths["results/finrank-sample.json"].read_bytes())
    for name, key in (
        ("FinRank.jsonl", "dataset_sha256"),
        ("baselines/splits.json", "split_sha256"),
    ):
        if digest((VENDOR / name).read_bytes()) != sample[key]:
            raise ValueError(f"Original benchmark input changed: {name}")
    uri = (WORK / "generation.sqlite3").resolve().as_uri()
    with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as db:
        trials = db.execute(
            "SELECT * FROM trials WHERE split='development' ORDER BY key"
        ).fetchall()
    if digest(json.dumps(trials).encode()) != baseline["trials_sha256"]:
        raise ValueError(
            "The 180 original development trials differ from the audited checkpoint"
        )
    return baseline


def model_environment(baseline):
    try:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=10) as reply:
            tags = json.load(reply)
        with urlopen("http://127.0.0.1:11434/api/version", timeout=10) as reply:
            runtime_version = json.load(reply)["version"]
    except (URLError, TimeoutError) as exc:
        raise SystemExit(f"Ollama is unavailable on 127.0.0.1:11434 ({exc})") from None
    model_digest = next(
        (m["digest"] for m in tags["models"] if m["name"] == MODEL), None
    )
    if model_digest not in baseline["models"]:
        raise ValueError(f"The original {MODEL} digest must be available in Ollama")
    return model_digest, runtime_version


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

    baseline = original_inputs(catalog)
    for filename in ("review.csv", "private-key.json"):
        expected = baseline["inputs"][f"data/work/review-answers-only/{filename}"]
        if digest((directory / filename).read_bytes()) != expected:
            raise ValueError(f"Original blinded artifact changed: {filename}")
    inputs = freeze_inputs(catalog)
    model_digest, runtime_version = model_environment(baseline)
    with closing(database()) as db:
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
            "inputs": inputs,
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
    parser.add_argument(
        "--check-environment",
        action="store_true",
        help="Check the original inputs and Ollama without freezing",
    )
    args = parser.parse_args()
    if args.check_environment:
        from proofledger.generation import freeze_inputs

        baseline = original_inputs(args.catalog)
        freeze_inputs(args.catalog, include_scores=False)
        model_digest, runtime_version = model_environment(baseline)
        print(
            json.dumps(
                {"model_digest": model_digest, "runtime_version": runtime_version}
            )
        )
    else:
        freeze(args.catalog)
