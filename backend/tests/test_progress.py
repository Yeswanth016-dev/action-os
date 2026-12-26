from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app import main


def test_progress_counts_and_ist_boundary(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'progress.db'}")
    clock = [datetime(2026, 12, 25, 18, 29, tzinfo=timezone.utc)]
    monkeypatch.setattr(main, "utc_datetime", lambda: clock[0])
    monkeypatch.setattr(main, "generate_plan", lambda message, *args, **kwargs: main.ModelPlan(
        reply="Review", available_minutes=None,
        tasks=[main.ProposedTask(title=f"Task {i}", minutes=10, priority="medium") for i in range(4)],
    ))
    client = TestClient(main.app)

    def make_tasks(user):
        plan = client.post("/api/chat", json={"user_id": user, "message": "Plan"}).json()
        return client.post(f"/api/plans/{plan['plan_id']}/approve", json={"user_id": user}).json()["tasks"]

    def start(task, user="one"):
        return client.post("/api/focus/start", json={"user_id": user, "task_id": task["id"]}).json()["session"]["id"]

    def action(sid, name, user="one"):
        return client.post(f"/api/focus/{sid}/{name}", json={"user_id": user})

    tasks = make_tasks("one")
    first = start(tasks[0])
    clock[0] += timedelta(seconds=30)
    action(first, "end")
    client.post(f"/api/focus/{first}/check-in", json={"user_id": "one", "outcome": "completed"})
    clock[0] += timedelta(seconds=30)  # 00:00 IST on December 26
    second = start(tasks[1])
    clock[0] += timedelta(seconds=60)
    action(second, "pause")
    clock[0] += timedelta(seconds=60)  # paused time must not count
    action(second, "resume")
    clock[0] += timedelta(seconds=60)
    action(second, "end")
    client.post(f"/api/focus/{second}/check-in", json={"user_id": "one", "outcome": "partly_done"})
    third = start(tasks[2])
    clock[0] += timedelta(seconds=30)
    action(third, "end")

    other = make_tasks("other")
    start(other[0], "other")
    clock[0] += timedelta(seconds=30)
    result = client.get("/api/progress", params={"user_id": "one"}).json()
    assert result["completed_tasks"] == 1
    assert result["open_tasks"] == 2
    assert result["awaiting_confirmation_tasks"] == 1
    assert result["total_focus_minutes"] == 3
    assert result["today"]["date"] == "2026-12-26"
    assert result["today"]["timezone"] == "Asia/Kolkata"
    assert [row["id"] for row in result["today"]["sessions"]] == [third, second]
    assert [row["elapsed_seconds"] for row in result["today"]["sessions"]] == [30, 120]
    empty = client.get("/api/progress", params={"user_id": "unknown"}).json()
    assert empty["has_data"] is False
    assert empty["today"]["sessions"] == []


def test_progress_reconciles_expiry_and_counts_live_time(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'progress.db'}")
    clock = [datetime(2026, 12, 25, 12, tzinfo=timezone.utc)]
    monkeypatch.setattr(main, "utc_datetime", lambda: clock[0])
    monkeypatch.setattr(main, "generate_plan", lambda message, *args, **kwargs: main.ModelPlan(
        reply="Review", available_minutes=None,
        tasks=[main.ProposedTask(title="Study", minutes=1, priority="high")],
    ))
    client = TestClient(main.app)
    plan = client.post("/api/chat", json={"user_id": "one", "message": "Study"}).json()
    task = client.post(f"/api/plans/{plan['plan_id']}/approve", json={"user_id": "one"}).json()["tasks"][0]
    client.post("/api/focus/start", json={"user_id": "one", "task_id": task["id"]})
    clock[0] += timedelta(seconds=15)
    live = client.get("/api/progress", params={"user_id": "one"}).json()
    assert live["total_focus_minutes"] == 0.25
    assert live["open_tasks"] == 1
    clock[0] += timedelta(seconds=60)
    expired = client.get("/api/progress", params={"user_id": "one"}).json()
    assert expired["total_focus_minutes"] == 1
    assert expired["awaiting_confirmation_tasks"] == 1
    assert expired["today"]["sessions"][0]["state"] == "awaiting_confirmation"
