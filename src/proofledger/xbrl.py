"""Conservative cross-checks against Inline XBRL facts in a pinned HTML snapshot."""

import argparse
import json
import re
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path

from lxml import html

from .evidence import Source, clean
from .study import digest

DOT_DECIMAL = {"", "ixt:numdotdecimal", "ixt:num-dot-decimal"}


@dataclass(frozen=True)
class Fact:
    id: str
    context: str
    start: str
    end: str
    value: str


def find_facts(source: Source, concept: str, start: str, end: str, currency: str):
    data = Path(source.file).read_bytes()
    if digest(data) != source.sha256:
        raise ValueError("Source checksum mismatch")
    root = html.fromstring(data)
    selected = set()
    for ctx in root.iter("xbrli:context"):
        if next(ctx.iter("xbrli:segment", "xbrli:scenario"), None) is not None:
            continue
        identifiers = [clean(el) for el in ctx.iter("xbrli:identifier")]
        starts = [clean(el) for el in ctx.iter("xbrli:startdate")]
        ends = [clean(el) for el in ctx.iter("xbrli:enddate")]
        instants = [clean(el) for el in ctx.iter("xbrli:instant")]
        expected_period = ([start], [end], []) if start else ([], [], [end])
        if identifiers == [source.cik] and (starts, ends, instants) == expected_period:
            selected.add(ctx.get("id"))
    units = {
        u.get("id")
        for u in root.iter("xbrli:unit")
        if [clean(el).upper() for el in u.iter("xbrli:measure")]
        == ["ISO4217:" + currency.upper()]
        and next(u.iter("xbrli:divide"), None) is None
    }
    for tag in root.iter("ix:nonfraction"):
        context = tag.get("contextref")
        if (
            tag.get("name", "").casefold() != concept.casefold()
            or context not in selected
            or tag.get("unitref") not in units
            or not tag.get("id")
        ):
            continue
        raw = clean(tag)
        if tag.get("format", "") not in DOT_DECIMAL or not re.fullmatch(
            r"\d+(?:,\d{3})*(?:\.\d+)?", raw
        ):
            continue
        scale = tag.get("scale", "0")
        sign = tag.get("sign", "")
        if not re.fullmatch(r"-?\d{1,2}", scale) or sign not in {"", "-"}:
            continue
        value = Decimal(sign + raw.replace(",", "")).scaleb(int(scale))
        yield Fact(tag.get("id"), context, start, end, format(value, "f"))


def check(source, concept, start, end, currency, expected=None):
    facts = list(find_facts(source, concept, start, end, currency))
    values = {Decimal(f.value) for f in facts}
    status = (
        "missing" if not values else "conflicting" if len(values) > 1 else "located"
    )
    if status == "located" and expected is not None:
        status = "matched" if Decimal(expected) in values else "mismatch"
    return {
        "accession": source.accession,
        "sha256": source.sha256,
        "origin": source.origin,
        "concept": concept,
        "currency": currency,
        "expected": expected,
        "status": status,
        "facts": [asdict(f) for f in facts],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("index", type=Path)
    p.add_argument("concept")
    p.add_argument("--start", default="")
    p.add_argument("--end", required=True)
    p.add_argument("--currency", default="USD")
    p.add_argument("--expected")
    args = p.parse_args()
    source = Source(**json.loads(args.index.read_text(encoding="utf8"))["source"])
    print(
        json.dumps(
            check(
                source, args.concept, args.start, args.end, args.currency, args.expected
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
