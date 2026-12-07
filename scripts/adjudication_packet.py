"""Prepare local development-only source adjudication with ranked inspection leads."""

import csv
import json
from collections import Counter

from proofledger.evidence import load_index
from proofledger.retrieval import Sparse
from proofledger.study import OUT, WORK, records, save


def main():
    audit_path = OUT / "development-structural-v2.json"
    audit = json.loads(audit_path.read_bytes())
    exact = {"unique_indexed", "unique_dom"}
    expected = Counter(
        still_unresolved=28, ambiguous_indexed=1, ambiguous_fuzzy_review_only=1
    )
    if (
        Counter(row["status"] for row in audit if row["status"] not in exact)
        != expected
        or sum(row["status"] in exact for row in audit) != 8
    ):
        raise ValueError("Assignment roster differs from the audited checkpoint")
    wanted = {row["question"] for row in audit}
    questions = {item["id"]: item for item in records() if item["id"] in wanted}
    indexes = {}
    output = []
    for row in audit:
        question = questions[row["question"]]
        passage = next(
            p for p in question["passages"] if p["passage_id"] == row["assignment"]
        )
        leads = []
        filings = []
        accessions = dict.fromkeys(
            row["candidate_accessions"] + [hit["accession"] for hit in row["hits"]]
        )
        for accession in accessions:
            if accession not in indexes:
                source, docs = load_index(WORK / f"{accession}.json")
                indexes[accession] = (
                    source,
                    docs,
                    Sparse([doc.raw_text or doc.text for doc in docs]),
                )
            source, docs, retriever = indexes[accession]
            filings.append(
                {
                    "accession": accession,
                    "issuer": source.company,
                    "form": source.form,
                    "period_end": source.end,
                    "url": source.official_url,
                    "snapshot": source.file,
                }
            )
            for rank, i in enumerate(retriever.rank(passage["text"])[:3], 1):
                doc = docs[i]
                leads.append(
                    {
                        "id": doc.id,
                        "rank_within_filing": rank,
                        "form": source.form,
                        "period_end": source.end,
                        "accession": accession,
                        "url": source.official_url,
                        "snapshot_sha256": source.sha256,
                        "text": doc.raw_text or doc.text,
                    }
                )
        output.append(
            {
                "assignment": row["assignment"],
                "question_id": row["question"],
                "question": question["question"],
                "issuer": row["issuer"],
                "benchmark_year": question["year"],
                "candidate_filings": filings,
                "reference_excerpt": passage["text"],
                "status": row["status"],
                "signals": row["prior_diagnostics"],
                "alignment_candidates": row["hits"],
                "indexed_overlap": row.get("after", {}).get(
                    "indexed_token_overlap", {}
                ),
                "inspection_leads": leads,
                "decision": "",
                "selected_block_ids": "",
                "notes": "",
            }
        )
    packet = WORK / "mapping-adjudication-v2.json"
    worksheet = WORK / "mapping-adjudication-v2.csv"
    if not packet.exists():
        save(packet, output)
    if not worksheet.exists():
        fields = [
            "assignment",
            "status",
            "question",
            "decision",
            "selected_block_ids",
            "notes",
        ]
        with worksheet.open("x", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(output)


if __name__ == "__main__":
    main()
