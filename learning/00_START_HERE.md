# Study ProofLedger in execution order

Use six 60–90 minute sessions: financial lookup and Python objects; passage ranking; local generation; arithmetic and verification; experiment design; independent modification and presentation. Prerequisites are Python lists/dictionaries, functions, fractions and a terminal. Learn SQLite SELECT and pytest fixtures during session two.

Start with exercises 1 and 2 before reading their solutions. Run the offline commands in REPRODUCIBILITY.md. Predict the value, source ID and verification outcome before opening the trace. Read one function at a time, write its input and output on paper, then make one incorrect input intentionally and predict the error. Keep a notebook of predictions and observations. At the next session reconstruct yesterday's example without consulting the implementation.

A mastery check is an unfamiliar example. Retrieve Products after studying Services; change a period after testing a unit; score a two-passage question after scoring a one-passage question. Completing the repository does not complete your checklist.

For an independent source exercise, reproduce one current ratio from its tagged operands. For an alignment exercise, compare an exact locator with a BM25 inspection lead and write down what would establish the correct period and metric. The inspection leads are candidates for review. [Audit and outcomes](../EXPERIMENTS.md)

| Session | Read and follow the code | Independent practice and debugging |
| --- | --- | --- |
| 1. Filings and extraction | [Financial foundations](01_FINANCIAL_FOUNDATIONS.md), [Python objects](02_PYTHON_AND_ARCHITECTURE.md), `evidence.py` and `xbrl.py` | Trace an unfamiliar fact. Test a quarterly versus year-to-date scope mistake |
| 2. Retrieval | [BM25, cosine, fusion and reranking](03_INFORMATION_RETRIEVAL.md), `retrieval.py` and `rerank.py` | Exercises 2, 3 and 8. Find whether tokenization, truncation or the candidate cutoff caused a miss |
| 3. Generation | [Local RAG](04_LLMS_AND_RAG.md), `qa.py` and `generation.py` | Exercise 4. Compare ranked against shown excerpts and reproduce the bounded schema repair |
| 4. Arithmetic and provenance | [Decimal](05_FINANCIAL_REASONING.md), [Source verification](06_VERIFICATION_AND_PROVENANCE.md), `calculator.py`, `sourcecheck.py` and `fundamentals.py` | Exercises 5–7 and 16. Diagnose the difference between a changed number and an authentic wrong period |
| 5. Evaluation | [Research methods](07_RESEARCH_METHODOLOGY.md), `study.py` and `scoring.py` | Exercise 10 and independent scoring examples 13–15. Recompute a paired difference and identify its denominator |
| 6. System and interview | [System design](08_SYSTEM_DESIGN_AND_SECURITY.md), [interview prompts](09_INTERVIEW_PREPARATION.md), `api.py` and the trial ledger | Exercises 9 and 11. Predict what survives interruption, then rehearse the demo |

Use the [practice hints](solutions/practice.md) and [interview answers](solutions/interview.md) after your attempt. Keep personal progress in your own checklist.
