# Interpret an ablation without overstating it

Keep question IDs, source pool, generator and prompt budget fixed. Change one component. Inspect retrieval, presented context and answer independently. Freeze test IDs before inference; tune using development records. A gold-context run diagnoses reasoning with supplied evidence and uses information unavailable in normal deployment.

Grounded accuracy counts correct fully supported answers over every selected question. If six of ten questions are answered, four answers are correct and three fully grounded, coverage is .6, conditional accuracy is 4/6, and grounded accuracy is .3. A system can improve conditional accuracy by abstaining more. It can also prevent unsupported answers while leaving grounded accuracy unchanged.

Read study.metrics, sample and scoring.score. Pair differences by question before bootstrapping. Resample entire question differences with replacement to retain correlation between methods. The measured Recall@10 interval for dense minus BM25 includes zero; a leaderboard ordering alone is insufficient for a superiority claim. Analyze retrieval experiment scope, repeated issuers and annotation uncertainty. Use the blind export and label each material claim before opening its method key.
