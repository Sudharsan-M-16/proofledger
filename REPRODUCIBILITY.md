# Reproduce and resume

Run from the checkout root using Python 3.12, uv and Git. Dependency versions are locked in uv.lock. Raw data, downloaded models, indexes, trial databases and private review files live in ignored directories.

~~~powershell
uv sync --locked --extra api
uv run --offline --locked --extra api ruff check .
uv run --offline --locked --extra api pytest -q
uv run --offline proofledger index --source fixtures/source.json --output data/work/offline.json
uv run --offline proofledger ask "What were Apple's FY2024 Services net sales?" --index data/work/offline.json --engine rules
uv run --offline proofledger report
~~~

For a live filing run, use the existing Mistral Q4_K_M in Ollama on localhost:11434. Configured context is 4,096, prediction cap 384, seed 42 and temperature zero. The measured digest is in results/apple-demo.json. A changed model tag can resolve to a different digest. On the research machine, the server reported 0.20.2.

~~~powershell
uv run proofledger ingest
uv run proofledger index
uv run proofledger ask "What were Apple's FY2024 Services net sales?"
uv run proofledger reconcile-demo
~~~

The ask and reconciliation commands return a local run ID. Inspect it with `uv run proofledger trace ID`. Append a decision using `uv run proofledger review ID approve "my reason"`.

### Research assets and retrieval

~~~powershell
uv run python scripts/prepare_research.py
uv run python scripts/filing_corpus.py
uv run python scripts/filing_mapping_audit.py
uv run python -m proofledger.corpus
uv run python scripts/development_source_audit.py
uv run proofledger evaluate
uv run python scripts/ranking_audit.py
uv run python scripts/research_summary.py
uv run python scripts/plot_retrieval.py
uv run python -m proofledger.diagnostics
uv run python scripts/numeric_pilot.py
~~~

The preparer downloads revision-pinned data and one approximately 90 MB encoder. Encoded corpus blocks and per-question retrieval scores are cached under data/work. The report command reads committed retrieval rows without a network call. Local timing may change. The five mirrors can be rebuilt without supplying an email. For another official accession set SEC_USER_AGENT to your real organization/project and contact, then use `uv run python -m proofledger.acquire CIK ACCESSION` and pass its returned JSON to `proofledger index --source`.

To reproduce the Inline XBRL cross-check after building the catalog, run `uv run python -m proofledger.xbrl data/work/0000950170-25-022844.json us-gaap:NetIncomeLoss --start 2024-01-01 --end 2024-12-31 --expected 2891000000`. Its output includes the reported context and fact ID.

### Development generation and human scoring

~~~powershell
uv run python -m proofledger.generation --methods memory bm25 dense hybrid --k 3
uv run python -m proofledger.generation --methods bm25 dense hybrid --k 10
uv run python -m proofledger.generation --methods calculator gold --base bm25 --k 3
uv run python scripts/audit_development.py
uv run python scripts/replay_verifiers.py
uv run python scripts/span_verification_pilot.py
uv run python -m proofledger.generation --blind data/work/review-new --answered-only
~~~

Every completed trial commits immediately in data/work/generation.sqlite3. Repeating the exact configuration skips recorded trials, including recorded runtime failures. The span pilot resumes from data/work/span-pilot and requires the original BM25 calculator development trials. Use a new output directory for each blind export. Fill correct and fully_supported in review.csv using 0 or 1. The compact export retains all trials for scoring. Use a full export for optional abstention labels. Hide private-key.json during review. Source and candidate text stay local. Follow RESEARCH_PROTOCOL.md for the rubric.

For the existing study, preserve the original 180 trials and prepared worksheet. Use the sequence below to score and freeze the original development comparison.

### Current review and held-out sequence

The current study requires the original local `data/work/generation.sqlite3` and `data/work/review-answers-only/` export. A fresh public checkout has the study code and roster. To resume this exact run on another machine, restore the original private files and pinned inputs from authorized local storage. Keep review keys separate from the review view.

~~~powershell
uv run --locked python -m proofledger.review_workbench data/work/review-answers-only
Invoke-Item data/work/review-answers-only/review.html
~~~

Review the 79 drafts and export `review.completed.csv` into the same directory. For CSV review, save a separate completed copy under that name. Resolve blank binary labels after adjudication. Notes survive export. The [scoring practice cases](learning/exercises/README.md) use independent examples.

To check the worksheet, recall the number of outstanding labels, and validate the 180-trial assignment without starting Ollama or freezing anything, run:

~~~powershell
./scripts/run_after_review.ps1 -Preflight
~~~

Preflight prints `ready_to_freeze`. Proceed once it is `true` and `pending` is zero. A successful command exit only means that the preflight ran.

Check the pinned study assets and the locally served model separately with `uv run --locked python scripts/freeze_generation.py --check-environment`. This only reads the study inputs and Ollama metadata. The freeze checks the original development trial and worksheet fingerprints before recording the selected configuration. A completed frozen run can regenerate a missing review export without inference.

