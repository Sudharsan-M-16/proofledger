import csv
import json
from dataclasses import replace

import pytest

from proofledger import corpus, generation, review_workbench, scoring
from proofledger.alignment import FilingText, tokens
from proofledger.evidence import APPLE, Document
from proofledger.sourcecheck import check_claims, normalize


def test_filing_download_resumes_and_detects_drift(tmp_path, monkeypatch):
    data = b"<html><body>A filing</body></html>"
    row = {
        "cik": "0000320193",
        "accession": "0000320193-24-000123",
        "document": "aapl-20240928.htm",
        "company": "Apple Inc.",
        "form": "10-K",
        "end": "2024-09-28",
        "filed_on": "2024-11-01",
        "expected_bytes": len(data),
    }
    calls = []

    def download(url):
        calls.append(url)
        if len(calls) == 1:
            raise TimeoutError("interrupted")
        return data

    monkeypatch.setattr(corpus, "get_mirror", download)
    with pytest.raises(TimeoutError):
        corpus.acquire(row, tmp_path, "mirror")
    assert list(tmp_path.iterdir()) == []
    first = corpus.acquire(row, tmp_path, "mirror")
    assert corpus.acquire(row, tmp_path, "mirror", offline=True) == first
    assert len(calls) == 2
    with pytest.raises(ValueError, match="metadata"):
        corpus.acquire({**row, "end": "2024-06-01"}, tmp_path, "mirror")


def test_multiblock_alignment_preserves_financial_signs_and_ambiguity():
    text = (
        "Operating income fell to ($1,250.50) million during the quarter ended in June."
    )
    docs = [
        Document("x/p1", "The board said operating income", []),
        Document(
            "x/p2", "fell to $-1250.50 million during the quarter ended in June.", []
        ),
    ]
    (match,) = FilingText(docs).locate(text)
    assert match["method"] == "multi_prose"
    assert match["locations"] == ["x/p1", "x/p2"]
    assert len(FilingText([*docs, Document("y/p6", text, [])]).locate(text)) == 2
    assert not FilingText(docs).locate(
        text.replace("($1,250.50)", "$1,250.50"), fuzzy=True
    )
    assert tokens("€-12 million") != tokens("$-12 million")


def test_explicit_scope_excludes_same_quote_from_other_filing():
    quote = "Services net sales were reported as 96,169 million dollars."
    claim = {"claims": [{"citations": ["e1"], "quote": quote}]}
    available = [
        ("AAPL", APPLE, {"annual": normalize(quote)}),
        (
            "AAPL",
            replace(APPLE, form="10-Q", end="2024-06-30"),
            {"quarter": normalize(quote)},
        ),
    ]
    with pytest.raises(ValueError, match="repeats"):
        check_claims("What did Apple report?", claim, available)
    assert check_claims(
        "What did Apple's 10-Q report for the quarter ended June 30, 2024?",
        claim,
        available,
    ) == ["quarter"]
    with pytest.raises(ValueError, match="form or period unavailable"):
        check_claims(
            "What did Apple's 10-Q report for the quarter ended March 31, 2024?",
            claim,
            available,
        )


