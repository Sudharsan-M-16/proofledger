"""Three explicitly selected supplied-operand development diagnostics."""

import json
from decimal import Decimal
from pathlib import Path

from proofledger.calculator import calculate
from proofledger.evidence import Cell
from proofledger.qa import generate
from proofledger.study import save


def main():
    f = json.loads(
        Path("data/vendor/FinQA/dataset/dev.json").read_text(encoding="utf8")
    )[5]
    t = json.loads(
        Path("data/vendor/TAT-QA/dataset_raw/tatqa_dataset_dev.json").read_text(
            encoding="utf8"
        )
    )[0]
    tasks = [
        (
            f["id"],
            f["qa"]["question"],
            f["table"],
            3,
            [1, 2],
            ["2017", "2016"],
            "subtract",
            f["qa"]["exe_ans"],
        )
    ]
    for i, cols, op in [(4, [1, 2], "subtract"), (5, [2, 1], "growth")]:
        q = t["questions"][i]
        tasks.append(
            (
                q["uid"],
                q["question"],
                t["table"]["table"],
                3,
                cols,
                [t["table"]["table"][1][c] for c in cols],
                op,
                q["answer"],
            )
        )
    results = []
    for key, q, table, row, cols, years, op, ref in tasks:
        operands = [
            Cell(
                f"{key}/r{row}/c{col}",
                key,
                "supplied context",
                "",
                table[row][0],
                yr,
                "annual",
                table[row][col].strip("$ "),
                "USD",
                "millions",
                0,
                row,
                col,
            )
            for col, yr in zip(cols, years)
        ]
        calc = calculate(op, operands)
        computed = Decimal(calc["value"]) / (1000000 if calc["unit"] == "USD" else 1)
        request = {
            "question": q,
            "operation": op,
            "ordered_operands": [c.value for c in operands],
            "periods": years,
            "units": "USD millions",
            "report": "percent for growth; millions for subtraction",
        }
        reply = generate(
            json.dumps(request),
            "Calculate from the supplied operands. Return JSON with numeric result in field value.",
        )
        try:
            raw = Decimal(str(json.loads(reply["raw"])["value"]))
            correct = abs(raw - Decimal(str(ref))) <= Decimal("0.005")
        except (KeyError, ValueError, TypeError, ArithmeticError):
            correct = False
        results.append(
            dict(
                id=key,
                operation=op,
                expected=str(ref),
                calculator_value=str(computed),
                calculator_correct=abs(computed - Decimal(str(ref)))
                <= Decimal("0.005"),
                model=reply,
                model_correct=correct,
                operand_ids=[c.id for c in operands],
            )
        )
        save(Path("results/numeric-pilot.json"), results)


if __name__ == "__main__":
    main()
