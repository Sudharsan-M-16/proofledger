"""Small full-filing development diagnostic; manually specified locations."""

from pathlib import Path
from proofledger.evidence import APPLE, parse
from proofledger.qa import respond
from proofledger.study import save


def main():
    docs = parse(APPLE)
    rows = []
    for year in (2023, 2024):
        for metric, tr in [
            ("Services net sales", 5),
            ("Products net sales", 4),
            ("Services cost of sales", 10),
        ]:
            q = f"What were Apple's FY{year} {metric}?"
            doc = next(d for d in docs if d.id.endswith(f"/t22/r{tr}"))
            # Never run with an unrelated label as ground truth.
            assert doc.cells[0].row + " " + doc.cells[0].group.lower() == metric
            for k in (3, 10):
                r = respond(APPLE, docs, q, k, "rules")
                rows.append(
                    {
                        "question": q,
                        "k": k,
                        "gold_row": doc.id,
                        "ranked": r["ranked"],
                        "shown": r["shown"],
                        "hit": doc.id in r["ranked"],
                        "status": r["status"],
                        "answer": r.get("answer"),
                        "finding": r.get("reason"),
                    }
                )
    save(Path("results/filing-pilot.json"), rows)
    r = respond(
        APPLE, docs, "What were Apple's FY2024 Services net sales?", 3, "ollama"
    )
    save(Path("results/live-lookup.json"), r)


if __name__ == "__main__":
    main()
