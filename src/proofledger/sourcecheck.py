"""Check benchmark quotations against an independent, pinned filing inventory."""

import json
import re
from datetime import datetime
from pathlib import Path
from .benchcalc import claim_support
from .evidence import Source, parse


def normalize(text):
    return " ".join(text.replace("−", "-").split()).casefold()


ALIASES = {
    "ABBV": ("AbbVie",),
    "F": ("Ford",),
    "GM": ("General Motors", "General Motor's"),
    "MRK": ("Merck",),
    "MRNA": ("Moderna",),
    "DVN": ("Devon",),
    "CTRA": ("Coterra",),
    "LNG": ("Cheniere",),
    "WMB": ("Williams Companies",),
    "MPC": ("Marathon Petroleum",),
    "EOG": ("EOG Resources",),
    "TSLA": ("Tesla",),
}


def question_issuers(question, available):
    names = set()
    for ticker, source in available:
        company = re.sub(
            r"(?:,?\s+(?:Inc\.?|Corp\.?|Corporation|Company))+$",
            "",
            source.company,
            flags=re.I,
        )
        aliases = (company, *ALIASES.get(ticker, ()))
        ticker_in_question = re.search(r"\b" + re.escape(ticker) + r"\b", question)
        if ticker_in_question or any(
            re.search(r"\b" + re.escape(name) + r"\b", question, re.I)
            for name in aliases
            if name
        ):
            names.add(ticker)
    return names


def question_scope(question):
    """Recognize explicit filing scopes without treating comparative years as dates."""
    forms = set(re.findall(r"\b10-[KQ]\b", question.upper()))
    form = next(iter(forms)) if len(forms) == 1 else None
    end = None
    if form:
        match = re.search(
            r"\b(?:filing|10-[KQ]|period|quarter|year)\s+ended\s+"
            r"([A-Z][a-z]+ \d{1,2}, 20\d\d)\b",
            question,
        )
        if match:
            try:
                end = datetime.strptime(match[1], "%B %d, %Y").date().isoformat()
            except ValueError:
                pass
    return form, end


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
    names = question_issuers(
        question, [(ticker, source) for ticker, source, _ in available]
    )
    if len(names) != 1:
        detail = (
            "issuer ambiguous" if names else "no catalog issuer identified in question"
        )
        raise ValueError(f"Independent source missing or ambiguous: {detail}")
    form, end = question_scope(question)
    eligible = [
        docs
        for ticker, source, docs in available
        if ticker in names
        and (form is None or source.form == form)
        and (end is None or source.end == end)
    ]
    if not eligible:
        raise ValueError(
            "Independent source missing or ambiguous: requested filing form or period unavailable"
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