With Ollama running and the expanded catalog built, execute the following from the repository root after review:

~~~powershell
./scripts/run_after_review.ps1
~~~

Prerequisites are the expanded catalog at `data/work/catalog-v3.json` and its pinned indexes and snapshots, original development trial database, FinRank release, pinned retrieval results, completed review and the matching local Ollama model. The script scores development, freezes the selected configuration, and runs the 60 held-out questions. For a completed development CSV saved elsewhere use `-Worksheet PATH` for preflight and execution. The verifier conditions replay each saved calculator proposal. Failures and abstentions occupy trial slots. Rerun the same command after interruption to reuse finished slots. After a freeze exists, inspect the validated count with `uv run --locked python -m proofledger.generation --split generation --progress`. The 480-slot completion gate writes `results/heldout-progress.json` and enables export under `data/work/review-heldout`. Existing review files are preserved.

The runner prepares a blank independent sample of up to 25 answered drafts using the prespecified procedure in [Human tasks](HUMAN_TASKS.md). Preserve both reviewers' first-pass exports before adjudication. The scoring command there includes both files for separate correctness and support agreement. Use the following commands when only the primary review is available. Save its full compact export as `data/work/review-heldout/review.completed.csv`.

~~~powershell
uv run --locked python -m proofledger.scoring data/work/review-heldout --worksheet data/work/review-heldout/review.completed.csv --split generation --expected-trials 480 --output results/heldout-scored.json
uv run --locked python scripts/heldout_report.py
~~~

The report requires all 480 frozen slots and scores tied to their freeze. It renders the table, chart, paired intervals and prior research narrative. The generated report and chart, freeze, progress and score files under `results/` are ignored by Git. Preserve them alongside the original local records.

The compact worksheet supports optional counts of supported claim-to-excerpt links and binary numerical correctness on assessable numeric answers. For a separate abstention audit after all slots complete, run `uv run --locked python -m proofledger.generation --split generation --blind data/work/review-heldout-full` once. The full export uses the same stable assignment order. Review only rows with `abstention_eligible=1` using the originally available evidence. Mark `justified_abstention` as 1 when evidence was insufficient and 0 when sufficient. Leave uncertain judgments blank and preserve their notes. To score these optional judgments, transfer the compact answer labels by blind ID into a copy of the full worksheet and use that directory and its completed copy for scoring. Report optional counts with their reviewed denominators.

The additional source manifest has a per-file receipt and expected SHA-256. `uv run python -m proofledger.corpus --offline` checks and indexes previously downloaded files without contacting the network. The development audit uses cached model proposals and writes the separate alignment review packet to `data/work/development-alignment-review.json`. Each entry contains candidate source locations and text, with a blank human decision. This packet is distinct from answer review.

Run `uv run python scripts/pre_evaluation_alignment.py` to reproduce the DOM audit and build the local `dom-alignment-review.json` and `source-semantic-review.json` packets. Existing review packets are kept as the durable labels. These exploratory cases are separate from the 79-draft development freeze.

## Release replay

Run `uv run python scripts/release_diagnostics.py` with the filing catalog cached. This regenerates the measured overlap, analyst and controlled verification artifacts.

## Versioned development follow-up

The cross-encoder uses the Apache-2.0 MS MARCO MiniLM-L6-v2 revision 233902d25c440f23af6f7d6e94d2946bac0bee0a. Download onnx/model_quint8_avx2.onnx as data/models/reranker/model.onnx and tokenizer.json into the same directory. Their SHA-256 checksums are in rerank.py. Prepare the original cached embeddings, then run:

~~~powershell
uv run --locked python scripts/rerank_development.py --pool-size 20
uv run --locked python scripts/structural_coverage.py
uv run --locked python -m proofledger.fundamentals current_ratio data/work/0000950170-25-022844.json data/work/0000858470-25-000075.json --end 2024-12-31
~~~

The loopback API adds POST /ask for the existing rule-based Apple workflow and POST /fundamentals for DVN and CTRA pinned filing metrics. Try them from OpenAPI at http://127.0.0.1:8765/docs. The Apple route requires the existing Apple index. The fundamentals route needs the catalog indexes.

For the separate full-filing study, provide a prespecified JSON roster to scripts/evaluate_reviewed_filings.py. Each row needs a unique id and a decision. Validated rows also need question and gold_groups. Each group is the complete list of required indexed block IDs for one gold evidence span. A span is recovered only when all of its blocks are within K. Zero validated rows yield a null recall value.

Run `uv run --locked python scripts/adjudication_packet.py` to generate the local 38-case version 2 packet and decision worksheet under `data/work`. Keep the original and save decisions separately as described in [Human tasks](HUMAN_TASKS.md). The evaluator accepts the worksheet directly and reports validation coverage and assignment-level retrieval metrics. Recall is unavailable without human-validated mappings.
