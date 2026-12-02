"""Replay development alignment against original DOM text and prepare reviewable locators."""

import json
from collections import Counter
from contextlib import closing
from pathlib import Path

from proofledger.dom_alignment import FilingDOM
from proofledger.evidence import Source, parse
from proofledger.generation import database
from proofledger.sourcecheck import check_claims
from proofledger.spans import INSTRUCTION, evidence_spans, response_schema
from proofledger.study import OUT, WORK, digest, records, save
from proofledger.alignment import FilingText
from proofledger.benchcalc import claim_support


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def main():
    previous = read(OUT / "development-source-audit.json")
    ids = set(read(OUT / "finrank-sample.json")["development"])
    development = {r["id"]: r for r in records() if r["id"] in ids}
    passages = {
        p["passage_id"]: p["text"] for r in development.values() for p in r["passages"]
    }
    catalog = {}
    for entry in read(WORK / "catalog-v3.json"):
        source = Source(**read(Path(entry["index"]))["source"])
        if (entry["accession"], entry["sha256"]) != (source.accession, source.sha256):
            raise ValueError("Catalog and index disagree")
        catalog[source.accession] = entry["ticker"], source

    indexes, rows, packet = {}, [], []
    for previous_row in previous["assignments"]:
        qid, pid = previous_row["question"], previous_row["passage"]
        old = previous_row["cases"]["expanded_catalog_alignment"]
        hits = [hit for hit in old["hits"] if hit["similarity"] == 1.0]
        if hits:
            result = "unique_indexed" if len(hits) == 1 else "ambiguous_indexed"
        elif not old["candidate_filings"]:
            result = "source_unavailable"
        else:
            for accession in old["candidate_filings"]:
                if accession not in indexes:
                    indexes[accession] = FilingDOM(catalog[accession][1])
                idx = indexes[accession]
                for location in idx.locate(passages[pid]):
                    hits.append(
                        {
                            "accession": accession,
                            **location,
                            "structure": idx.structure(location),
                        }
                    )
                    packet.append(
                        {
                            "question": development[qid]["question"],
                            "assignment": pid,
                            "benchmark_excerpt": passages[pid],
                            "candidate": hits[-1],
                            "normalized_source_excerpt": idx.text_at(location),
                            "same_source_and_scope": "",
                            "notes": "",
                        }
                    )
            if hits:
                result = "unique_dom" if len(hits) == 1 else "ambiguous_dom"
            else:
                hits = old["hits"]
                result = (
                    "ambiguous_fuzzy_review_only"
                    if len(hits) > 1
                    else "fuzzy_review_only"
                    if hits
                    else "still_unresolved"
                )
        rows.append(
            {
                "question": qid,
                "assignment": pid,
                "issuer": previous_row["issuer"],
                "status": result,
                "prior_status": old["reason"],
                "prior_diagnostics": old.get("diagnostic_signals", []),
                "hits": hits,
            }
        )
    complete = sum(
        all(
            row["status"] in {"unique_dom", "unique_indexed"}
            for row in rows
            if row["question"] == qid
        )
        for qid in ids
    )
    semantics, semantic_counts = semantic_review(previous, development, catalog)
    result = {
        "catalog_size": len(catalog),
        "development_questions": len(ids),
        "assignments": len(rows),
        "counts": dict(Counter(row["status"] for row in rows)),
        "all_gold_automatically_located": complete,
        "manually_validated": 0,
        "semantic_replay": semantic_counts,
        "rows": rows,
    }
    save(OUT / "pre-evaluation-alignment.json", result)
    for name, contents in [
        ("dom-alignment-review.json", packet),
        ("source-semantic-review.json", semantics),
    ]:
        path = WORK / name
        if not path.exists():
            save(path, contents)
    print(
        json.dumps(
            {field: value for field, value in result.items() if field != "rows"},
            indent=2,
        )
    )


def semantic_review(previous, development, catalog):
    located = [
        r["question"]
        for r in previous["trials"]
        if r["cases"]["expanded_catalog_alignment"]["status"]
        == "located_needs_semantic_review"
    ]
    with closing(database()) as db:
        originals = {
            qid: json.loads(payload)
            for qid, payload in db.execute(
                "SELECT qid,payload FROM trials WHERE split='development' AND method='calculator' AND k=3"
            )
        }
    output, counts = [], Counter()
    for qid in located:
        original, question = originals[qid], development[qid]["question"]
        spans = evidence_spans(original["shown"])
        prompt = json.dumps({"question": question, "spans": spans}, ensure_ascii=False)
        key = digest(
            json.dumps(
                [
                    qid,
                    prompt,
                    response_schema(spans),
                    INSTRUCTION,
                    original["model_digest"],
                ]
            ).encode()
        )
        draft = read(WORK / "span-pilot" / f"{key}.json")["answer"]
        relevant = [
            (ticker, source, FilingText(parse(source)))
            for ticker, source in catalog.values()
            if ticker == development[qid]["ticker"]
        ]
        try:
            locations = check_claims(question, draft, relevant)
            counts["located_pending_semantics"] += 1
        except ValueError as exc:
            locations = []
            counts[getattr(exc, "code", "unlocated")] += 1
        source_docs = {
            doc_id: " ".join(terms)
            for _, _, index in relevant
            for doc_id, terms in index.blocks
        }
        quote_locations = []
        for claim in draft["claims"]:
            for excerpt_id, quote in claim_support(claim):
                quote_locations.append(
                    {
                        "claim": claim["text"],
                        "quote": quote,
                        "excerpt_id": excerpt_id,
                        "candidates": [
                            {
                                "accession": source.accession,
                                "form": source.form,
                                "end": source.end,
                                "sha256": source.sha256,
                                "url": source.official_url,
                                **hit,
                                "normalized_block_text": [
                                    source_docs[i] for i in hit["locations"]
                                ],
                            }
                            for _, source, index in relevant
                            for hit in index.locate(quote)
                        ],
                    }
                )
        output.append(
            {
                "question": question,
                "candidate": draft["answer"],
                "locations": locations,
                "claim_evidence": quote_locations,
                "correct": "",
                "fully_supported": "",
                "notes": "",
            }
        )
    return output, dict(counts)


if __name__ == "__main__":
    main()
