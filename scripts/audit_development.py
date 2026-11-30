"""Export aggregate generation progress without distributing benchmark prompts."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import numpy as np
from proofledger.generation import database
from proofledger.study import save


def main():
    groups = defaultdict(list)
    with database() as db:
        for split, q, method, k, payload in db.execute(
            "SELECT split,qid,method,k,payload FROM trials"
        ):
            groups[(split, method, k)].append((q, json.loads(payload)))
    summary = {}
    for (split, m, k), rows in groups.items():
        times = [sum(a["seconds"] for a in r["attempts"]) for _, r in rows]
        summary[f"{split}/{m}/{k}"] = {
            "questions": len(rows),
            "statuses": dict(Counter(r["status"] for _, r in rows)),
            "median_seconds": float(np.median(times)),
            "p95_seconds": float(np.percentile(times, 95)),
            "prompt_tokens": sum(
                a.get("prompt_tokens", 0) for _, r in rows for a in r["attempts"]
            ),
            "output_tokens": sum(
                a.get("output_tokens", 0) for _, r in rows for a in r["attempts"]
            ),
        }
    save(Path("results/generation-progress.json"), summary)


if __name__ == "__main__":
    main()
