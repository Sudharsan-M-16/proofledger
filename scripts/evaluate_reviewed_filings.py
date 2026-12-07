"""Score full-filing BM25 only against a prospectively supplied reviewed roster."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from proofledger.dom_alignment import FilingDOM
from proofledger.evidence import load_index
from proofledger.retrieval import Sparse
from proofledger.study import save


def evaluate(catalog, roster):
    rows = json.loads(roster.read_text(encoding="utf8"))
    if not rows or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Supply a nonempty roster with unique question IDs")
    eligible = [r for r in rows if r.get("decision") == "validated"]
    summary = {
        "selected": len(rows),
        "evaluated": len(eligible),
        "recall@10": None,
        "rows": [],
    }
    if not eligible:
        return summary
    start = perf_counter()
    docs = []
    for entry in json.loads(catalog.read_text(encoding="utf8")):
        source, filing_docs = load_index(Path(entry["index"]))
        if (source.accession, source.sha256) != (entry["accession"], entry["sha256"]):
            raise ValueError("Index and catalog disagree")
        layer = FilingDOM(source)
        docs.extend(filing_docs)
        docs.extend(layer.supplements({doc.id for doc in filing_docs}))
    by_id = {d.id for d in docs}
    index = Sparse([d.text for d in docs])
    summary.update(index_seconds=perf_counter() - start, indexed_blocks=len(docs))
    for row in eligible:
        groups = [set(group) for group in row["gold_groups"]]
        if not groups or any(not group or not group <= by_id for group in groups):
            raise ValueError(
                f"Gold blocks are missing from the pinned index for {row['id']}"
            )
        start = perf_counter()
        ranking = index.rank(row["question"])
        elapsed = perf_counter() - start
        candidates = [docs[i].id for i in ranking[:10]]
        metrics = {
            f"recall@{k}": sum(group <= set(candidates[:k]) for group in groups)
            / len(groups)
            for k in (3, 5, 10)
        }
        summary["rows"].append({"id": row["id"], "seconds": elapsed, **metrics})
    summary["recall@10"] = sum(r["recall@10"] for r in summary["rows"]) / len(eligible)
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("roster", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--catalog", type=Path, default=Path("data/work/catalog-v3.json"))
    a = p.parse_args()
    save(a.output, evaluate(a.catalog, a.roster))
