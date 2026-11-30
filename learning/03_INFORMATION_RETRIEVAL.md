# Work a ranking by hand

A token is a normalized unit used for matching. The sparse baseline lowercases text and extracts word tokens. BM25 weights scarce terms using inverse document frequency, saturates repeated occurrences, and adjusts for document length. A typical term contribution is IDF × tf × (k1 + 1) / (tf + k1 × (1 − b + b × length / average_length)). With tf=2, k1=1.5, b=.75 and average-length text, the multiplier is 5/3.5. Check rank_bm25 for its specific IDF floor.

In retrieval.Encoder, MiniLM converts tokens to vectors. The mask excludes padding from the mean. Dividing a vector by its Euclidean length makes its dot product with another normalized vector equal cosine similarity. For (3,4) and (0,1), cosine is .8. Every corpus vector is searched exactly. Token truncation at 256 can remove a relevant sentence at the end of a long passage.

RRF sums 1/(60+rank) across lists. A document ranked second by both receives 2/62; a document ranked first and hundredth receives 1/61 + 1/160. Fusion can change the first hit without retrieving all evidence. Read retrieval.py and inspect results/retrieval-rows.json. Compute Recall@3 for one gold in two retrieved golds' target set of size two: one recovered out of two is .5, while hit@3 is 1. Debug a miss by recording token overlap, dense truncation and gold rank independently.
