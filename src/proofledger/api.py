"""Local, read-only access to the analyst workflow and saved evidence traces."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated
from urllib.error import URLError
from urllib.request import urlopen

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .analyst import comparison
from .evidence import APPLE

LEDGER = Path("data/work/runs.sqlite3")
RunId = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
Year = Annotated[int, Field(strict=True, ge=1900, le=2100)]
app = FastAPI(title="ProofLedger local analyst API")


class ComparisonRequest(BaseModel):
    years: list[Year] = Field(min_length=1, max_length=10)


@app.get("/health")
def health():
    return {"snapshot_present": Path(APPLE.file).is_file()}


@app.get("/health/model")
def model_health():
    try:
        with urlopen("http://127.0.0.1:11434/api/version", timeout=1) as response:
            return {"available": True, "version": json.load(response)["version"]}
    except (URLError, TimeoutError, ValueError, KeyError):
        return {"available": False}


@app.post("/analysis")
def analysis(request: ComparisonRequest):
    try:
        return comparison(APPLE, request.years)
    except (OSError, ValueError, ArithmeticError) as exc:
        raise HTTPException(503, "The pinned source could not be processed") from exc


def read_ledger(query, params=()):
    try:
        with closing(
            sqlite3.connect(f"{LEDGER.resolve().as_uri()}?mode=ro", uri=True)
        ) as db:
            return db.execute(query, params).fetchall()
    except sqlite3.Error as exc:
        raise HTTPException(503, "Local trace ledger is unavailable") from exc


@app.get("/runs")
def runs():
    return {
        "ids": [
            row[0]
            for row in read_ledger("SELECT id FROM runs ORDER BY rowid DESC LIMIT 25")
        ]
    }


@app.get("/runs/{run_id}")
def trace(run_id: RunId):
    found = read_ledger("SELECT payload FROM runs WHERE id=?", (run_id,))
    if not found:
        raise HTTPException(404, "Run was not found")
    return json.loads(found[0][0])


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765, limit_concurrency=4)
