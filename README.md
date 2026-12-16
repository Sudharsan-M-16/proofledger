# ProofLedger AI

ProofLedger answers financial questions with a trace from each operand to its filing, statement, row and reporting period. Its local model proposes evidence. Python checks the proposal against a checksum-pinned disclosure, performs decimal arithmetic and records the result or reason for abstaining.

**Worked example.** Apple's FY2024 Services net sales were **96,169 million USD**. The row immediately beside that period reports 85,200 million USD for FY2023. In one live run the model selected the two genuine cells in reverse order for a growth calculation. The source check rejected that answer. A schema-constrained live lookup subsequently selected the correct FY2024 cell. [Source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm) · [Failed growth trace](results/apple-demo.json) · [Successful lookup](results/schema-lookup.json)

## Run the offline example

Install Python 3.12 and uv. The first dependency installation requires network access. After installation these commands use the transcription packaged with the repository.

~~~powershell
uv sync --locked --extra api
uv run --offline proofledger index --source fixtures/source.json --output data/work/offline.json
uv run --offline proofledger ask "What was Apple's Services net sales growth from FY2023 to FY2024?" --index data/work/offline.json --engine rules
uv run --offline --locked --extra api pytest -q
~~~

The result is 12.87%. The JSON includes stable citations, normalized operands, rounding and a run ID for `proofledger trace ID`. Run `proofledger ingest`, then `proofledger index`, to use the complete Apple filing. Omit `--engine rules` to use local Ollama. General questions can produce reviewable drafts; fully automatic acceptance covers a narrow set of annual Apple lookups and growth questions.

## Research results

Across 119 held-out FinRank questions on the 5,230-passage curated pool, mean Recall@10 was 32.42% for BM25, 26.89% for MiniLM and 31.44% for hybrid ranking. Paired intervals for both differences from BM25 include zero. End-to-end held-out grounded accuracy awaits development scoring, configuration freeze and a separate generation run. [Research report](EXPERIMENTS.md) · [Measured tables](results/retrieval.md)

![Mean evidence recall on the FinRank pooled corpus](results/retrieval.png)

## Navigate the repository

- [Implementation and current checkpoint](IMPLEMENTATION_STATUS.md)
- [Architecture and trace walkthrough](ARCHITECTURE.md)
- [Reproduction and resume commands](REPRODUCIBILITY.md)
- [Research protocol](RESEARCH_PROTOCOL.md) and [original master plan](docs/research-plan.md)
- [Human research and learning handoff](HUMAN_TASKS.md)
- [Learning path](learning/00_START_HERE.md) and [independent exercises](learning/exercises/README.md)
- [Portfolio demonstration](PORTFOLIO.md), [source terms](DATA_SOURCES.md), and [limitations](LIMITATIONS.md)

## Local analyst demonstration

Run `uv run proofledger ingest` and `uv run python -m proofledger.analyst 2023 2024` to reproduce the source-linked growth and margins. For the optional API, run `uv sync --locked --extra api` then `uv run --extra api python -m proofledger.api`. Open http://127.0.0.1:8765/docs and submit `{"years":[2023,2024]}` to POST /analysis. [Release completion matrix](COMPLETION_MATRIX.md)

The development reranking study measured six conditions and found that reranking reduced hybrid Recall@10 on the 20-question sample. The pooled generation study awaits correctness and support judgments on 79 development drafts. The primary endpoint counts correct and fully supported answers over all selected questions. The report also measures the proportion of delivered answers meeting both criteria, alongside answer coverage. Complete-filing recall awaits validated passage groups. [Measured results](EXPERIMENTS.md) · [Scope and release gates](COMPLETION_MATRIX.md)

The public repository presents a research prototype and its measured development diagnostics. Benchmark downloads, model weights, blind review files and study outputs stay local. ProofLedger has no project-wide open-source license. Consult the source manifest for terms governing third-party material and noncommercial FinRank use. [Source and redistribution manifest](DATA_SOURCES.md)
