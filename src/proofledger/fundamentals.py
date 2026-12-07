"""Consolidated financial comparisons backed by pinned Inline XBRL facts."""

import argparse
import json
from dataclasses import asdict
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

from .evidence import Source
from .xbrl import find_facts

FORMULAS = {
    "current_ratio": (
        "AssetsCurrent",
        "LiabilitiesCurrent",
        "divide",
        "current assets ÷ current liabilities",
    ),
    "working_capital": (
        "AssetsCurrent",
        "LiabilitiesCurrent",
        "subtract",
        "current assets − current liabilities",
    ),
    "liabilities_to_equity": (
        "Liabilities",
        "StockholdersEquity",
        "divide",
        "total liabilities ÷ parent stockholders' equity",
    ),
    "debt_to_equity": (
        "LongTermDebt",
        "StockholdersEquity",
        "divide",
        "reported total long-term debt ÷ parent stockholders' equity",
    ),
    "free_cash_flow": (
        "NetCashProvidedByUsedInOperatingActivities",
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "subtract",
        "operating cash flow − cash payments for property, plant and equipment",
    ),
}


def fundamentals(source, metric, start, end, currency="USD"):
    first, second, operation, formula = FORMULAS[metric]
    if (metric == "free_cash_flow") != bool(start):
        raise ValueError(
            "Free cash flow requires duration dates and balance metrics require an instant"
        )
    if date.fromisoformat(end) > date.fromisoformat(source.end) or (
        start and date.fromisoformat(start) >= date.fromisoformat(end)
    ):
        raise ValueError("Requested period is outside the filing or invalid")
    concepts = [first, second]
    evidence = {}
    result = {
        "issuer": source.company,
        "cik": source.cik,
        "accession": source.accession,
        "source_url": source.official_url,
        "sha256": source.sha256,
        "origin": source.origin,
        "metric": metric,
        "formula": formula,
        "start": start,
        "end": end,
        "currency": currency,
        "scope": "consolidated non-dimensional facts",
        "operands": evidence,
    }
    values = []
    for concept in concepts:
        facts = list(find_facts(source, "us-gaap:" + concept, start, end, currency))
        evidence[concept] = [asdict(fact) for fact in facts]
        distinct = {Decimal(fact.value) for fact in facts}
        if len(distinct) != 1:
            return {
                **result,
                "status": "unavailable",
                "reason": f"{concept}: missing or conflicting fact values",
            }
        values.append(distinct.pop())
    if operation != "subtract" and values[-1] <= 0:
        return {
            **result,
            "status": "unavailable",
            "reason": "Denominator must be positive",
        }
    if (metric == "debt_to_equity" and values[0] < 0) or (
        metric == "free_cash_flow" and values[1] < 0
    ):
        return {
            **result,
            "status": "unavailable",
            "reason": "Unexpected sign for debt or cash payments",
        }
    if operation == "divide":
        value = values[0] / values[1]
    else:
        value = values[0] - values[1]
    return {
        **result,
        "status": "calculated",
        "value": str(value.quantize(Decimal(".0001"), rounding=ROUND_HALF_EVEN)),
        "unit": currency if operation == "subtract" else "ratio",
        "rounding": "4 places, half even",
    }


def compare(sources, metric, start, end, currency="USD"):
    if len(sources) != 2 or len({source.cik for source in sources}) != 2:
        raise ValueError("Cross-company comparison requires two distinct issuers")
    results = [fundamentals(source, metric, start, end, currency) for source in sources]
    status = (
        "comparable"
        if all(result["status"] == "calculated" for result in results)
        else "unavailable"
    )
    return {"status": status, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metric", choices=FORMULAS)
    parser.add_argument("indexes", nargs="+", type=Path)
    parser.add_argument("--end", required=True)
    parser.add_argument("--start", default="")
    args = parser.parse_args()
    sources = [
        Source(**json.loads(path.read_text(encoding="utf8"))["source"])
        for path in args.indexes
    ]
    result = (
        compare(sources, args.metric, args.start, args.end)
        if len(sources) != 1
        else fundamentals(sources[0], args.metric, args.start, args.end)
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
