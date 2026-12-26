from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from app import main, calendar_habits


def test_calendar_events_and_task_schedule(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'calendar.db'}")
    client = TestClient(main.app)
    event = {"user_id": "one", "title": "Meeting", "starts_at": "2026-12-25T23:30:00+05:30",
             "ends_at": "2026-12-26T00:30:00+05:30"}
    created = client.post("/api/calendar/events", json=event)
    assert created.status_code == 201
    eid = created.json()["id"]
    assert created.json()["starts_at"].endswith("Z")
    assert client.post("/api/calendar/events", json={**event, "ends_at": event["starts_at"]}).status_code == 422
    assert client.put(f"/api/calendar/events/{eid}", json={**event, "user_id": "two"}).status_code == 404
    assert client.put(f"/api/calendar/events/{eid}", json={**event, "title": "Review"}).status_code == 200
    monkeypatch.setattr(main, "generate_plan", lambda message, *args, **kwargs: main.ModelPlan(
        reply="Review", available_minutes=None,
        tasks=[main.ProposedTask(title="Read", minutes=20, priority="low")]))
    plan = client.post("/api/chat", json={"user_id": "one", "message": "Read"}).json()
    task = client.post(f"/api/plans/{plan['plan_id']}/approve", json={"user_id": "one"}).json()["tasks"][0]
    url = f"/api/calendar/tasks/{task['id']}"
    assert client.patch(url, json={"user_id": "two", "scheduled_at": None}).status_code == 404
    assert client.patch(url, json={"user_id": "one", "scheduled_at": "2026-12-26T00:00:00+05:30"}).status_code == 200
    def read(user, start, end):
        return client.get("/api/calendar", params={"user_id":user, "start":start, "end":end}).json()
    assert len(read("one", "2026-12-25", "2026-12-26")["events"]) == 1
    day = read("one", "2026-12-26", "2026-12-27")
    assert day["events"][0]["title"] == "Review"
    assert day["tasks"][0]["title"] == "Read"
    assert read("two", "2026-12-26", "2026-12-27")["events"] == []
    assert client.delete(f"/api/calendar/events/{eid}", params={"user_id":"two"}).status_code == 404
    assert client.delete(f"/api/calendar/events/{eid}", params={"user_id":"one"}).status_code == 200
    assert client.patch(url, json={"user_id":"one", "scheduled_at":None}).status_code == 200
    assert read("one", "2026-12-26", "2026-12-27")["tasks"] == []


def test_habits_ist_streak_edit_undo_delete(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'habits.db'}")
    now = [datetime(2026, 12, 25, 18, 29, tzinfo=timezone.utc)]
    monkeypatch.setattr(calendar_habits, "utc_datetime", lambda: now[0])
    client = TestClient(main.app)
    habit = client.post("/api/habits", json={"user_id":"one", "title":"Read"}).json()
    hid = habit["id"]
    check = f"/api/habits/{hid}/check-in"
    assert client.put(check, json={"user_id":"two", "checked":True}).status_code == 404
    assert client.put(check, json={"user_id":"one", "checked":True}).json()["streak"] == 1
    assert client.put(check, json={"user_id":"one", "checked":True}).json()["streak"] == 1
    now[0] += timedelta(minutes=1)
    result = client.put(check, json={"user_id":"one", "checked":True}).json()
    assert result["streak"] == 2
    assert result["checkin_dates"] == ["2026-12-25", "2026-12-26"]
    assert client.put(check, json={"user_id":"one", "checked":False}).json()["streak"] == 1
    now[0] += timedelta(days=2)
    assert client.get("/api/habits", params={"user_id":"one"}).json()["habits"][0]["streak"] == 0
    assert client.put(f"/api/habits/{hid}", json={"user_id":"one", "title":"Read books"}).json()["title"] == "Read books"
    assert client.delete(f"/api/habits/{hid}", params={"user_id":"two"}).status_code == 404
    assert client.delete(f"/api/habits/{hid}", params={"user_id":"one"}).status_code == 200
    assert client.get("/api/habits", params={"user_id":"one"}).json()["habits"] == []
