# Architecture and trace inspection

~~~mermaid
flowchart LR
    Source[Immutable HTML and source manifest] --> Parser[DOM parser]
    Parser --> Index[Row and paragraph index]
    Index --> Retrieve[Ranked evidence]
    Retrieve --> Model[Local model or rules]
    Model --> Check[Check claim scope and cell IDs]
    Source --> Reopen[Reopen by checksum]
    Reopen --> Check
    Check --> Calculator[Decimal replay]
    Check --> Abstain[Abstain with finding]
    Calculator --> Ledger[SQLite run ledger]
    Abstain --> Ledger
    Ledger --> Review[Append human review]
~~~

A source version carries issuer, CIK, accession, dates, actual origin and hash. HTML is authoritative only for the particular snapshot. The parser assigns row-group and header context to cell values. The JSON index is a rebuildable derivative. Source-mode verification reparses the cached bytes independently of that index. Research benchmarks additionally have a pooled text corpus with integer IDs, evaluation-only relevance assignments, and append-on-completion SQLite checkpoints.

Read the successful trace in results/schema-lookup.json. BM25 returned row candidates for Apple Services sales. The prompt contained row text and aliases such as e1. Mistral selected lookup(e1). Python resolved that alias to t22/r5/c3, checked the original cell and year-ended header, normalized 96,169 millions and emitted 96,169,000,000.00 USD. The full code path is cli.main → qa.respond → qa.verify → calculator.calculate → qa.ledger.

Read the earlier failed trace in results/apple-demo.json. A growth request initially contained descriptive strings in the alias list. Its repair selected valid cells in descending year order. Checking the intended 2023→2024 order rejected the result. With the rule selector, those same sources yield 12.87%. For qualitative claims, the verifier can locate a quote and withhold the draft for human entailment review.

JSON keeps small indexes inspectable; SQLite transactions keep independent run records durable. Exact vector search enables a complete ordering for a small pooled corpus. Its memory and time costs grow linearly with corpus size. The sampled calculation graph in diagnostics.py reuses source cell IDs and selectively replays affected calculations. Synthetic reconciliation uses the same run and review ledger.
