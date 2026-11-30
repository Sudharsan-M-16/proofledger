from collections import Counter
import json
from pathlib import Path

import pytest

from proofledger import generation, study
from proofledger.benchcalc import apply_tools


def test_resume_and_splits(tmp_path, monkeypatch):
    rows = [
        {
            "id": "x",
            "question": "q",
            "answer": "a",
            "passages": [{"text": "sample"}],
            "hard_negatives": [],
        }
    ]
    monkeypatch.setattr(generation, "records", lambda: rows)
    monkeypatch.setattr(generation, "WORK", tmp_path)
    monkeypatch.setattr(generation, "OUT", tmp_path)
    study.save(
        tmp_path / "finrank-sample.json", {"development": ["x"], "generation": []}
    )
    study.save(
        tmp_path / "retrieval-rows.json", [{"id": "x", "method": "bm25", "top10": [0]}]
    )
    from io import BytesIO

    monkeypatch.setattr(
        generation,
        "urlopen",
        lambda *a, **kw: BytesIO(
            json.dumps(
                {"models": [{"name": generation.MODEL, "digest": "abc"}]}
            ).encode()
        ),
    )
    calls = Counter()

    def generate(prompt, system, model):
        calls["generate"] += 1
        return {"raw": json.dumps({"answer": "sample", "claims": [], "missing": True})}

    monkeypatch.setattr(generation, "generate", generate)
    generation.generate_study("development", ["bm25"], 3)
    generation.generate_study("development", ["bm25"], 3)
    assert calls["generate"] == 1
    with pytest.raises(FileNotFoundError):
        generation.generate_study("generation", ["bm25"], 3)


def test_cited_operand_and_quote():
    operand = {
        "citation": "1",
        "quote": "Services revenue was 12 million",
        "value": "12",
        "currency": "USD",
        "scale": "millions",
        "company": "Example",
        "metric": "Services revenue",
        "period": "2024",
    }
    out = {
        "answer": "12 million",
        "claims": [
            {
                "text": "Revenue was 12 million",
                "quote": operand["quote"],
                "citations": ["1"],
            }
        ],
        "missing": False,
        "calculation": {"operation": "lookup", "operands": [operand]},
    }
    assert (
        apply_tools(out, [("1", operand["quote"])], True)["computed"]["value"]
        == "12000000.00"
    )
    with pytest.raises(ValueError):
        apply_tools(out, [("1", "Services revenue was 112 million")], True)


def test_context_budget():
    _, passages = generation.prompt_for(
        "q", [(str(i), "large text " * 1000) for i in range(10)]
    )
    assert 0 < len(passages) < 10
    assert len(json.dumps(passages).encode()) < 3500


def test_supplied_fixture_matches_git_checksum():
    from proofledger.evidence import Source, parse

    assert parse(Source(**json.loads(Path("fixtures/source.json").read_text())))


def test_reconciliation_preserves_duplicate_candidates():
    from proofledger.reconciliation import demo

    rows = demo()["proposals"]
    assert [r["proposal"] for r in rows] == ["exact", "ambiguous", "unmatched"]
    assert rows[1]["candidates"] == ["l2", "l3"]


def test_unknown_source_quote_requires_review():
    from proofledger.sourcecheck import check_claims

    with pytest.raises(ValueError, match="missing or ambiguous"):
        check_claims(
            "What did Apple disclose?",
            {
                "claims": [
                    {
                        "quote": "This quotation is absent from the current source inventory."
                    }
                ]
            },
            [],
        )
