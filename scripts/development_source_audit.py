"""Matched development-only audit of availability, alignment and cached proposals."""

import json
import re
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

from lxml import html

from proofledger.alignment import FilingText, tokens
from proofledger.benchcalc import claim_support
from proofledger.evidence import Source, parse
from proofledger.generation import database
from proofledger.mapping import align
from proofledger.sourcecheck import normalize, question_issuers, question_scope
from proofledger.spans import INSTRUCTION, evidence_spans, response_schema
from proofledger.study import OUT, WORK, digest, records, save


def load_catalog(path, shared):
    sources = []
    for item in json.loads(path.read_text(encoding="utf8")):
        metadata = json.loads(Path(item["index"]).read_text(encoding="utf8"))["source"]
        source = Source(**metadata)
        if item["sha256"] != source.sha256 or item["accession"] != source.accession:
            raise ValueError("Catalog source differs from indexed metadata")
        key = (source.accession, source.sha256)
        if key not in shared:
            docs = parse(source)
            shared[key] = (docs, FilingText(docs))
        sources.append((item["ticker"], source, *shared[key]))
    return sources


def eligible(row, passage, catalog):
    issuer = [e for e in catalog if e[0] == row["ticker"]]
    if not issuer:
        return [], "missing_issuer"
    forms = [e for e in issuer if e[1].form == row["doc_type"]]
    if not forms:
        return [], "wrong_form_in_catalog"
    accession = passage.get("accession")
    if accession:
        chosen = [e for e in forms if e[1].accession == accession]
    else:
        chosen = [
            e
            for e in forms
            if not row.get("year") or e[1].filed_on[:4] == str(row["year"])
        ]
        quarter = re.search(r"\bQ([1-3])\s+(20\d\d)\b", row["question"], re.I)
        if quarter and row["doc_type"] == "10-Q":
            quarter_end = {"1": "03-31", "2": "06-30", "3": "09-30"}[quarter[1]]
            chosen = [e for e in chosen if e[1].end == f"{quarter[2]}-{quarter_end}"]
    return chosen, "eligible" if chosen else "missing_accession_or_filing_period"


def match(text, candidates, enhanced):
    output = []
    for _, source, docs, index in candidates:
        if enhanced:
            hits = index.locate(text, fuzzy=True)
        else:
            hits = [
                {"locations": [key], "method": "legacy_single", "similarity": 1.0}
                for key in align(text, docs).get("locations", [])
            ]
        output.extend({"accession": source.accession, **hit} for hit in hits)
    exact = [hit for hit in output if hit["similarity"] == 1.0]
    return exact or output


def outcome(row, passage, catalog, enhanced):
    candidates, reason = eligible(row, passage, catalog)
    hits = match(passage["text"], candidates, enhanced) if candidates else []
    if candidates:
        if len(hits) > 1:
            reason = "ambiguous_text_match"
        elif len(hits) == 1:
            reason = "unique_" + hits[0]["method"]
        else:
            reason = "representation_or_extraction_unresolved"
            # Some benchmark rows name a fiscal year later than their recorded filing year.
            alternatives = [
                e
                for e in catalog
                if e[0] == row["ticker"]
                and e[1].form == row["doc_type"]
                and e not in candidates
            ]
            alternate_hits = match(passage["text"], alternatives, enhanced)
            if alternate_hits and any(h["similarity"] == 1.0 for h in alternate_hits):
                reason = "text_match_in_other_filing_period"
    return {
        "reason": reason,
        "candidate_filings": [e[1].accession for e in candidates],
        "hits": hits,
    }


def unresolved_diagnostics(passage, candidate_accessions, catalog, flat_text):
    needle = tokens(passage["text"])
    if len(needle) < 8:
        return ["short_passage"]
    matches_raw, anchor_in_table, anchor_in_prose = False, False, False
    for _, source, _, index in catalog:
        if source.accession not in candidate_accessions:
            continue
        if source.accession not in flat_text:
            root = html.fromstring(Path(source.file).read_bytes())
            flat_text[source.accession] = (
                " " + " ".join(tokens(" ".join(root.itertext()))) + " "
            )
        matches_raw |= " " + " ".join(needle) + " " in flat_text[source.accession]
        for start in range(0, len(needle) - 7, 8):
            isolated = index.locate(" ".join(needle[start : start + 8]))
            anchor_in_table |= any(hit["method"].endswith("table") for hit in isolated)
            anchor_in_prose |= any(hit["method"].endswith("prose") for hit in isolated)
    if matches_raw:
        return ["literal_raw_html_span_missing_from_index"]
    reasons = []
    if anchor_in_table:
        reasons.append("table_anchor_only_reconstruction_needs_review")
    if anchor_in_prose:
        reasons.append("prose_anchor_only_transcription_or_boundaries_need_review")
    return reasons or ["no_sampled_anchor_absence_unconfirmed"]


def replay(row, trial, catalog, enhanced):
    names = question_issuers(row["question"], [(t, s) for t, s, _, _ in catalog])
    if len(names) != 1:
        return (
            "unresolved_question_issuer" if not names else "ambiguous_question_issuer"
        )
    if names != {row["ticker"]}:
        return "question_issuer_disagrees_with_benchmark"
    form, end = question_scope(row["question"]) if enhanced else (None, None)
    candidates = [
        entry
        for entry in catalog
        if entry[0] in names
        and (form is None or entry[1].form == form)
        and (end is None or entry[1].end == end)
    ]
    if not candidates:
        return "requested_form_or_period_unavailable"
    answer = trial["answer"]
    quotes = [quote for claim in answer["claims"] for _, quote in claim_support(claim)]
    calculation = answer.get("calculation") or {}
    quotes.extend(o["quote"] for o in calculation.get("operands", []))
    failures = set()
    for quote in dict.fromkeys(quotes):
        hits = []
        for _, source, docs, index in candidates:
            if enhanced:
                hits.extend(
                    (source.accession, h["locations"]) for h in index.locate(quote)
                )
            else:
                normalized = normalize(quote)
                hits.extend(
                    (source.accession, [doc.id])
                    for doc in docs
                    if len(normalized) >= 30 and normalized in normalize(doc.text)
                )
        if len(hits) != 1:
            failures.add(
                "ambiguous_selected_span" if hits else "selected_span_unlocated"
            )
    return "+".join(sorted(failures)) if failures else "located_needs_semantic_review"


