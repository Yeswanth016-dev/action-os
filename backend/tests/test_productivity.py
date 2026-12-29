from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app


def test_collections_search_and_overview(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'product.db'}")
    client = TestClient(app)
    user = {"user_id": "one"}
    project = client.post("/api/organize/projects", json={**user, "title":"Python project"}).json()
    pid = project["id"]
    assert client.get("/api/organize/projects", params={"user_id":"two"}).json() == []
    assert client.put(f"/api/organize/projects/{pid}", json={"user_id":"two", "title":"Other"}).status_code == 404
    milestone = client.post(f"/api/organize/projects/{pid}/milestones", json={**user, "title":"Basics"}).json()["milestones"][0]
    task = client.post("/api/tasks", json={**user, "title":"Read Python", "minutes":30}).json()
    assert client.put(f"/api/organize/projects/{pid}/tasks/{task['id']}", json=user).status_code == 200
    result = client.put(f"/api/organize/projects/{pid}/milestones/{milestone['id']}",
                        json={**user, "title":"Basics", "completed":True}).json()
    assert result["progress"] == 50
    assert {r["kind"] for r in client.get("/api/search", params={**user, "q":"Python"}).json()} == {"task","project"}
    overview = client.get("/api/overview", params=user).json()
    assert overview["pending"] == 1 and overview["completed_today"] == 0
    assert client.delete(f"/api/organize/projects/{pid}", params=user).status_code == 200
    assert len(client.get("/api/tasks", params=user).json()) == 1


def test_rescheduling_and_reminders(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'execution.db'}")
    client = TestClient(app)
    user = {"user_id":"one"}
    tasks = [client.post("/api/tasks", json={**user, "title":name, "minutes":30,
              "due_date":"2020-01-01"}).json() for name in ("Read", "Review")]
    a, b = [t["id"] for t in tasks]
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    assert client.patch(f"/api/calendar/tasks/{a}", json={**user, "scheduled_at":past}).status_code == 200
    assert client.put(f"/api/tasks/{a}/dependencies", json={**user, "depends_on":b}).status_code == 200
    assert client.put(f"/api/tasks/{b}/dependencies", json={**user, "depends_on":a}).status_code == 422
    suggestion = client.get("/api/reschedule", params=user).json()[0]
    assert suggestion["suggested_at"] is None and suggestion["blocked_by"][0]["id"] == b
    client.delete(f"/api/tasks/{a}/dependencies/{b}", params=user)
    suggestion = client.get("/api/reschedule", params=user).json()[0]
    assert client.post(f"/api/reschedule/{a}/accept", json={**user, "scheduled_at":suggestion["suggested_at"]}).status_code == 200
    assert client.get("/api/reschedule", params=user).json() == []
    notifications = client.get("/api/notifications", params=user).json()["notifications"]
    assert len(notifications) >= 2
    nid = notifications[0]["id"]
    client.post(f"/api/notifications/{nid}/read", json=user)
    client.delete(f"/api/notifications/{nid}", params=user)
    assert nid not in [n["id"] for n in client.get("/api/notifications", params=user).json()["notifications"]]
    assert client.get("/api/notifications", params={"user_id":"two"}).json()["notifications"] == []


def test_routines_reports_and_automation(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'studio.db'}")
    client = TestClient(app)
    user = {"user_id":"one"}
    routine = client.post("/api/routines", json={**user, "title":"Study", "steps":["Read"],
                          "category":"study", "time_of_day":"09:00", "reminder":True})
    assert routine.status_code == 201
    rid = routine.json()["id"]
    assert client.get("/api/routines", params={"user_id":"two"}).json() == []
    assert client.delete(f"/api/routines/{rid}", params=user).status_code == 200
    rule = client.post("/api/automations", json={**user, "title":"Daily review", "trigger_type":"new_day"})
    assert rule.status_code == 201
    assert client.post("/api/automations/run", json=user).json()["created"] == 1
    assert client.post("/api/automations/run", json=user).json()["created"] == 0
    assert len(client.get("/api/automations/history", params=user).json()) == 1
    report = client.get("/api/review", params=user).json()
    assert report["focus_minutes"] == 0 and report["completed"] == 0
    assert client.get("/api/review.csv", params=user).status_code == 200


def test_note_metadata_and_reviewed_actions(monkeypatch, tmp_path):
    from app.ai_provider import SarvamProvider
    from app.knowledge import NoteSuggestions
    from app.main import ProposedTask
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'knowledge.db'}")
    monkeypatch.setattr(SarvamProvider, "generate", lambda self, instruction, text, schema:
        NoteSuggestions(summary="Read notes", actions=[ProposedTask(title="Review", minutes=15, priority="low")]))
    client = TestClient(app)
    user = {"user_id":"one"}
    note = client.post("/api/workspace/notes", json={**user, "title":"Notes", "content":"Read", "tags":["study"],
                       "archived":True}).json()
    assert note["tags"] == ["study"] and note["archived"]
    nid = note["id"]
    assert client.post(f"/api/workspace/notes/{nid}/suggest", json=user).json()["summary"] == "Read notes"
    tasks = [{"title":"Review", "minutes":15, "priority":"low"}]
    plan = client.post(f"/api/workspace/notes/{nid}/propose", json={**user, "tasks":tasks}).json()
    assert client.get("/api/tasks", params=user).json() == []
    assert client.post(f"/api/plans/{plan['plan_id']}/approve", json=user).status_code == 200
    assert len(client.get("/api/tasks", params=user).json()) == 1


def test_focus_details_and_goal_breakdown(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'focus.db'}")
    client = TestClient(app)
    user = {"user_id":"one"}
    goal = client.post("/api/organize/goals", json={**user, "title":"Learn"}).json()
    result = client.post(f"/api/organize/goals/{goal['id']}/apply", json={**user, "milestones":["Basics"],
                         "tasks":[{"title":"Read", "minutes":25, "priority":"high"}]})
    task = result.json()["tasks"][0]
    session = client.post("/api/focus/start", json={**user, "task_id":task["id"], "planned_minutes":50}).json()["session"]
    sid = session["id"]
    assert session["planned_minutes"] == 50
    assert client.put(f"/api/focus/{sid}/details", json={**user, "notes":"Reading", "distractions":2}).status_code == 200
    assert client.post(f"/api/focus/{sid}/cancel", json=user).status_code == 200
    assert client.get("/api/focus?user_id=one").json()["session"] is None
    assert client.get("/api/focus/history?user_id=one").json()[0]["notes"] == "Reading"


def test_calendar_series_conflicts_and_prerequisites(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'calendar-extra.db'}")
    client = TestClient(app)
    user = {"user_id":"one"}
    event = {"title":"Review", "starts_at":"2026-12-30T10:00:00Z",
             "ends_at":"2026-12-30T11:00:00Z", "recurrence":"weekly", "occurrences":2}
    assert client.post("/api/calendar/events", json={**user, **event}).status_code == 201
    conflicts = client.post("/api/calendar/conflicts", json={**user, "starts_at":"2027-01-06T10:30:00Z",
                             "ends_at":"2027-01-06T11:30:00Z"}).json()
    assert conflicts == [{"kind":"event", "title":"Review"}]
    tasks = [client.post("/api/tasks", json={**user, "title":title, "minutes":20}).json() for title in ("A","B")]
    assert client.put(f"/api/tasks/{tasks[0]['id']}/dependencies", json={**user, "depends_on":tasks[1]["id"]}).status_code == 200
    assert client.post("/api/focus/start", json={**user, "task_id":tasks[0]["id"]}).status_code == 409
