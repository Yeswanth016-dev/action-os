from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'focus.db'}")
    clock = [datetime(2026, 12, 25, 10, tzinfo=timezone.utc)]
    monkeypatch.setattr(main, "utc_datetime", lambda: clock[0])
    monkeypatch.setattr(main, "generate_plan", lambda message, *args, **kwargs: main.ModelPlan(
        reply="Review", available_minutes=60,
        tasks=[main.ProposedTask(title="Study", minutes=10, priority="high"),
               main.ProposedTask(title="Practice", minutes=15, priority="medium")],
    ))
    client = TestClient(main.app)
    plan = client.post("/api/chat", json={"user_id": "one", "message": "Study"}).json()
    tasks = client.post(f"/api/plans/{plan['plan_id']}/approve", json={"user_id": "one"}).json()["tasks"]
    return client, clock, tasks


def test_focus_lifecycle_and_isolation(setup):
    client, clock, tasks = setup
    start = {"user_id": "one", "task_id": tasks[0]["id"]}
    session = client.post("/api/focus/start", json=start).json()["session"]
    sid = session["id"]
    assert session["remaining_seconds"] == 600
    assert client.post("/api/focus/start", json={**start, "task_id": tasks[1]["id"]}).status_code == 409
    assert client.post("/api/focus/start", json={**start, "user_id": "other"}).status_code == 404
    assert client.post(f"/api/focus/{sid}/pause", json={"user_id": "other"}).status_code == 404
    clock[0] += timedelta(seconds=60)
    paused = client.post(f"/api/focus/{sid}/pause", json={"user_id": "one"}).json()["session"]
    assert paused["remaining_seconds"] == 540
    clock[0] += timedelta(minutes=5)
    assert client.get("/api/focus", params={"user_id": "one"}).json()["session"]["remaining_seconds"] == 540
    client.post(f"/api/focus/{sid}/resume", json={"user_id": "one"})
    clock[0] += timedelta(seconds=30)
    ended = client.post(f"/api/focus/{sid}/end", json={"user_id": "one"}).json()["session"]
    assert ended["state"] == "awaiting_confirmation"
    assert ended["elapsed_seconds"] == 90
    saved = client.get("/api/tasks", params={"user_id": "one"}).json()
    assert saved[0]["status"] == "awaiting_confirmation"
    assert client.post(f"/api/focus/{sid}/check-in", json={"user_id": "other", "outcome": "completed"}).status_code == 404
    result = client.post(f"/api/focus/{sid}/check-in", json={"user_id": "one", "outcome": "completed"})
    assert result.json()["task"]["status"] == "completed"
    assert client.get("/api/focus", params={"user_id": "one"}).json() == {"session": None}
    assert client.post(f"/api/focus/{sid}/check-in", json={"user_id": "one", "outcome": "completed"}).status_code == 409


def test_expiry_and_reschedule(setup):
    client, clock, tasks = setup
    session = client.post("/api/focus/start", json={"user_id": "one", "task_id": tasks[0]["id"], "planned_minutes": 1}).json()["session"]
    clock[0] += timedelta(minutes=2)
    expired = TestClient(main.app).get("/api/focus", params={"user_id": "one"}).json()["session"]
    assert expired["state"] == "awaiting_confirmation"
    assert expired["remaining_seconds"] == 0
    assert expired["elapsed_seconds"] == 60
    endpoint = f"/api/focus/{session['id']}/check-in"
    assert client.post(endpoint, json={"user_id": "one", "outcome": "reschedule"}).status_code == 422
    assert client.post(endpoint, json={"user_id": "one", "outcome": "reschedule", "scheduled_at": "2026-12-25T09:00:00Z"}).status_code == 422
    response = client.post(endpoint, json={"user_id": "one", "outcome": "reschedule", "scheduled_at": "2026-12-26T10:00:00Z"})
    assert response.json()["task"]["status"] == "pending"
    assert response.json()["task"]["scheduled_at"] == "2026-12-26T10:00:00Z"


def test_partial_work_can_restart(setup):
    client, clock, tasks = setup
    session = client.post("/api/focus/start", json={"user_id": "one", "task_id": tasks[0]["id"]}).json()["session"]
    sid = session["id"]
    client.post(f"/api/focus/{sid}/end", json={"user_id": "one"})
    result = client.post(f"/api/focus/{sid}/check-in", json={"user_id": "one", "outcome": "partly_done"})
    assert result.json()["task"]["status"] == "partly_done"
    assert client.post("/api/focus/start", json={"user_id": "one", "task_id": tasks[0]["id"]}).status_code == 200


def test_task_list_reconciles_expired_session(setup):
    client, clock, tasks = setup
    client.post("/api/focus/start", json={"user_id": "one", "task_id": tasks[0]["id"], "planned_minutes": 1})
    clock[0] += timedelta(seconds=61)
    saved = TestClient(main.app).get("/api/tasks", params={"user_id": "one"}).json()
    assert saved[0]["status"] == "awaiting_confirmation"
    assert saved[1]["status"] == "pending"
    assert client.post("/api/focus/start", json={"user_id": "one", "task_id": tasks[1]["id"]}).status_code == 409
