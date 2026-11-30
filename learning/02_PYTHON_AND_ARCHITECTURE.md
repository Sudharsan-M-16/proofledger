# Trace a Python object across boundaries

Read Source, Cell and Document in src/proofledger/evidence.py. A frozen dataclass gives a named immutable record. A row document owns a list of cells because retrieval commonly needs neighboring periods. parse takes verified source metadata, reads HTML bytes, checks SHA-256, then walks paragraphs and table coordinates. write_index serializes these objects as inspectable JSON; load_index reconstructs them. SQLite stores source versions, answer traces and resumable experiment records.

Follow cli.main → respond → verify → calculate. Inspect a fixture with pytest -k end_to_end -vv. A failed checksum is a source-level error; an unknown year becomes a question-level abstention; a failed network call becomes a runtime outcome. Mixing these cases hides where work is needed. Test behavior through inputs and outputs before mocking internal calls.

Practice: hand-write a dataclass containing only accession, period and amount. Serialize it, change the year and reload it. Compare stable source IDs against a list index that shifts when a preceding document is added. Explain why a local JSON index works at this scale and why a database is preferable for repeated concurrent writes.
