import json
import logging
from types import SimpleNamespace

from fastapi.testclient import TestClient
import sarvamai

from app import main


def install_model(monkeypatch, replies):
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs)
            reply, minutes = replies[min(len(calls) - 1, len(replies) - 1)]
            content = json.dumps({"reply": reply, "available_minutes": None,
                "tasks": [{"title": "Study Python", "minutes": minutes, "priority": "high"}]})
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=content), finish_reason="stop")])

    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    return calls


def test_wrong_language_twice_keeps_valid_plan_and_logs(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'fallback.db'}")
    calls = install_model(monkeypatch, [("నమస్కారం", 120)])
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        response = TestClient(main.app).post("/api/chat", json={
            "user_id": "one", "message": "daily Python plan for 2 hours"})
    assert response.status_code == 200
    assert response.json()["plan"]["available_minutes"] == 120
    assert response.json()["reply"].startswith("Here is your plan.")
    assert len(calls) == 2
    assert "Plan attempt 1 rejected: ValueError: Expected an English reply" in caplog.text
    assert "Plan attempt 2 rejected: ValueError: Expected an English reply" in caplog.text


def test_valid_candidate_survives_invalid_retry(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'fallback.db'}")
    install_model(monkeypatch, [("నమస్కారం", 120), ("Here is your plan.", 190)])
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        response = TestClient(main.app).post("/api/chat", json={
            "user_id": "one", "message": "120 minutes study plan for Python"})
    assert response.status_code == 200
    assert response.json()["plan"]["tasks"][0]["minutes"] == 120
    assert "Task total 190 exceeds available time 120" in caplog.text


def test_oversized_plans_never_use_language_fallback(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'limit.db'}")
    calls = install_model(monkeypatch, [("నమస్కారం", 190)])
    response = TestClient(main.app).post("/api/chat", json={
        "user_id": "one", "message": "120 minutes study plan for Python"})
    assert response.status_code == 502
    assert response.json()["detail"]["available_minutes"] == 120
    assert len(calls) == 2


def test_telugu_fallback_uses_telugu(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'fallback.db'}")
    install_model(monkeypatch, [("Here is your plan.", 20)])
    response = TestClient(main.app).post("/api/chat", json={
        "user_id": "one", "message": "పైథాన్ కోసం ప్రణాళిక ఇవ్వండి"})
    assert response.status_code == 200
    assert response.json()["reply"] == "మీ ప్రణాళిక సిద్ధంగా ఉంది."


def test_duplicate_study_titles_retry_with_specific_reason(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'duplicates.db'}")
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = self

        def completions_v2(self, **kwargs):
            calls.append(kwargs)
            second_title = "Practice" if len(calls) == 1 else "Practice review"
            content = json.dumps({"reply": "Here is your plan.", "available_minutes": 120,
                "tasks": [
                    {"title": "Practice", "minutes": 5, "priority": "low"},
                    {"title": "Study Python", "minutes": 110, "priority": "high"},
                    {"title": second_title, "minutes": 5, "priority": "low"},
                ]})
            return SimpleNamespace(choices=[SimpleNamespace(
                message=SimpleNamespace(content=content), finish_reason="stop")])

    monkeypatch.setattr(sarvamai, "SarvamAI", FakeClient)
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        response = TestClient(main.app).post("/api/chat", json={
            "user_id": "one", "message": "120 minutes study plan for Python"})
    assert response.status_code == 200
    assert "Duplicate task title 'Practice' at positions 1 and 3" in caplog.text
    assert "unique title" in calls[1]["messages"][-1]["content"]



def test_repeated_breaks_are_labeled_and_still_count_toward_limit():
    content = json.dumps({"reply": "Plan", "available_minutes": 120, "tasks": [
        {"title": "Break", "minutes": 5, "priority": "low"},
        {"title": "Study Python", "minutes": 110, "priority": "high"},
        {"title": "Break", "minutes": 5, "priority": "low"},
    ]})
    plan = main.parse_plan(content, "stop", label_repeated_breaks=True)
    assert [task.title for task in plan.tasks] == ["Break", "Study Python", "Break (2)"]
    assert sum(task.minutes for task in plan.tasks) == 120
    import pytest
    with pytest.raises(main.DuplicateTaskTitle):
        main.parse_plan(content, "stop")


def test_underfilled_explicit_budget_allocates_time_to_learning(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'allocation.db'}")
    install_model(monkeypatch, [("Here is your plan.", 5)])
    response = TestClient(main.app).post("/api/chat", json={
        "user_id": "one", "message": "120 minutes study plan for Python"})
    assert response.status_code == 200
    assert response.json()["plan"]["tasks"][0]["minutes"] == 120


def test_allocation_preserves_breaks_and_total():
    plan = main.ModelPlan(reply="Plan", available_minutes=120, tasks=[
        main.ProposedTask(title="Study", minutes=20, priority="high"),
        main.ProposedTask(title="Break", minutes=5, priority="low"),
        main.ProposedTask(title="Practice", minutes=10, priority="high"),
    ])
    main.validate_plan_time(plan, "daily Python plan for 2 hours", None)
    assert plan.tasks[1].minutes == 5
    assert sum(task.minutes for task in plan.tasks) == 120
