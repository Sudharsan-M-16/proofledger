"""Fetch the exact public research assets. Does not download a generator."""

import hashlib
import shutil
import subprocess
from pathlib import Path
from urllib.request import urlopen

from proofledger.retrieval import MODEL, TOKENIZER, WEIGHTS

REPOS = {
    "FinRank": ("datanxt/FinRank", "916dc27e77b90e294ea1b3a2cc5b0abcf07392d1", None),
    "FinQA": ("czyssrs/FinQA", "0f16e2867befa6840783e58be38c9efb9229d742", "dataset"),
    "TAT-QA": (
        "NExTplusplus/TAT-QA",
        "870accc41953dcde885aabeb963d94aabdc0fbc3",
        "dataset_raw",
    ),
}


def prepare():
    for name, (repo, rev, subset) in REPOS.items():
        dest = Path("data/vendor") / name
        if not dest.exists():
            dest.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", str(dest)], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(dest),
                    "remote",
                    "add",
                    "origin",
                    "https://github.com/" + repo + ".git",
                ],
                check=True,
            )
        actual = subprocess.run(
            ["git", "-C", str(dest), "rev-parse", "--verify", "HEAD"],
            capture_output=True,
            text=True,
        )
        if actual.returncode:
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(dest),
                    "fetch",
                    "--depth=1",
                    "--filter=blob:none",
                    "origin",
                    rev,
                ],
                check=True,
            )
            if subset:
                subprocess.run(
                    ["git", "-C", str(dest), "sparse-checkout", "set", subset],
                    check=True,
                )
            subprocess.run(
                ["git", "-C", str(dest), "checkout", "--detach", rev], check=True
            )
        elif actual.stdout.strip() != rev:
            raise ValueError(
                f"Unexpected revision in {dest}; preserve checkout and inspect"
            )
    MODEL.mkdir(parents=True, exist_ok=True)
    base = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/"
    for remote, digest in [("tokenizer.json", TOKENIZER), ("onnx/model.onnx", WEIGHTS)]:
        path = MODEL / Path(remote).name
        temp = path.with_suffix(".download")
        candidate = path
        if not path.exists():
            with urlopen(base + remote, timeout=90) as response, temp.open("wb") as out:
                shutil.copyfileobj(response, out)
            candidate = temp
        with candidate.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Checksum mismatch: {candidate}")
        if candidate == temp:
            temp.replace(path)


if __name__ == "__main__":
    prepare()
