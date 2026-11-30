"""Synthetic statement matching with explicit ambiguity and human decisions."""

import csv
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path


def read_rows(path):
    with path.open(newline="", encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    if len(set(r["id"] for r in rows)) != len(rows):
        raise ValueError("Duplicate row identifier in source")
    return rows


def key(row):
    return (row["reference"], row["date"], row["currency"], Decimal(row["amount"]))


def demo():
    bank = read_rows(Path("fixtures/bank.csv"))
    books = read_rows(Path("fixtures/books.csv"))
    candidates = defaultdict(list)
    for r in books:
        candidates[key(r)].append(r["id"])
    counts = Counter(key(r) for r in bank)
    proposals = []
    for r in bank:
        matches = candidates[key(r)]
        status = (
            "unmatched"
            if not matches
            else "exact"
            if len(matches) == counts[key(r)] == 1
            else "ambiguous"
        )
        proposals.append({"source": r["id"], "candidates": matches, "proposal": status})
    return {"kind": "synthetic reconciliation", "proposals": proposals}
