"""Exploratory question-derived issuer/filing-year filter on pooled BM25."""

import re
from collections import defaultdict
from pathlib import Path

from proofledger.retrieval import Sparse
from proofledger.study import OUT, records, metrics, save
import json


def main():
    rows = records()
    by_id = {r["id"]: r for r in rows}
    metadata = defaultdict(set)
    for r in rows:
        for p in r["passages"] + r["hard_negatives"]:
            if p["text"].strip():
                metadata[p["text"]].add(
                    (p.get("ticker", r["ticker"]), str(p.get("year", r["year"])))
                )
    texts = list(metadata)
    ids = {t: i for i, t in enumerate(texts)}
    tickers = sorted({r["ticker"] for r in rows}, key=len, reverse=True)
    pattern = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in tickers) + r")\b")
    sparse = Sparse(texts)
    result = []
    sample = json.loads((OUT / "finrank-sample.json").read_text())
    for qid in sample["retrieval_test"]:
        r = by_id[qid]
        companies = set(pattern.findall(r["question"]))
        years = set(re.findall(r"\bfiled in (20\d\d)\b", r["question"], re.I))
        ranked = sparse.rank(r["question"])
        allowed = [
            i
            for i in ranked
            if any(
                (not companies or t in companies) and (not years or y in years)
                for t, y in metadata[texts[i]]
            )
        ]
        gold = {ids[p["text"]] for p in r["passages"] if p["text"].strip()}
        result.append(
            {
                "id": qid,
                "issuers": sorted(companies),
                "filing_years": sorted(years),
                "candidate_count": len(allowed),
                **metrics(allowed, gold),
            }
        )
    save(
        Path("results/metadata-filter.json"),
        {
            "questions": len(result),
            "filtered": sum(bool(x["issuers"] or x["filing_years"]) for x in result),
            "macro_recall@10": sum(x["recall@10"] for x in result) / len(result),
            "rows": result,
        },
    )


if __name__ == "__main__":
    main()