def main():
    selected = json.loads((OUT / "finrank-sample.json").read_text())["development"]
    release = records()
    items = {row["id"]: row for row in release if row["id"] in selected}
    pool = list(
        dict.fromkeys(
            p["text"]
            for r in release
            for p in r["passages"] + r["hard_negatives"]
            if p["text"].strip()
        )
    )
    pool_ids = {text: str(i) for i, text in enumerate(pool)}
    shared = {}
    old = load_catalog(WORK / "catalog.json", shared)
    new = load_catalog(WORK / "catalog-v3.json", shared)
    with closing(database()) as db:
        baseline = {
            qid: json.loads(payload)
            for qid, payload in db.execute(
                "SELECT qid,payload FROM trials WHERE split='development' AND method='calculator' AND k=3"
            )
        }
    variants = {
        "old_catalog_legacy": (old, False),
        "expanded_catalog_legacy": (new, False),
        "expanded_catalog_alignment": (new, True),
    }
    assignments, trials, review, flat_text = [], [], [], {}
    source_docs = {
        (source.accession, doc.id): doc.raw_text or doc.text
        for _, source, docs, _ in new
        for doc in docs
    }
    for qid in selected:
        row = items[qid]
        for p in row["passages"]:
            cases = {
                key: outcome(row, p, catalog, mode)
                for key, (catalog, mode) in variants.items()
            }
            latest = cases["expanded_catalog_alignment"]
            if latest["reason"] == "representation_or_extraction_unresolved":
                latest["diagnostic_signals"] = unresolved_diagnostics(
                    p, latest["candidate_filings"], new, flat_text
                )
            for candidate in latest["hits"]:
                review.append(
                    {
                        "question": row["question"],
                        "passage": p["passage_id"],
                        "benchmark_excerpt": p["text"],
                        **candidate,
                        "filing_text": [
                            source_docs[candidate["accession"], key]
                            for key in candidate["locations"]
                        ],
                        "same_source_and_scope": "",
                        "notes": "",
                    }
                )
            assignments.append(
                {
                    "question": qid,
                    "passage": p["passage_id"],
                    "issuer": row["ticker"],
                    "has_accession_metadata": bool(p.get("accession")),
                    "cases": cases,
                }
            )
        original = baseline[qid]
        spans = evidence_spans(original["shown"])
        schema = response_schema(spans)
        prompt = json.dumps(
            {"question": row["question"], "spans": spans}, ensure_ascii=False
        )
        key = digest(
            json.dumps(
                [qid, prompt, schema, INSTRUCTION, original["model_digest"]]
            ).encode()
        )
        trial = json.loads(
            (WORK / "span-pilot" / f"{key}.json").read_text(encoding="utf8")
        )
        draft = {
            "question": qid,
            "original_generation": original["status"],
            "span_excerpt_gate": trial["status"],
            "generation_seconds": sum(a["seconds"] for a in trial["attempts"]),
            "calculator_invoked": "computed" in trial.get("answer", {}),
            "cases": {},
        }
        gold_ids = {pool_ids[p["text"]] for p in row["passages"] if p["text"].strip()}
        presented_gold_ids = {key for key, _ in original["shown"]} & gold_ids
        chosen_ids = {
            key
            for claim in trial.get("answer", {}).get("claims", [])
            for key, _ in claim_support(claim)
        }
        draft["gold_excerpt_ids_presented"] = len(presented_gold_ids)
        draft["presented_gold_ids_omitted_by_selection"] = (
            len(presented_gold_ids - chosen_ids)
            if trial["status"] == "needs_review"
            else None
        )
        for case, (catalog, mode) in variants.items():
            start = time.perf_counter()
            verdict = (
                replay(row, trial, catalog, mode)
                if trial["status"] == "needs_review"
                else trial["status"]
            )
            draft["cases"][case] = {
                "status": verdict,
                "seconds": time.perf_counter() - start,
            }
        trials.append(draft)
    result = {
        "development_questions": len(selected),
        "assigned_passages": len(assignments),
        "catalogs": {key: len(catalog) for key, (catalog, _) in variants.items()},
        "mapping": {
            key: dict(Counter(a["cases"][key]["reason"] for a in assignments))
            for key in variants
        },
        "verification": {
            key: dict(Counter(t["cases"][key]["status"] for t in trials))
            for key in variants
        },
        "unresolved_alignment_signals": dict(
            Counter(
                signal
                for assignment in assignments
                for signal in assignment["cases"]["expanded_catalog_alignment"].get(
                    "diagnostic_signals", []
                )
            )
        ),
        "complete_exact_questions": {
            key: sum(
                all(
                    len(a["cases"][key]["hits"]) == 1
                    and a["cases"][key]["hits"][0]["similarity"] == 1
                    for a in assignments
                    if a["question"] == qid
                )
                for qid in selected
            )
            for key in variants
        },
        "assignments": assignments,
        "trials": trials,
    }
    save(OUT / "development-source-audit.json", result)
    save(WORK / "development-alignment-review.json", review)
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in {"assignments", "trials"}},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
