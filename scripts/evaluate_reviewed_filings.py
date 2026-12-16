"""Score full-filing BM25 only against a prospectively supplied reviewed roster."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

from proofledger.dom_alignment import FilingDOM
from proofledger.evidence import load_index
from proofledger.retrieval import Sparse
from proofledger.study import save


def reviewed_assignments(packet, worksheet):
    entries = json.loads(packet.read_bytes())
    cases = {row["assignment"]: row for row in entries}
    with worksheet.open(encoding="utf-8-sig", newline="") as handle:
        decisions = list(csv.DictReader(handle))
    if (
        len(entries) != 38
        or len(cases) != 38
        or len(decisions) != 38
        or {r["assignment"] for r in decisions} != cases.keys()
    ):
        raise ValueError("Keep every original development assignment exactly once")
    for row in decisions:
        case = cases[row["assignment"]]
        decision = row["decision"].strip().lower() or "unreviewed"
        ids = row["selected_block_ids"].split()
        if row["question"] != case["question"] or row["status"] != case["status"]:
            raise ValueError("Worksheet differs from the original assignment")
        if decision not in {
            "validated",
            "rejected",
            "ambiguous",
            "unresolved",
            "unreviewed",
        }:
            raise ValueError(f"Unknown mapping decision for {row['assignment']}")
        if decision != "unreviewed" and not row["notes"].strip():
            raise ValueError(f"Explain the mapping decision for {row['assignment']}")
        if bool(ids) != (decision == "validated") or len(ids) != len(set(ids)):
            raise ValueError(
                f"Provide distinct verified block IDs only for validated rows: {row['assignment']}"
            )
        accessions = {block.split("/", 1)[0] for block in ids}
        if ids and len(accessions) != 1:
            raise ValueError(
                f"Verified blocks must belong to one pinned filing: {row['assignment']}"
            )
        yield {
            "id": row["assignment"],
            "decision": decision,
            "question": case["question"],
            "gold_groups": [ids],
        }


def evaluate(catalog, roster, worksheet=None):
    rows = (
        list(reviewed_assignments(roster, worksheet))
        if worksheet
        else json.loads(roster.read_text(encoding="utf8"))
    )
    if not rows or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Supply a nonempty roster with unique question IDs")
    eligible = [r for r in rows if r.get("decision") == "validated"]
    summary = {
        "selected": len(rows),
        "evaluated": len(eligible),
        "unit": "development evidence assignment" if worksheet else "question",
        "decisions": dict(Counter(row.get("decision") or "unreviewed" for row in rows)),
        "validation_coverage": len(eligible) / len(rows),
        **{f"recall@{k}": None for k in (3, 5, 10)},
        "coverage_sensitive_recall@10": None,
        "rows": [],
    }
    if not eligible:
        return summary
    start = perf_counter()
    docs = []
    for entry in json.loads(catalog.read_text(encoding="utf8")):
        source, filing_docs = load_index(Path(entry["index"]))
        if (source.accession, source.sha256) != (entry["accession"], entry["sha256"]):
            raise ValueError("Index and catalog disagree")
        layer = FilingDOM(source)
        docs.extend(filing_docs)
        docs.extend(layer.supplements({doc.id for doc in filing_docs}))
    by_id = {d.id for d in docs}
    index = Sparse([d.text for d in docs])
    summary.update(index_seconds=perf_counter() - start, indexed_blocks=len(docs))
    for row in eligible:
        groups = [set(group) for group in row["gold_groups"]]
        if not groups or any(not group or not group <= by_id for group in groups):
            raise ValueError(
                f"Gold blocks are missing from the pinned index for {row['id']}"
            )
        start = perf_counter()
        ranking = index.rank(row["question"])
        elapsed = perf_counter() - start
        candidates = [docs[i].id for i in ranking[:10]]
        metrics = {
            f"recall@{k}": sum(group <= set(candidates[:k]) for group in groups)
            / len(groups)
            for k in (3, 5, 10)
        }
        summary["rows"].append({"id": row["id"], "seconds": elapsed, **metrics})
    for k in (3, 5, 10):
        key = f"recall@{k}"
        summary[key] = sum(r[key] for r in summary["rows"]) / len(eligible)
    summary["coverage_sensitive_recall@10"] = (
        summary["recall@10"] * summary["validation_coverage"]
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("roster", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--catalog", type=Path, default=Path("data/work/catalog-v3.json"))
    p.add_argument(
        "--worksheet",
        type=Path,
        help="Evaluate the development mapping CSV against its packet",
    )
    p.add_argument(
        "--require-complete",
        action="store_true",
        help="Require all development decisions before reporting",
    )
    a = p.parse_args()
    if a.require_complete:
        if not a.worksheet:
            p.error("--require-complete requires --worksheet")
        audit = json.loads(Path("results/development-structural-v2.json").read_bytes())
        packet = json.loads(a.roster.read_bytes())
        expected = {
            (row["assignment"], row["question"], row["status"]) for row in audit
        }
        actual = {
            (row["assignment"], row["question_id"], row["status"]) for row in packet
        }
        if actual != expected:
            p.error("Mapping packet differs from the audited development assignments")
        pending = sum(
            row["decision"] == "unreviewed"
            for row in reviewed_assignments(a.roster, a.worksheet)
        )
        if pending:
            p.error(f"{pending} evidence assignments still require human decisions")
    save(a.output, evaluate(a.catalog, a.roster, a.worksheet))
