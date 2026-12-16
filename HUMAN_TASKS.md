# Human research and learning handoff

Use the original local checkout. The review files contain benchmark material and stay local. The commands below are what Codex can run after receiving the corresponding human outputs.

## 1. Development answer review

**Why human review is needed.** A person must judge whether each answer is correct and whether its citations support every material claim. These judgments select the frozen configuration.

1. Open `data/work/review-answers-only/review.html` locally. Use the [independent scoring practice](learning/exercises/README.md) (exercises 13–15) and the [rubric](RESEARCH_PROTOCOL.md) first.
2. For each of the 79 drafts, check the question, reference, answer, citation IDs and excerpts. Set correctness and full support separately. Use notes for ambiguous issuer, metric, period, scope, units or calculation. Resolve any blank binary labels after adjudication.
3. Export `data/work/review-answers-only/review.completed.csv`. Keep the original CSV and assignment key untouched. Export at breaks. To restore a partial backup on another browser or machine, Codex can rebuild `review.resumed.html` with `uv run --locked python -m proofledger.review_workbench data/work/review-answers-only --resume PATH_TO_BACKUP`.

**Complete when** all 79 rows have both binary judgments and the 180-trial preflight reports zero pending. **Estimated effort** 2–4 hours. **Afterward** `./scripts/run_after_review.ps1 -Preflight`, then `./scripts/run_after_review.ps1` when the runtime is ready.

## 2. Evidence-mapping adjudication

**Why human review is needed.** Literal matches and ranked inspection leads do not establish that the issuer, reporting period, metric, and evidence span agree.

1. Open `data/work/mapping-adjudication-v2.json` alongside `data/work/mapping-adjudication-v2.csv`. Save a working copy as `data/work/mapping-adjudication-v2.completed.csv`. If you previously worked on version 1, carry over only decisions you can confirm against the version 2 packet.
2. Review all 38 cases, including eight unique exact candidates, two ambiguous cases and 28 unresolved cases. Use the original filing and the evidence location. Confirm period, units and coverage of the complete passage. Ranked leads and overlap lists help locate the evidence.
3. Set `decision` to `validated`, `rejected`, `ambiguous` or `unresolved`. For validated rows, paste the space-separated IDs of all indexed blocks needed for the span in `selected_block_ids`. Explain each decision in `notes`, including the source locator and any uncertainty. Keep every assignment row.

**Complete when** all 38 assignments have an explicit decision and notes. Uncertain cases can remain unresolved. **Estimated effort** 3–6 hours. **Afterward** `uv run --locked python scripts/evaluate_reviewed_filings.py data/work/mapping-adjudication-v2.json data/work/full-filing-development.json --worksheet data/work/mapping-adjudication-v2.completed.csv --require-complete`. This produces a development assignment diagnostic. A prospective question-level study uses its own roster.

## 3. Held-out answer review

**Why human review is needed.** Held-out correctness and evidentiary support require fresh judgments after the configuration and generation are frozen.

1. After Codex completes the 480 trial slots, open `data/work/review-heldout/review.html`. The compact view shows the drafts that need binary labels. Preserve the separate blind batch and keep condition assignments out of view.
2. Apply the same rubric without looking up the condition. Score every reviewable draft and export `data/work/review-heldout/review.completed.csv`. For numerical answers, mark numerical correctness only when metric, period, operands, formula and rounded value can be assessed. Count supported claim-to-excerpt links only after checking every citation in the draft. Leave unassessed optional fields blank. Preserve a copy of your original judgments as `data/work/review-heldout/first-review.csv` before resolving disagreements.

**Complete when** the scorer accepts the completed worksheet covering all reviewable drafts and the original key covers all 480 frozen slots. **Estimated effort** 3–10 hours, depending on draft count and complexity. **Afterward**

```powershell
uv run --locked python -m proofledger.scoring data/work/review-heldout --worksheet data/work/review-heldout/review.completed.csv --split generation --expected-trials 480 --output results/heldout-scored.json
uv run --locked python scripts/heldout_report.py
```

## 4. Independent second-reviewer validation

**Why another person is needed.** Independent judgments measure agreement and expose rubric ambiguities. A first reviewer or automated tool cannot supply that independence.

1. The runner prepares `data/work/review-heldout/independent/review.html` from the original blank compact held-out export. It sorts blind IDs as strings and samples up to 25 drafts without replacement using Python seed 42. Give the authorized reviewer only that offline page and the rubric. They should work independently in a separate browser profile.
2. Save their unmodified export as `data/work/review-heldout/independent/second-review.csv`. Compare first-pass judgments before discussing differences. Preserve both first-pass files. Record reasons for disagreements and resolutions in `data/work/review-heldout/independent/adjudication.md` and write final labels to the full `review.completed.csv`.
3. Ask a knowledgeable reviewer to assess the methodology, denominators, failure analysis and strength of the manuscript claims. Keep their dated comments with the local adjudication notes.

**Complete when** both first-pass files cover the sampled IDs, disagreements are resolved or explicitly documented, and independent feedback is recorded. **Estimated effort** 1?3 hours per reviewer plus coordination. **Afterward** Codex can include separate raw agreement rates and disagreement IDs in the private results using

```powershell
uv run --locked python -m proofledger.scoring data/work/review-heldout --worksheet data/work/review-heldout/review.completed.csv --first-review data/work/review-heldout/first-review.csv --second-review data/work/review-heldout/independent/second-review.csv --split generation --expected-trials 480 --output results/heldout-scored.json
uv run --locked python scripts/heldout_report.py
```

## 5. Personal technical learning

**Why it is personal.** You need to be able to reproduce and explain the decisions without assistance before describing the work as your own demonstrated skill.

1. Follow [the learning sequence](learning/00_START_HERE.md). Predict each trace or metric, run the check, then explain the difference. Try the exercises before opening the hints.
2. Add your own predictions, explanations and debugging observations to a personal copy of `learning/RESEARCH_NOTEBOOK.md`. Mark only skills you reproduced independently in your copy of `learning/MASTERY_CHECKLIST.md`.
3. Rehearse the [90-second demo and five-minute walkthrough](PORTFOLIO.md), then answer the [interview prompts](learning/09_INTERVIEW_PREPARATION.md) aloud.

**Complete when** you can explain an unfamiliar trace and interpret a paired result with its denominator and limitations. **Estimated effort** six 60–90 minute sessions plus rehearsal. **Afterward** reproduce the offline trace with `uv run --offline --locked proofledger ask "What was Apple's Services net sales growth from FY2023 to FY2024?" --index data/work/offline.json --engine rules` after preparing the offline index in [Reproducibility](REPRODUCIBILITY.md).
