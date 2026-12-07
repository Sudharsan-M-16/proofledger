import json
from pathlib import Path

from fastapi.testclient import TestClient

from proofledger import api
from proofledger.evidence import Source
from proofledger.qa import ledger


def test_analyst_api_uses_offline_verified_fixture(tmp_path, monkeypatch):
    source = Source(**json.loads(Path("fixtures/source.json").read_text()))
    monkeypatch.setattr(api, "APPLE", source)
    database = tmp_path / "ledger.sqlite3"
    monkeypatch.setattr(api, "LEDGER", database)
    run_id = ledger(database, {"status": "answered", "answer": "fixture"})
    with TestClient(api.app) as client:
        result = client.post("/analysis", json={"years": [2024, 2023, 2025]})
        assert result.status_code == 200
        body = result.json()
        growth = body["services_growth"]["2023–2024"]
        assert growth["value"] == "12.87"
        assert [cell["value"] for cell in growth["operands"]] == ["85,200", "96,169"]
        assert body["services_growth"]["2024–2025"]["status"] == "unavailable"
        assert client.post("/analysis", json={"years": ["2024"]}).status_code == 422
        assert client.get("/runs").json() == {"ids": [run_id]}
        assert client.get(f"/runs/{run_id}").json()["answer"] == "fixture"
        assert client.get("/runs/" + "0" * 32).status_code == 404
        assert client.get("/runs/invalid").status_code == 422
        assert "/analysis" in client.get("/openapi.json").json()["paths"]


def test_api_rejects_misfiled_accession(monkeypatch):
    source = Source(**json.loads(Path("fixtures/source.json").read_text()))
    monkeypatch.setattr(api, "load_index", lambda path: (source, []))
    with TestClient(api.app) as client:
        response = client.post(
            "/fundamentals",
            json={
                "issuers": ["DVN"],
                "metric": "current_ratio",
                "end": "2024-12-31",
            },
        )
    assert response.status_code == 503
