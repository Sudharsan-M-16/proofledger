"""Rebuild the pinned mirror corpus and report conservative gold mapping coverage."""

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

ADDITIONAL = [
    (
        "CTRA",
        "Coterra Energy Inc.",
        "0000858470",
        "0000858470-25-000075",
        "2025-02-25",
        "cog-20241231",
        "123f818194d99291c7ae0e3a9a8d60a9d91e9ca8d9590faa0112709b8ff74a04",
    ),
    (
        "DVN",
        "Devon Energy Corporation",
        "0001090012",
        "0000950170-25-022844",
        "2025-02-19",
        "dvn-20241231",
        "b5d5f0b32cdf11aed28ab7148e590736e978780d9b0584958cb38634a3b3c3ae",
    ),
]


def cache_mirror(file, mirror, sha):
    if file.exists():
        return
    with urlopen(mirror, timeout=60) as response:
        content = response.read()
    if digest(content) != sha:
        raise ValueError("Mirror version differs from pinned snapshot")
    temporary = file.with_suffix(".download")
    temporary.write_bytes(content)
    temporary.replace(file)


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
        cache_mirror(file, mirror, sha)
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
    for ticker, company, cik, accession, filed, stem, sha in ADDITIONAL:
        compact = accession.replace("-", "")
        official = (
            f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{compact}/{stem}.htm"
        )
        mirror = (
            f"https://cdn.yahoofinance.com/prod/sec-filings/{cik}/{compact}/{stem}.htm"
        )
        file = Path("data/raw") / f"{stem}.html"
        cache_mirror(file, mirror, sha)
        sources.append(
            (
                ticker,
                Source(
                    company,
                    cik,
                    accession,
                    "10-K",
                    "2024-12-31",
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
        Path("results/filing-coverage-v2.json"),
        {
            "sources": entries,
            "passage_assignments": len(rows),
            "outcomes": dict(Counter(r["status"] for r in rows)),
            "details": dict(Counter(r["reason"] for r in rows)),
        },
    )


if __name__ == "__main__":
    main()
