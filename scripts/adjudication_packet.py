"""Prepare local development-only source adjudication with ranked inspection leads."""

import csv
import json
from collections import Counter

from proofledger.evidence import load_index
from proofledger.retrieval import Sparse
from proofledger.study import OUT, WORK, digest, records, save


def main():
    audit_path = OUT / "development-structural-v2.json"
    audit = json.loads(audit_path.read_bytes())
    pending = [
        row for row in audit if row["status"] not in {"unique_indexed", "unique_dom"}
    ]
    expected = Counter(
        still_unresolved=28, ambiguous_indexed=1, ambiguous_fuzzy_review_only=1
    )
    if Counter(row["status"] for row in pending) != expected:
        raise ValueError("Assignment roster differs from the audited checkpoint")
    wanted = {row["question"] for row in pending}
    questions = {item["id"]: item for item in records() if item["id"] in wanted}
    indexes = {}
    output = []
    for row in pending:
        question = questions[row["question"]]
        passage = next(
            p for p in question["passages"] if p["passage_id"] == row["assignment"]
        )
        leads = []
        for accession in row["candidate_accessions"]:
            if accession not in indexes:
                source, docs = load_index(WORK / f"{accession}.json")
                indexes[accession] = (
                    source,
                    docs,
                    Sparse([doc.raw_text or doc.text for doc in docs]),
                )
            source, docs, retriever = indexes[accession]
            for i in retriever.rank(passage["text"])[:3]:
                doc = docs[i]
                leads.append(
                    {
                        "id": doc.id,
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
                "question": question["question"],
                "reference_excerpt": passage["text"],
                "status": row["status"],
                "signals": row["prior_diagnostics"],
                "alignment_candidates": row["hits"],
                "inspection_leads": leads,
                "decision": "",
                "selected_block_ids": "",
                "notes": "",
            }
        )
    packet = WORK / "mapping-adjudication-v1.json"
    worksheet = WORK / "mapping-adjudication-v1.csv"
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
    save(
        OUT / "adjudication-audit.json",
        {
            "source_audit_sha256": digest(audit_path.read_bytes()),
            "counts": dict(expected),
            "rows": [
                {
                    "assignment": row["assignment"],
                    "status": row["status"],
                    "signals": row["signals"],
                    "lead_ids": [lead["id"] for lead in row["inspection_leads"]],
                }
                for row in output
            ],
        },
    )


if __name__ == "__main__":
    main()
