from dataclasses import replace

import pytest

from proofledger import fundamentals
from proofledger.evidence import APPLE
from proofledger.rerank import rerank
from proofledger.xbrl import Fact


def test_verified_balance_comparison_rejects_conflicting_facts(monkeypatch):
    other = replace(APPLE, company="Other", cik="123")

    def facts(source, concept, start, end, currency):
        assert start == "" and end == "2024-09-28" and currency == "USD"
        if concept.endswith("AssetsCurrent"):
            yield Fact("asset", "instant", start, end, "150")
            if source == other:
                yield Fact("conflict", "instant", start, end, "151")
        else:
            yield Fact("liability", "instant", start, end, "100")

    monkeypatch.setattr(fundamentals, "find_facts", facts)
    result = fundamentals.compare([APPLE, other], "current_ratio", "", "2024-09-28")
    assert result["status"] == "unavailable"
    assert result["results"][0]["value"] == "1.5000"
    assert "conflicting" in result["results"][1]["reason"]
    with pytest.raises(ValueError, match="instant"):
        fundamentals.fundamentals(APPLE, "current_ratio", "2024-01-01", "2024-09-28")


def test_reranking_ties_preserve_seed_order_and_fallback_is_explicit():
    class Model:
        def scores(self, question, passages):
            return [1, 2, 2]

    ranked, error = rerank(Model(), "q", ["a", "b", "c", "d"], [0, 2, 1, 3], 3)
    assert ranked == [2, 1, 0, 3] and error is None
    ranked, error = rerank(Model(), "q", ["a", "b"], [1, 0], 2, fallback=True)
    assert ranked == [1, 0] and error == "ValueError"
