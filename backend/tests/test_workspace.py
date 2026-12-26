from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app import main


def test_notes_folders_and_ownership(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'workspace.db'}")
    client = TestClient(main.app)
    assert client.get("/api/workspace", params={"user_id":"one"}).json() == {"folders":[], "notes":[]}
    folder = client.post("/api/workspace/folders", json={"user_id":"one", "title":"Study"}).json()
    fid = folder["id"]
    note = {"user_id":"one", "title":"Review", "content":"Read chapter", "folder_id":fid, "pinned":True}
    assert client.post("/api/workspace/notes", json={**note, "user_id":"two"}).status_code == 404
    assert client.post("/api/workspace/notes", json={**note, "title":"  "}).status_code == 422
    created = client.post("/api/workspace/notes", json=note)
    assert created.status_code == 201
    nid = created.json()["id"]
    assert created.json()["pinned"] is True
    assert created.json()["updated_at"].endswith("Z")
    assert client.put(f"/api/workspace/notes/{nid}", json={**note, "user_id":"two", "folder_id":None}).status_code == 404
    assert client.put(f"/api/workspace/folders/{fid}", json={"user_id":"one", "title":"Reading"}).json()["title"] == "Reading"
    assert client.put(f"/api/workspace/notes/{nid}", json={**note, "content":"Edited", "pinned":False}).json()["content"] == "Edited"
    assert client.get("/api/workspace", params={"user_id":"two"}).json() == {"folders":[], "notes":[]}
    assert client.delete(f"/api/workspace/folders/{fid}", params={"user_id":"two"}).status_code == 404
    assert client.delete(f"/api/workspace/folders/{fid}", params={"user_id":"one"}).status_code == 200
    saved = client.get("/api/workspace", params={"user_id":"one"}).json()
    assert saved["folders"] == []
    assert saved["notes"][0]["folder_id"] is None
    assert client.delete(f"/api/workspace/notes/{nid}", params={"user_id":"two"}).status_code == 404
    assert client.delete(f"/api/workspace/notes/{nid}", params={"user_id":"one"}).status_code == 200
    assert client.get("/api/workspace", params={"user_id":"one"}).json()["notes"] == []


def test_weekly_insights_use_ist_recorded_activity(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'insights.db'}")
    now = [datetime(2026, 12, 25, 18, 29, tzinfo=timezone.utc)]
    monkeypatch.setattr(main, "utc_datetime", lambda: now[0])
    monkeypatch.setattr(main, "generate_plan", lambda message, *args, **kwargs: main.ModelPlan(
        reply="Review", available_minutes=None,
        tasks=[main.ProposedTask(title="Read", minutes=10, priority="low")]))
    client = TestClient(main.app)
    plan = client.post("/api/chat", json={"user_id":"one", "message":"Read"}).json()
    task = client.post(f"/api/plans/{plan['plan_id']}/approve", json={"user_id":"one"}).json()["tasks"][0]
    sid = client.post("/api/focus/start", json={"user_id":"one", "task_id":task["id"]}).json()["session"]["id"]
    now[0] += timedelta(seconds=30)
    client.post(f"/api/focus/{sid}/end", json={"user_id":"one"})
    now[0] += timedelta(minutes=1)
    progress = client.get("/api/progress", params={"user_id":"one"}).json()
    assert len(progress["week"]) == 7
    assert progress["week"][-2] == {"date":"2026-12-25", "focus_minutes":0.5, "sessions":1, "tasks_created":1}
    assert progress["week"][-1] == {"date":"2026-12-26", "focus_minutes":0, "sessions":0, "tasks_created":0}
    empty = client.get("/api/progress", params={"user_id":"two"}).json()
    assert all(day["focus_minutes"] == day["sessions"] == day["tasks_created"] == 0 for day in empty["week"])
