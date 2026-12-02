# Next research and engineering actions

1. Open `data/work/review-answers-only/review.html` and label correctness and support for the 79 blinded drafts. Export `review.completed.csv` into that folder. The scoring gate validates all 180 trial assignments.
2. Check the saved labels with `./scripts/run_after_review.ps1 -Preflight`, then run `./scripts/run_after_review.ps1` to score development, freeze and run or resume the 60 held-out generation questions. Follow the separate review and aggregation commands in REPRODUCIBILITY.md.
3. Inspect the DOM locations in `data/work/dom-alignment-review.json` and the two saved drafts in `data/work/source-semantic-review.json` for the separate full-filing study. Verify issuer, form, period and claim support. Follow the prospective sampling and annotation requirements in RESEARCH_PROTOCOL.md.
4. Increase source-verifier coverage beyond the small annual Apple grammar with independent financial examples, then test on new cases. Add verified XBRL cross-checks and complex rowspan cases. Treat GUI work as a later deliverable.
5. First independent exercise: find FY2023 Products cost of sales in the original Apple statement, record the two-dimensional row and column address, and explain one plausible adjacent-cell error. Begin with learning/00_START_HERE.md.
