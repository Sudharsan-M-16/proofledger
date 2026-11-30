"""Fetch a requested official accession using a declared SEC contact."""

import argparse
import hashlib
import json
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .study import save


def fetch(url, agent):
    for attempt in range(3):
        time.sleep(1)
        try:
            with urlopen(
                Request(url, headers={"User-Agent": agent}), timeout=45
            ) as response:
                return response.read()
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            delay = exc.headers.get("Retry-After", "")
            if delay and (not delay.isdigit() or int(delay) > 60):
                raise
            time.sleep(max(int(delay or 0), 2**attempt))


def acquire(cik, accession, root=Path("data/raw")):
    if not re.fullmatch(r"\d{1,10}", cik) or not re.fullmatch(
        r"\d{10}-\d{2}-\d{6}", accession
    ):
        raise ValueError("Invalid CIK or accession")
    root.mkdir(parents=True, exist_ok=True)
    manifest = root / (accession + ".json")
    if manifest.exists():
        obj = json.loads(manifest.read_text())
        if hashlib.sha256(Path(obj["file"]).read_bytes()).hexdigest() != obj["sha256"]:
            raise ValueError("Cached disclosure changed")
        return manifest
    agent = os.environ.get("SEC_USER_AGENT", "")
    if "@" not in agent:
        raise ValueError(
            "Set SEC_USER_AGENT to your project name and real contact email"
        )
    data = json.loads(
        fetch(f"https://data.sec.gov/submissions/CIK{int(cik):010}.json", agent)
    )
    history = data["filings"]["recent"]
    if accession not in history["accessionNumber"]:
        for archive in data["filings"]["files"]:
            name = archive["name"]
            if not re.fullmatch(r"CIK\d+-submissions-\d+\.json", name):
                continue
            history = json.loads(
                fetch("https://data.sec.gov/submissions/" + name, agent)
            )
            if accession in history["accessionNumber"]:
                break
    i = history["accessionNumber"].index(accession)
    file = history["primaryDocument"][i]
    if history["form"][i] not in {"10-K", "10-Q"} or not re.fullmatch(
        r"[\w.-]+\.html?", file, re.I
    ):
        raise ValueError("Expected a primary HTML 10-K or 10-Q")
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{file}"
    raw = fetch(url, agent)
    checksum = hashlib.sha256(raw).hexdigest()
    path = root / (accession + "-" + checksum + ".html")
    path.write_bytes(raw)
    save(
        manifest,
        dict(
            company=data["name"],
            cik=cik.zfill(10),
            accession=accession,
            form=history["form"][i],
            end=history["reportDate"][i],
            file=str(path),
            sha256=checksum,
            origin=url,
            filed_on=history["filingDate"][i],
            official_url=url,
            download_url=url,
        ),
    )
    return manifest


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cik")
    p.add_argument("accession")
    args = p.parse_args()
    print(acquire(args.cik, args.accession))
