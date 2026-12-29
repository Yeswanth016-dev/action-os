from fastapi.testclient import TestClient
import pytest

from app import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(main, "generate_plan", lambda message, *args, **kwargs: main.ModelPlan(
        reply="Review this plan.",
        available_minutes=None,
        tasks=[main.ProposedTask(title="Study chapter one", minutes=40, priority="high")],
    ))
    return TestClient(main.app)


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_vercel_accepts_postgres_url_from_marketplace(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_URL", "postgresql://db.example/actionos")
    monkeypatch.setenv("VERCEL", "1")
    assert main.configured_database_url() == "postgresql://db.example/actionos"


def test_vercel_prefers_postgres_url_over_local_sqlite_setting(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./action_os.db")
    monkeypatch.setenv("POSTGRES_URL", "postgresql://db.example/actionos")
    assert main.configured_database_url() == "postgresql://db.example/actionos"


def test_plan_approval(client):
    response = client.post("/api/chat", json={"user_id": "student-1", "message": "Study"})
    assert response.status_code == 200
    plan = response.json()["plan"]
    assert response.json()["plan_id"] == plan["id"]
    assert plan["status"] == "proposed"
    assert plan["created_at"].endswith("Z")
    assert client.get("/api/tasks", params={"user_id": "student-1"}).json() == []
    endpoint = f"/api/plans/{plan['id']}/approve"
    assert client.post(endpoint, json={"user_id": "other"}).status_code == 404
    approved = client.post(endpoint, json={"user_id": "student-1"}).json()
    assert approved["tasks"][0]["user_id"] == "student-1"
    assert approved["tasks"][0]["created_at"].endswith("Z")
    assert client.post(endpoint, json={"user_id": "student-1"}).json() == approved
    assert client.get("/api/tasks", params={"user_id": "student-1"}).json() == approved["tasks"]
    assert client.get("/api/tasks", params={"user_id": "other"}).json() == []


def test_clarification(client, monkeypatch):
    monkeypatch.setattr(main, "generate_plan", lambda message, *args, **kwargs: main.ModelPlan(reply="When?", available_minutes=None, tasks=[]))
    response = client.post("/api/chat", json={"user_id": "student-1", "message": "Study"})
    assert response.json() == {"reply": "When?", "plan_id": None, "plan": None}


def test_missing_key(client, monkeypatch):
    monkeypatch.setattr(main, "generate_plan", generate_plan)
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    assert client.post("/api/chat", json={"user_id": "student-1", "message": "Study"}).status_code == 503


generate_plan = main.generate_plan


def test_sdk_planning(monkeypatch):
    import json
    from types import SimpleNamespace
    import sarvamai

    calls = []

    class FakeClient:
        def __init__(self, api_subscription_key):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs)
            content = json.dumps({
                "reply": "Review this plan.",
                "available_minutes": None,
                "tasks": [{"title": "Read chapter", "minutes": 30, "priority": "high"}],
            })
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=content), finish_reason="stop"
            )])

    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    result = main.generate_plan("Read a chapter")
    assert result.tasks[0].minutes == 30
    assert calls[0]["model"] == "sarvam-105b"
    assert calls[0]["messages"][-1]["content"] == "Read a chapter"


STUDY_MESSAGE = (
    "I have 3 hours today. I need to study chapters 1 and 2 of Python "
    "(variables and loops) before tomorrow. Make me a plan."
)


def test_study_plan_retries_invalid_output(monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace
    import sarvamai

    calls = []
    valid = {
        "reply": "Study variables and loops with a break.",
        "available_minutes": 180,
        "tasks": [
            {"title": "Study variables", "minutes": 60, "priority": "high"},
            {"title": "Take a break", "minutes": 10, "priority": "low"},
            {"title": "Study loops", "minutes": 80, "priority": "high"},
            {"title": "Review", "minutes": 30, "priority": "medium"},
        ],
    }

    class FakeClient:
        def __init__(self, api_subscription_key):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                content, reason = '{"reply":', "length"
            else:
                content, reason = "```json\n" + json.dumps(valid) + "\n```", "stop"
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=content), finish_reason=reason
            )])

    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    response = TestClient(main.app).post("/api/chat", json={
        "user_id": "student-1", "message": STUDY_MESSAGE,
    })
    assert response.status_code == 200
    assert len(response.json()["plan"]["tasks"]) == 4
    assert len(calls) == 2
    assert calls[0]["max_tokens"] == 4096
    assert calls[0]["reasoning_effort"] == "none"
    assert calls[0]["response_format"]["json_schema"]["schema"] == main.ModelPlan.model_json_schema()


def test_invalid_output_stays_invalid():
    from pydantic import ValidationError

    with pytest.raises(ValueError, match="Incomplete or invalid JSON code fence"):
        main.parse_plan("```json\n{}", "stop")
    with pytest.raises(ValidationError):
        main.parse_plan('{"reply":"Plan","available_minutes":null,"tasks":[{"title":"Study","minutes":"30","priority":"high"}]}', "stop")
    with pytest.raises(ValidationError):
        main.parse_plan('{"reply":"Plan","available_minutes":null,"tasks":[],"unexpected":true}', "stop")


def time_plan(last_minutes):
    import json
    return json.dumps({
        "reply": "Study both chapters with a break.",
        "available_minutes": 180,
        "tasks": [
            {"title": "Variables", "minutes": 90, "priority": "high"},
            {"title": "Break", "minutes": 10, "priority": "low"},
            {"title": "Loops", "minutes": last_minutes, "priority": "high"},
        ],
    })


def test_180_minutes_passes():
    plan = main.parse_plan(time_plan(80), "stop")
    assert sum(task.minutes for task in plan.tasks) == 180


def test_190_minutes_fails():
    with pytest.raises(main.TimeLimitExceeded) as error:
        main.parse_plan(time_plan(90), "stop")
    assert error.value.total == 190
    assert error.value.limit == 180


@pytest.mark.parametrize("corrected", [True, False])
def test_time_limit_retry(monkeypatch, tmp_path, corrected):
    from types import SimpleNamespace
    import sarvamai

    calls = []

    class FakeClient:
        def __init__(self, api_subscription_key):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs)
            raw = time_plan(80 if corrected and len(calls) == 2 else 90)
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=raw), finish_reason="stop"
            )])

    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    client = TestClient(main.app)
    response = client.post("/api/chat", json={"user_id": "student-1", "message": STUDY_MESSAGE})
    assert len(calls) == 2
    assert "190 minutes" in calls[1]["messages"][-1]["content"]
    assert "180 minutes" in calls[1]["messages"][-1]["content"]
    if corrected:
        assert response.status_code == 200
        assert response.json()["plan"]["available_minutes"] == 180
    else:
        assert response.status_code == 502
        assert response.json()["detail"] == {
            "message": "Plan exceeds available time",
            "total_minutes": 190,
            "available_minutes": 180,
        }
        with main.database() as connection:
            assert connection.execute("SELECT COUNT(*) AS count FROM os_plans").fetchone()["count"] == 0
