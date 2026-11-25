# ProofLedger AI research and execution plan

## Purpose and current checkpoint

Build a local financial QA system whose claims resolve to SEC filing passages and table cells. Measure whether checking the original disclosure improves grounded answer accuracy, reduces unsupported answers delivered, or withholds valid answers. The portfolio consists of the working system, reproducible experiments, and a technical report the researcher can independently defend.

The Windows starter includes Python 3.12, uv, a pinned Apple FY2024 filing and an offline cache check. An Ollama Qwen2.5 3B Q4_K_M request previously succeeded on the 8 GB RTX 4070. Context length 4,096 was smoke-tested. Benchmark performance and peak VRAM remain to be measured. Resume with the manual lookup in the research notebook, then pair on the first parser regression. Use the original project brief for background.

## Architecture

```text
SEC document → checksum-verified cache → located passages and table cells → retrieval
question + retrieved excerpts → cited claims + typed calculations → source verifier
question, candidates, inputs, checks, result and review → SQLite evidence ledger
frozen question list + run records + blinded scoring → reproducible report
```

Use accession-specific 10-K and 10-Q filings. Retain CIK, accession, form, filing date, reporting period, official and download URLs, and checksum. Use SEC submissions metadata, caching and backoff; use XBRL for independent checks where applicable. Preserve signs, original strings, headers, period columns and scale. An evidence ID identifies a location in a particular source version. Split prose with overlap and repeat table headers when splitting by rows.

Use SQLite for evidence locations, runs and append-only review decisions. Keep the local model and budget fixed for matched comparisons. Require structured claims, citations and typed calculation requests; record one repair attempt for malformed output. Use Decimal values constructed from source strings, validate units and denominators, and round at the reporting boundary. Reopen the source, verify entity, period, metric, unit and value, and replay calculations. Allow one evidence-based correction before abstaining on unresolved material claims. Audit qualitative support using a written rubric.

Preserve the existing ingest command. Add index, ask, trace, review, evaluate and report as their milestones land. Store candidates, excerpts actually shown, citations, operands, operation, initial and final answers, checks, timings and dispositions. JSON output supports evaluation; readable traces support inspection. Human decisions are recorded separately from model scores.

## Six working blocks

Each block is approximately a focused week. At a part-time pace, extend the calendar. Advance on working artifacts and demonstrated understanding.

| Block | Engineering and research | Researcher's demonstration |
|---|---|---|
| 1. Evidence | Hand-label Apple, test the parser against that label, add prose and table parsing, source manifest, SQLite storage and CI. Exercise repeated headers, adjacent years, parentheses and units. | Locate another value and implement the first cell lookup. |
| 2. Retrieval | Pin FinRank, reproduce its published BM25 setting, index full filings and map gold spans. Compare BM25, MiniLM exact cosine search, reciprocal rank fusion and metadata filters derived from the question. | Rank three examples manually, implement Recall@K and trace one retrieval miss. |
| 3. Answering | Run model only, cited RAG with 3 and 10 excerpts, then calculation with source-linked operands. Use supplied FinQA and TAT-QA contexts to isolate arithmetic. Save five observed model-only mistakes and the number examined. | Write the first prompt and calculator operation; hand-check five cases including growth and percentage-point change. |
| 4. Verification | Compare cited excerpts against originals, check semantic scope and replay formulas. Demonstrate a lookup, derived answer, wrong-year citation and missing fact. | Design a wrong-period test and predict what each checker detects. |
| 5. Evaluation | Freeze experimental choices before testing. Run matched systems, blind qualitative scoring and generate per-question records. | Write a prediction, hand-score a sample and interpret one paired interval. |
| 6. Release | Verify a fresh clone, offline example and reproducible figures. Publish a report and measured résumé bullets. Show a synthetic CSV reconciliation example using the same ledger. | Present a five-minute walkthrough, debug an unfamiliar trace and defend a tradeoff. |

