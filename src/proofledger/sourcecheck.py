"""Check benchmark quotations against an independent, pinned filing inventory."""

import json
import re
from pathlib import Path
from .benchcalc import claim_support
from .evidence import Source, parse


def normalize(text):
    return " ".join(text.replace("−", "-").split()).casefold()


def inventory(path):
    if not path.exists():
        return []
    available = []
    for entry in json.loads(path.read_text(encoding="utf8")):
        raw = json.loads(Path(entry["index"]).read_text(encoding="utf8"))
        source = Source(**raw["source"])
        if source.accession != entry["accession"]:
            raise ValueError("Conflicting source accession")
        if entry.get("sha256", source.sha256) != source.sha256:
            raise ValueError("Conflicting source checksum")
        available.append(
            (entry["ticker"], source, {d.id: normalize(d.text) for d in parse(source)})
        )
    return available


def check_claims(question, answer, available):
    if answer.get("missing"):
        return []
    eligible = []
    for ticker, source, docs in available:
        company = re.sub(
            r"\s+(?:Inc\.?|Corp\.?|Corporation)$", "", source.company, flags=re.I
        )
        names = [ticker, company]
        if any(re.search(r"\b" + re.escape(n) + r"\b", question, re.I) for n in names):
            eligible.append(docs)
    if not eligible:
        raise ValueError(
            "Independent source missing or ambiguous: no catalog issuer identified in question"
        )
    quotes = [
        quote for claim in answer.get("claims", []) for _, quote in claim_support(claim)
    ]
    calculation = answer.get("calculation") or {}
    quotes.extend(operand["quote"] for operand in calculation.get("operands", []))
    hits = []
    for original in dict.fromkeys(quotes):
        quote = normalize(original or "")
        if len(quote) < 30:
            raise ValueError(
                "Independent source check needs a substantial verbatim span"
            )
        matches = {
            key for docs in eligible for key, text in docs.items() if quote in text
        }
        if len(matches) != 1:
            detail = "quote absent" if not matches else "quote repeats across locations"
            raise ValueError(f"Independent source missing or ambiguous: {detail}")
        hits.append(matches.pop())
    if not hits:
        raise ValueError("No independently located material claims")
    return hits
