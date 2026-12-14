from fastapi.testclient import TestClient


def test_ingest_query_and_summary(client: TestClient) -> None:
    samples = [
        {
            "source_id": "node-1",
            "metric_name": "cpu_temp_c",
            "value": 50.0,
            "unit": "C",
            "timestamp": "2026-12-14T10:00:00Z",
            "tags": {"rack": "a1"},
        },
        {
            "source_id": "node-1",
            "metric_name": "cpu_temp_c",
            "value": 70.0,
            "unit": "C",
            "timestamp": "2026-12-14T10:05:00Z",
            "tags": {"rack": "a1"},
        },
        {
            "source_id": "node-2",
            "metric_name": "cpu_temp_c",
            "value": 90.0,
            "unit": "C",
            "timestamp": "2026-12-14T10:10:00Z",
            "tags": {"rack": "b2"},
        },
    ]
    for s in samples:
        r = client.post("/telemetry", json=s)
        assert r.status_code == 201
        body = r.json()
        assert body["source_id"] == s["source_id"]
        assert body["value"] == s["value"]

    filtered = client.get("/telemetry", params={"source_id": "node-1"})
    assert filtered.status_code == 200
    rows = filtered.json()
    assert len(rows) == 2
    assert rows[0]["value"] == 70.0
    assert rows[1]["value"] == 50.0

    summary = client.get("/telemetry/summary", params={"source_id": "node-1", "metric_name": "cpu_temp_c"})
    assert summary.status_code == 200
    s_body = summary.json()
    assert s_body["count"] == 2
    assert s_body["min_value"] == 50.0
    assert s_body["max_value"] == 70.0
    assert s_body["avg_value"] == 60.0
    assert s_body["latest_value"] == 70.0


def test_telemetry_validation_errors(client: TestClient) -> None:
    bad = client.post("/telemetry", json={"source_id": "   ", "metric_name": "mem", "value": 12.5})
    assert bad.status_code == 422