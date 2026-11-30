import hashlib
import sqlite3
from contextlib import closing
from io import BytesIO

import pytest

from proofledger import filing


def test_download_then_reuse_offline(tmp_path, monkeypatch):
    content = b"<html>offline fixture</html>"
    monkeypatch.setattr(filing, "SHA256", hashlib.sha256(content).hexdigest())
    calls = []

    def fetch(url, timeout):
        calls.append(url)
        return BytesIO(content)

    monkeypatch.setattr(filing, "urlopen", fetch)
    path = filing.prepare_filing(tmp_path)
    assert path.read_bytes() == content
    assert filing.prepare_filing(tmp_path) == path
    assert calls == [filing.MIRROR_URL]


def test_invalid_download_is_never_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(filing, "urlopen", lambda *a, **kw: BytesIO(b"error page"))
    with pytest.raises(ValueError, match="checksum"):
        filing.prepare_filing(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_repeated_source_registration_preserves_provenance(tmp_path):
    manifest = tmp_path / "sources.sqlite3"
    path = tmp_path / "aapl-20240928.html"
    filing.register_source(manifest, path)
    filing.register_source(manifest, path)
    with closing(sqlite3.connect(manifest)) as connection:
        sources = connection.execute(
            "SELECT accession, sha256, period_end, official_url, download_url FROM sources"
        ).fetchall()
    assert sources == [
        (
            filing.ACCESSION,
            filing.SHA256,
            "2024-09-28",
            filing.SEC_URL,
            filing.MIRROR_URL,
        )
    ]
