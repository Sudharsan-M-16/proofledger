"""Prepare the pinned source for the first hand-annotation exercise."""

import argparse
import hashlib
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from urllib.request import urlopen

ACCESSION = "0000320193-24-000123"
SEC_URL = "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm"
MIRROR_URL = (
    "https://d18rn0p25nwr6d.cloudfront.net/CIK-0000320193/"
    "1e7e3da9-526f-477e-add2-b6ea6deb3d81.html"
)
SHA256 = "e8fc9ecabfa4ab91e05eab06dac16302afc4253d9164207815b3a75ac7d39c1a"


def check_copy(content: bytes) -> None:
    if hashlib.sha256(content).hexdigest() != SHA256:
        raise ValueError(
            "Filing checksum differs from the pinned mirror copy. Inspect its source."
        )


def prepare_filing(directory: Path) -> Path:
    target = directory / "aapl-20240928.html"
    if target.exists():
        check_copy(target.read_bytes())
        return target
    with urlopen(MIRROR_URL, timeout=60) as response:
        content = response.read()
    check_copy(content)
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_bytes(content)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["ingest"])
    parser.add_argument("--directory", type=Path, default=Path("data/raw"))
    parser.add_argument(
        "--manifest",
        type=Path,
        help="SQLite source manifest (defaults to sources.sqlite3 in the cache directory)",
    )
    args = parser.parse_args()
    path = prepare_filing(args.directory)
    manifest = args.manifest or args.directory / "sources.sqlite3"
    register_source(manifest, path)
    print(f"Apple FY2024 10-K | {ACCESSION}\n{path.resolve()}\nSEC source: {SEC_URL}")
    print(f"Source manifest: {manifest.resolve()}")


def register_source(manifest: Path, path: Path) -> None:
    """Register the verified Apple source version for later evidence lookups."""
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(manifest)) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                accession TEXT NOT NULL, sha256 TEXT NOT NULL, cik TEXT NOT NULL,
                form TEXT NOT NULL, filed_on TEXT NOT NULL, period_end TEXT NOT NULL,
                official_url TEXT NOT NULL, download_url TEXT NOT NULL, cache_path TEXT NOT NULL,
                PRIMARY KEY (accession, sha256)
            )
        """)
        connection.execute(
            """
            INSERT INTO sources
                (accession, sha256, cik, form, filed_on, period_end, official_url,
                 download_url, cache_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(accession, sha256) DO UPDATE SET cache_path = excluded.cache_path
        """,
            (
                ACCESSION,
                SHA256,
                "0000320193",
                "10-K",
                "2024-11-01",
                "2024-09-28",
                SEC_URL,
                MIRROR_URL,
                str(path.resolve()),
            ),
        )
