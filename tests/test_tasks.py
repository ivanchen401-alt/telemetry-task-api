from fastapi.testclient import TestClient


def test_task_lifecycle_and_transitions(client: TestClient) -> None:
    created = client.post("/tasks", json={"title": "Calibrate sensor", "priority": "high"})
    assert created.status_code == 201
    task = created.json()
    task_id = task["id"]
    assert task["status"] == "pending"
    assert task["priority"] == "high"

    # pending -> completed is disallowed (409)
    bad_jump = client.patch(f"/tasks/{task_id}", json={"status": "completed"})
    assert bad_jump.status_code == 409

    # pending -> in_progress (200)
    to_prog = client.patch(f"/tasks/{task_id}", json={"status": "in_progress"})
    assert to_prog.status_code == 200
    assert to_prog.json()["status"] == "in_progress"

    # in_progress -> completed (200)
    to_done = client.patch(f"/tasks/{task_id}", json={"status": "completed"})
    assert to_done.status_code == 200
    assert to_done.json()["status"] == "completed"

    # completed -> pending is disallowed (409)
    reopen = client.patch(f"/tasks/{task_id}", json={"status": "pending"})
    assert reopen.status_code == 409

    # Filter tasks
    listed = client.get("/tasks", params={"status": "completed", "priority": "high"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # Delete task
    deleted = client.delete(f"/tasks/{task_id}")
    assert deleted.status_code == 204
    assert client.get(f"/tasks/{task_id}").status_code == 404