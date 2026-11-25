# ProofLedger AI

ProofLedger studies whether checking a financial claim against its original filing improves grounded answer accuracy. The first milestone is a hand-checked evidence record that will become a parser test. Follow the [master research plan](docs/research-plan.md) and record your first lookup in the [research notebook](docs/notebook.md). The original project brief is in `proofledger.txt`.

## Reproduce the first session

From the repository root with Python 3.12 and uv installed, run these commands in PowerShell.

```powershell
uv sync --locked
uv run proofledger ingest
uv run pytest
uv run ruff check .
```

The ingestion command downloads the pinned HTML mirror of Apple’s FY2024 Form 10-K and verifies its SHA-256. On subsequent runs it verifies the cached file offline. The SEC accession is `0000320193-24-000123`. The SEC primary document and the mirror are identified in the loader. [SEC filing index](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/0000320193-24-000123-index.html)

For the local inference check, run `ollama run qwen2.5:3b "Reply with the word READY."` with Ollama running. The first session used Ollama 0.24.0, model ID `357c53fb659c`, Q4_K_M, temperature 0, seed 42, and a 4,096-token context through the local generate API. It returned READY. Ollama reported 100% GPU placement. This is a smoke check only. Peak VRAM, context limits, and benchmark performance still need measurement.

## Exercise 1 — trace a table cell

Each successful ingestion also registers the filing in `data/raw/sources.sqlite3`, keyed by accession and checksum. The source record distinguishes the official URL from the downloaded mirror and records the fiscal period separately from the filing date.

**What were Apple’s Services net sales for fiscal 2024, in the units used by its consolidated statement of operations?**

Open `data/raw/aapl-20240928.html` and search for “Consolidated Statements of Operations.” The table of contents may appear first. Find the statement with the fiscal-year column headings and the Products and Services rows.

Record the following in your own words.

- Filing accession and statement title
- Exact row label and column heading, including the period end
- Value, currency, and scale as printed
- One plausible wrong answer from the adjacent year and the evidence that rules it out

Complete this lookup by hand before implementing the parser. We will use your evidence record to specify its first regression test.

## Research workflow

Proceed from the manual lookup to retrieval, a model-only baseline, cited RAG, grounded calculation, original-source verification, frozen evaluation, and a reproducible report. For each comparison, record your prediction before running it, then record the observation, question IDs, and explanation afterward. Implementation and measured results for those phases are pending.
