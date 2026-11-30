"""Isolated generation probes; memory sampling includes other GPU users."""

import json
import subprocess
import threading
import time
from pathlib import Path
from urllib.request import urlopen

from proofledger.qa import generate
from proofledger.study import save


def main():
    samples = []
    stop = threading.Event()

    def monitor():
        while not stop.is_set():
            mem = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.used",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
            )
            if mem.returncode == 0:
                samples.append(int(mem.stdout.splitlines()[0]))
            stop.wait(0.3)

    thread = threading.Thread(target=monitor)
    thread.start()
    try:
        runs = []
        for repeats in [20, 600]:
            prompt = (
                "Table row reference. " * repeats
                + " Return JSON containing the word READY."
            )
            r = generate(prompt, "Reply briefly in JSON.")
            runs.append(r)
    finally:
        stop.set()
        thread.join()
    save(
        Path("results/runtime.json"),
        {
            "server": json.load(urlopen("http://127.0.0.1:11434/api/version")),
            "runs": runs,
            "peak_device_mib_sampled": max(samples, default=None),
            "samples": len(samples),
            "timestamp_unix": time.time(),
            "note": "Device-wide sampled maximum. Concurrent study may affect timing.",
        },
    )


if __name__ == "__main__":
    main()
