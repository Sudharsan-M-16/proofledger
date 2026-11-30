"""Apply both verifiers to identical saved calculator proposals on development data."""

import json
from collections import Counter
from pathlib import Path
from time import perf_counter

from proofledger.benchcalc import apply_tools
from proofledger.generation import database
from proofledger.sourcecheck import check_claims, inventory
from proofledger.study import WORK, records, save


def main():
    corpus = inventory(WORK / "catalog.json")
    questions = {r["id"]: r["question"] for r in records()}
    results = []
    with database() as db:
        runs = db.execute(
            "SELECT qid,payload FROM trials WHERE split='development' AND method='calculator' ORDER BY qid"
        )
        for qid, payload in runs:
            run = json.loads(payload)
            item = {"id": qid, "initial": run["status"]}
            for mode in ("excerpt", "source"):
                outcome = run["status"]
                finding = None
                start = perf_counter()
                if outcome == "needs_review":
                    try:
                        original = json.loads(run["attempts"][-1]["raw"])
                        output = apply_tools(original, run["shown"], True)
                        if mode == "source":
                            check_claims(questions[qid], output, corpus)
                    except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
                        outcome = "abstained"
                        finding = str(exc)
                item[mode] = {
                    "outcome": outcome,
                    "finding": finding,
                    "seconds": perf_counter() - start,
                }
            results.append(item)
    save(
        Path("results/verifier-replay.json"),
        {
            "n": len(results),
            "rows": results,
            "transitions": {
                m: dict(
                    Counter(r["initial"] + " to " + r[m]["outcome"] for r in results)
                )
                for m in ("excerpt", "source")
            },
        },
    )


if __name__ == "__main__":
    main()
