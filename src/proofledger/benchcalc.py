"""Evidence-bound tools for benchmark QA. Text entailment needs human scoring."""

import re

from .calculator import calculate
from .evidence import Cell

NUMBER = re.compile(
    r"(?<![\w.,−+(\-])(?:\(\s*\$?\s*\d+(?:,\d{3})*(?:\.\d+)?%?\s*\)"
    r"|[+−-]?\$?\d+(?:,\d{3})*(?:\.\d+)?%?)(?!\w|[.,]\d)"
)


def numeric_tokens(text):
    return [match.group() for match in NUMBER.finditer(text)]


def numeric_surface(value):
    return re.sub(r"[\s$]", "", value).replace("−", "-")


def claim_support(claim):
    if "support" in claim:
        support = [
            (str(entry["citation"]), entry["quote"]) for entry in claim["support"]
        ]
        if {citation for citation, _ in support} != set(map(str, claim["citations"])):
            raise ValueError("Claim citations and support differ")
        return support
    return [(str(key), claim.get("quote")) for key in claim["citations"]]


INSTRUCTION = (
    " Include calculation=null for a direct answer or {operation,operands:[{citation,"
    "quote,value,company,metric,period,currency,scale}]} for arithmetic. "
    "Copy each quote and numeric value from its excerpt. Use currency USD, EUR or %; "
    "scale units, thousands, millions or billions. A calculation uses two operands "
    "(growth in chronological order). Cite excerpt IDs as strings. For qualitative "
    "claims include a verbatim support quote in each claim. Never assume missing facts."
)


def apply_tools(output, shown, verification):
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
                or numeric_surface(value)
                not in map(numeric_surface, numeric_tokens(quote))
            ):
                raise ValueError("Operand missing from cited excerpt")
            if not all(
                isinstance(x.get(f), str) and x[f].strip()
                for f in ("company", "metric", "period", "currency", "scale")
            ):
                raise ValueError("Missing operand metadata")
            if ("%" in value and (x["currency"] != "%" or x["scale"] != "units")) or (
                "$" in value and x["currency"] in {"EUR", "%"}
            ):
                raise ValueError("Operand unit conflicts with the printed symbol")
            operands.append(
                Cell(
                    f"{key}/span{sources[key].index(quote)}",
                    x["company"],
                    "benchmark",
                    "",
                    x["metric"],
                    x["period"],
                    "",
                    numeric_surface(value),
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
            support = claim_support(c)
            if not support or any(
                not isinstance(quote, str)
                or not quote.strip()
                or quote not in sources.get(key, "")
                for key, quote in support
            ):
                raise ValueError("Claim quote missing from cited excerpt")
    return answer
