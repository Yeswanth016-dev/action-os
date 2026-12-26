import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
import sarvamai

from app import main


def test_daily_request_retries_language_and_returns_today_plan(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'daily.db'}")
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs["messages"])
            reply = "నమస్కారం" if len(calls) == 1 else "Here is your Python plan."
            content = json.dumps({"reply": reply, "available_minutes": 120, "tasks": [
                {"title": "Study Python", "minutes": 60, "priority": "high"},
                {"title": "Practice and take breaks", "minutes": 60, "priority": "medium"},
            ]})
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=content), finish_reason="stop")])

    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    response = TestClient(main.app).post("/api/chat", json={
        "user_id": "one", "message": "Create a 2 hours daily Python learning plan for me."})
    assert response.status_code == 200
    data = response.json()
    assert data["plan"]["available_minutes"] == 120
    assert sum(task["minutes"] for task in data["plan"]["tasks"]) == 120
    assert "for today" in data["reply"]
    assert "Repeating daily schedules are not supported" in data["reply"]
    assert len(calls) == 2
    assert "Expected an English reply" in calls[1][-1]["content"]


def test_invalid_model_output_returns_safe_retry_message(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'invalid.db'}")
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = self

        def completions_v2(self, **kwargs):
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content='{"reply":'), finish_reason="length")])

    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    response = TestClient(main.app).post("/api/chat", json={"user_id": "one", "message": "Plan Python"})
    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "plan_generation_failed"
    assert "try again" in response.json()["detail"]["message"]
    assert "token budget" not in response.text
    assert "Invalid planning response" not in response.text
