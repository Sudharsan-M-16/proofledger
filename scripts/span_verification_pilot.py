"""Run a resumable development comparison on the original calculator excerpts."""

import json
import time
from collections import Counter
from contextlib import closing
from urllib.request import urlopen

from proofledger.generation import database
from proofledger.qa import MODEL, generate
from proofledger.sourcecheck import check_claims, inventory
from proofledger.spans import (
    INSTRUCTION,
    evidence_spans,
    evaluate_proposal,
    response_schema,
)
from proofledger.study import OUT, WORK, digest, records, save


def main():
    selected = json.loads((OUT / "finrank-sample.json").read_text())["development"]
    questions = {r["id"]: r["question"] for r in records() if r["id"] in selected}
    with closing(database()) as db:
        saved = list(
            db.execute(
                "SELECT qid,payload FROM trials WHERE split='development' AND method='calculator' AND k=3"
            )
        )
    baseline = {qid: json.loads(payload) for qid, payload in saved}
    if len(saved) != len(selected) or set(baseline) != set(selected):
        raise ValueError(
            "Expected one original calculator trial for each development question"
        )
    with urlopen("http://127.0.0.1:11434/api/tags", timeout=10) as response:
        model = next(
            row for row in json.load(response)["models"] if row["name"] == MODEL
        )
    if {r["model_digest"] for r in baseline.values()} != {model["digest"]}:
        raise ValueError("Local model digest differs from the original trials")

    catalog = WORK / "catalog.json"
    corpus = inventory(catalog)
    rows = []
    for qid in selected:
        shown = baseline[qid]["shown"]
        spans = evidence_spans(shown)
        schema = response_schema(spans)
        prompt = json.dumps(
            {"question": questions[qid], "spans": spans}, ensure_ascii=False
        )
        key = digest(
            json.dumps([qid, prompt, schema, INSTRUCTION, model["digest"]]).encode()
        )
        path = WORK / "span-pilot" / f"{key}.json"
        if path.exists():
            trial = json.loads(path.read_text(encoding="utf8"))
        else:
            trial = run_trial(prompt, schema, shown, spans)
            save(path, trial)
        row = {
            "id": qid,
            "excerpt_gate": trial["status"],
            "source_span_gate": trial["status"],
            "attempts": len(trial["attempts"]),
            "seconds": sum(r["seconds"] for r in trial["attempts"]),
            "prompt_tokens": [r["prompt_tokens"] for r in trial["attempts"]],
            "calculations": int(bool(trial.get("answer", {}).get("computed"))),
        }
        if trial["status"] == "needs_review":
            start = time.perf_counter()
            try:
                check_claims(questions[qid], trial["answer"], corpus)
            except ValueError as exc:
                row.update(source_span_gate="abstained", source_finding=str(exc))
            row["source_check_seconds"] = time.perf_counter() - start
        rows.append(row)
        save(
            OUT / "span-verification-pilot.json",
            {
                "split": "development",
                "selected": len(selected),
                "completed": len(rows),
                "model_digest": model["digest"],
                "catalog_sha256": digest(catalog.read_bytes()),
                "rows": rows,
                "excerpt_gate": dict(Counter(r["excerpt_gate"] for r in rows)),
                "source_span_gate": dict(Counter(r["source_span_gate"] for r in rows)),
            },
        )


def run_trial(prompt, schema, shown, spans):
    trial = {"attempts": [], "status": "invalid_output"}
    for attempt in range(2):
        try:
            correction = (
                " Use the required JSON schema and exact span IDs." if attempt else ""
            )
            response = generate(prompt, INSTRUCTION + correction, MODEL, schema)
            trial["attempts"].append(response)
            output = evaluate_proposal(json.loads(response["raw"]), spans, shown)
            trial.update(
                answer=output,
                status="abstained" if output["missing"] else "needs_review",
            )
            break
        except (
            ValueError,
            KeyError,
            AttributeError,
            TypeError,
            ArithmeticError,
        ) as exc:
            trial["finding"] = str(exc)
        except OSError as exc:
            trial.update(status="runtime_failure", finding=str(exc))
            break
    return trial


if __name__ == "__main__":
    main()
