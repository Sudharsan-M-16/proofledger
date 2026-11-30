"""Evidence-bound tools for benchmark QA. Text entailment needs human scoring."""

from .calculator import calculate
from .evidence import Cell

INSTRUCTION = (
    " Include calculation=null for a direct answer or {operation,operands:[{citation,"
    "quote,value,company,metric,period,currency,scale}]} for arithmetic. "
    "Copy each quote and numeric value from its excerpt. Use currency USD, EUR or %; "
    "scale units, thousands, millions or billions. A calculation uses two operands "
    "(growth in chronological order). Cite excerpt IDs as strings. For qualitative "
    "claims include a verbatim support quote in each claim. Never assume missing facts."
)


def apply_tools(output, shown, verification):
    import re

    answer = dict(output)
    sources = dict(shown)
    calc = output.get("calculation")
    if calc is not None:
        if not isinstance(calc, dict) or not isinstance(calc.get("operands"), list):
            raise ValueError("Invalid calculation schema")
        operands = []
        for i, x in enumerate(calc["operands"]):
            if not isinstance(x, dict):
                raise ValueError("Invalid operand")
            key, quote, value = str(x["citation"]), x["quote"], str(x["value"])
            if (
                not isinstance(quote, str)
                or not quote.strip()
                or quote not in sources.get(key, "")
                or not re.search(
                    r"(?<![\d.,])" + re.escape(value) + r"(?![\d.,])", quote
                )
            ):
                raise ValueError("Operand missing from cited excerpt")
            if not all(
                isinstance(x.get(f), str) and x[f].strip()
                for f in ("company", "metric", "period", "currency", "scale")
            ):
                raise ValueError("Missing operand metadata")
            operands.append(
                Cell(
                    f"{key}/span{sources[key].index(quote)}",
                    x["company"],
                    "benchmark",
                    "",
                    x["metric"],
                    x["period"],
                    "",
                    value,
                    x["currency"],
                    x["scale"],
                    -1,
                    i,
                    -1,
                )
            )
        trace = calculate(calc["operation"], operands)
        answer["computed"] = trace
        answer["model_answer"] = answer["answer"]
        answer["answer"] = trace["value"] + " " + trace["unit"]
    if verification and not answer["missing"]:
        if not answer["claims"]:
            raise ValueError("No supported claims")
        for c in answer["claims"]:
            quote = c.get("quote")
            if (
                not quote
                or not c["citations"]
                or any(quote not in sources.get(str(key), "") for key in c["citations"])
            ):
                raise ValueError("Claim quote missing from cited excerpt")
    return answer
