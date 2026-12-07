# ProofLedger AI research report

## Abstract and introduction

This local study evaluates recovery of supporting evidence and probes how financial claims fail after retrieval. BM25 had the highest mean Recall@10 among three tested retrievers on the official FinRank random test partition. Source reopening detected six deliberately constructed failure cases in the Apple fixture. A general improvement in end-to-end grounded answer accuracy remains an open question.

## Problem formulation and research questions

For a question, retrieve evidence and return a cited answer or abstention. A successful grounded answer requires a correct conclusion and adequate source support for every material claim. Ask separately whether retrieval recovered all evidence, whether the model selected the right operands, and whether an independent source check detected the earliest error.

## Related work

FinRank supplies a curated passage ranking stress test with manually identified positives and distractors. FinQA and TAT-QA provide arithmetic and table/text diagnostics. FinFIRST motivates a source-and-calculation rubric. FinVeriQA is a preprint studying provenance-aware verification. The implementation tests those ideas locally; a new verification algorithm has not been established. [FinRank release](https://github.com/datanxt/FinRank) · [FinQA](https://github.com/czyssrs/FinQA) · [TAT-QA](https://github.com/NExTplusplus/TAT-QA) · [FinFIRST](https://huggingface.co/datasets/inclusionAI/FinFIRST) · [FinVeriQA preprint](https://arxiv.org/abs/2611.25071)

## Methodology, architecture and experimental setup

Use the original random partition, 5,230 unique nonempty texts in release order, all 119 retrieval test questions, a separate 20-question development sample and 60 prospectively selected generation IDs. Score against all gold texts for a question. BM25 uses upstream-style word tokenization and Okapi scoring. MiniLM uses mean-pooled 256-token encodings and exact cosine similarity. Hybrid uses reciprocal rank fusion with constant 60. Stable corpus order breaks ties. A separate audit using the authors' NumPy default tie convention gives BM25 Recall@10 of 32.56%. Corpus preparation and ranking are pinned. The release description and exact implementation are in RESEARCH_PROTOCOL.md and ARCHITECTURE.md.

The corpus and generation experiments use different evidence settings. The source corpus includes Apple FY2024 and two JNJ filings (annual and quarterly). Its three indexes contain 1,337, 12,027 and 6,968 row/passage records respectively; these counts include presentation-oriented HTML rows. Of 2,322 benchmark passage assignments, conservative alignment produced 16 unique candidate locations, five ambiguous assignments and 2,301 unresolved assignments. Of the total, 2,047 lack a matching issuer/form in this catalog. These counts measure mapping coverage; they cannot support a broad full-filing accuracy claim.

## Metrics and retrieval results

The primary future endpoint is grounded answer accuracy over all evaluated questions. The completed held-out endpoint here is macro evidence Recall@K. Median and p95 search latency exclude initial index construction. Dense queries use CPU; the GPU serves Mistral.

| Method | Test Recall@3 | Recall@5 | Recall@10 | MRR | In-record nDCG@5 |
|---|---:|---:|---:|---:|---:|
| BM25 | .186 | .258 | .324 | .206 | .765 |
| MiniLM | .112 | .160 | .269 | .163 | .717 |
| Hybrid | .188 | .239 | .314 | .191 | .772 |

In-record ranking uses only a question's curated candidates and a corpus-ID tie break. Compare methods within the same setting. The 95% paired question-bootstrap interval for dense minus BM25 Recall@10 was −12.54 to +1.47 percentage points; for hybrid minus BM25 it was −6.86 to +4.62. Both include zero. [Per-question results](results/retrieval-rows.json) · [Timing table](results/retrieval.md) · [Paired intervals](results/paired-recall.json)

## Generation, ablations and failure analysis

- **Full filing.** On six Apple development lookups spanning two years, both K=3 and K=10 retrieved the intended statement row on all six, and the rule selector answered all six. These questions target the implemented grammar. The retrieved prompt can contain fewer rows than K due to the context budget.
- **Live failure and development change.** On the growth question, unconstrained Mistral emitted invalid aliases, then reversed authentic year columns. The verifier abstained. On a separate lookup, the older prompt proposed growth. The development change supplies the parsed operation and requested year order and constrains alias output to a schema. A live lookup then selected the correct cell. The rule calculation on the growth example is 12.87%. These individual examples do not quantify a population improvement.
- **Numeric diagnostics.** On three explicitly selected FinQA/TAT-QA development items with correct operands and operations supplied, Decimal replay matched all three references. The model scored 0/3 on the requested top-level numeric JSON field. Examining its nested result showed one correct numeric answer, one incorrect value (688.8 versus 688), and one unevaluated expression with the denominator reversed. Reporting only strict format accuracy would overstate arithmetic failure.
- **Verification.** On six controlled corruptions and one clean control, original-source checks rejected all six and accepted the clean control. Excerpt-only checks rejected three and accepted the clean control. Genuine wrong-period and wrong-metric cells failed semantic scope tests. An altered value, changed scale and invented ID survived shared-excerpt checks. Stress frequencies are constructed.
- **Resource measurements.** Local server 0.20.2, Mistral 7.2B Q4_K_M, 4,096 configured tokens and 384 predicted-token limit. Probes consumed 101 and 2,421 prompt tokens. The sampled device-wide maximum was 4,903 MiB while research work was active. This is an observed device measurement, not isolated model peak memory.
- **Matched text generation.** Completed the 20 × 7 model-only and retrieved development conditions. The model-only output set had 20 explicit abstentions. One top-10 hybrid call ended with the local connection closing. Its runtime failure remains in the denominator. The generated-progress artifact records per-configuration statuses, timing and tokens. Reviewable output is not automatically a correct answer.
- **Dependency replay.** A hypothetical increase of one USD million in 2024 Services sales changed the growth result from 12.8744% to 12.8756% at four decimal places. The 2023 lookup stayed valid. These are scenario outputs only.

## Limitations, discussion and future work

### Pre-evaluation evidence audit

On the same 20 development questions and 38 evidence assignments, the secondary locator searched checksummed filing HTML in document order and recorded endpoint XPaths, text slots, normalized offsets and token ranges. It recovered all four excerpts previously seen in flattened HTML. The Coterra excerpt crosses 24 table rows and 182 cells, including header text that the financial row index stores as metadata or omits. The three GM excerpts span 7–11 structural prose blocks. All four contain Inline XBRL wrappers. The earlier matcher only joined up to four blocks within one structural stream. The secondary locator preserved the original DOM order and existing retrieval IDs. It applied exact normalized token matching and kept signs, decimal magnitudes and currency symbols.

| Development outcome | Previous structured audit | With DOM locator |
|---|---:|---:|
| Unique exact locations | 2/38 | 8/38 |
| Questions with unique locations for every gold passage | 1/20 | 3/20 |
| Independently validated gold locations | 0/38 | 0/38 |

The six new locations include the four known failures and two previous fuzzy candidates. The final breakdown is eight unique exact proposals, one ambiguous exact result, one assignment with three fuzzy-only candidates and 28 unresolved assignments. Candidate filing coverage remains 38/38. For the unresolved assignments, the prior audit's table and prose anchors provide leads on representation and extraction, without establishing genuine absence or semantic equivalence. The six DOM locations sit outside the retrieval index and require a separate coverage rule before they can serve as retrieval labels.

Both previously located drafts still resolve in their pinned filing snapshots after the verifier checks for uniquely scoped structured spans. One comes from a Moderna annual filing and one from a Marathon Petroleum quarterly filing. The separate local packet includes candidate claims, source periods, accession numbers, excerpts and blank semantic labels. Location and source integrity are checked locally. Metric identity, units, number interpretation and claim entailment still require review. These two drafts contain no calculator output. Unavailable sources have their own outcome, separate from absent or ambiguous spans. No new model answers were generated. [Versioned audit](results/pre-evaluation-alignment.json)

### Span selection follow-up

#### Matched source-coverage replay

The same 20 development questions contained 38 gold-passage assignments. None supplied passage-level accession metadata. All 17 planned additions were downloaded, checked and indexed. This expanded the catalog from 5 to 22 filings and gave all 38 assignments at least one candidate filing by issuer, form and filing year, up from 16 of 38 (42.1%). Those metadata checks establish candidate availability. The filing can still be the wrong one for an individual passage.

| Development comparison | Assignments with candidate filing | Unique exact proposals | Unique fuzzy proposals | Ambiguous proposals | All gold uniquely mapped |
|---|---:|---:|---:|---:|---:|
| Five filings, legacy alignment | 16/38 | 0/38 | 0/38 | 1/38 | 0/20 |
| 22 filings, legacy alignment | 38/38 | 0/38 | 0/38 | 1/38 | 0/20 |
| 22 filings, normalized multi-block alignment | 38/38 | 2/38 | 2/38 | 2/38 | 1/20 |

Of 32 unresolved assignments in the last condition, four appeared in flattened HTML but failed indexed alignment. The four were long excerpts spanning tables or several paragraphs. Twenty unresolved assignments had table anchor signals, and 22 had prose anchor signals. These signals can overlap and indicate where to inspect extraction, transcription and layout. The audit has no confirmed genuine evidence-absence cases. Candidate precision awaits independent review.

In the original generation, 11 of 20 drafts were reviewable before excerpt verification and zero passed that verification. In the span run, 12 of 20 passed excerpt verification. On the identical 12 span drafts, the old catalog located zero, the expanded catalog with legacy matching located two, and the expanded catalog with the new matcher located two. The last condition left eight selected spans unlocated and two questions without an identifiable issuer. Nine of the 12 drafts had no labeled gold excerpt ID in the prompt. The other three cited all their presented gold IDs. This is a retrieval and selection diagnostic, and it says nothing about whether a cited span entails a claim. The span run did not invoke the calculator. Its cached median generation time remained 9.05 seconds. No grounded-answer accuracy estimate was produced.

The single completely mapped development question is a diagnostic case. It cannot support a general full-filing Recall@10 estimate. The 60 held-out generation questions remain sealed. The protocol describes a prospective complete-filing evaluation with human-validated accession and passage annotations. [Matched audit and individual outcomes](results/development-source-audit.json) · [Evaluation protocol](RESEARCH_PROTOCOL.md)

We reran the same 20 development questions with the same model digest and retrieved text. This exploratory run changed how the model saw evidence and required it to select span IDs through a JSON schema. Python resolved those IDs to source text and preserved the signs of printed numbers. Twelve drafts passed the excerpt check and remained eligible for human review. Five abstained and three produced invalid output. None of the twelve passed the independent source-span check. Ten questions had no identifiable issuer in the local catalog. The selected quotes for the other two were absent from the corresponding snapshots. Median generation time was 9.05 seconds per question, including retries, and the largest prompt used 3,445 tokens. No model output invoked the calculator in this run. [Development trial outcomes](results/span-verification-pilot.json)

The five-filing mapping audit found 18 unique and eight ambiguous automatic alignments among 2,322 assignments. No sampled development or retrieval-test question had every gold passage uniquely mapped, so the full-filing audit has no Recall@10 estimate. The stricter audit applies issuer, form and filing-year restrictions and checks exact accession where supplied. A separate numeric cross-check matched Devon's rendered 2024 net earnings of 2,891 million USD to the Inline XBRL fact for the same annual reporting period. Both representations come from the same pinned filing snapshot. [Filing mapping audit](results/filing-mapping-v2.json) · [Devon XBRL cross-check](results/xbrl-devon-pilot.json)

The provisional BM25 calculator condition produced 11 reviewable drafts and nine abstentions. Gold-evidence generation produced 12 reviewable drafts and eight abstentions. A matched replay sent each identical calculator draft to the excerpt and source-check paths. All 11 drafts failed the verbatim-quote gate before source lookup; the nine initial abstentions remained abstentions. This development experiment therefore has **zero final coverage** under both strict checkers. It cannot estimate an independent-source advantage. This negative result and the controlled corruption test measure different failure modes. [Matched transitions](results/verifier-replay.json)

An additional exploratory metadata diagnostic recognized explicitly written ticker symbols or a filing-year phrase in 29 of the 119 test questions. Using only those query-derived restrictions with BM25 produced macro Recall@10 of 0.400 on the same pool. The remaining questions used unrestricted ranking. This analysis uses curated corpus metadata and was run after the main comparison. Validate it on fresh issuer-held-out data before treating it as a selected improvement.

Five inspected model-only development cases illustrate the difference between an incorrect claim and abstention. The CTRA response declined to identify commodity indices; the GM revenue response offered broad segment categories without grounding the amortization treatment; the Merck response substituted a general discussion for issuer-specific tax details; the Ford draft guessed ISO 27001 where the reference identified NIST; the GM legal-officer response declined to name the individual. All five carried the model's missing-evidence flag. These are Codex inspections, separate from blinded human scoring.

The main scientific bottleneck is original-source coverage and independently scored answers. A checksum detects byte drift but cannot authenticate a mirror relative to the regulator. The parser and verifier share extraction logic and can share a failure. Authentic wrong-period evidence is distinct from edited text. Correcting retrieval, operand order and abstention policy requires separate measurements. See LIMITATIONS.md for scope and parser constraints.

Complete blinded binary labels, audit mappings across issuers, freeze the development-selected retrieval configuration and run held-out generation. Seek a second reviewer on a subset. A workshop claim should await those results and a comparison against a meaningful independent baseline. The optional graphical interface follows the research deliverables.

## Reproducibility, references and assistance

Use REPRODUCIBILITY.md for installation, raw-data manifests, live experiments and offline report regeneration. Exact derived artifacts are under results/. DATA_SOURCES.md lists primary references and terms. AI_ASSISTANCE.md explains what Codex authored and measured. Human-reviewed qualitative results and a final end-to-end effect estimate are pending.

## December release diagnostics

The six recovered DOM spans have 2,905 tokens. Of these, 39 lack an indexed block owner. Only one span has complete structural overlap. This measures source position coverage. Full-filing recall still requires validated mappings and a prespecified scoring rule.

On identical Apple proposals, excerpt verification rejected 7/11 constructed corruptions and pinned-source verification rejected 11/11. Both accepted 2/2 clean cases. Annual Inline XBRL fact checks for Devon and Coterra matched the expected values. Wrong units and periods returned missing, and incorrect scale returned mismatch. These are controlled cases. Inline XBRL and rendered HTML represent the same disclosure. [Diagnostic records](results/release-diagnostics.json)

The analyst run reproduced 12.87% Services growth and FY2024 consolidated gross, operating and net margins of 46.21%, 31.51% and 23.97%. Services operating income is unavailable in this workflow. [Analyst trace](results/analyst-apple.json)

## Development engineering follow-up

The CPU cross-encoder ran on the original 20 development questions using candidate pools of 20. BM25 Recall@10 went from 31.67% to 30.00%, dense from 23.33% to 25.00%, and hybrid from 23.33% to 18.33%. Mean MRR fell in all three comparisons. Gold ranked first in 13/20 annotated hard-negative pools with hybrid and 10/20 after reranking. Mean extra CPU time was 0.58–0.62 seconds per query. Loading cached dense embeddings and rebuilding BM25 took 1.50 seconds. The dense matrix occupied 8,033,280 bytes. These development results support keeping reranking out of the original study. [Detailed rows](results/rerank-development-v1-k20.json)

Supplementary DOM blocks reduced unowned tokens from 39 to zero across the six recovered spans. Complete structural ownership rose from one to six spans. The count of unique exact gold mappings remains eight of 38. The assignment audit retains candidate accessions, earlier extraction signals and unresolved statuses. A structural owner alone does not establish semantic support. [Structural audit](results/development-structural-v2.json)

At December 31, 2024, Devon and Coterra had current ratios of 1.0357 and 2.9234, working capital of USD 118 million and USD 2.185 billion, and reported long-term-debt-to-parent-equity ratios of 0.6128 and 0.2694. Both free-cash-flow requests abstained because the required standardized PP&E payment fact was unavailable. In-process API smoke requests took approximately 0.38 seconds for Apple growth, 0.52 seconds for the two-issuer balance comparison, and 0.35 seconds for the unsupported question. These are single-request observations. [Financial traces](results/fundamentals-development.json) · [API smoke](results/gap-api-smoke.json)