def test_review_page_keeps_labels_and_does_not_include_assignment(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(review_workbench, "records", lambda: [])
    file = tmp_path / "review.csv"
    with file.open("w", newline="", encoding="utf8") as handle:
        csv.writer(handle).writerows(
            [
                [
                    "blind_id",
                    "question",
                    "reference",
                    "candidate",
                    "excerpts",
                    "correct",
                    "fully_supported",
                    "notes",
                ],
                [
                    "7",
                    "neutral",
                    "</script>",
                    '{"answer":"x"}',
                    "[]",
                    "1",
                    "0",
                    "wrong year",
                ],
            ]
        )
    (tmp_path / "private-key.json").write_text('{"7":"secret-configuration"}')
    page = review_workbench.render(file)
    assert "secret-configuration" not in page
    assert page.count("</script>") == 1
    assert '"correct": "1"' in page and '"notes": "wrong year"' in page
    backup = tmp_path / "partial.csv"
    backup.write_bytes(file.read_bytes().replace(b"wrong year", b"saved at break"))
    recovered = review_workbench.render(file, backup)
    assert '"notes": "saved at break"' in recovered
    assert b"wrong year" in file.read_bytes()
    backup.write_bytes(backup.read_bytes().replace(b"neutral", b"substituted"))
    with pytest.raises(ValueError, match="changed the original"):
        review_workbench.render(file, backup)


def test_independent_subset_and_first_pass_agreement(tmp_path, monkeypatch):
    monkeypatch.setattr(review_workbench, "records", lambda: [])
    source = tmp_path / "review.csv"
    fields = [
        "blind_id",
        "question",
        "reference",
        "candidate",
        "excerpts",
        "correct",
        "fully_supported",
        "notes",
    ]
    with source.open("w", newline="", encoding="utf8") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        for i in range(30):
            writer.writerow(
                [
                    str(i),
                    "fixture",
                    "ref",
                    "{}",
                    "[]",
                    "1",
                    "0",
                    "private first-pass note",
                ]
            )
    sample = tmp_path / "independent"
    review_workbench.independent_sample(source, sample)
    rows = scoring.read_review(sample / "review.csv")
    assert len(rows) == 25
    assert all(not row["correct"] and not row["fully_supported"] for row in rows)
    assert "private first-pass note" not in (sample / "review.html").read_text(
        encoding="utf8"
    )
    assert not (sample / "private-key.json").exists()
    with pytest.raises(FileExistsError):
        review_workbench.independent_sample(source, sample)
    second = tmp_path / "second.csv"
    with second.open("w", newline="", encoding="utf8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for i, row in enumerate(rows):
            writer.writerow(
                {**row, "correct": "1", "fully_supported": str(int(i == 0))}
            )
    result = scoring.reviewer_agreement(source, second, source)
    assert result["correct"]["agreement"] == 1
    assert result["fully_supported"]["agreement"] == 24 / 25
    assert result["fully_supported"]["disagreements"] == [rows[0]["blind_id"]]
    assert generation.blinded_candidate(
        {"output": {"answer": "a", "source_locations": ["private"]}}
    ) == {"answer": "a"}


def test_stale_freeze_stops_before_loading_benchmark(tmp_path, monkeypatch):
    monkeypatch.setattr(generation, "OUT", tmp_path)
    monkeypatch.setattr(
        generation, "freeze_inputs", lambda catalog: {"proof": "changed"}
    )
    (tmp_path / "finrank-sample.json").write_text('{"generation":["fixture-only"]}')
    (tmp_path / "generation-freeze.json").write_text(
        json.dumps({"retriever": "bm25", "k": 3, "inputs": {"proof": "original"}})
    )
    with pytest.raises(ValueError, match="Frozen code"):
        generation.generate_study("generation", ["memory"], 3)


def test_verifiers_reuse_identical_draft_and_propagate_abstention():
    original = {
        "status": "needs_review",
        "shown": [],
        "attempts": [{"raw": "{}"}],
        "output": {"answer": "candidate"},
    }
    result = generation.replay_verifier("Question", original)
    assert result["status"] == "abstained"
    assert result["attempts"] == original["attempts"]
    assert original["output"] == result["initial_answer"]
    halted = generation.replay_verifier(
        "Question", {"status": "runtime_failure", "attempts": []}
    )
    assert halted["status"] == "runtime_failure"


def test_frozen_runner_replays_and_resumes_fixture(tmp_path, monkeypatch):
    from io import BytesIO
    from proofledger.study import digest

    monkeypatch.setattr(generation, "OUT", tmp_path)
    monkeypatch.setattr(generation, "WORK", tmp_path)
    monkeypatch.setattr(generation, "VENDOR", tmp_path)
    monkeypatch.setattr(
        generation, "freeze_inputs", lambda catalog: {"fixture": "fixed"}
    )
    (tmp_path / "baselines").mkdir()
    corpus = tmp_path / "FinRank.jsonl"
    splits = tmp_path / "baselines" / "splits.json"
    corpus.write_text("fixture")
    splits.write_text("{}")
    (tmp_path / "finrank-sample.json").write_text(
        json.dumps(
            {
                "generation": ["fixture"],
                "dataset_sha256": digest(corpus.read_bytes()),
                "split_sha256": digest(splits.read_bytes()),
            }
        )
    )
    (tmp_path / "generation-freeze.json").write_text(
        json.dumps(
            {
                "retriever": "bm25",
                "k": 3,
                "model_digest": "fixture-model",
                "inputs": {"fixture": "fixed"},
            }
        )
    )
    (tmp_path / "retrieval-rows.json").write_text(
        '[{"id":"fixture","method":"bm25","top10":[0]}]'
    )
    evidence = "Revenue was 120 million in the quarter ended June 2024."
    monkeypatch.setattr(
        generation,
        "records",
        lambda: [
            {
                "id": "fixture",
                "question": "What was revenue?",
                "passages": [{"text": evidence}],
                "hard_negatives": [],
            }
        ],
    )
    monkeypatch.setattr(
        generation,
        "urlopen",
        lambda *args, **kw: BytesIO(
            json.dumps(
                {"models": [{"name": generation.MODEL, "digest": "fixture-model"}]}
            ).encode()
        ),
    )
    calls = []

    def generate(*args):
        calls.append(args)
        return {
            "raw": json.dumps(
                {
                    "answer": "120 million",
                    "missing": False,
                    "claims": [
                        {
                            "text": "Revenue was 120 million",
                            "citations": ["0"],
                            "quote": evidence,
                        }
                    ],
                }
            )
        }

    monkeypatch.setattr(generation, "generate", generate)
    for _ in range(2):
        generation.generate_study(
            "generation", ["calculator", "excerpt", "independent"], 3
        )
    with generation.database() as db:
        statuses = {
            method: json.loads(payload)["status"]
            for method, payload in db.execute("SELECT method,payload FROM trials")
        }
    assert statuses == {
        "calculator": "needs_review",
        "excerpt": "needs_review",
        "independent": "abstained",
    }
    assert len(calls) == 1
