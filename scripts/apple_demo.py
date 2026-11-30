"""Record a real live QA trace and a deliberately out-of-scope example."""

import json
from pathlib import Path
from urllib.request import urlopen

from proofledger.cli import INDEX, LEDGER
from proofledger.evidence import load_index
from proofledger.qa import ledger, respond
from proofledger.study import save


def main():
    source, docs = load_index(INDEX)
    results = []
    for q, engine in [
        ("What was Apple's Services net sales growth from FY2023 to FY2024?", "ollama"),
        ("What were Apple's FY2024 Services net sales?", "rules"),
        ("What were Apple's Q4 FY2024 Services net sales?", "rules"),
    ]:
        result = respond(source, docs, q, 3, engine)
        ledger(LEDGER, result)
        result["source"]["file"] = Path(source.file).name
        results.append(result)
    tags = json.load(urlopen("http://127.0.0.1:11434/api/tags", timeout=10))
    save(Path("results/apple-demo.json"), {"models": tags["models"], "runs": results})


if __name__ == "__main__":
    main()
