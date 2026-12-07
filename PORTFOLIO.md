# Portfolio demonstration

ProofLedger is a local financial evidence QA research system for reviewers, research engineers and analysts who need auditable source-to-answer chains. Its practical application is an analyst workbench with human-controlled reconciliation review. A potential larger product would need better source coverage, table handling and validated semantics.

**90-second demo.** Run the README offline growth query. Point out the two source cells, earlier/later period order, normalized operands and 12.87% result. Open results/apple-demo.json and show the model's reversed inputs being rejected. Finish with the held-out retrieval chart and explain why it measures evidence recovery rather than answer accuracy.

**Five-minute technical demo.** Show the repository lockfile, source and mirror checksums, paragraph and cell locators, evidence shown after context budgeting, the ledger and structured abstention. Change the hypothetical operand in diagnostics.py and predict which calculation remains unchanged. Show paired retrieval intervals and the missing full-filing mappings. Ask the audience how they would measure false rejection.

For the 90-second version, spend 20 seconds on the question and result, 30 on the two source cells and Decimal replay, 20 on the reversed-operand rejection and 20 on the measured retrieval scope. For the five-minute version, use one minute each for source identity, ranking and context, verification, the API and SQLite trace, and experimental design. End with the negative hybrid reranking result and the human-scoring gate for grounded accuracy.

**Résumé bullet templates grounded in observed work**

- Built a local SEC-filing QA prototype using Mistral, BM25/MiniLM retrieval, source-linked Decimal arithmetic and reproducible evidence traces.
- Evaluated three retrieval systems on 119 held-out FinRank questions across a 5,230-passage corpus and quantified paired question-level uncertainty.
- Implemented controlled source-verification tests for wrong periods, units, citations and altered values, with selective replay of dependent calculations.

Use personal wording only after independently reviewing and reproducing the components. Defer any quantified claim about grounded-answer improvement until blinded held-out scoring is complete. Interview prompts and their separate answer key are in learning/09_INTERVIEW_PREPARATION.md.

For the extended demonstration, compare Devon and Coterra current ratios using the pinned 2024 filings. Show the dated current asset and liability fact IDs before revealing 1.0357 and 2.9234. Use the unavailable PP&E fact to explain a legitimate free cash flow abstention. [Financial traces](results/fundamentals-development.json)
