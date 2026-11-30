"""Local ProofLedger commands."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from . import filing
from .evidence import APPLE, Source, load_index, write_index
from .qa import MODEL, ledger, respond
from .study import evaluate, report
from .reconciliation import demo

INDEX = Path("data/work/apple.json")
LEDGER = Path("data/work/runs.sqlite3")


def main():
    if sys.argv[1:2] == ["ingest"]:
        return filing.main()
    p = argparse.ArgumentParser(description="ProofLedger evidence research")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("ingest")
    index = sub.add_parser("index")
    index.add_argument(
        "--source", type=Path, help="Source metadata JSON for a local filing"
    )
    index.add_argument("--output", type=Path, default=INDEX)
    ask = sub.add_parser("ask")
    ask.add_argument("question")
    ask.add_argument("--index", type=Path, default=INDEX)
    ask.add_argument("--k", type=int, choices=[3, 10], default=3)
    ask.add_argument("--engine", choices=["rules", "ollama"], default="ollama")
    ask.add_argument("--verifier", choices=["source", "excerpt"], default="source")
    ask.add_argument("--model", default=MODEL)
    trace = sub.add_parser("trace")
    trace.add_argument("id")
    review = sub.add_parser("review")
    review.add_argument("id")
    review.add_argument("decision", choices=["approve", "reject"])
    review.add_argument("reason")
    sub.add_parser("reconcile-demo")
    sub.add_parser("evaluate")
    sub.add_parser("report")
    args = p.parse_args()
    if args.command == "index":
        source = (
            Source(**json.loads(args.source.read_text(encoding="utf8")))
            if args.source
            else APPLE
        )
        docs = write_index(source, args.output)
        print(
            f"{len(docs)} passages/rows and {sum(len(d.cells) for d in docs)} numeric cells"
        )
    elif args.command == "ask":
        source, docs = load_index(args.index)
        result = respond(
            source, docs, args.question, args.k, args.engine, args.verifier, args.model
        )
        print(json.dumps({"id": ledger(LEDGER, result), **result}, indent=2))
    elif args.command == "reconcile-demo":
        event = demo()
        print(json.dumps({"id": ledger(LEDGER, event), **event}, indent=2))
    elif args.command == "review":
        with sqlite3.connect(LEDGER) as db:
            if not db.execute("SELECT 1 FROM runs WHERE id=?", (args.id,)).fetchone():
                p.error("Unknown run ID")
            db.execute(
                "CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, run_id, decision, reason, created DEFAULT CURRENT_TIMESTAMP)"
            )
            db.execute(
                "INSERT INTO reviews(run_id,decision,reason) VALUES(?,?,?)",
                (args.id, args.decision, args.reason),
            )
        print("Review recorded.")
    elif args.command == "trace":
        with sqlite3.connect(f"file:{LEDGER.as_posix()}?mode=ro", uri=True) as db:
            row = db.execute(
                "SELECT payload FROM runs WHERE id=?", (args.id,)
            ).fetchone()
            reviewed = db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='reviews'"
            ).fetchone()
            reviews = (
                db.execute(
                    "SELECT decision, reason, created FROM reviews WHERE run_id=? ORDER BY id",
                    (args.id,),
                ).fetchall()
                if reviewed
                else []
            )
        if not row:
            p.error("Unknown run ID")
        print(json.dumps({**json.loads(row[0]), "reviews": reviews}, indent=2))
    elif args.command == "evaluate":
        evaluate()
    else:
        report()
