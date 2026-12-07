"""Local, read-only access to the analyst workflow and saved evidence traces."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal
from urllib.error import URLError
from urllib.request import urlopen

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .analyst import comparison
from .evidence import APPLE, load_index
from .fundamentals import compare, fundamentals
from .qa import ledger, respond

LEDGER = Path("data/work/runs.sqlite3")
RunId = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
Year = Annotated[int, Field(strict=True, ge=1900, le=2100)]
app = FastAPI(title="ProofLedger local analyst API")


class ComparisonRequest(BaseModel):
    years: list[Year] = Field(min_length=1, max_length=10)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=600)


class FundamentalsRequest(BaseModel):
    issuers: list[Literal["DVN", "CTRA"]] = Field(min_length=1, max_length=2)
    metric: Literal[
        "current_ratio",
        "working_capital",
        "debt_to_equity",
        "liabilities_to_equity",
        "free_cash_flow",
    ]
    end: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    start: str = Field(default="", pattern=r"^(?:\d{4}-\d{2}-\d{2})?$")


@app.post("/ask")
def ask(request: QuestionRequest):
    try:
        source, documents = load_index(Path("data/work/apple.json"))
        if source.cik != APPLE.cik:
            raise ValueError("The Apple index contains a different issuer")
        result = respond(source, documents, request.question, engine="rules")
        return {"id": ledger(LEDGER, result), **result}
    except (OSError, ValueError, ArithmeticError, sqlite3.Error):
        raise HTTPException(503, "Apple index or local ledger is unavailable") from None


@app.post("/fundamentals")
def financial_metrics(request: FundamentalsRequest):
    accessions = {"DVN": "0000950170-25-022844", "CTRA": "0000858470-25-000075"}
    try:
        sources = []
        for ticker in request.issuers:
            accession = accessions[ticker]
            source, _ = load_index(Path("data/work") / f"{accession}.json")
            if source.accession != accession:
                raise HTTPException(
                    503, "The requested filing index has inconsistent metadata"
                )
            sources.append(source)
        if len(sources) == 1:
            return fundamentals(sources[0], request.metric, request.start, request.end)
        return compare(sources, request.metric, request.start, request.end)
    except OSError:
        raise HTTPException(503, "Requested local filing is unavailable") from None
    except (ValueError, ArithmeticError):
        raise HTTPException(
            422, "Invalid period, incompatible issuers, or invalid filing"
        ) from None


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
