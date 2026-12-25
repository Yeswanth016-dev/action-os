import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
import sarvamai

from app import main


def test_memory_confirmation_edit_delete_and_user_scope(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'memory.db'}")
    client = TestClient(main.app)
    values = {"user_id": "one", "preferred_language": "te-IN", "focus_minutes": 25,
              "daily_available_minutes": 90}
    assert client.get("/api/memory", params={"user_id": "one"}).json()["focus_minutes"] is None
    assert client.put("/api/memory", json=values).status_code == 422
    assert client.put("/api/memory", json={**values, "confirmed": False}).status_code == 422
    assert client.put("/api/memory", json={**values, "confirmed": True, "focus_minutes": 181}).status_code == 422
    saved = client.put("/api/memory", json={**values, "confirmed": True})
    assert saved.status_code == 200
    assert saved.json()["updated_at"].endswith("Z")
    assert client.get("/api/memory", params={"user_id": "two"}).json()["preferred_language"] is None
    edited = client.put("/api/memory", json={**values, "confirmed": True, "focus_minutes": 40})
    assert edited.json()["focus_minutes"] == 40
    client.delete("/api/memory", params={"user_id": "two"})
    assert client.get("/api/memory", params={"user_id": "one"}).json()["focus_minutes"] == 40
    assert client.delete("/api/memory", params={"user_id": "one"}).json() == {"deleted": True}
    assert client.get("/api/memory", params={"user_id": "one"}).json()["updated_at"] is None


def test_confirmed_preferences_used_in_planning(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'memory.db'}")
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs)
            content = json.dumps({"reply": "Review the plan.", "available_minutes": None,
                                  "tasks": [{"title": "Read", "minutes": 20, "priority": "low"}]})
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=content), finish_reason="stop")])

    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    client = TestClient(main.app)
    client.put("/api/memory", json={"user_id": "one", "confirmed": True,
               "preferred_language": "en-IN", "focus_minutes": 25, "daily_available_minutes": 60})
    response = client.post("/api/chat", json={"user_id": "one", "message": "Plan reading"})
    assert response.status_code == 200
    assert response.json()["plan"]["available_minutes"] == 60
    prompt = calls[0]["messages"][0]["content"]
    assert '"focus_minutes": 25' in prompt
    assert '"daily_available_minutes": 60' in prompt
    assert "English" in prompt
    client.post("/api/chat", json={"user_id": "two", "message": "Plan reading"})
    assert "Saved user preferences" not in calls[-1]["messages"][0]["content"]


def test_default_availability_retries_oversized_plan(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'memory.db'}")
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs)
            content = json.dumps({"reply": "Review.", "available_minutes": None,
                "tasks": [{"title": "Read", "minutes": 70 if len(calls) == 1 else 50, "priority": "low"}]})
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=content), finish_reason="stop")])

    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    client = TestClient(main.app)
    client.put("/api/memory", json={"user_id": "one", "confirmed": True, "daily_available_minutes": 60})
    response = client.post("/api/chat", json={"user_id": "one", "message": "Plan reading"})
    assert response.status_code == 200
    assert response.json()["plan"]["available_minutes"] == 60
    assert len(calls) == 2
    assert "70 minutes" in calls[1]["messages"][-1]["content"]
