"""Controlled verification challenges and hypothetical dependency replay."""

from dataclasses import replace
from pathlib import Path
from .calculator import calculate
from .evidence import APPLE, parse
from .qa import intent, matches, verify
from .study import save


def run(source=APPLE):
    cells = {c.id: c for d in parse(source) for c in d.cells}
    target = intent("What were Apple's FY2024 Services net sales?")
    current = next(c for c in cells.values() if matches(c, target, "2024"))
    previous = next(c for c in cells.values() if matches(c, target, "2023"))
    wrong = next(
        c
        for c in cells.values()
        if c.table == current.table
        and c.group == "Cost of sales"
        and c.period == current.period
        and c.row == "Services"
    )
    challenges = {
        "clean": current,
        "wrong_period": previous,
        "wrong_metric": wrong,
        "wrong_unit": replace(current, scale="billions"),
        "altered_value": replace(current, value="96,168"),
        "wrong_company": replace(current, company="Synthetic Corp"),
        "fabricated": replace(current, id="unknown"),
    }
    findings = {
        name: {
            mode: verify(target, "lookup", [c], store)
            for mode, store in [("excerpt", {c.id: c}), ("independent", cells)]
        }
        for name, c in challenges.items()
    }
    operations = {
        "growth": ("growth", [previous, current]),
        "current": ("lookup", [current]),
        "previous": ("lookup", [previous]),
    }
    variant = replace(current, id="hypothetical/" + current.id, value="96,170")
    graph = {}
    for name, (op, operands) in operations.items():
        before = calculate(op, operands, 4)
        affected = any(c.id == current.id for c in operands)
        after = (
            calculate(op, [variant if c.id == current.id else c for c in operands], 4)
            if affected
            else before
        )
        graph[name] = {
            "dependency_ids": [c.id for c in operands],
            "original": before["value"],
            "hypothetical": after["value"],
            "recomputed": affected,
            "unit": after["unit"],
        }
    return {
        "source_sha256": source.sha256,
        "challenges": findings,
        "hypothetical_cell": variant.id,
        "scenario": "Synthetic increase of one USD million; original filing is immutable.",
        "graph": graph,
    }


if __name__ == "__main__":
    save(Path("results/stress.json"), run())
