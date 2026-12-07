"""Bounded CPU cross-encoder reranking with revision-bound score caching."""

import json
from pathlib import Path

import numpy as np

from .study import digest, save

REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
ASSETS = {
    "model.onnx": "c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}


class CrossEncoder:
    def __init__(
        self, assets=Path("data/models/reranker"), cache=Path("data/work/rerank-v1")
    ):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name, checksum in ASSETS.items():
            if digest((assets / name).read_bytes()) != checksum:
                raise ValueError(f"Unexpected cross-encoder asset: {name}")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.model = ort.InferenceSession(
            str(assets / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.tokenizer = Tokenizer.from_file(str(assets / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        self.cache = cache

    def scores(self, question, passages):
        key = digest(json.dumps([REVISION, ASSETS, 256, question, passages]).encode())
        path = self.cache / f"{key}.json"
        if path.exists():
            return json.loads(path.read_text())
        scores = []
        for start in range(0, len(passages), 8):
            encoded = self.tokenizer.encode_batch(
                [(question, p) for p in passages[start : start + 8]]
            )
            tensors = {
                "input_ids": "ids",
                "attention_mask": "attention_mask",
                "token_type_ids": "type_ids",
            }
            inputs = {
                item.name: np.array(
                    [getattr(e, tensors[item.name]) for e in encoded], dtype=np.int64
                )
                for item in self.model.get_inputs()
            }
            scores.extend(self.model.run(None, inputs)[0].reshape(-1).tolist())
        if len(scores) != len(passages) or not np.isfinite(scores).all():
            raise ValueError("Cross-encoder returned invalid scores")
        save(path, scores)
        return scores


def rerank(encoder, question, corpus, ranking, pool_size=20, *, fallback=False):
    if not 1 <= pool_size <= 100:
        raise ValueError("Rerank pool size must be between 1 and 100")
    head = ranking[:pool_size]
    try:
        scores = encoder.scores(question, [corpus[i] for i in head])
        if len(scores) != len(head) or not np.isfinite(scores).all():
            raise ValueError("Invalid reranking scores")
    except Exception as error:
        if not fallback:
            raise
        return list(ranking), type(error).__name__
    order = sorted(range(len(head)), key=lambda i: -scores[i])
    return [head[i] for i in order] + list(ranking[pool_size:]), None
