"""Rebuild a three-filing mirror corpus and report conservative gold mapping coverage."""

from collections import Counter
from pathlib import Path
from urllib.request import urlopen

from proofledger.evidence import APPLE, Source, write_index
from proofledger.filing import prepare_filing
from proofledger.mapping import mapping
from proofledger.study import WORK, save, digest

FILINGS = [
    (
        "10-K",
        "2024-12-29",
        "2025-02-13",
        "0000200406-25-000038",
        "c1bb3875-0ff0-4a8c-be97-916f16f63963",
        "934dafd2621f1b8f5f2006588151bc0adbf0f23526666bfa9cb1b5e0c0599971",
    ),
    (
        "10-Q",
        "2025-06-29",
        "2025-07-24",
        "0000200406-25-000178",
        "22540c7d-5c67-4f87-a831-64196e2c5c3d",
        "29d9a079d464698709ba8e652e18706929ebf472d3f09d781e27a75092b0e5e4",
    ),
]


def main():
    prepare_filing(Path("data/raw"))
    sources = [("AAPL", APPLE)]
    for form, end, filed, acc, remote, sha in FILINGS:
        stem = "jnj-" + end.replace("-", "")
        file = Path("data/raw") / (stem + ".html")
        official = (
            "https://www.sec.gov/Archives/edgar/data/200406/"
            + acc.replace("-", "")
            + "/"
            + stem
            + ".htm"
        )
        mirror = (
            "https://d18rn0p25nwr6d.cloudfront.net/CIK-0000200406/" + remote + ".html"
        )
        if not file.exists():
            with urlopen(mirror, timeout=60) as response:
                content = response.read()
            if digest(content) != sha:
                raise ValueError("Mirror version differs from pinned snapshot")
            file.write_bytes(content)
        sources.append(
            (
                "JNJ",
                Source(
                    "Johnson & Johnson",
                    "0000200406",
                    acc,
                    form,
                    end,
                    file.as_posix(),
                    sha,
                    "pinned filing mirror",
                    filed,
                    official,
                    mirror,
                ),
            )
        )
    entries = []
    for ticker, s in sources:
        idx = WORK / (s.accession + ".json")
        docs = write_index(s, idx)
        entries.append(
            {
                "ticker": ticker,
                "accession": s.accession,
                "index": idx.as_posix(),
                "sha256": s.sha256,
                "documents": len(docs),
                "cells": sum(len(d.cells) for d in docs),
                "official_url": s.official_url,
                "download_url": s.download_url,
            }
        )
    save(WORK / "catalog.json", entries)
    rows = mapping(WORK / "catalog.json")
    save(WORK / "mappings.json", rows)
    save(
        Path("results/filing-coverage.json"),
        {
            "sources": entries,
            "passage_assignments": len(rows),
            "outcomes": dict(Counter(r["status"] for r in rows)),
            "details": dict(Counter(r["reason"] for r in rows)),
        },
    )


if __name__ == "__main__":
    main()
