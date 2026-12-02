# Independent challenges

1. Locate FY2023 Products cost of sales in Apple's original cached statement. Record accession, period, parent label, value, scale and a distractor. Cover the adjacent-year column before checking yourself.
2. Implement term-overlap ranking on three row sentences, then show how repeating a generic term affects it.
3. Implement Recall@K on two gold IDs; test zero hits and duplicate IDs.
4. Assemble a minimal two-excerpt RAG prompt. Predict which header omission will matter, then test the prediction locally.
5. Implement percentage-point change with Decimal and test the 20% to 25% case.
6. Diagnose both operand requests in results/apple-demo.json. Distinguish malformed references from correct references in the wrong order.
7. Write a wrong-period test using an authentic FY2023 cell in a FY2024 question.
8. From results/retrieval-rows.json choose one development dense miss. Trace the retrieved text using the pinned pooled-text ordering in study.py.
9. Explain a fresh trace from the CLI without looking at source code, then verify your interpretation.
10. Use results/paired-recall.json to write a one-sentence finding and a limitation.
11. Add an independent test for year-to-date versus quarterly duration. Make one small parser change and explain which existing behavior must stay stable.
12. In `results/development-source-audit.json`, find a question with a unique multi-block proposal. Locate both blocks in the pinned filing and decide whether the issuer, year, passage and table scope agree. Record your decision in the local alignment packet and explain how an exact text match can still miss the intended fiscal scope.
13. Practice blind scoring with a synthetic revenue question asking for FY2024. The FY2024 fact is 120 million USD and the FY2023 fact is also 120 million USD. An answer of 120 citing 2023 is correct and unsupported. An answer of 210 citing 2024 is incorrect and unsupported. An answer of 120 citing 2024 is correct and supported. If the excerpt lacks a heading showing the year, leave support blank and record the missing context for adjudication.
14. Suppose a reference requires net income in USD millions. A candidate gives the exact figure from the consolidated statement but also claims revenue doubled. The excerpt only shows net income. Score the required figure and consider whether the extra revenue claim is material. Full support fails if a material added claim lacks evidence.
15. For a growth question, the source reports 80 in FY2023 and 100 in FY2024. An answer of 20% cites both facts but uses the later value as the denominator. The cited rows are authentic, and the derived answer is incorrect and unsupported. The same calculation with the earlier value yields 25%.
16. Use one Coterra DOM locator to find its first and last text node. Identify which table header must be read before deciding whether a tagged value supports a financial claim. Record how many rows the excerpt crosses and why the four-block matcher could miss it.

Use starter.py as scratch space. Pair factual answers with locators. Label work completed with help separately from independent work.
