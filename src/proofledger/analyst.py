"""Source-bound period comparisons outside the benchmark runner."""

import argparse
import json
from dataclasses import asdict

from .calculator import calculate, magnitude
from .evidence import APPLE, parse

STATEMENT = "CONSOLIDATED STATEMENTS OF OPERATIONS"
ROWS = {
    "services_sales": ("Net sales", "Services"),
    "services_cost": ("Cost of sales", "Services"),
    "total_sales": ("Net sales", "Total net sales"),
    "total_cost": ("Cost of sales", "Total cost of sales"),
    "operating_income": (None, "Operating income"),
    "net_income": (None, "Net income"),
}


def comparison(source, years):
    years = sorted(set(years))
    if not 1 <= len(years) <= 10 or any(not 1900 <= year <= 2100 for year in years):
        raise ValueError("Select one to ten fiscal years between 1900 and 2100")
    cells = [
        cell
        for doc in parse(source)
        for cell in doc.cells
        if cell.statement == STATEMENT and cell.duration == "Years ended"
    ]
    periods, sales = {}, []

    def metric(operation, formula, *operands):
        if any(cell is None for cell in operands):
            return {
                "status": "unavailable",
                "reason": "Missing or ambiguous source cell",
                "formula": formula,
            }
        if (
            operation != "growth"
            and len({(cell.table, cell.period, cell.duration) for cell in operands})
            != 1
        ):
            return {
                "status": "unavailable",
                "reason": "Operands do not share a statement and reporting period",
                "formula": formula,
            }
        if operation in {"margin", "growth"}:
            denominator = operands[0] if operation == "growth" else operands[1]
            if magnitude(denominator) <= 0:
                return {
                    "status": "unavailable",
                    "reason": "Nonpositive denominator",
                    "formula": formula,
                }
        return {
            **calculate(operation, operands),
            "status": "calculated",
            "formula": formula,
        }

    for year in years:
        year_cells = [
            c
            for c in cells
            if c.period.endswith(str(year)) and c.currency == "USD" and c.scale
        ]
        found = {}
        for key, (group, row) in ROWS.items():
            matches = [
                c
                for c in year_cells
                if c.row == row and (group is None or c.group == group)
            ]
            found[key] = matches[0] if len(matches) == 1 else None
        revenue = found["services_sales"]
        sales.append(revenue)
        total = found["total_sales"]
        gross_profit = metric(
            "subtract", "total sales − total cost of sales", total, found["total_cost"]
        )
        reported_gross_profit = (
            [
                c
                for c in year_cells
                if c.table == total.table
                and c.period == total.period
                and c.row == "Gross margin"
            ]
            if total
            else []
        )
        gross = reported_gross_profit[0] if len(reported_gross_profit) == 1 else None
        if (
            gross
            and gross_profit["status"] == "calculated"
            and magnitude(gross) != magnitude(total) - magnitude(found["total_cost"])
        ):
            gross = None
        periods[year] = {
            "inputs": {
                key: asdict(cell) if cell else None for key, cell in found.items()
            },
            "gross_profit": gross_profit,
            "gross_margin": metric(
                "margin", "reported gross profit ÷ total sales × 100", gross, total
            ),
            "operating_margin": metric(
                "margin",
                "operating income ÷ total sales × 100",
                found["operating_income"],
                total,
            ),
            "net_margin": metric(
                "margin", "net income ÷ total sales × 100", found["net_income"], total
            ),
        }
    growth = {
        f"{a}–{b}": metric(
            "growth",
            "(later Services sales − earlier Services sales) ÷ earlier Services sales × 100",
            sales[i],
            sales[i + 1],
        )
        for i, (a, b) in enumerate(zip(years, years[1:]))
    }
    provenance = asdict(source)
    provenance.pop("file")
    return {
        "source": provenance,
        "integrity": "snapshot_sha256_checked",
        "annual_periods": periods,
        "services_growth": growth,
        "services_operating_income": {
            "status": "unavailable",
            "reason": "The supported statement provides consolidated operating income.",
        },
    }


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("years", nargs="+", type=int)
    args = command.parse_args()
    print(json.dumps(comparison(APPLE, args.years), indent=2))


if __name__ == "__main__":
    main()
