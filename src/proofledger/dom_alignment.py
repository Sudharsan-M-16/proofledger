"""Exact normalized span locations in the original filing DOM."""

import re
from array import array
from bisect import bisect_right
from pathlib import Path

from lxml import html

from .alignment import SURFACE, normalize_unicode, tokens
from .evidence import Source
from .study import digest

POSITIONED = re.compile(
    r"\(\s*(?P<accounting_currency>[$€£]?)\s*(?P<accounting_number>\d[\d,.]*%?)\s*\)"
    r"|(?P<sign>[+-])\s*(?P<currency>[$€£])\s*(?P<number>\d+(?:,\d{3})*(?:\.\d+)?%?)"
    rf"|{SURFACE.pattern}",
    re.UNICODE,
)


def positioned(text):
    for match in POSITIONED.finditer(text):
        start, end = match.span()
        if match["accounting_number"] is not None:
            currency, number = match.group("accounting_currency", "accounting_number")
            if currency:
                yield currency, start, end
            yield "-" + number.replace(",", ""), start, end
        elif match["sign"] is not None:
            sign, currency, number = match.group("sign", "currency", "number")
            yield currency, start, end
            yield sign + number.replace(",", ""), start, end
        else:
            yield match.group().replace(",", ""), start, end


class FilingDOM:
    """Index text nodes in document order while retaining normalized offsets in each node."""

    def __init__(self, source: Source):
        data = Path(source.file).read_bytes()
        if digest(data) != source.sha256:
            raise ValueError("Source checksum mismatch")
        self.source = source
        self.root = html.fromstring(data)
        self.nodes = self.root.xpath(
            ".//text()[not(ancestor::script or ancestor::style)]"
        )
        self.node_starts = array("I")
        parts = []
        position = 0
        for node in self.nodes:
            self.node_starts.append(position)
            piece = normalize_unicode(str(node))
            parts.append(piece)
            position += len(piece) + 1
        self.surface = " ".join(parts)
        self.starts = array("I")
        self.ends = array("I")
        self.boundaries = array("I")
        values = []
        position = 0
        for value, start, end in positioned(self.surface):
            self.starts.append(start)
            self.ends.append(end)
            self.boundaries.append(position)
            values.append(value)
            position += len(value) + 1
        self.text = " " + " ".join(values) + " "

    def coordinate(self, offset):
        index = bisect_right(self.node_starts, offset) - 1
        node = self.nodes[index]
        return {
            "xpath": self.root.getroottree().getpath(node.getparent()),
            "slot": "tail" if node.is_tail else "text",
            "normalized_offset": offset - self.node_starts[index],
        }

    def locate(self, quote):
        needle = tokens(quote)
        if len(needle) < 8:
            return []
        pattern = " " + " ".join(needle) + " "
        found = []
        offset = self.text.find(pattern)
        while offset >= 0:
            first = bisect_right(self.boundaries, offset) - 1
            last = first + len(needle) - 1
            start, end = self.starts[first], self.ends[last]
            accession, sha = self.source.accession, self.source.sha256
            found.append(
                {
                    "id": f"{accession}/{sha[:16]}/dom/{first}-{last + 1}",
                    "tokens": len(needle),
                    "start": self.coordinate(start),
                    "end_inclusive": self.coordinate(end - 1),
                }
            )
            # Searching from the next character also preserves adjacent and overlapping occurrences.
            offset = self.text.find(pattern, offset + 1)
        return found

    def text_at(self, location):
        start, stop = map(int, location["id"].rsplit("/", 1)[1].split("-"))
        return self.surface[self.starts[start] : self.ends[stop - 1]]

    def structure(self, location):
        start, stop = map(int, location["id"].rsplit("/", 1)[1].split("-"))
        first = bisect_right(self.node_starts, self.starts[start]) - 1
        last = bisect_right(self.node_starts, self.ends[stop - 1] - 1) - 1
        rows, cells, blocks, headings = set(), set(), set(), set()
        wrapped = False
        for node in self.nodes[first : last + 1]:
            parent = node.getparent()
            ancestors = [parent, *parent.iterancestors()]
            for el in ancestors:
                if el.tag == "tr":
                    rows.add(el)
                if el.tag in {"td", "th"}:
                    cells.add(el)
                if el.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                    headings.add(el)
                if el.tag.startswith("ix:"):
                    wrapped = True
            block = next(
                (el for el in ancestors if el.tag in {"p", "div", "li", "tr"}), None
            )
            if block is not None:
                blocks.add(block)
        return {
            "text_nodes": last - first + 1,
            "structural_blocks": len(blocks),
            "table_rows": len(rows),
            "table_cells": len(cells),
            "heading_elements": len(headings),
            "inline_xbrl_wrappers": wrapped,
        }
