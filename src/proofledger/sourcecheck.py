"""Check benchmark quotations against an independent, pinned filing inventory."""

import json
import re
from pathlib import Path
from .evidence import Source, parse
from .mapping import normalize


def inventory(path):
    if not path.exists():
        return []
    available = []
    for entry in json.loads(path.read_text(encoding="utf8")):
        raw = json.loads(Path(entry["index"]).read_text(encoding="utf8"))
        source = Source(**raw["source"])
        if source.accession != entry["accession"]:
            raise ValueError("Conflicting source accession")
        available.append((entry["ticker"], source, parse(source)))
    return available


def check_claims(question, answer, available):
    if answer.get("missing"):
        return []
    hits = []
    for claim in answer.get("claims", []):
        quote = normalize(claim.get("quote", ""))
        if len(quote) < 30:
            raise ValueError(
                "Independent source check needs a substantial verbatim span"
            )
        matches = []
        for ticker, source, docs in available:
            names = [ticker, source.company.removesuffix(" Inc.").strip()]
            if not any(
                re.search(r"\b" + re.escape(n) + r"\b", question, re.I) for n in names
            ):
                continue
            for d in docs:
                if quote in normalize(d.text):
                    matches.append(d.id)
        if len(matches) != 1:
            raise ValueError(
                "Independent source missing or ambiguous for this company and quote"
            )
        hits.extend(matches)
    if not hits:
        raise ValueError("No independently located material claims")
    return hits
