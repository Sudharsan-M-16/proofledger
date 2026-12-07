"""Exact normalized span locations in the original filing DOM."""

import re
from array import array
from bisect import bisect_right
from functools import cached_property
from pathlib import Path

from lxml import html

from .alignment import SURFACE, normalize_unicode, tokens
from .evidence import PROSE_XPATH, TABLE_ROW_XPATH, Document, Source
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

    @cached_property
    def structured_nodes(self):
        prefix = f"{self.source.accession}/{self.source.sha256[:16]}"
        nodes = {
            node: f"{prefix}/p{i}"
            for i, node in enumerate(self.root.xpath(PROSE_XPATH))
        }
        for table_number, table in enumerate(self.root.xpath("//table")):
            nodes.update(
                {
                    row: f"{prefix}/t{table_number}/r{i}"
                    for i, row in enumerate(table.xpath(TABLE_ROW_XPATH))
                }
            )
        return nodes

    def retrievable_overlap(self, location, indexed_ids):
        """Count overlapping indexed blocks and tokens without an indexed owner."""
        prefix, _, span = location["id"].rpartition("/dom/")
        if prefix != f"{self.source.accession}/{self.source.sha256[:16]}":
            raise ValueError("Locator belongs to a different source snapshot")
        start, stop = map(int, span.split("-"))
        if not 0 <= start < stop <= len(self.starts):
            raise ValueError("Invalid source token range")
        covered, unmapped = {}, 0
        for position in range(start, stop):
            first = bisect_right(self.node_starts, self.starts[position]) - 1
            last = bisect_right(self.node_starts, self.ends[position] - 1) - 1
            owners = []
            for node in self.nodes[first : last + 1]:
                parent = node.getparent()
                if node.is_tail:
                    parent = parent.getparent()
                owner = next(
                    (
                        self.structured_nodes[el]
                        for el in (parent, *parent.iterancestors())
                        if el in self.structured_nodes
                    ),
                    None,
                )
                supplement = self.supplement_id(node)
                owners.append(owner if owner in indexed_ids else supplement)
            if owners[0] in indexed_ids and len(set(owners)) == 1:
                owner = owners[0]
                covered[owner] = covered.get(owner, 0) + 1
            else:
                unmapped += 1
        return {
            "indexed_token_overlap": covered,
            "unmapped_tokens": unmapped,
            "total_tokens": stop - start,
        }

    def supplement_id(self, node):
        tree = self.root.getroottree()
        path = tree.getpath(node.getparent())
        slot = "tail" if node.is_tail else "text"
        identity = digest(f"{path}:{slot}".encode())[:24]
        return f"{self.source.accession}/{self.source.sha256[:16]}/fragment/{identity}"

    def supplements(self, indexed_ids):
        """Recover visible text omitted from the structured retrieval index."""
        for node in self.nodes:
            parent = node.getparent()
            owner_parent = parent.getparent() if node.is_tail else parent
            ancestors = [owner_parent, *owner_parent.iterancestors()]
            if any(
                el.tag in {"ix:hidden", "ix:header", "head"}
                or el.get("hidden") is not None
                or re.search(r"display\s*:\s*none", el.get("style", ""), re.I)
                for el in ancestors
            ):
                continue
            text = str(node).strip()
            owner = next(
                (
                    self.structured_nodes[el]
                    for el in ancestors
                    if el in self.structured_nodes
                ),
                None,
            )
            if tokens(text) and owner not in indexed_ids:
                yield Document(self.supplement_id(node), text, [], text)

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
