# Engineering decisions

1. Use the available Mistral 7.2B Q4_K_M. Qwen from the earlier session was absent on reinspection. Do not compare the earlier smoke test to Mistral scores.
2. Use ONNX CPU MiniLM with attention-mask mean pooling, normalized exact cosine search and resumable embeddings. This limits GPU contention with Ollama.
3. Preserve the published FinRank passage pool and split assignments. Use deterministic stable corpus-index ties in the main evaluation. The ranking audit separately evaluates the upstream BM25 tie convention.
4. Treat a source's hash and download origin as separate metadata. The verified mirror copy is distinguishable from the official HTTP source.
5. Strict, machine-verifiable filing answers cover specific Apple annual lookups and growth. General questions can produce reviewable drafts. This bounds the semantic scope of automatic acceptance.
6. Keep the interactive surface in the CLI. Complete scoring and improve source coverage before investing in a separate UI. The synthetic CSV example reuses the ledger without affecting benchmark scores.
7. GitHub repository is private. Commit executable code, releasable fixtures, derived evaluation results and study documentation. Preserve raw data, model files and human labels locally.
