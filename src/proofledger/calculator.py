"""Financial operations with evidence-linked operands and explicit result units."""

from decimal import Decimal, ROUND_HALF_EVEN
from dataclasses import asdict

SCALES = {"units": 1, "thousands": 1000, "millions": 1000000, "billions": 1000000000}


def magnitude(cell):
    raw = cell.value.replace(",", "").replace("−", "-").rstrip("%")
    if raw.startswith("(") and raw.endswith(")"):
        raw = "-" + raw[1:-1]
    if not cell.id or cell.scale not in SCALES or not cell.currency:
        raise ValueError("Missing source or unknown unit")
    value = Decimal(raw)
    if not value.is_finite():
        raise ValueError("Nonfinite operand")
    return value * SCALES[cell.scale]


def calculate(operation, operands, places=2):
    size = 1 if operation == "lookup" else 2
    if len(operands) != size or not 0 <= places <= 12:
        raise ValueError("Invalid operand count or precision")
    if (
        len({c.company for c in operands}) != 1
        or len({c.currency for c in operands}) != 1
    ):
        raise ValueError("Incompatible entities or units")
    nums = [magnitude(c) for c in operands]
    unit = operands[0].currency
    a = nums[0]
    b = nums[-1]
    if operation in {"growth", "points"} and (operands[0].group, operands[0].row) != (
        operands[1].group,
        operands[1].row,
    ):
        raise ValueError("Period comparison requires the same metric")
    if operation in {"margin", "ratio"} and operands[0].period != operands[1].period:
        raise ValueError("Mismatched periods")
    if operation == "lookup":
        result = a
    elif operation == "add":
        result = a + b
    elif operation == "subtract":
        result = a - b
    elif operation == "multiply":
        result, unit = a * b, unit + "²"
    elif operation == "points" and unit == "%":
        result, unit = b - a, "percentage points"
    elif operation in {"divide", "ratio", "margin", "growth"}:
        denominator = a if operation == "growth" else b
        if not denominator:
            raise ValueError("Zero denominator")
        if operation == "growth":
            result, unit = (b - a) / a * 100, "%"
        elif operation == "margin":
            result, unit = a / b * 100, "%"
        else:
            result, unit = a / b, "ratio"
    else:
        raise ValueError("Unsupported operation or unit")
    rounded = result.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)
    return {
        "operation": operation,
        "operands": [asdict(c) for c in operands],
        "normalized": [str(n) for n in nums],
        "value": str(rounded),
        "unit": unit,
        "rounding": {"places": places, "mode": "half_even"},
    }
