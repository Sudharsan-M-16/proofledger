"""Replay controlled release checks using pinned development inputs."""

import json
from dataclasses import replace
from pathlib import Path

from proofledger.analyst import comparison
from proofledger.dom_alignment import FilingDOM
from proofledger.evidence import APPLE, load_index, parse
from proofledger.qa import intent, matches, verify
from proofledger.study import save
from proofledger.xbrl import check


def main():
    out = Path("results")
    audit = json.loads(
        (out / "pre-evaluation-alignment.json").read_text(encoding="utf8")
    )
    overlaps = []
    for row in audit["rows"]:
        if row["status"] != "unique_dom":
            continue
        location = row["hits"][0]
        source, docs = load_index(Path("data/work") / f"{location['accession']}.json")
        overlaps.append(
            {
                "assignment": row["assignment"],
                "location": location["id"],
                **FilingDOM(source).retrievable_overlap(
                    location, {doc.id for doc in docs}
                ),
            }
        )
    save(out / "dom-retrieval-overlap.json", overlaps)
    save(out / "analyst-apple.json", comparison(APPLE, [2023, 2024]))

    lookup = intent("What were Apple's FY2024 Services net sales?")
    growth = intent("What was Apple's Services net sales growth from FY2023 to FY2024?")
    cells = {c.id: c for doc in parse(APPLE) for c in doc.cells}
    new = next(c for c in cells.values() if matches(c, lookup, "2024"))
    old = next(c for c in cells.values() if matches(c, lookup, "2023"))
    wrong = next(
        c
        for c in cells.values()
        if c.table == new.table
        and c.period == new.period
        and c.row == "Services"
        and c.group == "Cost of sales"
    )
    cases = [
        ("clean_lookup", False, lookup, "lookup", [new]),
        ("clean_growth", False, growth, "growth", [old, new]),
        ("changed_sign", True, lookup, "lookup", [replace(new, value="-" + new.value)]),
        ("changed_value", True, lookup, "lookup", [replace(new, value="1")]),
        ("changed_scale", True, lookup, "lookup", [replace(new, scale="billions")]),
        ("wrong_currency", True, lookup, "lookup", [replace(new, currency="EUR")]),
        (
            "wrong_issuer",
            True,
            lookup,
            "lookup",
            [replace(new, company="Devon Energy Corporation")],
        ),
        ("invented_id", True, lookup, "lookup", [replace(new, id="invented")]),
        ("wrong_period", True, lookup, "lookup", [old]),
        ("wrong_metric", True, lookup, "lookup", [wrong]),
        ("missing_operand", True, growth, "growth", [new]),
        ("reversed_operands", True, growth, "growth", [new, old]),
        ("wrong_formula", True, growth, "subtract", [old, new]),
    ]
    stress = []
    for name, corrupted, target, operation, operands in cases:
        stress.append(
            {
                "case": name,
                "corrupted": corrupted,
                "excerpt": verify(
                    target, operation, operands, {c.id: c for c in operands}
                ),
                "source": verify(target, operation, operands, cells),
            }
        )

    xbrl = []
    examples = [
        ("0000950170-25-022844", "2891000000"),
        ("0000858470-25-000075", "1121000000"),
    ]
    for accession, expected in examples:
        source, _ = load_index(Path("data/work") / f"{accession}.json")
        args = (source, "us-gaap:NetIncomeLoss")
        for label, start, end, currency, value in [
            ("annual", "2024-01-01", "2024-12-31", "USD", expected),
            ("wrong_unit", "2024-01-01", "2024-12-31", "EUR", expected),
            ("wrong_period", "2024-01-02", "2024-12-31", "USD", expected),
            ("wrong_scale", "2024-01-01", "2024-12-31", "USD", expected + "000"),
        ]:
            xbrl.append({"case": label, **check(*args, start, end, currency, value)})
    save(out / "release-diagnostics.json", {"stress": stress, "xbrl": xbrl})


if __name__ == "__main__":
    main()
