"""Acquire reviewed filing manifests with checksum caching and per-file checkpoints."""

import argparse
import json
import os
import re
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from .acquire import fetch as fetch_sec
from .evidence import Source, write_index
from .study import WORK, digest, save


def urls(row):
    cik, accession, document = (row[key] for key in ("cik", "accession", "document"))
    if not (
        re.fullmatch(r"\d{10}", cik)
        and re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession)
        and re.fullmatch(r"[A-Za-z0-9_.-]+\.html?", document)
    ):
        raise ValueError("Invalid CIK, accession or primary document name")
    path = f"{accession.replace('-', '')}/{document}"
    return (
        f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{path}",
        f"https://cdn.yahoofinance.com/prod/sec-filings/{cik}/{path}",
    )


def get_mirror(url):
    time.sleep(0.55)
    request = Request(
        url, headers={"User-Agent": "ProofLedger research filing archive/1.0"}
    )
    with urlopen(request, timeout=25) as response:
        return response.read(30_000_001)


def acquire(row, raw, provider, offline=False):
    official, mirror = urls(row)
    target = official if provider == "sec" else mirror
    name = f"{row['accession']}-{provider}"
    receipt = raw / f"{name}.json"
    file = raw / f"{name}.html"
    if receipt.exists():
        source = Source(**json.loads(receipt.read_text(encoding="utf8")))
        if (
            source.download_url != target
            or source.official_url != official
            or (
                source.company,
                source.cik,
                source.accession,
                source.form,
                source.end,
                source.filed_on,
            )
            != tuple(
                row[key]
                for key in ("company", "cik", "accession", "form", "end", "filed_on")
            )
            or digest(Path(source.file).read_bytes()) != source.sha256
            or row.get("sha256", source.sha256) != source.sha256
        ):
            raise ValueError("Cached filing or manifest metadata differs from receipt")
        return source
    if offline:
        raise ValueError("Filing snapshot has no acquisition receipt")

    if provider == "sec":
        agent = os.environ.get("SEC_USER_AGENT", "")
        if "@" not in agent:
            raise ValueError(
                "Set SEC_USER_AGENT to a project name and real contact email"
            )
        blob = fetch_sec(target, agent)
    else:
        blob = get_mirror(target)
    expected = row.get("expected_bytes")
    if (
        len(blob) > 30_000_000
        or (expected and len(blob) != expected)
        or not re.search(rb"<html[\s>]", blob[:16384], re.I)
    ):
        raise ValueError(
            "Downloaded object differs from the accession index size or is not HTML"
        )
    sha = digest(blob)
    if row.get("sha256", sha) != sha:
        raise ValueError("Manifest checksum mismatch")
    source = Source(
        row["company"],
        row["cik"],
        row["accession"],
        row["form"],
        row["end"],
        file.as_posix(),
        sha,
        "official SEC download" if provider == "sec" else "pinned filing mirror",
        row["filed_on"],
        official,
        target,
        datetime.now(timezone.utc).date().isoformat(),
        "Mirror pinned by local hash without comparison to official SEC bytes"
        if provider == "mirror"
        else "",
    )
    raw.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix(".download")
    temporary.write_bytes(blob)
    temporary.replace(file)
    save(receipt, asdict(source))
    return source


def run(manifest, base_catalog, catalog, provider, acquire_only=False, offline=False):
    rows = json.loads(manifest.read_text(encoding="utf8"))
    base = json.loads(base_catalog.read_text(encoding="utf8"))
    results = {entry["accession"]: entry for entry in base}
    if catalog.exists():
        results.update({e["accession"]: e for e in json.loads(catalog.read_text())})
    raw = Path("data/raw/manifest")
    work = catalog.parent
    failures = []
    for row in rows:
        try:
            source = acquire(row, raw, provider, offline)
            if acquire_only:
                continue
            index = work / f"{source.accession}.json"
            previous = results.get(source.accession)
            if (
                previous
                and previous.get("sha256") == source.sha256
                and Path(previous["index"]) == index
                and index.exists()
            ):
                continue
            docs = write_index(source, index)
            entry = {
                **asdict(source),
                "ticker": row["ticker"],
                "index": index.as_posix(),
                "documents": len(docs),
                "cells": sum(len(d.cells) for d in docs),
            }
            results[source.accession] = entry
            save(catalog, list(results.values()))
        except (URLError, OSError, ValueError) as exc:
            failures.append({"accession": row["accession"], "error": str(exc)})
        print(
            row["ticker"],
            row["accession"],
            failures[-1]["error"]
            if failures and failures[-1]["accession"] == row["accession"]
            else "cached",
            flush=True,
        )
    save(raw / f"{provider}-failures.json", failures)
    if not acquire_only:
        save(catalog, list(results.values()))
    return failures


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--manifest", type=Path, default=Path("manifests/development-filings.json")
    )
    cli.add_argument("--base", type=Path, default=WORK / "catalog.json")
    cli.add_argument("--catalog", type=Path, default=WORK / "catalog-v3.json")
    cli.add_argument("--provider", choices=["mirror", "sec"], default="mirror")
    cli.add_argument("--acquire-only", action="store_true")
    cli.add_argument("--offline", action="store_true")
    args = cli.parse_args()
    run(
        args.manifest,
        args.base,
        args.catalog,
        args.provider,
        args.acquire_only,
        args.offline,
    )


if __name__ == "__main__":
    main()