At the day-30 review, demonstrate an answer and a failure with their evidence chains. Record development sample sizes and observed results against the original pilot targets: a gold hit in the top five on over half the sample, improvement on three of five walkthroughs and four of five correct arithmetic cases. The additional 60% answer and 50% retrieval targets are development diagnostics.

## Frozen study

Use 20 training-partition questions for development. Run retrieval on the full official random-split test partition. Freeze 60 test IDs for local generation using seed 42, stratified by reasoning type and evidence scope. Publish IDs and counts before inference. Gold evidence, labeled negatives and annotated rewrites are evaluation inputs. Only the gold-evidence diagnostic supplies gold to the generator.

Report curated-pool and complete-filing retrieval separately. Publish source-mapping coverage, unresolved mappings and denominators. Select retriever and context size using development grounded accuracy, breaking ties by latency. Log excerpts lost to truncation. Freeze model digest, runtime, corpus, split, prompt, scoring rubric and settings. Preserve failed and abstained cases when resuming runs.

| Comparison | Measurement |
|---|---|
| Sparse, dense, hybrid, filtered BM25 | Passage recall, any-gold hit rate, hard-negative ranking |
| Model only, RAG top 3 and top 10 | Retrieval contribution and distractor effects |
| Same RAG configuration with calculator off and on | Arithmetic, operand selection and formula errors |
| No verifier, excerpt-only verifier, original-source verifier | Corrections, unsupported answers delivered, valid answers withheld |
| Clean vs altered value, company, period, metric, unit or removed evidence | Detection and false rejection; check for alternate valid support before scoring removal |
| Gold passages with the same generator and calculator | Errors remaining after retrieval succeeds |

Primary metric is correct and fully supported answers divided by all selected questions. Report transitions from initial to final disposition. Also report answer correctness, macro Recall@3/5/10, any-gold hit rate, MRR and nDCG@5 on candidate rankings, citation precision, coverage, accuracy among answered questions, unsupported answers per 100, false rejections, latency, token counts and peak VRAM. Publish counts and paired bootstrap intervals. Normalize numeric units, respect reference precision and score material qualitative claims blind to system labels. Label the earliest observable failure. Explicitly discuss small subgroups, single-model dependence, mapping gaps and single-reviewer limitations.

Use FinFIRST's atomic rubric for source, extraction and computation review. Pin source revisions and record terms for each artifact. FinRank uses CC BY-NC 4.0. TAT-QA specifies CC BY 4.0 for its dataset and lists MIT for repository code. Link source manifests and release only permitted fixtures. [FinRank](https://github.com/datanxt/FinRank) · [FinQA](https://github.com/czyssrs/FinQA) · [TAT-QA](https://github.com/NExTplusplus/TAT-QA#license) · [FinFIRST](https://huggingface.co/datasets/inclusionAI/FinFIRST) · [FinVeriQA](https://arxiv.org/abs/2611.25071)

## Learning agreement and release

The researcher makes the first evidence judgment and attempts the first lookup, retrieval metric, operation, verifier rule and scoring decision. Pseudocode is sufficient. AI prepares examples, gives one targeted hint at a time, reviews code, and automates batch work, caching, CI and charts. When asked for a worked solution, give it, then offer a neighboring transfer exercise. During debugging record expected behavior, observed behavior and a discriminating check. Start each block by recalling one earlier concept.

Use the notebook to record predictions, what would change them, observations, IDs and interpretations. Keep result interpretation and the first report draft in the researcher's words. Disclose AI assistance accurately.

For the secondary demo, use two synthetic CSVs with exact, duplicate and unmatched transactions. Deterministic matching proposes results and a person appends a review decision. Preserve source rows. Keep these cases outside benchmark scores.

Release when a reviewer can run an offline example, tests and report generation from a fresh clone, trace an answer to its original row or passage, and reproduce its calculation and headline metric. Include a success and at least two failure traces, an architecture diagram, limitations and a short presentation. Use observed outcomes for résumé claims. If results warrant more work, first expand the sample and add an independent reviewer, then replicate with another generator or test a targeted fix on fresh questions.
