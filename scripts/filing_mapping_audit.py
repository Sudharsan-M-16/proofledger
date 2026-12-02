"""Score retrieval on the automatically aligned subset of the cached filing corpus."""

import json
from collections import Counter, defaultdict

from proofledger.evidence import load_index
from proofledger.mapping import mapping
from proofledger.retrieval import Sparse
from proofledger.study import OUT, WORK, metrics, records, save


def main():
    catalog = WORK / "catalog.json"
    assignments = mapping(catalog)
    by_record = defaultdict(list)
    for row in assignments:
        by_record[row["record"]].append(row)
    by_id = {row["id"]: row for row in records()}
    documents = []
    from pathlib import Path

    for entry in json.loads(catalog.read_text()):
        _, docs = load_index(Path(entry["index"]))
        documents.extend(docs)
    sparse = Sparse([doc.text for doc in documents])
    splits = json.loads((OUT / "finrank-sample.json").read_text())
    results = {}
    for split in ("development", "retrieval_test"):
        rows = []
        for qid in splits[split]:
            evidence = by_record[qid]
            if not evidence or any(row["status"] != "mapped" for row in evidence):
                continue
            gold = {row["locations"][0] for row in evidence}
            ranked = [documents[i].id for i in sparse.rank(by_id[qid]["question"])]
            rows.append({"id": qid, **metrics(ranked, gold)})
        results[split] = {
            "evaluated": len(rows),
            "selected": len(splits[split]),
            "recall@10": sum(row["recall@10"] for row in rows) / len(rows)
            if rows
            else None,
            "rows": rows,
        }
    save(
        OUT / "filing-mapping-v2.json",
        {
            "retrieval": results,
            "assignments": len(assignments),
            "statuses": dict(Counter(row["status"] for row in assignments)),
            "candidate_reasons": dict(Counter(row["reason"] for row in assignments)),
            "method": "Exact normalized token boundaries, filing year and accession where available",
            "human_audited": False,
        },
    )


if __name__ == "__main__":
    main()
