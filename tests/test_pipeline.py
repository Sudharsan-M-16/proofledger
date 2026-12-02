import json
from dataclasses import replace
from pathlib import Path

import pytest

from proofledger.calculator import calculate, magnitude
from proofledger.diagnostics import run
from proofledger.evidence import Source, parse
from proofledger.mapping import align
from proofledger.qa import respond
from proofledger.study import metrics, sample

SOURCE = Source(**json.loads(Path("fixtures/source.json").read_text()))


@pytest.fixture
def docs():
    return parse(SOURCE)


def test_cells_preserve_position_and_period(docs):
    cells = [c for d in docs for c in d.cells]
    c = next(x for x in cells if x.value == "96,169")
    assert (c.period, c.group, c.row, c.scale) == (
        "September 28, 2024",
        "Net sales",
        "Services",
        "millions",
    )
    assert [x.id for x in cells] == [x.id for d in parse(SOURCE) for x in d.cells]
    assert len(set(x.id for x in cells)) == len(cells)
    assert c.duration == "Years ended"


def test_source_change_rejected(tmp_path):
    path = tmp_path / "copy.html"
    path.write_bytes(Path(SOURCE.file).read_bytes() + b" ")
    with pytest.raises(ValueError, match="checksum"):
        parse(replace(SOURCE, file=str(path)))


@pytest.mark.parametrize(
    "value,scale,expected",
    [
        ("(1,200)", "thousands", -1200000),
        ("2", "billions", 2000000000),
        ("0", "units", 0),
    ],
)
def test_normalization(docs, value, scale, expected):
    c = next(c for d in docs for c in d.cells)
    assert magnitude(replace(c, value=value, scale=scale)) == expected


def test_calc_failures(docs):
    c = next(c for d in docs for c in d.cells)
    for b, op in [
        (replace(c, value="0"), "divide"),
        (replace(c, currency="EUR"), "add"),
        (replace(c, company="Other"), "add"),
        (replace(c, period="1990"), "margin"),
        (replace(c, row="Other"), "growth"),
    ]:
        with pytest.raises(ValueError):
            calculate(op, [c, b])
    with pytest.raises(ValueError):
        calculate("lookup", [])
    a = replace(c, currency="%", scale="units", value="4")
    assert calculate("points", [a, replace(a, value="5")])["value"] == "1.00"


def test_end_to_end(docs):
    r = respond(
        SOURCE,
        docs,
        "What was Apple's Services net sales growth from FY2023 to FY2024?",
        10,
        "rules",
    )
    assert r["answer"] == "12.87 %"
    assert len(r["claims"][0]["citations"]) == 2
    assert (
        respond(
            SOURCE, docs, "What were Apple's Q4 FY2024 Services net sales?", 3, "rules"
        )["status"]
        == "abstained"
    )


def test_malformed_then_valid(docs, monkeypatch):
    from proofledger import qa

    replies = iter(["garbage", "{}"])
    monkeypatch.setattr(qa, "generate", lambda *a: {"raw": next(replies)})
    result = respond(SOURCE, docs, "What were Apple's FY2024 Services net sales?")
    assert result["status"] == "abstained" and len(result["attempts"]) == 2


def test_verification_stress_and_replay():
    r = run(SOURCE)
    assert all(f["independent"] for k, f in r["challenges"].items() if k != "clean")
    assert r["challenges"]["clean"]["independent"] is None
    assert not r["graph"]["previous"]["recomputed"]


def test_partial_recall_and_sampling():
    m = metrics([0, 4, 2, 3, 1], {1, 4})
    assert m["recall@3"] == 0.5 and m["hit@3"] == 1 and m["complete@3"] == 0
    rows = [
        dict(id=str(i), reasoning_type="numeric", passage_type="single")
        for i in range(70)
    ]
    assert sample(rows, 60) == sample(rows[::-1], 60)


def test_mapping(docs):
    assert align(docs[-1].text, docs)["status"] == "mapped"
    assert align(docs[-1].text, [docs[-1], docs[-1]])["status"] == "ambiguous"


def test_rowspan_does_not_shift_quarterly_versus_year_to_date_columns(tmp_path):
    from proofledger.study import digest

    data = b"""
        <table><thead>
          <tr><th rowspan="2">Metric</th><th>Three months ended</th><th>Six months ended</th></tr>
          <tr><th>June 30, 2024</th><th>June 30, 2024</th></tr>
        </thead><tbody>
          <tr><td>Revenue</td><td>20</td><td>35</td></tr>
        </tbody></table>
    """
    path = tmp_path / "quarter.html"
    path.write_bytes(data)
    sources = parse(replace(SOURCE, file=str(path), sha256=digest(data), form="10-Q"))
    cells = sources[0].cells
    assert [(c.col, c.duration, c.value) for c in cells] == [
        (1, "Three months ended", "20"),
        (2, "Six months ended", "35"),
    ]
    assert {c.period for c in cells} == {"June 30, 2024"}
