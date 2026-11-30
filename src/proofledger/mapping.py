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
    needle = normalize(passage)
    if len(needle) < 30:
        return {"status": "unresolved", "reason": "short or empty span"}
    hits = [d.id for d in documents if needle in normalize(d.text)]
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
        corpus.setdefault((e["ticker"], s.form), []).append((s, d))
    results = []
    for r in records():
        for p in r["passages"]:
            candidates = corpus.get((r["ticker"], r["doc_type"]), [])
            matches = []
            for s, d in candidates:
                if p.get("accession") and p["accession"] != s.accession:
                    continue
                matches.extend(align(p["text"], d).get("locations", []))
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
                    "reason": "no issuer/form source"
                    if not candidates
                    else "normalized span search",
                }
            )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("catalog", type=Path)
    args = p.parse_args()
    save(Path("data/work/mappings.json"), mapping(args.catalog))
