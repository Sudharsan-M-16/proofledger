import json
import runpy
from pathlib import Path

import pytest

from proofledger import generation


def test_report_requires_complete_matching_freeze(tmp_path, monkeypatch):
    script = Path("scripts/heldout_report.py").resolve()
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "results"
    root.mkdir()
    (tmp_path / "EXPERIMENTS.md").write_text(
        "Offline prior report fixture.", encoding="utf8"
    )
    progress = {"complete": False, "freeze_sha256": "frozen-fixture"}
    monkeypatch.setattr(generation, "heldout_progress", lambda: progress)
    with pytest.raises(SystemExit, match="480"):
        runpy.run_path(str(script), run_name="__main__")
    progress["complete"] = True
    (root / "generation-freeze.json").write_text('{"k":3}')
    scores = {"freeze_sha256": "stale"}
    path = root / "heldout-scored.json"
    path.write_text(json.dumps(scores))
    with pytest.raises(ValueError, match="freeze"):
        runpy.run_path(str(script), run_name="__main__")
    scores["freeze_sha256"] = "frozen-fixture"
    for method in generation.VARIANTS:
        scores[f"generation/{method}/3"] = {
            "n": 60,
            "accuracy": 0.5,
            "grounded": 0.25,
            "coverage": 0.75,
            "statuses": {"runtime_failure": 1},
        }
    path.write_text(json.dumps(scores))
    runpy.run_path(str(script), run_name="__main__")
    report = (root / "heldout-report.md").read_text(encoding="utf8")
    assert report.count("| 60 |") == 8
    assert "Offline prior report fixture." in report and "Unavailable" in report
    assert (root / "heldout-report.png").read_bytes().startswith(b"\x89PNG")
