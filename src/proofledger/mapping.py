"""Conservative alignment of FinRank transcriptions to versioned filing evidence."""

import argparse
import json
import re
from pathlib import Path
from .evidence import load_index
from .study import records, save


def normalize(s):
    return " ".join(re.findall(r"\w+", s.casefold()))


def align(passage, documents):
    return align_normalized(passage, [(d.id, normalize(d.text)) for d in documents])


def align_normalized(passage, documents):
    needle = normalize(passage)
    if len(needle) < 30:
        return {"status": "unresolved", "reason": "short or empty span"}
    needle = f" {needle} "
    hits = [doc_id for doc_id, text in documents if needle in f" {text} "]
    return {
        "status": "mapped" if len(hits) == 1 else "ambiguous" if hits else "unresolved",
        "locations": hits,
    }


def mapping(catalog):
    # Explicit ticker and accession links are supplied by a curated inventory.
    entries = json.loads(catalog.read_text(encoding="utf8"))
    corpus = {}
    for e in entries:
        s, d = load_index(Path(e["index"]))
        if s.accession != e["accession"]:
            raise ValueError("Accession mismatch in corpus inventory")
        normalized = [(doc.id, normalize(doc.text)) for doc in d]
        corpus.setdefault((e["ticker"], s.form), []).append((s, normalized))
    results = []
    for r in records():
        for p in r["passages"]:
            candidates = corpus.get((r["ticker"], r["doc_type"]), [])
            matches = []
            considered = 0
            for s, d in candidates:
                if p.get("accession") and p["accession"] != s.accession:
                    continue
                if s.filed_on and r.get("year") and str(r["year"]) != s.filed_on[:4]:
                    continue
                considered += 1
                matches.extend(align_normalized(p["text"], d).get("locations", []))
            results.append(
                {
                    "record": r["id"],
                    "passage": p["passage_id"],
                    "locations": matches,
                    "status": "mapped"
                    if len(matches) == 1
                    else "ambiguous"
                    if matches
                    else "unresolved",
                    "reason": (
                        "normalized span search"
                        if considered
                        else "no matching filing year or accession"
                        if candidates
                        else "no issuer/form source"
                    ),
                }
            )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("catalog", type=Path)
    args = p.parse_args()
    save(Path("data/work/mappings.json"), mapping(args.catalog))
