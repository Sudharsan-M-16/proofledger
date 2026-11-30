"""Sparse ranking and local mean-pooled MiniLM with exact cosine search."""

import hashlib
import re
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

MODEL = Path("data/models/minilm")
WEIGHTS = "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452"
TOKENIZER = "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"


def tokens(text):
    return re.findall(r"\w+", text.lower())


def order(scores):
    return np.argsort(-np.asarray(scores), kind="stable")


class Sparse:
    def __init__(self, documents):
        self.index = BM25Okapi([tokens(t) for t in documents])

    def rank(self, query):
        return order(self.index.get_scores(tokens(query)))


def fusion(*rankings):
    scores = np.zeros(len(rankings[0]))
    for ranking in rankings:
        scores[ranking] += 1 / (61 + np.arange(len(ranking)))
    return order(scores)


class Encoder:
    def __init__(self, directory=MODEL):
        from onnxruntime import InferenceSession, SessionOptions
        from tokenizers import Tokenizer

        for name, digest in [("model.onnx", WEIGHTS), ("tokenizer.json", TOKENIZER)]:
            with (directory / name).open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError(f"Unexpected MiniLM revision: {name}")
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        options = SessionOptions()
        options.intra_op_num_threads = 4
        self.session = InferenceSession(
            str(directory / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def encode(self, texts):
        batches = []
        for start in range(0, len(texts), 16):
            encoded = self.tokenizer.encode_batch(texts[start : start + 16])
            mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
            ids = np.array([e.ids for e in encoded], dtype=np.int64)
            inputs = {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            }
            hidden = self.session.run(
                None, {i.name: inputs[i.name] for i in self.session.get_inputs()}
            )[0]
            weights = mask[:, :, None].astype(np.float32)
            pooled = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
            batches.append(
                pooled
                / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
            )
        return np.concatenate(batches)
