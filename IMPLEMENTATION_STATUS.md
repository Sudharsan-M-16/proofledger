# Implementation and recovery checkpoint

## Tested and committed

| Area | Evidence and commands | Remaining work |
|---|---|---|
| Packaging, cache and ingestion | uv.lock, CI, fixtures, filing.py, acquire.py; ingest and three-source corpus rebuild exercised. Existing Apple cache retained. | Live EDGAR adapter needs a real SEC_USER_AGENT contact; the three mirror sources work without one. |
| HTML extraction and source mapping | evidence.py, mapping.py, results/filing-coverage.json. Parsed two 10-Ks and one 10-Q. Stable source-derived cell IDs verified. | Independent audit of unique alignments, multi-block alignment, XBRL and additional issuers. |
| Ranking | retrieval.py, study.py, complete per-question artifacts. BM25, MiniLM and RRF on 119 test and 20 development questions. Ranking audit and explicit metadata filtering also ran. | Extend full-document retrieval scoring as enough reviewed evidence mappings become available. |
| Local QA and arithmetic | qa.py, calculator.py, benchcalc.py, real and offline traces. Run the README example and scripts/numeric_pilot.py. | Broaden independently supported question types and formula families. |
| Verification, graph and review | diagnostics.py, sourcecheck.py, results/stress.json, CLI trace/review and synthetic reconciliation. | Blinded semantic adjudication and issuer-diverse evaluation. |
| Study runner | SQLite question-level commits, fixed 20/60 ID manifests, blinded CSV export, score aggregation, configuration freeze, report and plot generation. | Complete human development labels, then freeze and evaluate held-out generation. |
| Learning and portfolio | learning/, PORTFOLIO.md, EXPERIMENTS.md and reproduction guide. Human mastery columns are blank. | User exercises, interview rehearsal and independent interpretation. |

## Resume

December 3 pre-evaluation checkpoint. The catalog is still 22 filings, and the development audit now records 8/38 unique exact proposals, including 6 stable DOM spans, and 3/20 questions with every passage located. Mapping precision and full-filing Recall@10 await validated human annotations. The two cached drafts are packaged for separate source-semantic review. The original 79-draft worksheet and 180-trial roster were verified against saved records. The 60 held-out IDs are unchanged and the actual database has zero held-out trials.

All 38 tests passed with Ruff clean. The offline Apple example returned 12.87%. A synthetic 479-slot study was blocked from review export and scoring, and a 480-slot study passed the completion checks. The PowerShell workflow also passed an interruption and resume simulation. The live workflow is waiting for completed human labels.

The highest-value next action is human review in `data/work/review-answers-only/review.html`. Export labels to `review.completed.csv`, check `./scripts/run_after_review.ps1 -Preflight` and run the same script without the preflight switch to score, freeze and start the held-out workflow. Its export and aggregation require all 480 frozen slots.

December 2 research-readiness checkpoint. All 17 accession-specific additions are cached with SHA-256 receipts. The active development audit compares the 22-filing catalog against the historical five-filing catalog. Cached proposals were replayed on the same 20 development questions. Two selected drafts were located in original filing snapshots and still require semantic scoring. Two of 38 gold assignments have unique exact multi-block proposals and two have unique fuzzy proposals awaiting review. Full-filing Recall@10 and held-out grounded accuracy are still pending.

Verification at this checkpoint passed all 32 tests, including a simulated frozen run where an identical calculator proposal fed both verifiers and resumed without repeating inference. The offline Apple calculation returned 12.87%. The held-out manifest still contains the same 60 distinct IDs and the actual trial database contains only the 180 original development trials.

Open `data/work/review-answers-only/review.html` to score the 79 drafts with system labels hidden. Save its export as `data/work/review-answers-only/review.completed.csv`. Then run `./scripts/run_after_review.ps1` to score the 180-trial assignment, freeze the configuration and resume the held-out study. The local `data/work/development-alignment-review.json` contains the separate mapping review packet. Raw filings and review data remain local.

December 2 follow-up completed 20 development-only span-selection trials and replayed their source checks against five checksummed filings. Twelve proposals passed the excerpt check, while zero passed the independent source-span check. The mapping audit and Devon Inline XBRL cross-check are reproducible using REPRODUCIBILITY.md. The current regression suite has 25 tests. The compact review is at data/work/review-answers-only/review.csv and requires 79 answer reviews while retaining the original denominator of 180 trials. No reviewer labels were entered by Codex.

Release verification on December 1, 2026: 20 offline tests passed with Ruff clean. All 180 development generation trials finished (140 baseline, 20 provisional calculator and 20 gold-evidence trials). The blinded local worksheet has 180 entries and zero human labels. The matched verifier replay retained all 20 initial outcomes, rejecting 11 drafts for insufficient quotation. No final held-out generation score exists.

The existing on-machine model is Mistral. The Qwen smoke test belongs to an earlier environment. Local inference uses no paid provider. Restore research assets with scripts/prepare_research.py. Review progress from results/generation-progress.json or run scripts/audit_development.py. Stored trials live in ignored data/work/generation.sqlite3; exact reruns retain finished rows. The initial seven development conditions completed 140 trials, including one runtime failure on a top-10 hybrid request. The additional calculator and gold runs are development diagnostics. Published results distinguish verified outcomes from pending scientific claims.

The next human-dependent step is the binary blind review. Use data/work/review-final/review.csv on this machine once exported, or generate a fresh review directory with the command in REPRODUCIBILITY.md. Keep the key out of sight. The 60 held-out generation questions remain unscored. Raw benchmark data, model weights, operator contact details and review sheets are excluded from the private GitHub repository.

See NEXT_STEPS.md for the sequence after scoring. Tests use fully offline fixtures after dependency installation. CI checks Windows and Ubuntu. Use the Actions tab for the current commit's outcome.

## December 7 release checkpoint

See COMPLETION_MATRIX.md and results/release-baseline.json. The analyst and API are outside the FinRank runner. Preflight still reports 79 pending labels over 180 development trials. The held-out roster remains sealed.

The gap-closure follow-up implemented and measured CPU reranking, full DOM token ownership on the six diagnosed spans, new balance-sheet and cross-company calculations, and request-to-ledger API integration. The 20-question reranking result was negative for hybrid, with additional CPU latency. The original 79 human labels are still pending. The study manifest and trial database remain unchanged. See EXPERIMENTS.md for measurements and REPRODUCIBILITY.md for exact commands.

The audited public release and its automation preserve the original study. The release preflight matched the saved 180-trial fingerprint, 60 fixed held-out IDs, original blind assignment, pooled inputs and 22 filing checksums. The 38-case local packet includes the eight automatic exact proposals as items requiring human judgment. With zero validated mappings, the full-filing assignment diagnostic reports unavailable recall. [Human research and learning handoff](HUMAN_TASKS.md)
