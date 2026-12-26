import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
import sarvamai

from app import main


def test_current_message_language_overrides_saved_and_voice_hint(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'language.db'}")
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs)
            prompt = kwargs["messages"][0]["content"]
            reply = "నమస్కారం!" if "Write the reply and task titles in Telugu" in prompt else "Hello!"
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
                content=json.dumps({"reply": reply, "available_minutes": None, "tasks": []})),
                finish_reason="stop")])

    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    client = TestClient(main.app)
    client.put("/api/memory", json={"user_id": "one", "confirmed": True, "preferred_language": "te-IN"})
    english = client.post("/api/chat", json={"user_id": "one", "message": "hi", "response_language": "te-IN"})
    assert english.status_code == 200 and english.json()["reply"] == "Hello!"
    telugu = client.post("/api/chat", json={"user_id": "one", "message": "నమస్కారం", "response_language": "en-IN"})
    assert telugu.status_code == 200 and telugu.json()["reply"] == "నమస్కారం!"
    unclear = client.post("/api/chat", json={"user_id": "one", "message": "?"})
    assert unclear.status_code == 200 and unclear.json()["reply"] == "నమస్కారం!"
    assert len(calls) == 3


def test_budget_followup_sends_goal_and_enforces_budget(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'context.db'}")
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs["messages"])
            plan = {"reply": "Here is your Python plan.", "available_minutes": None,
                    "tasks": [{"title": "Study Python variables and loops", "minutes": 60, "priority": "high"}]}
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=json.dumps(plan)), finish_reason="stop")])

    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    client = TestClient(main.app)
    history = [{"role": "user", "content": "Make a Python variables and loops plan"},
               {"role": "assistant", "content": "How much time do you have?"}]
    response = client.post("/api/chat", json={"user_id": "one", "message": "60 minutes", "history": history})
    assert response.status_code == 200
    assert response.json()["plan"]["available_minutes"] == 60
    assert "Python" in response.json()["plan"]["tasks"][0]["title"]
    assert calls[0][1:] == history + [{"role": "user", "content": "60 minutes"}]
    assert client.post("/api/chat", json={"user_id": "one", "message": "hi",
        "history": [{"role": "system", "content": "invalid"}]}).status_code == 422
