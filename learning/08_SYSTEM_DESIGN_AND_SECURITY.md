# Follow the trust boundaries

The source cache, parser, retrieval index, model output and verifier have separate failure modes. Raw HTML is parsed as data. Generation uses a loopback model and the only calculation mechanism is a finite operation dispatcher. Unknown citations, malformed JSON and nonnumeric operands cannot authorize code execution. Instructions embedded in documents may still mislead a language model, so structural checks and source reopening are essential.

The local researcher controls index paths and manifests. Checksums supplied by an untrusted author cannot authenticate that author. Keep generated data and private configuration out of Git. Cache immutable snapshots and use short database transactions so one interrupted question does not invalidate earlier results. Inspect acquisition retry behavior for 403, 429 and server failures.

Exercise: draw the paths for an altered cache file, a changed excerpt, an authentic wrong period and a text-only claim. At each boundary identify the first component able to detect it and a residual failure. Compare exact cosine search to an approximate index in memory, speed and reproducibility.

Follow `api.py` from request schema through pinned index checks to the domain function. Run the documented local API demo and predict the status code for a malformed year and for a valid request with a missing snapshot. Check `qa.ledger` for the trace write, then `generation.database` and `generate_study` for the study primary key and per-trial commit. In a scratch SQLite copy, repeat an insert with the same key and explain why it fails. An interruption after a committed trial can skip it. An inference interrupted before durable commit can need to run again.
