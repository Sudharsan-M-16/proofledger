import json
from dataclasses import replace

import pytest

from proofledger import generation, scoring
from proofledger.dom_alignment import FilingDOM
from proofledger.evidence import APPLE
from proofledger.sourcecheck import SourceCheckFailure, check_claims
from proofledger.study import digest


def test_dom_crosses_html_blocks_and_reports_original_coordinates(tmp_path):
    content = (
        b"<html><body><h2>Annual results</h2><div>The company posted</div>"
        b"<table><tr><th>Metric</th><th>FY2024</th></tr>"
        b"<tr><td>Operating loss</td><td>($<ix:nonfraction>1,250.50</ix:nonfraction>)</td></tr>"
        b"<tr><td>Revenue</td><td>2,300</td></tr></table>"
        b"<div>All figures are in millions of dollars.</div></body></html>"
    )
    path = tmp_path / "filing.html"
    path.write_bytes(content)
    index = FilingDOM(replace(APPLE, file=str(path), sha256=digest(content)))
    quote = "Annual results The company posted Metric FY2024 Operating loss $-1250.50 Revenue 2300 All figures are in millions of dollars."
    (hit,) = index.locate(quote)
    assert hit["start"]["xpath"] == "/html/body/h2"
    assert hit["end_inclusive"]["xpath"] == "/html/body/div[2]"
    shape = index.structure(hit)
    assert shape["table_rows"] == 3 and shape["inline_xbrl_wrappers"]
    prefix = f"{index.source.accession}/{index.source.sha256[:16]}"
    overlap = index.retrievable_overlap(hit, {f"{prefix}/t0/r1", f"{prefix}/t0/r2"})
    assert len(overlap["indexed_token_overlap"]) == 2
    assert (
        sum(overlap["indexed_token_overlap"].values()) + overlap["unmapped_tokens"]
        == hit["tokens"]
    )
    assert overlap["unmapped_tokens"] > 0
    existing = {f"{prefix}/t0/r1", f"{prefix}/t0/r2"}
    supplements = {document.id for document in index.supplements(existing)}
    assert (
        index.retrievable_overlap(hit, existing | supplements)["unmapped_tokens"] == 0
    )
    assert index.locate(quote.replace("-1250.50", "1250.50")) == []
    assert index.locate(quote.replace("$", "€")) == []
    assert index.locate(quote.replace("1250.50", "1250.05")) == []


def test_dom_reports_distinct_occurrences_even_within_the_same_text_node(tmp_path):
    quote = "An unchanged sentence with enough tokens to identify a source location."
    blob = f"<p>{quote} {quote}</p>".encode()
    file = tmp_path / "filing.html"
    file.write_bytes(blob)
    source = replace(APPLE, file=str(file), sha256=digest(blob))
    results = FilingDOM(source).locate(quote)
    assert len(results) == 2 and results[0]["id"] != results[1]["id"]
    assert results[0]["start"]["xpath"] == results[1]["start"]["xpath"]
    with pytest.raises(ValueError, match="checksum"):
        FilingDOM(replace(source, sha256="bad"))


def test_unavailable_snapshot_is_explicit():
    with pytest.raises(SourceCheckFailure) as error:
        check_claims("What did Apple report?", {"claims": []}, [("AAPL", APPLE, None)])
    assert error.value.code == "source_unavailable"


