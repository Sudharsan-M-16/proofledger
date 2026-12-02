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

December 2 follow-up completed 20 development-only span-selection trials and replayed their source checks against five checksummed filings. Twelve proposals passed the excerpt check, while zero passed the independent source-span check. The mapping audit and Devon Inline XBRL cross-check are reproducible using REPRODUCIBILITY.md. The current regression suite has 25 tests. The compact review is at data/work/review-answers-only/review.csv and requires 79 answer reviews while retaining the original denominator of 180 trials. No reviewer labels were entered by Codex.

Release verification on December 1, 2026: 20 offline tests passed with Ruff clean. All 180 development generation trials finished (140 baseline, 20 provisional calculator and 20 gold-evidence trials). The blinded local worksheet has 180 entries and zero human labels. The matched verifier replay retained all 20 initial outcomes, rejecting 11 drafts for insufficient quotation. No final held-out generation score exists.

The existing on-machine model is Mistral. The Qwen smoke test belongs to an earlier environment. Local inference uses no paid provider. Restore research assets with scripts/prepare_research.py. Review progress from results/generation-progress.json or run scripts/audit_development.py. Stored trials live in ignored data/work/generation.sqlite3; exact reruns retain finished rows. The initial seven development conditions completed 140 trials, including one runtime failure on a top-10 hybrid request. The additional calculator and gold runs are development diagnostics. Published results distinguish verified outcomes from pending scientific claims.

The next human-dependent step is the binary blind review. Use data/work/review-final/review.csv on this machine once exported, or generate a fresh review directory with the command in REPRODUCIBILITY.md. Keep the key out of sight. The 60 held-out generation questions remain unscored. Raw benchmark data, model weights, operator contact details and review sheets are excluded from the private GitHub repository.

See NEXT_STEPS.md for the sequence after scoring. Tests use fully offline fixtures after dependency installation. CI checks Windows and Ubuntu. Use the Actions tab for the current commit's outcome.
