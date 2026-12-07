"""Measure source ownership with a supplementary development-only retrieval index."""

import json
from pathlib import Path
from time import perf_counter

from proofledger.dom_alignment import FilingDOM
from proofledger.evidence import load_index
from proofledger.study import save


def main():
    audit = json.loads(
        Path("results/pre-evaluation-alignment.json").read_text(encoding="utf8")
    )
    old = json.loads(
        Path("results/development-source-audit.json").read_text(encoding="utf8")
    )
    diagnostics = {
        row["passage"]: row["cases"]["expanded_catalog_alignment"]
        for row in old["assignments"]
    }
    output = []
    for row in audit["rows"]:
        prior = diagnostics[row["assignment"]]
        item = {**row, "candidate_accessions": prior["candidate_filings"]}
        if row["status"] == "unique_dom":
            start = perf_counter()
            hit = row["hits"][0]
            accession = hit["accession"]
            source, docs = load_index(Path("data/work") / f"{accession}.json")
            index = FilingDOM(source)
            ids = {doc.id for doc in docs}
            additional = {doc.id for doc in index.supplements(ids)}
            item.update(
                before=index.retrievable_overlap(hit, ids),
                after=index.retrievable_overlap(hit, ids | additional),
                additional_fragments=len(additional),
                seconds=perf_counter() - start,
            )
        elif row["status"] == "still_unresolved":
            item["review_question"] = (
                "Check candidate accessions and visible tables or prose for the same period, "
                "metric and numeric sequence. Identify transcription differences or record unknown."
            )
        output.append(item)
    save(Path("results/development-structural-v2.json"), output)


if __name__ == "__main__":
    main()
