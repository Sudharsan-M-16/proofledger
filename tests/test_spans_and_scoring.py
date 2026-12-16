import csv
import json
from dataclasses import replace
from contextlib import closing

import pytest

from proofledger import generation, scoring
from proofledger.benchcalc import numeric_tokens
from proofledger.evidence import APPLE
from proofledger.sourcecheck import check_claims, normalize
from proofledger.spans import evidence_spans, evaluate_proposal


def test_multi_excerpt_claim_and_signed_operand():
    shown = [
        ("7", "Services revenue was $120 million."),
        ("8", "Costs changed by ($ 12) million."),
    ]
    spans = evidence_spans(shown)
    assert numeric_tokens("The adjustment was -$12.50, or ($ 12) on this basis.") == [
        "-$12.50",
        "($ 12)",
    ]
    answer = {
        "answer": "108 million USD",
        "missing": False,
        "claims": [
            {
                "text": "Revenue plus the adjustment is 108 million USD.",
                "spans": ["s1", "s2"],
            }
        ],
        "calculation": {
            "operation": "add",
            "operands": [
                {
                    "number": token,
                    "company": "Example",
                    "metric": "amount",
                    "period": "2024",
                    "currency": "USD",
                    "scale": "millions",
                }
                for token in ["s1n1", "s2n1"]
            ],
        },
    }
    output = evaluate_proposal(answer, spans, shown)
    assert output["computed"]["normalized"] == ["120000000", "-12000000"]
    assert output["computed"]["value"] == "108000000.00"
    assert output["claims"][0]["citations"] == ["7", "8"]
    with pytest.raises(KeyError):
        evaluate_proposal(answer, evidence_spans(shown[:1]), shown[:1])


def test_source_check_preserves_signs_and_checks_calculation_operands():
    quote = "Services net sales were $120 million."
    operand = "Separately, costs changed by -$12 million."
    source = replace(APPLE, company="Apple Inc.")
    answer = {
        "claims": [{"citations": ["1"], "quote": quote}],
        "calculation": {"operands": [{"quote": operand}]},
    }
    index = {"sales": normalize(quote), "costs": normalize(operand)}
    assert check_claims(
        "What did Apple report?", answer, [("AAPL", source, index)]
    ) == ["sales", "costs"]
    with pytest.raises(ValueError, match="missing or ambiguous"):
        check_claims(
            "What did Apple report?",
            answer,
            [
                (
                    "AAPL",
                    source,
                    {**index, "costs": normalize(operand.replace("-", ""))},
                ),
            ],
        )


def test_compact_review_keeps_abstentions_in_paired_scores(tmp_path, monkeypatch):
    monkeypatch.setattr(generation, "WORK", tmp_path)
    outputs = {
        "answer": {
            "status": "needs_review",
            "output": {"claims": [{"citations": ["1", "2"]}]},
        },
        "abstain": {"status": "abstained"},
    }
    with closing(generation.database()) as db:
        db.executemany(
            "INSERT INTO trials VALUES(?,?,?,?,?,?)",
            [
                ("a1", "development", "q1", "bm25", 3, json.dumps(outputs["answer"])),
                ("a2", "development", "q2", "bm25", 3, json.dumps(outputs["abstain"])),
                ("b1", "development", "q1", "dense", 3, json.dumps(outputs["abstain"])),
                ("b2", "development", "q2", "dense", 3, json.dumps(outputs["abstain"])),
            ],
        )
        db.commit()
    (tmp_path / "private-key.json").write_text(
        json.dumps({key: key for key in ("a1", "a2", "b1", "b2")})
    )
    with (tmp_path / "review.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["blind_id", "correct", "fully_supported", "supported_citations"]
        )
        writer.writerow(["a1", 1, 1, 2])
    result = scoring.score(tmp_path)
    assert result["development/bm25/3"]["grounded"] == 0.5
    assert result["development/bm25/3"]["accepted_grounded_accuracy"] == 1
    assert result["development/dense/3"]["accepted_grounded_accuracy"] is None
    assert result["development/bm25/3"]["citation_precision"] == 1
    assert (
        result["paired_grounded"]["development/dense/3 minus bm25/3"]["difference"]
        == -0.5
    )
    with (tmp_path / "review.csv").open("w", newline="") as handle:
        csv.writer(handle).writerows(
            [["blind_id", "correct", "fully_supported"], ["a1", 1, 0]]
        )
    unsupported = scoring.score(tmp_path)["development/bm25/3"]
    assert unsupported["conditional_accuracy"] == 1
    assert unsupported["accepted_grounded_accuracy"] == 0
    assert unsupported["unsupported_answer_rate"] == 0.5