def test_partial_frozen_run_cannot_export_or_score(tmp_path, monkeypatch):
    monkeypatch.setattr(generation, "OUT", tmp_path)
    monkeypatch.setattr(generation, "WORK", tmp_path)
    ids = list(map(str, range(60)))
    sample = tmp_path / "finrank-sample.json"
    sample.write_text(json.dumps({"generation": ids}))
    freeze = tmp_path / "generation-freeze.json"
    freeze.write_text(
        json.dumps(
            {
                "k": 3,
                "model_digest": "fixture",
                "sample_sha256": digest(sample.read_bytes()),
            }
        )
    )
    signature = digest(freeze.read_bytes())
    terminal = {
        "status": "abstained",
        "freeze_sha256": signature,
        "model_digest": "fixture",
    }
    rows = [
        (f"{qid}-{method}", "generation", qid, method, 3, json.dumps(terminal))
        for qid in ids
        for method in generation.VARIANTS
    ]
    with generation.database() as db:
        db.executemany("INSERT INTO trials VALUES(?,?,?,?,?,?)", rows[:-1])
    assert generation.heldout_progress()["completed"] == 479
    out = tmp_path / "review"
    with pytest.raises(ValueError, match="480"):
        generation.blind_export(out, True, "generation")
    assert not out.exists()
    out.mkdir()
    (out / "private-key.json").write_text('{"1":"0-memory"}')
    (out / "review.csv").write_text("blind_id,correct,fully_supported\n")
    with pytest.raises(ValueError, match="480"):
        scoring.score(out)
    with generation.database() as db:
        db.execute("INSERT INTO trials VALUES(?,?,?,?,?,?)", rows[-1])
    progress = generation.heldout_progress()
    assert progress["complete"] and progress["expected"] == 480
    assert progress["statuses"] == {"abstained": 480}
    monkeypatch.setattr(
        generation,
        "records",
        lambda: [{"id": qid, "question": "q", "answer": "a"} for qid in ids],
    )
    exported = tmp_path / "full-review"
    generation.blind_export(exported, True, "generation")
    generation.validate_heldout_review(exported)
    metrics = scoring.score(exported, expected_trials=480, expected_split="generation")
    assert metrics["generation/memory/3"]["n"] == 60
    assert metrics["generation/memory/3"]["grounded"] == 0
    assert metrics["generation/memory/3"]["abstention_rate"] == 1
    assert metrics["generation/memory/3"]["citation_precision"] is None
    assert metrics["generation/memory/3"]["performance"]["seconds"]["mean"] is None
    with generation.database() as db:
        db.execute(
            "UPDATE trials SET payload=? WHERE key=?",
            (json.dumps({**terminal, "freeze_sha256": "stale"}), rows[-1][0]),
        )
    with pytest.raises(ValueError, match="stale"):
        generation.heldout_progress()


def test_review_export_cannot_replace_existing_annotations(tmp_path):
    output = tmp_path / "review"
    output.mkdir()
    label = output / "review.completed.csv"
    label.write_text("user labels")
    with pytest.raises(FileExistsError, match="Preserving"):
        generation.blind_export(output)
    assert label.read_text() == "user labels"


def test_normal_generation_uses_ranked_passages_without_gold_fields(
    tmp_path, monkeypatch
):
    from io import BytesIO

    monkeypatch.setattr(generation, "OUT", tmp_path)
    monkeypatch.setattr(generation, "WORK", tmp_path)
    (tmp_path / "finrank-sample.json").write_text('{"development":["q"]}')
    (tmp_path / "retrieval-rows.json").write_text(
        '[{"id":"q","method":"bm25","top10":[1]}]'
    )
    monkeypatch.setattr(
        generation,
        "records",
        lambda: [
            {
                "id": "q",
                "question": "What did the filing say?",
                "answer": "PRIVATE-REFERENCE",
                "passages": [{"text": "PRIVATE-GOLD-PASSAGE"}],
                "hard_negatives": [{"text": "Retrieved text"}],
            }
        ],
    )
    models = {"models": [{"name": generation.MODEL, "digest": "fixture"}]}
    monkeypatch.setattr(
        generation, "urlopen", lambda *a, **kw: BytesIO(json.dumps(models).encode())
    )
    prompts = []

    def generate(prompt, system, model):
        prompts.append((prompt, system))
        return {"raw": '{"answer":"","missing":true,"claims":[]}'}

    monkeypatch.setattr(generation, "generate", generate)
    generation.generate_study("development", ["bm25", "gold"], 3)
    normal, oracle = [" ".join(pair) for pair in prompts]
    assert "Retrieved text" in normal and "PRIVATE-GOLD-PASSAGE" not in normal
    assert "PRIVATE-GOLD-PASSAGE" in oracle
    assert "PRIVATE-REFERENCE" not in normal + oracle
