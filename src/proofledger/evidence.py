"""Locate passages, rows and financial cells in immutable HTML snapshots."""

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from lxml import html

from .filing import ACCESSION, MIRROR_URL, SEC_URL, SHA256

NUMBER = re.compile(r"^\(?[-−+]?\d[\d,]*(?:\.\d+)?\)?%?$")
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
SPACE = re.compile(r"\s+")
PROSE_XPATH = "//p[not(ancestor::table)] | //div[not(div or table or ancestor::table)]"
TABLE_ROW_XPATH = "./tr|./tbody/tr|./thead/tr|./tfoot/tr"


def clean(node):
    return SPACE.sub(" ", " ".join(node.itertext())).strip()


def table_rows(table):
    """Return physical row numbers with their logical column positions."""
    occupied_until = {}
    for row, tr in enumerate(table.xpath(TABLE_ROW_XPATH)):
        fields = []
        col = 0
        for cell in tr.xpath("./td|./th"):
            width = max(int(cell.get("colspan", "1")), 1)
            height = max(int(cell.get("rowspan", "1")), 1)
            while any(occupied_until.get(i, 0) > row for i in range(col, col + width)):
                col += 1
            if height > 1:
                occupied_until.update(
                    dict.fromkeys(range(col, col + width), row + height)
                )
            value = clean(cell)
            if value:
                fields.append((col, width, value))
            col += width
        yield row, fields


@dataclass(frozen=True)
class Source:
    company: str
    cik: str
    accession: str
    form: str
    end: str
    file: str
    sha256: str
    origin: str
    filed_on: str = ""
    official_url: str = ""
    download_url: str = ""
    acquired_on: str = ""
    provenance_limitations: str = ""


APPLE = Source(
    "Apple Inc.",
    "0000320193",
    ACCESSION,
    "10-K",
    "2024-09-28",
    "data/raw/aapl-20240928.html",
    SHA256,
    "pinned filing mirror",
    "2024-11-01",
    SEC_URL,
    MIRROR_URL,
)


@dataclass(frozen=True)
class Cell:
    id: str
    company: str
    statement: str
    group: str
    row: str
    period: str
    duration: str
    value: str
    currency: str
    scale: str
    table: int
    tr: int
    col: int


@dataclass
class Document:
    id: str
    text: str
    cells: list[Cell]
    raw_text: str = ""


def parse(source: Source):
    data = Path(source.file).read_bytes()
    if hashlib.sha256(data).hexdigest() != source.sha256:
        raise ValueError("Source checksum mismatch")
    root = html.fromstring(data)
    prefix = source.accession + "/" + source.sha256[:16]
    docs = []
    for n, node in enumerate(root.xpath(PROSE_XPATH)):
        text = clean(node)
        if len(text) >= 70:
            docs.append(Document(f"{prefix}/p{n}", text, []))
    for ti, table in enumerate(root.xpath("//table")):
        prior = table.xpath(
            "preceding::div[not(div or table or ancestor::table)][position()<=8]"
        )
        context = [clean(node) for node in prior if clean(node)]
        statement = next(
            (s for s in reversed(context) if s.isupper() and len(s) > 12), ""
        )
        unit = next(
            (
                s
                for s in reversed(context)
                if re.search(r"\bin (millions|billions|thousands)\b", s, re.I)
            ),
            "",
        )
        scale_match = re.search(r"\bin (millions|billions|thousands)\b", unit, re.I)
        scale = scale_match[1].lower() if scale_match else ""
        headers = {}
        durations = {}
        group = ""
        has_dollar = "$" in clean(table)
        for ri, fields in table_rows(table):
            if not fields:
                continue
            period_fields = fields
            if fields[0][2].casefold() in {"date", "period", "year", "metric"}:
                period_fields = fields[1:]
            if period_fields and all(
                re.search(r"\b(?:years?|months?|quarters?|weeks?) ended\b", v, re.I)
                for _, _, v in period_fields
            ):
                for c, w, v in period_fields:
                    durations.update(dict.fromkeys(range(c, c + w), v))
                continue
            if period_fields and all(
                YEAR.search(v) and len(v) < 45 for _, _, v in period_fields
            ):
                for c, w, v in period_fields:
                    headers.update(dict.fromkeys(range(c, c + w), v))
                continue
            rid = f"{prefix}/t{ti}/r{ri}"
            label = fields[0][2]
            if len(fields) == 1 and label.endswith(":"):
                group = label.rstrip(":")
                continue
            cells = []
            for c, w, v in fields[1:]:
                raw = v.replace("$", "").strip()
                if not NUMBER.fullmatch(raw) or c not in headers:
                    continue
                per_share = "per share" in (group + " " + label).lower()
                shares = "shares" in (group + " " + label).lower()
                financial_scale = "units" if per_share else scale
                currency = (
                    "%"
                    if raw.endswith("%")
                    else (
                        "USD"
                        if has_dollar and source.cik == "0000320193" and not shares
                        else ""
                    )
                )
                if raw.endswith("%"):
                    financial_scale = "units"
                cells.append(
                    Cell(
                        f"{rid}/c{c}",
                        source.company,
                        statement,
                        group,
                        label,
                        headers[c],
                        durations.get(c, ""),
                        raw,
                        currency,
                        financial_scale,
                        ti,
                        ri,
                        c,
                    )
                )
            details = " | ".join(
                f"{x.period} {x.duration}: {x.value} {x.currency} {x.scale}"
                for x in cells
            )
            original = " | ".join(v for _, _, v in fields)
            docs.append(
                Document(
                    rid,
                    " | ".join(
                        filter(
                            None, [source.company, statement, group, original, details]
                        )
                    ),
                    cells,
                    original,
                )
            )
    return docs


def write_index(source, path):
    docs = parse(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            {"source": asdict(source), "documents": [asdict(d) for d in docs]},
            ensure_ascii=False,
        ),
        encoding="utf8",
    )
    tmp.replace(path)
    return docs


def load_index(path):
    obj = json.loads(path.read_text(encoding="utf8"))
    return Source(**obj["source"]), [
        Document(
            d["id"], d["text"], [Cell(**c) for c in d["cells"]], d.get("raw_text", "")
        )
        for d in obj["documents"]
    ]
